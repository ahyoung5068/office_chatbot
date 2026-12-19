"""STEP 4 화면 시연 및 테스트 전용. 별도 프로세스에서 create_app 팩토리로 실행한다."""
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock

from app.agents.mail import MailAgent
from app.api.schemas.mail import MailConnection
from app.core.config import settings
from app.integrations.demo_inbox import DemoInbox
from app.main import app
from app.models.contracts import ReconciliationResult, SendResult
from app.services.workflow import WorkflowService, workflow_service


class DemoOutbox(DemoInbox):
    account = "outbox@example.invalid"

    def __init__(self):
        super().__init__()
        self.calls = []
        self.receipts = {}
        self.visible = True

    def connection(self):
        return MailConnection(account_ref=self.account, connected=True,
                              status="connected", capabilities=["read", "send"])

    def send(self, draft, send_key, files):
        self.calls.append((draft, files))
        mid = f"demo-{len(self.calls)}"
        self.receipts[send_key] = mid
        if "[응답유실]" in draft.subject:
            raise TimeoutError()
        return SendResult(status="sent", send_key=send_key, provider_message_id=mid)

    def reconcile(self, send_key):
        mid = self.receipts.get(send_key) if self.visible else None
        return ReconciliationResult(status="sent" if mid else "unresolved",
                                    provider_message_id=mid, checked_at=datetime.now(timezone.utc))


def demo_service(root):
    config = replace(settings, ai_provider="disabled", gmail_enabled=False,
                     gmail_account=DemoOutbox.account, contact_email="contact@example.invalid",
                     runtime_dir=root / "state", reports_dir=root / "files")
    service = WorkflowService(config, gateway=DemoOutbox())
    service.mail = MailAgent(replace(config, ai_provider="openai"))
    service.mail.gateway.generate = Mock(return_value={
        "subject": "회의 일정 문의",
        "body_text": "안녕하세요. 회의 가능한 날짜와 시간을 알려주시면 감사하겠습니다."})
    return service


def create_app():
    # FastAPI 라우터가 공유하는 서비스에 이 시연 프로세스 전용 의존성을 설정한다.
    app.state.demo_dir = TemporaryDirectory()
    service = demo_service(Path(app.state.demo_dir.name))

    def example(payload, *, retry):
        if "leave" in payload:
            return {"subject": "연차 신청", "body_text": "첨부한 연차신청서를 확인해 주세요."}
        return meeting

    meeting = service.mail.gateway.generate.return_value
    service.mail.gateway.generate.side_effect = example
    workflow_service.__dict__ = service.__dict__
    return app


def create_planner_app():
    """STEP 5 전용. 고정 시연 입력으로 계획 후보만 대체한다."""
    from app.agents.orchestrator import Orchestrator, plan

    demo = create_app()
    planner = Orchestrator(replace(workflow_service.config, ai_provider="openai"))

    def propose(payload, *, retry):
        steps = plan(payload["text"], payload["template_id"])
        tasks = [{"kind": s.kind, "depends_on": s.depends_on} for s in steps]
        if "[순서오류]" in payload["text"]:
            tasks.reverse()
        return {"tasks": tasks, "needs_clarification": not tasks}

    planner.gateway.generate = propose
    workflow_service.orchestrator = planner
    return demo
