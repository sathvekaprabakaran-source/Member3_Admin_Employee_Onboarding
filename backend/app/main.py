from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi.errors import RateLimitExceeded

from app.api import (
    audit,
    auth,
    candidates,
    dashboard,
    departments,
    documents,
    employees,
    integrations,
    notifications,
    offers,
    onboarding,
    reports,
    users,
)
from app.core.config import settings
from app.core.rate_limit import limiter
from app.database import Base, SessionLocal, engine
from app.services.seed_service import seed_database


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Ensure schema exists and seed baseline/demo data when configured
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_database(db)
    finally:
        db.close()
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.APP_NAME,
        description=(
            "Enterprise Admin Dashboard, Candidate Administration, Smart Document Verification, "
            "Automated Offer Letter Generation, Employee Management, and Onboarding System. "
            "Independently runnable and integration-ready for Member 1 and Member 2."
        ),
        version="1.0.0",
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    app.state.limiter = limiter

    @app.exception_handler(RateLimitExceeded)
    async def rate_limit_handler(request: Request, exc: RateLimitExceeded):
        return JSONResponse(status_code=429, content={"detail": "Rate limit exceeded. Please try again shortly."})

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/", tags=["Health"])
    def root():
        return {
            "service": settings.APP_NAME,
            "module": "member3",
            "status": "running",
            "docs": "/docs",
            "api_prefix": settings.API_V1_PREFIX,
        }

    @app.get("/health", tags=["Health"])
    def health():
        return {"status": "ok", "environment": settings.APP_ENV}

    prefix = settings.API_V1_PREFIX
    app.include_router(auth.router, prefix=prefix)
    app.include_router(users.router, prefix=prefix)
    app.include_router(dashboard.router, prefix=prefix)
    app.include_router(candidates.router, prefix=prefix)
    app.include_router(integrations.router, prefix=prefix)
    app.include_router(departments.router, prefix=prefix)
    app.include_router(employees.router, prefix=prefix)
    app.include_router(onboarding.router, prefix=prefix)
    app.include_router(documents.router, prefix=prefix)
    app.include_router(offers.router, prefix=prefix)
    app.include_router(notifications.router, prefix=prefix)
    app.include_router(reports.router, prefix=prefix)
    app.include_router(audit.router, prefix=prefix)

    return app


app = create_app()
