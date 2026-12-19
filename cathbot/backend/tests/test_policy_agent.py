"""STEP 1. 실제 규정과 임시 상태 저장소를 사용하되 외부 호출은 허용하지 않는다."""
from dataclasses import replace
import json
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.integrations.ai import AiError, AiGateway
from app.main import app
from app.services.workflow import WorkflowService, workflow_service


@pytest.fixture
def service(tmp_path, monkeypatch):
    config = replace(settings, ai_provider="openai", reports_dir=tmp_path / "files",
                     runtime_dir=tmp_path / "state", contact_email="test@example.invalid")
    instance = WorkflowService(config, gateway=Mock(spec=[]))
    monkeypatch.setattr(instance.orchestrator, "gateway", None)
    monkeypatch.setattr(workflow_service, "__dict__", instance.__dict__)
    assert isinstance(instance.policy.gateway, AiGateway)
    monkeypatch.setattr(instance.policy.gateway, "generate", Mock(side_effect=AssertionError("AI call")))
    # STEP 1 검사에서는 독립적인 신청 정보 추출도 외부 통신 없이 실행한다.
    monkeypatch.setattr(instance.report, "gateway", None)
    monkeypatch.setattr(instance.mail, "gateway", None)
    return instance


client = TestClient(app, raise_server_exceptions=False)
QUESTION = "연차신청서를 작성하려면 어떤 정보가 필요해?"
COMBINED = ("연차 규정을 확인해서 연차신청서를 작성하고 담당자에게 메일로 보내줘. "
            "시연팀 홍길동이고, 2026년 12월 21일부터 22일까지 2일이야.")


def ask(text):
    return client.post("/api/requests", json={"text": text})


def mock_answer(service, ids, text=None):
    refs = service.policy.repository.read()
    if text is None:
        text = " ".join(refs[key].text for key in ids)
    generate = service.policy.gateway.generate
    generate.side_effect = None
    generate.return_value = {"clause_ids": ids, "answer": text}
    return generate


def copy_document(service, tmp_path, change):
    repository = service.policy.repository
    data = json.loads(repository.source.read_text(encoding="utf-8"))
    change(data["clauses"])
    repository.source = tmp_path / "policy.json"
    repository.source.write_text(json.dumps(data), encoding="utf-8")


@pytest.mark.parametrize("question,clause", [
    (QUESTION, "제1조"),
    ("연차신청서에 어떤 정보를 적나요?", "제1조"),
    ("연차신청서는 어떻게 작성해?", "제1조"),
    ("연차 규정상 시작일과 종료일이 같은 날이어도 되나요?", "제2조"),
    ("연차는 누구한테 문의하나요?", "제3조"),
])
def test_policy_only_and_source(service, question, clause):
    generate = mock_answer(service, [clause])
    assert not client.get("/api/health").json()["ai_connected"]
    response = ask(question)
    assert response.status_code == 200
    result = response.json()
    assert result["status"] == "succeeded" and not result["unresolved"]
    assert [task["kind"] for task in result["tasks"]] == ["policy_search"]
    assert result["draft"] is None and not result["artifacts"]
    ref = result["citations"][0]
    assert ref["source_ref"] == "DEMO-LEAVE#" + clause and ref["is_sample"]
    assert ref["text"] in result["summary"]
    assert ("test@example.invalid" in result["summary"]) == (clause == "제3조")
    assert client.get("/api/health").json()["ai_connected"]
    assert client.get("/api/requests/" + result["request_id"]).json() == result
    generate.assert_called_once()
    assert generate.call_args.args[0]["question"] == question
    assert len(generate.call_args.args[0]["clauses"]) == 3


@pytest.mark.parametrize("question", ["남은 연차가 며칠이야?", "연차 규정에 신청 마감일이 있나요?"])
def test_unsupported_never_calls_ai(service, question):
    result = ask(question).json()
    assert result["unresolved"] and "test@example.invalid" in result["summary"]
    assert not result["citations"] and result["draft"] is None and not result["artifacts"]
    service.policy.gateway.generate.assert_not_called()


