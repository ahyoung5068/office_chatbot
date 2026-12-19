"""전용 수업 서버. 기존 업무 앱의 발송·저장 라우터는 등록하지 않는다."""
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.agents.calendar import CalendarAgent, Day
from app.api.schemas.requests import Text
from app.models.contracts import Contract
from app.services.leave_graph import build_leave_graph


class Query(Contract):
    text: Annotated[Text, Field(max_length=500)]


class Result(Contract):
    status: Literal["waiting_input", "succeeded"]
    team: str
    applicant: str | None
    members: list[str]
    clauses: list[str]
    days: list[Day]
    question: str | None
    steps: list[str]


def create_app(calendar=None):
    calendar = calendar or CalendarAgent()
    graph = build_leave_graph(calendar)
    team = calendar.team
    app = FastAPI(title="수업용 팀 연차 조회", docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"])

    @app.exception_handler(RequestValidationError)
    async def invalid(request: Request, exc):
        return JSONResponse({"message": "가상 팀원과 조회 기간만 입력해 주세요."}, status_code=422)

    @app.get("/")
    def index():
        return FileResponse(Path(__file__).resolve().parents[1] / "frontend/step8.html")

    @app.post("/api/team-leave", response_model=Result)
    def check(payload: Query):
        try:
            state = graph.invoke({"text": payload.text}, config={"recursion_limit": 8})
        except (OSError, ValueError, KeyError):
            return JSONResponse({"message": "시연 규정 또는 일정 자료를 확인해 주세요."}, status_code=503)
        return Result(
            status="waiting_input" if state.get("question") else "succeeded",
            team=team.team, members=[m.name for m in team.members],
            applicant=next((m.name for m in team.members if m.id == state.get("applicant_id")), None),
            steps=state["steps"], question=state.get("question"),
            days=state.get("days", []), clauses=state.get("clauses", []),
        )

    return app
