"""앱 설정을 import하기 전에 자동 테스트를 실제 계정과 저장소에서 분리한다."""
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest


def pytest_configure(config):
    directory = TemporaryDirectory(prefix="office-tests-")
    config.add_cleanup(directory.cleanup)
    env = pytest.MonkeyPatch()
    config.add_cleanup(env.undo)
    for key in ("AI_API_KEY", "OPENAI_API_KEY", "GMAIL_CLIENT_JSON"):
        env.delenv(key, raising=False)
    env.setenv("PYTHON_DOTENV_DISABLED", "1")
    env.setenv("AI_PROVIDER", "disabled")
    env.setenv("GMAIL_ADAPTER", "disabled")
    env.setenv("CALENDAR_ADAPTER", "disabled")
    env.setenv("GMAIL_ACCOUNT", "test@example.invalid")
    env.setenv("CONTACT_EMAIL", "demo@example.invalid")
    env.setenv("CONTACT_NAME", "시연담당자")
    env.setenv("RUNTIME_DIR", str(Path(directory.name) / "state"))
    env.setenv("REPORTS_DIR", str(Path(directory.name) / "files"))
