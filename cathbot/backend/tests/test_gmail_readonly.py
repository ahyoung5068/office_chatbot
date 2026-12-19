"""STEP 6-3-2. 가상 전송 계층으로 Gmail 조회 전용 API를 검사한다."""
import base64
from dataclasses import replace
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.core.errors import AppError
from app.main import app
from app.services.workflow import WorkflowService, workflow_service


@pytest.fixture
def session(tmp_path, monkeypatch):
    config = replace(settings, ai_provider="disabled", gmail_enabled=True, gmail_read_only=True,
                     mock_inbox=False, gmail_account="test@example.invalid", contact_email="test@example.invalid",
                     runtime_dir=tmp_path / "state", reports_dir=tmp_path / "files")
    svc = WorkflowService(config)
    monkeypatch.setattr(workflow_service, "__dict__", svc.__dict__)
    gateway = svc.gateway
    assert gateway.read_only
    gateway.token_source = lambda: "fake"
    gateway.transport = Mock()
    gateway.transport.return_value = {"emailAddress": config.gmail_account}
    with TestClient(app) as client:
        yield client, gateway


def test_search_then_body(session):
    client, gateway = session
    assert client.get("/api/mail/connection").json()["capabilities"] == ["read"]
    profile = gateway.transport.return_value
    raw = base64.urlsafe_b64encode(b"Content-Type: text/plain\r\n\r\nexample-body").decode()
    gateway.transport.side_effect = [
        profile, {"messages": [{"id": "m1"}]},
        {"id": "m1", "internalDate": "1700000000000", "snippet": "private-preview",
         "payload": {"headers": [{"name": "Subject", "value": "sample"},
                                 {"name": "From", "value": "sender@example.invalid"}]}},
        profile, {"id": "m1", "raw": raw},
    ]
    response = client.post("/api/requests", json={"text": "최근 받은 메일을 찾아줘"})
    view = response.json()
    assert view["status"] == "succeeded" and view["messages"][0]["subject"] == "sample"
    assert "example-body" not in response.text and "private-preview" not in response.text
    calls = gateway.transport.call_args_list
    assert calls[2].args[2] == {"labelIds": "INBOX", "q": "", "maxResults": 10}
    assert calls[3].args[2]["format"] == "metadata"
    url = f"/api/requests/{view['request_id']}/messages/"
    assert client.get(url + "other").status_code == 404 and len(calls) == 4
    assert client.get(url + "m1").json()["body_text"] == "example-body"
    assert calls[-1].args[2] == {"format": "raw"}


def test_readonly_rejects_send(session):
    client, gateway = session
    view = client.post("/api/requests", json={"text": "담당자에게 회의 일정 메일 작성해줘"}).json()
    draft = view["draft"]
    result = client.post(f"/api/mail/drafts/{draft['draft_id']}/confirmation", json={
        "request_id": view["request_id"], "displayed_version": draft["version"],
        "displayed_fingerprint": draft["content_fingerprint"], "decision": "confirm"})
    assert result.status_code == 503
    with pytest.raises(AppError, match="GMAIL_UNAVAILABLE"):
        gateway.send(workflow_service.store.get(view["request_id"]).draft, "unused", [])
    gateway.transport.assert_called_once_with("fake", "profile")


def test_no_match_and_invalid_date(session):
    client, gateway = session
    bad = client.post("/api/requests", json={"text": "2월 30일 받은 메일 찾아줘"}).json()
    assert bad["missing_fields"] == ["search"]
    gateway.transport.assert_not_called()
    gateway.transport.side_effect = [gateway.transport.return_value, {"resultSizeEstimate": 0}]
    view = client.post("/api/requests", json={"text": '최근 받은 "officeTestNoMatch7291" 메일을 찾아줘'}).json()
    assert view["status"] == "succeeded" and not view["messages"]
    assert gateway.transport.call_args.args[2]["q"] == '"officeTestNoMatch7291"'
