"""F-07: 템플릿 메타데이터를 읽는 초기 구조의 실제 동작 부분."""
import json
from app.core.config import settings
from app.models.contracts import TemplateSpec


def list_templates() -> list[TemplateSpec]:
    template_path = settings.templates_dir / "annual-leave.json"
    return [TemplateSpec.model_validate(json.loads(template_path.read_text(encoding="utf-8")))]
