"""Shared Pytest fixtures for PlacementOps backend."""

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def client() -> TestClient:
    """Return a FastAPI TestClient with lifespan management."""
    with TestClient(app) as test_client:
        yield test_client
