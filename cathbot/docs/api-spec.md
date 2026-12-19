# 오피스챗봇 API 명세서

<!-- current-step8 -->
## 현재 기준 · STEP 8-6 · 2026-12-19

8000번 OpenAPI는 경로 11개, 작업 12개다. 8083의 POST /api/team-leave는 따로 집계한다. 아래 기존 예시에서 일정 없는 메일은 예전 승인 형식을 유지한다. 연차 공동 승인 시 calendar_result는 발송 확인 후 pending → unknown → registered 또는 failed로 바뀐다. 불확실하면 unknown을 유지한다. 같은 요청의 일정 복구에는 최신 revision이 필요하다.

[오류 수정 및 최신 검증 기록](step8-results.md) · [기능 추적표](reference/function-breakdown.md)

2026-12-19 · 로컬 1인 시연용 · v1.1 · [STEP 8-6 승인과 일정 복구](step8-delivery.md)

기준 문서는 [요구사항 정의서](reference/requirements-definition.md) v0.4, [기능분해표](reference/function-breakdown.md) v1.2, [MVP 계획](reference/mvp-plan.md) v1.1, [초기 구조](project-structure.md) v1.2다. 이 명세가 구조 단계의 501 응답을 갱신한다.

## 1. API 개요

현재 8000번 계약은 아래 표를 기준으로 한다. 하단의 9개 경로 표기는 캘린더 연결·복구를 추가하기 전의 단계별 기록이다.

| API 이름 | 기능 설명 | Method | Endpoint | 성공 상태 코드 | 실패 상태 코드 |
| --- | --- | --- | --- | --- | --- |
| 실행 상태 | 서버·로컬 처리·외부 연결 구분 | GET | /api/health | 200 | 500 |
| 양식 | 필수 6개 항목과 형식 | GET | /api/templates | 200 | 500 |
| 요청 생성 | R-01~R-12, F-01~F-18. 식별·규정 검색·작성·메일 준비 | POST | /api/requests | 200 | 404·422·500·502·503 |
| 상태 조회 | R-10~13, F-02·21·22. 요청별 결과 | GET | /api/requests/{request_id} | 200 | 404·409·500·502 |
| 보완 | R-02·11·12, F-06·08. 답변·수정·취소 | POST | /api/requests/{request_id}/responses | 200 | 404·409·422·500·502·503 |
| 보고서 | R-03, F-14. 등록된 HTML 확인 | GET | /api/artifacts/{artifact_id} | 200 | 404·409·500 |
| 메일 연결 | R-06, F-15. 지정 계정 권한 확인 | GET | /api/mail/connection | 200 | 500·502 |
| 본문 | R-06, F-17. 해당 요청의 검색 목록 안에서 선택 | GET | /api/requests/{request_id}/messages/{message_id} | 200 | 404·500·502·503 |
| 최종 확인 | R-07·08·13, F-19~21. 최신 초안 확인·수정·취소 | POST | /api/mail/drafts/{draft_id}/confirmation | 200 | 404·409·422·500·502·503 |
| 연결 상태 | R-22, F-33. 권한과 캘린더 소유 여부 확인 | GET | /api/calendar/connection | 200 | 500 |
| 계정 연결 | R-22, F-33. 8000번 로컬 화면에서 Google OAuth 시작 | POST | /api/calendar/connection | 200 | 403·409·503 |
| 일정 복구 | R-23, F-34. 발송 완료 후 일정만 확인·재등록 | POST | /api/requests/{request_id}/calendar | 200 | 404·409·422·500 |

연차 신청의 `leave_check`가 available이고 필수 정보가 모두 있으면 신청서를 만든다. 연차 발송 초안의 `draft.calendar`는 account, calendar_id, title, start, end를 포함한다. 사용자에게 표시되는 종료일은 포함한다. 메일과 일정을 함께 승인하려면 최신 초안 승인 요청에 `approve_calendar: true`가 필요하다. 캘린더 연결 요청은 같은 출처와 `X-Office-Connect: calendar` 헤더가 필요하다. 복구 요청은 `expected_revision`을 보낸다. 요청 상태가 partial이면 mail_result 및 calendar_result의 결과를 각각 확인한다. GET은 일정을 생성하지 않는다.

기본 주소는 http://127.0.0.1:8000 이다. 서버의 실제 업무 결과는 HTTP 코드와 함께 `status`로 판정한다. 발송 성공을 말하려면 Gmail 처리 ID가 있어야 한다.

