"""STEP 8-4~5. 기존 API와 같은 경로로 가상 연차를 검증한다."""
from dataclasses import replace
from datetime import date
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app
from app.services.workflow import WorkflowService, workflow_service


@pytest.fixture
def client(tmp_path, monkeypatch):
    service = WorkflowService(replace(settings, runtime_dir=tmp_path/"state", reports_dir=tmp_path/"files",
                                      ai_provider="disabled"), gateway=Mock(spec=[]))
    monkeypatch.setattr(workflow_service, "__dict__", service.__dict__)
    return TestClient(app)


def submit(client, period, person="AI개발팀 홍길동", mail=False):
    task = "연차신청서를 작성하고 담당자에게 메일로 보내줘" if mail else "연차를 신청해줘"
    text = f"{person}입니다. 2026년 12월 {period} {task}. 사유는 개인 일정."
    result = client.post("/api/requests", json={"text": text})
    assert result.status_code == 200
    return result.json()


def update(client, view, **edits):
    return client.post("/api/requests/" + view["request_id"] + "/responses",
                       json={"action": "edit", "edits": edits, "expected_revision": view["revision"]}).json()


@pytest.mark.parametrize("day,branch", [(21, "hold"), (22, "available")])
def test_routes(client, day, branch):
    events = workflow_service.staffing.stream({
        "department": "AI개발팀", "employee_name": "홍길동",
        "start": date(2026, 12, day), "end": date(2026, 12, day)}, stream_mode="updates")
    assert [next(iter(event)) for event in events] == ["calendar", branch]


def test_block_then_reschedule_then_revoke(client):
    view = submit(client, "21일부터 22일까지 2일", mail=True)
    check = view["leave_check"]
    assert view["status"] == "waiting_input" and check["decision"] == "blocked"
    assert [d["remaining"] for d in check["days"]] == [2, 3]
    assert check["days"][0]["absent"] == ["이영희", "박민수"]
    assert not view["artifacts"] and not view["draft"] and not workflow_service.reports.root.exists()
    assert view["tasks"][-1]["status"] == "blocked"
    revised = update(client, view, start_date="2026-12-23", end_date="2026-12-24", requested_days=2)
    assert revised["status"] == "waiting_confirmation" and revised["draft"]
    assert [d["remaining"] for d in revised["leave_check"]["days"]] == [3, 4]
    assert revised["draft"]["attachments"] == revised["artifacts"]
    assert client.get("/api/requests/" + view["request_id"]).json()["leave_check"] == revised["leave_check"]
    blocked = update(client, revised, start_date="2026-12-21", end_date="2026-12-21", requested_days=1)
    assert blocked["status"] == "waiting_input" and blocked["draft"] is None
    assert len(blocked["artifacts"]) == 1
    old = revised["draft"]
    assert client.post("/api/mail/drafts/" + old["draft_id"] + "/confirmation", json={
        "request_id": view["request_id"], "displayed_version": old["version"], "decision": "confirm",
        "displayed_fingerprint": old["content_fingerprint"]}).status_code in (404, 409)


def test_single_day_threshold(client):
    result = submit(client, "22일 하루")
    assert result["status"] == "succeeded" and len(result["artifacts"]) == 1
    assert result["leave_check"]["days"][0]["remaining"] == 3


@pytest.mark.parametrize("person,period,key", [
    ("AI개발팀 가상인", "23일 하루", "employee_name"),
    ("기타팀 홍길동", "23일 하루", "department"),
    ("AI개발팀 홍길동", "24일부터 25일까지 2일", "start_date"),
])
def test_no_implicit_approval(client, person, period, key):
    result = submit(client, period, person)
    assert result["leave_check"]["decision"] == "unknown" and result["missing_fields"][0] == key
    assert not result["artifacts"] and not result["draft"]


def test_duplicate_leave(client):
    result = submit(client, "23일 하루", "AI개발팀 최지우")
    day = result["leave_check"]["days"][0]
    assert day["absent"] == [] and day["remaining"] == 4 and day["already_on_leave"]
    assert result["leave_check"]["decision"] == "blocked" and not result["artifacts"]


def test_question_before_reason_and_text_retry(client):
    view = client.post("/api/requests", json={
        "text": "AI개발팀 홍길동입니다. 2026년 12월 21일부터 22일까지 2일 연차 신청해줘."}).json()
    assert view["leave_check"]["decision"] == "blocked"
    path = "/api/requests/" + view["request_id"] + "/responses"
    next_view = client.post(path, json={"action": "answer", "answer": "2026년 12월 22일 하루"}).json()
    assert next_view["missing_fields"] == ["reason"] and next_view["leave_check"]["decision"] == "available"
    assert client.post(path, json={"action": "answer", "answer": "개인 일정"}).json()["status"] == "succeeded"


def test_invalid_duration(client):
    result = submit(client, "23일부터 24일까지 1일")
    assert result["missing_fields"] == ["requested_days"] and not result["artifacts"]
