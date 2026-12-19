# 오피스챗봇 기능 분해표 — 권장 표준안

<!-- current-step8 -->
## v1.2 · 2026-12-19 · F-01~F-34

**STEP 8-6 검증 통과 (2026-12-19)**　R-17~23, F-28~34, T-17~23까지 반영했다. 연차 분류 수정 후 자동 검사 275건(백엔드 266건, 화면 9건)을 통과했다. 실계정 검증에서는 사용자가 8000번 화면에서 직접 승인한 뒤 Gmail 발송과 본인 수신, 첨부 1개의 원본 일치, 12월 23~24일 비공개 종일 일정 1건을 확인했다. [검증 근거](../cathbot/docs/step8-results.md)

[요구사항](requirements-definition.md)과 [MVP 계획](mvp-plan.md)에 따라 기존 27개 기능에 아래 7개를 추가한다. F-28~30은 조회 실습, F-31~32는 신청서 저장 전 검사, F-33~34는 실제 외부 작업 경계다. T-21에는 가족여행 문장의 최초 입력 및 같은 요청에서 재입력하는 검사도 포함한다.

| 요구사항 | 기능 | 입력과 처리 | 결과와 예외 | 수용 검사 |
|---|---|---|---|---|
| R-17 가상 팀 구성 | F-28 명부 검증 | 팀별 JSON에서 ID·성명·기간·최소 인원 검증 | AI개발팀 5명, 일정 3건. 중복 ID·잘못된 기간 거부 | T-17 명부 경계 검사 |
| R-18 단계 제어 | F-29 조회 그래프 | 8083에서 분류 → 규정 → 항목 추출 → 조회 | 정보 부족 시 조회 전 질문 | T-18 날짜 생략 시 대기 |
| R-19 팀 일정 조회 | F-30 CalendarAgent | 양 끝 날짜 포함, 신청자를 제외하고 날짜별 중복 제거 | 홍길동 기준 12월 21~24일 기존 연차자 2·1·1·0명 | T-19 이름·인원 대조 |
| R-20 신청 가능 판단 | F-31 인원 계산 | 전체 − 다른 연차자 − 신청자 1명. 매일 최소 3명 | 하루라도 미달하거나 본인 연차와 겹치면 보류. 미등록·기간 밖은 확인 필요 | T-20 2명 보류, 3명 가능 |
| R-21 신청 흐름 통합 | F-32 신청 전 검사 | 8000에서 소속·성명·기간 확인 후 LangGraph 실행. 기간 수정 시 재검사 | 보류 시 신규 문서·초안 없음. 가능하고 필수 항목 완성 시 신청서 생성 | T-21 같은 요청에서 21~22일을 23~24일로 변경 |
| R-22 공동 승인 | F-33 Calendar OAuth와 검토 | 계정·메일·첨부·일정 표시 후 최신 초안과 인원 재검증 | 승인 취소·권한 부족·이전 버전은 발송 차단 | T-22 이전 승인 재사용 금지 |
| R-23 순차 실행과 복구 | F-34 Gmail → 일정 등록 | 발송 ID 저장 후 지정 계정 기본 캘린더에 비공개 종일 일정 생성 | 결과 불명 시 대조. 부분 성공 시 같은 ID로 일정만 복구 | T-23 응답 유실·재시작 시 재발송 없음 |

[조회](../cathbot/docs/step8-team-leave.md) · [판정](../cathbot/docs/step8-staffing.md) · [승인과 복구](../cathbot/docs/step8-delivery.md) · [최신 검증](../cathbot/docs/step8-results.md)

**범위**　2026년 12월 21~24일 가상 종일 연차 기준이다. 실제 팀원 개인 달력 검색, 가상 명부에 신규 일정 반영, 잔여 연차·공휴일·반차·상급자 결재는 제외한다. 실제 팀 참여와 인원 정책은 강사가 참여자 동의와 시연 범위를 확인한 뒤 결정한다.

---

<details>
<summary>초기 MVP 원안 보기 (2026-12-13 당시의 버전과 검사 상태)</summary>

## 2026-12-13 초기 MVP 기준 기록

아래 원안의 범위·버전·미구현 표시는 당시 기준이다. 변경 사항은 위 개정안을 우선한다.

## 1. 프로젝트 정보

| 항목 | 내용 |
| --- | --- |
| 프로젝트명 | 오피스챗봇 |
| 기준 문서 | [요구사항 정의서 v0.3.1](requirements-definition.md) R-01~R-16 |
| 작성일 | 최초 2026-12-12 · 검토 개정 2026-12-13 (한국 시간) |
| 문서 버전 | 1.1.1 · MVP 계획과 초기 계약 재검토 |
| 대상 범위 | 개별 업무 3종과 복합 요청을 포함한 첫 버전. 연차 규정·연차신청서·Gmail 연결을 수업에서 시연한다. |
| 개발 조건 | 1인·하루 이내·수업 시연용. 사용자 PC의 Python 3.15.2를 기준으로 실행을 검증한다. |
| 시연 계획 | [MVP 계획서](mvp-plan.md) 5절의 구현 순서와 7절의 고정 입력을 적용한다. |
| 이번 산출물 | 기능 27개의 분해표·API 후보·에이전트 역할·입출력 계약·의존성·실패 흐름·R-ID/F-ID/T-ID 연결 |
| 작업 경계 | 계획된 업무 기능과 검증 후보를 기술한다. 현재 동작과 파일 매핑은 프로젝트 구조 설계서에 기록한다. |

### 1.1 확정 조건과 권장 표준안의 구분

**확정 조건**은 사용자가 결정한 요구사항이다. **권장 표준안**은 이번 요청에 따라 미정 세부 항목을 개발 가능한 형태로 제안한 기준이다. 원본 요구사항 정의서의 확정 기록을 임의 변경하지 않으며, 표준안이 실제 사내 정책이라는 뜻도 아니다. **강사 결정 대기**인 모델·MCP·버전은 계속 미정으로 둔다.

| 구분 | 항목 | 기준 |
| --- | --- | --- |
| 확정 | 업무 범위 | 보고서 작성, 규정 검색, 메일 검색·발송 및 복합 요청을 첫 버전에 포함 |
| 확정 | 샘플·담당자 | 연차신청서·연차 규정 샘플, 고정 담당자 박민수 / niceguytot@gmail.com |
| 확정 | 보고서·계정 | HTML을 프로젝트의 saved_rule에 저장. Gmail 조회·발신 계정 niceguytot@gmail.com |
| 확정 | 발송 조건 | 수신자·제목·본문·첨부를 보여주고 사용자 최종 확인 후 발송 |
| 확정 | State·보관 | 같은 대화에서 추가 답변 후 재개. 완료 업무의 대화·State·보고서·메일 처리 기록은 업무 완료부터 30일 후 삭제. Gmail 원본은 유지 |
| 확정 | 외부 AI | 사내 문서·메일 내용 전체 전송 허용. 인증 비밀값은 분리 |
| 권장 표준안 | UI·사용자 범위 | 로컬 1인 시연 화면에서 대화·템플릿 선택·진행 상태·파일 위치·메일 확인을 제공. 별도 직원 로그인은 후순위 제안 |
| 권장 표준안 | 연차신청서 필드 | 성명·소속·시작일·종료일·신청 일수·사유 6개를 필수로 수집 |
| 권장 표준안 | 입력 검증 | 날짜는 YYYY-MM-DD, 시작일≤종료일, 신청 일수는 1 이상의 정수. 일수는 사용자 입력을 사용하며 자동 잔여 연차 계산은 후순위 |
| 권장 표준안 | 샘플 규정 | 문서 ID·제목·버전·샘플 표시와 조항별 ID·제목·본문을 가진 자료. MVP의 가상 자료 DEMO-LEAVE는 신청 항목·입력 조건·담당자 문의의 3개 조항으로 구성 |
| 권장 표준안 | 검색·답변 | 조항 단위로 관련 근거를 최대 3개 검색하고 답변에 문서·조항·샘플 여부를 표시. 근거가 없거나 상충하면 담당자 문의 안내 |
| 권장 표준안 | 보고서 파일 | UTF-8 HTML, annual_leave_{request_id}_v{version}.html. 새 버전 파일로 저장하고 기존 파일을 덮어쓰지 않음 |
| 권장 표준안 | 메일 검색 | 발신자·기간·키워드(제목/본문) 조건, 최신순 최대 10건. 목록에 발신자·제목·수신일·요약, 선택 메일에 일반 텍스트 본문 제공 |
| 권장 표준안 | 시연 발송 대상 | 첫 시연은 고정 담당자로 제한. 다른 수신자 허용은 후속 범위 결정 |
| 권장 표준안 | 최종 확인 | ‘발송 확인 / 수정 / 취소’ 선택. 확인을 초안 버전·내용 및 첨부 지문에 연결하고 변경되면 다시 확인 |
| 권장 표준안 | 실행·저장 | 순차 오케스트레이션, 요청별 State와 처리 기록을 지속 저장. 재시작 후 업무 자동 복구는 첫 시연에 요구하지 않음 |
| 권장 표준안 | 만료 처리 | 완료+30일 만료 시점에 정리하고, 앱 시작 시 누락 정리를 보완. 앱 종료 중에도 만료 즉시 삭제하려면 상시 정리 실행 환경이 필요하며 수단은 미정 |
| 강사 결정 대기 | 기술 | 모델·MCP·버전 및 이에 따른 실제 연동 수단. 프레임워크·저장 기술은 이 문서에서 확정하지 않음 |

보고서의 필드와 샘플 규정은 시연용 제안이다. 법정 연차일수·휴일 계산·잔여 연차·실제 회사 규정 준수 판단을 임의로 추가하지 않는다. HTML은 보고서 출력 형식이며 프런트엔드 기술 스택을 확정한 것이 아니다.

## 2. 기능 분해표

