# STEP 8-1~8-3 · 가상 팀원 연차 조회

<!-- current-step8 -->
## 현재 기준 · STEP 8-6 · 2026-12-19

이 문서는 8083 조회 전용 실습이다. 이후 [8000 통합](step8-staffing.md)과 [공동 승인](step8-delivery.md)이 완료됐다.

[오류 수정 및 최신 검증 기록](step8-results.md) · [기능 추적표](reference/function-breakdown.md)

[수업 화면](http://127.0.0.1:8083/)에서 **21~22일 → 23~24일 → 날짜 누락 예시**를 차례로 누른다. 수업 전용 앱은 기존 8000번의 실제 업무와 분리한다.

![LangGraph 팀원 연차 조회 요약](step8-team-leave.png)

## 8-1. 요구사항과 시연 자료

| 요구사항 | 기능과 모듈 | 수업에서 확인할 결과 |
| --- | --- | --- |
| R-17 가상 팀 구성 | F-28 [가상 달력 JSON](../backend/data/calendar/team.demo.json) | AI개발팀 5명, 종일 연차 3건, 2026년 12월 21~24일 |
| R-18 요청별 순서 관리 | F-29 [LangGraph](../backend/app/services/leave_graph.py) | 날짜가 없거나 올바르지 않으면 조회 전에 멈춘다. |
| R-19 팀원 연차 검색 | F-30 [CalendarAgent](../backend/app/agents/calendar.py) | 홍길동 기준 날짜별 2명, 1명, 1명, 0명. 같은 사람의 중복 일정은 한 번만 센다. |

김철수 팀장, 홍길동 과장, 이영희 대리, 박민수 대리, 최지우 사원은 모두 가상 인물이다. 한국 날짜 기준으로 시작일과 종료일을 포함한다. 자료가 없는 날짜를 근무일로 추정하지 않는다. 최소 근무 3명은 다음 실습의 가정으로만 저장했다.

실제 수강생을 등록할 필요는 없다. 실습에서 공유를 배우고 싶다면 팀원의 동의를 먼저 받고 수업용 캘린더에 가명과 가상 종일 일정만 넣는 방식을 권장한다. 조회 역할과 등록 역할을 구분하고 수업 후 공유를 해제한다. 개인 달력이나 실제 연차 사유를 수집하지 않는다. 실제 계정 참여와 권한 범위는 이후 강사와 참여자가 결정한다.

## 8-2. LangGraph 실행 순서

`START → plan → policy → report → calendar → END`

| 노드 | 입력과 처리 | 상태에 추가하는 값 |
| --- | --- | --- |
| plan | Orchestrator가 연차 요청과 메일 의도를 확인 | 실행한 노드 이름 steps, 지원 범위 밖이면 question |
| policy | PolicyAgent가 시연 규정 제1·2조를 확인 | clauses |
| report | ReportAgent가 이름, 소속, 기간을 로컬에서 추출하고 명부와 대조 | applicant_id, start, end 또는 question |
| calendar | CalendarAgent가 JSON에서 신청자를 제외한 팀원 일정을 조회 | days |

매 요청의 LeaveState는 text 한 개로 시작한다. plan과 report에서 질문이 생기면 조건부 경로로 END에 도달한다. 화면에서 문장을 보완하여 다시 조회한다. 단계당 1회 실행하며 재시도, 체크포인트, 병렬 실행, 외부 작업은 없다. 전용 서버는 기존 신청서 저장·메일 발송 경로를 제공하지 않는다. STEP 8-4 판단과 8-5 추천, 실제 연동은 이후 범위다.

## 8-3. 실행과 API

프로젝트 루트에서 새 PowerShell로 실행한다. 처음 준비할 때만 가상환경을 만들고 의존성을 설치한다.

~~~powershell
Set-Location cathbot/backend
py -3 -m venv .venv-step8
./.venv-step8/Scripts/python.exe -m pip install -r requirements-step8.txt
~~~

같은 backend 폴더에서 아래 명령을 사용한다. 터미널에서 직접 실행한 서버는 Ctrl+C로 닫는다.

~~~powershell
$env:PYTHON_DOTENV_DISABLED = '1'
$env:AI_PROVIDER = 'disabled'
$env:GMAIL_ADAPTER = 'disabled'
$env:LANGSMITH_TRACING = 'false'
$env:LANGCHAIN_TRACING_V2 = 'false'
$env:LANGCHAIN_TRACING = 'false'
./.venv-step8/Scripts/python.exe -B -m uvicorn step8_app:create_app --factory --host 127.0.0.1 --port 8083 --no-access-log
~~~

[전용 API](../backend/step8_app.py)에서 GET /는 [실습 화면](../frontend/step8.html)을 제공한다. POST /api/team-leave에 다음과 같이 보낸다. 팀원 이름과 소속, 연도를 포함한 기간을 사용한다.

~~~json
{"text":"AI개발팀 홍길동입니다. 2026년 12월 21일부터 22일까지 연차를 신청하려고 해요. 팀원 일정을 확인해줘."}
~~~

200 응답의 status는 조회 성공 시 succeeded, 보완 필요 시 waiting_input이다. steps는 실제 진행 경로, clauses는 조항 번호, days는 날짜와 기존 연차자 목록이다. question이 있으면 안내에 맞춰 전체 문장을 다시 입력한다. 빈 문장이나 인증값 등은 422, 규정 또는 달력 조회 실패는 503으로 구분한다. 잘못된 JSON 명부는 시작할 때 거부한다. 실행 오류는 터미널에서 오류 종류와 자료 경로를 확인한다.

## 자동 검사

~~~powershell
./.venv-step8/Scripts/python.exe -B -m pytest step8_tests -q -p no:cacheprovider --tb=short
~~~

[검사 코드](../backend/step8_tests/test_team_leave.py)로 실행 순서, 기간 경계, 명부와 누락 입력, 자료 오류, 외부 호출 차단을 확인한다. 실제 모델 품질과 Google Calendar 권한은 검증 대상에서 제외한다.

## 수업 검증 기록

2026-12-19 · Windows · Python 3.15 · LangGraph 1.3.5 · Codex 실행. 문서 검토 통과, 신규 자동 검사 16건 통과. 기존 8000번 상태 검사도 정상이다.

| T-ID | R-ID / F-ID | 8083번 API 입력 | 기대와 실제 | 판정 |
| --- | --- | --- | --- | --- |
| T-17 | R-17 / F-28 | 나흘 전체 | 5명, 기존 연차자 수 2·1·1·0명 | 통과 |
| T-18 | R-18 / F-29 | 날짜 누락 | report 뒤 waiting_input, calendar 미실행 | 통과 |
| T-19 | R-19 / F-30 | 21~22일, 23~24일 | 네 노드 실행, 각각 2·1명과 1·0명 | 통과 |

신청 가능 여부, 실제 공유 캘린더, 메일 발송은 이번 범위에서 실행하지 않았다. 후속 판단 규칙은 STEP 8-4에서 강사와 확인한다.
