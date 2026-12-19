from fastapi import APIRouter
from fastapi.responses import HTMLResponse
from app.services.workflow import workflow_service

router = APIRouter()


@router.get("/artifacts/{artifact_id}", tags=["artifacts"], response_class=HTMLResponse)
def get_artifact(artifact_id: str):
    ref = workflow_service.store.artifact(artifact_id)
    return HTMLResponse(workflow_service.reports.read(ref), headers={
        "Content-Disposition": f'inline; filename="{ref.filename}"',
        "Content-Security-Policy": "sandbox; default-src 'none'; style-src 'unsafe-inline'",
        "X-Content-Type-Options": "nosniff",
    })
