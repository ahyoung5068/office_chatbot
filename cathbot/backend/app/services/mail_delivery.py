from hashlib import sha256

from app.agents.mail import fingerprint
from app.core.errors import AppError, ProviderError, conflict
from app.models.contracts import Approval, MailDraft, ReconciliationResult, SendResult


def delivery_key(draft):
    return sha256(f"{draft.request_id}:{draft.draft_id}:{draft.version}".encode()).hexdigest()


class MailDeliveryService:
    def __init__(self, gateway, reports, config):
        self.gateway = gateway
        self.reports = reports
        self.config = config

    def prepare(self, draft: MailDraft, approval: Approval):
        if (not approval.confirmed or not approval.confirmed_at or draft.draft_id != approval.draft_id
                or draft.version != approval.draft_version or draft.to != [self.config.contact_email]
                or draft.account_ref != self.config.gmail_account
                or draft.content_fingerprint != approval.content_fingerprint
                or fingerprint(draft) != draft.content_fingerprint):
            raise conflict()
        files = []
        for ref in draft.attachment_refs:
            if ref.request_id != draft.request_id:
                raise conflict()
            files.append((ref.filename, self.reports.read(ref)))
        connection = self.gateway.connection()
        if (not connection.connected or "send" not in connection.capabilities
                or connection.account_ref != draft.account_ref):
            raise AppError("GMAIL_UNAVAILABLE", "Gmail 인증 또는 발송 권한을 확인해 주세요.", 503)
        return files

    def send(self, draft: MailDraft, send_key: str, files) -> SendResult:
        if send_key != delivery_key(draft):
            raise conflict()
        result = self.gateway.send(draft, send_key, files)
        if (not isinstance(result, SendResult) or result.send_key != send_key
                or (result.status == "sent" and not result.provider_message_id)):
            raise ProviderError()
        return result

    def reconcile(
        self, send_key: str, draft_id: str, send_record: SendResult
    ) -> ReconciliationResult:
        if not draft_id or send_record.send_key != send_key or send_record.status != "unknown":
            raise conflict()
        return self.gateway.reconcile(send_key)
