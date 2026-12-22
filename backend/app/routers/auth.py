from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, UploadFile
from fastapi.security import OAuth2PasswordRequestForm
from pymongo.errors import DuplicateKeyError

from app.core.config import settings
from app.core.dependencies import get_current_user
from app.core.security import burn_password_check, create_access_token, hash_password, verify_password
from app.models.user import User
from app.schemas.auth import (
    ForgotPasswordRequest,
    LoginRequest,
    OAuthTokenResponse,
    PasswordChange,
    PasswordResetRequest,
    ProfileUpdate,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)
from app.services.password_reset import cancel_reset_links, send_reset_link, use_reset_token
from app.services.storage import save_image
from app.services.uploads import delete_unused_uploads

router = APIRouter(prefix="/auth", tags=["authentication"])


def user_response(user: User) -> UserResponse:
    return UserResponse(
        id=str(user.id), full_name=user.full_name, email=user.email,
        role=user.role, phone=user.phone,
        avatar_url=user.avatar_url, is_verified=user.is_verified,
    )


def token_response(user: User) -> TokenResponse:
    return TokenResponse(
        access_token=create_access_token(str(user.id), user.token_version),
        user=user_response(user),
    )


async def set_password(user: User, password: str) -> None:
    """Save a new password, end every existing sign-in and cancel any reset links."""
    await user.update({"$set": {"password_hash": hash_password(password)}, "$inc": {"token_version": 1}})
    await cancel_reset_links(user)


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
    return token_response(user)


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
    return token_response(user)


@router.post("/token", response_model=OAuthTokenResponse)
async def token(form: OAuth2PasswordRequestForm = Depends()):
    """OAuth2 password flow for the API docs' "Authorize" button; enter your email as the username."""
    user = await authenticate(form.username, form.password)
    return OAuthTokenResponse(access_token=create_access_token(str(user.id), user.token_version))


@router.post("/forgot-password", status_code=202)
async def forgot_password(payload: ForgotPasswordRequest, tasks: BackgroundTasks):
    # Answers the same way, just as fast, whether or not the account exists.
    tasks.add_task(send_reset_link, str(payload.email))
    return {"detail": "If an account uses this email, a reset link is on its way."}


@router.post("/reset-password", status_code=204)
async def reset_password(payload: PasswordResetRequest):
    user = await use_reset_token(payload.token)
    if not user:
        raise HTTPException(
            status_code=400, detail="This reset link has expired or was already used. Ask for a new one."
        )
    await set_password(user, payload.new_password)


@router.get("/me", response_model=UserResponse)
async def me(user: User = Depends(get_current_user)):
    return user_response(user)


# These use set() rather than save(), so two changes at once don't undo each other.
@router.put("/me", response_model=UserResponse)
async def update_profile(payload: ProfileUpdate, user: User = Depends(get_current_user)):
    await user.set({"full_name": payload.full_name, "phone": payload.phone})
    return user_response(user)


@router.post("/me/password", response_model=TokenResponse)
async def change_password(payload: PasswordChange, user: User = Depends(get_current_user)):
    """Change the password. Other devices are signed out; this one carries on with the returned token."""
    # Not 401: the app treats that as an expired session and signs the person out.
    if not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(status_code=400, detail="Your current password is incorrect")
    if payload.new_password == payload.current_password:
        raise HTTPException(status_code=400, detail="Choose a new password that differs from your current one")
    await set_password(user, payload.new_password)
    return token_response(user)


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
