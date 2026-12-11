"""API v1 router aggregation."""

from fastapi import APIRouter

from app.api.v1.agent import router as agent_router
from app.api.v1.approvals import router as approvals_router
from app.api.v1.auth import router as auth_router
from app.api.v1.eligibility import router as eligibility_router
from app.api.v1.health import router as health_router
from app.api.v1.ingestion import router as ingestion_router
from app.api.v1.integrations import router as integrations_router
from app.api.v1.memory import router as memory_router
from app.api.v1.registrations import router as registrations_router
from app.api.v1.security import router as security_router
from app.api.v1.students import router as students_router
from app.api.v1.worker import router as worker_router

api_router = APIRouter()
api_router.include_router(health_router)
api_router.include_router(auth_router)
api_router.include_router(students_router)
api_router.include_router(ingestion_router)
api_router.include_router(agent_router)
api_router.include_router(eligibility_router)
api_router.include_router(approvals_router)
api_router.include_router(integrations_router)
api_router.include_router(memory_router)
api_router.include_router(registrations_router)
api_router.include_router(worker_router)
api_router.include_router(security_router)
