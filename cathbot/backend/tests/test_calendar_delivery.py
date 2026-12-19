"""STEP 8-6. 실제 승인 경로와 저장소를 사용하고 외부 전송만 대체한다."""
from dataclasses import replace
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.core.errors import AppError
from app.integrations.google_calendar import CalendarGateway
from app.main import app
from app.models.contracts import SendResult
from app.services.workflow import WorkflowService, workflow_service
from demo_mail import DemoOutbox

TEXT = "AI개발팀 홍길동입니다. 2026년 12월 23일부터 24일까지 2일 연차를 신청해줘. 사유는 개인 일정."


@pytest.fixture
def office(tmp_path, monkeypatch):
    mail = DemoOutbox()
    config = replace(settings, gmail_account=mail.account, runtime_dir=tmp_path/"state",
                     reports_dir=tmp_path/"reports", ai_provider="disabled")
    events = {}

    def http(token, path, body=None):
        assert token == "mock" and "outbox%40example.invalid" in path
        if "fields=accessRole" in path:
            return 200, {"accessRole": "owner"}
        if body is None:
            event_id = path.split("?")[0].split("/")[-1]
            return (200, events[event_id]) if event_id in events else (404, {})
        assert len(mail.calls) == 1 and "sendUpdates=none" in path
        if body["id"] in events:
            return 409, {}
        events[body["id"]] = dict(body, status="confirmed")
        return 200, events[body["id"]]

    calendar = CalendarGateway(mail.account, transport=Mock(side_effect=http), token_source=Mock(return_value="mock"))
    svc = WorkflowService(config, mail, calendar)
    monkeypatch.setattr(workflow_service, "__dict__", svc.__dict__)
    return TestClient(app, base_url="http://127.0.0.1:8000"), mail, calendar, events


def submit(client, text=TEXT):
    response = client.post("/api/requests", json={"text": text})
    assert response.status_code == 200
    return response.json()


def confirm(client, view, decision="confirm", calendar=True):
    draft = view["draft"]
    return client.post("/api/mail/drafts/" + draft["draft_id"] + "/confirmation", json={
        "decision": decision, "request_id": view["request_id"], "displayed_version": draft["version"],
        "displayed_fingerprint": draft["content_fingerprint"], "approve_calendar": calendar})


def retry(client, view):
    return client.post("/api/requests/" + view["request_id"] + "/calendar",
                       json={"expected_revision": view["revision"]})


@pytest.mark.parametrize("period,expected", [
    ("23일부터 24일까지", "waiting_confirmation"),
    ("21일부터 22일까지", "waiting_input"),
])
def test_clear_leave_command_does_not_depend_on_model_plan(office, period, expected):
    client, mail, calendar, events = office
    planner = workflow_service.orchestrator
    planner.gateway = Mock()
    planner.gateway.generate.return_value = {"tasks": [], "needs_clarification": True}
    text = f"AI개발팀 홍길동입니다. 2026년 12월 {period} 2일 연차를 신청해줘. 사유는 가족여행입니다."
    view = submit(client, text)
    assert view["status"] == expected and view["missing_fields"] != ["intent"]
    assert bool(view["draft"] and view["draft"]["calendar"]) == (expected == "waiting_confirmation")
    planner.gateway.generate.assert_not_called()
    assert not mail.calls and not events and not calendar.transport.called


def test_reenter_leave_request_after_intent_question(office):
    client, mail, calendar, events = office
    planner = workflow_service.orchestrator
    planner.gateway = Mock()
    planner.gateway.generate.return_value = {"tasks": [], "needs_clarification": True}
    text = TEXT.replace("개인 일정.", "가족여행입니다.")
    first = submit(client, text + " 신청하지 마.")
    assert first["missing_fields"] == ["intent"]
    result = client.post("/api/requests/" + first["request_id"] + "/responses", json={
        "action":"answer", "answer":text, "expected_revision":first["revision"]}).json()
    assert result["status"] == "waiting_confirmation" and result["draft"]["calendar"]
    assert result["request_id"] == first["request_id"] and not events and not mail.calls
    planner.gateway.generate.assert_called_once()


def test_explicit_approval_mail_before_private_event(office):
    client, mail, calendar, events = office
    view = submit(client)
    assert view["status"] == "waiting_confirmation" and view["draft"]["calendar"]["end"] == "2026-12-24"
    assert not mail.calls and not events and not calendar.transport.called
    assert confirm(client, view, calendar=False).status_code == 409
    assert not mail.calls and not events
    result = confirm(client, view).json()
    assert result["status"] == "succeeded" and result["mail_result"]["status"] == "sent"
    assert result["calendar_result"]["status"] == "registered"
    event = events[result["calendar_result"]["event_id"]]
    assert event["start"] == {"date": "2026-12-23"} and event["end"] == {"date": "2026-12-25"}
    assert event["visibility"] == "private" and "attendees" not in event and "description" not in event
    assert "개인 일정" not in str(event)
    assert confirm(client, view).json() == result and retry(client, result).status_code == 409
    assert len(mail.calls) == len(events) == 1


def test_block_cancel_and_document_only(office):
    client, mail, calendar, events = office
    blocked = submit(client, TEXT.replace("23일부터 24", "21일부터 22"))
    assert not blocked["draft"] and blocked["leave_check"]["decision"] == "blocked"
    assert retry(client, blocked).status_code == 409
    view = submit(client)
    assert confirm(client, view, decision="cancel", calendar=False).json()["status"] == "cancelled"
    assert confirm(client, view).status_code == 409
    assert submit(client, TEXT.replace("연차를 신청해줘", "연차신청서만 작성해줘"))["status"] == "succeeded"
    assert not mail.calls and not events and not calendar.transport.called


