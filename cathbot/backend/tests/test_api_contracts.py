"""API 계약 검증. AI·Gmail 호출 및 메일 발송을 수행하지 않는다."""
from dataclasses import replace
import pytest
from app.core.config import settings
from app.core.errors import ProviderError
from app.integrations.ai import AiError
from app.integrations.gmail import GmailGateway
from app.services.workflow import WorkflowService, workflow_service
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app, raise_server_exceptions=False)


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    config = replace(settings, reports_dir=tmp_path / "reports", runtime_dir=tmp_path / "state",
                     ai_provider="disabled")
    service = WorkflowService(config, GmailGateway(config.gmail_account, lambda: None))
    monkeypatch.setattr(workflow_service, "__dict__", service.__dict__)


def test_template_metadata_is_available():
    response = client.get("/api/templates")
    assert response.status_code == 200
    template = response.json()[0]
    assert template["output_format"] == "html"
    assert {field["key"] for field in template["fields"]} == {
        "employee_name", "department", "start_date", "end_date", "requested_days", "reason",
    }


def test_policy_has_source():
    response = client.post("/api/requests", json={"text": "연차 규정 알려줘"})
    assert response.status_code == 200
    assert response.json()["citations"][0]["clause_id"] == "제1조"


def test_invalid_payload_does_not_echo_sensitive_input():
    marker = "private-input-marker-for-test"
    response = client.post("/api/requests", json={"text": "연차", "unexpected_secret": marker})
    assert response.status_code == 422
    assert marker not in response.text
    assert "unexpected_secret" in response.text


def test_confirmation_requires_exact_displayed_version():
    response = client.post(
        "/api/mail/drafts/demo/confirmation",
        json={"request_id": "demo", "decision": "confirm"},
    )
    assert response.status_code == 422
    fields = response.json()["error"]["fields"]
    assert any("displayed_version" in field["field"] for field in fields)
    assert any("displayed_fingerprint" in field["field"] for field in fields)


def test_connection_status_never_claims_real_gmail_access():
    response = client.get("/api/mail/connection")
    assert response.status_code == 200
    assert response.json()["connected"] is False
    assert response.json()["capabilities"] == []

def test_empty_and_invalid_input():
    for payload in ({}, {"text": ""}, {"text": "  "}, {"text": 1}):
        assert client.post("/api/requests", json=payload).status_code == 422


def test_resume_artifact_and_cancel():
    first = client.post("/api/requests", json={"text": "연차 규정을 확인해서 연차신청서를 작성하고 담당자에게 메일로 보내줘. 시연팀 홍길동이고, 2026년 12월 21일부터 22일까지 2일이야. 메일 제목에 [연차시연-01]을 넣어줘."}).json()
    path = "/api/requests/" + first["request_id"]
    assert client.get(path).json()["missing_fields"] == ["reason"]
    answer = {"action": "answer", "answer": "개인 일정", "expected_revision": first["revision"]}
    view = client.post(path + "/responses", json=answer).json()
    assert client.post(path + "/responses", json=answer).status_code == 409
    response = client.get(view["artifacts"][0]["url"])
    assert response.status_code == 200 and "개인 일정" in response.text
    assert "sandbox" in response.headers["content-security-policy"]
    draft = view["draft"]
    confirm = "/api/mail/drafts/" + draft["draft_id"] + "/confirmation"
    payload = {"request_id": first["request_id"], "decision": "confirm",
               "displayed_version": draft["version"], "displayed_fingerprint": draft["content_fingerprint"]}
    assert client.post(confirm, json=payload).status_code == 503
    assert client.post(confirm, json={**payload, "decision": "cancel"}).json()["status"] == "cancelled"
    assert client.get(path + "/messages/unknown").status_code == 404


def test_policy_clarification_preserves_application_and_subject():
    first = client.post("/api/requests", json={"text": (
        "남은 연차가 며칠인지 규정을 확인해서 연차신청서를 작성하고 담당자에게 메일로 보내줘. "
        "시연팀 홍길동이고, 2026년 12월 21일부터 22일까지 2일이야. 메일 제목에 [연차시연-01]을 넣어줘."
    )}).json()
    assert first["missing_fields"] == ["policy_question"]
    assert not first["artifacts"] and first["draft"] is None
    path = f"/api/requests/{first['request_id']}/responses"
    resumed = client.post(path, json={
        "action": "answer", "answer": "연차 신청 규정을 알려줘", "expected_revision": first["revision"],
    }).json()
    assert resumed["missing_fields"] == ["reason"]
    assert [ref["clause_id"] for ref in resumed["citations"]] == ["제1조", "제2조"]
    preview = client.post(path, json={
        "action": "answer", "answer": "개인 일정", "expected_revision": resumed["revision"],
    }).json()
    assert preview["request_id"] == first["request_id"]
    assert preview["fields"] == {
        "employee_name": "홍길동", "department": "시연팀", "start_date": "2026-12-21",
        "end_date": "2026-12-22", "requested_days": 2, "reason": "개인 일정",
    }
    assert preview["status"] == "waiting_confirmation" and preview["mail_result"] is None
    assert "[연차시연-01]" in preview["draft"]["subject"]
    assert preview["draft"]["attachments"] == preview["artifacts"] and len(preview["artifacts"]) == 1


def test_server_and_provider_errors(monkeypatch):
    for error, status in [(ProviderError, 502), (TimeoutError, 502), (ConnectionError, 502), (RuntimeError, 500)]:
        def fail(*args):
            raise error("secret-test-marker")
        monkeypatch.setattr(workflow_service, "submit", fail)
        response = client.post("/api/requests", json={"text": "연차 신청"})
        assert response.status_code == status
        assert "secret-test-marker" not in response.text


def test_openai_auth_failure_does_not_expose_provider_details(monkeypatch, caplog):
    def reject(*args):
        raise AiError("AI_HTTP_401", 1) from ValueError("private-provider-marker")

    monkeypatch.setattr(workflow_service.orchestrator, "plan", reject)
    response = client.post("/api/requests", json={"text": "연차 규정 알려줘"})
    assert response.status_code == 502
    error = response.json()["error"]
    assert error["code"] == "AI_AUTH_FAILED"
    assert "OpenAI" in error["message"] and "AI_API_KEY" in error["message"]
    assert "private-provider-marker" not in response.text + caplog.text
    assert not workflow_service.store.path.exists()


def test_other_external_failures_do_not_suggest_key_replacement(monkeypatch):
    for failure in (AiError("AI_TIMEOUT"), ProviderError("AI_HTTP_401")):
        def fail(*args):
            raise failure

        monkeypatch.setattr(workflow_service, "submit", fail)
        response = client.post("/api/requests", json={"text": "연차 규정 알려줘"})
        assert response.status_code == 502
        assert response.json()["error"]["code"] == "PROVIDER_ERROR"


def test_swagger_routes():
    assert client.get("/docs").status_code == 200
    paths = client.get("/openapi.json").json()["paths"]
    assert len(paths) == 11
    assert set(paths["/api/calendar/connection"]) == {"get", "post"}
    assert "post" in paths["/api/requests/{request_id}/calendar"]
    assert client.get("/api/health").json()["local_services_ready"]
