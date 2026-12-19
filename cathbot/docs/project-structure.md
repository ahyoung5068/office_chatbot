# 프로젝트 구조 설계서

<!-- current-step8 -->
## 현재 기준 · STEP 8-6 · 2026-12-19

저장소 루트의 [설치와 수업 자료](../../README.md)에서 Windows 설치와 재실행 절차를 안내한다. 배포 파일은 다음 네 가지다.

[설치 안내 PDF](../../발표자료/오피스챗봇_설치실행_가이드.pdf) · [편집용 Word](../../발표자료/오피스챗봇_설치실행_가이드.docx) · [발표자료 16장](../../발표자료/오피스챗봇_멀티에이전트_LangGraph.pptx) · [시연 영상 56초](../../발표자료/오피스챗봇_실시간시연.mp4)

| 위치 | 책임 |
|---|---|
| backend/data/calendar/team.demo.json, legacy.demo.json | AI개발팀과 시연팀의 가상 일정 |
| backend/app/agents/calendar.py, orchestrator.py | 날짜별 중복 제거와 단일 신청 분류 |
| backend/app/services/leave_graph.py, staffing.py | 8083 조회 및 8000 인원 판정 그래프 |
| backend/app/services/workflow.py, mail_delivery.py | SQLite 버전 관리, 승인과 순차 실행 |
| backend/app/integrations/oauth.py, google_calendar.py | 별도 OS 자격 증명, 소유 권한 확인, 일정 등록과 대조 |
| backend/app/api/routes/mail.py, app/models/contracts.py | 연결·복구 API와 일정 상태 |
| frontend/index.html, src/main.js, src/services/api.js | 날짜 변경, 공동 승인, 복구 화면 |
| backend/step8_tests, backend/tests, frontend/tests | 조회 전용 검사와 통합 회귀 검사 |

LangGraph는 기본 requirements.txt에 포함된다. 8000번은 8083번에 의존하지 않는다.

[오류 수정 및 최신 검증 기록](step8-results.md) · [기능 추적표](reference/function-breakdown.md)

---

<details>
<summary>이전 단계 기록 보기 (당시의 범위와 검사 결과)</summary>

## 이전 단계 기록

아래 범위와 수치는 작성 당시 기준이다.

- 문서 버전 1.2 · MVP와 Python 실행 조건 재검토 2026-12-13 (한국 시간)

## 1. 기준과 범위

| 항목 | 내용 |
| --- | --- |
| 기준 요구사항 | [요구사항 정의서 v0.3.1](../../docs/requirements-definition.md), R-01~R-16. 묶음용 사본은 [reference](reference/requirements-definition.md)에 있다. |
| 기준 기능표 | [기능분해표 v1.1.1](../../docs/function-breakdown.md), F-01~F-27. 묶음용 사본은 [reference](reference/function-breakdown.md)에 있다. |
| MVP 계획 | [MVP 계획서 v1.0.1](../../docs/mvp-plan.md) 2·5~7절. 개별 업무 3종과 연차 복합 요청 1건을 함께 검증한다. [묶음용 사본](reference/mvp-plan.md)도 제공한다. |
| 검토 범위 | 기존 구조를 유지하며 문서·자료·반환형·검증 방법을 정리했다. 사용자 PC는 Python 3.15.2 기준이다. 실제 업무와 외부 서비스는 미연결 상태다. |
| 사용자 지정 구조 | 소스 루트 cathbot, 하위 frontend·backend 구분 |
| 기존 구조 | 상위 수업용 agents·docs·templates·scripts와 saved_rule 유지. 기존 파일을 삭제·이동하지 않음 |
| 생성 범위 | 실제 디렉터리·초기 소스·입력 계약·미구현 업무 경계·설정 예시·README·구조/검증 문서 |
| 초기 구현 | Node 화면·미리보기와 프록시를 검증했다. FastAPI에는 health·템플릿·메일 미연결 상태 응답과 입력 검증·501 경계가 작성되어 있으며 실행 확인은 남아 있다. |
| 후속 구현 | 규정 검색·내용 생성·State 저장·승인 검증·실제 AI/Gmail·보관 삭제·업무 통합 |
| 기술 권장안 | HTML/CSS/JavaScript + Python/FastAPI + Pydantic. State 저장은 SQLite 권장, 현재 인터페이스만 생성 |
| 미정 기술 | 모델·MCP·수업 공통 버전·실제 AI/Gmail 연결 수단. 패키지의 3.15.2 호환성과 버전 고정은 검증 후 결정 |

