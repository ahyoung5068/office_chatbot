"""SDK의 실제 직렬화·구조 검증을 사용하되 네트워크 대신 모의 전송만 허용한다."""
from dataclasses import replace
import json

import httpx2
import pytest
from pydantic import SecretStr

from app.core.config import Settings
from app.integrations import ai, check_ai
from app.models.contracts import Contract


MARKER = "credential-marker-for-local-tests"
INPUT = {"text": "연차 신청 항목을 알려줘"}


def response(content=None, status="completed"):
    if content is None:
        content = {"type": "output_text", "text": '{"kind":"policy_search"}', "annotations": []}
    return httpx2.Response(200, json={
        "id": "resp_test", "object": "response", "status": status, "error": None,
        "model": "test", "output": [{
            "id": "msg_test", "type": "message", "role": "assistant", "status": status,
            "content": [content],
        }],
    })


@pytest.fixture
def gateway(monkeypatch):
    for name, value in (("AI_PROVIDER", "openai"), ("AI_MODEL", "test"), ("AI_API_KEY", MARKER)):
        monkeypatch.setenv(name, value)
    config = Settings()
    requests, replies = [], []

    def handle(request):
        requests.append(request)
        reply = replies.pop(0)
        if reply == "timeout":
            raise httpx2.ReadTimeout(MARKER, request=request)
        if isinstance(reply, int):
            return httpx2.Response(reply, json={"error": {"message": MARKER}})
        return reply

    sdk = ai.OpenAI

    def client(**kwargs):
        assert kwargs["max_retries"] == 0
        transport = httpx2.MockTransport(handle)
        return sdk(**kwargs, http_client=httpx2.Client(transport=transport))

    monkeypatch.setattr(ai, "OpenAI", client)
    monkeypatch.setattr(ai, "sleep", lambda seconds: None)
    instance = ai.AiGateway(config=config, instructions="업무 종류만 반환", output_type=check_ai.ProbeResult)
    return instance, requests, replies


def test_planner_sdk_contract(gateway):
    from app.agents.orchestrator import Orchestrator

    instance, requests, replies = gateway
    planner = Orchestrator(instance.config)
    candidate = {"tasks": [{"kind": "report_create", "depends_on": []},
                           {"kind": "mail_send", "depends_on": ["report_create"]}],
                 "needs_clarification": False}
    replies.append(response({"type": "output_text", "text": json.dumps(candidate), "annotations": []}))
    tasks = planner.plan("연차신청서를 작성하고 담당자에게 메일로 보내줘", None)
    assert [s.kind for s in tasks] == ["report_create", "mail_send"]
    body = json.loads(requests[0].content)
    assert "tools" not in body and body["store"] is False
    schema = body["text"]["format"]["schema"]
    assert not schema["additionalProperties"] and not schema["$defs"]["Step"]["additionalProperties"]


def test_mail_copy_sdk_contract(gateway):
    from app.agents.mail import MailAgent, MailCopy

    instance, requests, replies = gateway
    agent = MailAgent(instance.config)
    copy = {"subject": "회의 일정 문의", "body_text": "가능한 시간을 알려주세요."}
    replies.append(response({"type": "output_text", "text": json.dumps(copy), "annotations": []}))
    assert agent.gateway.output_type is MailCopy
    assert agent.gateway.generate({"purpose": "회의 일정 문의"}, retry=False) == copy
    body = json.loads(requests[0].content)
    schema = body["text"]["format"]["schema"]
    assert set(schema["properties"]) == set(schema["required"]) == set(copy)
    assert schema["additionalProperties"] is False and "tools" not in body


def test_sdk_contract_and_configuration(gateway, caplog):
    instance, requests, replies = gateway
    replies.append(response())
    assert instance.generate(INPUT) == {"kind": "policy_search"}
    assert len(requests) == 1
    request = requests[0]
    assert request.method == "POST" and str(request.url) == "https://api.openai.com/v1/responses"
    body = json.loads(request.content)
    assert body["model"] == "test" and json.loads(body["input"]) == INPUT
    assert body["store"] is False and "tools" not in body
    schema = body["text"]["format"]
    assert schema["type"] == "json_schema" and schema["strict"] is True
    assert schema["schema"]["additionalProperties"] is False
    assert MARKER not in repr(instance.config) + str(body) + caplog.text


