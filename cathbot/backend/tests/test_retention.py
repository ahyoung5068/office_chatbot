"""STEP 7. 실제 SQLite와 HTML은 임시 경로에 두고 외부 서비스는 사용하지 않는다."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import os
from pathlib import Path
import subprocess
import sys
import time

import pytest

from app.api.schemas.mail import ConfirmMail
from app.api.schemas.requests import CreateRequest, Edits, RespondRequest
from app.core.errors import AppError
from app.models.contracts import RequestState
from demo_mail import demo_service
from verify_gmail_send import DEMO


def complete(service):
    first = service.submit(CreateRequest(text=DEMO))
    rid = first.request_id
    previous = service.respond(rid, RespondRequest(action="answer", answer="개인 일정",
                                                  expected_revision=first.revision))
    preview = service.respond(rid, RespondRequest(action="edit", edits=Edits(reason="가족 행사"),
                                                 expected_revision=previous.revision))
    draft = preview.draft
    done = service.confirm_mail(draft.draft_id, ConfirmMail(
        request_id=rid, decision="confirm", displayed_version=draft.version,
        displayed_fingerprint=draft.content_fingerprint))
    assert done.status == "succeeded" and done.expires_at == done.completed_at + timedelta(days=30)
    return service.store.get(rid)


def test_expiry_owns_every_version_and_only_its_request(tmp_path):
    service = demo_service(tmp_path)
    a = complete(service)
    b = service.submit(CreateRequest(
        text="시연팀 홍길동이고 2026년 12월 21일부터 22일까지 2일 연차신청서를 작성해줘. 사유는 개인 일정.",
        conversation_id=a.conversation_id))
    assert b.status == "succeeded" and b.expires_at > a.expires_at
    other = service.store.get(b.request_id)
    originals = [service.config.policies_dir / "annual-leave.demo.json",
                 service.config.templates_dir / "annual-leave.json",
                 service.reports.path(other.artifacts[0])]
    before = [p.read_bytes() for p in originals]
    receipts = service.gateway.receipts.copy()
    assert a.turns and a.mail_result.provider_message_id and len(a.artifacts) == 2
    paths = [service.reports.path(ref) for ref in a.artifacts]
    cleanup = service.retention.cleanup_expired
    assert not cleanup(a.expires_at - timedelta(seconds=1))["deleted_request_ids"]
    assert all(p.is_file() for p in paths) and service.store.get(a.request_id) == a
    assert cleanup(a.expires_at) == {"deleted_request_ids": [a.request_id], "failed_request_ids": []}
    assert not any(p.exists() for p in paths)
    with service.store.connection() as db:
        assert not db.execute("SELECT 1 FROM requests WHERE id=?", (a.request_id,)).fetchone()
        assert not db.execute("SELECT 1 FROM artifacts WHERE owner=?", (a.request_id,)).fetchone()
    for ref in a.artifacts:
        with pytest.raises(AppError, match="NOT_FOUND"):
            service.store.artifact(ref.artifact_id)
    assert not cleanup(a.expires_at)["deleted_request_ids"]
    assert service.read(b.request_id) == b and service.gateway.receipts == receipts
    assert [p.read_bytes() for p in originals] == before
    assert cleanup(b.expires_at + timedelta(seconds=1))["deleted_request_ids"] == [b.request_id]


@pytest.mark.parametrize("status", ["waiting_input", "waiting_confirmation", "partial", "cancelled",
                                    "failed", "needs_review"])
def test_no_unapproved_retention_start(tmp_path, status):
    service = demo_service(tmp_path)
    state = RequestState(request_id="a"*32, conversation_id="same", status=status)
    service.store.save(state, 0)
    assert not service.retention.cleanup_expired(datetime.now(timezone.utc) + timedelta(days=365))["deleted_request_ids"]
    view = service.read(state.request_id)
    assert view.status == status and view.completed_at is None and view.expires_at is None


@pytest.mark.parametrize("fault", ["path", "owner", "index", "status"])
def test_preflight_failure_keeps_all_files(tmp_path, fault):
    service = demo_service(tmp_path)
    state = complete(service)
    paths = [service.reports.path(ref) for ref in state.artifacts]
    marker = tmp_path / "original.html"
    marker.write_text("sample", encoding="utf-8")
    if fault == "path":
        state.artifacts[-1].relative_path = "../original.html"
    elif fault == "owner":
        state.artifacts[-1].request_id = "b"*32
    elif fault == "status":
        state.status = "partial"
    else:
        state.artifacts.pop()
    service.store.save(state, state.revision)
    result = service.retention.cleanup_expired(state.expires_at)
    assert result == {"deleted_request_ids": [], "failed_request_ids": [state.request_id]}
    assert all(p.is_file() for p in paths) and marker.read_text(encoding="utf-8") == "sample"
    assert service.store.get(state.request_id) == state


def test_concurrent_cleanup_counts_once(tmp_path):
    service = demo_service(tmp_path)
    a = complete(service)
    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(service.retention.cleanup_expired, [a.expires_at]*2))
    assert [rid for r in results for rid in r["deleted_request_ids"]] == [a.request_id]
    assert not any(r["failed_request_ids"] for r in results)


def test_independent_worker_without_web_server(tmp_path):
    service = demo_service(tmp_path)
    env = dict(os.environ, PYTHON_DOTENV_DISABLED="1", AI_PROVIDER="disabled", GMAIL_ADAPTER="disabled",
               RUNTIME_DIR=str(service.config.runtime_dir), REPORTS_DIR=str(service.config.reports_dir))
    proc = subprocess.Popen([sys.executable, "-B", "-m", "app.services.retention", "--watch"],
                            cwd=Path(__file__).resolve().parents[1], env=env)
    try:
        # 첫 주기에서 DB를 생성하게 하여 작업자가 실제 기동된 뒤에 경계를 설정한다.
        until = time.monotonic() + 30
        while not service.store.path.exists() and time.monotonic() < until:
            assert proc.poll() is None
            time.sleep(0.05)
        assert service.store.path.exists()
        state = complete(service)
        paths = [service.reports.path(ref) for ref in state.artifacts]
        state.expires_at = datetime.now(timezone.utc) + timedelta(seconds=2)
        state.completed_at = state.expires_at - timedelta(days=30)
        service.store.save(state, state.revision)
        assert all(p.is_file() for p in paths)
        while time.monotonic() < until:
            assert proc.poll() is None
            with service.store.connection() as db:
                if not db.execute("SELECT 1 FROM requests WHERE id=?", (state.request_id,)).fetchone():
                    break
            time.sleep(0.05)
        else:
            pytest.fail("Independent cleanup timed out")
        elapsed = (datetime.now(timezone.utc) - state.expires_at).total_seconds()
        print(f"worker expired after {elapsed:.3f}s")
        assert 0 <= elapsed < 3 and not any(p.exists() for p in paths)
    finally:
        proc.terminate()
        proc.wait(timeout=10)
