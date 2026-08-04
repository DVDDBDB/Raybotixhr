"""HR Consultancy Platform - main FastAPI app."""
import os
import logging
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, APIRouter
from starlette.middleware.cors import CORSMiddleware

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / ".env")

from database import client, db  # noqa: E402
from routers import (
    auth_router, companies, candidates, onboarding, policies, training,
    offboarding, payroll, dashboard, analytics, admin, templates, ai,
    jobs, ai_extra, calendar_router, files, transfers, loans,
)  # noqa: E402
from seed import seed  # noqa: E402
from storage_service import init_storage  # noqa: E402

app = FastAPI(title="HR Consultancy Platform")
api_router = APIRouter(prefix="/api")


@api_router.get("/")
async def root():
    return {"app": "HR Consultancy Platform", "status": "ok"}


@api_router.get("/health")
async def health():
    try:
        await db.command("ping")
        db_ok = True
    except Exception:
        db_ok = False
    return {"ok": True, "db": db_ok}


# Mount routers
api_router.include_router(auth_router.router)
api_router.include_router(admin.router)
api_router.include_router(companies.router)
api_router.include_router(candidates.router)
api_router.include_router(onboarding.router)
api_router.include_router(policies.router)
api_router.include_router(training.router)
api_router.include_router(offboarding.router)
api_router.include_router(payroll.router)
api_router.include_router(dashboard.router)
api_router.include_router(analytics.router)
api_router.include_router(templates.router)
api_router.include_router(ai.router)
api_router.include_router(ai.email_router)
api_router.include_router(ai_extra.router)
api_router.include_router(jobs.router)
api_router.include_router(calendar_router.router)
api_router.include_router(files.router)
api_router.include_router(transfers.router)
api_router.include_router(loans.router)

app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get("CORS_ORIGINS", "*").split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


@app.on_event("startup")
async def on_startup():
    logger.info("Seeding baseline data (admin user + templates + checklists)")
    try:
        await seed()
    except Exception as e:
        logger.exception("Seed failed: %s", e)
    try:
        init_storage()
    except Exception as e:
        logger.exception("Storage init failed (uploads disabled until fixed): %s", e)


@app.on_event("shutdown")
async def on_shutdown():
    client.close()