단순 화면과 단일 백엔드로 1인·하루 시연의 준비 부담을 줄인다. FastAPI 기본 실행은 정적 화면과 API를 같은 출처에서 제공한다.
개발 중 Node 서버는 화면만 별도 미리보기하고 /api를 루프백으로 프록시한다. 외부 UI 패키지·벡터 DB·워크플로 SDK를 현재 의존성에 추가하지 않았다.
기능별 APIRouter 구성과 StaticFiles 사용은 공식 문서의 기본 패턴을 따른다.
참고 자료는 [라우터 분리](https://fastapi.tiangolo.com/tutorial/bigger-applications/), [정적 파일](https://fastapi.tiangolo.com/tutorial/static-files/), [테스트](https://fastapi.tiangolo.com/tutorial/testing/), [Pydantic 계약](https://docs.pydantic.dev/latest/concepts/models/)이다.

### MVP와 구조의 연결

시연 대본은 사유만 빠진 연차 신청에서 시작한다. 같은 요청에 “개인 일정”을 보완하면 저장된 HTML과 메일 미리보기를 제공한다. 본문만 수정하면 첨부는 유지하고 최신 초안을 다시 확인받는다. 이 흐름은 구현 후의 검증 목표다.

| MVP 단계 | 중심 기능 | 기존 구조에서 연결할 위치 | 다음 단계로 넘어가는 조건 |
| --- | --- | --- | --- |
| 1 · 실행 준비 | F-15·F-23 | 설정, 상태·연결 경로, 검사 | Python 3.15.2 환경에서 실행 가능 여부와 외부 연결 가능 범위를 구분한다. |
| 2 · 요청과 재개 | F-01·F-02·F-06 | 대화 화면 → requests → workflow → state | 공백을 거부하고 같은 요청만 재개한다. 이전 변경 번호로 최신 기록을 덮어쓸 수 없다. |
| 3 · 근거 검색 | F-09~F-11·F-23 | policies 자료 → 저장소 → policy 에이전트 | 제1조 인용, 잔여 일수 미확인, 충돌 시 보류를 구별한다. |
| 4 · 신청서 | F-07·F-08·F-12~F-14 | 양식 → report 에이전트 → reports → artifacts | 6개 값을 검증하고 저장한 파일을 열 수 있다. |
| 5 · 메일 | F-15~F-21 | mail 에이전트 → 확인 화면 → mail_delivery → Gmail | 버전과 첨부가 일치한 최신 확인에서만 1회 발송하며 응답 유실 시 다시 보내지 않는다. |
| 6 · 복합 요청 | F-03~F-06·F-22 | orchestrator → workflow → 결과 화면 | 선행 결과가 없으면 중단하고 부분 완료 시 성공한 파일을 유지한다. |
| 7 · 자료 만료 | F-24·F-25 | retention → 저장소와 보고서 경로 | MVP 7.3의 만료 직전과 정각을 대조한다. 다른 요청과 원본은 보존한다. |
| 8 · 재현 | F-26·F-27 | tests, README, 테스트 기록 | 실제 수신 첨부와 저장본을 대조한다. 실제·모의·미실행 결과를 분리한다. |

## 2. 기능과 모듈

경로는 cathbot 기준이다. 인터페이스·미연결 표시는 파일이 존재한다는 뜻이며 해당 업무의 구현 완료를 뜻하지 않는다.

| F-ID / R-ID | 모듈·파일 | 책임 | 의존성 | T-ID | 현재 상태 |
| --- | --- | --- | --- | --- | --- |
| F-01 / R-11, R-12 | frontend/src/main.js; backend/app/api/routes/requests.py | 요청 입력·검증·업무 진입 | schemas/requests.py → services/workflow.py | T-11-F-01-N/E | 입력 경계 생성, 업무는 501 |
| F-02 / R-12, R-11, R-15 | backend/app/models/contracts.py; backend/app/repositories/state.py | State·revision·저장 경계 | WorkflowService → StateRepository | T-12-F-02-N/E | 계약·인터페이스 |
| F-03 / R-09, R-11 | backend/app/agents/orchestrator.py | 단일·복합 의도와 계획 | RequestState → Plan | T-09-F-03-N/E | 미연결 |
| F-04 / R-09, R-12 | backend/app/agents/orchestrator.py | 작업 의존성·배정 | Plan·TaskSpec | T-09-F-04-N/E | 미연결 |
| F-05 / R-09, R-10, R-12 | backend/app/agents/orchestrator.py; backend/app/services/workflow.py | 결과 검토·다음 단계 | AgentResult·완료 조건 | T-09-F-05-N/E | 미연결 |
| F-06 / R-02, R-11, R-12, R-08 | backend/app/api/routes/requests.py; backend/app/services/workflow.py | 추가 답변·수정·취소·재개 | RespondRequest·State | T-11-F-06-N/E | 입력 경계 생성, 업무는 501 |
| F-07 / R-01 | backend/data/templates/annual-leave.json; backend/app/services/templates.py; backend/app/api/routes/templates.py | 템플릿 선택·필드 메타데이터 | TemplateSpec → 화면 select | T-01-F-07-N/E | 메타데이터 조회 코드 생성 |
| F-08 / R-02, R-11 | backend/app/agents/report.py; backend/app/models/contracts.py | 작성 정보 수집·검증 | LeaveFields·TemplateSpec | T-02-F-08-N/E | 계약·미연결 |
| F-09 / R-04, R-05 | backend/data/policies/annual-leave.demo.json; backend/app/repositories/policies.py | 샘플 문서·조항 준비 | 문서 ID·버전·조항 | T-04-F-09-N/E | 가상 조항 3개 준비, 검색 미연결 |
| F-10 / R-04, R-05 | backend/app/agents/policy.py; backend/app/repositories/policies.py | 근거 조항 검색 | PolicyRepository → Evidence[] | T-04-F-10-N/E | 인터페이스·미연결 |
| F-11 / R-04, R-05 | backend/app/agents/policy.py | 근거 답변·문의 안내 | Evidence[] → PolicyAnswer | T-05-F-11-N/E | 미연결 |
| F-12 / R-03, R-02, R-09 | backend/app/agents/report.py | 보고서 내용 구성 | LeaveFields·PolicyAnswer | T-03-F-12-N/E | 미연결 |
| F-13 / R-03, R-14 | backend/app/services/reports.py | HTML 렌더링·이스케이프 | 보고서 내용 → HTML | T-03-F-13-N/E | 미연결 |
| F-14 / R-03, R-12 | backend/app/services/reports.py; backend/app/api/routes/artifacts.py | 보고서 저장·제공 | REPORTS_DIR·ArtifactRef | T-03-F-14-N/E | 경로 설정·API 자리, 업무는 501 |
| F-15 / R-06, R-08, R-14 | backend/app/integrations/gmail.py; backend/app/api/routes/mail.py | Gmail 연결·상태 | GmailGateway·MailConnection | T-06-F-15-N/E | 미연결 상태를 명시 |
| F-16 / R-06 | backend/app/agents/mail.py; backend/app/models/contracts.py | 메일 검색 조건 해석 | MailSearchFilter | T-06-F-16-N/E | 미연결 |
| F-17 / R-06, R-14 | backend/app/integrations/gmail.py; backend/app/api/routes/mail.py | 수신 메일·본문 조회 | GmailGateway | T-06-F-17-N/E | 인터페이스·업무는 501 |
| F-18 / R-07, R-09, R-12 | backend/app/agents/mail.py | 메일 초안·첨부 연결 | ArtifactRef[] → MailDraft | T-07-F-18-N/E | 미연결 |
| F-19 / R-07, R-08, R-11, R-12 | backend/app/api/schemas/mail.py; backend/app/api/routes/mail.py; backend/app/services/mail_delivery.py | 확인 대상 버전·지문 계약 | ConfirmMail·Approval | T-08-F-19-N/E | 입력 계약, 실제 확인 UI·검증 미연결 |
| F-20 / R-08, R-13, R-12 | backend/app/services/mail_delivery.py; backend/app/integrations/gmail.py | 확인·중복 조건 후 발송 | MailDraft·Approval·send_key | T-08-F-20-N/E | 미연결, 실제 발송 없음 |
| F-21 / R-13, R-10 | backend/app/services/mail_delivery.py; backend/app/integrations/gmail.py | 불명확 결과 조회·중복 방지 | 기존 SendResult·send_key → ReconciliationResult | T-13-F-21-N/E | 자료형 검증, 실제 조회 미연결 |
| F-22 / R-10, R-09, R-12, R-15 | backend/app/services/workflow.py; backend/app/agents/orchestrator.py; frontend/src/components/messages.js | 최종 결과·부분 완료 | RequestState → 결과 화면 | T-10-F-22-N/E | 텍스트 표시만 동작, 업무 통합 미연결 |
| F-23 / R-14, R-16 | backend/app/core/security.py; backend/app/integrations/ai.py | 비밀값 경계·AI 연결 | 검증 오류 정제·AiGateway | T-16-F-23-N/E | 검증 오류 정제 코드, AI 연결 미연결 |
| F-24 / R-15, R-12 | backend/app/services/retention.py; backend/app/models/contracts.py | 완료·만료 시각 연결 | completed_at·expires_at | T-15-F-24-N/E | 계약·미연결 |
| F-25 / R-15, R-14 | backend/app/services/retention.py | 챗봇 소유 자료 만료 삭제 | State·REPORTS_DIR·runtime | T-15-F-25-N/E | 미연결, 삭제 실행 없음 |
| F-26 / R-01, R-02, R-03, R-04, R-05, R-06, R-07, R-08, R-09, R-10, R-11, R-12, R-13, R-14, R-15, R-16 | frontend/tests/dev-server.test.mjs; backend/tests/test_api_contracts.py; backend/tests/test_structure_contracts.py; docs/test-results.md | 구조 경계 검증·증거 | Node HTTP·pytest 후보 | T-10-F-26-N/E | HTTP 4건·별도 환경 자료형 등 3건 통과, API 5건 미실행 |
| F-27 / R-09, R-10, R-15 | README.md; backend/README.md; frontend/README.md; docs/project-structure.md | 설치·실행·구조·한계 안내 | 실제 파일·검증 기록 | T-10-F-27-N/E | 초기 문서 생성 |

27개 F-ID를 모두 모듈에 연결했다. T-ID는 기능분해표의 정상/오류 후보이며 이번 단계의 실제 검증은 S-T 번호로 별도 기록한다.
F-26의 현재 테스트는 초기 API/HTTP 경계와 시연 자료·자료형 검증이며 전체 업무 테스트 54개를 구현했다고 간주하지 않는다.

## 3. 폴더와 파일 구조

| 위치 | 용도 |
| --- | --- |
| cathbot/README.md, .env.example, .gitignore | 시작 안내·설정 예시·비밀/런타임 자료 제외 |
| frontend/index.html, src/main.js | 초기 화면·대화 입력·연결 이벤트 |
| frontend/src/components/messages.js | 사용자·서버 메시지를 textContent로 표시 |
| frontend/src/services/api.js | JSON 호출·오류·연결 제한 시간 |
| frontend/src/styles.css | 화면 스타일·작은 화면 대응 |
| frontend/dev-server.mjs, tests/ | 허용 파일만 제공하는 Node 미리보기·HTTP 검증 |
| backend/app/main.py | FastAPI 조립·예외 처리·/와 /assets 제공 |
| backend/app/api/routes/ | health·templates·requests·mail·artifacts 라우터 |
| backend/app/api/schemas/ | 요청·응답 수정·메일 확인 입력 계약 |
| backend/app/models/contracts.py | 공통 데이터 계약 |
| backend/app/agents/ | orchestrator·policy·report·mail 역할 |
| backend/app/services/ | workflow·templates·reports·mail_delivery·retention 경계 |
| backend/app/integrations/ | AiGateway·GmailGateway 인터페이스 |
| backend/app/repositories/ | StateRepository·PolicyRepository 인터페이스 |
| backend/data/templates/annual-leave.json | 시연용 양식 필드 6개 메타데이터 |
| backend/data/policies/ | [가상 연차 규정](../backend/data/policies/annual-leave.demo.json)과 사용 안내. DEMO-LEAVE의 제1~3조 원문은 MVP 7.1과 일치한다. |
| backend/data/runtime/ | 후속 저장 자료 위치. 현재 .gitkeep만 존재 |
| backend/tests/ | FastAPI 계약 5건과 외부 호출 없는 자료·계약 검사 3건 |
| docs/reference/ | 요구사항·기능표·MVP 계획서의 읽기용 사본. 상대 링크만 묶음 구조에 맞춘다. |
| docs/project-structure.md, test-results.md | 구조 계약과 실제·미실행 검증 기록 |

보고서는 기존 상위 saved_rule에 저장하도록 REPORTS_DIR을 정했다. 새 소스는 모두 cathbot에 모으고 기존 저장 자료 경로는 보존한다.
소스 이동 시 .env에서 경로를 조정한다. 현재 보고서·DB·실제 .env·키·토큰은 생성하지 않았다. 시연 자료와 양식은 만료 대상에서 제외한다.

## 4. 데이터와 API 계약

### 4.1 현재 API 경계

아래 9개 경로는 서버에 선언되어 있다. 현재 화면의 `src/services/api.js`는 상태 확인, 양식 목록 조회, 요청 생성 3개만 호출한다. 나머지 경로의 사용자 조작과 응답 표시는 후속 구현 범위다. 서버에서 제공하는 HTML 파일은 일반 JSON 요청과 구분해 연다.

| 호출자 → 수신자 | 입력 필드·타입 | 출력 필드·타입 | 실패 코드·응답 | 계약 문서 |
| --- | --- | --- | --- | --- |
| 화면 → GET /api/health | 없음 | status:string, stage:string, business_features_ready:boolean, ai_connected:boolean, gmail_connected:boolean | 서버 부재는 Node 프록시에서 503 BACKEND_UNAVAILABLE | routes/health.py |
| 화면 → GET /api/templates | 없음 | TemplateSpec[]: template_id·title·version·output_format:string, fields:FieldSpec[] | 자료 읽기 실패는 서버 오류. 실제 백엔드 미검증 | services/templates.py·models/contracts.py |
| 화면 → POST /api/requests | text:string 필수, conversation_id·template_id:string 선택 | 현재 501 정형 오류. 후속에 request_id·status | 입력 422 INVALID_REQUEST, 업무 501 FEATURE_NOT_IMPLEMENTED | schemas/requests.py·routes/requests.py |
| 화면 → GET /api/requests/{request_id} | request_id:string | 현재 501. 후속에 공개 StateView·결과 | 501 FEATURE_NOT_IMPLEMENTED | routes/requests.py |
| 화면 → POST /api/requests/{request_id}/responses | action:answer/edit/cancel, answer:string?·edits:object? | 현재 501. answer/edit는 해당 내용 필수 | 잘못된 입력 422, 미구현 501 | schemas/requests.py |
| 화면 → GET /api/mail/connection | 없음 | account_ref:string, connected:false, capabilities:[], status:not_configured | 현재 연결 상태만 표시, 실제 인증 검사 아님 | routes/mail.py·schemas/mail.py |
| 화면 → POST /api/mail/drafts/{draft_id}/confirmation | request_id:string, decision:confirm/edit/cancel, displayed_version:integer≥1, displayed_fingerprint:string 필수 | 현재 입력 검증 후 501. 목표 동작은 confirm에 한해 승인 기록과 발송 조건 검사 진행. edit의 실제 수정값은 responses로 받는다. | 누락 422, 미구현 501. 요청·초안·버전·지문 불일치에 대한 실행 계약은 후속 구현 대상 | schemas/mail.py·services/mail_delivery.py |
| 화면 → GET /api/artifacts/{artifact_id} | artifact_id:string | 현재 501. 후속에 등록된 HTML 파일 | 501. 후속에는 소유·경로·존재 검증 필요 | routes/artifacts.py·services/reports.py |
| 화면 → GET /api/requests/{request_id}/messages/{message_id} | 요청·메시지 ID:string | 현재 501. 후속에 지정 계정의 본문 | 501. 실제 Gmail 조회 없음 | routes/mail.py·integrations/gmail.py |

입력 스키마는 추가 필드를 금지한다. 오류 응답은 error.code·error.message와 필요한 경우 fields의 필드 위치·코드만 포함하며 사용자 입력 원문을 되돌려주지 않는다.
업무 성공 응답은 후속 구현 대상이다. 목록 조회·템플릿 선택·요청 접수·추가 답변·발송 확인의 연결을 OpenAPI와 실제 응답으로 검증할 예정이다. 현재 API 경로와 스키마의 근거는 소스 점검이다.

### 4.2 내부 연결과 자료 참조

| 호출자 → 수신자 | 입력 필드·타입 | 출력 필드·타입 | 실패 코드·응답 | 계약 문서 |
| --- | --- | --- | --- | --- |
| WorkflowService → Orchestrator | text:string, state:RequestState | Plan: request_id·tasks·clarification | 현재 명시적 미구현 | agents/orchestrator.py |
| Orchestrator → 업무 에이전트 | TaskSpec, 선행 결과 참조 | AgentResult·PolicyAnswer·보고서 내용·MailDraft | 후속 구현에서 waiting_input/failed/needs_review 구분 | models/contracts.py·agents/ |
| PolicyAgent → PolicyRepository | question:string, limit:integer | Evidence[]: 문서·버전·조항·본문·원문참조 | 실제 저장소 미연결 | repositories/policies.py |
| ReportAgent → ReportService | request_id:string, 내용:object | ArtifactRef: 버전·경로·지문·크기 | 현재 미구현, 저장 성공 선언 없음 | services/reports.py |
| WorkflowService → MailDeliveryService → GmailGateway | 실행 서비스에는 MailDraft·Approval·send_key. 서비스에서 확인을 검증한 다음 Gateway에는 draft·send_key 전달 | SendResult: sent/failed/unknown·처리 ID | 현재 인터페이스만 존재. 외부 호출 전 승인·권한·파일·중복 검사 필요 | services/mail_delivery.py·integrations/gmail.py |
| 작업 흐름 → 발송 결과 확인 | 서비스는 send_key·draft_id·기존 SendResult를 받고, GmailGateway는 send_key로 조회 | ReconciliationResult는 status(sent/not_sent/unresolved)·checked_at 필수, provider_message_id·evidence_ref 선택 | 조회 0건·조회 실패는 unresolved 유지. 두 경계의 반환형만 정렬했으며 조회·기록 갱신은 미구현 | services/mail_delivery.py·integrations/gmail.py |
| 업무 서비스 → StateRepository | RequestState, expected_revision:integer | 현재 get은 State 또는 None, save는 반환값 없음 | 저장소·revision 충돌 처리는 후속 구현 | repositories/state.py |
| 업무 에이전트 → AiGateway | business_content:object | 구조화 값:object | 실제 공급자 미연결 | integrations/ai.py |

보고서 파일·규정 근거는 ID와 참조로 연결한다. 인증 비밀값을 State·메일 초안·프런트엔드로 복제하지 않는다.
현재 데이터 타입은 연결 경계이며, 일수·날짜 관계 검증·승인 지문 검사·의존성 검사·저장 충돌 처리는 실제 업무 구현에 남아 있다.

### 4.3 구현 전 점검할 차이

| 항목 | 현재 선언 | 연결할 때 필요한 동작 |
| --- | --- | --- |
| 요청 조회·추가 답변 | workflow의 메서드는 미구현 오류를 내며 화면은 새 요청만 보낸다. | `request_id`·`conversation_id`를 보존한다. 공개 결과는 상태·질문·표시용 결과로 제한하고 저장소의 변경 번호를 대조한다. |
| 화면 시간 초과 | 공통 요청 함수는 8초 뒤 대기를 끝낸다. | 화면 대기 종료로 발송 실패를 확정하지 않는다. 기존 요청을 조회하고 승인·발송을 자동 반복하지 않는다. |
| 연결과 오류 | MailConnection은 현재 not_configured만 허용한다. SendResult는 error_code만 갖는다. | 실제 연결 시 권한과 안전한 오류 정보를 기능표의 MailConnection·ErrorInfo에 맞춘다. |
| 발송 기록 | RequestState에는 초안과 승인이 있으며 발송 기록 저장은 미구현이다. | 기존 요청·초안·발송 키를 연결해 선점과 결과 갱신을 보장한다. 미확인 결과가 남아 있으면 새 키로 우회 발송하지 않는다. |

## 5. 상태와 오류 흐름

RequestState는 request_id·conversation_id·revision과 작업 목록, 수집 필드, 근거, 파일, 메일 초안, 확인 기록, 완료·만료 시점을 가진다.
TaskStatus는 pending·blocked·running·waiting_input·waiting_confirmation·succeeded·failed·needs_review·cancelled,
RequestStatus는 running·waiting_input·waiting_confirmation·succeeded·partial·failed·needs_review·cancelled이다.

선행 작업의 완료와 필수 산출물을 확인한 뒤 다음 작업으로 넘어간다. 같은 대화의 답변으로 대기 단계를 재개한다. 신청 정보 변경은 보고서와 메일 초안을 갱신하고, 메일 문구만 변경하면 첨부 파일 버전을 유지하면서 초안을 갱신한다. 새 초안은 다시 확인받는다.
발송 확인은 draft_id·version·content_fingerprint에 연결한다. 서버가 첨부 지문과 권한을 검증하고 외부 호출 전 send_key를 원자적으로 선점하는 것이 목표다.
응답 유실·시간 초과·호출 후 결과 저장 실패는 unknown/needs_review로 처리한다. 조회 결과가 없으면 그 상태를 유지한다. 보고서 저장 뒤 메일 발송 실패가 확정되면 partial로 안내한다.

이 흐름은 공통 모델·클래스 경계에 반영했고 실행 엔진·DB·자동 재개·발송 조건 검증은 아직 구현하지 않았다.
화면의 메시지는 현재 화면에만 존재하고 브라우저에 대화 원문을 지속 저장하지 않는다.
SQLite 지속 저장을 권장하며 실제 구현 후 요청별 자료 소유권과 revision 충돌을 검증한다.

모든 요청 작업 성공 시 completed_at, 그 시각+30일을 expires_at으로 기록하는 것이 요구사항이다.
만료 시 챗봇 소유 대화·State·보고서·처리 기록만 삭제하고 Gmail 원본·샘플 원본·템플릿은 유지한다.
만료 정리는 구현 대기다. 앱이 꺼진 동안 만료 즉시 삭제하려면 상시 실행 수단이 필요하다. 앱 시작 시 삭제는 누락 정리를 복구한다. 실패·취소·부분 완료·미완료의 기산점은 확인 필요다.

## 6. 실행과 검증

### 필수 의존성과 설정

실행 의존성은 fastapi·uvicorn·pydantic·python-dotenv이며 검증용은 pytest·httpx이다.
Node 미리보기는 외부 npm 의존성이 없다. 사용자 PC의 Python 3.15.2에서 패키지 호환성을 확인하고 수업 공통 버전은 강사 검증 후 결정한다.
설정 이름은 APP_ENV, BACKEND_HOST, BACKEND_PORT, REPORTS_DIR, RUNTIME_DIR, RETENTION_DAYS,
CONTACT_NAME, CONTACT_EMAIL, GMAIL_ACCOUNT, AI_PROVIDER, AI_MODEL, AI_API_KEY, GMAIL_ADAPTER이다.
이 절에는 실제 키·토큰·비밀번호를 기재하지 않는다.

### 실행 명령

[실행 안내](../README.md)의 PowerShell 절차로 Python 3.15.2와 가상환경 버전을 각각 확인한다. 기존 환경이 다른 버전이면 덮어쓰지 않는다.

- `cathbot/backend`에서 `./.venv/Scripts/python.exe -m pytest -q`로 자료·계약 3건, API 5건을 검사한다.
- 같은 위치에서 `./.venv/Scripts/python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload`로 기동한다.
- `cathbot/frontend`에서는 `npm run check`, `npm test`, 선택적으로 `npm run dev`를 실행한다.

현재 확인 주소는 기본 실행 시 /, /api/health, /api/templates, /docs이다.
Node 단독 미리보기에서 백엔드가 없으면 /api 요청 503은 예상 결과이며 기능 실패를 성공으로 바꾸지 않는다.

### 계획과 실제 실행 구분

2026-12-13의 실행 증거는 [테스트 기록](test-results.md)에 남겼다. 아래 결과는 구조 검사(S-T)에 해당한다. 기능분해표의 업무 검증 54건은 별도로 실행해야 한다.

| 검사 | 관찰한 결과 |
| --- | --- |
| 프런트엔드 | Windows, Node v26.13.0. 구문 검사와 HTTP 테스트 4건 통과. |
| 사용자 환경 | Python 3.15.2는 사용자 제공 정보다. Python315 실행 파일이 있으나 이 세션에서 직접 실행 권한이 거부됐다. 런처 목록만으로 미설치로 판정하지 않는다. |
| 별도 검증 환경 | Python 3.12.14·Pydantic 2.14.3으로 Python 파일 37개의 구문과 로컬 모듈 참조를 점검하고 구조 검사 3건을 통과했다. 이 결과로 3.15.2 호환성을 판정하지 않는다. |
| 미실행 | 의존성 다운로드도 연결 제한으로 실패했다. FastAPI 기동·API 검사 5건, 실제 AI·Gmail·연차 복합 시연·만료 삭제는 미검증이다. |

## 확인 필요 사항과 단계 판정

| 미정 사항 | 담당·확인 방법·시점 | 영향·진행 가능 범위 |
| --- | --- | --- |
| Python 3.15.2 실행·패키지 호환성 | 개발자 / 실제 PC의 가상환경에서 버전·의존성·pytest·서버 확인 / MVP 1단계 | 현재 자료와 자료형은 검토 가능하다. 이 버전에서 서버가 동작하는지 확인해야 한다. |
| 모델·MCP·공통 패키지 버전·Gmail 인증 | 강사·개발자 / 수업 결정과 접근 권한 확인 / 실제 연결 전 | 모의 시험과 실제 품질·발송 판정을 구분한다. |
| 시연 자료와 정답 | 사용자·개발자 / 가상 조항·필드 대조 / AI 품질 시험 전 | 시연 자료만 준비됐다. 실제 회사 규정의 검증은 범위 밖이다. |
| 앱 종료 중 정리·미완료 보관 기산점 | 사용자·강사 / 실행 환경·보관 정책 확인 / 삭제 구현 전 | 완료 요청의 30일 조건은 유지한다. |
| 실제 응답과 오류 계약 | 개발자 / 4.3의 차이를 검토 / API 구현 시 | 현재 미구현 응답과 업무 결과를 구분한다. |

- **판정**　구조 문서와 기능 매핑 검토는 통과했다. 실행 준비 상태는 **확인 필요**다.
- **근거**　요구사항 16개, 기능 27개, MVP 8단계와 검증 후보 54건을 모듈 및 API에 연결했다.
- **실행 검증**　Node HTTP 4건과 별도 Python 환경의 구조 검사 3건이 통과했다. Python 3.15.2와 FastAPI 및 실제 업무는 미검증이다.
- **남은 항목**　사용자 환경의 실행 확인, 기술·권한 결정, 본 업무 구현, 미완료 보관 정책과 상시 만료 정리 수단.
- **다음 권장 작업**　MVP 1단계의 실행 전제를 확인한 뒤 API 구현 요청 시 F-01·F-02·F-06의 요청 생성 → 상태 조회 → 추가 답변을 먼저 연결한다.

</details>
