"""STEP 6-2. 기존 OpenAI 설정과 가상 업무 자료만 사용하는 로컬 검증 서버."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.responses import JSONResponse
import uvicorn


def isolated_app(root: Path):
    # 설정을 읽기 전에 Gmail과 기존 대화·신청서 저장소를 격리한다.
    os.environ.update(AI_PROVIDER="openai", GMAIL_ADAPTER="mock", GMAIL_CLIENT_JSON="",
                      GMAIL_ACCOUNT="demo-inbox@example.invalid", CONTACT_NAME="시연담당자",
                      CONTACT_EMAIL="contact@example.invalid", RUNTIME_DIR=str(root / "state"),
                      REPORTS_DIR=str(root / "files"))
    from app.main import app
    from app.integrations.demo_inbox import DemoInbox
    from app.services.workflow import workflow_service as svc

    config = svc.config
    if (not isinstance(svc.gateway, DemoInbox) or svc.delivery.gateway is not svc.gateway
            or config.gmail_enabled or config.gmail_account != DemoInbox.account
            or config.contact_email != "contact@example.invalid" or config.contact_name != "시연담당자"
            or config.runtime_dir != (root / "state").resolve()
            or config.reports_dir != (root / "files").resolve()):
        raise SystemExit("모의 수신함과 임시 저장소 설정을 확인하세요.")
    if (config.ai_provider != "openai" or not config.ai_model
            or config.ai_api_key.get_secret_value() in {"", "your_api_key_here"}):
        raise SystemExit("AI_NOT_CONFIGURED")
    @app.middleware("http")
    async def verification_screen(request, call_next):
        if request.method == "POST" and request.headers.get("origin") != "http://127.0.0.1:8076":
            return JSONResponse(status_code=403, content={"error": {
                "code": "LOCAL_SCREEN_REQUIRED", "message": "OpenAI 검증 화면에서 요청하세요."}})
        response = await call_next(request)
        response.headers["X-Frame-Options"] = "DENY"
        if request.url.path == "/api/mail/connection":
            response.headers["X-Office-OpenAI-Test"] = "1"
        return response

    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1"])
    return app


if __name__ == "__main__":
    with TemporaryDirectory(prefix="office-openai-") as directory:
        uvicorn.run(isolated_app(Path(directory)), host="127.0.0.1", port=8076,
                    access_log=False, proxy_headers=False)