@pytest.mark.parametrize("ids,answer", [
    (["제99조"], "가짜 조항"), (["제1조"], "가짜 문장"), (["제2조"], None),
    (["제1조", "제1조"], None), ([], ""),
])
def test_unverified_answer_is_withheld(service, ids, answer):
    mock_answer(service, ids, answer)
    result = ask(QUESTION).json()
    assert result["unresolved"] and not result["citations"]
    assert "가짜" not in result["summary"] and "문의" in result["summary"]


def test_invented_fact_after_quote_blocks_combined_request(service):
    generate = mock_answer(service, ["제1조", "제2조"])
    generate.return_value["answer"] += " 자동으로 승인됩니다."
    result = ask(COMBINED).json()
    assert result["status"] == "waiting_input" and result["missing_fields"] == ["policy_question"]
    assert result["unresolved"] and not result["artifacts"] and not result["draft"]
    assert "승인" not in result["summary"]


def test_combined_request_minimizes_data_and_resumes_once(service):
    generate = mock_answer(service, ["제1조", "제2조"])
    first = ask(COMBINED).json()
    assert first["missing_fields"] == ["reason"]
    sent = str(generate.call_args)
    assert all(value not in sent for value in ("홍길동", "시연팀", "2026", "test@example.invalid"))
    preview = client.post(f"/api/requests/{first['request_id']}/responses",
                          json={"action": "answer", "answer": "개인 일정"}).json()
    assert preview["status"] == "waiting_confirmation" and len(preview["citations"]) == 2
    generate.assert_called_once()


def test_conflicting_source_stops_before_ai(service, tmp_path):
    copy_document(service, tmp_path, lambda items: items.append({
        "clause_id": "제4조", "heading": "시험", "text": "신청 일수는 0.5일 단위로 적는다.",
    }))
    result = ask(COMBINED).json()
    assert "제2조" in result["summary"] and "충돌" in result["summary"]
    assert "test@example.invalid" in result["summary"] and result["missing_fields"] == ["policy_question"]
    assert not result["artifacts"] and not result["draft"]
    service.policy.gateway.generate.assert_not_called()


def test_conflicting_dates_inside_known_clauses(service, tmp_path):
    copy_document(service, tmp_path, lambda items: items[2].update(text="종료일은 시작일보다 앞서야 한다."))
    result = ask(QUESTION).json()
    assert "충돌" in result["summary"] and not result["citations"]
    service.policy.gateway.generate.assert_not_called()


def test_unrelated_policy_cannot_unlock_report(service):
    result = ask("재택근무 규정을 확인해서 연차신청서를 작성해줘.").json()
    assert result["missing_fields"] == ["policy_question"] and not result["artifacts"]
    service.policy.gateway.generate.assert_not_called()


def test_generic_request_needs_both_clauses(service):
    mock_answer(service, ["제1조"])
    result = ask("연차 규정을 알려줘").json()
    assert result["unresolved"] and not result["citations"]


def test_missing_clause_is_not_generated(service, tmp_path):
    copy_document(service, tmp_path, lambda items: items.pop(0))
    result = ask(QUESTION).json()
    assert result["unresolved"] and not result["citations"]
    service.policy.gateway.generate.assert_not_called()


def test_source_failure_is_not_zero_results(service, tmp_path):
    service.policy.repository.source = tmp_path / "absent.json"
    response = ask(QUESTION)
    assert response.status_code == 500 and "absent.json" not in response.text
    service.policy.gateway.generate.assert_not_called()


@pytest.mark.parametrize("code,status", [("AI_NOT_CONFIGURED", 503), ("AI_TIMEOUT", 502)])
def test_provider_failure_is_not_policy_advice(service, code, status):
    service.policy.gateway.generate.side_effect = AiError(code)
    response = ask(COMBINED)
    assert response.status_code == status and code not in response.text
    assert not service.store.path.exists() and not service.config.reports_dir.exists()
    assert not client.get("/api/health").json()["ai_connected"]
