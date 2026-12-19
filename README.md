# 오피스챗봇

연차를 신청하면 가상 팀원의 휴가를 조회해 날짜별 근무 인원을 계산합니다. 인원이 부족하면 같은 대화에서 날짜를 바꿀 수 있습니다. 신청 가능한 경우에만 신청서를 만들고, Google 계정을 연결하면 메일과 일정을 함께 검토할 수 있습니다.

**수업 자료**　[설치 안내서 PDF](발표자료/오피스챗봇_설치실행_가이드.pdf) · [편집용 Word](발표자료/오피스챗봇_설치실행_가이드.docx) · [발표 슬라이드 16장](발표자료/오피스챗봇_멀티에이전트_LangGraph.pptx) · [시연 영상 56초](발표자료/오피스챗봇_실시간시연.mp4)

## 처음 실행하기

Windows와 Python **3.15.2** 기준입니다. 기본 실습에는 API 키, Google 로그인, Node.js가 필요 없습니다.

1. GitHub 초대를 수락한 계정으로 이 저장소를 엽니다. **Code → Download ZIP**을 선택하고 압축을 풉니다.
2. 탐색기에서 `HANDOFF.md`와 `cathbot`이 함께 보이는 폴더를 엽니다. 주소창에 `powershell`을 입력하고 Enter를 누릅니다.
3. `python --version`으로 버전을 확인한 뒤 아래 명령을 한 줄씩 실행합니다. 다른 버전이 기본값이면 `py -3.15 --version`으로 확인하고 첫 줄의 `python`을 `py -3.15`로 바꿉니다.

```powershell
python -m venv cathbot/backend/.venv
cd cathbot/backend
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

4. 터미널을 열어 둔 채 [오피스챗봇](http://127.0.0.1:8000/)에서 **연차 신청 규정을 알려줘**를 입력합니다. 답변과 근거 조항을 확인합니다.

**종료**는 터미널에서 Ctrl+C를 누릅니다. **다시 실행**할 때는 저장소 루트에서 `cd cathbot/backend` 후 마지막 서버 명령만 실행합니다. 화면이 열리지 않으면 [서버 상태](http://127.0.0.1:8000/api/health)와 터미널 오류를 확인하세요. 이미 8000번 서버가 실행 중이면 기존 서버를 사용합니다.

## 연차 신청 실습

‘연차 신청 실습’에서 **12월 21~22일 신청**을 선택하고 **요청 보내기**를 누릅니다. 보류되면 새 시작일과 종료일을 아래 두 번째 기간으로 바꾸고 **기간 변경 후 다시 확인**을 누릅니다.

| 홍길동의 신청 기간 | 신청 후 근무 인원 | 판정 |
|---|---|---|
| 2026년 12월 21~22일 | 21일 2명, 22일 3명 | 하루라도 3명 미만이면 보류 |
| 2026년 12월 23~24일 | 23일 3명, 24일 4명 | 신청 가능, 필수 정보가 완성되면 신청서 생성 |

가상 AI개발팀 5명의 고정 자료를 사용합니다. 팀원 개인 캘린더를 읽거나 실제 등록 결과를 가상 명부에 반영하지 않습니다. 신청 가능 판정은 회사의 연차 결재와 별개입니다.

## 실제 서비스 연결은 선택 사항입니다

설치 안내서 2쪽과 [상세 설정](cathbot/README.md)을 참고해 `cathbot/.env.example`을 `cathbot/.env`로 복사합니다. **기존 예시 주소를 그대로 사용하지 마세요.** `CONTACT_EMAIL`과 `GMAIL_ACCOUNT`를 모두 본인 Gmail 주소로 바꿉니다.

- OpenAI를 사용하려면 `AI_PROVIDER=openai`, `AI_MODEL`, `AI_API_KEY`를 설정합니다. 입력이 외부로 전달되며 비용이 발생할 수 있습니다.
- Gmail과 Google 캘린더는 [별도 권한](cathbot/docs/step8-delivery.md)이 필요합니다. 두 API를 활성화하고 `GMAIL_ADAPTER=oauth`, `CALENDAR_ADAPTER=oauth`, `GMAIL_CLIENT_JSON`을 설정합니다. 인증 JSON은 프로젝트 밖에 두고 절대 경로를 씁니다.
- 서버를 중지하고 `cathbot/backend`에서 아래 명령을 실행합니다. Gmail 인증 후 서버를 다시 시작하고 8000번 화면에서 **Google 캘린더 연결**을 누릅니다.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-gmail.txt
.\.venv\Scripts\python.exe -m app.integrations.oauth
```

**연습은 ‘발송과 등록 취소’로 마치세요.** 영상도 승인 직전까지 보여줍니다. 실제 서비스에서 최종 승인하면 Gmail 발송 ID를 확인한 뒤 본인 기본 캘린더에 비공개 종일 일정 한 건을 만듭니다. 일정만 실패하면 [일정 복구 절차](cathbot/docs/step8-delivery.md)를 따릅니다. 메일을 다시 보내지 마세요.

## 구조와 검증

FastAPI가 웹 화면과 API를 함께 제공합니다. `cathbot/backend`의 WorkflowService가 에이전트를 호출하고 LangGraph가 팀원 조회 결과에 따라 신청 가능, 보류, 정보 보완으로 분기합니다. `cathbot/frontend`는 대화와 승인 화면입니다. SQLite 실행 기록과 `saved_rule/`의 신청서는 각 PC에 보관합니다.

- [API 명세](cathbot/docs/api-spec.md)와 [로컬 Swagger](http://127.0.0.1:8000/docs)에서 `GET /api/health`를 실행하면 서버 상태를 확인할 수 있습니다. 8083번 조회 전용 실습 서버는 선택 사항입니다.
- **2026-12-19 기준 STEP 8-6**과 연차 분류 수정 완료. [자동 검사 275건과 실계정 검증 기록](cathbot/docs/step8-results.md)은 별도로 관리합니다. 자동 검사는 백엔드 266건, 화면 9건입니다.
- 개발 검사는 `cathbot/backend`에서 `.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt`로 준비합니다. 프론트엔드 검사에는 Node.js와 npm이 필요합니다. [검사 명령](cathbot/docs/step8-results.md#다음-계정에서-재검사)을 따릅니다.
- 현재는 로컬 1인 실습용입니다. 실제 팀 일정 동기화와 미완료 요청 보관 정책은 후속 검토 대상입니다. 환경 파일, 개인 인증 정보, 생성한 신청서를 커밋하지 마세요.

## 프로젝트 문서

| 구분 | 문서 |
|---|---|
| 기획 | [요구사항 v0.4](docs/requirements-definition.md) · [기능분해표 v1.2](docs/function-breakdown.md) · [MVP 계획 v1.1](docs/mvp-plan.md) |
| 설계 | [프로젝트 구조](cathbot/docs/project-structure.md) · [Agent Workflow](cathbot/docs/agent-workflow.md) · [구현 계획](cathbot/docs/agent-implementation-plan.md) |
| 수업과 인계 | [8000번 시연](cathbot/docs/class-demo-8000.md) · [테스트 시나리오](cathbot/docs/test-scenarios.md) · [최종 보고서](cathbot/docs/final-report.md) · [인수인계](HANDOFF.md) |
