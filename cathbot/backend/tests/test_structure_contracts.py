"""시연 자료와 발송 결과 계약만 검사한다. FastAPI와 Gmail 호출은 없다."""
import json
from pathlib import Path
from typing import get_type_hints
import unittest

from pydantic import ValidationError

from app.integrations.gmail import GmailGateway
from app.models.contracts import ReconciliationResult, SendResult, TemplateSpec
from app.services.mail_delivery import MailDeliveryService


DATA = Path(__file__).resolve().parents[1] / "data"


class StructureContracts(unittest.TestCase):
    def test_sample_clauses_match_required_fields(self):
        policy = json.loads((DATA / "policies/annual-leave.demo.json").read_text(encoding="utf-8"))
        template = TemplateSpec.model_validate_json(
            (DATA / "templates/annual-leave.json").read_text(encoding="utf-8")
        )
        self.assertIs(policy["is_sample"], True)
        self.assertEqual(policy["doc_id"], "DEMO-LEAVE")
        self.assertEqual(policy["version"], "demo-v1")
        clauses = policy["clauses"]
        self.assertEqual([item["clause_id"] for item in clauses], ["제1조", "제2조", "제3조"])
        for item in clauses:
            self.assertTrue(item["heading"].strip() and item["text"].strip())
        labels = [field.label for field in template.fields if field.required]
        self.assertEqual(len(labels), 6)
        for label in labels:
            self.assertIn(label, clauses[0]["text"])

    def test_delivery_and_lookup_have_separate_return_types(self):
        for boundary in (GmailGateway, MailDeliveryService):
            self.assertIs(get_type_hints(boundary.send)["return"], SendResult)
            self.assertIs(get_type_hints(boundary.reconcile)["return"], ReconciliationResult)

    def test_delivery_and_lookup_statuses_cannot_be_interchanged(self):
        checked = "2026-12-13T10:00:00+09:00"
        SendResult(status="unknown", send_key="demo")
        for status in ("sent", "not_sent", "unresolved"):
            ReconciliationResult(status=status, checked_at=checked)
        with self.assertRaises(ValidationError):
            ReconciliationResult(status="unknown", checked_at=checked)
        with self.assertRaises(ValidationError):
            SendResult(status="unresolved", send_key="demo")
        with self.assertRaises(ValidationError):
            ReconciliationResult(status="unresolved")