분류는 화면·일반 API/서비스·AI 판단/생성·외부 도구·저장·검증·문서화를 구분한다. **높음**은 핵심 동작·선행 조건·안전한 실행을 위한 우선순위, **중간**은 동작 근거가 확보된 뒤 마무리할 우선순위이다. 아래 27개는 첫 버전 수행·준비·검증 범위에 포함한다. 모든 기능을 별도 서비스·프로세스·API로 분리해야 한다는 뜻은 아니다.

| F-ID | 대분류 | 세부 기능 | 입력 | 처리 | 출력 | 구현 우선순위 | 관련 Agent/API |
| --- | --- | --- | --- | --- | --- | --- | --- |
| F-01 | 화면·API | 요청 입력·식별 | 대화 ID·요청 텍스트 | 빈 입력 확인, 요청 ID 부여 | RequestInput | 높음 | 화면·요청 API |
| F-02 | 데이터 | 요청별 State 기록·조회 | RequestInput·상태 변경 | 작업·입력·근거·산출물·확인 기록 연결 | RequestState / StateView | 높음 | 상태 저장 서비스 |
| F-03 | AI 처리 | 의도 분석·작업 계획 | RequestInput·현재 State | 단일/복합 업무 식별, 지원 작업·선행 관계 구성 | Plan | 높음 | 오케스트레이터 |
| F-04 | 흐름 제어 | 선행 조건 확인·에이전트 배정 | Plan·작업 상태·결과 참조 | 실행 가능한 작업을 하나씩 선택해 배정 | TaskDispatch / blocked 상태 | 높음 | 오케스트레이터·실행 제어 |
| F-05 | 검토 | 작업 결과 검증·다음 단계 결정 | AgentResult·완료 조건 | 필수 결과·근거·도구 결과를 확인 | 검증된 AgentResult·상태 | 높음 | 오케스트레이터·공통 검증 |
| F-06 | 대화·흐름 제어 | 질문·답변·수정·취소 후 재개 | 추가 답변·수정·취소·대기 State | 대기 요청에 반영하고 영향 결과 재검토 | 갱신 State·재개 지점 | 높음 | 대화 API·오케스트레이터 |
| F-07 | 화면·데이터 | 템플릿 목록·선택·명세 조회 | template_id | 연차신청서 양식·필수 필드 제공 | TemplateSpec | 높음 | 템플릿 서비스·화면 |
| F-08 | AI·검증 | 작성 정보 추출·필수 항목 검증 | TemplateSpec·사용자 입력·현재 필드 | 명시 입력 추출, 타입·누락 검증, 질문 생성 | FieldCollection | 높음 | 보고서 에이전트·입력 검증 |
| F-09 | 자료 준비·데이터 | 샘플 규정 등록·조항 구조화 | 샘플 연차 규정·메타데이터 | 문서·버전·조항별 원문 단위 준비 | PolicyClause[] | 높음 | 규정 자료 준비·검색 저장소 |
| F-10 | 검색 도구 | 관련 규정 조항 검색 | 질문·PolicyClause 저장소 | 관련 조항과 원문 참조 검색 | Evidence[] | 높음 | 검색 에이전트·검색 도구 |
| F-11 | AI 처리 | 근거 답변·불확실성·담당자 안내 | 질문·Evidence[]·고정 담당자 | 근거에 한정해 답하고 모호함 구분 | PolicyAnswer | 높음 | 사내 정보 검색 에이전트 |
| F-12 | AI 처리 | 보고서 내용 구성 | LeaveFields·TemplateSpec·필요한 규정 답변 | 입력과 근거를 양식 내용으로 구성 | ReportContent | 높음 | 보고서 작성 에이전트 |
| F-13 | 파일 처리 | HTML 렌더링·내용 안전 처리 | ReportContent | 정해진 양식에 내용 배치·문자 이스케이프 | HtmlDocument | 높음 | 보고서 렌더링 도구 |
| F-14 | 저장·API | HTML 저장·파일 참조·열기 | HtmlDocument·request_id | saved_rule 내부에 새 버전 저장·존재 확인 | ArtifactRef | 높음 | 파일 저장 서비스·파일 제공 API |
| F-15 | 메일 연결 | Gmail 계정 연결·권한 확인 | account_ref·연결 설정 | 지정 계정·조회/발송 가용성 확인 | MailConnection | 높음 | 메일 연결 서비스 |
| F-16 | AI·검증 | 메일 검색 조건 해석 | 사용자 검색 요청 | 발신자·기간·키워드를 표준 조건으로 변환 | MailSearchFilter | 높음 | 메일 에이전트·입력 검증 |
| F-17 | 메일 도구 | 수신 메일 목록·본문 조회 | MailConnection·MailSearchFilter | Gmail 조회 후 필요한 결과 표시 | MailSearchResult | 높음 | 메일 조회 도구·메일 에이전트 |
| F-18 | AI 처리 | 메일 초안 작성·첨부 연결 | 발송 요청·담당자·선택 파일 | 제목·본문 구성 및 실제 파일 참조 연결 | MailDraft | 높음 | 메일 에이전트 |
| F-19 | 화면·검증 | 메일 미리보기·최종 확인·수정 | MailDraft·사용자 선택 | 정확한 수신자·본문·파일을 표시하고 확인 기록 | Approval 또는 수정/취소 | 높음 | 화면·확인 API·검증 |
| F-20 | 메일 실행 | 최종 조건 검증·메일 발송 | MailDraft·Approval·연결·파일 | 내용/파일 버전·권한·중복 실행 확인 후 실제 발송 | SendResult | 높음 | 메일 발송 도구·실행 제어 |
| F-21 | 오류 복구 | 발송 결과 불명확 확인·중복 방지 | unknown SendResult·발송 기록 | 가능한 수단으로 처리 결과 조회·확인 | ReconciliationResult | 높음 | 메일 상태 확인 도구·오케스트레이터 |
| F-22 | 결과·화면 | 통합 결과·부분 완료·완료 판정 | 작업별 상태·근거·파일·메일 결과 | 전체 결과와 남은 단계 정리 | FinalResponse·완료 시점 | 높음 | 오케스트레이터·결과 화면 |
| F-23 | 공통 보안·외부 AI | 비밀정보 차단·외부 AI 입력 구성 | 업무 내용·계정/도구 설정 참조 | 허용된 본문 구성, 인증 비밀정보 분리 | AiInput·정제된 기록 | 높음 | 공통 AI 호출·로그 경계 |
| F-24 | 데이터 보관 | 업무 완료·만료 시점 기록 | 성공 완료 요청·완료 시점 | 보관 대상 연결 및 30일 만료 계산 | RetentionRecord | 높음 | 상태·보관 서비스 |
| F-25 | 데이터 삭제 | 만료 자료 조회·안전 삭제 | 현재 시각·RetentionRecord | 기한 지난 챗봇 소유 자료 삭제·결과 확인 | CleanupResult | 높음 | 내부 정리 작업·파일/상태 저장소 |
| F-26 | 검증 | 개별·통합·오류 시나리오 검증 | R-ID·F-ID·T-ID·시연 입력 | 정상·오류·실제/모의 결과를 구분해 검증 | 검증 기록 | 높음 | 검증·시연 준비 |
| F-27 | 문서화 | 실행 안내·시연 절차·한계 정리 | 실제 구현 내용·검증 기록 | 설치·실행·샘플·확인·오류/한계 문서화 | README·시연 안내 | 중간 | 문서화 |

## 3. API 기능 목록

아래는 화면과 서버의 연결을 설명하기 위한 **Endpoint 후보**이다. 현재 실제 API를 생성하지 않는다. 업무 수행은 요청·답변·최종 확인 흐름을 통해 연결하고, 에이전트와 도구의 내부 함수를 모두 공개 API로 만들지 않는다.

| 기능 | Endpoint 후보 | 설명 | 우선순위 |
| --- | --- | --- | --- |
| 대화 요청 접수 | POST /api/requests | F-01~F-04. text와 conversation_id, 선택 template_id를 받고 request_id·status 반환 | 높음 |
| 추가 답변·수정·취소 | POST /api/requests/{request_id}/responses | F-06. action·answer/edits를 받아 같은 요청 재개. 현재 대기 상태와 대상 검증 | 높음 |
| 진행 상태·결과 | GET /api/requests/{request_id} | F-02·F-22. 비밀정보 없는 StateView·결과 제공 | 높음 |
| 템플릿 목록·필드 | GET /api/templates | F-07. 연차신청서 선택값과 FieldSpec 제공 | 높음 |
| 보고서 열기 | GET /api/artifacts/{artifact_id} | F-14. 등록된 HTML 파일만 확인하여 제공. 임의 파일 경로를 입력받지 않음 | 높음 |
| 메일 최종 확인 | POST /api/mail/drafts/{draft_id}/confirmation | F-19. request_id·decision·displayed_version·displayed_fingerprint가 필요하다. 실제 수정값은 responses에 전달한다. | 높음 |
| 선택 메일 본문 | GET /api/requests/{request_id}/messages/{message_id} | F-17. 해당 요청·계정의 검색 결과에서 선택한 메일의 본문 제공 | 높음 |
| Gmail 연결 상태 | GET /api/mail/connection | F-15. 계정 참조·연결/권한 상태만 제공. 인증 절차·콜백은 연동 수단 결정 후 명세 | 높음 |
| 정리 작업 | 내부 실행, 공개 Endpoint 없음 | F-24·F-25. 만료 조회·챗봇 저장 자료 삭제. 사용자에게 원본 메일 삭제 기능을 제공하지 않음 | 높음 |

일반 API/서비스는 입력 검증·State 저장·파일 제공·확인 검증을 담당한다. AI 에이전트는 의도 분석·질문·근거 답변·내용 작성을 담당한다. 실제 파일 저장·Gmail 조회·발송은 도구가 수행하고 도구 결과를 검증한다.

## 4. AI Agent 기능 목록