## 2. Request Body

| 필드명 | 타입 | 필수 여부 | 설명 | 예시 |
| --- | --- | --- | --- | --- |
| text | string | 생성 필수 | 공백 제거 후 한 글자 이상 | 연차 규정을 알려줘 |
| conversation_id / template_id | string | 선택 | 기존 대화 식별값 / 등록 양식 | annual-leave |
| action | enum | 보완 필수 | answer, edit, cancel | answer |
| answer | string | answer 필수 | 보완할 답변 | 개인 일정 |
| edits | object | edit 필수 | 신청서 6개 키 또는 subject·body_text | {"requested_days":2} |
| expected_revision | integer | 보완 선택 | 화면이 읽은 변경 번호. 오래된 변경은 거부 | 1 |
| request_id / decision | string | 확인 필수 | 대상 요청과 confirm·edit·cancel 중 하나 | confirm |
| displayed_version / displayed_fingerprint | integer / string | 확인 필수 | 화면에서 본 초안의 버전과 지문 | 1 / 응답값 그대로 |

GET 요청에는 본문이 없다. 조회 시 `?review=true`는 발송 여부가 불명확한 건의 보낸편지함 근거를 확인한다. POST의 미정의 키와 작업에 맞지 않는 본문을 거부한다. 승인 키·인증 값·저장 경로는 입력받지 않는다.

```json
{
  "template_id": "annual-leave",
  "text": "연차 규정을 확인해서 연차신청서를 작성하고 담당자에게 메일로 보내줘. 시연팀 홍길동이고, 2026년 12월 21일부터 22일까지 2일이야. 메일 제목에 [연차시연-01]을 넣어줘."
}
```

## 3. Response Body

| 필드명 | 타입 | 설명 | 예시 |
| --- | --- | --- | --- |
| request_id / conversation_id / revision | string / string / integer | 요청과 대화 구분, 저장할 때 증가 | 응답에서 재사용 |
| status / summary | enum / string | 처리 상태와 다음 행동 | waiting_input |
| tasks / missing_fields | array | 단계·의존성·상태와 보완할 키 | reason |
| fields / citations | object / array | 입력값과 시연 문서의 조항별 근거 | DEMO-LEAVE 제1조 |
| artifacts | array | 파일 ID·버전·이름·열기 URL | /api/artifacts/{artifact_id} |
| draft | object 또는 null | 초안 ID·버전·지문과 수신자·제목·본문·첨부 | waiting_confirmation에서 확인 |
| mail_result / messages | object 또는 null / array | 발송 상태·처리 ID / 수신 목록 | unknown |
| completed_at / expires_at | datetime 또는 null | 전체 성공 시각과 30일 뒤 만료 | UTC |
| connected / capabilities | boolean / array | 연결 상태와 실제 허용 동작 | false / [] |

첫 응답의 주요 필드 예시는 다음과 같다. ID는 예시이며 실제 응답의 값을 이어 쓴다.

```json
{"request_id":"example","revision":1,"status":"waiting_input","missing_fields":["reason"],"summary":"신청 사유를 알려주세요."}
```

## 4. 예외 응답

| 상황 | 상태 코드 | 응답 메시지 |
| --- | --- | --- |
| 누락·공백·타입·추가 키 오류 | 422 | INVALID_REQUEST, 필드명과 오류 코드만 표시 |
| 미등록 양식·요청·파일·목록 밖 메일 | 404 | 대상 없음 |
| 이전 변경 번호·초안 불일치·종료된 요청 변경·첨부 변조 | 409 | 현재 상태를 다시 확인 |
| Gmail 인증 전·필요 권한 없음 | 503 | 연결 또는 권한 확인 |
| AI 사용 설정 후 공급자·모델·키 설정 불완전 | 503 | AI_UNAVAILABLE, AI 설정 확인 |
| OpenAI가 인증 거절(401)을 반환 | 502 | AI_AUTH_FAILED, AI_API_KEY 확인과 서버 재시작 안내 |
| 외부 요청 거부·통신 실패·응답 검증 실패 | 502 | 원문 없는 연동 실패 안내 |
| 예상하지 못한 내부 오류 | 500 | INTERNAL_ERROR |

