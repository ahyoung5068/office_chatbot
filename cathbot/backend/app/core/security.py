"""검증 오류에서 사용자 입력 원문·인증 비밀정보를 응답하지 않는다."""
from collections.abc import Iterable
from typing import Any


def public_validation_fields(errors: Iterable[dict[str, Any]]) -> list[dict[str, str]]:
    return [
        {
            "field": ".".join(str(part) for part in error.get("loc", [])),
            "code": str(error.get("type", "invalid")),
        }
        for error in errors
    ]
