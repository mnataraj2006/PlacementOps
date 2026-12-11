"""API v1 router aggregation."""

from fastapi import APIRouter

from app.api.v1.agent import router as agent_router
from app.api.v1.approvals import router as approvals_router
from app.api.v1.eligibility import router as eligibility_router
from app.api.v1.health import router as health_router
from app.api.v1.ingestion import router as ingestion_router
from app.api.v1.integrations import router as integrations_router
from app.api.v1.students import router as students_router

api_router = APIRouter()
api_router.include_router(health_router)
api_router.include_router(students_router)
api_router.include_router(ingestion_router)
api_router.include_router(agent_router)
api_router.include_router(eligibility_router)
api_router.include_router(approvals_router)
api_router.include_router(integrations_router)
