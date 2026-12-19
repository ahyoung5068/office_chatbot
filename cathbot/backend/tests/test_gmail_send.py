"""수신자 고정과 실제 MIME 생성까지 검사하고 Gmail HTTP 전송만 대체한다."""
import base64
from dataclasses import replace
from email import policy
from email.parser import BytesParser
from functools import partial
import os
from unittest.mock import Mock, patch

from fastapi.testclient import TestClient
import pytest
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import settings
from app.main import app
from app.services.workflow import WorkflowService, workflow_service
from verify_gmail_send import INTEGRATION_ORIGIN, ORIGIN, configure, local_screen, prepare_demo

ACCOUNT = "self@example.invalid"
QUESTION = "담당자에게 회의 일정을 묻는 메일을 작성해줘."
LEAVE = ("시연팀 홍길동이고 2026년 12월 21일부터 22일까지 2일 연차신청서를 작성하고 "
         "담당자에게 메일로 보내줘. 사유는 개인 일정. 메일 제목에 [연차시연-01]을 넣어줘.")


@pytest.fixture
def screen(tmp_path, monkeypatch):
    with patch.dict(os.environ, GMAIL_ACCOUNT=ACCOUNT, CONTACT_EMAIL="other@example.invalid",
                    PYTHON_DOTENV_DISABLED="1"):
        configure(tmp_path)
        assert os.environ["CONTACT_EMAIL"] == ACCOUNT and os.environ["AI_PROVIDER"] == "disabled"
        config = replace(settings, gmail_enabled=True, gmail_read_only=False, mock_inbox=False,
                         ai_provider=os.environ["AI_PROVIDER"], gmail_account=ACCOUNT,
                         contact_email=os.environ["CONTACT_EMAIL"], contact_name="테스트 담당자",
                         runtime_dir=tmp_path / "state", reports_dir=tmp_path / "files")
    svc = WorkflowService(config)
    monkeypatch.setattr(workflow_service, "__dict__", svc.__dict__)
    svc.gateway.token_source = lambda: "fake"
    sent = []

    def transport(token, resource, params=None, body=None):
        assert token == "fake"
        if resource == "profile":
            return {"emailAddress": ACCOUNT}
        assert resource == "messages/send"
        sent.append(BytesParser(policy=policy.default).parsebytes(base64.urlsafe_b64decode(body["raw"])))
        return {"id": "fake-receipt"}

    svc.gateway.transport = Mock(side_effect=transport)
    with TestClient(BaseHTTPMiddleware(app, dispatch=local_screen), base_url=ORIGIN,
                    headers={"Origin": ORIGIN, "Referer": ORIGIN + "/", "Sec-Fetch-Site": "same-origin"}) as client:
        yield client, sent


def preview(client, text):
    result = client.post("/api/requests", json={"text": text})
    assert result.status_code == 200
    view = result.json()
    assert view["status"] == "waiting_confirmation" and view["draft"]["to"] == [ACCOUNT]
    return view


def confirm(client, view, decision="confirm", **options):
    draft = view["draft"]
    return client.post(f"/api/mail/drafts/{draft['draft_id']}/confirmation", json={
        "request_id": view["request_id"], "displayed_version": draft["version"],
        "displayed_fingerprint": draft["content_fingerprint"], "decision": decision}, **options)


def test_screen_and_cancel(screen):
    client, sent = screen
    assert client.get("/api/mail/connection").headers["X-Office-Self-Test"] == "1"
    assert client.post("/api/requests", json={"text": "other@example.invalid에게 회의 일정 메일 작성해줘"}).status_code == 422
    view = preview(client, QUESTION)
    for headers in [{"Origin": "https://other.invalid"}, {"Referer": ORIGIN + "/docs"},
                    {"Sec-Fetch-Site": "cross-site"}]:
        assert confirm(client, view, headers=headers).status_code == 403
    assert confirm(client, view, "cancel").json()["status"] == "cancelled"
    assert confirm(client, view).status_code == 409
    assert not sent


