# 오피스챗봇 계정 전환 인수인계

[저장소 실행 안내](README.md) · [설치 안내 PDF](발표자료/오피스챗봇_설치실행_가이드.pdf) · [편집용 Word](발표자료/오피스챗봇_설치실행_가이드.docx) · [발표자료 16장](발표자료/오피스챗봇_멀티에이전트_LangGraph.pptx) · [시연 영상 56초](발표자료/오피스챗봇_실시간시연.mp4)

<!-- current-step8 -->
**STEP 8-6 검증 통과 (2026-12-19)**　연차 분류 수정 후 자동 검사 275건(백엔드 266건, 화면 9건)을 통과했다. 실계정 검증에서는 사용자가 8000번 화면에서 직접 승인한 뒤 Gmail 발송과 본인 수신, 첨부 1개의 원본 일치, 12월 23~24일 비공개 종일 일정 1건을 확인했다.

[인수인계 요약 이미지](cathbot/docs/handoff-step8.png)

## 다음 계정에서 먼저 읽을 내용

[개발 규칙](AGENTS.md) → [라우팅](agents/routing.md) → [통과 기준](docs/course-workflow.md) → [요구사항 v0.4](docs/requirements-definition.md) → [기능분해 v1.2](docs/function-breakdown.md) → [MVP v1.1](docs/mvp-plan.md) → [구조](cathbot/docs/project-structure.md) · [API](cathbot/docs/api-spec.md) · [워크플로](cathbot/docs/agent-workflow.md) → [오류와 검사 결과](cathbot/docs/step8-results.md).

현재 작업 루트는 D:/Study/MAgent/office_chatbot, 앱은 cathbot이다. 기존 .agents/skills 10개와 AGENTS.md를 유지한다. 한국어로 짧게 답하고 수업 공유용 요약 이미지를 함께 제공한다. 이전 대화가 없어도 아래 기록과 파일을 기준으로 재개한다.

| 단계 | 완료 내역 |
|---|---|
| [8-1~3](cathbot/docs/step8-team-leave.md) | AI개발팀 5명과 일정 3건, LangGraph 조회 실습. 8083은 독립 실행하는 선택 실습이다. |
| [8-4~5](cathbot/docs/step8-staffing.md) | 8000에서 신청서 작성 전 CalendarAgent 조회와 일별 최소 3명 판정. 중복·부족·불명확한 경우 멈추고 같은 요청에서 수정한다. 시연팀은 별도 자료다. |
| [8-6](cathbot/docs/step8-delivery.md) | Gmail과 캘린더 권한을 분리했다. 사용자 승인 → 발송 ID 확인 → 비공개 종일 일정 등록. 승인 대기와 취소, 모의 장애 복구까지 검증했다. |
| [최신 오류 수정](cathbot/docs/step8-results.md) | 가족여행 문장이 두 번 intent로 되돌아갔다. 실패 당시 모델 응답은 미보존. 명확한 단일 신청은 DIRECT_LEAVE로 직접 분류한다. 기존 대화에도 전체 문장 재입력 가능. 관련 99건과 전체 275건 통과. |

## 재개 순서

배포 기준은 비공개 GitHub 저장소의 main 브랜치다. Python 3.15.2를 사용한다. 설치 문서는 2쪽이며 시연 영상은 승인 직전까지 녹화했다. 실계정 통합 검증은 별도의 사용자 승인 건이다. 애플리케이션 변경 없이 수업 자료와 문서만 갱신했다.

1. [설치 및 실행](cathbot/README.md)을 확인한다. Python 가상환경, 환경변수, Windows 사용자별 자격 증명, 서버 실행 상태는 계정 전환 시 다시 확인한다. 기존 12월 13일 ZIP은 STEP 8 이전 자료다. 최신 파일을 덮어쓰지 않는다.
2. [오프라인 검사 명령](cathbot/docs/step8-results.md)으로 검증한다. 8000 서버는 중복 기동하지 않는다. /api/health는 기동 상태, /api/mail/connection은 send 권한, /api/calendar/connection은 connected를 확인한다. 재시작 직후 ai_connected=false만으로 인증 실패를 판단하지 않는다.
3. 실계정 시연이 요청되면 [시나리오](cathbot/docs/class-demo-8000.md)를 따른다. 기존 STEP 6-4 발송 성공은 캘린더까지 성공했다는 근거가 아니다. 미확인 발송은 보낸편지함에서 대조한다. 발송 성공 후 일정만 실패하면 같은 요청의 일정 복구 버튼을 사용한다. 이전 승인으로 다시 보내지 않는다.
4. 실계정 공동 검증 완료. 같은 건을 재발송하지 않는다. 실제 팀 일정 동기화, 신청 기록의 가상 명부 반영, 미완료 요청 보관 정책은 별도 결정이 필요하다. 현재는 로컬 1인 수업 환경이다.

