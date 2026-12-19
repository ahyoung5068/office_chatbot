"""단일 쓰기와 경로·내용 검증을 거치는 HTML 보고서."""
from hashlib import sha256
from html import escape
from pathlib import Path
import re
from uuid import uuid4

from app.agents.report import LABELS
from app.core.errors import AppError, conflict, missing
from app.models.contracts import ArtifactRef, RequestState


class ReportService:
    def __init__(self, root: Path):
        self.root = root.resolve()

    def path(self, ref: ArtifactRef):
        expected = f"annual_leave_{ref.request_id}_v{ref.version}.html"
        path = self.root / expected
        if (not re.fullmatch("[a-f0-9]{32}", ref.request_id) or ref.filename != expected
                or ref.relative_path != expected or path.is_symlink() or path.resolve().parent != self.root):
            raise missing()
        return path

    def read(self, ref: ArtifactRef) -> bytes:
        try:
            data = self.path(ref).read_bytes()
        except FileNotFoundError:
            raise missing() from None
        if sha256(data).hexdigest() != ref.content_fingerprint:
            raise AppError("ARTIFACT_CHANGED", "저장된 신청서 내용이 변경됐습니다. 다시 작성해 주세요.", 409)
        return data

    def render_and_save(self, state: RequestState) -> ArtifactRef:
        rows = "".join(f"<tr><th>{label}</th><td>{escape(str(getattr(state.fields, key)))}</td></tr>"
                       for key, label in LABELS.items())
        sources = " · ".join(escape(f"{e.title} {e.clause_id}") for e in state.evidence)
        content = f"""<!doctype html><html lang="ko"><meta charset="utf-8">
<title>연차신청서</title><style>body{{font:16px/1.6 sans-serif;margin:4rem auto;max-width:44rem;color:#172a46}}
table{{border-collapse:collapse;width:100%}}th,td{{padding:1rem;border:1px solid #ccd6e4;overflow-wrap:anywhere}}
th{{background:#edf2fa;width:28%}}</style><h1>연차신청서</h1><p>수업 시연용</p>
<table>{rows}</table><p>{sources}</p></html>""".encode("utf-8")
        version = len(state.artifacts) + 1
        name = f"annual_leave_{state.request_id}_v{version}.html"
        ref = ArtifactRef(artifact_id=uuid4().hex, request_id=state.request_id, version=version,
                          filename=name, relative_path=name, content_fingerprint=sha256(content).hexdigest(),
                          size_bytes=len(content))
        self.root.mkdir(parents=True, exist_ok=True)
        path = self.path(ref)
        try:
            target = path.open("xb")
        except FileExistsError:
            raise conflict() from None
        try:
            with target:
                target.write(content)
        except OSError:
            path.unlink(missing_ok=True)
            raise
        return ref
