"""STEP 4. API부터 실제 저장소까지 사용하고 AI 및 메일 전송만 대체한다."""
import pytest
from fastapi.testclient import TestClient

from app.agents.mail import MailCopy
from app.integrations.ai import AiError, AiGateway
from app.main import app
from app.services.workflow import workflow_service
from demo_mail import demo_service


client = TestClient(app, raise_server_exceptions=False)
QUESTION = "담당자에게 회의 일정을 묻는 메일을 작성해줘."
LEAVE = ("시연팀 홍길동이고 2026년 12월 21일부터 22일까지 2일 연차신청서를 작성하고 "
         "담당자에게 메일로 보내줘. 사유는 개인 일정. 메일 제목에 [연차시연-01]을 넣어줘.")


@pytest.fixture
def svc(tmp_path, monkeypatch):
    service = demo_service(tmp_path)
    monkeypatch.setattr(workflow_service, "__dict__", service.__dict__)
    return service


def ask(text=QUESTION):
    return client.post("/api/requests", json={"text": text})


def confirm(view, decision="confirm"):
    d = view["draft"]
    return client.post(f"/api/mail/drafts/{d['draft_id']}/confirmation", json={
        "request_id": view["request_id"], "decision": decision, "displayed_version": d["version"],
        "displayed_fingerprint": d["content_fingerprint"]})


def edit(view, **changes):
    return client.post(f"/api/requests/{view['request_id']}/responses", json={
        "expected_revision": view["revision"], "action": "edit", "edits": changes})


def test_preview_edit_confirm_once(svc):
    ai = svc.mail.gateway
    assert isinstance(ai, AiGateway) and ai.output_type is MailCopy
    assert set(MailCopy.model_json_schema()["required"]) == {"subject", "body_text"}
    first = ask().json()
    ai.generate.assert_called_once_with({"purpose": QUESTION}, retry=False)
    assert client.get("/api/health").json()["ai_connected"]
    assert first["status"] == "waiting_confirmation"
    d = first["draft"]
    assert d["version"] == 1 and d["to"] == [svc.config.contact_email] and not d["attachments"]
    assert d["subject"] == "회의 일정 문의" and "날짜와 시간" in d["body_text"]
    updated = edit(first, subject="회의 일정 재문의", body_text="가능한 시간을 알려주세요.").json()
    latest = updated["draft"]
    assert latest["version"] == 2 and latest["draft_id"] == d["draft_id"]
    assert latest["content_fingerprint"] != d["content_fingerprint"]
    assert confirm(first).status_code == 409
    assert not svc.gateway.calls
    sent = confirm(updated)
    assert sent.status_code == 200 and sent.json()["status"] == "succeeded"
    assert confirm(updated).json()["mail_result"] == sent.json()["mail_result"]
    assert len(svc.gateway.calls) == 1 and ai.generate.call_count == 1
    draft, files = svc.gateway.calls[0]
    assert not files and draft.subject == "회의 일정 재문의" and draft.body_text == "가능한 시간을 알려주세요."


def test_cancel_after_edit(svc):
    first = ask().json()
    updated = edit(first, subject="수정 제목").json()
    assert updated["draft"]["body_text"] == first["draft"]["body_text"]
    assert confirm(updated, "cancel").json()["status"] == "cancelled"
    assert confirm(updated).status_code == 409 and not svc.gateway.calls


def test_uncertain_delivery(svc):
    view = ask("[응답유실] " + QUESTION).json()
    assert confirm(view).status_code == 502
    assert confirm(view).json()["status"] == "needs_review"
    url = f"/api/requests/{view['request_id']}?review=true"
    svc.gateway.visible = False
    assert client.get(url).json()["status"] == "needs_review"
    svc.gateway.visible = True
    assert client.get(url).json()["mail_result"] == {"status": "sent", "provider_message_id": "demo-1"}
    assert len(svc.gateway.calls) == 1


@pytest.mark.parametrize("bad", [
    {"subject": "  "}, {"body_text": ""}, {"subject": "제목\nBcc: 변경"},
    {"to": []}, {"attachment_refs": []}, {"version": 2}, {"confirmed": True},
    {"body_text": "other@example.invalid"}, {"body_text": "password=example"},
])
def test_invalid_model_output(svc, bad):
    svc.mail.gateway.generate.return_value.update(bad)
    assert ask().status_code == 502
    assert not svc.gateway.calls and not svc.store.path.exists()


@pytest.mark.parametrize("code,status", [("AI_NOT_CONFIGURED", 503), ("AI_TIMEOUT", 502)])
def test_ai_error(svc, code, status):
    svc.mail.gateway.generate.side_effect = AiError(code)
    response = ask()
    assert response.status_code == status and code not in response.text
    assert svc.mail.gateway.generate.call_count == 1 and not svc.gateway.calls


def test_fixed_recipient(svc):
    assert ask("other@example.invalid " + QUESTION).status_code == 422
    svc.mail.gateway.generate.assert_not_called()
    view = ask(svc.config.contact_email + " " + QUESTION).json()
    assert "@" not in str(svc.mail.gateway.generate.call_args)
    assert edit(view, to=["other@example.invalid"]).status_code == 422
    assert not svc.gateway.calls


def test_latest_attachment_only(svc):
    generate = svc.mail.gateway.generate
    generate.return_value = {"subject": "연차 신청", "body_text": "첨부 신청서를 확인해 주세요."}
    first = ask(LEAVE).json()
    assert first["draft"]["subject"] == "[연차시연-01] 연차 신청"
    assert first["draft"]["attachments"] == first["artifacts"]
    generate.assert_called_once_with({"leave": first["fields"]}, retry=False)
    latest = edit(first, reason="가족 행사").json()
    assert latest["draft"]["version"] == 2 and latest["draft"]["attachments"] == latest["artifacts"][-1:]
    assert generate.call_args.args[0]["leave"]["reason"] == "가족 행사"
    assert confirm(first).status_code == 409 and not svc.gateway.calls
    assert confirm(latest).status_code == 200
    [(name, content)] = svc.gateway.calls[0][1]
    assert name == latest["artifacts"][-1]["filename"] and "가족 행사" in content.decode()


def test_modified_attachment_blocks_preview_edit(svc):
    first = ask(LEAVE).json()
    file = svc.config.reports_dir / first["artifacts"][0]["filename"]
    file.write_text("changed", encoding="utf-8")
    assert edit(first, subject="검토 요청").status_code == 409
    assert confirm(first).status_code == 409
    assert not svc.gateway.calls


def test_draft_failure_rolls_back_file(svc):
    svc.mail.gateway.generate.side_effect = AiError("AI_TIMEOUT")
    assert ask(LEAVE).status_code == 502
    assert svc.config.reports_dir.exists() and not list(svc.config.reports_dir.glob("*.html"))
    assert not svc.gateway.calls and not svc.store.path.exists()
