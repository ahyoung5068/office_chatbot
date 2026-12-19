"""사용자 입력과 서버 내부 상태를 분리한다."""
import re
from typing import Annotated, Literal

from pydantic import AfterValidator, Field, StringConstraints, model_validator

from app.models.contracts import Contract


def reject_credentials(text: str) -> str:
    if re.search(
        r"(?i)(?:\b(?:api[_-]?key|access[_-]?token|refresh[_-]?token|client_secret|password)"
        r"|비밀번호|인증키|액세스\s*토큰)[\"']?\s*[:=]\s*\S+"
        r"|\bBearer\s+[A-Za-z0-9._-]{8,}|(?:sk-|ya29\.)[A-Za-z0-9._-]{12,}",
        text,
    ):
        raise ValueError("authentication data is not a business input")
    return text


Text = Annotated[str, StringConstraints(strict=True, strip_whitespace=True, min_length=1),
                 AfterValidator(reject_credentials)]
Identifier = Annotated[Text, Field(pattern=r"^[A-Za-z0-9_-]+$", max_length=128)]


class CreateRequest(Contract):
    text: Text
    conversation_id: Identifier | None = None
    template_id: Identifier | None = None


class Edits(Contract):
    employee_name: Text | None = None
    department: Text | None = None
    start_date: Text | None = None
    end_date: Text | None = None
    requested_days: Annotated[int, Field(strict=True, ge=1)] | None = None
    reason: Text | None = None
    subject: Annotated[Text, Field(pattern=r"^[^\r\n]+$")] | None = None
    body_text: Text | None = None


class RespondRequest(Contract):
    action: Literal["answer", "edit", "cancel"]
    answer: Text | None = None
    edits: Edits | None = None
    expected_revision: Annotated[int, Field(strict=True, ge=1)] | None = None

    @model_validator(mode="after")
    def required_payload(self) -> "RespondRequest":
        if (self.action == "answer") != (self.answer is not None):
            raise ValueError("answer mismatch")
        if (self.action == "edit") != (self.edits is not None):
            raise ValueError("edits mismatch")
        if self.edits and not self.edits.model_dump(exclude_none=True):
            raise ValueError("empty edits")
        return self
