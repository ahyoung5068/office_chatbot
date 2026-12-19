"""수업 서버 전용 회귀 검사. 업무 서버와 외부 계정에 접근하지 않는다."""
import os
from datetime import date
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

os.environ["PYTHON_DOTENV_DISABLED"] = "1"
os.environ["LANGSMITH_TRACING"] = "false"
os.environ["LANGCHAIN_TRACING_V2"] = "false"

from app.agents.calendar import CalendarAgent, SAMPLE, TeamCalendar
from app.integrations.ai import AiGateway
from app.services.leave_graph import build_leave_graph
from step8_app import create_app

EXAMPLE = "AI개발팀 홍길동입니다. 2026년 12월 21일부터 24일까지 연차를 신청하려고 해요. 팀원 일정을 확인해줘."


@pytest.fixture
def client(monkeypatch):
    blocked = Mock(side_effect=AssertionError("external model"))
    monkeypatch.setattr(AiGateway, "generate", blocked)
    with TestClient(create_app()) as app:
        yield app
    blocked.assert_not_called()


def test_graph_nodes_and_sequence():
    graph = build_leave_graph(CalendarAgent())
    assert {"plan", "policy", "report", "calendar"} <= set(graph.get_graph().nodes)
    assert [list(event)[0] for event in graph.stream({"text": EXAMPLE}, stream_mode="updates")] == [
        "plan", "policy", "report", "calendar"]


def test_team_week(client):
    assert "LangGraph" in client.get("/").text
    data = client.post("/api/team-leave", json={"text": EXAMPLE}).json()
    assert data["status"] == "succeeded" and len(data["members"]) == 5
    assert data["applicant"] == "홍길동"
    assert data["clauses"] == ["제1조", "제2조"]
    assert [d["absent"] for d in data["days"]] == [
        ["이영희", "박민수"], ["이영희"], ["최지우"], []]
    assert "approved" not in data
    assert client.post("/api/requests", json={"text": EXAMPLE}).status_code == 404


@pytest.mark.parametrize("period,expected", [
    ("21일부터 22일까지", [2, 1]), ("23일부터 24일까지", [1, 0]), ("22일 하루만", [1])])
def test_ranges(client, period, expected):
    result = client.post("/api/team-leave", json={"text": EXAMPLE.replace("21일부터 24일까지", period)})
    assert [len(d["absent"]) for d in result.json()["days"]] == expected


@pytest.mark.parametrize("text", [
    "AI개발팀 홍길동입니다. 연차를 신청하려고 해요. 팀원 일정을 확인해줘.",
    EXAMPLE.replace("21일", "25일"), EXAMPLE.replace("24일", "30일"),
    EXAMPLE.replace("홍길동", "미등록"), EXAMPLE.replace("AI개발팀", "다른팀"),
    EXAMPLE + " 메일로 보내줘.", "안녕하세요"])
def test_stop_without_calendar(text):
    cal = CalendarAgent()
    cal.lookup = Mock(side_effect=AssertionError("unexpected lookup"))
    result = build_leave_graph(cal).invoke({"text": text})
    assert result["question"] and "calendar" not in result["steps"]
    cal.lookup.assert_not_called()


def test_excludes_applicant_and_deduplicates():
    cal = CalendarAgent()
    cal.team.leave.append(cal.team.leave[0])
    day = date(2026, 12, 21)
    assert cal.lookup("t04", day, day)[0].absent == ["이영희"]
    assert cal.lookup("t03", day, day)[0].absent == ["박민수"]


def test_invalid_data():
    import json
    raw = json.loads(SAMPLE.read_text(encoding="utf-8"))
    raw["leave"][0]["member_id"] = "unknown"
    with pytest.raises(ValueError):
        TeamCalendar.model_validate(raw)


def test_no_input_leak(client):
    for text in (" ", "API_KEY=private-marker"):
        response = client.post("/api/team-leave", json={"text": text})
        assert response.status_code == 422 and "private-marker" not in response.text


def test_lookup_failure_is_not_empty():
    cal = CalendarAgent()
    cal.lookup = Mock(side_effect=OSError("private-marker"))
    with TestClient(create_app(cal)) as client:
        result = client.post("/api/team-leave", json={"text": EXAMPLE})
        assert result.status_code == 503 and "private-marker" not in result.text
        cal.lookup.assert_called_once()
