"""Workflow planner interface for generating and replanning autonomous task plans."""

from abc import ABC, abstractmethod
from typing import Any

from app.agent.schemas import AgentPlan, PlannedStep


class WorkflowPlanner(ABC):
    """Abstract planner interface for generating and adapting AgentPlans."""

    @abstractmethod
    async def generate_plan(
        self,
        *,
        goal: str,
        document_id: int | None,
        allowlisted_tools: list[str],
    ) -> AgentPlan:
        """Generate an initial structured AgentPlan."""

    @abstractmethod
    async def replan(
        self,
        *,
        goal: str,
        failed_tool: str,
        error_message: str,
        completed_tools: list[str],
        remaining_steps: list[PlannedStep],
    ) -> AgentPlan:
        """Adapt the remaining plan after a recoverable failure."""


class DeterministicAutopilotPlanner(WorkflowPlanner):
    """Structured planner producing the canonical 12-step Autopilot workflow plan."""

    async def generate_plan(
        self,
        *,
        goal: str,
        document_id: int | None,
        allowlisted_tools: list[str],
    ) -> AgentPlan:
        doc_ref = document_id or 1
        steps = [
            PlannedStep(
                step_number=1,
                tool_name="extract_recruitment_details",
                arguments={"document_id": doc_ref},
                justification="Load structured extraction from ingested recruitment document.",
            ),
            PlannedStep(
                step_number=2,
                tool_name="validate_recruitment_details",
                arguments={"document_id": doc_ref},
                justification="Validate extracted criteria and persist RecruitmentDrive.",
            ),
            PlannedStep(
                step_number=3,
                tool_name="search_student_database",
                arguments={},
                justification="Query synthetic student records for candidate pool.",
            ),
            PlannedStep(
                step_number=4,
                tool_name="evaluate_student_eligibility",
                arguments={"drive_id": 0},
                justification="Apply deterministic eligibility rules to candidate students.",
            ),
            PlannedStep(
                step_number=5,
                tool_name="generate_notification_drafts",
                arguments={"drive_id": 0},
                justification="Draft personalized notifications for eligible students.",
            ),
            PlannedStep(
                step_number=6,
                tool_name="request_human_approval",
                arguments={
                    "drive_id": 0,
                    "action_type": "send_recruitment_emails",
                    "summary": f"Approve outbound recruitment notifications for goal: {goal[:120]}",
                },
                justification="Require placement officer approval before outbound emails.",
            ),
            PlannedStep(
                step_number=7,
                tool_name="send_approved_email",
                arguments={"drive_id": 0},
                justification="Dispatch emails to approved test recipients after officer approval.",
            ),
            PlannedStep(
                step_number=8,
                tool_name="update_google_sheet",
                arguments={"drive_id": 0},
                justification="Record recruitment drive status in Google Sheets tracker.",
            ),
            PlannedStep(
                step_number=9,
                tool_name="create_calendar_event",
                arguments={"drive_id": 0},
                justification="Create recruitment drive calendar event.",
            ),
            PlannedStep(
                step_number=10,
                tool_name="schedule_deadline_reminder",
                arguments={"drive_id": 0},
                justification="Register persistent background deadline monitor job.",
            ),
            PlannedStep(
                step_number=11,
                tool_name="verify_execution",
                arguments={"drive_id": 0},
                justification="Verify all required workflow artifacts before completion.",
            ),
            PlannedStep(
                step_number=12,
                tool_name="generate_execution_report",
                arguments={"drive_id": 0},
                justification="Produce auditable execution report from persisted records.",
            ),
        ]
        return AgentPlan(goal_summary=goal, steps=steps)

    async def replan(
        self,
        *,
        goal: str,
        failed_tool: str,
        error_message: str,
        completed_tools: list[str],
        remaining_steps: list[PlannedStep],
    ) -> AgentPlan:
        """Preserve remaining steps with updated justification acknowledging recovery."""
        updated = []
        for step in remaining_steps:
            justification = step.justification
            if step.tool_name == failed_tool:
                justification = f"Retrying {failed_tool} after recoverable failure: {error_message[:120]}"
            updated.append(
                PlannedStep(
                    step_number=step.step_number,
                    tool_name=step.tool_name,
                    arguments=dict(step.arguments),
                    justification=justification,
                )
            )
        return AgentPlan(goal_summary=goal, steps=updated)