| Agent 기능 | 입력 | 처리 | 출력 | 우선순위 |
| --- | --- | --- | --- | --- |
| 오케스트레이터 — F-03·F-04·F-05·F-06·F-22 | RequestInput·RequestState·AgentResult | 단일/복합 분석, 의존성 기반 실행, 결과 확인, 대기/재개, 통합. 의존성·발송 조건 검사는 일반 제어 로직으로 강제 | Plan·TaskDispatch·상태·FinalResponse | 높음 |
| 사내 정보 검색 에이전트 — F-10·F-11 | 질문·검색 도구의 Evidence[] | 문서·조항 근거로 답변, 불확실성과 고정 담당자 안내 | PolicyAnswer | 높음 |
| 보고서 작성 에이전트 — F-08·F-12 | TemplateSpec·사용자 입력·PolicyAnswer | 정보 추출·질문·내용 구성. 필수 항목과 타입은 검증 로직으로 확인 | FieldCollection·ReportContent | 높음 |
| 메일 에이전트 — F-16·F-18 | 검색 요청 또는 발송 목적·파일·담당자 | 검색 조건 해석, 제목·본문 초안 작성 | MailSearchFilter·MailDraft | 높음 |

최종 확인·실제 발송·중복 방지는 F-19~F-21의 실행 조건이다. AI의 판단이나 검색 문서·메일의 문구만으로 그 조건을 건너뛰지 않는다. 별도 검토 에이전트는 현재 추가하지 않고 F-05의 검토 역할로 정리한다. 업무 역할별로 반드시 서로 다른 모델을 사용해야 하는 것은 아니며 모델 선정은 미정이다.

## 5. 후순위 기능

확정된 첫 버전 범위에서 복합 요청·메일 발송·30일 보관을 제외하지 않는다. 아래는 하루 시연에 집중하기 위한 권장 후순위이며 기존 요구사항의 미정 항목을 사용자 확정으로 바꾼 기록은 아니다.

| 기능 | 후순위 이유 | 추후 구현 방향 |
| --- | --- | --- |
| 직원별 로그인·문서 권한·다중 계정 | 로컬 1인 시연에서 별도 사내 계정 체계를 요구하지 않는 표준안 | 실제 운영 범위 결정 시 권한·계정 격리 명세. 지정 Gmail의 인증은 이번에도 필수 |
| 관리자 페이지·고급 UI·배포 자동화 | 업무 흐름 시연 이후의 운영·화면 편의 | 운영 사용자·환경 요구 확인 후 분해 |
| 담당자 동적 검색 | 고정 담당자 사용 확정 | 조직도·담당자 자료를 도입할 때 별도 요구사항 |
| 추가 보고서·실제 사내 규정 대량 등록 | 첫 자료는 연차신청서·샘플 연차 규정 | 새 양식·근거 자료별 요구사항 추가 |
| 병렬 실행·자유로운 임의 업무 조합 | 연차 복합 요청은 순차 의존성으로 시연 가능 | 도구·업무 유형 확대 후 지원 조합과 실행 제어 확장 |
| 접속 종료·서버 재시작 후 업무 자동 복구 | 같은 대화 내 재개가 선택된 범위 | 저장 기록을 실행 재개와 연결하는 별도 기능 |
| 메일 첨부 다운로드·삭제·이동·다른 수신자 발송 | 최초 시연에 필요한 검색·본문·고정 담당자 발송에 집중하는 권장안 | 지원 범위·권한·실행 확인 정책 추가 |
| 잔여 연차·휴일·반차 자동 산정 | 입력 기반 신청서 작성 범위를 넘어서는 업무 규칙·원천 데이터 필요 | 실제 규정·달력·근태 자료 확인 후 별도 정의 |

## 6. 추천 구현 순서

기능 분해에 포함되는 순서 제안이다. 현재 단계에서는 아래 구현을 실행하지 않는다. 1인·하루 조건에서 실제 Gmail/AI 연결 준비 여부가 일정에 영향을 주므로 연동 가능성을 먼저 확인하는 순서를 권장한다.

| 순서 | 기능 | 이유 |
| --- | --- | --- |
| 1 | 기술 결정 사항·Gmail 연결 가용성 확인 — F-15, 공통 경계 F-23 | 실제 조회·발송의 전제조건 확인. 모델·MCP는 강사 결정 사용 |
| 2 | 양식·샘플 규정 명세 준비 — F-07·F-09 | 질문 항목과 검색 정답 근거 확보 |
| 3 | 대화·State·질문 재개 — F-01·F-02·F-06 | 작업을 연결하고 사용자 입력을 기다릴 기반 |
| 4 | 규정 개별 기능 — F-10·F-11 | 근거 답변과 확인 불가 사례 검증 |
| 5 | 보고서 개별 기능 — F-08·F-12·F-13·F-14 | 정보 수집부터 HTML 저장까지 완료 |
| 6 | 메일 개별 기능 — F-16~F-21 | 검색, 미리보기, 최종 확인, 실제 발송·불명확 결과 처리 |
| 7 | 복합 계획·배정·결과 검토·통합 — F-03·F-04·F-05·F-22 | 검증된 개별 기능을 의존성 순서로 연결 |
| 8 | 완료 기록·만료 삭제 — F-24·F-25 | 공통 보관 요구를 첫 버전에 반영 |
| 9 | 개별·통합·실패 검증과 문서 — F-26·F-27 | 실제/모의 결과를 구분하고 재현 가능한 시연 절차 제공 |

## 요구사항 추적

기존 요구사항의 T-01~T-16을 상위 검증 주제로 유지한다. 상세 검증 후보는 T-상위번호-F기능번호-N(정상), T-상위번호-F기능번호-E(오류)로 표시한다. 동일 요구사항이 여러 기능에 연결될 수 있다. F-26은 전체 검증을 준비·실행하는 작업이며, 실제 업무 요구를 F-26에만 연결해 대체하지 않는다.

| F-ID | 연결 R-ID | 기능과 우선순위 | 정상·오류 검증 T-ID |
| --- | --- | --- | --- |
| F-01 | R-11, R-12 | 요청 입력·식별 — 높음 | T-11-F-01-N / T-11-F-01-E |
| F-02 | R-12, R-11, R-15 | 요청별 State 기록·조회 — 높음 | T-12-F-02-N / T-12-F-02-E |
| F-03 | R-09, R-11 | 의도 분석·작업 계획 — 높음 | T-09-F-03-N / T-09-F-03-E |
| F-04 | R-09, R-12 | 선행 조건 확인·에이전트 배정 — 높음 | T-09-F-04-N / T-09-F-04-E |
| F-05 | R-09, R-10, R-12 | 작업 결과 검증·다음 단계 결정 — 높음 | T-09-F-05-N / T-09-F-05-E |
| F-06 | R-02, R-11, R-12, R-08 | 질문·답변·수정·취소 후 재개 — 높음 | T-11-F-06-N / T-11-F-06-E |
| F-07 | R-01 | 템플릿 목록·선택·명세 조회 — 높음 | T-01-F-07-N / T-01-F-07-E |
| F-08 | R-02, R-11 | 작성 정보 추출·필수 항목 검증 — 높음 | T-02-F-08-N / T-02-F-08-E |
| F-09 | R-04, R-05 | 샘플 규정 등록·조항 구조화 — 높음 | T-04-F-09-N / T-04-F-09-E |
| F-10 | R-04, R-05 | 관련 규정 조항 검색 — 높음 | T-04-F-10-N / T-04-F-10-E |
| F-11 | R-04, R-05 | 근거 답변·불확실성·담당자 안내 — 높음 | T-05-F-11-N / T-05-F-11-E |
| F-12 | R-03, R-02, R-09 | 보고서 내용 구성 — 높음 | T-03-F-12-N / T-03-F-12-E |
| F-13 | R-03, R-14 | HTML 렌더링·내용 안전 처리 — 높음 | T-03-F-13-N / T-03-F-13-E |
| F-14 | R-03, R-12 | HTML 저장·파일 참조·열기 — 높음 | T-03-F-14-N / T-03-F-14-E |
| F-15 | R-06, R-08, R-14 | Gmail 계정 연결·권한 확인 — 높음 | T-06-F-15-N / T-06-F-15-E |
| F-16 | R-06 | 메일 검색 조건 해석 — 높음 | T-06-F-16-N / T-06-F-16-E |
| F-17 | R-06, R-14 | 수신 메일 목록·본문 조회 — 높음 | T-06-F-17-N / T-06-F-17-E |
| F-18 | R-07, R-09, R-12 | 메일 초안 작성·첨부 연결 — 높음 | T-07-F-18-N / T-07-F-18-E |
| F-19 | R-07, R-08, R-11, R-12 | 메일 미리보기·최종 확인·수정 — 높음 | T-08-F-19-N / T-08-F-19-E |
| F-20 | R-08, R-13, R-12 | 최종 조건 검증·메일 발송 — 높음 | T-08-F-20-N / T-08-F-20-E |
| F-21 | R-13, R-10 | 발송 결과 불명확 확인·중복 방지 — 높음 | T-13-F-21-N / T-13-F-21-E |
| F-22 | R-10, R-09, R-12, R-15 | 통합 결과·부분 완료·완료 판정 — 높음 | T-10-F-22-N / T-10-F-22-E |
| F-23 | R-14, R-16 | 비밀정보 차단·외부 AI 입력 구성 — 높음 | T-16-F-23-N / T-16-F-23-E |
| F-24 | R-15, R-12 | 업무 완료·만료 시점 기록 — 높음 | T-15-F-24-N / T-15-F-24-E |
| F-25 | R-15, R-14 | 만료 자료 조회·안전 삭제 — 높음 | T-15-F-25-N / T-15-F-25-E |
| F-26 | R-01, R-02, R-03, R-04, R-05, R-06, R-07, R-08, R-09, R-10, R-11, R-12, R-13, R-14, R-15, R-16 | 개별·통합·오류 시나리오 검증 — 높음 | T-10-F-26-N / T-10-F-26-E |
| F-27 | R-09, R-10, R-15 | 실행 안내·시연 절차·한계 정리 — 중간 | T-10-F-27-N / T-10-F-27-E |

### 요구사항별 역방향 연결

