"""
Authentication Middleware — JWT token verification.

Provides FastAPI dependencies for:
- get_current_user: Require valid JWT, return user profile
- get_optional_user: Allow anonymous, return user or None

Usage in routes:
    @router.get("/protected")
    async def protected(user: UserProfile = Depends(get_current_user)):
        return {"hello": user.username}
"""

from datetime import datetime, timezone

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import JWTError, jwt

from app.config import settings
from app.db.mongodb import mongodb
from app.models.user import UserProfile, TokenPayload


# Security scheme — extracts Bearer token from Authorization header
security = HTTPBearer(auto_error=False)


def decode_token(token: str) -> TokenPayload:
    """Decode and validate a JWT token."""
    try:
        payload = jwt.decode(
            token,
            settings.secret_key,
            algorithms=[settings.jwt_algorithm],
        )
        return TokenPayload(**payload)
    except JWTError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid token: {str(e)}",
            headers={"WWW-Authenticate": "Bearer"},
        )


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
) -> UserProfile:
    """
    FastAPI dependency — Require valid JWT token.

    Extracts the Bearer token, decodes it, loads the user from DB.
    Raises 401 if token is missing, invalid, or user not found.
    """
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token_data = decode_token(credentials.credentials)

    # Check expiration
    if token_data.exp < int(datetime.now(timezone.utc).timestamp()):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token expired",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Load user from DB
    user_doc = await mongodb.users.find_one({"id": token_data.sub})
    if not user_doc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
        )

    if not user_doc.get("is_active", True):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is disabled",
        )

    return UserProfile(
        id=user_doc["id"],
        username=user_doc["username"],
        email=user_doc["email"],
        display_name=user_doc.get("display_name", ""),
        role=user_doc.get("role", "user"),
        created_at=user_doc["created_at"],
    )


async def get_optional_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
) -> UserProfile | None:
    """
    FastAPI dependency — Optional authentication.

    Returns user profile if valid token provided, None otherwise.
    Does NOT raise errors for missing/invalid tokens.
    """
    if credentials is None:
        return None

    try:
        return await get_current_user(credentials)
    except HTTPException:
        return None
