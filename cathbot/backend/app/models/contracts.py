"""기능분해표의 논리 계약. 저장·업무 실행 로직은 포함하지 않는다."""
from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

RequestStatus = Literal[
    "running", "waiting_input", "waiting_confirmation", "succeeded",
    "partial", "failed", "needs_review", "cancelled",
]
TaskStatus = Literal[
    "pending", "blocked", "running", "waiting_input", "waiting_confirmation",
    "succeeded", "failed", "needs_review", "cancelled",
]
TaskKind = Literal["policy_search", "report_create", "mail_search", "mail_send"]


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Contact(Contract):
    name: str
    email: str


class FieldSpec(Contract):
    key: str
    label: str
    type: Literal["string", "date", "integer"]
    required: bool


class TemplateSpec(Contract):
    template_id: str
    title: str
    version: str
    fields: list[FieldSpec]
    output_format: Literal["html"] = "html"


class LeaveFields(Contract):
    employee_name: str | None = None
    department: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    requested_days: int | None = Field(default=None, ge=1)
    reason: str | None = None


class StaffingDay(Contract):
    day: date
    absent: list[str]
    remaining: int
    already_on_leave: bool


class LeaveCheck(Contract):
    decision: Literal["available", "blocked", "unknown"]
    message: str
    minimum_staff: int | None = None
    days: list[StaffingDay] = Field(default_factory=list)
    retry_fields: list[str] = Field(default_factory=list)


class Evidence(Contract):
    doc_id: str
    title: str
    version: str
    clause_id: str
    text: str
    source_ref: str
    is_sample: bool = True


class PolicyAnswer(Contract):
    answer: str
    answerable: bool
    citations: list[Evidence] = Field(default_factory=list)
    unresolved: list[str] = Field(default_factory=list)
    contact: Contact | None = None


class ArtifactRef(Contract):
    artifact_id: str
    request_id: str
    version: int = Field(ge=1)
    filename: str
    relative_path: str
    mime_type: Literal["text/html"] = "text/html"
    content_fingerprint: str
    size_bytes: int = Field(ge=0)


class MailSearchFilter(Contract):
    sender: str | None = None
    date_from: date | None = None
    date_to: date | None = None
    keyword: str | None = None
    limit: int = Field(default=10, ge=1, le=10)
    order: Literal["newest_first"] = "newest_first"


class CalendarPlan(Contract):
    account: str
    title: str
    start: date
    end: date
    calendar_id: Literal["primary"] = "primary"


class CalendarResult(Contract):
    status: Literal["pending", "unknown", "failed", "registered"]
    event_id: str = Field(pattern=r"^[0-9a-v]{5,1024}$")


class MailDraft(Contract):
    draft_id: str
    request_id: str
    version: int = Field(ge=1)
    account_ref: str
    to: list[str]
    subject: str
    body_text: str
    attachment_refs: list[ArtifactRef] = Field(default_factory=list)
    calendar: CalendarPlan | None = None
    content_fingerprint: str


class Approval(Contract):
    draft_id: str
    draft_version: int = Field(ge=1)
    content_fingerprint: str
    confirmed: bool = False
    calendar_confirmed: bool = False
    confirmed_at: datetime | None = None


class SendResult(Contract):
    status: Literal["sent", "failed", "unknown"]
    send_key: str
    provider_message_id: str | None = None
    error_code: str | None = None


class ReconciliationResult(Contract):
    """기존 발송 건의 사후 조회 결과. 조회 0건만으로 미발송을 확정하지 않는다."""

    status: Literal["sent", "not_sent", "unresolved"]
    provider_message_id: str | None = None
    checked_at: datetime
    evidence_ref: str | None = None


class TaskSpec(Contract):
    task_id: str
    kind: TaskKind
    depends_on: list[str] = Field(default_factory=list)
    input_refs: dict[str, Any] = Field(default_factory=dict)
    completion_rule: str
    status: TaskStatus = "pending"


class Plan(Contract):
    request_id: str
    tasks: list[TaskSpec]
    clarification: str | None = None


class AgentResult(Contract):
    request_id: str
    task_id: str
    status: TaskStatus
    data: dict[str, Any] | None = None
    evidence: list[Evidence] = Field(default_factory=list)
    artifact_refs: list[ArtifactRef] = Field(default_factory=list)
    missing_fields: list[str] = Field(default_factory=list)
    error_code: str | None = None


class MailItem(Contract):
    message_id: str
    sender: str = Field(alias="from")
    to: list[str]
    subject: str
    received_at: datetime
    snippet: str


class RequestState(Contract):
    request_id: str
    conversation_id: str
    revision: int = Field(default=0, ge=0)
    status: RequestStatus = "running"
    tasks: list[TaskSpec] = Field(default_factory=list)
    fields: LeaveFields = Field(default_factory=LeaveFields)
    leave_check: LeaveCheck | None = None
    evidence: list[Evidence] = Field(default_factory=list)
    artifacts: list[ArtifactRef] = Field(default_factory=list)
    draft: MailDraft | None = None
    approval: Approval | None = None
    completed_at: datetime | None = None
    expires_at: datetime | None = None
    original_text: str = ""
    turns: list[str] = Field(default_factory=list)
    summary: str = ""
    missing_fields: list[str] = Field(default_factory=list)
    unresolved: list[str] = Field(default_factory=list)
    mail_result: SendResult | None = None
    calendar_result: CalendarResult | None = None
    messages: list[MailItem] = Field(default_factory=list)
    mail_filter: MailSearchFilter | None = None
    truncated: bool = False
    account_ref: str | None = None