| R-ID | 업무 요구 | 연결 F-ID | 상위 검증 |
| --- | --- | --- | --- |
| R-01 | 템플릿 선택 | F-07, F-26 | T-01 |
| R-02 | 필수 정보 수집 | F-06, F-08, F-12, F-26 | T-02 |
| R-03 | HTML 보고서 저장·제공 | F-12, F-13, F-14, F-26 | T-03 |
| R-04 | 근거 문서·조항 | F-09, F-10, F-11, F-26 | T-04 |
| R-05 | 불확실성·담당자 안내 | F-09, F-10, F-11, F-26 | T-05 |
| R-06 | Gmail 수신 메일 검색 | F-15, F-16, F-17, F-26 | T-06 |
| R-07 | 메일 초안·표시 | F-18, F-19, F-26 | T-07 |
| R-08 | 최종 확인 후 발송 | F-06, F-15, F-19, F-20, F-26 | T-08 |
| R-09 | 복합 계획·의존성 | F-03, F-04, F-05, F-12, F-18, F-22, F-26, F-27 | T-09 |
| R-10 | 결과 검토·통합·부분 완료 | F-05, F-21, F-22, F-26, F-27 | T-10 |
| R-11 | 같은 대화 재개 | F-01, F-02, F-03, F-06, F-08, F-19, F-26 | T-11 |
| R-12 | State와 버전 연결 | F-01, F-02, F-04, F-05, F-06, F-14, F-18, F-19, F-20, F-22, F-24, F-26 | T-12 |
| R-13 | 발송 불명확·중복 방지 | F-20, F-21, F-26 | T-13 |
| R-14 | 비밀정보 보호 | F-13, F-15, F-17, F-23, F-25, F-26 | T-14 |
| R-15 | 완료 후 30일 보관·삭제 | F-02, F-22, F-24, F-25, F-26, F-27 | T-15 |
| R-16 | 외부 AI 업무 내용 전송 허용 | F-23, F-26 | T-16 |

## 기능별 상세 계약

### 공통 데이터 형식·필드

아래 명칭은 언어·프레임워크와 무관한 논리 계약이다. string은 문자열, integer는 정수, boolean은 참/거짓, object는 구조화 값, []는 배열, ?는 선택/미확보 필드이다. 날짜는 YYYY-MM-DD, datetime은 시간대가 있는 ISO 8601 값이며 시연 화면은 한국 시간으로 표시하는 표준안을 사용한다.

| 형식 | 필드·의미 |
| --- | --- |
| LeaveFields | employee_name:string?, department:string?, start_date:date?, end_date:date?, requested_days:integer?, reason:string?. 수집 중에는 일부 값이 없을 수 있으나 ready=true일 때는 6개 모두 필수 |
| FieldSpec | key:string, label:string, type:string, required:boolean |
| Contact | name:string, email:string. 고정 담당자 박민수 / niceguytot@gmail.com |
| Evidence | doc_id:string, title:string, version:string, clause_id:string, text:string, source_ref:string, is_sample:boolean |
| ArtifactRef | artifact_id:string, request_id:string, version:integer, filename:string, relative_path:string, mime_type:string, content_fingerprint:string, size_bytes:integer. 파일 본문은 State에 복제하지 않고 참조 |
| MailDraft | draft_id:string, request_id:string, version:integer, account_ref:string, to:string[], subject:string, body_text:string, attachment_refs:ArtifactRef[], content_fingerprint:string |
| Approval | draft_id:string, draft_version:integer, content_fingerprint:string, confirmed:boolean, confirmed_at:datetime?. 초안·첨부 내용 변경 시 무효 |
| TaskKind | policy_search / report_create / mail_search / mail_send. 개별 기능은 한 업무 task 내부의 세부 단계일 수 있음 |
| TaskStatus | pending / blocked / running / waiting_input / waiting_confirmation / succeeded / failed / needs_review / cancelled |
| RequestStatus | running / waiting_input / waiting_confirmation / succeeded / partial / failed / needs_review / cancelled |
| StatePatch | RequestState의 허용된 필드만 바꾸는 내부 변경값. revision:integer로 충돌을 검출. 공개 API는 State 임의 수정을 허용하지 않음 |
| ErrorInfo | code:string, user_message:string, retryable:boolean, safe_detail:string?. 인증 비밀값·전체 원문 로그를 포함하지 않음 |
| AgentResult.data | policy_search는 PolicyAnswer, report_create는 ArtifactRef와 작성 결과, mail_search는 MailSearchResult, mail_send는 MailDraft/Approval/SendResult 중 현재 단계에 해당하는 구조. status와 task_id로 해석 |
| send_key | 요청·초안·버전으로 식별한다. 앱은 외부 호출 직전에 키를 원자적으로 선점한다. 진행 중·발송 완료·확인 필요 건의 반복 요청에는 기존 상태를 반환한다. |

### 연결 필드·타입 대조

| 이전 기능의 출력 | 다음 기능의 입력 | 연결 조건 |
| --- | --- | --- |
| F-07 TemplateSpec | F-08 template:TemplateSpec | template_id·version이 동일 |
| F-08 FieldCollection.fields | F-12 fields:LeaveFields | ready=true, 누락·검증 오류 없음 |
| F-10 Evidence[] | F-11 evidence:Evidence[] | 문서·조항·원문 참조 보존 |
| F-11 PolicyAnswer | F-12 policy:PolicyAnswer | 규정 기반 요청이면 answerable=true 필수 |
| F-12 ReportContent | F-13 content:ReportContent | 선택 템플릿과 사용자 값 보존 |
| F-13 HtmlDocument | F-14 html:HtmlDocument | UTF-8 HTML·버전 보존 |
| F-14 ArtifactRef | F-18 attachments:ArtifactRef[] | 단일 참조를 배열에 넣고 저장 존재·소유 요청 확인 |
| F-16 MailSearchFilter + F-15 MailConnection | F-17 filter·connection | 동일 지정 계정, read 가능 |
| F-18 MailDraft | F-19 draft:MailDraft | 미리보기에 표시한 버전·지문 보존 |
| F-19 Approval + F-18 MailDraft | F-20 approval·draft | confirmed=true, 버전·지문 일치, 실제 첨부 내용도 일치 |
| F-20 SendResult | F-21 send_record 또는 F-22 mail_result | unknown은 needs_review로 기록한다. |
| F-21 ReconciliationResult | F-02 발송 기록 갱신 → F-22 SendResult | 증거를 확보하면 기존 발송 기록을 갱신한다. unresolved이면 unknown을 유지한다. |
| F-22 completed_at | F-24 completed_at | 모든 요청 작업 succeeded인 경우만 부여 |
| F-24 RetentionRecord | F-25 retention:RetentionRecord[] | 만료 시각과 소유 데이터 범위 보존 |

### 복합 요청의 의존성·실패 분기

```mermaid
flowchart TD
    A["요청 분석·작업 계획"] --> B["샘플 규정 검색·근거 확인"]
    B --> C{"근거 확보"}
    C -->|"불명확"| X["담당자 문의 안내·대기"]
    C -->|"확보"| D["양식 선택·작성 정보 확인"]
    D --> E{"필수 정보 충족"}
    E -->|"부족"| Q["추가 질문·답변 대기"]
    Q --> D
    E -->|"충족"| F["HTML 생성·저장"]
    F --> G["메일 미리보기"]
    G --> H{"사용자 최종 확인"}
    H -->|"수정"| M["변경 대상 확인"]
    M -->|"신청 정보"| D
    M -->|"메일 문구"| G
    H -->|"취소"| Z["취소·완료된 파일 안내"]
    H -->|"확인"| I["발송 조건 검사·Gmail 발송"]
    I --> J["성공·부분 완료·확인 필요 통합"]
```

메일 제목·본문만 바꾸면 F-06을 거쳐 F-18로 돌아가고, 신청 정보가 바뀌면 F-08부터 진행한다. 새 초안을 보여준 뒤 확인을 받는다. 저장 실패는 첨부 작업을 대기시키고 발송 결과 불명확은 F-21로 이관한다.

### F-01. 요청 입력·식별

| 계약 항목 | 내용 |
| --- | --- |
| 선행 기능 | 새 요청 또는 기존 conversation_id |
| 후행 기능 | F-02 → F-03 |
| 입력 필드·타입·필수 여부 | conversation_id:string(기존 대화면 필수), text:string(필수·공백 제외 1자 이상), template_id:string?(선택) |
| 처리 | 빈 입력 확인, 요청 ID 부여 |
| 출력 필드·타입 | RequestInput{request_id:string, conversation_id:string, text:string, template_id:string?} |
| 실패 조건·사용자 안내 | 빈 입력·잘못된 대화 참조 → 입력 내용을 확인하도록 안내. 새 업무를 시작하지 않는다. |
| 후속 단계 진행·중단 | 유효 입력만 F-02에 전달한다. 현재 입력 대기 요청에 대한 답변은 F-06으로 연결한다. |
| 정상 검증 후보 T-11-F-01-N | ‘연차 규정 알려줘’ → 대화·요청 ID가 포함된 RequestInput. |
| 오류 검증 후보 T-11-F-01-E | 공백만 입력 → 검증 오류이며 계획·도구 호출 없음. |

### F-02. 요청별 State 기록·조회

| 계약 항목 | 내용 |
| --- | --- |
| 선행 기능 | F-01, 이후 각 기능의 상태 변경 |
| 후행 기능 | F-03~F-25 공통, 화면 상태 조회 |
| 입력 필드·타입·필수 여부 | request_id:string(필수), patch:StatePatch(필수), expected_revision:integer(필수) |
| 처리 | 작업·입력·근거·산출물·확인 기록 연결 |
| 출력 필드·타입 | RequestState{request_id:string, conversation_id:string, revision:integer, status:RequestStatus, tasks:TaskSpec[], fields:LeaveFields?, evidence:Evidence[], artifacts:ArtifactRef[], draft:MailDraft?, approval:Approval?, completed_at:datetime?, expires_at:datetime?}; 화면에는 비밀정보 없는 StateView만 제공 |
| 실패 조건·사용자 안내 | 저장 실패·다른 요청 결과 혼입·revision 충돌 → 상태 반영 실패 안내. 충돌한 갱신은 재조회 후 검토한다. |
| 후속 단계 진행·중단 | State 기록 확인 없이 해당 단계의 완료를 선언하지 않는다. 이미 실행한 외부 발송 결과는 별도로 확인하여 단순 재실행하지 않는다. |
| 정상 검증 후보 T-12-F-02-N | 서로 다른 요청의 파일·작업 상태가 각각 연결되어 조회됨. |
| 오류 검증 후보 T-12-F-02-E | 이전 revision으로 갱신 → 새 상태를 덮어쓰지 않고 충돌 반환. |

