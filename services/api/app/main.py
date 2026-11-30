from contextlib import asynccontextmanager
from fastapi import FastAPI, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.router import api_v1_router
from app.core.config import settings
from app.core.database import db_manager


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup tasks: connect to database with resilient timeout
    await db_manager.connect()
    yield
    # Shutdown tasks: disconnect cleanly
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

# Root-level health check for load balancers and orchestrators
@app.get("/health", tags=["Root"], status_code=status.HTTP_200_OK)
async def root_health():
    return JSONResponse(
        content={
            "status": "healthy",
            "service": "RailGuard API",
            "version": settings.VERSION,
        }
    )


# Version 1 API routes
app.include_router(api_v1_router, prefix=settings.API_V1_PREFIX)
