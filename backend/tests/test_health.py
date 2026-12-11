"""Foundation tests for health check, security, and LLM provider."""

from fastapi.testclient import TestClient

from app.core.security import (
    UserRole,
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from app.services.llm import GeminiProvider, get_llm_provider


def test_health_endpoint_returns_valid_payload(client: TestClient) -> None:
    """Health endpoint should return structured status without crashing."""
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["app_name"] == "PlacementOps"
    assert payload["status"] in {"healthy", "degraded"}
    assert payload["database"] in {"connected", "disconnected"}
    assert payload["llm_provider"] == "gemini"
    assert isinstance(payload["scheduler_running"], bool)


def test_password_hashing_and_jwt_roundtrip() -> None:
    """Password hashing and JWT encoding/decoding should work deterministically."""
    hashed = hash_password("SecurePass123!")
    assert verify_password("SecurePass123!", hashed)
    assert not verify_password("WrongPass", hashed)

    token = create_access_token(subject="officer@campus.edu", role=UserRole.PLACEMENT_OFFICER)
    decoded = decode_access_token(token)
    assert decoded["sub"] == "officer@campus.edu"
    assert decoded["role"] == "placement_officer"


def test_llm_provider_factory_returns_gemini() -> None:
    """Default LLM provider factory should return GeminiProvider."""
    provider = get_llm_provider()
    assert isinstance(provider, GeminiProvider)
    assert provider.provider_name == "gemini"
