"""STEP 3-1. 외부 AI와 Gmail을 호출하지 않는 수신함 계약 검사."""
from dataclasses import replace
from datetime import date, timedelta
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from app.agents.mail_search import SearchDraft, dates
from app.core.config import settings
from app.core.errors import AppError
from app.integrations.ai import AiError, AiGateway
from app.integrations.demo_inbox import DemoInbox
from app.main import app
from app.services.workflow import WorkflowService, workflow_service

client = TestClient(app, raise_server_exceptions=False)
QUESTION = "지난주에 홍길동에게 받은 연차 관련 메일을 찾아줘"


@pytest.fixture
def svc(tmp_path, monkeypatch):
    config = replace(settings, ai_provider="openai", mock_inbox=True, gmail_enabled=False,
                     runtime_dir=tmp_path / "runtime", reports_dir=tmp_path / "reports")
    instance = WorkflowService(config)
    monkeypatch.setattr(instance.orchestrator, "gateway", None)
    monkeypatch.setattr(workflow_service, "__dict__", instance.__dict__)
    assert isinstance(instance.gateway, DemoInbox)
    assert isinstance(instance.mail_search.gateway, AiGateway)
    monkeypatch.setattr(AiGateway, "generate", Mock(side_effect=AssertionError("unexpected AI")))
    monkeypatch.setattr(instance.mail_search.gateway, "generate", Mock(return_value={
        "sender": "홍길동", "period": "지난주", "keyword": "연차"}))
    return instance


def ask(text=QUESTION):
    return client.post("/api/requests", json={"text": text})


def body(view, mid):
    return client.get(f"/api/requests/{view['request_id']}/messages/{mid}")


def test_search_and_selected_body(svc):
    assert not client.get("/api/mail/connection").json()["connected"]
    assert not client.get("/api/health").json()["ai_connected"]
    schema = SearchDraft.model_json_schema()
    assert set(schema["required"]) == {"sender", "period", "keyword"} and not schema["additionalProperties"]
    response = ask()
    assert response.status_code == 200
    view = response.json()
    assert view["status"] == "succeeded" and "모의" in view["summary"]
    assert not view["draft"] and not view["artifacts"] and not view["truncated"]
    assert [m["subject"] for m in view["messages"]] == ["인수인계 확인", "연차 신청 안내"]
    f = view["applied_filter"]
    assert f["sender"] == "홍길동" and f["keyword"] == "연차"
    assert date.fromisoformat(f["date_to"]) - date.fromisoformat(f["date_from"]) == timedelta(days=6)
    assert "body_text" not in view["messages"][0]
    mid = view["messages"][0]["message_id"]
    selected = body(view, mid)
    assert selected.status_code == 200
    assert "인수인계 자료" in selected.json()["body_text"]
    assert body(view, "other").status_code == 404
    svc.mail_search.gateway.generate.assert_called_once_with({"text": QUESTION}, retry=False)
    assert client.get("/api/health").json()["ai_connected"]
    assert client.get("/api/requests/" + view["request_id"]).json() == view


def test_empty_and_ownership(svc):
    old = ask().json()
    svc.mail_search.gateway.generate.return_value.update(sender=None, period=None, keyword="해저탐사")
    empty = ask('최근 받은 "해저탐사" 메일을 찾아줘').json()
    assert empty["status"] == "succeeded" and not empty["messages"] and "없습니다" in empty["summary"]
    assert body(empty, old["messages"][0]["message_id"]).status_code == 404


def test_latest_ten(svc):
    svc.mail_search.gateway.generate.return_value.update(sender=None, period=None, keyword=None)
    view = ask("최근 받은 메일을 찾아줘").json()
    times = [m["received_at"] for m in view["messages"]]
    assert view["truncated"] and len(times) == 10 and times == sorted(times, reverse=True)


