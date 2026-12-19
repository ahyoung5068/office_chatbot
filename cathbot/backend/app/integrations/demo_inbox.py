"""STEP 3-1 전용 읽기 전용 수신함. 날짜는 서버 시작 시 한국 시간 기준이다."""
from datetime import datetime, timedelta

from app.api.schemas.mail import MailConnection, MessageBody
from app.core.errors import missing
from app.integrations.gmail import KST
from app.models.contracts import MailItem, MailSearchFilter


class DemoInbox:
    account = "demo-inbox@example.invalid"

    def __init__(self, now=None):
        now = now or datetime.now(KST)
        monday = (now - timedelta(days=now.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
        hong = "홍길동 <hong@example.invalid>"
        kim = "김하늘 <kim@example.invalid>"
        self.entries = {}
        self._add(monday - timedelta(days=7), hong, "연차 신청 안내", "신청서에 사용 기간과 사유를 적어 주세요.")
        self._add(monday - timedelta(minutes=1), hong, "인수인계 확인", "연차 전까지 인수인계 자료를 공유해 주세요.")
        self._add(monday - timedelta(days=4), hong, "자료 검토", "회의 자료의 숫자를 확인해 주세요.")
        self._add(monday - timedelta(days=3), kim, "연차 일정", "다음 달 일정을 알려 주세요.")
        self._add(now, kim, "[연차시연-01] 연차 접수", "시연용 신청서를 확인했습니다.")
        for n, topic in enumerate(("예산", "기획", "교육", "보안", "채용", "정산", "영업", "개발", "디자인", "운영")):
            self._add(now - timedelta(minutes=n+1), kim, f"{topic} 회의", f"{topic} 회의 자료를 검토해 주세요.")

    def _add(self, when, sender, subject, body):
        mid = f"demo-{when.date().isoformat()}-{len(self.entries)}"
        item = MailItem.model_validate({"message_id": mid, "from": sender, "to": [self.account],
                                        "subject": subject, "received_at": when, "snippet": body[:12]})
        self.entries[mid] = (item, body)

    def connection(self):
        return MailConnection(account_ref=self.account, connected=False, status="not_configured", capabilities=[])

    def search(self, criteria: MailSearchFilter):
        result = []
        for item, body in self.entries.values():
            day = item.received_at.date()
            if (criteria.date_from and day < criteria.date_from) or (criteria.date_to and day > criteria.date_to):
                continue
            name, address = item.sender.rstrip(">").split(" <")
            if criteria.sender and criteria.sender.casefold() not in (name.casefold(), address.casefold()):
                continue
            if criteria.keyword and criteria.keyword.casefold() not in (item.subject + "\n" + body).casefold():
                continue
            result.append(item)
        result.sort(key=lambda item: item.received_at, reverse=True)
        return result[:criteria.limit], len(result) > criteria.limit

    def get_message(self, message_id):
        if message_id not in self.entries:
            raise missing()
        return MessageBody(message_id=message_id, body_text=self.entries[message_id][1])