@pytest.mark.parametrize("change", [
    {"ai_provider": "disabled"}, {"ai_model": ""}, {"ai_api_key": SecretStr("")},
    {"ai_api_key": SecretStr("your_api_key_here")},
])
def test_missing_config_is_local(gateway, change):
    instance, requests, _ = gateway
    instance.config = replace(instance.config, **change)
    with pytest.raises(ai.AiError, match="AI_NOT_CONFIGURED") as exc:
        instance.generate(INPUT)
    assert not requests and exc.value.attempts == 0


@pytest.mark.parametrize("data", [
    {}, {"text": MARKER}, {"nested": [{"AI_API_KEY": "placeholder"}]},
    {"text": "비밀번호: test-only"}, {"text": "Bearer example-marker"}, {"token": "test-only"},
])
def test_invalid_input_never_sent(gateway, data):
    instance, requests, _ = gateway
    with pytest.raises(ai.AiError, match="AI_INVALID_INPUT"):
        instance.generate(data)
    assert not requests


@pytest.mark.parametrize("status", [400, 401, 403, 429])
def test_rejection_is_sanitized_without_retry(gateway, status, caplog):
    instance, requests, replies = gateway
    replies.append(status)
    with pytest.raises(ai.AiError, match=f"AI_HTTP_{status}") as exc:
        instance.generate(INPUT)
    assert len(requests) == exc.value.attempts == 1
    assert MARKER not in str(exc.value) + caplog.text


def test_transient_error_recovers(gateway):
    instance, requests, replies = gateway
    replies.extend([503, response()])
    assert instance.generate(INPUT)["kind"] == "policy_search"
    assert len(requests) == 2


@pytest.mark.parametrize("retry,limit", [(True, 2), (False, 1)])
def test_timeout_stops_at_limit(gateway, retry, limit):
    instance, requests, replies = gateway
    replies.extend(["timeout", "timeout", response()])
    with pytest.raises(ai.AiError, match="AI_TIMEOUT") as exc:
        instance.generate(INPUT, retry=retry)
    assert len(requests) == exc.value.attempts == limit


def test_deadline_exhausted(gateway, monkeypatch):
    instance, requests, replies = gateway
    replies.extend([response()])
    clock = iter([0, 0, 6])
    monkeypatch.setattr(ai, "monotonic", lambda: next(clock))
    with pytest.raises(ai.AiError, match="AI_TIMEOUT"):
        instance.generate(INPUT)
    assert len(requests) == 1


@pytest.mark.parametrize("reply,code", [
    (response({"type": "refusal", "refusal": "refused"}), "AI_REFUSED"),
    (response(status="incomplete"), "AI_INCOMPLETE"),
    (response({"type": "output_text", "text": '{"kind":"invalid"}'}), "AI_INVALID_OUTPUT"),
    (response({"type": "output_text", "text": '{"kind":"mail_send","approved":true}'}), "AI_INVALID_OUTPUT"),
    (response({"type": "output_text", "text": "broken"}), "AI_INVALID_OUTPUT"),
])
def test_bad_result_is_not_retried(gateway, reply, code):
    instance, requests, replies = gateway
    replies.append(reply)
    with pytest.raises(ai.AiError, match=code):
        instance.generate(INPUT)
    assert len(requests) == 1


def test_other_schema_and_private_output(gateway):
    class Answer(Contract):
        answer: str

    instance, requests, replies = gateway
    instance.output_type = Answer
    replies.append(response({"type": "output_text", "text": json.dumps({"answer": MARKER})}))
    with pytest.raises(ai.AiError, match="AI_INVALID_OUTPUT"):
        instance.generate(INPUT)
    assert len(requests) == 1


def test_client_setup_failure_is_sanitized(gateway, monkeypatch):
    instance, requests, _ = gateway

    def fail(**kwargs):
        raise ValueError(MARKER)

    monkeypatch.setattr(ai, "OpenAI", fail)
    with pytest.raises(ai.AiError, match="AI_CLIENT_ERROR") as exc:
        instance.generate(INPUT)
    assert MARKER not in str(exc.value) and not requests


@pytest.mark.parametrize("reply,exit_code,expected", [
    (response(), 0, "PASS"),
    (response({"type": "output_text", "text": '{"kind":"mail_send"}'}), 1, "AI_UNEXPECTED_CLASSIFICATION"),
    (503, 1, "AI_HTTP_503"),
])
def test_check_command_is_single_call(gateway, monkeypatch, capsys, reply, exit_code, expected):
    instance, requests, replies = gateway
    replies.append(reply)
    monkeypatch.setattr(check_ai, "AiGateway", lambda **kwargs: instance)
    assert check_ai.main() == exit_code
    output = capsys.readouterr().out
    assert expected in output and MARKER not in output
    assert len(requests) == 1
