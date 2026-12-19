"""명시적인 공개 필드만 직렬화한다. 파일 경로와 발송 키는 서버에 남긴다."""
from datetime import datetime

from app.models.contracts import (
    CalendarPlan, CalendarResult, Contract, Evidence, LeaveCheck, LeaveFields, MailItem, MailSearchFilter, RequestState,
    RequestStatus, TaskKind, TaskStatus,
)


class Stage(Contract):
    task_id: str
    kind: TaskKind
    status: TaskStatus
    depends_on: list[str]


class Document(Contract):
    artifact_id: str
    filename: str
    version: int
    url: str


class Preview(Contract):
    draft_id: str
    version: int
    content_fingerprint: str
    to: list[str]
    subject: str
    body_text: str
    attachments: list[Document]
    calendar: CalendarPlan | None = None


class Delivery(Contract):
    status: str
    provider_message_id: str | None


class StateView(Contract):
    request_id: str
    conversation_id: str
    revision: int
    status: RequestStatus
    summary: str
    tasks: list[Stage]
    fields: LeaveFields
    leave_check: LeaveCheck | None = None
    missing_fields: list[str]
    unresolved: list[str]
    citations: list[Evidence]
    artifacts: list[Document]
    draft: Preview | None
    mail_result: Delivery | None
    calendar_result: CalendarResult | None = None
    messages: list[MailItem]
    applied_filter: MailSearchFilter | None
    truncated: bool
    completed_at: datetime | None
    expires_at: datetime | None

    @classmethod
    def public(cls, state: RequestState) -> "StateView":
        def document(ref):
            return Document(artifact_id=ref.artifact_id, version=ref.version, filename=ref.filename,
                            url=f"/api/artifacts/{ref.artifact_id}")

        preview = result = None
        draft = state.draft
        if draft:
            preview = Preview(draft_id=draft.draft_id, version=draft.version, to=draft.to,
                              subject=draft.subject, body_text=draft.body_text, calendar=draft.calendar,
                              content_fingerprint=draft.content_fingerprint,
                              attachments=[document(a) for a in draft.attachment_refs])
        if state.mail_result:
            result = Delivery(status=state.mail_result.status,
                              provider_message_id=state.mail_result.provider_message_id)
        return cls(
            request_id=state.request_id, conversation_id=state.conversation_id,
            revision=state.revision, status=state.status, summary=state.summary,
            tasks=[Stage.model_validate(task, from_attributes=True) for task in state.tasks],
            fields=state.fields, leave_check=state.leave_check,
            missing_fields=state.missing_fields, unresolved=state.unresolved,
            citations=state.evidence, artifacts=[document(a) for a in state.artifacts],
            draft=preview, mail_result=result, calendar_result=state.calendar_result, messages=state.messages,
            applied_filter=state.mail_filter, truncated=state.truncated,
            completed_at=state.completed_at, expires_at=state.expires_at,
        )


class Health(Contract):
    status: str
    stage: str
    business_features_ready: bool
    ai_connected: bool
    gmail_connected: bool
    local_services_ready: bool


class ErrorField(Contract):
    field: str
    code: str


class ErrorDetail(Contract):
    code: str
    message: str
    fields: list[ErrorField] | None = None


class ErrorResponse(Contract):
    error: ErrorDetail
