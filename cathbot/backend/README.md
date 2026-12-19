# 오피스챗봇 백엔드

<!-- current-step8 -->
## STEP 8-6 · 2026-12-19

[최신 검사](../docs/step8-results.md)는 tests와 step8_tests를 함께 실행한다. 일반 서버는 app.main:app, 조회 전용 실습은 step8_app:create_app --factory다. [연결과 권한](../docs/step8-delivery.md)을 확인한다.

[설치·기동과 Gmail 인증 분리 절차](../README.md) · [API 명세](../docs/api-spec.md) · [테스트 결과](../docs/api-test-results.md)

[실제 통합 검증](../docs/step6-4-test-results.md) · [최종 회귀 및 만료 검사](../docs/step7-test-results.md)

PowerShell에서 이 폴더의 `./verify-api.ps1`을 실행하면 Python 3.15.2 확인, 로컬 가상환경 준비, 개발 의존성 설치와 pytest 검사를 차례로 수행한다. 실제 Gmail은 호출하지 않는다. STEP 8 조회 전용 검사도 포함하려면 [전체 검사 명령](../docs/step8-results.md#다음-계정에서-재검사)으로 tests와 step8_tests를 함께 지정한다.

기동 명령은 `./.venv/Scripts/python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000`이다. Swagger UI는 http://127.0.0.1:8000/docs 에서 확인한다.

app/api는 입출력, services/workflow.py는 상태 전이, repositories는 SQLite·시연 자료, integrations는 외부 서비스 연결을 맡는다. 실제 OAuth 동의 절차는 일반 서버 기동과 분리했다. 초기 구조의 테스트와 현재 테스트의 차이는 검증 기록을 참조한다.
