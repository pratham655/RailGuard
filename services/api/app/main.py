from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.router import api_v1_router
from app.core.config import settings, validate_production_settings
from app.core.database import db_manager


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Validate production-only security and provider boundaries before opening resources.
    validate_production_settings()
    await db_manager.connect()
    try:
        yield
    finally:
        await db_manager.disconnect()


app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description=(
        "Production-grade, AI-powered railway journey intelligence and "
        "passenger assistance backend service."
    ),
    openapi_url=f"{settings.API_V1_PREFIX}/openapi.json",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# CORS Configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Cookie-authenticated browser requests need an explicit same-origin allowlist
# check for state-changing methods. Bearer-token clients (web/mobile) are not
# dependent on ambient cookies and remain unaffected.
@app.middleware("http")
async def enforce_cookie_csrf_origin(request: Request, call_next):
    if request.method.upper() not in {"GET", "HEAD", "OPTIONS", "TRACE"}:
        has_auth_cookie = (
            "railguard_access_token" in request.cookies
            or "railguard_refresh_token" in request.cookies
        )
        if has_auth_cookie:
            origin = (request.headers.get("origin") or "").strip()
            allowed_origins = {item.strip().rstrip("/") for item in settings.ALLOWED_ORIGINS}
            if not origin or origin.rstrip("/") not in allowed_origins:
                return JSONResponse(
                    status_code=status.HTTP_403_FORBIDDEN,
                    content={"detail": "Untrusted origin for cookie-authenticated request."},
                )
    return await call_next(request)


@app.get("/health", tags=["Root"], status_code=status.HTTP_200_OK)
async def root_health():
    return JSONResponse(
        content={
            "status": "healthy",
            "service": "RailGuard API",
            "version": settings.VERSION,
        }
    )


app.include_router(api_v1_router, prefix=settings.API_V1_PREFIX)
