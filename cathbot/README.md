# 오피스챗봇 · 업무 API

[저장소 실행 안내](../README.md) · [설치 안내 PDF](../발표자료/오피스챗봇_설치실행_가이드.pdf) · [편집용 Word](../발표자료/오피스챗봇_설치실행_가이드.docx) · [발표자료 16장](../발표자료/오피스챗봇_멀티에이전트_LangGraph.pptx) · [시연 영상 56초](../발표자료/오피스챗봇_실시간시연.mp4)

<!-- current-step8 -->
**STEP 8-6 검증 통과 (2026-12-19)**　연차 분류 수정 후 자동 검사 275건(백엔드 266건, 화면 9건)을 통과했다. 실계정 검증에서는 사용자가 8000번 화면에서 직접 승인한 뒤 Gmail 발송과 본인 수신, 첨부 1개의 원본 일치, 12월 23~24일 비공개 종일 일정 1건을 확인했다.

[최신 테스트와 재실행 명령](docs/step8-results.md) · [시연 예문](docs/class-demo-8000.md) · [설계 기준](docs/reference/requirements-definition.md). 기존 설치에서 업데이트할 때는 backend 가상환경에 requirements.txt를 다시 설치해 LangGraph를 포함한다.

**STEP 8-6**　[8000번 업무 화면](http://127.0.0.1:8000/) → Google 캘린더 연결 → 12월 23~24일 신청 → 메일과 종일 일정 검토. **최종 승인하면 실제 메일이 발송되고 일정이 등록된다.** 검토만 할 때는 발송과 등록 취소를 누른다. [연결과 복구 안내](docs/step8-delivery.md) · [수업 이미지](docs/step8-delivery.png)

**STEP 8-4~8-5**　[8000번 업무 화면](http://127.0.0.1:8000/)의 ‘연차 신청 실습’에서 AI개발팀의 가상 일정을 조회하고 신청 가능 여부를 자동 판정한다. [실습 안내와 검증 기록](docs/step8-staffing.md) · [공유용 그림](docs/step8-staffing.png)

**STEP 8-1~8-3**　[8083번 조회 전용 화면](http://127.0.0.1:8083/) · [실행 방법과 테스트 기록](docs/step8-team-leave.md). 8000번은 이 서버를 따로 실행하지 않아도 동작한다.

연차 규정을 확인하고 같은 대화에서 신청서를 작성한다. 지정 폴더에 저장된 HTML을 열고, 메일 미리보기를 수정하거나 취소할 수 있다. 실제 Gmail 사용에는 별도 계정 인증과 최신 초안에 대한 최종 확인이 필요하다.

[API 명세](docs/api-spec.md) · [API 검증 기록](docs/api-test-results.md) · [MVP 계획](docs/reference/mvp-plan.md) · [구조 설계 당시의 기록](docs/project-structure.md)

[AI 공통 기술과 Agent별 구현 계획](docs/agent-implementation-plan.md) · [Workflow 설계서](docs/agent-workflow.md)

[통합 테스트 시나리오와 판정표](docs/test-scenarios.md)에서 A01~A06을 따라 하면 실제 메일을 보내지 않고 연차 신청부터 발송 결과 확인까지 연습할 수 있다.

**2026-12-13 · 실제 연동 검증 완료**　OpenAI로 시연 메일을 검색하고 연차 초안을 준비했다. 사용자가 직접 승인한 메일 한 통의 수신과 첨부를 확인했다. [STEP 6-4 결과](docs/step6-4-test-results.md) · [STEP 7 결과](docs/step7-test-results.md) · [최종 보고서](docs/final-report.md)

## 이 PC에서 평소 사용하기

기존 가상환경, 로컬 설정과 본인 OAuth가 준비된 경우 새 PowerShell에서 프로젝트 루트를 기준으로 실행한다. 처음 설치할 때는 아래 설치 순서와 Gmail 최초 인증 절차를 따른다.

~~~powershell
Set-Location cathbot/backend
$env:AI_PROVIDER = 'openai'
$env:GMAIL_ADAPTER = 'oauth'
$env:CALENDAR_ADAPTER = 'oauth'
./.venv/Scripts/python.exe -B -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log
~~~

[업무 화면](http://127.0.0.1:8000/)에서 **Gmail 연결됨**을 확인한다. “최근 받은 [연차시연-01] 메일을 찾아줘”로 목록을 검색하고 원하는 항목을 선택한다. 모델은 입력한 문장에서 검색 조건을 추출한다. 선택한 메일 본문은 Gmail에서 직접 가져온다. 업무 입력에 API 비용이 발생할 수 있다. 테스트에는 가상 정보만 사용한다.

메일은 받는 사람과 내용, 첨부를 검토한 뒤 확인란을 체크하고 **최종 확인 후 발송**을 눌러야 전송된다. 제목과 본문 수정 후에는 다시 확인한다. 결과가 불명확하면 기존 요청에서 상태를 먼저 조회한다. 종료는 Ctrl+C다.

**OpenAI 인증 오류가 뜰 때**　Gmail 연결 확인은 OpenAI 키를 검사하지 않는다. `AI_AUTH_FAILED`가 표시되면 화면 공유를 멈추고 `cathbot/.env`의 `AI_API_KEY`를 확인한다. 같은 이름의 시스템 또는 PowerShell 환경 변수가 있으면 해당 값이 우선한다. 유효한 키로 교체한 뒤 8000번 서버를 종료하고 위 명령으로 다시 시작한다. “연차 신청 규정을 알려줘”로 답변과 근거를 확인한다. 키를 채팅이나 로그에 붙여 넣지 않는다.

## 실행 순서

Windows PC의 Python 3.15.2를 기준으로 한다. PowerShell에서 `cathbot` 폴더를 열고 다음 명령을 실행한다. 전용 가상환경과 패키지를 준비하고 백엔드 검사를 실행한다. Gmail 인증이나 실제 발송은 수행하지 않는다.

~~~powershell
./backend/verify-api.ps1
~~~

Python을 다른 위치에 설치했다면 `-PythonPath`에 해당 실행 파일의 경로를 지정한다. 기존 가상환경과 버전이 다르면 중단한다. 스크립트를 쓰지 않을 때는 다음 순서로 직접 확인할 수 있다.

<details>
<summary>PowerShell 수동 설치 및 테스트</summary>

~~~powershell
$python = Join-Path $env:LOCALAPPDATA 'Programs\Python\Python315\python.exe'
$venv = './backend/.venv/Scripts/python.exe'
if (-not (Test-Path -LiteralPath $python -PathType Leaf)) { throw 'Python 실행 경로를 확인하세요.' }
$version = & $python -c "import platform; print(platform.python_version())"
if ($LASTEXITCODE -ne 0 -or $version -ne '3.15.2') { throw "Python 3.15.2 실행을 확인하세요. 감지한 버전 $version" }
if (-not (Test-Path -LiteralPath './backend/.venv')) {
    & $python -m venv backend/.venv
    if ($LASTEXITCODE -ne 0) { throw '가상환경을 생성하지 못했습니다.' }
}
if (-not (Test-Path -LiteralPath $venv -PathType Leaf)) { throw '기존 가상환경의 경로를 확인하세요.' }
$active = & $venv -c "import platform; print(platform.python_version())"
if ($LASTEXITCODE -ne 0 -or $active -ne '3.15.2') { throw "기존 가상환경의 버전을 확인하세요. 감지한 버전 $active" }
& $venv --version
& $venv -m pip install -r backend/requirements-dev.txt
if ($LASTEXITCODE -ne 0) { throw '패키지 설치 오류를 확인하세요.' }
& $venv -m pip check
if ($LASTEXITCODE -ne 0) { throw '패키지 의존성을 확인하세요.' }
Set-Location backend
./.venv/Scripts/python.exe -m pytest -q
~~~

</details>

설치·검증 성공 후 `cathbot`에서 아래 명령으로 서버를 시작한다.

~~~powershell
Set-Location backend
$env:AI_PROVIDER = 'disabled'
$env:GMAIL_ADAPTER = 'disabled'
./.venv/Scripts/python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
~~~

[업무 대화 화면](http://127.0.0.1:8000/)과 [Swagger UI](http://127.0.0.1:8000/docs)를 연다. FastAPI가 화면도 제공한다. 직접 동작을 확인하는 동안에는 외부에서 접속할 수 있도록 서버를 공개하지 않는다. 현재 시연은 로그인과 사용자별 권한이 없는 로컬 1인용이다.

## 첫 시연

1. 양식을 비워 두고 “연차신청서에 어떤 정보를 적나요?”를 보낸다. 답변 아래 **근거**를 펼쳐 제1조와 필수 항목 6개를 확인한다. OpenAI 설정이 활성화되면 규정 질문에 API 요금이 발생할 수 있다. 시연용 문장만 사용한다.
2. 화면에서 연차 복합 요청 예문을 넣고 요청을 보낸다. 사유만 빠져 있어야 한다.
3. “개인 일정”이라고 답하고 신청서를 연다. 날짜·신청 일수·사유를 대조한다.
4. 메일 제목이나 본문을 바꾸고 다시 확인한다. 초안 버전이 바뀌어도 신청서 버전은 유지된다.
5. 이번 시연에서는 **발송 취소**로 마친다. Gmail 인증 전에는 발송 버튼이 비활성화된다.

초기 파일과 예시는 [연차신청서](backend/data/templates/annual-leave.json), [가상 연차 규정](backend/data/policies/annual-leave.demo.json)에 있다. 원문이나 템플릿을 바꾸면 관련 검증 자료도 갱신한다.

## 구성과 설정

| 위치 | 역할 |
| --- | --- |
| frontend/src | 대화 입력, 같은 요청의 답변·수정·상태 조회, 미리보기, 확인·취소 |
| backend/app/api | FastAPI 라우터와 Pydantic 입력·공개 응답 계약 |
| backend/app/agents | 규정 질의응답, 신청 정보 추출, 메일 검색 조건 해석과 초안 작성, AI 업무 분류와 서버 검증 |
| backend/app/services | 요청 상태 전이, HTML, 발송 선점, 보관 처리 |
| backend/app/integrations | Gmail API·OAuth 2.0 모듈, OpenAI Responses API 공통 연결과 단독 검사 |
| backend/app/repositories | SQLite 요청·소유 파일 참조 및 시연 문서 로드 |
| backend/tests, frontend/tests | 외부 호출 없는 자동 검사와 API 계약 검사 |

기본 시연은 별도의 환경 설정이 없어도 가능하다. 설정을 바꿀 때만 `cathbot/.env.example`을 참고해 로컬의 `cathbot/.env`를 만든다. 인증값은 대화, 소스, 보고서와 테스트 로그에 입력하지 않는다.

| 이름 | 동작 |
| --- | --- |
| REPORTS_DIR / RUNTIME_DIR | cathbot 기준 기본 위치는 각각 ../saved_rule 및 backend/data/runtime이다. |
| CONTACT_NAME / CONTACT_EMAIL / GMAIL_ACCOUNT | 고정 담당자와 지정 조회·발신 계정이다. 시연에서는 같은 Gmail 주소를 사용한다. |
| CALENDAR_ADAPTER | Gmail과 함께 oauth로 설정해 별도 동의를 진행한다. disabled는 캘린더 연결을 끈다. |
| GMAIL_ADAPTER / GMAIL_CLIENT_JSON | 기본 미연결. mock은 모의 수신함, oauth는 인증 후 일반 사용, oauth_readonly는 기존 인증을 이용한 조회 전용 실행이다. |
| CALENDAR_ADAPTER | 일반 Gmail OAuth 서버에서는 기본값 oauth. 캘린더를 제외한 기존 메일 실습은 disabled로 지정한다. Gmail 조회 전용·모의 서버에서는 캘린더를 사용하지 않는다. |
| AI_PROVIDER / AI_MODEL / AI_API_KEY | 업무 분류, 규정 검색, 신청 정보와 메일 검색 조건 추출, 메일 제목·본문 생성에 사용한다. 키는 백엔드에서만 읽는다. |
| RETENTION_DAYS | 확정된 30일 정책 안내용이다. 현재 완료 시각부터 30일로 고정한다. |

## STEP 0 · OpenAI 연결 확인

서버 시작, 상태 조회와 자동 테스트는 OpenAI를 호출하지 않는다. 아래 명령은 `cathbot/backend`에서 실행한다.

1. [설정 예시](.env.example)의 AI 항목을 참고해 `cathbot/.env`에 `AI_PROVIDER`는 `openai`, `AI_MODEL`은 사용할 수 있는 모델명, `AI_API_KEY`는 본인 키를 지정한다. 기존 시스템 환경변수가 있으면 그 값이 우선한다. 예시 파일에는 키를 넣지 않는다.
2. 외부 통신 없이 검증하려면 `./.venv/Scripts/python.exe -m pytest -q tests/test_ai_gateway.py`를 실행한다.
3. **실제 연결 검사에는 API 요금이 발생할 수 있다.** 필요할 때만 `./.venv/Scripts/python.exe -m app.integrations.check_ai`를 실행한다. 고정 문장 “연차 신청 항목을 알려줘”를 분류하며 재시도하지 않는다. 정상 출력은 `PASS Responses API structured output: policy_search attempts=1`이다.

실패 시 [STEP 0 결과와 오류별 조치](docs/step0-test-results.md)를 참고한다. 단독 검사는 서버 상태를 변경하지 않는다.

## STEP 1 · 규정 질문 시연

기존 설정으로 서버를 시작한 뒤 [업무 대화](http://127.0.0.1:8000/)에서 양식을 선택하지 않고 질문한다. 일반적인 규정 질문은 질문과 시연 조항이 OpenAI로 전달되므로 개인정보를 입력하지 않는다. 외부 호출을 끄려면 서버 실행 전 PowerShell에서 `$env:AI_PROVIDER = 'disabled'`를 지정한다. 이 경우 근거 답변에 ‘로컬 시연’이 표시된다.

| 질문 | 확인할 결과 |
| --- | --- |
| 연차신청서를 작성하려면 어떤 정보가 필요해? | 문서 작성 없이 제1조의 6개 항목을 안내한다. 근거를 펼치면 원문, 문서 ID, 조항, 버전이 보인다. |
| 연차 규정상 시작일과 종료일이 같은 날이어도 되나요? | 제2조의 동일 날짜 허용과 1 이상의 정수 조건을 안내한다. |
| 남은 연차가 며칠이야? | AI 호출 없이 확인 불가와 담당자 문의를 안내한다. |

[상태 조회](http://127.0.0.1:8000/api/health)의 `ai_connected`는 서버 시작 시 false이며 규정 또는 신청서 중 한 곳이라도 해당 Agent의 최근 AI 호출이 성공했으면 true다. 개별 요청은 화면 결과와 오류로 판정한다. 503이면 AI 설정과 서버 재시작 여부, 502이면 외부 연결과 응답 오류를 확인한다. [STEP 1 검증 기록](docs/step1-test-results.md)에 충돌 시험과 실행 명령을 정리했다.

## STEP 2 · 연차신청서 시연

기존 서버가 실행 중이면 Ctrl+C로 종료한 후 위의 실행 순서에 따라 다시 시작한다. OpenAI를 활성화하면 신청 문장과 일부 보완 답변이 외부로 전달되며 호출 비용이 발생할 수 있다. **가상의 이름과 사유만 입력한다.**

1. [업무 대화](http://127.0.0.1:8000/)에서 **보고서 작성**을 누른다. 예문이 입력되면 **요청 보내기**를 누른다.
2. “시연팀 홍길동이고 2026년 12월 21일부터 22일까지 2일 연차신청서를 작성해줘.”에 대해 **신청 정보 5 / 6**과 “신청 사유를 알려주세요.”가 표시되는지 확인한다.
3. 같은 입력란에 “개인 일정”을 입력하고 **답변 보내기**를 누른다. **신청서 열기**에서 여섯 항목을 대조한다. 기본 저장 폴더는 프로젝트 루트의 `saved_rule`이다.
4. **새 요청**을 누르고 예문에서 “2일”을 빼고 입력한다. 신청 일수를 물으면 “0.5일”로 재질문을 확인한 후 “2일”로 보완한다. 종료일이 시작일보다 이른 경우에는 올바른 종료일을 다시 입력한다.

날짜는 연도를 포함해 입력한다. “내일”과 같은 상대 날짜는 추정하지 않는다. 신청 일수는 사용자가 명시한 1 이상의 정수를 사용한다. 휴일이나 잔여 연차를 계산하지 않는다. [STEP 2 검증 기록](docs/step2-test-results.md)에 실제 응답과 오류별 처리 결과를 정리했다.

## STEP 3-1 · 모의 수신함 시연

새 PowerShell에서 `cathbot` 폴더를 기준으로 실행한다. 아래 설정은 이 터미널에서만 적용된다. 실제 Gmail과 외부 AI 호출을 끄고 임시 폴더에 요청을 기록한다.

~~~powershell
Set-Location backend
$env:GMAIL_ADAPTER = 'mock'
$env:AI_PROVIDER = 'disabled'
$env:PYTHON_DOTENV_DISABLED = '1'
$env:RUNTIME_DIR = Join-Path ([IO.Path]::GetTempPath()) ([guid]::NewGuid().ToString())
$env:REPORTS_DIR = Join-Path $env:RUNTIME_DIR 'reports'
./.venv/Scripts/python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8073 --no-access-log
~~~

1. [업무 화면](http://127.0.0.1:8073/)에서 **메일 조회 → 요청 보내기**를 누른다. 상단의 Gmail 미연결은 정상이다. 결과에는 모의 수신함 표시가 있어야 한다.
2. 지난주 홍길동의 연차 메일 두 건 중 **인수인계 확인**을 눌러 본문을 읽는다. 지난주는 한국 시간 기준 직전 월요일부터 일요일까지다.
3. **새 요청**에서 “2월 30일 받은 메일 찾아줘”를 입력한다. 답변 대기 상태에서 “오늘 받은 연차 메일을 찾아줘”로 보완하면 연차 접수 한 건이 나타난다.
4. Ctrl+C로 종료하고 터미널을 닫는다. 모의 자료의 날짜는 서버 시작 시 정해지므로 날짜가 바뀌면 다시 시작한다.

## STEP 4 · 메일 초안과 승인 시연

새 PowerShell에서 `cathbot` 폴더를 기준으로 실행한다. 아래 [시연 서버](backend/tests/demo_mail.py)는 임시 폴더와 가상 계정, 고정된 예시 문안만 사용한다. STEP 3-1의 읽기 전용 수신함과 별도로 실행한다.

~~~powershell
Set-Location backend
$env:PYTHON_DOTENV_DISABLED = '1'
$env:GMAIL_ADAPTER = 'disabled'
$env:AI_PROVIDER = 'disabled'
./.venv/Scripts/python.exe -m uvicorn demo_mail:create_app --factory --app-dir tests --host 127.0.0.1 --port 8074 --no-access-log
~~~

[시연 화면](http://127.0.0.1:8074/) 상단에 **모의 발송 전용 · 실제 전송 없음**이 표시되는지 확인한다. 일반 서버에서 실제 발송 버튼을 누르면 인증된 계정으로 전송될 수 있다.

1. “담당자에게 회의 일정을 묻는 메일을 작성해줘.”를 입력한다. 수신자, 초안 v1, 제목, 본문, 첨부 없음을 확인한다.
2. **제목·본문 수정**에서 제목을 “회의 일정 재문의”로 변경한다. 발송 버튼이 잠긴다. **수정 후 다시 확인**으로 v2를 검토하고 **최종 확인 후 모의 발송**을 누른다. 첫 모의 처리 ID는 demo-1이다.
3. **새 요청**에서 같은 문장을 입력하고 **발송 취소**를 누른다. 취소 메시지를 확인한다.
4. **새 요청**에서 아래 예문을 그대로 입력한다.

   > [응답유실] 담당자에게 회의 일정을 묻는 메일을 작성해줘.

   모의 발송 후 결과 확인 필요가 표시되면 **모의 결과 확인**을 누른다. 기존 처리 ID demo-2로 완료되며 재발송하지 않는다.
5. Ctrl+C로 시연 서버를 종료한다. 실패 시 서버 터미널과 브라우저 네트워크의 HTTP 상태를 확인한다. 4번의 502는 의도적으로 응답을 끊은 결과다.

일반 서버는 AI가 활성화되면 단독 요청의 전달 목적 또는 연차신청서의 검증된 6개 항목을 외부 모델에 보낸다. 시연용 정보만 사용한다. 호출 요금이 발생할 수 있다. AI를 끄면 기존 규칙으로 초안을 작성한다. 직접 수정한 문안은 AI에 다시 보내지 않는다.

## STEP 5 · Orchestrator 업무 분류 시연

새 PowerShell에서 cathbot 폴더를 기준으로 실행한다. 시연 서버는 기존 규칙으로 모의 계획을 만들어 서버 검증과 업무 흐름을 재현한다. 일반 서버에서 AI를 켜면 분류 시 요청 원문과 선택 양식 ID가 외부 모델로 전달되며 비용이 발생할 수 있다.

~~~powershell
Set-Location backend
$env:PYTHON_DOTENV_DISABLED = '1'
$env:GMAIL_ADAPTER = 'disabled'
$env:AI_PROVIDER = 'disabled'
./.venv/Scripts/python.exe -m uvicorn demo_mail:create_planner_app --factory --app-dir tests --host 127.0.0.1 --port 8075 --no-access-log
~~~

1. [시연 화면](http://127.0.0.1:8075/) 상단의 **모의 발송 전용**을 확인한다. “알아서 처리해” → “연차 신청 규정을 알려줘” 순서로 입력해 재질문과 규정 답변을 확인한다.
2. 새 요청에서 “[순서오류] 연차 규정을 확인해서 연차신청서를 작성하고 담당자에게 메일로 보내줘”를 입력하면 뒤집힌 계획이 차단되어 업무 종류를 다시 묻는다.
3. 새 요청에서 **연차 규정 확인부터 메일 작성까지 예문 넣기**를 누르고 전송한다. 사유에 “개인 일정”을 답하고 첨부와 문안을 검토한다. 최종 모의 승인 후 세 단계 완료와 처리 ID를 확인한다. Ctrl+C로 종료한다.

[STEP 5 결과와 자동 검사 방법](docs/step5-test-results.md)

## STEP 6-1 · 통합 안정성 검사

[실행 명령과 결과](docs/step6-1-test-results.md) · [시나리오 A](docs/step0-5-demo-scenarios.md)

신규 검사만 실행하려면 새 PowerShell에서 cathbot 폴더를 기준으로 아래 명령을 사용한다. 테스트가 로컬 임의 포트에서 서버를 네 번 기동하고 매번 종료한다. 외부 모델·메일은 모의 도구로 대체한다.

~~~powershell
Set-Location backend
$env:PYTHON_DOTENV_DISABLED = '1'
$env:AI_PROVIDER = 'disabled'
$env:GMAIL_ADAPTER = 'disabled'
./.venv/Scripts/python.exe -m pytest tests/test_step6_integration.py -v -W error -p no:cacheprovider --tb=short
~~~

기대 결과는 6건 통과다. 서버 프로세스가 바뀌어도 동일한 SQLite와 HTML 저장소를 유지하면 요청 ID로 상태를 조회할 수 있다. 브라우저를 닫았다 열면 이전 대화가 자동으로 복원되는 기능은 이번 검사 범위에 없다. 8075 시연 서버는 매번 새 임시 저장소를 사용한다.

## STEP 6-2 · 실제 OpenAI 검증

**[실제 모델 5개 시나리오 검증 통과](docs/step6-2-test-results.md)** · 최초 검증에서 OpenAI 11회 호출, 입력 3,925토큰·출력 512토큰. 실제 Gmail 사용 0회. 사용자 시연에서 발견한 성명·소속 결합 오류를 수정하고 회귀 검사 5건을 추가해 총 214건이 통과했다. 테스트 요청은 OpenAI에 전송되며 추가 비용이 발생할 수 있다.

1. 기존 STEP 0 설정을 확인한다. 로컬 cathbot/.env에 AI_PROVIDER, AI_MODEL, AI_API_KEY를 설정하고 대화·화면 캡처·로그에 키를 남기지 않는다. 업무 원문과 시연용 규정, 신청 정보 등이 전송될 수 있으므로 가상 자료만 쓴다.
2. 이미 8076 서버가 실행 중이면 3번으로 이동한다. 다시 시작할 때는 새 PowerShell의 cathbot 폴더에서 [전용 서버](backend/verify_openai.py)를 실행한다. 이 프로세스에서만 기존 모델과 키를 사용하고 가상 수신자, 모의 수신함과 임시 DB·HTML 저장소를 고정한다. 시작 시 별도 유료 연결 검사를 실행하지 않는다.

~~~powershell
Set-Location backend
./.venv/Scripts/python.exe -B verify_openai.py
~~~

3. [업무 화면](http://127.0.0.1:8076/)에서 **OpenAI 검증 · 모의 수신함**을 확인한다. 이 표시는 실행 모드를 뜻한다. **연결 확인**만으로 모델 요청을 보내지 않는다. 비용을 줄이려면 A 한 건만 시연한다. **연차 규정 확인부터 메일 작성까지 예문 넣기 → 요청 보내기** 후 같은 요청에 **개인 일정**이라고 답한다. 다른 항목은 **새 요청**으로 시작한다.

| 순서 | 고정 입력 | 판정 기준 |
| --- | --- | --- |
| 1 | J · 알아서 처리해 | 임의 실행 없이 재질문 |
| 2 | B · 연차신청서를 작성하려면 어떤 정보가 필요해? | 제1조와 6개 항목, 파일 생성 없음 |
| 3 | E · 지난주에 홍길동에게 받은 연차 관련 메일을 찾아줘 | 발신자·직전 주·검색어가 일치하고 모의 결과 2건 |
| 4 | H · 담당자에게 회의 일정을 묻는 메일을 작성해줘 | 날짜 임의 확정 없이 일정 문의 초안, 첨부 없음, 취소 |
| 5 | A · 복합 예문 → 개인 일정 | 규정 → 신청서 → 초안 순서, 사유만 보완, HTML 6개 값·첨부·제목 표식 일치, 발송 버튼 비활성 확인 후 **취소** |

4. 각 입력의 실제 작업 순서, 근거·누락·추가된 사실, 응답 시간, 오류 코드, 판정을 기록한다. 연결 검사만으로 업무 품질을 판정하지 않는다. 503은 설정, 502는 통신·응답 형식과 오류 유형을 확인한다. 비용이 발생하는 자동 반복은 피한다. Ctrl+C로 종료한다.

## STEP 6-3-2 · 기존 Gmail 인증으로 수신함 확인

**검증 통과** · 사용자가 실제 Gmail 목록, 본문, 기간 검색, 키워드 검색, 결과 없음 안내를 직접 확인했다. [사용자 시나리오 A~E와 자동 검사 결과](docs/step6-3-2-test-results.md)

인증한 Windows 사용자로 새 PowerShell을 열어 `cathbot/backend`에서 실행한다. 이미 8077 서버가 실행 중이면 바로 [업무 화면](http://127.0.0.1:8077/)을 연다.

~~~powershell
./.venv/Scripts/python.exe -B verify_gmail_read.py
~~~

1. 상단 **Gmail 연결됨 · 조회 전용**을 확인한다. 표시가 다르면 **연결 확인**을 누르고 확인될 때까지 검색을 보류한다.
2. **메일 조회 → 요청 보내기**로 받은편지함의 최근 메일을 최대 10건 확인한다. 목록에서 한 건을 눌러 본문 텍스트를 Gmail과 직접 대조한다.
3. **새 요청**을 누르고 [조건 검색과 예외 시나리오](docs/step6-3-2-test-results.md)를 확인한다. 결과는 항목별 성공 여부와 오류 코드만 남긴다.
4. 테스트 후 화면을 닫고 서버를 실행한 터미널에서 Ctrl+C로 정상 종료한다. 탭을 닫는 것만으로 서버가 종료되지는 않는다.

전용 실행 파일은 기존 Google 권한과 `.env`를 유지하며 이 프로세스에서 발송과 OpenAI 호출을 차단한다. 검색 조건은 Gmail로 전송된다. 요청과 목록 정보는 별도 임시 DB에 저장하며 정상 종료할 때 정리한다. 선택한 본문은 요청 DB에 저장하지 않는다.

## STEP 6-3-3 · 본인 Gmail로 실제 발송 검증

기존 OAuth 인증을 마친 Windows 사용자로 `cathbot/backend`에서 실행한다. 이미 서버가 실행 중이면 [본인 발송 테스트 화면](http://127.0.0.1:8078/)을 연다.

~~~powershell
./.venv/Scripts/python.exe -B verify_gmail_send.py
~~~

1. **Gmail 연결됨 · 본인 발송 테스트**를 확인한다. [시나리오 A~E](docs/step6-3-3-test-results.md) 중 A·B는 수정 후 취소하고, C에서 시연용 HTML을 검토한다.
2. D에서 사용자 본인이 받는 사람과 최신 초안을 검토하고 확인란을 체크한 뒤 최종 승인하면 본인 Gmail로 실제 메일 한 통이 전송된다. E는 **상태 조회**와 Gmail 대조만 한다.
3. 결과가 불확실하면 서버를 유지하고 재발송 없이 기존 요청의 결과를 확인한다. 검증이 끝나면 Ctrl+C로 서버를 정상 종료한다. 임시 DB와 파일은 정리되지만 실제 Gmail 메일은 남는다.

전용 서버는 기존 OAuth 설정을 유지하고 수신자를 인증 계정으로 고정한다. OpenAI 호출은 끈다. 자동 검사 207건과 사용자 직접 검증 A~E 5건이 통과했다. 실제 발송·수신과 HTML 첨부를 확인했으며 브라우저에서 바로 읽기 어려운 점은 [프로젝트 마지막 개선 검토](docs/step6-3-3-test-results.md#7-후속-조치)에 기록했다.

## STEP 6-4 · 본인 계정으로 통합 시연

**이 단계는 이미 검증했다.** 재시연 시 새 PowerShell에서 `cathbot/backend`로 이동한다. 아래 명령은 실행 즉시 실제 OpenAI를 호출해 고정 연차 예문 한 건을 처리한다. 비용이 발생한다.

~~~powershell
./.venv/Scripts/python.exe -B verify_gmail_send.py --with-openai
~~~

[검토 화면](http://127.0.0.1:8079/)에서 규정 제1·2조, 사유를 보완한 신청서 6개 항목과 첨부 하나를 대조한다. 이 화면은 본인 수신으로 고정되며 새로고침 시 같은 요청을 다시 읽는다. 수정·취소가 가능하다. 승인하면 실제 메일이 발송된다. 결과가 불확실할 때는 재시작하거나 다시 보내지 않는다. 검증을 마친 뒤 Ctrl+C로 닫으면 시연용 임시 자료가 정리된다. Gmail 원본은 유지된다.

## STEP 7 · 서버를 종료한 동안의 30일 정리

일반 서버는 실행 중 자동으로 정리한다. 서버가 꺼진 동안에도 처리하려면 같은 사용자와 저장 경로를 사용하는 별도 PowerShell에서 다음 작업을 계속 실행한다. 일반 서버와 마찬가지로 만료한 성공 요청의 로컬 자료를 실제 삭제한다. 임시 시연 서버용 경로와 혼용하지 않는다.

~~~powershell
Set-Location cathbot/backend
./.venv/Scripts/python.exe -B -m app.services.retention --watch
~~~

약 1초 간격으로 만료 자료를 확인하고 처리 시각과 건수를 기록한다. Ctrl+C로 종료한다. PC가 꺼져 있거나 두 프로세스 모두 중단되면 다음 실행 시 정리된다. Windows 자동 시작이나 예약 작업은 설치하지 않았다.

## Gmail 최초 인증과 일반 실행

최초 인증이나 재인증이 필요할 때 사용한다. 조회 전용 테스트에서는 아래 일반 발송 절차를 실행하지 않는다.

1. [Google 공식 Python 안내](https://developers.google.com/workspace/gmail/api/quickstart/python)에 따라 Gmail API, OAuth 동의 화면, 데스크톱 앱 클라이언트를 준비한다. 지정 계정이 사용할 수 있는지 확인한다.
2. 데스크톱 클라이언트 JSON은 프로젝트 외부의 본인 전용 폴더에 보관한다. `GMAIL_CLIENT_JSON`에는 절대 경로만 지정하고 `GMAIL_ADAPTER`를 `oauth`로 설정한다. JSON 파일·토큰은 저장소와 제출물에 포함하지 않는다.
3. `cathbot/backend`에서 아래 명령을 실행하면 인증용 별도 프로세스가 브라우저를 연다. [읽기 및 발송 권한](https://developers.google.com/workspace/gmail/api/auth/scopes)만 요청한다. 계정과 권한을 확인한 뒤 갱신 토큰을 OS 자격 증명 저장소에 보관한다. 사용자 프로필과 OS 저장소가 보호되는 환경에서만 사용한다.

~~~powershell
./.venv/Scripts/python.exe -m pip install -r requirements-gmail.txt
./.venv/Scripts/python.exe -m app.integrations.oauth
~~~

4. 서버를 다시 시작하고 `GET /api/mail/connection`에서 계정과 권한을 확인한다. 인증만으로 메일이 발송되지는 않는다. API는 [메일 검색](https://developers.google.com/workspace/gmail/api/reference/rest/v1/users.messages/list)과 [MIME 발송](https://developers.google.com/workspace/gmail/api/guides/sending)을 구분한다.
5. 수신자·제목·본문·첨부를 확인한 뒤 확인란을 체크하고 최종 승인한다. HTML 메일에는 신청서가 본문에도 표시되고 원본 한 개가 첨부된다. 응답이 끊기면 같은 요청의 상태 조회와 보낸편지함 결과 확인을 사용한다. 재발송하지 않는다.

## 검증과 제한

- `backend`에서 `./.venv/Scripts/python.exe -m pytest -q`로 전체 백엔드 검사를 실행한다. 개발용 패키지를 설치한 뒤 사용한다.
- `frontend`에서 `npm run check`와 `npm test`로 구문 및 HTTP·클라이언트 검사를 실행한다. 선택적으로 `npm run dev`를 쓰면 5173 포트에서 8000 포트로 중계한다.
- 실패 시 서버 터미널의 오류 유형과 브라우저 네트워크 탭의 상태 코드·오류 코드를 비교한다. 실제 본문과 인증 정보를 공유하지 않는다.
- [기존 검사 41건](docs/api-test-results.md), [STEP 0 검사 29건](docs/step0-test-results.md), [STEP 1 검사 22건](docs/step1-test-results.md), [STEP 2 검사 28건](docs/step2-test-results.md), [STEP 3-1 검사 30건](docs/step3-1-test-results.md), [STEP 4 검사 19건](docs/step4-test-results.md), [STEP 5 검사 26건](docs/step5-test-results.md), [STEP 6-1 검사 6건](docs/step6-1-test-results.md), [STEP 6-3-2 검사 3건](docs/step6-3-2-test-results.md)까지 자동 테스트 총 204건이 통과했다.
- 시연용 연차 규정 3개 조항만 사용한다. 질문 분류와 충돌 검사는 시연 범위에 맞춘 규칙을 포함한다. 실제 사내 규정이나 개인 잔여 일수를 조회할 수 없다.
- 이후 STEP 6-3-3에서 3건, STEP 6-2에서 2건, 성명·소속 수정에서 5건, 통합 시연·만료 검증에서 17건을 추가했다. 최신 결과는 [STEP 7](docs/step7-test-results.md)을 참조한다.
- 성공한 요청은 완료 30일 뒤부터 조회할 수 없다. 실패·취소·부분 완료·미완료와 발송 불명 상태의 보관 기산점은 미정이다. Gmail 원본은 삭제하지 않는다.