기존 화면 계약에 맞춰 `error.code`, `error.message`, 필요한 경우 `error.fields`를 반환한다. 발송 시도 후 결과가 불명확하면 저장한 요청의 `needs_review`를 조회한다. 파일 생성 후 확정 실패는 `partial`이다. 응답 유실이나 보낸편지함 0건은 재발송 근거가 아니다.

## 5. 관련 파일

| 역할 | 파일 경로 |
| --- | --- |
| Router | backend/app/api/routes/ |
| Schema | backend/app/api/schemas/, backend/app/models/contracts.py |
| Service | backend/app/services/workflow.py, reports.py, mail_delivery.py, retention.py |
| 보관·외부 연결 | backend/app/repositories/state.py, backend/app/integrations/gmail.py |
| 테스트 | backend/tests/, frontend/tests/, [실행 기록](api-test-results.md) |

## 6. Swagger 테스트

| 항목 | 내용 |
| --- | --- |
| Swagger URL | http://127.0.0.1:8000/docs |
| 테스트 입력 | 요청 생성에서 Try it out을 선택하고 2절 JSON을 Execute한다. |
| 기대 결과 | 사유만 요청한다. 같은 요청의 responses에 아래 보완 JSON을 보내면 HTML과 초안이 생긴다. |
| 수정 | responses에 아래 수정 JSON을 전달한다. 초안 버전이 바뀌고 기존 첨부는 유지된다. |
| 종료 | 최신 draft_id로 confirmation을 열고 아래 취소 JSON의 예시 값을 최신 응답으로 바꿔 전달한다. 실제 발송은 하지 않는다. |
| 오류 | 공백 text는 422, 잘못된 ID는 404, 이전 초안의 취소·확인은 409다. |

```json
{"action":"answer","answer":"개인 일정","expected_revision":1}
```

```json
{"action":"edit","edits":{"subject":"[연차시연-01] 연차 신청"}}
```

```json
{"decision":"cancel","request_id":"example","displayed_version":2,"displayed_fingerprint":"replace-with-latest-fingerprint"}
```

## 업로드 API (파일이 필요한 실습에서만 사용)

해당 없음. 서버가 직접 만든 HTML만 파일 ID로 제공한다. 사용자 파일 업로드·임의 첨부·경로 입력을 허용하지 않는다.

## 텍스트 API 예제 계약

`{"text":"연차신청서에 어떤 정보를 적나요?"}`는 검증한 답변을 `summary`에, 시연 문서 제1조 원문과 출처를 `citations`에 반환한다. STEP 1부터 OpenAI 설정 시 Policy Agent가 조항과 답변을 제안받아 검증한다. 근거 부족·충돌·인용 불일치는 `unresolved`와 담당자 안내로 표시한다. 단독 요청은 안내로 종료하고 의존 작업이 있으면 `waiting_input`과 `policy_question`을 반환한다. 발송 결정은 별도의 최종 확인 경로에서만 받는다.

STEP 2에서 `POST /api/requests`의 연차신청서 요청은 `fields`에 검증된 값, `missing_fields`에 보완할 키를 반환한다. 누락이나 오류가 있으면 `waiting_input` 상태로 같은 요청의 `/responses`에서 이어간다. 유효한 6개 항목을 확보하면 `artifacts`로 기존 HTML 조회 주소를 제공한다. 내부 구조화 출력 `ReportDraft`는 공개 응답에 추가하지 않는다.

`GET /api/health`는 외부 호출 없이 현재 서버 프로세스에서 Policy Agent 또는 Report Agent 중 하나라도 해당 Agent의 최근 구조화 응답 수신에 성공했으면 `ai_connected=true`를 표시한다. 최초 상태는 false다. 개별 요청의 검증 여부는 업무 응답에서 확인한다.

### STEP 3-1 모의 메일 조회

`GMAIL_ADAPTER=mock`에서 `POST /api/requests`에 `{"text":"지난주에 홍길동에게 받은 연차 관련 메일을 찾아줘"}`를 보낸다. 200 응답의 `applied_filter`에 적용 조건, `messages`에 최신순 최대 10건, `truncated`에 추가 결과 유무가 담긴다. 전체 본문은 목록에서 선택한 뒤 `GET /api/requests/{request_id}/messages/{message_id}`로 읽는다. 해당 요청 목록 밖의 ID는 404다.

