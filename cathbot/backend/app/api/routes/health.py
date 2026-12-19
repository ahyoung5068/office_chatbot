from fastapi import APIRouter
from app.api.schemas.results import Health
from app.services.workflow import workflow_service

router = APIRouter()


@router.get("/health", tags=["health"], response_model=Health)
def health():
    # 상태 점검은 외부 인증을 시도하지 않는다. 실제 연결은 /api/mail/connection에서 검사한다.
    return Health(status="ok", stage="api", business_features_ready=False, local_services_ready=True,
                  ai_connected=any(agent.ai_connected for agent in (
                      workflow_service.orchestrator, workflow_service.policy, workflow_service.report,
                      workflow_service.mail_search, workflow_service.mail)),
                  gmail_connected=False)
