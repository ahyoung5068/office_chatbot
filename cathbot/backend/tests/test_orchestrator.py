from dataclasses import replace
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from app.agents.orchestrator import Orchestrator, Proposal
from app.integrations.ai import AiError
from app.main import app
from app.services.workflow import workflow_service
from demo_mail import demo_service

P, R, M, S = "policy_search", "report_create", "mail_send", "mail_search"
FULL = ("연차 규정을 확인해서 연차신청서를 작성하고 담당자에게 메일로 보내줘. "
        "시연팀 홍길동이고, 2026년 12월 21일부터 22일까지 2일이야.")
client = TestClient(app, raise_server_exceptions=False)


def proposal(*kinds):
    return {"tasks": [{"kind": k, "depends_on": [kinds[i-1]] if i else []}
                      for i, k in enumerate(kinds)], "needs_clarification": not kinds}


@pytest.fixture
def svc(tmp_path, monkeypatch):
    service = demo_service(tmp_path)
    service.orchestrator = Orchestrator(replace(service.config, ai_provider="openai"))
    gateway = service.orchestrator.gateway
    assert gateway.output_type is Proposal
    gateway.generate = Mock(return_value=proposal(P, R, M))
    monkeypatch.setattr(workflow_service, "__dict__", service.__dict__)
    return service


def ask(text=FULL, **extra):
    return client.post("/api/requests", json={"text": text, **extra})


def answer(view, text):
    return client.post(f"/api/requests/{view['request_id']}/responses", json={
        "action": "answer", "answer": text, "expected_revision": view["revision"]}).json()


@pytest.mark.parametrize("text,kind,status", [
    ("연차 신청 규정을 알려줘", P, "succeeded"),
    ("연차신청서를 준비해줘", R, "waiting_input"),
    ("최근 받은 메일을 찾아줘", S, "succeeded"),
    ("담당자에게 회의 일정을 묻는 메일을 작성해줘", M, "waiting_confirmation"),
])
def test_single(svc, text, kind, status):
    svc.orchestrator.gateway.generate.return_value = proposal(kind)
    result = ask(text).json()
    assert result["status"] == status and [t["kind"] for t in result["tasks"]] == [kind]
    assert not svc.gateway.calls


def test_resume_and_confirm(svc):
    view = ask().json()
    assert [t["status"] for t in view["tasks"]] == ["succeeded", "waiting_input", "blocked"]
    assert [t["depends_on"] for t in view["tasks"]] == [[], [P], [R]]
    svc.mail.gateway.generate.assert_not_called()
    ready = answer(view, "개인 일정")
    assert ready["status"] == "waiting_confirmation" and not svc.gateway.calls
    d = ready["draft"]
    assert d["attachments"] == ready["artifacts"] and len(d["attachments"]) == 1
    svc.orchestrator.gateway.generate.assert_called_once_with({"text": FULL, "template_id": None}, retry=False)
    for _ in range(2):
        sent = client.post(f"/api/mail/drafts/{d['draft_id']}/confirmation", json={
            "decision": "confirm", "request_id": ready["request_id"], "displayed_version": d["version"],
            "displayed_fingerprint": d["content_fingerprint"]})
        assert sent.json()["status"] == "succeeded"
    assert len(svc.gateway.calls) == 1


def test_clarify(svc):
    svc.orchestrator.gateway.generate.side_effect = [proposal(), proposal(P)]
    first = ask("알아서 처리해").json()
    assert first["missing_fields"] == ["intent"] and not first["tasks"]
    next_view = answer(first, "연차 신청 규정을 알려줘")
    assert first["request_id"] == next_view["request_id"] and next_view["citations"]


@pytest.mark.parametrize("candidate,status", [
    (proposal(M, R, P), 200), (proposal(P, R, R, M), 200), (proposal(P, R), 200),
    (proposal(S, M), 200), (proposal("delete"), 502), (dict(proposal(P, R, M), approved=True), 502),
    (dict(proposal(P, R, M), needs_clarification=True), 200),
    ({"tasks": [], "needs_clarification": False}, 200),
])
def test_bad_plan(svc, candidate, status):
    svc.orchestrator.gateway.generate.return_value = candidate
    svc.policy.answer = Mock(side_effect=AssertionError())
    response = ask()
    assert response.status_code == status
    if status == 200:
        assert response.json()["missing_fields"] == ["intent"] and not response.json()["tasks"]
    svc.policy.answer.assert_not_called()
    assert not svc.config.reports_dir.exists() and not svc.gateway.calls
    svc.mail.gateway.generate.assert_not_called()


@pytest.mark.parametrize("deps", [[], [M], [P], [P, R]])
def test_dependencies(svc, deps):
    svc.orchestrator.gateway.generate.return_value["tasks"][2]["depends_on"] = deps
    assert ask().json()["tasks"] == []


def test_unrequested_action(svc):
    svc.orchestrator.gateway.generate.return_value = proposal(P, M)
    assert ask("연차 규정 알려줘").json()["missing_fields"] == ["intent"]
    assert not svc.gateway.calls


@pytest.mark.parametrize("text,kinds", [
    ("받은 메일을 찾아서 담당자에게 보내줘", [S]),
    ("연차신청서 작성 방법 알려줘", [P, R]),
])
def test_no_partial_or_extra_work(svc, text, kinds):
    svc.orchestrator.gateway.generate.return_value = proposal(*kinds)
    assert ask(text).json()["missing_fields"] == ["intent"]


def test_failed_predecessor(svc):
    svc.policy.answer = Mock(side_effect=AiError("AI_TIMEOUT"))
    svc.report.extract = Mock()
    assert ask().status_code == 502
    svc.report.extract.assert_not_called()
    svc.mail.gateway.generate.assert_not_called()
    assert not svc.gateway.calls


@pytest.mark.parametrize("code,status", [("AI_TIMEOUT", 502), ("AI_NOT_CONFIGURED", 503)])
def test_failure_no_fallback(svc, code, status):
    svc.orchestrator.gateway.generate.side_effect = AiError(code)
    assert ask().status_code == status
    assert not svc.store.path.exists() and not svc.gateway.calls


def test_template(svc):
    svc.orchestrator.gateway.generate.return_value = proposal(R)
    view = ask("시연팀 홍길동", template_id="annual-leave").json()
    assert view["tasks"][0]["kind"] == R
    assert svc.orchestrator.gateway.generate.call_args.args[0]["template_id"] == "annual-leave"