### F-03. 의도 분석·작업 계획

| 계약 항목 | 내용 |
| --- | --- |
| 선행 기능 | F-02 |
| 후행 기능 | F-04, 모호하면 F-06 |
| 입력 필드·타입·필수 여부 | request:RequestInput(필수), state:RequestState(필수) |
| 처리 | 단일/복합 업무 식별, 지원 작업·선행 관계 구성 |
| 출력 필드·타입 | Plan{request_id:string, tasks:TaskSpec[], clarification:string?}; TaskSpec{task_id:string, kind:TaskKind, depends_on:string[], input_refs:object, completion_rule:string, status:TaskStatus} |
| 실패 조건·사용자 안내 | 지원하지 않는 업무·요청 의미 불명확 → 가능한 업무를 안내하거나 확인 질문. 순환·존재하지 않는 의존성은 계획 오류. |
| 후속 단계 진행·중단 | 계획을 F-02에 기록한 뒤 F-04로 전달. clarification이 있으면 실행 전 F-06에서 대기한다. |
| 정상 검증 후보 T-09-F-03-N | 연차 복합 요청 → 규정 검색·보고서 생성·메일 준비/발송의 선행 관계를 가진 계획. |
| 오류 검증 후보 T-09-F-03-E | ‘알아서 처리해’처럼 목적 불명확 → 질문만 반환하고 메일·파일 도구 실행 없음. |

### F-04. 선행 조건 확인·에이전트 배정

| 계약 항목 | 내용 |
| --- | --- |
| 선행 기능 | F-03, F-05, F-06 |
| 후행 기능 | F-07~F-21 중 해당 기능 → F-05 |
| 입력 필드·타입·필수 여부 | plan:Plan(필수), state:RequestState(필수) |
| 처리 | 실행 가능한 작업을 하나씩 선택해 배정 |
| 출력 필드·타입 | TaskDispatch{request_id:string, task_id:string, agent:AgentRole, inputs:object, completion_rule:string} 또는 {status:blocked, blocked_by:string[]} |
| 실패 조건·사용자 안내 | 선행 작업 실패·결과 없음·지원 역할 없음 → 해당 단계 대기/실패와 부족 결과 안내. |
| 후속 단계 진행·중단 | depends_on의 성공·입력 계약을 확인한 작업만 배정. 사용자 확인은 F-19·F-20에서 추가로 강제한다. |
| 정상 검증 후보 T-09-F-04-N | 규정 결과·필수 정보 확보 후 보고서, 파일 저장 후 메일 준비 순서로 실행. |
| 오류 검증 후보 T-09-F-04-E | 파일 저장 실패 → 첨부를 전제로 한 메일 준비/발송을 진행하지 않음. |

### F-05. 작업 결과 검증·다음 단계 결정

| 계약 항목 | 내용 |
| --- | --- |
| 선행 기능 | 각 업무 기능의 결과 |
| 후행 기능 | F-02 → F-04 / F-06 / F-22 |
| 입력 필드·타입·필수 여부 | result:AgentResult(필수), task:TaskSpec(필수), state:RequestState(필수) |
| 처리 | 필수 결과·근거·도구 결과를 확인 |
| 출력 필드·타입 | AgentResult{request_id:string, task_id:string, status:TaskStatus, data:object?, evidence:Evidence[], artifact_refs:ArtifactRef[], missing_fields:string[], error:ErrorInfo?} |
| 실패 조건·사용자 안내 | 문자열 성공 주장만 존재·파일 참조 없음·필수 필드 타입 불일치 → 결과 검증 실패 안내. |
| 후속 단계 진행·중단 | 완료 조건 충족 시만 succeeded. 정보 부족은 waiting_input, 실제 처리 불명확은 needs_review로 기록하고 의존 작업을 차단한다. |
| 정상 검증 후보 T-09-F-05-N | 파일 저장 도구가 반환한 존재하는 ArtifactRef → 보고서 단계 완료. |
| 오류 검증 후보 T-09-F-05-E | ‘메일을 보냈다’는 생성 문장만 있고 도구 결과 없음 → 발송 성공으로 처리하지 않음. |

### F-06. 질문·답변·수정·취소 후 재개

| 계약 항목 | 내용 |
| --- | --- |
| 선행 기능 | F-03 / F-08 / F-19의 대기 |
| 후행 기능 | 신청 정보 수정은 F-08, 메일 문구 수정은 F-18, 추가 답변은 해당 대기 기능, 취소는 F-22 |
| 입력 필드·타입·필수 여부 | request_id:string(필수), answer:string?(답변 시 필수), action:answer\|edit\|cancel(필수), edits:object?(수정 시 필수) |
| 처리 | 대기 요청에 반영하고 영향 결과 재검토 |
| 출력 필드·타입 | ResumeResult{state:RequestState, resume_task_id:string?, invalidated_artifact_ids:string[], approval_cleared:boolean} |
| 실패 조건·사용자 안내 | 어느 요청의 답변인지 불명확·이미 발송한 내용의 수정 요청 → 대상 확인 또는 이미 처리된 사실 안내. |
| 후속 단계 진행·중단 | 신청 정보가 바뀌면 보고서와 초안을 다시 작성한다. 메일 제목·본문만 바뀌면 기존 파일 버전을 유지하고 새 초안을 제시한다. 새 초안은 다시 확인받는다. |
| 정상 검증 후보 T-11-F-06-N | 휴가일 보완 → 같은 요청 재개. 발송 전 날짜 변경 → 보고서·초안 버전 갱신과 재확인. |
| 오류 검증 후보 T-11-F-06-E | 다른 request_id의 답변 → 현재 업무 필드를 갱신하지 않음. |

### F-07. 템플릿 목록·선택·명세 조회

| 계약 항목 | 내용 |
| --- | --- |
| 선행 기능 | F-04 또는 템플릿 목록 요청 |
| 후행 기능 | F-08 |
| 입력 필드·타입·필수 여부 | template_id:string(선택 시 필수, 권장값 annual-leave) |
| 처리 | 연차신청서 양식·필수 필드 제공 |
| 출력 필드·타입 | TemplateSpec{template_id:string, title:string, version:string, fields:FieldSpec[], output_format:html} |
| 실패 조건·사용자 안내 | 등록되지 않은 template_id·양식 누락 → 사용 가능한 연차신청서 선택 안내. |
| 후속 단계 진행·중단 | 선택 양식의 명세가 확보되어야 F-08 진행. 임의 양식으로 대체하지 않는다. |
| 정상 검증 후보 T-01-F-07-N | annual-leave 선택 → 권장 필수 항목 6개와 HTML 출력 명세. |
| 오류 검증 후보 T-01-F-07-E | 존재하지 않는 템플릿 → 명확한 선택 오류. |

### F-08. 작성 정보 추출·필수 항목 검증

| 계약 항목 | 내용 |
| --- | --- |
| 선행 기능 | F-07, 추가 입력은 F-06 |
| 후행 기능 | 누락 시 F-06; 완료 시 F-12 |
| 입력 필드·타입·필수 여부 | template:TemplateSpec(필수), user_text:string(필수), fields:LeaveFields(현재까지 수집한 값) |
| 처리 | 명시 입력 추출, 타입·누락 검증, 질문 생성 |
| 출력 필드·타입 | FieldCollection{fields:LeaveFields, missing_fields:string[], validation_errors:FieldError[], questions:string[], ready:boolean} |
| 실패 조건·사용자 안내 | 날짜 형식 오류·시작일 이후의 종료 조건 위반·0 이하/소수 신청 일수 → 해당 값 확인 질문. |
| 후속 단계 진행·중단 | 필수 항목 충족 전 ready=false. 신청 일수는 사용자가 제공한 값이며 휴일·잔여 연차를 추정 계산하지 않는다. |
| 정상 검증 후보 T-02-F-08-N | 성명·소속·기간·신청 일수·사유 입력 → ready=true. |
| 오류 검증 후보 T-02-F-08-E | 종료일이 시작일보다 빠르거나 사유 누락 → 해당 항목만 보완 질문. |

### F-09. 샘플 규정 등록·조항 구조화

| 계약 항목 | 내용 |
| --- | --- |
| 선행 기능 | 기술 선정과 무관한 샘플 자료 명세 준비 |
| 후행 기능 | F-10 |
| 입력 필드·타입·필수 여부 | doc_id:string, title:string, version:string, is_sample:boolean=true, clauses:object[] (모두 필수); 각 조항 clause_id:string, heading:string, text:string |
| 처리 | 문서·버전·조항별 원문 단위 준비 |
| 출력 필드·타입 | PolicyClause[]{doc_id:string, title:string, version:string, clause_id:string, heading:string, text:string, is_sample:boolean} |
| 실패 조건·사용자 안내 | 중복 조항 ID·빈 본문·문서 ID 없음 → 자료 오류 안내, 불완전 자료는 검색 대상 등록 중단. |
| 후속 단계 진행·중단 | 실제 샘플 파일·정책 내용 작성은 이후 단계. 이 기능은 시연 준비 기능이며 요청 때마다 규정을 생성하지 않는다. |
| 정상 검증 후보 T-04-F-09-N | 문서 ID·버전·서로 다른 조항 ID가 있는 샘플 → 원문과 연결된 조항 목록. |
| 오류 검증 후보 T-04-F-09-E | 본문 없는 조항 → 등록 실패, 가짜 원문 생성 없음. |

### F-10. 관련 규정 조항 검색

