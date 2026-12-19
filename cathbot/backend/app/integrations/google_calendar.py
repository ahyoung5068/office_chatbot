"""지정 Gmail 계정의 캘린더에 승인받은 종일 일정만 기록한다."""
from datetime import timedelta
import http.client
import json
import logging
from threading import Lock
from urllib.parse import quote

from app.core.errors import AppError, ProviderError
from app.integrations import oauth

SERVICE = "office-chatbot.calendar.oauth"
SCOPES = ["https://www.googleapis.com/auth/calendar.events.owned"]
_consent = Lock()
# 기본 OAuth 콜백 서버가 인증 코드가 포함된 요청 주소를 INFO로 남기지 않도록 한다.
logging.getLogger("google_auth_oauthlib.flow").setLevel(logging.WARNING)


def calendar_request(token, path, body=None):
    conn = http.client.HTTPSConnection("www.googleapis.com", timeout=10)
    try:
        conn.request("GET" if body is None else "POST", path,
                     body=None if body is None else json.dumps(body).encode(),
                     headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
        response = conn.getresponse()
        if response.status in (404, 409):
            return response.status, {}
        if response.status in (400, 401, 403):
            raise AppError("CALENDAR_ACCESS", "Google Calendar API 사용 설정과 계정 권한을 확인해 주세요.", 503)
        if not 200 <= response.status < 300:
            raise ProviderError()
        data = json.loads(response.read())
        if not isinstance(data, dict) or "error" in data:
            raise ProviderError()
        return response.status, data
    except (OSError, http.client.HTTPException, ValueError):
        raise ProviderError() from None
    finally:
        conn.close()


class CalendarGateway:
    def __init__(self, account, transport=calendar_request, token_source=oauth.access_token):
        self.account = account
        self.transport = transport
        self.token_source = token_source
        # 기본 캘린더의 ID를 지정해 다른 계정으로 동의해도 그 계정에 쓰지 않는다.
        self.path = "/calendar/v3/calendars/" + quote(account, safe="") + "/events"

    def _verify(self, token):
        if token:
            _, data = self.transport(token, self.path + "?maxResults=1&fields=accessRole")
            if data.get("accessRole") == "owner":
                return token
        raise AppError("CALENDAR_UNAVAILABLE", "지정된 Gmail 계정으로 Google 캘린더를 연결해 주세요.", 503)

    def require(self):
        try:
            return self._verify(self.token_source(SERVICE, SCOPES))
        except ProviderError:
            raise AppError("CALENDAR_UNAVAILABLE", "캘린더 인증과 네트워크를 확인한 뒤 다시 연결해 주세요.", 503) from None

    def authorize(self):
        if not _consent.acquire(blocking=False):
            raise AppError("CALENDAR_BUSY", "이미 진행 중인 Google 동의 화면을 확인해 주세요.", 409)
        try:
            from google_auth_oauthlib.flow import InstalledAppFlow
            path = oauth._client_file()
            if not path:
                raise AppError("CALENDAR_CONFIG", "Gmail 데스크톱 OAuth 설정을 확인해 주세요.", 503)
            flow = InstalledAppFlow.from_client_secrets_file(
                str(path), scopes=SCOPES, autogenerate_code_verifier=True)
            credentials = flow.run_local_server(
                host="127.0.0.1", port=0, prompt="consent", access_type="offline",
                authorization_prompt_message=None, timeout_seconds=150,
                success_message="Return to Office Chatbot to check the connection. No event has been created.")
            if not credentials.refresh_token or (credentials.granted_scopes and
                    not set(SCOPES).issubset(credentials.granted_scopes)):
                raise ProviderError()
            self._verify(credentials.token)
            oauth.save_credentials(SERVICE, SCOPES, credentials)
        except AppError:
            raise
        except Exception:
            raise AppError("CALENDAR_AUTH_FAILED", "캘린더 연결을 완료하지 못했습니다. Google 동의와 API 설정을 확인하세요.", 503) from None
        finally:
            _consent.release()

    def register(self, plan, event_id, *, recover=False):
        if plan.account != self.account:
            raise AppError("CALENDAR_ACCOUNT", "승인 당시의 캘린더 계정을 확인해 주세요.", 409)
        token = self.require()
        body = {"id": event_id, "summary": plan.title, "visibility": "private",
                "start": {"date": plan.start.isoformat()},
                "end": {"date": (plan.end + timedelta(days=1)).isoformat()},
                "reminders": {"useDefault": False}}
        item = self.path + "/" + event_id + "?fields=id,status,summary,start,end,visibility"
        status, data = self.transport(token, item) if recover else (404, {})
        if status == 404:
            status, data = self.transport(token, self.path + "?sendUpdates=none", body)
            if status == 409:
                status, data = self.transport(token, item)
        if (not 200 <= status < 300 or data.get("status") != "confirmed" or
                any(data.get(k) != body[k] for k in ("id", "summary", "start", "end", "visibility"))):
            raise ProviderError()
