from fastapi import APIRouter
from app.api.schemas.requests import CreateRequest, RespondRequest
from app.api.schemas.results import StateView
from app.services.workflow import workflow_service

router = APIRouter()


@router.post("/requests", tags=["requests"], response_model=StateView)
def create_request(payload: CreateRequest):
    return workflow_service.submit(payload)


@router.get("/requests/{request_id}", tags=["requests"], response_model=StateView)
def read_request(request_id: str, review: bool = False):
    return workflow_service.read(request_id, review=review)


@router.post("/requests/{request_id}/responses", tags=["requests"], response_model=StateView)
def respond_request(request_id: str, payload: RespondRequest):
    return workflow_service.respond(request_id, payload)
