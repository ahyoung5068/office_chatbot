"""외부 통신 없이 실제 SQLite·파일·Gmail MIME·상태 전이를 검사한다."""
import base64
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import timedelta
from email import policy
from email.parser import BytesParser
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from pydantic import ValidationError

from app.api.schemas.mail import ConfirmMail
from app.api.schemas.requests import CreateRequest, RespondRequest
from app.core.config import settings
from app.core.errors import AppError, ProviderError
from app.integrations.gmail import GmailGateway, Rejected
from app.services.workflow import WorkflowService

DEMO = "연차 규정을 확인해서 연차신청서를 작성하고 담당자에게 메일로 보내줘. 시연팀 홍길동이고, 2026년 12월 21일부터 22일까지 2일이야. 메일 제목에 [연차시연-01]을 넣어줘."
ACCOUNT = "demo@example.invalid"


class FixtureTransport:
    def __init__(self):
        self.posts = []
        self.result = "success"
        self.found = False
        self.search_params = {}
        self.account = ACCOUNT

    def __call__(self, token, resource, params=None, body=None):
        if resource == "profile":
            return {"emailAddress": self.account}
        if resource == "messages/send":
            self.posts.append(base64.urlsafe_b64decode(body["raw"]))
            if self.result == "timeout":
                raise TimeoutError()
            if self.result == "rejected":
                raise Rejected()
            if self.result == "invalid":
                return {}
            return {"id": "m1"}
        if resource == "messages":
            self.search_params = params
            return {"messages": [{"id": "m1"}]} if self.found else {"resultSizeEstimate": 0}
        if resource == "messages/m1":
            if params["format"] == "raw":
                raw = b"Subject: test\r\nContent-type: text/html\r\n\r\n<p>Hello</p><script>bad()</script>"
                return {"id": "m1", "raw": base64.urlsafe_b64encode(raw).decode()}
            value = self.parsed()["Message-ID"] if self.posts else "inbox"
            return {"id": "m1", "internalDate": "1730000000000",
                    "payload": {"headers": [{"name": "Message-ID", "value": value},
                                             {"name": "Subject", "value": "hello"}]}}
        raise AssertionError(resource)

    def parsed(self):
        return BytesParser(policy=policy.default).parsebytes(self.posts[0])


class ServiceTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.config = replace(settings, reports_dir=root / "files", runtime_dir=root / "state",
                              contact_email=ACCOUNT, gmail_account=ACCOUNT, ai_provider="disabled")
        self.http = FixtureTransport()
        self.gateway = GmailGateway(ACCOUNT, lambda: "fake", self.http)
        self.svc = WorkflowService(self.config, self.gateway)

    def submit(self, text=DEMO, **extra):
        return self.svc.submit(CreateRequest(text=text, **extra))

    def answer(self, state, text="개인 일정"):
        return self.svc.respond(state.request_id, RespondRequest(
            action="answer", answer=text, expected_revision=state.revision))

    def confirm(self, view, decision="confirm"):
        d = view.draft
        return self.svc.confirm_mail(d.draft_id, ConfirmMail(
            request_id=view.request_id, decision=decision, displayed_version=d.version,
            displayed_fingerprint=d.content_fingerprint))

    def test_01_validation(self):
        for value in ("", "  ", 1, {}, None):
            with self.assertRaises(ValidationError):
                CreateRequest(text=value)
        for action in ({"action": "answer"}, {"action": "edit", "edits": {"status": "succeeded"}},
                       {"action": "edit", "edits": {"requested_days": True}},
                       {"action": "cancel", "answer": "x"}):
            with self.assertRaises(ValidationError):
                RespondRequest(**action)
        with self.assertRaises(AppError):
            self.submit(template_id="other")
        with self.assertRaises(AppError):
            self.svc.read("absent")

    def test_02_resume_persist_and_isolate(self):
        a = self.submit()
        b = self.submit(conversation_id=a.conversation_id)
        self.assertNotEqual(a.request_id, b.request_id)
        self.assertEqual(a.missing_fields, ["reason"])
        self.assertEqual(a.fields.employee_name, "홍길동")
        self.assertEqual(a.fields.department, "시연팀")
        self.assertEqual([x.clause_id for x in a.citations], ["제1조", "제2조"])
        self.svc = WorkflowService(self.config, self.gateway)
        self.assertEqual(self.svc.read(a.request_id), a)
        view = self.answer(a)
        self.assertEqual(view.status, "waiting_confirmation")
        self.assertEqual(self.svc.read(b.request_id), b)
        with self.assertRaises(AppError) as exc:
            self.answer(a)
        self.assertEqual(exc.exception.status_code, 409)
        self.assertNotIn("relative_path", view.model_dump_json())
        self.assertEqual(len(self.http.posts), 0)

    def test_03_policy_and_unknown(self):
        policy_view = self.submit("연차신청서에 어떤 정보를 적나요?")
        self.assertEqual([x.clause_id for x in policy_view.citations], ["제1조"])
        self.assertFalse(policy_view.artifacts)
        unknown = self.submit("남은 연차가 며칠이야?")
        self.assertTrue(unknown.unresolved)
        self.assertIn(ACCOUNT, unknown.summary)
        self.assertEqual(self.submit("알아서 처리해").missing_fields, ["intent"])

    def test_04_conflict_blocks_report(self):
        doc = json.loads(self.svc.policy.repository.source.read_text(encoding="utf-8"))
        doc["clauses"].append({"clause_id": "제4조", "heading": "충돌", "text": "신청 일수는 0.5일 단위로 적는다."})
        self.svc.policy.repository.source = self.config.runtime_dir.parent / "test.json"
        self.svc.policy.repository.source.write_text(json.dumps(doc), encoding="utf-8")
        a = self.submit()
        self.assertEqual(a.missing_fields, ["policy_question"])
        self.assertFalse(a.artifacts)
        self.assertIn("충돌", a.summary)

    def test_05_invalid_dates_and_html(self):
        a = self.submit("홍길동, 시연팀, 2026년 12월 22~21일, 2일, 개인 일정으로 연차신청서만 만들어줘.")
        self.assertEqual(a.missing_fields, ["end_date"])
        b = self.answer(a, "2026-12-23")
        self.assertEqual(b.status, "succeeded")
        self.assertIsNone(b.draft)
        c = self.answer(self.submit(), "<script>alert(1)</script>")
        ref = self.svc.store.artifact(c.artifacts[0].artifact_id)
        raw = self.svc.reports.read(ref).decode()
        self.assertIn("&lt;script&gt;", raw)
        self.assertNotIn("<script>", raw)

    def test_06_mail_edit_and_cancel(self):
        a = self.submit("담당자에게 내일 회의 일정을 묻는 메일을 작성해줘.")
        self.assertFalse(a.draft.attachments)
        b = self.svc.respond(a.request_id, RespondRequest(action="edit", edits={"subject": "변경"}))
        self.assertEqual(b.draft.version, 2)
        with self.assertRaises(AppError):
            self.confirm(a)
        c = self.confirm(b, "cancel")
        self.assertEqual(c.status, "cancelled")
        with self.assertRaises(AppError):
            self.confirm(b)
        self.assertFalse(self.http.posts)

    def test_07_report_edit_and_tamper(self):
        a = self.answer(self.submit())
        b = self.svc.respond(a.request_id, RespondRequest(action="edit", edits={"reason": "변경"}))
        self.assertEqual(b.draft.attachments[0].version, 2)
        self.assertEqual(len(b.artifacts), 2)
        with self.assertRaises(AppError):
            self.confirm(a)
        path = self.config.reports_dir / b.artifacts[-1].filename
        path.write_bytes(b"changed")
        with self.assertRaises(AppError):
            self.confirm(b)
        path.unlink()
        with self.assertRaises(AppError):
            self.confirm(b)
        self.assertFalse(self.http.posts)

    def test_08_confirm_once_mime(self):
        a = self.answer(self.submit())
        b = self.svc.respond(a.request_id, RespondRequest(action="edit",
            edits={"body_text": a.draft.body_text + "\n감사합니다."}))
        self.assertEqual(b.draft.attachments, a.draft.attachments)
        with ThreadPoolExecutor(2) as pool:
            results = list(pool.map(self.confirm, [b, b]))
        self.assertIn("succeeded", [x.status for x in results])
        self.assertEqual(self.confirm(b).mail_result.provider_message_id, "m1")
        self.assertEqual(len(self.http.posts), 1)
        actual = self.http.parsed()
        self.assertEqual(actual["To"], ACCOUNT)
        self.assertIn("[연차시연-01]", actual["Subject"])
        self.assertIn("감사합니다", actual.get_body().get_content())
        attached = next(actual.iter_attachments()).get_payload(decode=True)
        self.assertEqual(attached, (self.config.reports_dir / b.artifacts[0].filename).read_bytes())

    def test_09_unknown_and_review(self):
        a = self.answer(self.submit())
        self.http.result = "timeout"
        with self.assertRaises(TimeoutError):
            self.confirm(a)
        self.assertEqual(self.svc.read(a.request_id, True).status, "needs_review")
        self.assertEqual(self.confirm(a).status, "needs_review")
        self.http.found = True
        self.assertEqual(self.svc.read(a.request_id, True).status, "succeeded")
        self.assertEqual(len(self.http.posts), 1)

    def test_10_rejected_is_partial(self):
        a = self.answer(self.submit())
        self.http.result = "rejected"
        with self.assertRaises(ProviderError):
            self.confirm(a)
        b = self.svc.read(a.request_id)
        self.assertEqual(b.status, "partial")
        self.assertIsNone(b.completed_at)
        self.assertTrue(b.artifacts)

    def test_11_invalid_provider_reply(self):
        a = self.answer(self.submit())
        self.http.result = "invalid"
        with self.assertRaises(ProviderError):
            self.confirm(a)
        self.assertEqual(self.svc.read(a.request_id).status, "needs_review")

    def test_12_mail_search_and_ownership(self):
        empty = self.submit("받은 메일 검색")
        self.assertFalse(empty.messages)
        self.http.found = True
        inbox = self.submit("12월 1일부터 3일까지 연차 메일 찾아줘")
        self.assertEqual(inbox.applied_filter.keyword, "연차")
        self.assertIn("after:", self.http.search_params["q"])
        self.assertEqual(self.svc.read(inbox.request_id).messages[0].message_id, "m1")
        self.assertEqual(self.svc.message(inbox.request_id, "m1").body_text, "Hello")
        with self.assertRaises(AppError):
            self.svc.message(empty.request_id, "m1")
        self.assertEqual(self.submit("12월 5일부터 3일까지 받은 메일 찾아줘").missing_fields, ["search"])

    def test_13_no_connection(self):
        a = self.answer(self.submit())
        self.http.account = "other@example.invalid"
        with self.assertRaises(AppError) as exc:
            self.confirm(a)
        self.assertEqual(exc.exception.status_code, 503)
        self.gateway.token_source = lambda: None
        with self.assertRaises(AppError):
            self.submit("최근 받은 메일 찾아줘")
        self.assertFalse(self.http.posts)

    def test_14_expiry_and_retry(self):
        a = self.confirm(self.answer(self.submit()))
        b = self.submit(conversation_id=a.conversation_id)
        self.assertEqual(a.expires_at - a.completed_at, timedelta(days=30))
        clean = self.svc.retention.cleanup_expired
        self.assertFalse(clean(a.expires_at - timedelta(seconds=1))["deleted_request_ids"])
        with patch.object(Path, "unlink", side_effect=PermissionError()):
            self.assertEqual(clean(a.expires_at)["failed_request_ids"], [a.request_id])
        self.assertEqual(clean(a.expires_at)["deleted_request_ids"], [a.request_id])
        self.assertFalse((self.config.reports_dir / a.artifacts[0].filename).exists())
        self.assertEqual(self.svc.read(b.request_id), b)
        with self.assertRaises(AppError):
            self.svc.read(a.request_id)

    def test_15_storage_failure_blocks_delivery(self):
        a = self.submit()
        with patch.object(self.svc.reports, "render_and_save", side_effect=PermissionError()):
            with self.assertRaises(PermissionError):
                self.answer(a)
        self.assertEqual(self.svc.read(a.request_id), a)
        self.assertFalse(self.http.posts)

    def test_16_failed_result_commit_is_not_retried(self):
        a = self.answer(self.submit())
        original = self.svc.store.save

        def interrupted(state, revision):
            if state.status == "succeeded":
                raise OSError("record failure")
            original(state, revision)

        with patch.object(self.svc.store, "save", side_effect=interrupted):
            with self.assertRaises(OSError):
                self.confirm(a)
        self.assertEqual(self.confirm(a).status, "needs_review")
        self.assertEqual(len(self.http.posts), 1)

    def test_17_private_inputs_rejected_before_storage(self):
        with self.assertRaises(ValidationError):
            self.submit("메일 작성 API_KEY=not-a-real-value")
        with self.assertRaises(ValidationError):
            RespondRequest(action="edit", edits={"body_text": "비밀번호: test-only"})
        self.assertFalse(self.svc.store.path.exists())

    def test_18_step_by_step(self):
        view = self.submit("연차신청서를 작성해줘")
        for value in ("홍길동", "시연팀", "2026-12-21", "2026-12-22", "2", "개인 일정"):
            self.assertEqual(view.status, "waiting_input")
            view = self.answer(view, value)
        self.assertEqual(view.status, "succeeded")
        self.assertEqual(len(view.artifacts), 1)
        self.assertIsNone(view.draft)

    def test_19_stale_and_cross_request_confirmation(self):
        first = self.answer(self.submit())
        second = self.answer(self.submit())
        draft = first.draft
        for request_id, fingerprint in ((first.request_id, "mismatch"),
                                        (second.request_id, draft.content_fingerprint)):
            with self.assertRaises(AppError):
                self.svc.confirm_mail(draft.draft_id, ConfirmMail(
                    request_id=request_id, decision="confirm", displayed_version=draft.version,
                    displayed_fingerprint=fingerprint))
        self.assertFalse(self.http.posts)

    def test_20_disabled_oauth_never_requests_consent(self):
        from app.integrations import oauth
        with patch.object(oauth, "settings", replace(self.config, gmail_enabled=False)):
            with patch.object(oauth, "authorize", side_effect=AssertionError("interactive")):
                self.assertIsNone(oauth.access_token())
        self.assertFalse(self.http.posts)

    def test_21_explicit_other_recipient_is_not_redirected(self):
        with self.assertRaises(AppError) as error:
            self.submit("different@example.invalid 에게 메일 작성해줘")
        self.assertEqual(error.exception.status_code, 422)
        self.assertFalse(self.http.posts)

    def test_22_invalid_policy_does_not_invent_a_clause(self):
        source = self.svc.policy.repository.source
        doc = json.loads(source.read_text(encoding="utf-8"))
        doc["clauses"][0]["text"] = " "
        self.svc.policy.repository.source = self.config.runtime_dir.parent / "empty.json"
        self.svc.policy.repository.source.write_text(json.dumps(doc), encoding="utf-8")
        with self.assertRaises(ValueError):
            self.submit("연차 규정 알려줘")