**인계 보안**　개발 PC의 작업 폴더에는 Git에서 제외한 OAuth 클라이언트 JSON이 있을 수 있다. 폴더 전체를 압축하지 않는다. OAuth 파일과 .env, 토큰, 로컬 DB, saved_rule, 가상환경은 인계본에서 제외한다. 코드·공개 문서·가상 데이터와 규칙·스킬만 선별한다.

## 다음 계정용 시작 문장

> HANDOFF.md와 AGENTS.md를 읽고 STEP 8-6 및 가족여행 분류 수정 상태를 확인해줘. 기존 스킬 10개를 유지하고 자동 검사 275건과 실제 검증 범위를 구분해줘. 실제 발송과 일정 등록은 사용자가 화면에서 승인할 때만 진행해. 수업용 답변은 짧게 이미지로 정리해줘.

---

<details>
<summary>이전 계정 기록 (2026-12-13 당시의 명령과 계획)</summary>

## 이전 계정 기록 · 2026-12-13

아래의 버전, 계획, 실행 상태와 시작 요청문은 과거 기록이다. 재개할 때는 위 지침을 적용한다.

2026-12-13 · 실제 OpenAI·Gmail 통합 시연 및 STEP 7 최종 검증 완료

**최신 상태**　[STEP 6-4](cathbot/docs/step6-4-test-results.md)에서 실제 연차 메일 검색과 본인 승인 발송·수신 대조를 마쳤다. [STEP 7](cathbot/docs/step7-test-results.md)에서 백엔드 223건과 프론트엔드 8건, 합계 231건을 통과했다. [최종 보고서](cathbot/docs/final-report.md)와 [실행 안내](cathbot/README.md)를 참조한다. 검증용 8079는 종료했다. 이전 승인을 재사용하거나 같은 메일을 다시 보내지 않는다.

## 시작 방법

같은 PC에서는 기존 `D:\Study\MAgent\office_chatbot` 폴더를 연다. 기존 폴더에 백업을 덮어쓰지 않는다. 다른 PC에서는 인수인계 ZIP을 새 폴더에 풀고 [README](cathbot/README.md)의 설치 절차를 따른다. 서버 프로세스, 계정별 설정, 이전 대화, 실행 중인 화면과 임시 자료는 ZIP으로 복원되지 않는다.

1. [AGENTS.md](AGENTS.md), [라우팅 규칙](agents/routing.md), [통과 기준](docs/course-workflow.md), [개발 계획](cathbot/docs/agent-implementation-plan.md)을 먼저 읽는다. 프로젝트 스킬 10개는 `.agents/skills`에 있다.
2. [요구사항](docs/requirements-definition.md) v0.3.1 → [기능분해표](docs/function-breakdown.md) v1.1.1 → [MVP](docs/mvp-plan.md) v1.0.1 → [프로젝트 구조](cathbot/docs/project-structure.md) v1.2 → [API 명세](cathbot/docs/api-spec.md) v1.0 → [Agent 설계](cathbot/docs/agent-workflow.md)를 기준으로 한다. 구현 루트는 `cathbot`이다.
3. 과거 단계의 미실행 표시는 각 문서 작성 당시 기록이다. 최신 결과는 아래 단계별 검증 기록을 우선한다. 이전 대화를 전부 다시 붙여 넣을 필요는 없다.

## 검증된 범위

| 단계 | 확인한 결과 |
| --- | --- |
| STEP 0~5 | AiGateway, Policy·Report·Mail Agent, Orchestrator, HTML 연차신청서, 메일 검색·초안·승인·취소, SQLite 상태 관리. 기존 공개 API 9개 유지 |
| [6-1](cathbot/docs/step6-1-test-results.md) | 재시작 복원, 최신 첨부, 승인 중복 방지, 선행 실패, 부분 완료, 발송 불명 시 재발송 방지 |
| [6-3-2](cathbot/docs/step6-3-2-test-results.md) | 6-3-1 OAuth 인증 후 사용자가 실제 수신함 A~E 직접 검증 통과 |
| [6-3-3](cathbot/docs/step6-3-3-test-results.md) | OpenAI를 끄고 사용자가 본인에게 직접 승인·발송. 첨부·수신·중복 확인 포함 A~E 통과 |
| [6-2](cathbot/docs/step6-2-test-results.md) | Gmail을 모의 수신함으로 격리. 최초 실제 OpenAI 5개 시나리오 통과. 11회 호출, 입력 3,925·출력 512토큰. 사용자 추가 시연은 집계 제외 |
| 6-2 후속 수정 | 소속이 성명에 합쳐진 오류를 재현했다. [Report Agent](cathbot/backend/app/agents/report.py)의 분리 지시와 원문 대조를 보강했다. 기존 화면 5/6, 사유만 대기 확인. 수정 후 실제 모델로 처음부터 재실행한 결과는 미확인 |
| 인수인계 당시 자동 검사 | [회귀 검사](cathbot/backend/tests/test_report_agent.py) 5건 추가 후 백엔드 207건 + 프론트엔드 7건 = 214건 통과. 프론트엔드 구문 검사 통과. 실행 환경 Windows, Python 3.15.2, Node.js 26.13.0 |
| 6-4 및 개선 | 실제 모델 재실행에서 소속·성명과 사유 보완 확인. 본문용 신청서 표시와 원본 첨부, 직접 승인 확인란, 작성자 관점 지시를 반영했다. |
| 7 | [독립 정리](cathbot/backend/app/services/retention.py)와 동시 실행 검사, 시험 자료 격리, 최종 문서 완료. 자동 검사 17건 추가. |

