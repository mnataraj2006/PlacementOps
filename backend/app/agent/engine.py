"""Bounded Plan-Act-Observe-Evaluate autonomous agent engine."""

import asyncio
from datetime import datetime, timezone
import time
from typing import Any
import uuid

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agent.planner import DeterministicAutopilotPlanner, WorkflowPlanner
from app.agent.registry import (
    RecoverableToolError,
    ToolContext,
    ToolDependencyError,
    ToolRegistry,
    UnauthorizedToolError,
)
from app.agent.schemas import AgentPlan, PlannedStep
from app.agent.states import WorkflowState
from app.agent.tools import build_default_tool_registry, compute_approval_payload_hash
from app.models.agent import (
    AgentMemory,
    AgentRun,
    AgentTask,
    ApprovalRequest,
    ToolExecutionLog,
)
from app.models.recruitment import RecruitmentDrive
from app.services.audit_service import record_audit_event


def _sanitize_for_log(payload: dict[str, Any]) -> dict[str, Any]:
    """Strip overly large lists or sensitive keys from logged tool payloads."""
    sanitized: dict[str, Any] = {}
    for k, v in payload.items():
        if any(secret in k.lower() for secret in ("password", "secret", "token", "api_key")):
            sanitized[k] = "***REDACTED***"
        elif isinstance(v, list) and len(v) > 25:
            sanitized[k] = v[:25] + [f"...({len(v) - 25} more)"]
        else:
            sanitized[k] = v
    return sanitized


