"""
Auth API Routes — User registration, login, and profile management.

Endpoints:
  POST /auth/register    — Create a new account
  POST /auth/login       — Login and get JWT token
  GET  /auth/me          — Get current user profile
  PUT  /auth/me          — Update profile
  POST /auth/refresh     — Refresh JWT token
"""

from datetime import datetime, timezone, timedelta

from fastapi import APIRouter, HTTPException, Depends, status
from passlib.context import CryptContext
from jose import jwt

from app.config import settings
from app.db.mongodb import mongodb
from app.models.user import (
    UserCreate,
    UserLogin,
    UserProfile,
    UserInDB,
    TokenResponse,
)
from app.middleware.auth import get_current_user

router = APIRouter(prefix="/auth", tags=["Authentication"])

# Password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def _hash_password(password: str) -> str:
    return pwd_context.hash(password)


def _verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)


def _create_token(user_id: str, username: str, role: str = "user") -> tuple[str, int]:
    """Create a JWT token. Returns (token, expires_in_seconds)."""
    expires_in = settings.jwt_expire_minutes * 60
    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.jwt_expire_minutes)

    payload = {
        "sub": user_id,
        "username": username,
        "role": role,
        "exp": int(expire.timestamp()),
    }
    token = jwt.encode(payload, settings.secret_key, algorithm=settings.jwt_algorithm)
    return token, expires_in


# -----------------------------------------------------------
# Register
# -----------------------------------------------------------

@router.post("/register", response_model=TokenResponse, status_code=201)
async def register(request: UserCreate):
    """
    Create a new user account.

    Returns a JWT token so the user is immediately logged in.
    """
    # Check username uniqueness
    existing = await mongodb.users.find_one({"username": request.username})
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Username already taken",
        )

    # Check email uniqueness
    existing_email = await mongodb.users.find_one({"email": request.email})
    if existing_email:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already registered",
        )

    # Create user
    user = UserInDB(
        username=request.username,
        email=request.email,
        display_name=request.display_name or request.username,
        hashed_password=_hash_password(request.password),
    )

    await mongodb.users.insert_one(user.model_dump())

    # Create token
    token, expires_in = _create_token(user.id, user.username, user.role)

    return TokenResponse(
        access_token=token,
        expires_in=expires_in,
        user=UserProfile(
            id=user.id,
            username=user.username,
            email=user.email,
            display_name=user.display_name,
            role=user.role,
            created_at=user.created_at,
        ),
    )


# -----------------------------------------------------------
# Login
# -----------------------------------------------------------

@router.post("/login", response_model=TokenResponse)
async def login(request: UserLogin):
    """
    Login with username and password.

    Returns a JWT token for authenticated API access.
    """
    # Find user
    user_doc = await mongodb.users.find_one({"username": request.username})
    if not user_doc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
        )

    # Verify password
    if not _verify_password(request.password, user_doc["hashed_password"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
        )

    # Check active
    if not user_doc.get("is_active", True):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is disabled",
        )

    # Update last login
    await mongodb.users.update_one(
        {"id": user_doc["id"]},
        {"$set": {"last_login": datetime.now(timezone.utc)}},
    )

    # Create token
    token, expires_in = _create_token(
        user_doc["id"], user_doc["username"], user_doc.get("role", "user")
    )

    return TokenResponse(
        access_token=token,
        expires_in=expires_in,
        user=UserProfile(
            id=user_doc["id"],
            username=user_doc["username"],
            email=user_doc["email"],
            display_name=user_doc.get("display_name", ""),
            role=user_doc.get("role", "user"),
            created_at=user_doc["created_at"],
        ),
    )


# -----------------------------------------------------------
# Profile
# -----------------------------------------------------------

@router.get("/me", response_model=UserProfile)
async def get_profile(user: UserProfile = Depends(get_current_user)):
    """Get the current user's profile."""
    return user


@router.put("/me", response_model=UserProfile)
async def update_profile(
    display_name: str = None,
    email: str = None,
    user: UserProfile = Depends(get_current_user),
):
    """Update the current user's profile."""
    update_data = {}
    if display_name is not None:
        update_data["display_name"] = display_name
    if email is not None:
        # Check email uniqueness
        existing = await mongodb.users.find_one({"email": email, "id": {"$ne": user.id}})
        if existing:
            raise HTTPException(status_code=409, detail="Email already in use")
        update_data["email"] = email

    if update_data:
        await mongodb.users.update_one({"id": user.id}, {"$set": update_data})

    # Return updated profile
    updated = await mongodb.users.find_one({"id": user.id})
    return UserProfile(
        id=updated["id"],
        username=updated["username"],
        email=updated["email"],
        display_name=updated.get("display_name", ""),
        role=updated.get("role", "user"),
        created_at=updated["created_at"],
    )


# -----------------------------------------------------------
# Token Refresh
# -----------------------------------------------------------

@router.post("/refresh", response_model=TokenResponse)
async def refresh_token(user: UserProfile = Depends(get_current_user)):
    """
    Refresh an existing JWT token.

    Requires a valid (non-expired) token in the Authorization header.
    Returns a new token with a fresh expiration.
    """
    token, expires_in = _create_token(user.id, user.username, user.role)

    return TokenResponse(
        access_token=token,
        expires_in=expires_in,
        user=user,
    )
