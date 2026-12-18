import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.config import settings
from app.exceptions import AppError
from app.logging_config import configure_logging
from app.routers import auth, chat, ws

configure_logging()
logger = logging.getLogger("app")

app = FastAPI(title=settings.app_name, version=settings.app_version)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(AppError)
async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
    logger.warning(f"{request.method} {request.url.path} -> {exc.status_code}: {exc.message}")
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.message, "code": exc.code},
    )


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    errors = [
        {"loc": list(error["loc"]), "msg": error["msg"], "type": error["type"]}
        for error in exc.errors()
    ]
    logger.warning(f"{request.method} {request.url.path} -> 422: ошибка валидации")
    return JSONResponse(
        status_code=422,
        content={"detail": errors, "code": "validation_error"},
    )


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    detail = exc.detail if isinstance(exc.detail, str) else "Ошибка запроса"
    logger.warning(f"{request.method} {request.url.path} -> {exc.status_code}: {detail}")
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": detail, "code": "http_error"},
        headers=exc.headers,
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception(f"Ошибка {request.method} {request.url.path}")
    return JSONResponse(
        status_code=500,
        content={"detail": "Внутренняя ошибка сервера", "code": "internal_error"},
    )


app.include_router(auth.router)
app.include_router(chat.router)
app.include_router(ws.router)


@app.get("/health")
async def health() -> dict[str, str]:
    logger.info("Проверка здоровья")
    return {"status": "ok"}