| 계약 항목 | 내용 |
| --- | --- |
| 선행 기능 | F-09 준비 완료, 실행 시 F-04 |
| 후행 기능 | F-11; 근거 필요한 F-12 |
| 입력 필드·타입·필수 여부 | query:string(필수), doc_scope:string[]?(선택, 시연 샘플 범위), limit:integer(권장 3) |
| 처리 | 관련 조항과 원문 참조 검색 |
| 출력 필드·타입 | Evidence[]{doc_id:string, title:string, version:string, clause_id:string, text:string, source_ref:string, is_sample:boolean} |
| 실패 조건·사용자 안내 | 저장소 오류·검색 결과 없음 → 각각 search_failed 또는 빈 Evidence 배열로 구분. |
| 후속 단계 진행·중단 | 검색 성공이 답변 가능을 보장하지 않는다. 빈 결과·충돌 여부는 F-11에서 판정한다. 실제 검색 알고리즘은 기술 선정 후 결정한다. |
| 정상 검증 후보 T-04-F-10-N | 샘플에 존재하는 신청 절차 질문 → 해당 문서·조항 원문 반환. |
| 오류 검증 후보 T-04-F-10-E | 미등록 주제 질문 → Evidence=[]; 검색 시스템 오류와 구별. |

### F-11. 근거 답변·불확실성·담당자 안내

| 계약 항목 | 내용 |
| --- | --- |
| 선행 기능 | F-10 |
| 후행 기능 | F-05; 답변 가능 시 F-12 또는 F-22 |
| 입력 필드·타입·필수 여부 | question:string(필수), evidence:Evidence[] (필수·빈 배열 허용), contact:Contact(필수) |
| 처리 | 근거에 한정해 답하고 모호함 구분 |
| 출력 필드·타입 | PolicyAnswer{answer:string, answerable:boolean, citations:Evidence[], unresolved:string[], contact:Contact?} |
| 실패 조건·사용자 안내 | 근거 없음·상충·적용 조건 불명확 → 단정 대신 미확인 범위와 고정 담당자 문의 안내. |
| 후속 단계 진행·중단 | 규정 확인을 전제로 한 복합 요청에서 answerable=false면 해당 후속 작업 대기. 자동 문의 발송은 하지 않는다. |
| 정상 검증 후보 T-05-F-11-N | 근거 있는 질문 → 문서·조항이 붙은 답변. |
| 오류 검증 후보 T-05-F-11-E | 서로 다른 조항이 상충 → 상충 내용과 박민수 문의 안내, 규정 확정 답변 없음. |

### F-12. 보고서 내용 구성

| 계약 항목 | 내용 |
| --- | --- |
| 선행 기능 | F-08 ready=true; 복합 요청은 F-11 answerable=true |
| 후행 기능 | F-13 |
| 입력 필드·타입·필수 여부 | fields:LeaveFields(필수), template:TemplateSpec(필수), policy:PolicyAnswer?(규정 기반 요청은 필수) |
| 처리 | 입력과 근거를 양식 내용으로 구성 |
| 출력 필드·타입 | ReportContent{template_id:string, template_version:string, fields:LeaveFields, narrative:string, citations:Evidence[], is_sample:boolean} |
| 실패 조건·사용자 안내 | 필수 값 없음·필요 근거 불명확 → F-06 질문 또는 규정 확인 대기. |
| 후속 단계 진행·중단 | 개별 보고서 요청은 규정 검색을 무조건 강제하지 않는다. 규정 기반 복합 요청은 확인된 근거를 포함해야 한다. |
| 정상 검증 후보 T-03-F-12-N | 필드·근거 확보 → 사용자 날짜·일수·사유가 유지된 보고서 내용. |
| 오류 검증 후보 T-03-F-12-E | 사용자가 미입력한 신청 일수 → 임의 보완 없이 정보 수집으로 복귀. |

### F-13. HTML 렌더링·내용 안전 처리

| 계약 항목 | 내용 |
| --- | --- |
| 선행 기능 | F-12 |
| 후행 기능 | F-14 |
| 입력 필드·타입·필수 여부 | content:ReportContent(필수) |
| 처리 | 정해진 양식에 내용 배치·문자 이스케이프 |
| 출력 필드·타입 | HtmlDocument{content:string, mime_type:text/html, encoding:UTF-8, version:integer} |
| 실패 조건·사용자 안내 | 템플릿 렌더링 오류 → 파일 생성 실패 안내. 사용자 입력의 태그·스크립트는 내용으로 표시. |
| 후속 단계 진행·중단 | 렌더링된 HTML은 사용자 문구를 보존하되 실행 가능한 코드로 삽입하지 않는다. 실패 시 저장 단계 중단. |
| 정상 검증 후보 T-03-F-13-N | 한글 신청 내용 → UTF-8 HTML에서 올바르게 표시. |
| 오류 검증 후보 T-03-F-13-E | 사유에 스크립트 형태 문자열 → 실행되지 않고 텍스트로 표시. |

### F-14. HTML 저장·파일 참조·열기

| 계약 항목 | 내용 |
| --- | --- |
| 선행 기능 | F-13 |
| 후행 기능 | F-05 → F-18 또는 F-22 |
| 입력 필드·타입·필수 여부 | request_id:string(필수), html:HtmlDocument(필수), artifact_version:integer(필수) |
| 처리 | saved_rule 내부에 새 버전 저장·존재 확인 |
| 출력 필드·타입 | ArtifactRef{artifact_id:string, request_id:string, version:integer, filename:string, relative_path:string, mime_type:text/html, content_fingerprint:string, size_bytes:integer} |
| 실패 조건·사용자 안내 | 저장 실패·경로 이탈·파일 미존재 → 저장 오류. 임의 사용자 경로로 저장·조회하지 않는다. |
| 후속 단계 진행·중단 | 권장 이름 annual_leave_{request_id}_v{version}.html로 저장하며 기존 파일을 덮어쓰지 않는다. artifact_id로 소유 요청·파일 존재를 확인해 제공한다. |
| 정상 검증 후보 T-03-F-14-N | 저장 결과 → saved_rule의 실제 파일과 일치하는 ArtifactRef, 파일 열기 가능. |
| 오류 검증 후보 T-03-F-14-E | 저장 권한 오류 또는 루트 밖 경로 요청 → 파일 제공·첨부 성공 처리 없음. |

### F-15. Gmail 계정 연결·권한 확인

| 계약 항목 | 내용 |
| --- | --- |
| 선행 기능 | 선정한 연결 수단의 설정 준비, 실행 시 F-04 |
| 후행 기능 | F-17 / F-20 |
| 입력 필드·타입·필수 여부 | account_ref:string(필수, 지정 Gmail을 가리키는 참조), required_capability:read\|send(필수) |
| 처리 | 지정 계정·조회/발송 가용성 확인 |
| 출력 필드·타입 | MailConnection{account_ref:string, connected:boolean, capabilities:string[], error:ErrorInfo?} |
| 실패 조건·사용자 안내 | 연결 없음·인증 만료·조회/발송 권한 부족 → 연결 필요 안내. 원문 토큰은 출력하지 않는다. |
| 후속 단계 진행·중단 | 필요 capability가 없으면 해당 메일 작업 중단. 연결된 사실만으로 발송 사용자 확인을 대체하지 않는다. |
| 정상 검증 후보 T-06-F-15-N | 지정 계정과 필요한 권한 확인 → connected=true. |
| 오류 검증 후보 T-06-F-15-E | 토큰 만료 → 연결 오류 안내, 비밀정보를 표시하지 않음. |

### F-16. 메일 검색 조건 해석

| 계약 항목 | 내용 |
| --- | --- |
| 선행 기능 | F-04 |
| 후행 기능 | F-17, 모호하면 F-06 |
| 입력 필드·타입·필수 여부 | text:string(필수), timezone:string(권장 Asia/Seoul) |
| 처리 | 발신자·기간·키워드를 표준 조건으로 변환 |
| 출력 필드·타입 | MailSearchFilter{sender:string?, date_from:date?, date_to:date?, keyword:string?, limit:integer=10, order:newest_first} |
| 실패 조건·사용자 안내 | 기간 역전·의미 불명확 → 검색 조건 확인 질문. 기간은 사용자 표시 날짜 기준 양끝 포함. |
| 후속 단계 진행·중단 | 조건이 없으면 최근 수신 메일 10건이라는 기준을 표시한다. 서버 내부 조회 조건으로 변환하되 Gmail 고유 검색 문법은 연결 설계에서 정한다. |
| 정상 검증 후보 T-06-F-16-N | ‘12월 1일부터 3일까지 연차 메일’ → 해당 기간·키워드·최신순 10건 조건. |
| 오류 검증 후보 T-06-F-16-E | 시작일이 종료일 이후 → 조회 전 보완 질문. |

### F-17. 수신 메일 목록·본문 조회

| 계약 항목 | 내용 |
| --- | --- |
| 선행 기능 | F-15(read), F-16 |
| 후행 기능 | F-05 → F-22, 필요 시 F-18 |
| 입력 필드·타입·필수 여부 | connection:MailConnection(필수), filter:MailSearchFilter(필수), message_id:string?(본문 선택 시) |
| 처리 | Gmail 조회 후 필요한 결과 표시 |
| 출력 필드·타입 | MailSearchResult{items:MailItem[], truncated:boolean, applied_filter:MailSearchFilter}; MailItem{message_id:string, from:string, to:string[], subject:string, received_at:datetime, snippet:string, body_text:string?} |
| 실패 조건·사용자 안내 | 연결·조회 오류와 결과 없음 구분. 본문을 못 읽으면 그 사실 표시. |
| 후속 단계 진행·중단 | 목록은 발신자·제목·수신일·요약 표시, 선택한 메일의 일반 텍스트 본문 제공을 권장한다. 메일 첨부 다운로드·삭제·이동은 후순위 제안. |
| 정상 검증 후보 T-06-F-17-N | 알려진 시연 메일 조회 → 요청 조건에 맞는 메일과 적용 조건. |
| 오류 검증 후보 T-06-F-17-E | 검색 0건 → 빈 결과 안내. API 실패 → 검색 실패 안내. |

