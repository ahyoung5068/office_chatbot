"""F-23. 업무 데이터만 전달하고 검증된 구조화 응답만 반환한다."""
import json
import re
from time import monotonic, sleep

from openai import APIConnectionError, APIStatusError, APITimeoutError, OpenAI, OpenAIError
from pydantic import BaseModel

from app.api.schemas.requests import reject_credentials
from app.core.config import Settings, settings
from app.core.errors import ProviderError


class AiError(ProviderError):
    """공급자 오류 본문과 입력 원문을 전달하지 않는다."""

    def __init__(self, code: str, attempts: int = 0):
        super().__init__(code)
        self.code = code
        self.attempts = attempts


def _check_content(value, key: str) -> None:
    if isinstance(value, dict):
        for name, item in value.items():
            if not isinstance(name, str) or re.search(
                r"(?i)api[_-]?key|authorization|(?:^|access|refresh|[_-])token$|password|secret|비밀번호", name
            ):
                raise ValueError()
            _check_content(name, key)
            _check_content(item, key)
    elif isinstance(value, list):
        for item in value:
            _check_content(item, key)
    elif isinstance(value, str):
        if key in value:
            raise ValueError()
        reject_credentials(value)
    elif value is not None and not isinstance(value, (int, float, bool)):
        raise ValueError()


class AiGateway:
    """호출자가 업무별 지시문과 닫힌 Pydantic 스키마를 지정한다."""

    def __init__(self, *, instructions: str, output_type: type[BaseModel],
                 config: Settings = settings):
        self.config = config
        self.instructions = instructions
        self.output_type = output_type

    def generate(self, business_content: dict, *, retry: bool = True) -> dict:
        key = self.config.ai_api_key.get_secret_value()
        if (self.config.ai_provider != "openai" or not self.config.ai_model
                or not key or key == "your_api_key_here"):
            raise AiError("AI_NOT_CONFIGURED")
        try:
            if not isinstance(business_content, dict) or not business_content:
                raise ValueError()
            _check_content(business_content, key)
            _check_content(self.instructions, key)
            payload = json.dumps(business_content, ensure_ascii=False, allow_nan=False)
        except (ValueError, TypeError, RecursionError):
            raise AiError("AI_INVALID_INPUT") from None

        # 키와 업무 내용이 다른 공급자로 전달되지 않도록 대상 주소를 고정한다.
        try:
            client = OpenAI(api_key=key, base_url="https://api.openai.com/v1", max_retries=0)
        except (OpenAIError, ValueError, OSError):
            raise AiError("AI_CLIENT_ERROR") from None
        with client:
            return self._request(client, payload, max_attempts=2 if retry else 1)

    def _request(self, client: OpenAI, payload: str, max_attempts: int) -> dict:
        deadline = monotonic() + 5
        attempts = 0
        while attempts < max_attempts:
            remaining = deadline - monotonic()
            if remaining <= 0:
                raise AiError("AI_TIMEOUT", attempts)
            attempts += 1
            try:
                response = client.responses.parse(
                    model=self.config.ai_model, instructions=self.instructions, input=payload,
                    text_format=self.output_type, store=False, max_output_tokens=512,
                    timeout=min(2 if max_attempts > 1 else 5, remaining),
                )
                if monotonic() > deadline:
                    raise AiError("AI_TIMEOUT", attempts)
                if response.status != "completed" or response.error is not None:
                    raise AiError("AI_INCOMPLETE", attempts)
                messages = [item for item in response.output if item.type == "message"]
                if any(part.type == "refusal" for msg in messages for part in msg.content):
                    raise AiError("AI_REFUSED", attempts)
                parsed = response.output_parsed
                if (len(messages) != 1 or len(messages[0].content) != 1
                        or not isinstance(parsed, self.output_type)):
                    raise AiError("AI_INVALID_OUTPUT", attempts)
                result = parsed.model_dump(mode="json")
                _check_content(result, self.config.ai_api_key.get_secret_value())
                return result
            except APITimeoutError:
                code = "AI_TIMEOUT"
            except APIConnectionError:
                code = "AI_CONNECTION_ERROR"
            except APIStatusError as exc:
                if exc.status_code not in {408, 500, 502, 503, 504}:
                    raise AiError(f"AI_HTTP_{exc.status_code}", attempts) from None
                code = f"AI_HTTP_{exc.status_code}"
            except (OpenAIError, ValueError, TypeError, AttributeError):
                raise AiError("AI_INVALID_OUTPUT", attempts) from None
            if attempts == max_attempts or deadline - monotonic() <= 0.2:
                raise AiError(code, attempts)
            sleep(0.2)
