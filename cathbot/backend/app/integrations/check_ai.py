"""STEP 0 전용 유료 연결 검사. 서버 기동이나 pytest에서는 호출하지 않는다."""
from typing import Literal

from app.integrations.ai import AiError, AiGateway
from app.models.contracts import Contract, TaskKind


class ProbeResult(Contract):
    kind: TaskKind | Literal["unknown"]


def main() -> int:
    gateway = AiGateway(
        instructions=(
            "입력 문장의 업무 종류 하나만 분류하세요. 규정이나 신청 항목 질문은 policy_search, "
            "신청서 작성은 report_create, 수신 검색은 mail_search, 발송은 mail_send, "
            "나머지는 unknown입니다. 업무를 실행하지 마세요."
        ),
        output_type=ProbeResult,
    )
    try:
        result = gateway.generate({"text": "연차 신청 항목을 알려줘"}, retry=False)
    except AiError as exc:
        print(f"FAIL {exc.code} attempts={exc.attempts}")
        return 1
    if result["kind"] != "policy_search":
        print("FAIL AI_UNEXPECTED_CLASSIFICATION attempts=1")
        return 1
    print("PASS Responses API structured output: policy_search attempts=1")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
