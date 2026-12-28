import asyncio
import os

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import PyJWKClient, PyJWTError
from jwt.exceptions import PyJWKClientConnectionError

KEYCLOAK_ISSUER = os.getenv(
    "KEYCLOAK_ISSUER_URI",
    "http://localhost:8180/realms/log-analyzer",
)
KEYCLOAK_JWKS_URI = os.getenv(
    "KEYCLOAK_JWKS_URI",
    "http://localhost:8180/realms/log-analyzer/protocol/openid-connect/certs",
)
JWT_AUDIENCE = os.getenv("JWT_AUDIENCE", "log-analyzer-api")

_bearer_scheme = HTTPBearer(auto_error=False)
_jwks_client = PyJWKClient(KEYCLOAK_JWKS_URI, timeout=5, cache_keys=True)


async def require_authenticated_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
) -> str:
    if credentials is None:
        raise HTTPException(
            status_code=401,
            detail="A bearer access token is required",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        signing_key = await asyncio.to_thread(
            _jwks_client.get_signing_key_from_jwt,
            credentials.credentials,
        )
        jwt.decode(
            credentials.credentials,
            signing_key.key,
            algorithms=["RS256"],
            audience=JWT_AUDIENCE,
            issuer=KEYCLOAK_ISSUER,
            options={"require": ["exp", "iat", "sub"]},
        )
    except PyJWKClientConnectionError as error:
        raise HTTPException(
            status_code=503,
            detail="Identity provider is unavailable",
        ) from error
    except PyJWTError as error:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired access token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from error

    return credentials.credentials