## 외부 연결과 보안

- 기본 검증은 실제 OpenAI와 Gmail을 모두 비활성화한다. 8076은 실제 OpenAI와 모의 수신함을 쓰므로 발송 버튼 비활성화가 정상이다. 기존 세션에서는 실행 중이었으며 재개 시 상태를 먼저 확인한다. 8077은 Gmail 조회 전용, 8078은 본인 발송 전용이다. 두 Gmail 전용 서버는 해당 테스트 후 종료했다.
- 실제 발송은 사용자가 직접 화면에서 최종 승인할 때만 허용한다. 결과가 불확실하면 같은 요청의 상태와 보낸편지함을 대조하고 재발송하지 않는다. 기존 승인을 새 발송에 재사용하지 않는다.
- ZIP에는 실제 환경 파일, 인증 파일, 토큰, 가상환경, 로컬 DB, 생성된 신청서 및 기존 ZIP을 넣지 않는다. 예시 설정과 기본값, 문서에 남아 있는 실제 주소와 담당자명은 백업 사본에서만 가상값으로 바꾼다. 원본 폴더는 개인 정보가 있을 수 있으므로 전체 업로드하지 않는다. 특히 루트의 OAuth 클라이언트 JSON과 `cathbot/.env`를 공유하지 않는다.

## 인수인계 당시 계획과 미정 사항

아래 1~3은 계정 전환 당시 계획이며 최신 결과는 문서 첫머리에 있다. 남은 결정은 미완료 상태별 보관 기준, 상시 실행 환경과 강사 공통 설정이다. 업무 서버가 꺼져 있으면 별도 정리 프로세스가 필요하다. Windows에 자동 실행 작업을 설치하지 않았다.

1. **STEP 7 최종 검증**을 우선 권장한다. 30일 만료 직전·경계·이후, 타 요청과 원본 보존, 실패·부분 완료·취소 상태의 정책 미정 사항, 회귀 검사, 보안, 문서·제출물과 시연 절차를 점검한다. 실제와 모의 결과를 구분한다.
2. **STEP 6-4는 선택 제안**이다. 실제 OpenAI와 실제 Gmail을 동시에 사용하는 종단 간 검증은 미실행이다. 기존 분리 검증과 구분하며 사용자가 범위와 비용을 승인할 때만 진행한다.
3. **프로젝트 마지막에 검토할 개선 사항**은 수신한 HTML 신청서를 브라우저에서 바로 읽기 어려운 점, 최종 승인 확인란 가시성, AI 메일의 감사 인사 반복과 신청자 화자 표현이다. 첨부 형식 변경은 미정이다. [사용자 피드백](cathbot/docs/step6-3-3-test-results.md#7-후속-조치)을 유지한다.

## 외부 호출 없는 회귀 검사

가상환경이 준비된 뒤 새 PowerShell에서 프로젝트 루트 기준으로 실행한다. 기존 실데이터 저장소와 분리한다.

~~~powershell
Set-Location cathbot/backend
$env:PYTHON_DOTENV_DISABLED = '1'
$env:AI_PROVIDER = 'disabled'
$env:GMAIL_ADAPTER = 'disabled'
$env:RUNTIME_DIR = Join-Path ([IO.Path]::GetTempPath()) ([guid]::NewGuid().ToString())
$env:REPORTS_DIR = Join-Path $env:RUNTIME_DIR 'reports'
./.venv/Scripts/python.exe -B -m pytest tests -q -W error -p no:cacheprovider --tb=short
Set-Location ../frontend
npm.cmd run check
npm.cmd test
~~~

## 이전 계정에서 남긴 시작 요청문 (기록용)

> 루트 HANDOFF.md와 AGENTS.md를 읽고 현재 파일과 최신 검증 기록의 일치 여부를 확인한 뒤 STEP 7 최종 검증을 진행해줘. 실제 OpenAI와 Gmail 호출은 보류하고 기존 API 9개와 자동 테스트 214건을 유지해줘. 30일 만료 경계와 다른 자료 보존, 보안, 전체 회귀 검사, 시연·제출 문서를 점검하고 결과와 남은 항목을 정리해줘. STEP 6-4는 선택 사항으로 남겨두고 HTML 열람 등 개선 사항은 마지막에 검토해줘.

</details>
