from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.security import OAuth2PasswordRequestForm
from pymongo.errors import DuplicateKeyError

from app.core.config import settings
from app.core.dependencies import get_current_user
from app.core.security import burn_password_check, create_access_token, hash_password, verify_password
from app.models.user import User
from app.schemas.auth import (
    LoginRequest,
    OAuthTokenResponse,
    PasswordChange,
    ProfileUpdate,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)
from app.services.storage import save_image
from app.services.uploads import delete_unused_uploads

router = APIRouter(prefix="/auth", tags=["authentication"])


def user_response(user: User) -> UserResponse:
    return UserResponse(
        id=str(user.id), full_name=user.full_name, email=user.email,
        role=user.role, phone=user.phone,
        avatar_url=user.avatar_url, is_verified=user.is_verified,
    )


@router.post("/register", response_model=TokenResponse, status_code=201)
async def register(payload: RegisterRequest):
    email = str(payload.email).strip().lower()
    if await User.find_one(User.email == email):
        raise HTTPException(status_code=409, detail="An account with this email already exists")

    user = User(
        full_name=payload.full_name,
        email=email,
        phone=payload.phone,
        password_hash=hash_password(payload.password),
        role=payload.role,
    )
    try:
        await user.insert()
    except DuplicateKeyError:
        # Two sign-ups with the same email can both pass the check above; the unique index decides.
        raise HTTPException(status_code=409, detail="An account with this email already exists")
    return TokenResponse(
        access_token=create_access_token(str(user.id)),
        user=user_response(user),
    )


async def authenticate(email: str, password: str) -> User:
    normalized_email = email.strip().lower()
    user = await User.find_one(User.email == normalized_email)
    if not user:
        burn_password_check(password)
    if not user or not verify_password(password, user.password_hash):
        raise HTTPException(status_code=401, detail="Incorrect email or password")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="This account is disabled")
    return user


@router.post("/login", response_model=TokenResponse)
async def login(payload: LoginRequest):
    user = await authenticate(str(payload.email), payload.password)
    return TokenResponse(
        access_token=create_access_token(str(user.id)),
        user=user_response(user),
    )


@router.post("/token", response_model=OAuthTokenResponse)
async def token(form: OAuth2PasswordRequestForm = Depends()):
    """OAuth2 password flow for the API docs' "Authorize" button; enter your email as the username."""
    user = await authenticate(form.username, form.password)
    return OAuthTokenResponse(access_token=create_access_token(str(user.id)))


@router.get("/me", response_model=UserResponse)
async def me(user: User = Depends(get_current_user)):
    return user_response(user)


# These use set() rather than save(), so two changes at once don't undo each other.
@router.put("/me", response_model=UserResponse)
async def update_profile(payload: ProfileUpdate, user: User = Depends(get_current_user)):
    await user.set({"full_name": payload.full_name, "phone": payload.phone})
    return user_response(user)


@router.post("/me/password", status_code=204)
async def change_password(payload: PasswordChange, user: User = Depends(get_current_user)):
    # Not 401: the app treats that as an expired session and signs the person out.
    if not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(status_code=400, detail="Your current password is incorrect")
    if payload.new_password == payload.current_password:
        raise HTTPException(status_code=400, detail="Choose a new password that differs from your current one")
    await user.set({"password_hash": hash_password(payload.new_password)})


@router.put("/me/avatar", response_model=UserResponse)
async def upload_avatar(file: UploadFile = File(...), user: User = Depends(get_current_user)):
    await replace_avatar(user, await save_image(file, settings.UPLOAD_DIR))
    return user_response(user)


@router.delete("/me/avatar", response_model=UserResponse)
async def remove_avatar(user: User = Depends(get_current_user)):
    await replace_avatar(user, None)
    return user_response(user)


async def replace_avatar(user: User, url: str | None) -> None:
    previous = user.avatar_url
    await user.set({"avatar_url": url})
    if previous:
        await delete_unused_uploads([previous])