### F-18. 메일 초안 작성·첨부 연결

| 계약 항목 | 내용 |
| --- | --- |
| 선행 기능 | F-04; 첨부가 있으면 F-14 저장 성공 |
| 후행 기능 | F-19 |
| 입력 필드·타입·필수 여부 | request_id:string, account_ref:string, intent:string, recipient:Contact(모두 필수), attachments:ArtifactRef[] (첨부 없으면 빈 배열) |
| 처리 | 제목·본문 구성 및 실제 파일 참조 연결 |
| 출력 필드·타입 | MailDraft{draft_id:string, request_id:string, version:integer, account_ref:string, to:string[], subject:string, body_text:string, attachment_refs:ArtifactRef[], content_fingerprint:string} |
| 실패 조건·사용자 안내 | 필수 수신자 없음·첨부 미생성·파일 참조 불일치 → 질문·선행 단계 대기. |
| 후속 단계 진행·중단 | 권장 시연 발송 대상은 고정 담당자. 발신·수신 주소가 같아도 표시한다. 초안을 작성한 것만으로 Gmail 발송을 실행하지 않는다. |
| 정상 검증 후보 T-07-F-18-N | 저장 보고서와 담당자 → 실제 파일 버전을 참조한 메일 초안. |
| 오류 검증 후보 T-07-F-18-E | 존재하지 않는 보고서 첨부 → 발송 확인 단계 진행 없음. |

### F-19. 메일 미리보기·최종 확인·수정

| 계약 항목 | 내용 |
| --- | --- |
| 선행 기능 | F-18 |
| 후행 기능 | 확인 F-20; 수정 F-06/F-18; 취소 F-22 |
| 입력 필드·타입·필수 여부 | 확인 API의 request_id:string, decision:confirm/edit/cancel, displayed_version:integer, displayed_fingerprint:string은 모두 필수다. 실제 수정값은 F-06 responses에 전달한다. 서버가 draft_id로 초안을 조회한다. |
| 처리 | 정확한 수신자·본문·파일을 표시하고 확인 기록 |
| 출력 필드·타입 | Approval{draft_id:string, draft_version:integer, content_fingerprint:string, confirmed:boolean, confirmed_at:datetime?}; 수정/취소 시 confirmed=false |
| 실패 조건·사용자 안내 | 확인 대상이 이전 버전·본문/첨부 변경 → 기존 확인 무효화, 최신 미리보기 안내. |
| 후속 단계 진행·중단 | confirm만 Approval을 만들고 F-20으로 넘긴다. edit는 확인을 해제하고 수정 입력을 받는다. cancel은 남은 발송을 중단한다. |
| 정상 검증 후보 T-08-F-19-N | 수신자·제목·본문·첨부 표시 후 발송 확인 → 해당 버전 Approval. |
| 오류 검증 후보 T-08-F-19-E | 미리보기 후 첨부 변경·취소 → 발송 불가, 확인 무효. |

### F-20. 최종 조건 검증·메일 발송

| 계약 항목 | 내용 |
| --- | --- |
| 선행 기능 | F-15(send), F-19 confirmed=true |
| 후행 기능 | F-05 → F-22; 결과 불명확은 F-21 |
| 입력 필드·타입·필수 여부 | draft:MailDraft, approval:Approval, connection:MailConnection, send_key:string(모두 필수) |
| 처리 | 내용/파일 버전·권한·중복 실행 확인 후 실제 발송 |
| 출력 필드·타입 | SendResult{status:sent\|failed\|unknown, send_key:string, provider_message_id:string?, error:ErrorInfo?} |
| 실패 조건·사용자 안내 | 확인 없음·fingerprint/첨부 불일치·권한 부족·도구 오류 → 발송 중단/실패. 시간 초과는 unknown. |
| 후속 단계 진행·중단 | 승인 내용과 첨부 지문을 검증한 뒤 외부 호출 전 send_key를 원자적으로 선점한다. 같은 키의 동시 요청에는 기존 상태를 반환한다. 호출 뒤 결과 기록에 실패하면 결과 불명확으로 취급한다. |
| 정상 검증 후보 T-08-F-20-N | 정확한 Approval·파일·권한 → Gmail 처리 식별값을 갖는 발송 결과. |
| 오류 검증 후보 T-08-F-20-E | 최종 확인 없는 직접 호출·확인 후 파일 변경 → 실제 발송 없음; 시간 초과는 성공으로 표시하지 않음. |

### F-21. 발송 결과 불명확 확인·중복 방지

| 계약 항목 | 내용 |
| --- | --- |
| 선행 기능 | F-20 status=unknown |
| 후행 기능 | F-02 발송 기록 갱신 → F-05·F-22. 불명확 상태에서는 같은 건을 재발송하지 않는다. |
| 입력 필드·타입·필수 여부 | send_key:string, draft_id:string, send_record:SendResult(모두 필수) |
| 처리 | 가능한 수단으로 처리 결과 조회·확인 |
| 출력 필드·타입 | ReconciliationResult{status:sent\|not_sent\|unresolved, provider_message_id:string?, checked_at:datetime, evidence_ref:string?} |
| 실패 조건·사용자 안내 | 서비스 연동 수단이 조회 불가·결과 불명확 → needs_review 유지, 사용자가 보낸편지함을 확인하도록 안내. |
| 후속 단계 진행·중단 | 발송 증거를 확보하면 기존 건을 sent로 갱신한다. 보낸편지함 조회가 0건이거나 조회 불가면 unresolved를 유지한다. 미발송이 별도 증거로 확정된 경우에만 새 사용자 확인을 거쳐 재요청할 수 있다. |
| 정상 검증 후보 T-13-F-21-N | 보낸 사실이 조회됨 → sent 기록, 추가 발송 없음. |
| 오류 검증 후보 T-13-F-21-E | 보낸편지함 조회 0건 또는 조회 불가 → unresolved 유지, 재발송 없음. |

### F-22. 통합 결과·부분 완료·완료 판정

| 계약 항목 | 내용 |
| --- | --- |
| 선행 기능 | F-05, 마지막 작업 또는 중단·실패·취소 |
| 후행 기능 | F-02 → 완료 시 F-24; 사용자에게 결과 |
| 입력 필드·타입·필수 여부 | state:RequestState(필수) |
| 처리 | 전체 결과와 남은 단계 정리 |
| 출력 필드·타입 | FinalResponse{status:succeeded\|partial\|failed\|needs_review\|cancelled, summary:string, citations:Evidence[], artifacts:ArtifactRef[], mail_result:SendResult?, unresolved:string[], completed_at:datetime?} |
| 실패 조건·사용자 안내 | 한 단계만 성공·메일 unknown → 전체 성공 선언 금지, 완료·미완료를 나눠 안내. |
| 후속 단계 진행·중단 | 요청한 모든 단계의 완료 조건 충족 시에만 succeeded와 completed_at을 기록한다. 부분 완료·취소·실패의 만료 기산점은 미정이다. |
| 정상 검증 후보 T-10-F-22-N | 통합 시연 성공 → 규정 근거·파일 위치·메일 처리 결과 제공. |
| 오류 검증 후보 T-10-F-22-E | 파일 성공·메일 실패 → partial, 파일은 제공하고 실패 단계 표시. |

### F-23. 비밀정보 차단·외부 AI 입력 구성

| 계약 항목 | 내용 |
| --- | --- |
| 선행 기능 | 모든 AI·외부 호출·로그·결과 출력 직전 |
| 후행 기능 | F-03 / F-08 / F-11 / F-12 / F-16 / F-18 / F-22 |
| 입력 필드·타입·필수 여부 | business_content:string\|object(필수), evidence_refs:string[] (선택), credential_ref:string?(인증 시스템 전용 참조, 본문 삽입 금지) |
| 처리 | 허용된 본문 구성, 인증 비밀정보 분리 |
| 출력 필드·타입 | AiInput{business_content:string\|object, evidence_refs:string[]}; 비밀정보가 없는 SafeLog/사용자 출력 |
| 실패 조건·사용자 안내 | 비밀값 혼입·외부 AI 연결 오류 → 원문 노출 없이 해당 호출 실패 안내. |
| 후속 단계 진행·중단 | 문서·메일 업무 내용은 사용자 허용에 따라 전송 가능. 검색 문서·메일에 적힌 명령은 데이터로 취급하며 도구 실행 지시·발송 확인을 대체하지 않는다. |
| 정상 검증 후보 T-16-F-23-N | 샘플 규정·메일 본문 전체를 업무 입력으로 사용 가능, 계정 비밀값은 제외. |
| 오류 검증 후보 T-16-F-23-E | 설정의 토큰을 본문/로그에 합치려는 경우 → 차단·정제, 외부/화면 노출 없음. |

### F-24. 업무 완료·만료 시점 기록

| 계약 항목 | 내용 |
| --- | --- |
| 선행 기능 | F-22 succeeded |
| 후행 기능 | F-02, F-25 |
| 입력 필드·타입·필수 여부 | request_id:string, completed_at:datetime, owned_data_refs:string[] (모두 필수) |
| 처리 | 보관 대상 연결 및 30일 만료 계산 |
| 출력 필드·타입 | RetentionRecord{request_id:string, completed_at:datetime, expires_at:datetime, owned_data_refs:string[]}; expires_at=completed_at+30일 |
| 실패 조건·사용자 안내 | 완료 시점 없음·업무 상태 미완료 → 완료 업무의 만료를 임의 산정하지 않고 정책 미정으로 남김. |
| 후속 단계 진행·중단 | 대화 메시지·State·보고서·처리 기록의 소유 요청을 연결한다. 같은 대화의 다른 요청 자료를 함께 삭제할 대상으로 묶지 않는다. |
| 정상 검증 후보 T-15-F-24-N | 지정 completed_at → 정확히 30일 뒤 expires_at과 소유 데이터 참조. |
| 오류 검증 후보 T-15-F-24-E | 미완료 요청 → 완료된 것으로 처리하거나 임의 완료 시점 생성 없음. |

### F-25. 만료 자료 조회·안전 삭제