def test_edit_then_approve_once(screen):
    client, sent = screen
    old = preview(client, QUESTION)
    edit = {"subject": "검증 제목", "body_text": "수정된 내용"}
    view = client.post(f"/api/requests/{old['request_id']}/responses", json={
        "action": "edit", "edits": edit, "expected_revision": old["revision"]}).json()
    assert view["draft"]["version"] == old["draft"]["version"] + 1
    assert confirm(client, old).status_code == 409 and not sent
    first = confirm(client, view)
    assert first.status_code == 200 and first.json()["status"] == "succeeded"
    assert confirm(client, view).json()["mail_result"] == first.json()["mail_result"]
    mail, = sent
    assert mail["From"] == mail["To"] == ACCOUNT and not mail["Cc"] and not mail["Bcc"]
    assert mail["Subject"] == edit["subject"] and mail.get_content().strip() == edit["body_text"]
    assert not list(mail.iter_attachments())


def test_html_matches_preview(screen):
    client, sent = screen
    view = preview(client, LEAVE)
    document, = view["draft"]["attachments"]
    rendered = client.get(document["url"])
    assert rendered.status_code == 200 and not sent
    assert confirm(client, view).json()["mail_result"]["status"] == "sent"
    mail, = sent
    attachment, = mail.iter_attachments()
    assert mail["To"] == ACCOUNT and attachment.get_content_type() == "text/html"
    assert attachment.get_filename() == document["filename"]
    assert attachment.get_payload(decode=True) == rendered.content


def test_html_alternative_escapes_note_and_preserves_attachment(screen):
    client, sent = screen
    view = preview(client, LEAVE)
    note = "확인 <b>요청</b> & 안내\n감사합니다."
    view = client.post(f"/api/requests/{view['request_id']}/responses", json={
        "action": "edit", "edits": {"body_text": note}, "expected_revision": view["revision"]}).json()
    assert confirm(client, view).status_code == 200
    mail, = sent
    plain = mail.get_body(("plain",)).get_content()
    html = mail.get_body(("html",)).get_content()
    assert plain.strip().splitlines() == note.splitlines()
    assert "&lt;b&gt;요청&lt;/b&gt; &amp; 안내<br>감사합니다." in html
    assert "<b>요청</b>" not in html and "<td>개인 일정</td>" in html
    attachment, = mail.iter_attachments()
    assert attachment.get_payload(decode=True) == client.get(view["artifacts"][0]["url"]).content


def test_integrated_preview_is_single_request(screen):
    _, sent = screen
    request_id = prepare_demo(workflow_service)
    origin = INTEGRATION_ORIGIN
    middleware = BaseHTTPMiddleware(app, dispatch=partial(local_screen, prepared=request_id))
    with TestClient(middleware, base_url=origin, headers={
        "Origin": origin, "Referer": origin + "/", "Sec-Fetch-Site": "same-origin"
    }) as client:
        h = client.get("/api/mail/connection").headers
        assert h["X-Office-Integration"] == request_id and h["X-Office-Self-Test"] == "1"
        path = "/api/requests/" + request_id
        view = client.get(path).json()
        assert view["status"] == "waiting_confirmation" and len(view["citations"]) == 2
        assert client.post("/api/requests", json={"text": QUESTION}).status_code == 403
        assert client.post(path+"/responses", json={"action":"edit","edits":{"reason":"변경"}}).status_code == 403
        edited = client.post(path+"/responses", json={"action":"edit","edits":{"subject":"시연"},
                             "expected_revision": view["revision"]}).json()
        assert edited["draft"]["version"] == 2 and not sent
        assert confirm(client, view).status_code == 409
        assert confirm(client, edited, headers={"Origin": ORIGIN}).status_code == 403
        assert confirm(client, edited, "cancel").json()["status"] == "cancelled"
        assert not sent


def test_integration_disabled_connection_stops_before_ai():
    service = Mock()
    service.gateway.connection.return_value.connected = False
    with pytest.raises(SystemExit):
        prepare_demo(service)
    service.submit.assert_not_called()