class AgentEngine:
    """Executes and resumes persistent, bounded autonomous recruitment workflows."""

    def __init__(
        self,
        db: Session,
        registry: ToolRegistry | None = None,
        planner: WorkflowPlanner | None = None,
    ) -> None:
        self.db = db
        self.registry = registry or build_default_tool_registry()
        self.planner = planner or DeterministicAutopilotPlanner()

    async def start_run(
        self,
        *,
        goal: str,
        document_id: int | None = None,
        max_steps: int = 20,
        test_recipients: list[str] | None = None,
        triggered_by_user_id: int | None = None,
    ) -> AgentRun:
        """Create a persistent AgentRun, generate a plan, and execute up to budget/pause."""
        now_utc = datetime.now(timezone.utc)
        run = AgentRun(
            run_uuid=str(uuid.uuid4()),
            triggered_by_user_id=triggered_by_user_id,
            status=WorkflowState.PENDING.value,
            current_step=0,
            total_steps=0,
            input_payload={
                "goal": goal,
                "document_id": document_id,
                "max_steps": max_steps,
                "test_recipients": test_recipients or [],
            },
            started_at=now_utc,
        )
        self.db.add(run)
        self.db.commit()
        self.db.refresh(run)

        # Phase: PLANNING
        run.status = WorkflowState.PLANNING.value
        self.db.commit()

        plan = await self.planner.generate_plan(
            goal=goal,
            document_id=document_id,
            allowlisted_tools=self.registry.allowlist(),
        )
        self._persist_plan(run, plan)
        return await self._execute_loop(run, max_steps=max_steps)

    async def resume_run(self, run_uuid: str) -> AgentRun:
        """Resume an interrupted or paused AgentRun from persisted database state."""
        run = self.db.scalar(select(AgentRun).where(AgentRun.run_uuid == run_uuid))
        if run is None:
            raise ValueError(f"AgentRun '{run_uuid}' not found.")

        if run.status in {
            WorkflowState.COMPLETED.value,
            WorkflowState.CANCELLED.value,
        }:
            return run

        if run.status == WorkflowState.WAITING_FOR_APPROVAL.value:
            latest_approval = self.db.scalar(
                select(ApprovalRequest)
                .where(ApprovalRequest.run_id == run.id)
                .order_by(ApprovalRequest.id.desc())
            )
            if latest_approval is not None and latest_approval.status in {"rejected", "cancelled"}:
                run.status = WorkflowState.CANCELLED.value
                run.error_message = f"Approval request was {latest_approval.status} by placement officer."
                run.completed_at = datetime.now(timezone.utc)
                self.db.commit()
                return run

            if latest_approval is None or latest_approval.status != "approved":
                return run

        max_steps = int((run.input_payload or {}).get("max_steps", 20))
        return await self._execute_loop(run, max_steps=max_steps)

    def _persist_plan(self, run: AgentRun, plan: AgentPlan) -> None:
        """Persist planned steps as AgentTask rows."""
        run.total_steps = len(plan.steps)
        for step in plan.steps:
            self.db.add(
                AgentTask(
                    run_id=run.id,
                    step_number=step.step_number,
                    task_name=step.tool_name,
                    status="pending",
                    attempt_count=0,
                    max_attempts=3,
                    input_data={
                        "arguments": step.arguments,
                        "justification": step.justification,
                    },
                )
            )
        self.db.commit()

    async def _execute_loop(self, run: AgentRun, *, max_steps: int) -> AgentRun:
        """Bounded Plan-Act-Observe-Evaluate execution loop."""
        run.status = WorkflowState.RUNNING.value
        self.db.commit()

        executions_this_loop = 0

        while True:
            tasks = list(
                self.db.scalars(
                    select(AgentTask)
                    .where(AgentTask.run_id == run.id)
                    .order_by(AgentTask.step_number.asc())
                ).all()
            )
            next_task = next(
                (t for t in tasks if t.status in {"pending", "retrying"}),
                None,
            )
            if next_task is None:
                # All tasks finished; verify execution report / completion
                run.status = WorkflowState.COMPLETED.value
                run.completed_at = datetime.now(timezone.utc)
                self.db.commit()
                return run

            if executions_this_loop >= max_steps:
                run.status = WorkflowState.FAILED.value
                run.error_message = f"Maximum step limit ({max_steps}) reached."
                self.db.commit()
                return run

            executions_this_loop += 1
            run.current_step = next_task.step_number
            next_task.status = "running"
            next_task.started_at = datetime.now(timezone.utc)
            self.db.commit()

            tool_name = next_task.task_name
            raw_args = dict((next_task.input_data or {}).get("arguments") or {})
            justification = str(
                (next_task.input_data or {}).get("justification")
                or f"Execute {tool_name} for step {next_task.step_number}"
            )

            # Resolve dynamic drive_id placeholder if drive_id is already persisted on run
            if "drive_id" in raw_args and (not raw_args["drive_id"]) and run.drive_id:
                raw_args["drive_id"] = run.drive_id

            start_ns = time.perf_counter_ns()
            try:
                # 1. Code-enforced allowlist check
                tool_def = self.registry.get(tool_name)

                # 2. Code-enforced workflow dependency check
                completed_tools = {t.task_name for t in tasks if t.status == "completed"}
                missing_deps = [
                    dep for dep in tool_def.required_prior_tools if dep not in completed_tools
                ]
                if missing_deps:
                    raise ToolDependencyError(
                        f"Tool '{tool_name}' missing required prior steps: {missing_deps}"
                    )

                # 3. Code-enforced human approval gate (cannot be bypassed by LLM)
                if tool_def.requires_approval:
                    latest_approval = self.db.scalar(
                        select(ApprovalRequest)
                        .where(ApprovalRequest.run_id == run.id)
                        .order_by(ApprovalRequest.id.desc())
                    )
                    if latest_approval is not None and latest_approval.status == "approved":
                        # Check expiration
                        now_utc = datetime.now(timezone.utc)
                        if latest_approval.expires_at is not None:
                            exp = latest_approval.expires_at
                            if exp.tzinfo is None:
                                exp = exp.replace(tzinfo=timezone.utc)
                            if exp < now_utc:
                                latest_approval.status = "expired"
                                self.db.commit()
                                raise UnauthorizedToolError(
                                    "Approval has expired; a new approval request is required."
                                )

                        # Check payload & requirement version binding
                        drive = (
                            self.db.scalar(
                                select(RecruitmentDrive).where(RecruitmentDrive.id == run.drive_id)
                            )
                            if run.drive_id
                            else None
                        )
                        if drive is not None and latest_approval.payload_hash:
                            current_hash = compute_approval_payload_hash(
                                drive_id=drive.id,
                                requirement_version=drive.requirement_version,
                                recipients=list((run.input_payload or {}).get("test_recipients") or []),
                            )
                            if (
                                latest_approval.payload_hash != current_hash
                                or latest_approval.requirement_version != drive.requirement_version
                            ):
                                latest_approval.status = "invalidated"
                                self.db.commit()
                                raise UnauthorizedToolError(
                                    "Approval invalidated because action payload, recipients, or requirements changed."
                                )
                    elif latest_approval is not None and latest_approval.status in {
                        "pending",
                        "modifications_requested",
                    }:
                        next_task.status = "pending"
                        run.status = WorkflowState.WAITING_FOR_APPROVAL.value
                        self.db.commit()
                        return run
                    else:
                        raise UnauthorizedToolError(
                            f"Tool '{tool_name}' requires an approved ApprovalRequest."
                        )

                # 4. Strict Pydantic argument validation
                validated_input = self.registry.validate_arguments(tool_name, raw_args)

                # 5. Execute tool with timeout
                ctx = ToolContext(
                    db=self.db,
                    run_id=run.id,
                    run_uuid=run.run_uuid,
                    input_payload=run.input_payload or {},
                )
                output_model = await asyncio.wait_for(
                    tool_def.handler(ctx, validated_input),
                    timeout=tool_def.timeout_seconds,
                )
                duration_ms = int((time.perf_counter_ns() - start_ns) / 1_000_000)
                output_dict = output_model.model_dump()

                # Record trace
                self._record_tool_log(
                    run_id=run.id,
                    task_id=next_task.id,
                    tool_name=tool_name,
                    status="success",
                    request_payload=validated_input.model_dump(),
                    response_payload=output_dict,
                    duration_ms=duration_ms,
                    justification=justification,
                    retry_count=next_task.attempt_count,
                )

                next_task.status = "completed"
                next_task.output_data = _sanitize_for_log(output_dict)
                next_task.completed_at = datetime.now(timezone.utc)

                if tool_name == "generate_execution_report":
                    run.output_summary = output_dict

                # Observe & Evaluate special pause states
                if output_dict.get("clarification_required"):
                    run.status = WorkflowState.WAITING_FOR_CLARIFICATION.value
                    self.db.commit()
                    return run

                if tool_name == "request_human_approval":
                    run.status = WorkflowState.WAITING_FOR_APPROVAL.value
                    self.db.commit()
                    return run

                if tool_name == "verify_execution" and not output_dict.get("verified", False):
                    run.status = WorkflowState.PARTIALLY_COMPLETED.value
                    run.error_message = f"Verification failed: {output_dict.get('checks_failed')}"
                    self.db.commit()
                    return run

                self.db.commit()

            except (UnauthorizedToolError, ToolDependencyError, ValidationError) as exc:
                duration_ms = int((time.perf_counter_ns() - start_ns) / 1_000_000)
                self._record_tool_log(
                    run_id=run.id,
                    task_id=next_task.id,
                    tool_name=tool_name,
                    status="rejected",
                    request_payload=raw_args,
                    response_payload=None,
                    duration_ms=duration_ms,
                    justification=justification,
                    retry_count=next_task.attempt_count,
                    error_message=str(exc),
                )
                next_task.status = "failed"
                next_task.error_message = str(exc)
                run.status = WorkflowState.FAILED.value
                run.error_message = str(exc)
                record_audit_event(
                    self.db,
                    actor_type="agent_engine",
                    action="tool_call_blocked",
                    entity_type="security_policy",
                    entity_id=run.run_uuid,
                    details={"tool_name": tool_name, "reason": str(exc)},
                    commit=False,
                )
                self.db.commit()
                return run

            except RecoverableToolError as exc:
                duration_ms = int((time.perf_counter_ns() - start_ns) / 1_000_000)
                next_task.attempt_count += 1
                self._record_tool_log(
                    run_id=run.id,
                    task_id=next_task.id,
                    tool_name=tool_name,
                    status="retrying" if next_task.attempt_count < next_task.max_attempts else "failed",
                    request_payload=raw_args,
                    response_payload=None,
                    duration_ms=duration_ms,
                    justification=justification,
                    retry_count=next_task.attempt_count,
                    error_message=str(exc),
                )
                if next_task.attempt_count < next_task.max_attempts:
                    run.status = WorkflowState.RETRYING.value
                    next_task.status = "retrying"
                    next_task.error_message = str(exc)

                    # Replan remaining steps
                    remaining = [
                        PlannedStep(
                            step_number=t.step_number,
                            tool_name=t.task_name,
                            arguments=dict((t.input_data or {}).get("arguments") or {}),
                            justification=str((t.input_data or {}).get("justification") or "Retry"),
                        )
                        for t in tasks
                        if t.step_number >= next_task.step_number
                    ]
                    replanned = await self.planner.replan(
                        goal=str((run.input_payload or {}).get("goal", "")),
                        failed_tool=tool_name,
                        error_message=str(exc),
                        completed_tools=[t.task_name for t in tasks if t.status == "completed"],
                        remaining_steps=remaining,
                    )
                    for step in replanned.steps:
                        if step.step_number == next_task.step_number:
                            next_task.input_data = {
                                "arguments": step.arguments,
                                "justification": step.justification,
                            }
                    self.db.commit()
                else:
                    next_task.status = "failed"
                    next_task.error_message = str(exc)
                    run.status = WorkflowState.FAILED.value
                    run.error_message = f"Tool '{tool_name}' failed after {next_task.attempt_count} attempts: {exc}"
                    self.db.commit()
                    return run

            except Exception as exc:
                duration_ms = int((time.perf_counter_ns() - start_ns) / 1_000_000)
                self._record_tool_log(
                    run_id=run.id,
                    task_id=next_task.id,
                    tool_name=tool_name,
                    status="failed",
                    request_payload=raw_args,
                    response_payload=None,
                    duration_ms=duration_ms,
                    justification=justification,
                    retry_count=next_task.attempt_count,
                    error_message=str(exc),
                )
                next_task.status = "failed"
                next_task.error_message = str(exc)
                run.status = WorkflowState.FAILED.value
                run.error_message = str(exc)
                record_audit_event(
                    self.db,
                    actor_type="agent_engine",
                    action="tool_call_blocked",
                    entity_type="security_policy",
                    entity_id=run.run_uuid,
                    details={"tool_name": tool_name, "reason": str(exc)},
                    commit=False,
                )
                self.db.commit()
                return run

    def _record_tool_log(
        self,
        *,
        run_id: int,
        task_id: int,
        tool_name: str,
        status: str,
        request_payload: dict[str, Any],
        response_payload: dict[str, Any] | None,
        duration_ms: int,
        justification: str,
        retry_count: int,
        error_message: str | None = None,
    ) -> None:
        """Persist a sanitized ToolExecutionLog entry."""
        self.db.add(
            ToolExecutionLog(
                run_id=run_id,
                task_id=task_id,
                tool_name=tool_name,
                status=status,
                request_payload=_sanitize_for_log(request_payload),
                response_payload=_sanitize_for_log(response_payload) if response_payload else None,
                duration_ms=duration_ms,
                justification=justification[:500],
                retry_count=retry_count,
                error_message=error_message,
            )
        )
