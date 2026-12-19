"""요청별 상태 전이. 외부 발송은 confirm_mail에서만 시작한다."""
from datetime import datetime, timezone
from threading import Lock
from uuid import uuid4
import re

from langsmith import tracing_context

from app.agents import mail, orchestrator, report
from app.agents.policy import PolicyAgent
from app.agents.mail_search import MailSearchAgent
from app.integrations.demo_inbox import DemoInbox
from app.api.schemas.mail import ConfirmMail
from app.api.schemas.requests import CreateRequest, RespondRequest
from app.api.schemas.results import StateView
from app.core.config import settings
from app.core.errors import AppError, ProviderError, conflict, missing
from app.integrations.gmail import GmailGateway
from app.integrations.google_calendar import CalendarGateway
from app.models.contracts import CalendarPlan, CalendarResult
from app.models.contracts import Approval, Contact, LeaveFields, RequestState, SendResult
from app.repositories.state import StateRepository
from app.services.mail_delivery import MailDeliveryService, delivery_key
from app.services.reports import ReportService
from app.services.retention import RETENTION_PERIOD, RetentionService
from app.services.staffing import build_staffing_graph, demo_calendars, PERIOD_FIELDS


def finish(state, message):
    state.status = "succeeded"
    state.summary = message
    state.completed_at = datetime.now(timezone.utc)
    state.expires_at = state.completed_at + RETENTION_PERIOD


def wait(state, task, fields, message):
    state.status = "waiting_input"
    if task:
        task.status = "waiting_input"
    state.missing_fields = fields
    state.summary = message


