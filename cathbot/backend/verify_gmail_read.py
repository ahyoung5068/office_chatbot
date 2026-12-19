"""STEP 6-3-2. 기존 OAuth로 로컬 수신함만 검증하는 독립 실행 진입점."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory

import uvicorn


if __name__ == "__main__":
    with TemporaryDirectory(prefix="office-gmail-read-") as root:
        # 설정 모듈이 .env를 읽기 전에 이 프로세스의 실행 범위를 고정한다.
        os.environ.update(GMAIL_ADAPTER="oauth_readonly", AI_PROVIDER="disabled",
                          RUNTIME_DIR=str(Path(root) / "state"), REPORTS_DIR=str(Path(root) / "files"))
        from app.main import app
        from app.services.workflow import workflow_service
        from starlette.middleware.trustedhost import TrustedHostMiddleware

        if not workflow_service.gateway.read_only or workflow_service.config.ai_provider != "disabled":
            raise SystemExit("조회 전용 설정을 확인하세요.")
        app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
        uvicorn.run(app, host="127.0.0.1", port=8077, access_log=False)