def test_email_address(svc):
    svc.mail_search.gateway.generate.return_value["sender"] = "hong@example.invalid"
    assert len(ask(QUESTION.replace("홍길동", "hong@example.invalid")).json()["messages"]) == 2


def test_particle_normalization(svc):
    svc.mail_search.gateway.generate.return_value.update(sender="홍길동에게", keyword="연차 관련", period="지난주에")
    assert len(ask().json()["messages"]) == 2


@pytest.mark.parametrize("period,start,end", [
    ("오늘", "2026-01-02", "2026-01-02"), ("어제", "2026-01-01", "2026-01-01"),
    ("지난주", "2025-12-22", "2025-12-28"), ("이번 주", "2025-12-29", "2026-01-02"),
    ("지난달", "2025-12-01", "2025-12-31"), ("최근 7일", "2025-12-27", "2026-01-02"),
    ("12월 1~3일", "2026-12-01", "2026-12-03"),
    ("2025-12-31~2026-01-02", "2025-12-31", "2026-01-02"),
])
def test_korean_dates(period, start, end):
    assert dates(period, date(2026, 1, 2)) == (date.fromisoformat(start), date.fromisoformat(end))


@pytest.mark.parametrize("invalid", ["12월 5일부터 3일까지", "2월 30일", "오늘 어제", "최근 0일", "bad@"])
def test_clarify_and_resume(svc, invalid):
    view = ask(invalid + " 받은 메일 찾아줘").json()
    assert view["missing_fields"] == ["search"] and not view["messages"]
    svc.mail_search.gateway.generate.assert_not_called()
    resumed = client.post(f"/api/requests/{view['request_id']}/responses", json={
        "action": "answer", "answer": QUESTION, "expected_revision": view["revision"]}).json()
    assert resumed["request_id"] == view["request_id"] and len(resumed["messages"]) == 2


@pytest.mark.parametrize("key,value", [("sender", "김하늘"), ("period", "오늘"), ("keyword", "회의"),
                                        ("sender", None), ("keyword", None), ("period", None)])
def test_wrong_filters_never_search(svc, key, value):
    svc.mail_search.gateway.generate.return_value[key] = value
    svc.gateway.search = Mock(side_effect=AssertionError("unexpected search"))
    assert ask().json()["missing_fields"] == ["search"]
    svc.gateway.search.assert_not_called()


@pytest.mark.parametrize("code,status", [("AI_NOT_CONFIGURED", 503), ("AI_TIMEOUT", 502)])
def test_provider_errors(svc, code, status):
    svc.mail_search.gateway.generate.side_effect = AiError(code)
    response = ask()
    assert response.status_code == status and code not in response.text


def test_permission_error(svc):
    svc.gateway.search = Mock(side_effect=AppError("GMAIL_UNAVAILABLE", "권한 확인", 503))
    assert ask().status_code == 503


def test_forbidden_action(svc):
    svc.mail_search.gateway.generate.return_value["send"] = True
    assert ask().status_code == 502 and not svc.store.path.exists()


def test_local_demo(svc):
    svc.mail_search.gateway = None
    assert len(ask().json()["messages"]) == 2


def test_local_demo_correct_date(svc):
    svc.mail_search.gateway = None
    pending = ask("2월 30일 받은 메일 찾아줘").json()
    assert pending["status"] == "waiting_input" and not pending["messages"]
    response = client.post(f"/api/requests/{pending['request_id']}/responses", json={
        "action": "answer", "answer": "오늘 받은 연차 메일을 찾아줘",
        "expected_revision": pending["revision"]})
    assert response.status_code == 200
    result = response.json()
    assert result["request_id"] == pending["request_id"] and result["status"] == "succeeded"
    assert [item["subject"] for item in result["messages"]] == ["[연차시연-01] 연차 접수"]
    criteria = result["applied_filter"]
    assert criteria["keyword"] == "연차"
    assert criteria["date_from"] == criteria["date_to"] == result["messages"][0]["received_at"][:10]