def test_missing_calendar_permission_stops_before_mail(office):
    client, mail, calendar, events = office
    calendar.token_source.return_value = None
    view = submit(client)
    assert not client.get("/api/calendar/connection").json()["connected"]
    assert confirm(client, view).status_code == 503
    calendar.token_source.return_value = "mock"
    calendar.transport.side_effect = lambda *a: (200, {"accessRole": "reader"})
    assert confirm(client, view).status_code == 503
    assert not mail.calls and not events


def test_mail_failure_never_writes_event(office):
    client, mail, calendar, events = office
    mail.send = lambda draft, key, files: SendResult(status="failed", send_key=key)
    view = submit(client)
    assert confirm(client, view).status_code == 502
    result = client.get("/api/requests/" + view["request_id"]).json()
    assert not result["calendar_result"] and retry(client, result).status_code == 409 and not events


def test_unknown_mail_read_is_side_effect_free(office):
    client, mail, calendar, events = office
    view = submit(client, TEXT + " [응답유실]")
    assert confirm(client, view).status_code == 502
    assert confirm(client, view).json()["status"] == "needs_review" and not events
    result = client.get("/api/requests/" + view["request_id"] + "?review=true").json()
    assert result["calendar_result"]["status"] == "pending" and not events
    assert retry(client, result).json()["status"] == "succeeded"
    assert len(mail.calls) == len(events) == 1


@pytest.mark.parametrize("lost", [False, True])
def test_recover_event_only(office, lost):
    client, mail, calendar, events = office
    real = calendar.transport.side_effect
    def fail(token, path, body=None):
        if body is None:
            return real(token, path)
        if lost:
            real(token, path, body)
            raise TimeoutError()
        raise AppError("CALENDAR_ACCESS", "거절", 503)
    calendar.transport.side_effect = fail
    view = submit(client)
    result = confirm(client, view).json()
    assert result["status"] == "partial" and result["mail_result"]["status"] == "sent"
    assert result["calendar_result"]["status"] == ("unknown" if lost else "failed")
    calendar.transport.side_effect = real
    calendar.transport.reset_mock()
    assert retry(client, result).json()["status"] == "succeeded"
    assert retry(client, result).status_code == 409 and len(events) == len(mail.calls) == 1
    assert sum(len(call.args) == 3 for call in calendar.transport.call_args_list) == int(not lost)


def test_stale_draft_and_dates(office):
    client, mail, calendar, events = office
    view = submit(client)
    edited = client.post("/api/requests/" + view["request_id"] + "/responses", json={
        "action":"edit", "edits":{"end_date":"2026-12-23", "requested_days":1}}).json()
    assert confirm(client, view).status_code == 409
    assert edited["draft"]["calendar"]["end"] == "2026-12-23"
    assert not events and not mail.calls


def test_calendar_connection_is_local_explicit_only(office):
    client, mail, calendar, events = office
    calendar.authorize = Mock()
    path = "/api/calendar/connection"
    assert client.get(path).json()["connected"]
    assert client.post(path).status_code == 403
    assert client.post(path, headers={"Origin":"https://other.invalid","X-Office-Connect":"calendar"}).status_code == 403
    calendar.authorize.assert_not_called()
    assert client.post(path, headers={"Origin":"http://127.0.0.1:8000","X-Office-Connect":"calendar"}).status_code == 200
    calendar.authorize.assert_called_once()
    assert not mail.calls and not events


def test_collision_does_not_accept_another_event(office):
    client, mail, calendar, events = office
    view = submit(client)
    events["leave" + view["request_id"]] = {"summary":"다른 일정", "status":"confirmed"}
    result = confirm(client, view).json()
    assert result["calendar_result"]["status"] == "unknown" and result["status"] == "partial"
    assert retry(client, result).json()["status"] == "partial"
    assert len(mail.calls) == 1


def test_restart_recovers_after_mail_without_resend(office):
    client, mail, calendar, events = office
    view = submit(client)
    with workflow_service._calendar_lock:
        assert confirm(client, view).status_code == 409
    resumed = WorkflowService(workflow_service.config, mail, calendar)
    saved = resumed.read(view["request_id"])
    assert saved.status == "partial" and saved.calendar_result.status == "pending"
    assert resumed.retry_calendar(saved.request_id, saved.revision).status == "succeeded"
    assert len(events) == len(mail.calls) == 1


def test_oauth_checks_owner_before_separate_storage(office, monkeypatch, tmp_path):
    from app.integrations import oauth, google_calendar
    from types import SimpleNamespace
    import sys
    _, mail, calendar, events = office
    flow = Mock()
    flow.run_local_server.return_value = SimpleNamespace(
        refresh_token="mock", token="mock", granted_scopes=google_calendar.SCOPES)
    helper = Mock()
    helper.from_client_secrets_file.return_value = flow
    monkeypatch.setitem(sys.modules, "google_auth_oauthlib.flow", SimpleNamespace(InstalledAppFlow=helper))
    monkeypatch.setattr(oauth, "_client_file", lambda: tmp_path/"unused")
    save = Mock()
    monkeypatch.setattr(oauth, "save_credentials", save)
    calendar.transport.side_effect = lambda *a: (404, {})
    with pytest.raises(AppError):
        calendar.authorize()
    save.assert_not_called()
    calendar.transport.side_effect = lambda *a: (200, {"accessRole":"owner"})
    calendar.authorize()
    assert save.call_args.args[0] == google_calendar.SERVICE != oauth.SERVICE
    assert flow.run_local_server.call_args.kwargs["host"] == "127.0.0.1"
    assert not events and not mail.calls
