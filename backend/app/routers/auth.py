from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, Request, UploadFile
from fastapi.security import OAuth2PasswordRequestForm
from pymongo.errors import DuplicateKeyError

from app.core.dependencies import get_current_user
from app.core.security import burn_password_check, create_access_token, hash_password, verify_password
from app.models.user import User
from app.schemas.auth import (
    EmailConfirmationRequest,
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
from app.services.after_reply import do_after_reply
from app.services.attempts import Limit, client_address, count_attempt, forgive
from app.services.email_confirmation import confirm_email, send_confirmation_link, send_first_confirmation_link
from app.services.password_reset import cancel_reset_links, send_reset_link_quietly, use_reset_token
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
async def register(payload: RegisterRequest, request: Request, tasks: BackgroundTasks):
    # Generous, because a whole hostel or campus can share one address.
    await count_attempt(Limit("sign-up", client_address(request), 50, 60))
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
    await do_after_reply(tasks, send_first_confirmation_link, user)
    return token_response(user)


async def authenticate(email: str, password: str, request: Request) -> User:
    normalized_email = email.strip().lower()
    address = client_address(request)
    # The first is for guessing one password. The others stop guesses spread over many accounts or
    # addresses; they are higher so that one person can't easily lock another out.
    counted = await count_attempt(
        Limit("sign-in", f"{normalized_email} {address}", 10, 15),
        Limit("sign-in-address", address, 100, 15),
        Limit("sign-in-account", normalized_email, 100, 15),
    )
    user = await User.find_one(User.email == normalized_email)
    if not user:
        burn_password_check(password)
    if not user or not verify_password(password, user.password_hash):
        raise HTTPException(status_code=401, detail="Incorrect email or password")
    await forgive(counted)  # only wrong passwords count
    if not user.is_active:
        raise HTTPException(status_code=403, detail="This account has been suspended.")
    return user


@router.post("/login", response_model=TokenResponse)
async def login(payload: LoginRequest, request: Request):
    user = await authenticate(str(payload.email), payload.password, request)
    return token_response(user)


@router.post("/token", response_model=OAuthTokenResponse)
async def token(request: Request, form: OAuth2PasswordRequestForm = Depends()):
    """OAuth2 password flow for the API docs' "Authorize" button; enter your email as the username."""
    user = await authenticate(form.username, form.password, request)
    return OAuthTokenResponse(access_token=create_access_token(str(user.id), user.token_version))


@router.post("/forgot-password", status_code=202)
async def forgot_password(payload: ForgotPasswordRequest, request: Request, tasks: BackgroundTasks):
    await count_attempt(Limit("forgot-password", client_address(request), 20, 60))
    # Answers the same way, just as fast, whether or not the account exists.
    await do_after_reply(tasks, send_reset_link_quietly, str(payload.email))
    return {"detail": "If an account uses this email, a reset link is on its way."}


@router.post("/reset-password", status_code=204)
async def reset_password(payload: PasswordResetRequest):
    user = await use_reset_token(payload.token)
    if not user:
        raise HTTPException(
            status_code=400, detail="This reset link has expired or was already used. Ask for a new one."
        )
    await set_password(user, payload.new_password)
    await user.set({"is_verified": True})  # only the address's owner could have opened the link


@router.post("/confirm-email", status_code=204)
async def confirm_email_address(payload: EmailConfirmationRequest):
    if not await confirm_email(payload.token):
        raise HTTPException(status_code=400, detail="This link has expired or isn't complete. Ask for a new one.")


@router.post("/me/confirmation-email", status_code=204)
async def resend_confirmation_email(user: User = Depends(get_current_user)):
    if user.is_verified:
        return
    try:
        sent = await send_confirmation_link(user)
    except OSError as error:
        raise HTTPException(status_code=503, detail="We couldn't send the email. Please try again later.") from error
    if not sent:
        raise HTTPException(
            status_code=429, detail="We sent you a link recently. Check your spam folder, or try again later."
        )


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
    counted = await count_attempt(Limit("change-password", str(user.id), 10, 15))
    # Not 401: the app treats that as an expired session and signs the person out.
    if not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(status_code=400, detail="Your current password is incorrect")
    await forgive(counted)
    if payload.new_password == payload.current_password:
        raise HTTPException(status_code=400, detail="Choose a new password that differs from your current one")
    await set_password(user, payload.new_password)
    return token_response(user)


@router.put("/me/avatar", response_model=UserResponse)
async def upload_avatar(file: UploadFile = File(...), user: User = Depends(get_current_user)):
    await count_attempt(Limit("upload", str(user.id), 60, 60))
    await replace_avatar(user, await save_image(file))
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
