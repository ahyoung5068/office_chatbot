"""Gmail REST를 한 번만 호출한다. 발송 요청에는 자동 재시도를 적용하지 않는다."""
import base64
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from email.parser import BytesParser
from email.policy import default, SMTP
from email.utils import getaddresses
from html import escape
from html.parser import HTMLParser
import http.client
import json
import re
from urllib.parse import urlencode

from app.api.schemas.mail import MailConnection, MessageBody
from app.core.errors import AppError, ProviderError
from app.integrations.oauth import access_token
from app.models.contracts import MailDraft, MailItem, MailSearchFilter, ReconciliationResult, SendResult

KST = timezone(timedelta(hours=9))


class Rejected(ProviderError):
    """Gmail이 호출을 명시적으로 거절했다."""


def gmail_request(token, resource, params=None, body=None):
    path = "/gmail/v1/users/me/" + resource
    if params:
        path += "?" + urlencode(params, doseq=True)
    conn = http.client.HTTPSConnection("gmail.googleapis.com", timeout=12)
    try:
        conn.request("POST" if body else "GET", path,
                     body=json.dumps(body).encode() if body else None,
                     headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
        response = conn.getresponse()
        if response.status in (400, 401, 403, 404, 413):
            raise Rejected()
        if not 200 <= response.status < 300:
            raise ProviderError()
        data = json.loads(response.read())
        if not isinstance(data, dict) or "error" in data:
            raise ProviderError()
        return data
    except (OSError, http.client.HTTPException, ValueError):
        raise ProviderError() from None
    finally:
        conn.close()


def external_id(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-zA-Z0-9_-]+", value):
        raise ProviderError()
    return value


def query(criteria):
    parts = []
    if criteria.sender:
        parts.append(f"from:{criteria.sender}")
    for day, operator in [(criteria.date_from, "after"), (criteria.date_to, "before")]:
        if day:
            start = datetime.combine(day, datetime.min.time(), KST)
            parts.append(f"{operator}:{int(start.timestamp()) + (86400 if operator == 'before' else -1)}")
    if criteria.keyword:
        parts.append('"' + criteria.keyword.replace('"', ' ').replace("\\", " ") + '"')
    return " ".join(parts)


class PlainText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.text = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.skip += 1

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.skip = max(0, self.skip - 1)

    def handle_data(self, data):
        if not self.skip:
            self.text.append(data)


def _items(data):
    values = data.get("messages", [])
    if not isinstance(values, list) or any(not isinstance(x, dict) for x in values):
        raise ProviderError()
    if not values and data.get("resultSizeEstimate") != 0 and "messages" not in data:
        raise ProviderError()
    return values


class GmailGateway:
    def __init__(self, account, token_source=access_token, transport=gmail_request, *, read_only=False):
        self.account = account
        self.token_source = token_source
        self.transport = transport
        self.read_only = read_only

    def _verified(self):
        token = self.token_source()
        if not token:
            return None, "not_configured"
        profile = self.transport(token, "profile")
        if not isinstance(profile.get("emailAddress"), str):
            raise ProviderError()
        if profile["emailAddress"].casefold() != self.account.casefold():
            return None, "account_mismatch"
        return token, "connected"

    def connection(self):
        token, status = self._verified()
        capabilities = ["read"] if self.read_only else ["read", "send"]
        return MailConnection(account_ref=self.account, connected=bool(token),
                              capabilities=capabilities if token else [], status=status)

    def require(self):
        token, _ = self._verified()
        if not token:
            raise AppError("GMAIL_UNAVAILABLE", "지정 Gmail 계정의 인증과 권한을 확인해 주세요.", 503)
        return token

    def search(self, criteria: MailSearchFilter):
        token = self.require()
        data = self.transport(token, "messages", {"labelIds": "INBOX", "q": query(criteria),
                                                  "maxResults": criteria.limit})
        items = []
        try:
            for row in _items(data)[:criteria.limit]:
                mid = external_id(row["id"])
                params = {"format": "metadata", "metadataHeaders": ["From", "To", "Subject"]}
                if self.read_only:
                    params.update(metadataHeaders=["From", "Subject"], fields="id,internalDate,payload(headers)")
                meta = self.transport(token, f"messages/{mid}", params)
                if meta["id"] != mid:
                    raise ProviderError()
                headers = {x["name"].lower(): x["value"] for x in meta["payload"]["headers"]}
                items.append(MailItem.model_validate({
                    "message_id": mid, "from": headers.get("from", ""),
                    "to": [] if self.read_only else [a for _, a in getaddresses([headers.get("to", "")])],
                    "subject": headers.get("subject", ""), "snippet": "" if self.read_only else meta.get("snippet", ""),
                    "received_at": datetime.fromtimestamp(int(meta["internalDate"]) / 1000, KST),
                }))
        except (KeyError, ValueError, TypeError, OverflowError, AttributeError, OSError):
            raise ProviderError() from None
        return sorted(items, key=lambda x: x.received_at, reverse=True), bool(data.get("nextPageToken"))

    def get_message(self, message_id: str) -> MessageBody:
        mid = external_id(message_id)
        message = self.transport(self.require(), f"messages/{mid}", {"format": "raw"})
        try:
            if message["id"] != mid:
                raise ProviderError()
            raw = message["raw"]
            parsed = BytesParser(policy=default).parsebytes(
                base64.b64decode(raw + "=" * (-len(raw) % 4), altchars=b"-_", validate=True))
            part = parsed.get_body(preferencelist=("plain", "html"))
            if part is None:
                raise ProviderError()
            text = part.get_content()
            if part.get_content_type() == "text/html":
                parser = PlainText()
                parser.feed(text)
                text = " ".join(parser.text)
            return MessageBody(message_id=mid, body_text=text)
        except (ValueError, TypeError, LookupError, AttributeError):
            raise ProviderError() from None

    def send(self, draft: MailDraft, send_key: str, files: list[tuple[str, bytes]]) -> SendResult:
        if self.read_only:
            raise AppError("GMAIL_UNAVAILABLE", "조회 전용 서버에서는 발송할 수 없습니다.", 503)
        token = self.require()
        mail = EmailMessage(policy=SMTP)
        mail["From"] = self.account
        mail["To"] = ", ".join(draft.to)
        mail["Subject"] = draft.subject
        mail["Message-ID"] = f"<{send_key}@office-chatbot.local>"
        mail.set_content(draft.body_text)
        # 승인 화면에서 열어 본 검증된 신청서와 같은 내용을 HTML 본문에도 표시한다.
        # 일반 텍스트 본문과 원본 첨부 파일은 그대로 유지한다.
        if len(files) == 1 and files[0][0].endswith(".html"):
            document = files[0][1].decode("utf-8")
            note = escape(draft.body_text).replace("\n", "<br>")
            header, heading, report = document.partition("<h1>")
            if heading:
                mail.add_alternative(f"{header}<p>{note}</p><hr>{heading}{report}", subtype="html")
        for name, content in files:
            mail.add_attachment(content, maintype="text", subtype="html", filename=name)
        raw = base64.urlsafe_b64encode(mail.as_bytes()).decode("ascii")
        try:
            response = self.transport(token, "messages/send", body={"raw": raw})
        except Rejected:
            return SendResult(status="failed", send_key=send_key, error_code="GMAIL_REJECTED")
        return SendResult(status="sent", send_key=send_key,
                          provider_message_id=external_id(response.get("id")))

    def reconcile(self, send_key: str) -> ReconciliationResult:
        token = self.require()
        wanted = f"{send_key}@office-chatbot.local"
        matches = _items(self.transport(token, "messages", {
            "labelIds": "SENT", "q": f"rfc822msgid:<{wanted}>", "maxResults": 2}))
        now = datetime.now(timezone.utc)
        if len(matches) == 1:
            mid = external_id(matches[0].get("id"))
            data = self.transport(token, f"messages/{mid}", {"format": "metadata", "metadataHeaders": "Message-ID"})
            try:
                verified = data["id"] == mid and any(
                    h["name"].lower() == "message-id" and h["value"].strip() == f"<{wanted}>"
                    for h in data["payload"]["headers"])
            except (TypeError, KeyError, AttributeError):
                raise ProviderError() from None
            if verified:
                return ReconciliationResult(status="sent", provider_message_id=mid, checked_at=now)
        return ReconciliationResult(status="unresolved", checked_at=now)
