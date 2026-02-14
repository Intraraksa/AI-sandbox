"""
Data models for Users and Authentication.
"""

from datetime import datetime, timezone
from typing import Optional
from pydantic import BaseModel, Field, EmailStr
import uuid


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


# ============================================================
# User Models
# ============================================================

class UserCreate(BaseModel):
    """Request to register a new user."""
    username: str = Field(..., min_length=3, max_length=50)
    email: str
    password: str = Field(..., min_length=6)
    display_name: str = ""


class UserLogin(BaseModel):
    """Request to login."""
    username: str
    password: str


class UserProfile(BaseModel):
    """User profile (public-safe, no password)."""
    id: str
    username: str
    email: str
    display_name: str
    role: str = "user"  # user | admin
    created_at: datetime


class UserInDB(BaseModel):
    """Full user record as stored in MongoDB."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    username: str
    email: str
    display_name: str = ""
    hashed_password: str
    role: str = "user"
    is_active: bool = True
    created_at: datetime = Field(default_factory=utc_now)
    last_login: Optional[datetime] = None


# ============================================================
# Auth Response Models
# ============================================================

class TokenResponse(BaseModel):
    """JWT token response."""
    access_token: str
    token_type: str = "bearer"
    expires_in: int  # seconds
    user: UserProfile


class TokenPayload(BaseModel):
    """JWT token payload (claims)."""
    sub: str  # user_id
    username: str
    role: str = "user"
    exp: int  # expiration timestamp
