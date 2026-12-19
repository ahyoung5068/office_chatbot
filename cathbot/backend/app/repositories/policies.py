"""시연 자료의 문서와 조항을 식별하고 원문을 검증한다."""
import json
from pathlib import Path

from app.models.contracts import Evidence


class PolicyRepository:
    def __init__(self, directory: Path):
        self.source = directory / "annual-leave.demo.json"

    def read(self) -> dict[str, Evidence]:
        doc = json.loads(self.source.read_text(encoding="utf-8"))
        if doc["is_sample"] is not True or not doc["clauses"]:
            raise ValueError("Invalid sample policy")
        result = {}
        for item in doc["clauses"]:
            key = item["clause_id"]
            if not key.strip() or key in result or not item["text"].strip() or not item["heading"].strip():
                raise ValueError("Invalid sample clause")
            result[key] = Evidence(doc_id=doc["doc_id"], title=doc["title"], version=doc["version"],
                                   clause_id=key, text=item["text"],
                                   source_ref=f"{doc['doc_id']}#{key}", is_sample=True)
        return result