조건 오류는 200과 `waiting_input`, `missing_fields=["search"]`로 반환한다. 같은 요청의 `/responses`에 전체 조건을 다시 보낸다. 검색 결과 없음은 성공과 빈 목록, 권한 오류는 503이다. [실행 증거](step3-1-test-results.md)를 참고한다.

### STEP 4 메일 초안과 승인

공개 경로 9개를 유지한다. 내부 AI 출력은 `subject`와 `body_text`만 허용한다. 설정 누락은 503, 응답 형식 위반·시간 초과는 502로 종료한다.

1. `POST /api/requests`에 `{"text":"담당자에게 회의 일정을 묻는 메일을 작성해줘."}`를 보내면 200과 `waiting_confirmation` 상태의 초안 v1을 받는다.
2. `POST /api/requests/{request_id}/responses`에 `{"action":"edit","expected_revision":1,"edits":{"subject":"회의 일정 재문의"}}`를 보낸다. revision은 직전 응답값으로 교체한다. 새 미리보기의 버전과 지문을 사용한다.
3. `POST /api/mail/drafts/{draft_id}/confirmation`에 request_id, displayed_version, displayed_fingerprint와 decision을 보낸다. cancel은 취소, confirm은 승인이다. 구버전은 409다. 같은 승인에 이미 발송 기록이 있으면 현재 상태를 반환한다.
4. 발송 응답이 끊기면 원래 요청을 조회한다. `needs_review`에서는 `GET /api/requests/{request_id}?review=true`로 기존 발송 결과만 대조한다. 증거가 없으면 미확인 상태를 유지한다.

[모의 검증 결과](step4-test-results.md)에서 실제 HTTP 상태와 발송 횟수를 확인할 수 있다.

### STEP 5 업무 분류

공개 API 9개와 응답 필드를 유지한다. `POST /api/requests`의 text와 template_id만 분류에 사용한다. 내부 Proposal은 공개 응답에 추가하지 않는다.

- 모호하거나 순서·의존성 검증에 실패하면 200, waiting_input, missing_fields=["intent"], tasks=[]를 반환한다. 같은 요청의 /responses에 action=answer, answer와 최신 expected_revision을 전달한다.
- 허용하지 않은 작업 종류·추가 필드 또는 AI 시간 초과는 502, AI 설정 누락은 503이다. 실패하면 업무를 실행하지 않는다.
- 정상 계획은 기존 tasks에 표시한다. mail_send는 초안 검토에서 멈추며 최종 승인은 STEP 4의 confirmation 경로만 사용한다.

[분류 검증 기록](step5-test-results.md)

### STEP 6-1 재시작과 발송 결과 확인

기존 9개 공개 경로를 유지한다. 같은 SQLite와 HTML 저장소를 사용하는 서버에서 기존 요청 ID로 `GET /api/requests/{request_id}`를 호출한다. 입력 대기 중이면 최신 revision으로 답변하고, 확인 대기 중이면 복원된 제목·본문·첨부와 버전·지문을 다시 확인한다. 과거 답변이나 구버전 승인은 409다.

발송 확인 요청이 502이면 먼저 기존 요청을 조회한다. 세부 판정은 [통합 검사 결과](step6-1-test-results.md)를 참고한다.

| 조회 결과 | 의미 | 다음 동작 |
| --- | --- | --- |
| partial / failed | 신청서 저장 완료, 발송 거절 확정 | 저장 파일을 열 수 있다. 동일 승인을 반복해도 다시 보내지 않는다. |
| needs_review / unknown | 응답 유실 등으로 발송 결과 불명 | 기존 요청에 ?review=true로 조회한다. 증거가 없으면 확인 대기를 유지한다. |
| succeeded / sent | 제공자 처리 ID 확인 | 같은 승인에 기존 처리 결과를 반환한다. |

## STEP 6-3-2 조회 전용 실행

[전용 서버](../backend/verify_gmail_read.py)는 8077 포트에서 기존 9개 경로와 응답 형식을 유지한다. `GET /api/mail/connection`의 연결 성공 응답은 `connected=true`, `capabilities=["read"]`다. 이 값은 서버에서 허용하는 기능을 뜻한다. 저장된 OAuth 권한은 변경하지 않는다.

검색 시 받은편지함의 ID, 수신 시각, 발신자와 제목을 요청한다. 목록의 `to`는 빈 배열, `snippet`은 빈 문자열이다. 해당 요청의 목록 안에서 선택한 본문만 별도로 조회한다. 목록 밖 ID는 404, 발송 승인은 503으로 거부한다. [검증 결과](step6-3-2-test-results.md)

