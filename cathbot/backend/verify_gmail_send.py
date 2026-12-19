"""본인 발송 검증. --with-openai를 명시한 경우에만 유료 시연 초안 한 건을 준비한다."""
import argparse
from functools import partial
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from dotenv import load_dotenv
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.responses import JSONResponse
import uvicorn

ORIGIN = "http://127.0.0.1:8078"
INTEGRATION_ORIGIN = "http://127.0.0.1:8079"
DEMO = ("연차 규정을 확인해서 연차신청서를 작성하고 담당자에게 메일로 보내줘. "
        "시연팀 홍길동이고, 2026년 12월 21일부터 22일까지 2일이야. "
        "메일 제목에 [연차시연-01]을 넣어줘.")


def configure(root, *, with_openai=False):
    # app.core.config가 설정을 고정하기 전에 이 프로세스에만 적용한다.
    load_dotenv(Path(__file__).resolve().parents[1] / ".env", override=False)
    account = os.getenv("GMAIL_ACCOUNT", "").strip()
    if not account or account.count("@") != 1 or any(c in account for c in ",;<>\r\n "):
        raise SystemExit("지정된 Gmail 계정을 확인하세요.")
    os.environ.update(GMAIL_ADAPTER="oauth", CALENDAR_ADAPTER="disabled", GMAIL_ACCOUNT=account, CONTACT_EMAIL=account,
                      CONTACT_NAME="테스트 담당자", AI_PROVIDER="openai" if with_openai else "disabled",
                      RUNTIME_DIR=str(root / "state"), REPORTS_DIR=str(root / "files"))


def prepare_demo(service):
    """고정 가상 자료만 사용한다. 수신함 읽기와 메일 승인은 수행하지 않는다."""
    from app.api.schemas.requests import CreateRequest, RespondRequest

    connection = service.gateway.connection()
    if not connection.connected or "send" not in connection.capabilities:
        raise SystemExit("본인 Gmail 연결을 확인하세요. 시연을 시작하지 않았습니다.")
    first = service.submit(CreateRequest(text=DEMO))
    if (first.status != "waiting_input" or first.missing_fields != ["reason"]
            or [c.clause_id for c in first.citations] != ["제1조", "제2조"]
            or first.fields.employee_name != "홍길동" or first.fields.department != "시연팀"
            or str(first.fields.start_date) != "2026-12-21" or str(first.fields.end_date) != "2026-12-22"
            or first.fields.requested_days != 2 or first.fields.reason is not None):
        raise SystemExit("시연 규정 또는 추출한 신청 정보가 기준과 다릅니다. 발송하지 않았습니다.")
    view = service.respond(first.request_id, RespondRequest(
        action="answer", answer="개인 일정", expected_revision=first.revision))
    if (view.status != "waiting_confirmation" or not view.draft or view.mail_result
            or view.draft.to != [service.config.gmail_account]
            or len(view.artifacts) != 1 or view.draft.attachments != view.artifacts
            or view.fields.reason != "개인 일정" or "[연차시연-01]" not in view.draft.subject):
        raise SystemExit("신청서 또는 초안 검증에 실패했습니다. 발송하지 않았습니다.")
    return view.request_id


async def local_screen(request, call_next, *, prepared=None):
    # 다른 웹 페이지와 Swagger에서의 승인 요청을 거부한다.
    origin = INTEGRATION_ORIGIN if prepared else ORIGIN
    if request.method == "POST" and (
        request.headers.get("origin") != origin
        or request.headers.get("sec-fetch-site") != "same-origin"
        or request.headers.get("referer") != origin + "/"
    ):
        return JSONResponse(status_code=403, content={"error": {
            "code": "LOCAL_SCREEN_REQUIRED", "message": "본인 발송 테스트 화면에서 진행해 주세요."}})
    if prepared and request.method == "POST":
        # 준비된 초안의 제목·본문 편집 및 직접 확인만 허용한다. 새 유료 호출은 차단한다.
        path = request.url.path
        try:
            data = await request.json()
        except ValueError:
            data = None
        allowed = False
        if isinstance(data, dict):
            if path == f"/api/requests/{prepared}/responses":
                allowed = (data.get("action") == "edit" and isinstance(data.get("edits"), dict)
                           and set(data["edits"]) <= {"subject", "body_text"})
            elif path.startswith("/api/mail/drafts/") and path.endswith("/confirmation"):
                allowed = data.get("request_id") == prepared and data.get("decision") in ("confirm", "cancel")
        if not allowed:
            return JSONResponse(status_code=403, content={"error": {
                "code": "DEMO_ONLY", "message": "준비된 초안의 제목과 본문만 수정할 수 있습니다."}})
    response = await call_next(request)
    response.headers["X-Frame-Options"] = "DENY"
    if request.url.path == "/api/mail/connection":
        response.headers["X-Office-Self-Test"] = "1"
        if prepared:
            response.headers["X-Office-Integration"] = prepared
    return response


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--with-openai", action="store_true", help="실제 OpenAI로 연차 초안 1건 준비 (유료)")
    integrated = parser.parse_args().with_openai
    with TemporaryDirectory(prefix="office-gmail-send-") as directory:
        root = Path(directory)
        configure(root, with_openai=integrated)
        from app.main import app
        from app.services.workflow import workflow_service

        config = workflow_service.config
        if (config.ai_provider != ("openai" if integrated else "disabled") or config.mock_inbox or not config.gmail_enabled
                or config.gmail_read_only or config.contact_email != config.gmail_account
                or config.runtime_dir != (root / "state").resolve()
                or config.reports_dir != (root / "files").resolve()):
            raise SystemExit("본인 발송 테스트 설정을 확인하세요.")
        prepared = None
        if integrated:
            from app.integrations.ai import AiError
            from app.core.errors import AppError, ProviderError
            try:
                prepared = prepare_demo(workflow_service)
            except AiError as exc:
                raise SystemExit(f"OpenAI 검증 중단 ({exc.code}). 발송하지 않았습니다.") from None
            except (AppError, ProviderError, OSError):
                raise SystemExit("연동 또는 저장 실패로 중단했습니다. 발송하지 않았습니다.") from None
            print("규정 2개, 성명·소속 분리, 사유 보완, 첨부 1개 확인. 본인 승인 대기.", flush=True)
        app.middleware("http")(partial(local_screen, prepared=prepared))
        app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1"])
        uvicorn.run(app, host="127.0.0.1", port=8079 if integrated else 8078,
                    access_log=False, proxy_headers=False)
