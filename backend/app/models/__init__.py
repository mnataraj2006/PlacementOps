"""ORM models package. All 15 models are exported here for Alembic autogenerate."""

from app.db.base import Base
from app.models.agent import (
    AgentMemory,
    AgentRun,
    AgentTask,
    ApprovalRequest,
    Notification,
    ScheduledJob,
    ToolExecutionLog,
)
from app.models.ingestion import IngestedDocument
from app.models.recruitment import (
    Company,
    EligibilityResult,
    RecruitmentDrive,
    Registration,
)
from app.models.student import Student, StudentSkill
from app.models.user import AuditLog, User

__all__ = [
    "Base",
    "User",
    "AuditLog",
    "Student",
    "StudentSkill",
    "Company",
    "RecruitmentDrive",
    "EligibilityResult",
    "Registration",
    "AgentRun",
    "AgentTask",
    "ApprovalRequest",
    "Notification",
    "ScheduledJob",
    "ToolExecutionLog",
    "AgentMemory",
    "IngestedDocument",
]
