import json
import logging
import time
import uuid

from fastapi import FastAPI, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from sqlalchemy.exc import OperationalError
from sqlalchemy.exc import TimeoutError as SQLAlchemyTimeoutError

from app.api.auth import router as auth_router
from app.api.plans import router as plans_router
from app.core.config import settings

app = FastAPI(title="Meal Planner API", version="0.3.0")
if settings.app_env in {"staging", "production"} and not settings.user_api_keys:
    raise RuntimeError("USER_API_KEYS must be configured for staging and production")

logging.basicConfig(level=logging.INFO, format="%(message)s")
logger = logging.getLogger("meal_planner.requests")
REQUESTS = Counter(
    "meal_planner_http_requests_total", "HTTP requests", ["method", "path", "status"]
)
LATENCY = Histogram("meal_planner_http_request_seconds", "HTTP request duration", ["path"])


@app.middleware("http")
async def observe_request(request: Request, call_next):
    started = time.monotonic()
    request_id = str(uuid.uuid4())
    status = 500
    try:
        response = await call_next(request)
        status = response.status_code
        response.headers.setdefault("X-Request-ID", request_id)
        return response
    finally:
        # Use the route template, never the raw URL (unbounded label cardinality).
        route = request.scope.get("route")
        path = getattr(route, "path", "unmatched")
        duration = time.monotonic() - started
        REQUESTS.labels(request.method, path, str(status)).inc()
        LATENCY.labels(path).observe(duration)
        logger.info(
            json.dumps(
                {
                    "event": "http_request",
                    "request_id": request_id,
                    "method": request.method,
                    "path": path,
                    "status": status,
                    "duration_seconds": round(duration, 4),
                }
            )
        )


app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.cors_origins),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(plans_router)
app.include_router(auth_router)


def error_response(status_code: int, message: str, details: object | None = None) -> JSONResponse:
    error_names = {
        400: "invalid_json",
        401: "unauthorized",
        409: "conflict",
        404: "not_found",
        422: "validation_error",
        429: "rate_limited",
        502: "provider_error",
        503: "service_unavailable",
        504: "timeout",
    }
    request_id = str(uuid.uuid4())
    return JSONResponse(
        status_code=status_code,
        headers={"X-Request-ID": request_id},
        content={
            "error": error_names.get(status_code, "internal_error"),
            "message": message,
            "request_id": request_id,
            "details": jsonable_encoder(details) if details is not None else {},
        },
    )


@app.exception_handler(HTTPException)
async def handle_http_error(request: Request, exc: HTTPException) -> JSONResponse:
    return error_response(exc.status_code, str(exc.detail))


@app.exception_handler(RequestValidationError)
async def handle_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    details = [{"type": error["type"], "loc": error["loc"]} for error in exc.errors()]
    return error_response(422, "Request validation failed", details)


@app.exception_handler(OperationalError)
@app.exception_handler(SQLAlchemyTimeoutError)
async def handle_database_error(
    request: Request, exc: OperationalError | SQLAlchemyTimeoutError
) -> JSONResponse:
    logger.error("database_unavailable path=%s error_type=%s", request.url.path, type(exc).__name__)
    return error_response(503, "Database temporarily unavailable")


@app.get("/")
def root() -> dict[str, str]:
    return {"message": "Meal Planner API is running"}


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/metrics", include_in_schema=False)
def metrics() -> Response:
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
