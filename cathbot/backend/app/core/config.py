"""환경 변수는 설정 경계에서만 읽고, 비밀값은 응답에 포함하지 않는다."""
from dataclasses import dataclass, field
import os
from pathlib import Path

from pydantic import SecretStr

PROJECT_ROOT = Path(__file__).resolve().parents[3]
if (PROJECT_ROOT / ".env").is_file():
    from dotenv import load_dotenv

    load_dotenv(PROJECT_ROOT / ".env", override=False)


def project_path(value: str) -> Path:
    path = Path(value)
    return (path if path.is_absolute() else PROJECT_ROOT / path).resolve()


@dataclass(frozen=True)
class Settings:
    project_root: Path = PROJECT_ROOT
    frontend_dir: Path = PROJECT_ROOT / "frontend"
    reports_dir: Path = project_path(os.getenv("REPORTS_DIR", "../saved_rule"))
    runtime_dir: Path = project_path(os.getenv("RUNTIME_DIR", "backend/data/runtime"))
    policies_dir: Path = PROJECT_ROOT / "backend/data/policies"
    gmail_enabled: bool = os.getenv("GMAIL_ADAPTER") in {"oauth", "oauth_readonly"}
    gmail_read_only: bool = os.getenv("GMAIL_ADAPTER") == "oauth_readonly"
    calendar_enabled: bool = os.getenv("CALENDAR_ADAPTER", os.getenv("GMAIL_ADAPTER")) == "oauth"
    mock_inbox: bool = field(default_factory=lambda: os.getenv("GMAIL_ADAPTER") == "mock")
    templates_dir: Path = PROJECT_ROOT / "backend/data/templates"
    ai_provider: str = field(default_factory=lambda: os.getenv("AI_PROVIDER", "").strip().lower())
    ai_model: str = field(default_factory=lambda: os.getenv("AI_MODEL", "").strip())
    ai_api_key: SecretStr = field(
        default_factory=lambda: SecretStr(os.getenv("AI_API_KEY", "").strip()), repr=False
    )
    contact_name: str = os.getenv("CONTACT_NAME", "박민수")
    contact_email: str = os.getenv("CONTACT_EMAIL", "niceguytot@gmail.com")
    gmail_account: str = os.getenv("GMAIL_ACCOUNT", "niceguytot@gmail.com")


settings = Settings()
