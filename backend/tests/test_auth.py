import time

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from httpx import ASGITransport, AsyncClient

from app import auth
from app.main import app


@pytest.fixture
def signed_token(monkeypatch):
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    class SigningKey:
        key = private_key.public_key()

    class TestJwksClient:
        def get_signing_key_from_jwt(self, token: str) -> SigningKey:
            assert token
            return SigningKey()

    monkeypatch.setattr(auth, "_jwks_client", TestJwksClient())

    def issue_token(**overrides: object) -> str:
        claims = {
            "iss": auth.KEYCLOAK_ISSUER,
            "aud": auth.JWT_AUDIENCE,
            "sub": "test-user",
            "iat": int(time.time()),
            "exp": int(time.time()) + 60,
            **overrides,
        }
        return jwt.encode(
            claims,
            private_key,
            algorithm="RS256",
            headers={"kid": "test-key"},
        )

    return issue_token


@pytest.mark.asyncio
async def test_validates_signature_issuer_audience_and_required_claims(signed_token):
    token = signed_token()

    authenticated_token = await auth.require_authenticated_user(
        HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)
    )

    assert authenticated_token == token


@pytest.mark.asyncio
async def test_rejects_wrong_audience(signed_token):
    token = signed_token(aud="another-api")

    with pytest.raises(HTTPException) as error:
        await auth.require_authenticated_user(
            HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)
        )

    assert error.value.status_code == 401


@pytest.mark.asyncio
async def test_api_routes_require_tokens_but_health_remains_public():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        health = await client.get("/health")
        protected = await client.get("/api/analytics/services")
        metrics = await client.get("/metrics")

    assert health.status_code == 200
    assert protected.status_code == 401
    assert protected.headers["www-authenticate"] == "Bearer"
    assert metrics.status_code == 200
    assert "http_requests_total" in metrics.text
