"""실행: cathbot/backend에서 python -m uvicorn app.main:app --reload."""
import asyncio
from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.routes import artifacts, health, mail, requests, templates
from app.core.config import settings
from app.core.errors import AppError, ProviderError
from app.integrations.ai import AiError
from app.services.workflow import workflow_service
from app.api.schemas.results import ErrorResponse
from app.core.security import public_validation_fields

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app):
    job = asyncio.create_task(workflow_service.retention.run())
    try:
        yield
    finally:
        job.cancel()
        await asyncio.gather(job, return_exceptions=True)


app = FastAPI(
    lifespan=lifespan,
    title="오피스챗봇",
    description="시연 규정·연차신청서·메일 API. Gmail은 별도 인증 후 최종 확인 시에만 발송합니다.",
)

for router in (health.router, templates.router, requests.router, mail.router, artifacts.router):
    app.include_router(router, prefix="/api", responses={
        code: {"model": ErrorResponse} for code in (404, 409, 422, 500, 502, 503)
    })


@app.middleware("http")
async def safe_response(request: Request, call_next):
    try:
        response = await call_next(request)
    except Exception as exc:
        logger.error("요청 처리 실패 (%s)", type(exc).__name__)
        response = JSONResponse(status_code=500, content={"error": {
            "code": "INTERNAL_ERROR", "message": "서버에서 작업을 완료하지 못했습니다."}})
    response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(ProviderError)
@app.exception_handler(TimeoutError)
@app.exception_handler(ConnectionError)
async def provider_error(request: Request, exc: Exception):
    if isinstance(exc, AiError) and exc.code == "AI_HTTP_401":
        return JSONResponse(status_code=502, content={"error": {
            "code": "AI_AUTH_FAILED",
            "message": "OpenAI 인증에 실패했습니다. AI_API_KEY 설정을 확인하고 서버를 다시 시작해 주세요."}})
    return JSONResponse(status_code=502, content={"error": {
        "code": "PROVIDER_ERROR", "message": "외부 서비스 응답을 확인할 수 없습니다. 현재 요청 상태를 확인해 주세요."}})



@app.exception_handler(AppError)
async def app_error_handler(request: Request, exc: AppError):
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": {"code": exc.code, "message": exc.message}},
    )


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=422,
        content={"error": {
            "code": "INVALID_REQUEST",
            "message": "입력 형식을 확인해 주세요.",
            "fields": public_validation_fields(exc.errors()),
        }},
    )


@app.exception_handler(StarletteHTTPException)
async def http_error_handler(request: Request, exc: StarletteHTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": {"code": "HTTP_ERROR", "message": "요청한 경로와 방식을 확인해 주세요."}},
        headers=exc.headers,
    )


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(settings.frontend_dir / "index.html")


app.mount("/assets", StaticFiles(directory=settings.frontend_dir / "src"), name="assets")