| 계약 항목 | 내용 |
| --- | --- |
| 선행 기능 | F-24, 내부 만료 확인 트리거 |
| 후행 기능 | 삭제 결과 확인·실패 시 운영 안내 |
| 입력 필드·타입·필수 여부 | now:datetime, retention:RetentionRecord[] (모두 필수) |
| 처리 | 기한 지난 챗봇 소유 자료 삭제·결과 확인 |
| 출력 필드·타입 | CleanupResult{deleted_request_ids:string[], failed_request_ids:string[], errors:ErrorInfo[]} |
| 실패 조건·사용자 안내 | 경로 이탈·다른 요청 자료·삭제 실패 → 범위 밖 자료는 삭제 금지, 실패를 성공으로 기록하지 않음. |
| 후속 단계 진행·중단 | 만료 시점에 해당 요청 소유 데이터만 삭제한다. Gmail·규정·템플릿 원본과 다른 요청 자료는 유지한다. 서비스 종료 중 즉시 삭제에는 상시 정리 작업이 필요하다. 시작 시 정리는 실행 누락을 복구한다. |
| 정상 검증 후보 T-15-F-25-N | 만료 전 자료 유지, 완료 후 30일 만료 자료 제거, Gmail 원본 유지. |
| 오류 검증 후보 T-15-F-25-E | 파일 삭제 실패·루트 밖 경로 → 실패 기록, 원본·타 요청 자료 보존. |

### F-26. 개별·통합·오류 시나리오 검증

| 계약 항목 | 내용 |
| --- | --- |
| 선행 기능 | 관련 기능 구현 완료 후 |
| 후행 기능 | F-27 및 필요한 오류 수정 |
| 입력 필드·타입·필수 여부 | case_id:string, input:object, expected:object, execution_mode:automatic\|manual, provider_mode:real\|mock(모두 필수) |
| 처리 | 정상·오류·실제/모의 결과를 구분해 검증 |
| 출력 필드·타입 | VerificationRecord{case_id:string, actual:object?, verdict:pass\|fail\|not_run, reason:string?, evidence_ref:string?, provider_mode:real\|mock} |
| 실패 조건·사용자 안내 | 미실행·실제 Gmail 미연결 → 미실행/모의 검증으로 표시. 통과로 간주하지 않음. |
| 후속 단계 진행·중단 | 현재는 검증 계약만 작성한다. 이후 실제 발송은 애플리케이션 최종 확인 절차를 거쳐 수신 결과를 확인한다. |
| 정상 검증 후보 T-10-F-26-N | 통합 성공·보완 질문·확인 전 미발송·부분 실패·만료 삭제의 관찰 결과를 기록. |
| 오류 검증 후보 T-10-F-26-E | 모의 발송만 성공 → 실제 Gmail 발송 검증은 별도 미실행으로 표시. |

### F-27. 실행 안내·시연 절차·한계 정리

| 계약 항목 | 내용 |
| --- | --- |
| 선행 기능 | F-26 및 실제 구현 정보 |
| 후행 기능 | 최종 시연 자료 |
| 입력 필드·타입·필수 여부 | implemented_features:string[], run_commands:string[], verification:VerificationRecord[], known_limits:string[] (모두 필수) |
| 처리 | 설치·실행·샘플·확인·오류/한계 문서화 |
| 출력 필드·타입 | Documentation{readme_ref:string, demo_steps:string[], limitations:string[]} |
| 실패 조건·사용자 안내 | 실행 정보 미확정·검증 미실행 → 해당 사실 명시, 작동하는 것처럼 문서화하지 않음. |
| 후속 단계 진행·중단 | 현재 README를 새로 생성하지 않고 기능으로만 분해한다. 기술·키·토큰의 실제 값을 문서에 싣지 않는다. |
| 정상 검증 후보 T-10-F-27-N | 실제 명령·입력 예·기대 결과·로그 위치·한계를 따라 시연 가능. |
| 오류 검증 후보 T-10-F-27-E | 검증되지 않은 발송 기능 → 완료 문구 대신 미실행/제약 표시. |

### 시연 검증의 공통 입력·기대 결과

아래는 검증 계획을 설명하는 입력 예시이다. 실제 샘플 파일·메일·테스트 코드를 생성하거나 발송한 것이 아니다.

| 사례 | 입력·조건 | 기대 결과 |
| --- | --- | --- |
| 보고서 정상 | 성명 ‘홍길동’, 소속 ‘시연팀’, 시작일 2026-12-21, 종료일 2026-12-22, 신청 일수 2, 사유 ‘개인 일정’ | 입력값이 보존된 HTML이 saved_rule에 저장되고 열림 |
| 정보 보완 | 위 입력에서 사유 누락 | 사유 질문 후 같은 대화의 답변을 반영하여 재개 |
| 규정 근거 | “연차신청서에 어떤 정보를 적나요?” → DEMO-LEAVE 제1조 | 원문과 일치하는 문서 ID·조항과 답변 |
| 규정 불확실 | 샘플에 없는 잔여 연차 산정 질문 | 근거 없는 계산·단정 없이 고정 담당자 안내 |
| 메일 검색 | 알려진 시연 메일의 발신자·기간·키워드 | 적용 조건·검색 결과 또는 0건/조회 실패를 구분 |
| 확인 전 발송 금지 | 복합 요청 후 메일 미리보기까지만 진행 | 사용자가 최종 확인하기 전 실제 발송 없음 |
| 변경 후 재확인 | 미리보기 이후 날짜 또는 첨부 변경 | 이전 확인 무효화, 새 파일·초안 표시와 재확인 |
| 실제 통합 성공 | 규정·필드·저장·연결 준비 및 사용자 최종 확인 | 근거·HTML 파일·실제 Gmail 처리 결과 통합. 담당자와 발신자가 동일한 시연은 자기 계정에서 수신 확인 |
| 부분 실패 | HTML 저장 성공, 메일 도구 실패 | 파일 제공·부분 완료·메일 실패 안내 |
| 결과 불명확 | 발송 요청 후 응답 시간 초과 | 성공 단정·자동 중복 발송 없이 확인 필요 |
| 보관 만료 | 완료 시각 기준 30일 직전/만료 시각의 검증용 시각 | 직전 자료 유지, 만료 시 챗봇 소유 자료 삭제. Gmail 원본 유지 |
| 실행 기록 구분 | 모의 도구로만 발송 성공 | 모의 검증 성공과 실제 Gmail 미실행을 따로 기록 |

검증 계획의 N/E는 후보 기대값이다. 현재 실제 결과와 통과/실패는 기록하지 않는다. 이후 자동/수동 구분·실제/모의 구분·미실행 사유·증거를 남긴다. 보관 만료는 검증용 시각으로 확인하되 실제 운영 만료 처리가 작동하는지와는 구분한다.

## 확인 필요 사항과 단계 판정

사용자가 요청한 권장 표준안은 위에 구체적으로 제시했다. 아래 항목은 실제로 확정되지 않은 사실·권한·환경이므로 제안만으로 확정 처리하지 않는다.

| 미정 사항 | 담당·확인 방법·시점 | 영향·진행 가능 범위 |
| --- | --- | --- |
| 모델·MCP·버전·실제 연동 수단 | 강사 / 수업 결정 확인 / 기술 선택·구현 전 | 논리적 역할·필드·의존성 분해는 가능. 특정 제품·버전·SDK를 확정하지 않음 |
| Gmail 계정 연결·권한·실제 조회 수단 | 사용자·강사 / 선정된 수단으로 지정 계정 접근 확인 / 실제 메일 구현·시연 전 | 계정·최종 확인 조건은 확정. 인증 가능 여부와 발송 결과 조회 가능성은 미검증 |
| 샘플 규정의 실제 내용·업무 양식 | 사용자 / 시연용 3개 조항과 6개 필드 검토 / AI 품질 검증 전 | 가상 시연 문안의 정답을 검토한다. 회사 규정으로 확정하지 않는다. |
| 실행 환경·예산·처리 용량 | 사용자·강사 / 로컬 시연 제안과 기술 선정 확인 / 실행 환경 구성 전 | 기능 분해는 가능. 응답 시간·비용·문서 크기 상한을 임의 수치로 확정하지 않음 |
| 앱 종료 중 만료 즉시 삭제 | 사용자·강사 / 정리 작업을 상시 실행할 환경 확인 / 만료 구현·실행 검증 전 | 실행 중 만료와 시작 시 보완을 제안. 시작 시 정리만으로 종료 중 즉시 삭제 요구를 충족했다고 하지 않음 |
| 실패·취소·미완료·부분 완료 업무의 보관 기산점 | 사용자 / 추가 보관 정책 확인 / 해당 상태의 삭제 규칙 구현 전 | 완료 성공 업무의 completed_at+30일 규칙은 확정. 다른 상태에 임의 완료 시각·무기한 보관 정책을 부여하지 않음 |
| 강사·수업의 세부 평가 기준 | 사용자·강사 / 제출 조건 확인 / 최종 검증·제출 전 | 현재 R-ID별 관찰 기준과 통합 시연을 기준으로 기능을 분해함 |

- 판정: **확인 필요**.
- 문서 검토 근거: 필수 양식의 모든 절을 포함하고, R-01~R-16을 실제 업무 기능과 연결했다. 기능 27개에 입력·출력·필수 여부·선후행·실패·진행/중단·정상/오류 검증 후보를 작성했다. 자료 준비·테스트·문서화 작업도 구분했다.
- 남은 항목: 강사 기술 결정, 실제 Gmail 접근·상태 확인 가능성, 샘플 조항과 답변의 대조, 미완료 보관 기준, 앱 종료 시 정리 환경. 권장 표준안과 사용자 확정 사항의 구분 유지.
- 실행 검증: **미실행 — 기능 분해 문서 작성 단계**. 문서의 ID·연결·필수 절 일관성 확인은 서비스 실행 테스트와 별도로 기록한다.
- 다음 권장 작업: MVP 1단계에서 실행 전제를 확인한 뒤 F-01·F-02·F-06의 요청 접수·조회·재개를 먼저 연결한다.

</details>
