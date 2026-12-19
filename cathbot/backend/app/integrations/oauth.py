"""명시적으로 실행한 경우에만 OAuth 동의 화면을 연다."""
import json
import os
from pathlib import Path
from threading import Lock

from app.core.config import settings
from app.core.errors import ProviderError

SCOPES = ["https://www.googleapis.com/auth/gmail.readonly",
          "https://www.googleapis.com/auth/gmail.send"]
SERVICE = "office-chatbot.gmail.oauth"
_lock = Lock()
_cached = {}


def _client_file():
    raw = os.environ.get("GMAIL_CLIENT_JSON")
    if not raw:
        return None
    path = Path(raw).expanduser().resolve()
    if not path.is_file() or path.is_relative_to(settings.project_root):
        return None
    return path


def access_token(service=SERVICE, scopes=SCOPES):
    """서버에서 대화형 인증을 시작하거나 토큰을 요청 상태에 저장하지 않는다."""
    if not settings.gmail_enabled:
        return None
    path = _client_file()
    if not path:
        return None
    try:
        import keyring
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        with _lock:
            key = (service, settings.gmail_account, tuple(scopes))
            cached = _cached.get(key)
            if cached is not None and cached.valid:
                return cached.token
            refresh = keyring.get_password(service, settings.gmail_account)
            if not refresh:
                return None
            installed = json.loads(path.read_text(encoding="utf-8"))["installed"]
            cred = Credentials(None, refresh_token=refresh, client_id=installed["client_id"],
                               client_secret=installed["client_secret"], scopes=scopes,
                               token_uri="https://oauth2.googleapis.com/token")
            cred.refresh(Request())
            if not cred.token or (cred.granted_scopes and not set(scopes).issubset(cred.granted_scopes)):
                raise ProviderError()
            _cached[key] = cred
            return cred.token
    except Exception:
        # OAuth 라이브러리와 OS 자격 증명 저장소의 원문은 반환하지 않는다.
        raise ProviderError() from None


def save_credentials(service, scopes, credentials):
    import keyring
    with _lock:
        keyring.set_password(service, settings.gmail_account, credentials.refresh_token)
        _cached.pop((service, settings.gmail_account, tuple(scopes)), None)


def authorize():
    path = _client_file()
    if not settings.gmail_enabled or not path:
        raise SystemExit("Gmail 사용 설정과 프로젝트 외부의 데스크톱 OAuth 설정 파일을 확인하세요.")
    from google_auth_oauthlib.flow import InstalledAppFlow
    from app.integrations.gmail import gmail_request

    flow = InstalledAppFlow.from_client_secrets_file(
        str(path), scopes=SCOPES, autogenerate_code_verifier=True,
    )
    credentials = flow.run_local_server(
        host="127.0.0.1", port=0, prompt="consent", access_type="offline",
        authorization_prompt_message="브라우저에서 지정 계정으로 인증해 주세요.",
    )
    address = gmail_request(credentials.token, "profile").get("emailAddress")
    if (not credentials.refresh_token or not isinstance(address, str)
            or address.casefold() != settings.gmail_account.casefold()
            or (credentials.granted_scopes and not set(SCOPES).issubset(credentials.granted_scopes))):
        raise SystemExit("계정 또는 권한을 확인하세요. 새 인증 정보를 저장하지 않았습니다.")
    save_credentials(SERVICE, SCOPES, credentials)
    print("지정된 계정의 인증을 완료했습니다. 메일은 발송하지 않았습니다.")


if __name__ == "__main__":
    try:
        authorize()
    except Exception:
        raise SystemExit("Gmail 인증에 실패했습니다. 설정과 권한을 확인하세요.") from None