## STEP 6-3-3 본인 발송 검증

[전용 실행 파일](../backend/verify_gmail_send.py)은 8078 포트에서 기존 9개 경로와 JSON 계약을 유지한다. 연결 응답의 추가 헤더 `X-Office-Self-Test: 1`로 화면의 본인 발송 확인란을 표시한다. 이 서버의 POST는 브라우저의 동일 출처, 요청 출처 URL과 루트 화면 참조 정보를 확인하며 조건에 맞지 않으면 403으로 거부한다. 일반 서버와 조회 서버에는 이 제한을 추가하지 않는다.

수신자를 지정 Gmail 계정으로 고정하고, 승인 시 최신 버전·내용 지문·첨부와 계정 일치를 검증한다. 중복 방지는 같은 초안 버전 기준이다. 새 요청은 별도 발송 건이므로 결과 확인에 사용하지 않는다. [테스트 결과](step6-3-3-test-results.md)

## STEP 6-2 실제 OpenAI 검증

[8076 전용 서버](../backend/verify_openai.py)는 기존 9개 경로와 JSON 형식을 유지한다. `GET /api/mail/connection`은 모의 수신함에서 `connected=false`, 빈 권한 목록을 반환한다. 전용 서버만 추가 응답 헤더 `X-Office-OpenAI-Test: 1`을 제공한다. 이 헤더는 화면의 모드 표시용이다. 유료 요청을 유도하는 다른 웹 출처를 차단하기 위해 이 서버의 POST에는 `Origin: http://127.0.0.1:8076`이 필요하며 불일치 시 403이다.

초기 상태 조회는 모델을 호출하지 않는다. 실제 호출과 업무 검증 결과는 [STEP 6-2 결과서](step6-2-test-results.md)에 정리했다.

## STEP 6-4 · 통합 검증

8079는 기존 9개 경로를 사용한다. `GET /api/mail/connection`은 본인 발송 표시와 함께 `X-Office-Integration` 헤더에 준비한 요청 ID를 반환한다. 화면은 그 ID로 상태를 조회한다. 8079의 POST는 같은 출처의 루트 화면에서 해당 요청의 제목·본문 수정과 최종 승인·취소만 허용한다. 다른 업무 생성은 403이다. 8078의 AI 비활성 설정은 유지한다.

연차신청서가 있는 실제 메일은 일반 텍스트 본문, 문안과 신청서를 함께 표시하는 HTML 본문, 원본 HTML 첨부 한 개를 제공한다. [실제 Gmail 대조 결과](step6-4-test-results.md)를 참조한다.

## 확인 필요 사항과 단계 판정

[실행 안내](../README.md)에서 인증 없이 시작하는 순서와 추후의 OAuth 절차를 분리했다. 상태 확인 요청은 외부 인증을 시도하지 않는다. 실제 계정과 권한은 `GET /api/mail/connection`의 응답으로 판별한다. 현재 Gmail 인터페이스는 [Google Gmail API 발송 규격](https://developers.google.com/workspace/gmail/api/guides/sending)에 맞춘 MIME을 사용한다.

- **문서·서비스 검토 통과**　9개 경로 및 정상·오류·종료 사례를 대조했다. SQLite의 변경 번호를 이용한 선점과 파일 지문, 결과 불명 시 재발송 금지를 독립적으로 검증했다.
- **로컬 실행 검증 통과**　Python 3.15.2에서 기존 FastAPI 9건과 규정 질문 보완 회귀 검사 1건을 통과했다. 실제 서버의 Swagger UI와 업무 화면도 확인했다. Gmail 인증·발송과 외부 AI 연결은 제외했다.
- **STEP 1 실행 통과**　기존 공개 경로와 응답 필드를 유지했다. [규정 질의응답 검증](step1-test-results.md)에 실제 AI 응답과 모의 오류 결과를 기록했다.
- **STEP 2 실행 통과**　[신청서 검증](step2-test-results.md)에서 실제 항목 추출, 동일 요청 보완, 부적절한 입력 차단과 HTML 조회를 확인했다.
- **남은 항목**　강사의 모델·MCP 선정, 앱 종료 중 만료 처리 환경과 미완료 업무의 보관 기준은 미정이다. 상세 실행 기록은 [API 검증 결과](api-test-results.md)에 있다.
