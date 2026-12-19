from fastapi import APIRouter
from app.models.contracts import TemplateSpec
from app.services.templates import list_templates

router = APIRouter()


@router.get("/templates", response_model=list[TemplateSpec], tags=["templates"])
def get_templates() -> list[TemplateSpec]:
    return list_templates()
