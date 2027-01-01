"""JWT authentication and user management."""

from datetime import datetime, timedelta
from typing import Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import JWTError, jwt
from passlib.context import CryptContext

from app.core.config import settings
from app.core.database import get_db

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
security = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    """Hash a plaintext password."""
    return pwd_context.hash(password)


def verify_password(plain: str, hashed: str) -> bool:
    """Verify a password against its hash."""
    return pwd_context.verify(plain, hashed)


def create_access_token(user_id: int, username: str) -> str:
    """Create a JWT access token."""
    expire = datetime.utcnow() + timedelta(minutes=settings.jwt_expire_minutes)
    payload = {
        "sub": str(user_id),
        "username": username,
        "exp": expire,
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


async def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
) -> Optional[dict]:
    """Get current user from JWT token (optional)."""
    if credentials is None:
        return None

    try:
        payload = jwt.decode(
            credentials.credentials,
            settings.jwt_secret,
            algorithms=[settings.jwt_algorithm],
        )
        user_id = int(payload.get("sub", 0))
        username = payload.get("username", "")
        if user_id == 0:
            return None
        return {"id": user_id, "username": username}
    except JWTError:
        return None


async def require_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
) -> dict:
    """Require authenticated user."""
    user = await get_current_user(credentials)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


async def register_user(email: str, username: str, password: str) -> dict:
    """Register a new user."""
    db = await get_db()
    try:
        # Check existing
        cursor = await db.execute(
            "SELECT id FROM users WHERE email = ? OR username = ?",
            (email, username),
        )
        if await cursor.fetchone():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Email or username already taken",
            )

        hashed = hash_password(password)
        cursor = await db.execute(
            "INSERT INTO users (email, username, password_hash) VALUES (?, ?, ?)",
            (email, username, hashed),
        )
        await db.commit()
        user_id = cursor.lastrowid

        token = create_access_token(user_id, username)
        return {
            "access_token": token,
            "token_type": "bearer",
            "user_id": user_id,
            "username": username,
        }
    finally:
        await db.close()


async def authenticate_user(email: str, password: str) -> dict:
    """Authenticate user and return token."""
    db = await get_db()
    try:
        cursor = await db.execute(
            "SELECT id, username, password_hash FROM users WHERE email = ?",
            (email,),
        )
        row = await cursor.fetchone()
        if not row or not verify_password(password, row["password_hash"]):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password",
            )

        token = create_access_token(row["id"], row["username"])
        return {
            "access_token": token,
            "token_type": "bearer",
            "user_id": row["id"],
            "username": row["username"],
        }
    finally:
        await db.close()
