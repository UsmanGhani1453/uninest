from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
import jwt

from app.core.config import settings
from app.core.security import decode_access_token
from app.models.user import User

# Swagger's "Authorize" dialog posts a form to tokenUrl, so it points at the form-based /auth/token.
oauth2_scheme = OAuth2PasswordBearer(tokenUrl=f"{settings.API_V1_PREFIX}/auth/token")
# For public pages that show more to some signed-in users; a missing or bad token just means "signed out".
optional_oauth2_scheme = OAuth2PasswordBearer(tokenUrl=f"{settings.API_V1_PREFIX}/auth/token", auto_error=False)


async def get_current_user(token: str = Depends(oauth2_scheme)) -> User:
    credentials_error = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired access token",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = decode_access_token(token)
        user_id = payload.get("sub")
        if not user_id:
            raise credentials_error
    except (jwt.PyJWTError, ValueError):
        raise credentials_error
    user = await User.get(user_id)
    # Tokens issued before "ver" existed count as version 0.
    if not user or not user.is_active or payload.get("ver", 0) != user.token_version:
        raise credentials_error
    return user


async def get_optional_user(token: str | None = Depends(optional_oauth2_scheme)) -> User | None:
    if not token:
        return None
    try:
        return await get_current_user(token)
    except HTTPException:
        return None


def require_roles(*roles: str):
    async def role_guard(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(status_code=403, detail="You do not have permission to do this")
        return user
    return role_guard