class WorkflowService:
    def __init__(self, config=settings, gateway=None, calendar=None):
        self.config = config
        self.orchestrator = orchestrator.Orchestrator(config)
        self.store = StateRepository(config.runtime_dir)
        self.reports = ReportService(config.reports_dir)
        self.retention = RetentionService(self.store, self.reports)
        self.gateway = gateway or (DemoInbox() if config.mock_inbox else GmailGateway(
            config.gmail_account, read_only=config.gmail_read_only))
        self.mail_search = MailSearchAgent(config)
        self.mail = mail.MailAgent(config)
        self.delivery = MailDeliveryService(self.gateway, self.reports, config)
        self.policy = PolicyAgent(config.policies_dir, Contact(name=config.contact_name, email=config.contact_email),
                                  config=config)
        self.report = report.ReportAgent(config)
        self.staffing = build_staffing_graph(demo_calendars())
        self.calendar = calendar
        self._calendar_lock = Lock()
        if (calendar is None and config.calendar_enabled and config.gmail_enabled
                and not config.gmail_read_only and not config.mock_inbox):
            self.calendar = CalendarGateway(config.gmail_account)

    def _plan(self, text, template):
        steps = self.orchestrator.plan(text, template)
        kinds = [task.kind for task in steps]
        # 명시적인 신청 요청은 메일·일정 검토까지 진행한다. 양식 작성만 요청한 경우에는 저장에서 끝낸다.
        if (self.calendar and "report_create" in kinds and "mail_send" not in kinds
                and orchestrator.leave_request(re.sub(r"\s+", "", text))):
            return orchestrator.build(kinds + ["mail_send"])
        return steps

    def _calendar_plan(self, state):
        return CalendarPlan(account=self.config.gmail_account, title=f"연차 · {state.fields.employee_name}",
                            start=state.fields.start_date, end=state.fields.end_date)

    def _check_leave(self, fields):
        with tracing_context(enabled=False):
            return self.staffing.invoke({
                "department": fields.department, "employee_name": fields.employee_name,
                "start": fields.start_date, "end": fields.end_date,
            })["check"]

    def _persist(self, state, new_file=None):
        try:
            self.store.save(state, state.revision)
        except Exception:
            if new_file:
                self.reports.path(new_file).unlink(missing_ok=True)
            raise
        return StateView.public(state)

    def submit(self, payload: CreateRequest):
        if payload.template_id and payload.template_id != "annual-leave":
            raise missing()
        state = RequestState(request_id=uuid4().hex, conversation_id=payload.conversation_id or uuid4().hex,
                             tasks=self._plan(payload.text, payload.template_id),
                             original_text=payload.text, turns=[payload.text])
        return self._advance(state, {})

    def _advance(self, state, changes, *, policy_question=None):
        if any(task.kind == "mail_send" for task in state.tasks):
            recipient_text = state.original_text + "\n" + (policy_question or "")
            listed = re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[a-zA-Z]{2,}", recipient_text)
            if any(x.casefold() != self.config.contact_email.casefold() for x in listed):
                raise AppError("RECIPIENT_NOT_ALLOWED", "현재 시연에서는 고정 담당자만 선택할 수 있습니다.", 422)
        state.missing_fields = []
        state.unresolved = []
        if not state.tasks:
            wait(state, None, ["intent"], "규정 검색, 연차신청서 작성, 메일 업무 중 원하는 일을 알려주세요.")
            return self._persist(state)
        new_file = None
        for task in state.tasks:
            if task.status == "succeeded":
                continue
            if task.kind == "policy_search":
                result = self.policy.answer(policy_question or state.original_text,
                                            combined=len(state.tasks) > 1 and not policy_question)
                state.evidence = result.citations
                state.unresolved = result.unresolved
                if not result.answerable and len(state.tasks) > 1:
                    # STEP 1의 보완 대기 화면에는 로컬에서 확인한 임시 값만 남긴다.
                    if any(t.kind == "report_create" for t in state.tasks):
                        report.collect(state.fields, report.extract(state.original_text))
                    wait(state, task, ["policy_question"], result.answer + " 확인할 규정을 다시 입력해 주세요.")
                    return self._persist(state)
                task.status = "succeeded"
                state.summary = result.answer
            elif task.kind == "report_create":
                if task.status in {"pending", "blocked"} and not changes:
                    changes = self.report.extract(state.original_text)
                    # 규정 보완 중의 임시 값이 검증된 신청 정보에 섞이지 않게 한다.
                    state.fields = LeaveFields()
                missing_keys = report.collect(state.fields, changes)
                state.leave_check = None
                # 사유와 신청 일수가 없어도 일정이 확정되는 즉시 확인한다.
                if not {"employee_name", "department", "start_date", "end_date"}.intersection(missing_keys):
                    check = state.leave_check = self._check_leave(state.fields)
                    if check.decision != "available":
                        state.draft = None
                        wait(state, task, check.retry_fields, check.message)
                        return self._persist(state)
                    if (state.fields.requested_days and
                            state.fields.requested_days != len(check.days)):
                        state.fields.requested_days = None
                        missing_keys.insert(0, "requested_days")
                if missing_keys:
                    state.draft = None
                    key = missing_keys[0]
                    hint = {"requested_days": " (1 이상의 정수)", "start_date": " (YYYY-MM-DD)",
                            "end_date": " (시작일 이후 또는 같은 날, YYYY-MM-DD)"}.get(key, "")
                    question = "신청 사유를 알려주세요." if key == "reason" else f"{report.LABELS[key]} 정보를 알려주세요.{hint}"
                    if key == "requested_days" and state.leave_check:
                        question = f"선택한 기간은 {len(state.leave_check.days)}일입니다. 신청 일수를 입력해 주세요."
                    wait(state, task, missing_keys, question)
                    return self._persist(state)
                new_file = self.reports.render_and_save(state)
                state.artifacts.append(new_file)
                task.status = "succeeded"
                state.summary = "연차신청서를 저장했습니다. 아래 파일을 열어 확인해 주세요."
            elif task.kind == "mail_search":
                try:
                    criteria = self.mail_search.interpret(state.original_text)
                except AppError as exc:
                    if exc.status_code != 422:
                        raise
                    wait(state, task, ["search"], "발신자, 검색어와 올바른 검색 기간을 다시 알려주세요.")
                    return self._persist(state)
                state.messages, state.truncated = self.gateway.search(criteria)
                state.account_ref = self.gateway.account
                state.mail_filter = criteria
                task.status = "succeeded"
                state.summary = (f"수신 메일 {len(state.messages)}건을 표시합니다."
                                 if state.messages else "검색 조건에 맞는 수신 메일이 없습니다.")
                if isinstance(self.gateway, DemoInbox):
                    state.summary = "모의 수신함 · " + state.summary
            elif task.kind == "mail_send":
                try:
                    if state.artifacts:
                        self.reports.read(state.artifacts[-1])
                    state.draft = self.mail.compose(state, changes)
                    if self.calendar and state.draft.attachment_refs:
                        state.draft.calendar = self._calendar_plan(state)
                        state.draft.content_fingerprint = mail.fingerprint(state.draft)
                except Exception:
                    # 아직 상태에 커밋되지 않은 이번 버전만 정리한다.
                    if new_file:
                        self.reports.path(new_file).unlink(missing_ok=True)
                    raise
                state.approval = None
                task.status = state.status = "waiting_confirmation"
                state.summary = "수신자·제목·본문·첨부를 확인하세요. 아직 발송하지 않았습니다."
                if state.draft.calendar:
                    state.summary = "신청 가능합니다. 메일과 종일 일정을 확인하세요. 승인하면 Gmail 발송 후 캘린더에 등록합니다."
                return self._persist(state, new_file)
        finish(state, state.summary)
        return self._persist(state, new_file)

    def respond(self, request_id: str, payload: RespondRequest):
        state = self.store.get(request_id)
        if payload.expected_revision is not None and payload.expected_revision != state.revision:
            raise conflict()
        if state.status not in {"waiting_input", "waiting_confirmation"}:
            raise conflict()
        if payload.action == "cancel":
            return self._cancel(state)
        key = state.missing_fields[0] if state.missing_fields else None
        policy_question = None
        if payload.action == "answer":
            if not key:
                raise conflict()
            text = payload.answer
            state.turns.append(text)
            if key == "intent":
                state.original_text = text
                state.tasks = self._plan(text, None)
                changes = {}
            elif key == "policy_question":
                policy_question = text
                changes = {}
            elif key == "search":
                state.original_text = text
                changes = {}
            elif key == "body_text":
                changes = {"body_text": text}
            else:
                proposed = self.report.extract(text, asked=key)
                if state.leave_check and state.leave_check.retry_fields == PERIOD_FIELDS:
                    # 새 기간에서 생략한 값에 보류된 종료일이나 일수를 섞지 않는다.
                    for field in PERIOD_FIELDS:
                        setattr(state.fields, field, None)
                # 보완 답변은 빈 칸만 채운다. 이미 검증된 항목은 명시적인 edit으로 수정한다.
                changes = {k: v for k, v in proposed.items() if k in state.missing_fields}
        else:
            changes = payload.edits.model_dump(exclude_none=True)
            state.turns.append(payload.edits.model_dump_json(exclude_none=True))
            keys = set(changes)
            if keys <= set(report.LABELS):
                step = next((t for t in state.tasks if t.kind == "report_create"), None)
                if not step or key in ("policy_question", "intent"):
                    raise conflict()
                step.status = "pending"
                if state.draft:
                    state.tasks[-1].status = "blocked"
            elif (not keys <= {"subject", "body_text"} or not state.draft
                  or (state.status != "waiting_confirmation" and key != "body_text")):
                raise conflict()
        state.approval = None
        return self._advance(state, changes, policy_question=policy_question)

    def _cancel(self, state):
        state.status = "cancelled"
        state.approval = None
        state.missing_fields = []
        for task in state.tasks:
            if task.status != "succeeded":
                task.status = "cancelled"
        state.summary = "남은 작업을 취소했습니다. 메일을 발송하지 않았습니다."
        return self._persist(state)

    def read(self, request_id: str, review=False):
        state = self.store.get(request_id)
        if review and state.status == "needs_review" and state.mail_result and state.draft:
            record = state.mail_result
            result = self.delivery.reconcile(record.send_key, state.draft.draft_id, record)
            if result.status == "sent" and result.provider_message_id:
                record.status = "sent"
                record.provider_message_id = result.provider_message_id
            elif result.status == "not_sent" and result.evidence_ref:
                record.status = "failed"
            else:
                return StateView.public(state)
            self._delivery_result(state)
            return self._persist(state)
        return StateView.public(state)

    def message(self, request_id, message_id):
        state = self.store.get(request_id)
        if (state.account_ref != self.gateway.account
                or not any(item.message_id == message_id for item in state.messages)):
            raise missing()
        return self.gateway.get_message(message_id)

    def confirm_mail(self, draft_id: str, payload: ConfirmMail):
        state = self.store.get(payload.request_id)
        draft = state.draft
        if not draft or draft.draft_id != draft_id:
            raise missing()
        if (draft.version != payload.displayed_version
                or draft.content_fingerprint != payload.displayed_fingerprint):
            raise conflict()
        if state.mail_result and payload.decision == "confirm":
            return StateView.public(state)
        if state.status != "waiting_confirmation":
            raise conflict()
        if payload.decision == "cancel":
            return self._cancel(state)
        if payload.decision == "edit":
            wait(state, state.tasks[-1], ["body_text"], "새 본문을 입력하거나 수정할 항목을 지정해 주세요.")
            return self._persist(state)
        if draft.attachment_refs and (not state.leave_check or state.leave_check.decision != "available"
                                      or self._check_leave(state.fields) != state.leave_check):
            raise AppError("LEAVE_RECHECK_REQUIRED", "팀 일정 확인이 필요합니다. 새 요청으로 다시 신청해 주세요.", 409)
        if payload.approve_calendar != bool(draft.calendar):
            raise AppError("CALENDAR_APPROVAL_REQUIRED", "최신 메일과 캘린더 일정을 함께 확인해 주세요.", 409)
        if self.calendar and draft.attachment_refs and not draft.calendar:
            raise AppError("PREVIEW_EXPIRED", "일정 정보가 없는 이전 초안입니다. 새 요청으로 신청해 주세요.", 409)
        if draft.calendar:
            if not self.calendar or not draft.attachment_refs or draft.calendar != self._calendar_plan(state):
                raise conflict()
            self.calendar.require()
        approval = Approval(draft_id=draft_id, draft_version=draft.version,
                            content_fingerprint=draft.content_fingerprint, confirmed=True,
                            calendar_confirmed=payload.approve_calendar,
                            confirmed_at=datetime.now(timezone.utc))
        files = self.delivery.prepare(draft, approval)
        key = delivery_key(draft)
        state.approval = approval
        state.mail_result = SendResult(status="unknown", send_key=key)
        self._delivery_result(state)
        # 외부 호출 전에 기존 revision을 조건으로 내구성 있는 선점 기록을 남긴다.
        try:
            self.store.save(state, state.revision)
        except AppError as exc:
            current = self.store.get(payload.request_id)
            if exc.status_code == 409 and current.mail_result and current.mail_result.send_key == key:
                return StateView.public(current)
            raise
        result = self.delivery.send(draft, key, files)
        state.mail_result = result
        self._delivery_result(state)
        view = self._persist(state)
        if result.status != "sent":
            raise ProviderError()
        if draft.calendar:
            return self._register_calendar(state)
        return view

    def retry_calendar(self, request_id, expected_revision):
        state = self.store.get(request_id)
        if state.revision != expected_revision or state.status != "partial":
            raise conflict()
        return self._register_calendar(state)

    def _register_calendar(self, state):
        # 한 프로세스에서 복구 요청과 최초 등록이 동시에 Google로 나가는 것을 막는다.
        if not self._calendar_lock.acquire(blocking=False):
            raise AppError("CALENDAR_BUSY", "일정 등록이 진행 중입니다. 잠시 후 상태를 조회하세요.", 409)
        try:
            return self._write_calendar(state)
        finally:
            self._calendar_lock.release()

    def _write_calendar(self, state):
        draft, approval, record = state.draft, state.approval, state.calendar_result
        if (not self.calendar or not draft or not draft.calendar or not approval
                or not approval.confirmed or not approval.calendar_confirmed
                or not state.mail_result or state.mail_result.status != "sent"
                or not state.mail_result.provider_message_id or state.mail_result.send_key != delivery_key(draft)
                or approval.draft_id != draft.draft_id or approval.draft_version != draft.version
                or approval.content_fingerprint != draft.content_fingerprint
                or draft.content_fingerprint != mail.fingerprint(draft)
                or draft.calendar != self._calendar_plan(state) or not record
                or record.event_id != "leave" + state.request_id or record.status == "registered"):
            raise conflict()
        recover = record.status != "pending"
        record.status = "unknown"
        state.summary = "메일 발송 완료 · 일정 등록 결과를 확인 중입니다. 메일은 다시 보내지 마세요."
        self.store.save(state, state.revision)
        try:
            self.calendar.register(draft.calendar, record.event_id, recover=recover)
        except AppError:
            record.status = "failed"
            state.summary = "메일 발송 완료 · 캘린더 연결을 확인한 뒤 일정만 다시 등록하세요."
        except (ProviderError, OSError):
            state.summary = "메일 발송 완료 · 일정 등록 여부가 불확실합니다. 같은 일정 ID로 확인 후 복구하세요."
        else:
            record.status = "registered"
            finish(state, "Gmail 발송과 Google 캘린더 종일 일정 등록을 완료했습니다.")
        return self._persist(state)

    @staticmethod
    def _delivery_result(state):
        last = state.tasks[-1]
        if state.mail_result.status == "sent":
            last.status = "succeeded"
            if state.draft.calendar and state.approval and state.approval.calendar_confirmed:
                state.calendar_result = CalendarResult(status="pending", event_id="leave" + state.request_id)
                state.status = "partial"
                state.summary = "메일 발송 완료 · 캘린더 일정 등록이 남았습니다."
            else:
                finish(state, "Gmail에서 메일 발송을 확인했습니다.")
        elif state.mail_result.status == "failed":
            last.status = "failed"
            state.status = "partial" if state.artifacts else "failed"
            state.summary = "메일 발송에 실패했습니다." + (" 저장된 신청서는 열 수 있습니다." if state.artifacts else "")
        else:
            state.status = last.status = "needs_review"
            state.summary = "발송 여부를 확인 중입니다. 재발송하지 말고 보낸편지함을 확인해 주세요."


workflow_service = WorkflowService()
