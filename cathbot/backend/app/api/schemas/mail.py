from typing import Literal

from pydantic import Field, StrictBool

from app.api.schemas.requests import Identifier, Text
from app.models.contracts import Contract


class ConfirmMail(Contract):
    request_id: Identifier
    decision: Literal["confirm", "edit", "cancel"]
    displayed_version: int = Field(ge=1, strict=True)
    displayed_fingerprint: Text
    approve_calendar: StrictBool = False


class CalendarRetry(Contract):
    expected_revision: int = Field(ge=1, strict=True)


class CalendarConnection(Contract):
    enabled: bool
    connected: bool
    message: str


class MailConnection(Contract):
    account_ref: str
    connected: bool
    capabilities: list[Literal["read", "send"]]
    status: Literal["not_configured", "connected", "permission_required", "account_mismatch"]


class MessageBody(Contract):
    message_id: str
    body_text: str
