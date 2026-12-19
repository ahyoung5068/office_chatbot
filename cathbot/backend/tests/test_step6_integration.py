"""STEP 6-1. 실제 FastAPI/SQLite/HTML을 사용한다. 외부 모델과 메일은 가상 도구로 격리한다."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager, suppress
from dataclasses import replace
from hashlib import sha256
import json
import multiprocessing
import socket
from unittest.mock import Mock

import httpx2
import pytest
import uvicorn
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.core.config import settings
from app.integrations.ai import AiError
from app.main import app
from app.models.contracts import SendResult
from app.services.workflow import WorkflowService, workflow_service
from demo_mail import DemoOutbox

REQUEST = ("연차 규정을 확인해서 연차신청서를 작성하고 담당자에게 메일로 보내줘. "
           "시연팀 홍길동이고, 2026년 12월 21일부터 22일까지 2일이야. 메일 제목에 [연차시연-01]을 넣어줘.")


class Outbox(DemoOutbox):
    """모의 제공자의 접수 기록을 앱의 SQLite와 분리해 재시작 뒤에도 대조한다."""

    def __init__(self, root):
        super().__init__()
        self.journal = root / "outbox.jsonl"
        if self.journal.exists():
            for line in self.journal.read_text(encoding="utf-8").splitlines():
                row = json.loads(line)
                self.receipts[row["key"]] = row["id"]

    def send(self, draft, send_key, files):
        mid = f"receipt-{len(self.receipts) + 1}"
        self.calls.append((draft, files))
        self.receipts[send_key] = mid
        row = {"key": send_key, "id": mid, "version": draft.version,
               "files": [[name, sha256(data).hexdigest()] for name, data in files]}
        with self.journal.open("a", encoding="utf-8") as log:
            log.write(json.dumps(row) + "\n")
        if draft.subject == "응답 유실":
            self.visible = False
            raise TimeoutError()
        return SendResult(status="sent", send_key=send_key, provider_message_id=mid)


def service(root):
    config = replace(settings, runtime_dir=root / "state", reports_dir=root / "files",
                     contact_email="contact@example.invalid", gmail_account=Outbox.account,
                     gmail_enabled=False, ai_provider="openai", ai_api_key=SecretStr(""))
    svc = WorkflowService(config, gateway=Outbox(root))
    svc.orchestrator.gateway.generate = Mock(return_value={"needs_clarification": False, "tasks": [
        {"kind": "policy_search", "depends_on": []},
        {"kind": "report_create", "depends_on": ["policy_search"]},
        {"kind": "mail_send", "depends_on": ["report_create"]},
    ]})
    ids = ["제1조", "제2조"]
    clauses = svc.policy.repository.read()
    svc.policy.gateway.generate = Mock(return_value={
        "clause_ids": ids, "answer": " ".join(clauses[k].text for k in ids)})
    svc.report.gateway.generate = Mock(return_value={
        "employee_name": "홍길동", "department": "시연팀", "start_date": "2026-12-21",
        "end_date": "2026-12-22", "requested_days": "2", "reason": None})
    svc.mail.gateway.generate = Mock(return_value={"subject": "연차 신청", "body_text": "첨부를 확인해 주세요."})
    svc.mail_search.gateway.generate = Mock(side_effect=AssertionError("unexpected search"))
    return svc


def serve(root, pipe):
    # 포트를 열기 전에 테스트 의존성을 모두 연결한다. 서버 종료는 부모 프로세스가 요청한다.
    workflow_service.__dict__ = service(root).__dict__

    class Server(uvicorn.Server):
        async def startup(self, sockets=None):
            await super().startup(sockets=sockets)
            pipe.send(sock.getsockname()[1])

        async def on_tick(self, counter):
            if pipe.poll():
                return pipe.recv() == "stop"
            return await super().on_tick(counter)

    with pipe, socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        Server(uvicorn.Config(app, ws="none", log_level="error", access_log=False)).run(sockets=[sock])


@contextmanager
def server(root):
    ctx = multiprocessing.get_context("spawn")
    control, child = ctx.Pipe()
    process = ctx.Process(target=serve, args=(root, child))
    process.start()
    child.close()
    try:
        assert control.poll(30), "test server startup timed out"
        port = control.recv()
        with httpx2.Client(base_url=f"http://127.0.0.1:{port}", trust_env=False, timeout=10) as client:
            yield client
    finally:
        with suppress(BrokenPipeError, EOFError):
            control.send("stop")
        process.join(10)
        control.close()
        if process.is_alive():
            process.terminate()
            process.join()
        assert process.exitcode == 0


def start(client):
    response = client.post("/api/requests", json={"text": REQUEST})
    assert response.status_code == 200
    state = response.json()
    assert state["missing_fields"] == ["reason"] and len(state["citations"]) == 2
    assert not state["artifacts"] and not state["draft"]
    return state


def read(client, state, review=False):
    response = client.get(f"/api/requests/{state['request_id']}", params={"review": review})
    assert response.status_code == 200
    return response.json()


def respond(client, state, status=200, **edits):
    payload = {"action": "edit", "edits": edits} if edits else {"action": "answer", "answer": "개인 일정"}
    response = client.post(f"/api/requests/{state['request_id']}/responses",
                           json=dict(payload, expected_revision=state["revision"]))
    assert response.status_code == status
    return response.json()


def approve(client, state, status=200, decision="confirm"):
    draft = state["draft"]
    response = client.post(f"/api/mail/drafts/{draft['draft_id']}/confirmation", json={
        "decision": decision, "request_id": state["request_id"], "displayed_version": draft["version"],
        "displayed_fingerprint": draft["content_fingerprint"]})
    assert response.status_code == status
    return response.json()


def test_restart_and_recover(tmp_path):
    # 요청 두 개를 같은 저장소에서 독립적으로 재개한다.
    with server(tmp_path) as client:
        waiting = start(client)
        other = start(client)
        lost = respond(client, respond(client, other), subject="응답 유실")
        approve(client, lost, 502)
        unknown = read(client, lost, review=True)
        assert unknown["status"] == "needs_review" and unknown["mail_result"]["status"] == "unknown"

    with server(tmp_path) as client:
        assert read(client, waiting) == waiting and read(client, lost) == unknown
        assert approve(client, lost) == unknown
        recovered = read(client, lost, review=True)
        assert recovered["status"] == "succeeded" and recovered["mail_result"]["provider_message_id"] == "receipt-1"
        v1 = respond(client, waiting)
        respond(client, waiting, 409)
        v2 = respond(client, v1, reason="가족 행사")
        v3 = respond(client, v2, subject="신청서 검토 요청", body_text="변경된 신청서입니다.")
        assert v3["citations"] == waiting["citations"]
        assert [s["draft"]["version"] for s in (v1, v2, v3)] == [1, 2, 3]
        assert len(v3["artifacts"]) == 2 and v3["draft"]["attachments"] == v2["artifacts"][-1:]
        assert v3["status"] == "waiting_confirmation"
        journal = tmp_path / "outbox.jsonl"
        assert len(journal.read_text().splitlines()) == 1

    with server(tmp_path) as client:
        assert read(client, v3) == v3
        assert read(client, lost) == recovered
        old, latest = v3["artifacts"]
        assert "개인 일정" in client.get(old["url"]).text
        html = client.get(latest["url"])
        assert html.status_code == 200 and "가족 행사" in html.text and "개인 일정" not in html.text
        approve(client, v1, 409)
        approve(client, v2, 409)
        # 같은 버전을 두 탭에서 거의 동시에 승인해도 발송 선점은 한 번만 성공해야 한다.
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: approve(client, v3), range(2)))
        assert all(r["status"] in {"succeeded", "needs_review"} for r in results)
        sent = read(client, v3)
        assert sent["status"] == "succeeded" and sent["mail_result"]["provider_message_id"] == "receipt-2"
        assert sent["draft"]["body_text"] == "변경된 신청서입니다."
        assert approve(client, v3) == sent

    with server(tmp_path) as client:
        assert approve(client, v3) == sent
        assert read(client, lost, review=True) == recovered
    first, second = [json.loads(line) for line in journal.read_text().splitlines()]
    assert first["key"] != second["key"] and second["version"] == 3
    assert second["files"] == [[latest["filename"], sha256(html.content).hexdigest()]]


@pytest.fixture
def flow(tmp_path, monkeypatch):
    svc = service(tmp_path)
    monkeypatch.setattr(workflow_service, "__dict__", svc.__dict__)
    with TestClient(app, raise_server_exceptions=False) as client:
        yield svc, client


def test_cancel_after_edits(flow):
    svc, client = flow
    one = respond(client, start(client))
    two = respond(client, one, reason="가족 행사")
    three = respond(client, two, body_text="취소 전 변경")
    cancelled = approve(client, three, decision="cancel")
    assert read(client, three) == cancelled and cancelled["status"] == "cancelled"
    assert "가족 행사" in client.get(three["artifacts"][-1]["url"]).text
    approve(client, three, 409)
    assert not svc.gateway.calls and not cancelled["mail_result"]


@pytest.mark.parametrize("failure", ["policy", "save", "draft"])
def test_predecessor_failure(flow, failure):
    svc, client = flow
    if failure == "policy":
        svc.policy.gateway.generate.side_effect = AiError("AI_TIMEOUT")
        assert client.post("/api/requests", json={"text": REQUEST}).status_code == 502
        svc.report.gateway.generate.assert_not_called()
    else:
        state = start(client)
        if failure == "save":
            svc.reports.render_and_save = Mock(side_effect=PermissionError())
            respond(client, state, 500)
        else:
            svc.mail.gateway.generate.side_effect = AiError("AI_TIMEOUT")
            respond(client, state, 502)
        assert read(client, state) == state
    if failure != "draft":
        svc.mail.gateway.generate.assert_not_called()
    assert not list(svc.config.reports_dir.glob("*.html")) and not svc.gateway.calls


def test_partial_is_terminal(flow):
    svc, client = flow
    state = respond(client, start(client))
    svc.gateway.send = Mock(side_effect=lambda draft, key, files: SendResult(status="failed", send_key=key))
    approve(client, state, 502)
    partial = read(client, state)
    assert partial["status"] == "partial" and partial["completed_at"] is None
    assert [t["status"] for t in partial["tasks"]] == ["succeeded", "succeeded", "failed"]
    assert "개인 일정" in client.get(partial["artifacts"][0]["url"]).text
    assert approve(client, state) == read(client, state, review=True) == partial
    svc.gateway.send.assert_called_once()
