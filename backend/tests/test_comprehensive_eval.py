"""Comprehensive evaluation test verifying all 10 benchmark scenarios and exported reports."""

from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from app.core.security import UserRole, create_access_token
from app.main import app
from scripts.run_benchmark import run_benchmark


@pytest.mark.anyio
async def test_ten_scenario_benchmark_and_exports(tmp_path: Path) -> None:
    """Execute all 10 synthetic scenarios and verify accuracy, recovery, and JSON/CSV exports."""
    summary = await run_benchmark(output_dir=tmp_path)

    assert summary["scenarios_evaluated"] == 10
    assert summary["students_per_drive"] == 100

    metrics = summary["metrics"]
    assert metrics["extraction_field_accuracy_pct"] == 100.0
    assert metrics["eligibility_decision_accuracy_pct"] == 100.0
    assert metrics["end_to_end_completion_rate_pct"] == 100.0
    assert metrics["retry_recovery_rate_pct"] == 100.0
    assert metrics["duplicate_external_action_count"] == 0
    assert metrics["manual_steps_eliminated_per_completed_drive"] == 13
    assert metrics["avg_automated_execution_ms"] > 0

    assert (tmp_path / "benchmark_results.json").exists()
    assert (tmp_path / "benchmark_results.csv").exists()


def test_benchmark_endpoint_requires_officer_or_auditor() -> None:
    """Benchmark results endpoint enforces least-privilege RBAC."""
    student_token = create_access_token("stu@synthetic.placementops.edu", UserRole.STUDENT)
    auditor_token = create_access_token("aud@campus.edu", UserRole.AUDITOR)

    with TestClient(app) as client:
        assert client.get("/api/v1/security/benchmark").status_code == 401
        assert (
            client.get(
                "/api/v1/security/benchmark",
                headers={"Authorization": f"Bearer {student_token}"},
            ).status_code
            == 403
        )
        assert (
            client.get(
                "/api/v1/security/benchmark",
                headers={"Authorization": f"Bearer {auditor_token}"},
            ).status_code
            == 200
        )
