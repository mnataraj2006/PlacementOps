"""Approved tool registry with strict allowlist, schema validation, and dependency enforcement."""

from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable

from pydantic import BaseModel
from sqlalchemy.orm import Session


class UnauthorizedToolError(Exception):
    """Raised when an unknown, unallowlisted, or unapproved tool is invoked."""


class ToolDependencyError(Exception):
    """Raised when a tool's required prior workflow steps have not completed."""


class RecoverableToolError(Exception):
    """Raised for transient failures that can be retried or replanned."""


@dataclass(frozen=True)
class ToolContext:
    """Execution context passed to every tool handler."""

    db: Session
    run_id: int
    run_uuid: str
    input_payload: dict[str, Any]


ToolHandler = Callable[[ToolContext, BaseModel], Awaitable[BaseModel]]


@dataclass(frozen=True)
class ToolDefinition:
    """Metadata, schemas, authorization flags, and handler for an approved tool."""

    name: str
    description: str
    input_schema: type[BaseModel]
    output_schema: type[BaseModel]
    handler: ToolHandler
    requires_approval: bool = False
    required_prior_tools: tuple[str, ...] = field(default_factory=tuple)
    timeout_seconds: int = 20


class ToolRegistry:
    """Allowlisted registry of typed tools with deterministic authorization checks."""

    def __init__(self) -> None:
        self._tools: dict[str, ToolDefinition] = {}

    def register(self, tool: ToolDefinition) -> None:
        """Register an approved tool definition."""
        self._tools[tool.name] = tool

    def get(self, name: str) -> ToolDefinition:
        """Retrieve a tool by name or raise UnauthorizedToolError if not allowlisted."""
        if name not in self._tools:
            raise UnauthorizedToolError(
                f"Tool '{name}' is not in the approved tool registry."
            )
        return self._tools[name]

    def allowlist(self) -> list[str]:
        """Return sorted list of approved tool names."""
        return sorted(self._tools.keys())

    def validate_arguments(self, name: str, raw_args: dict[str, Any]) -> BaseModel:
        """Validate tool arguments against the tool's strict Pydantic input schema."""
        tool = self.get(name)
        return tool.input_schema.model_validate(raw_args)
