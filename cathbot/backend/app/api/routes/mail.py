from fastapi import APIRouter, Request
from app.api.schemas.mail import CalendarConnection, CalendarRetry
from app.core.errors import AppError
from app.api.schemas.mail import ConfirmMail, MailConnection, MessageBody
from app.api.schemas.results import StateView
from app.services.workflow import workflow_service

router = APIRouter()


@router.get("/calendar/connection", response_model=CalendarConnection, tags=["calendar"])
def calendar_connection():
    calendar = workflow_service.calendar
    if not calendar:
        return CalendarConnection(enabled=False, connected=False, message="캘린더 사용 안 함")
    try:
        calendar.require()
    except AppError as exc:
        return CalendarConnection(enabled=True, connected=False, message=exc.message)
    return CalendarConnection(enabled=True, connected=True, message="Google 캘린더 연결됨")


@router.post("/calendar/connection", response_model=CalendarConnection, tags=["calendar"])
def connect_calendar(request: Request):
    if (not workflow_service.calendar or request.headers.get("origin") not in
            {"http://127.0.0.1:8000", "http://localhost:8000"}
            or request.headers.get("origin") != "http://" + request.headers.get("host", "")
            or request.headers.get("x-office-connect") != "calendar"):
        raise AppError("LOCAL_SCREEN_REQUIRED", "8000번 업무 화면에서 연결해 주세요.", 403)
    workflow_service.calendar.authorize()
    return calendar_connection()


@router.post("/requests/{request_id}/calendar", response_model=StateView, tags=["calendar"])
def retry_calendar(request_id: str, payload: CalendarRetry):
    return workflow_service.retry_calendar(request_id, payload.expected_revision)


@router.get("/mail/connection", response_model=MailConnection, tags=["mail"])
def mail_connection():
    return workflow_service.gateway.connection()


@router.post("/mail/drafts/{draft_id}/confirmation", response_model=StateView, tags=["mail"])
def confirm_mail(draft_id: str, payload: ConfirmMail):
    return workflow_service.confirm_mail(draft_id, payload)


@router.get("/requests/{request_id}/messages/{message_id}", response_model=MessageBody, tags=["mail"])
def get_message(request_id: str, message_id: str):
    return workflow_service.message(request_id, message_id)
