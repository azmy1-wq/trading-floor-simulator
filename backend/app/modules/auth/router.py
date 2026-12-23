from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Cookie, Response

from app.core import mail
from app.core.config import get_settings
from app.core.database import SessionDep
from app.core.permissions import ClientIp, CurrentUser
from app.modules.auth import service
from app.modules.auth.schemas import (
    PasswordChange,
    PasswordReset,
    Registration,
    ResetRequest,
    SignedIn,
    SignIn,
)
from app.modules.users.service import to_profile

COOKIE = "refresh_token"
COOKIE_PATH = "/api/v1/auth"

RefreshCookie = Annotated[str | None, Cookie(alias=COOKIE)]

router = APIRouter(prefix="/auth", tags=["auth"])


def _answer(response: Response, tokens: service.Tokens) -> SignedIn:
    """The refresh token goes in a cookie that JavaScript cannot read."""
    settings = get_settings()
    response.set_cookie(
        COOKIE,
        tokens.refresh_token,
        # Without a duration, the browser forgets the cookie when it closes.
        max_age=settings.refresh_token_days * 86_400 if tokens.persistent else None,
        path=COOKIE_PATH,
        httponly=True,
        samesite="strict",
        # On this computer, the application uses plain HTTP.
        secure=settings.environment == "production" or settings.public_url.startswith("https://"),
    )
    response.headers["Cache-Control"] = "no-store"
    return SignedIn(access_token=tokens.access_token, user=to_profile(tokens.user))


@router.post("/register", status_code=201)
def register(data: Registration, session: SessionDep, response: Response, ip: ClientIp) -> SignedIn:
    return _answer(response, service.register(session, data, ip))


@router.post("/sign-in")
def sign_in(data: SignIn, session: SessionDep, response: Response, ip: ClientIp) -> SignedIn:
    return _answer(response, service.sign_in(session, data, ip))


@router.post("/refresh")
def refresh(
    session: SessionDep, response: Response, ip: ClientIp, token: RefreshCookie = None
) -> SignedIn:
    return _answer(response, service.refresh(session, token, ip))


@router.post("/sign-out", status_code=204)
def sign_out(
    session: SessionDep, response: Response, ip: ClientIp, token: RefreshCookie = None
) -> None:
    service.sign_out(session, token, ip)
    response.delete_cookie(COOKIE, path=COOKIE_PATH)


@router.put("/password")
def change_password(
    data: PasswordChange,
    user: CurrentUser,
    session: SessionDep,
    response: Response,
    ip: ClientIp,
) -> SignedIn:
    return _answer(response, service.change_password(session, user, data, ip))


@router.post("/password/forgot", status_code=202)
def request_reset(
    data: ResetRequest, session: SessionDep, tasks: BackgroundTasks, ip: ClientIp
) -> None:
    """The answer is the same whether the account exists or not."""
    mail.check_available()
    email = service.request_reset(session, data, ip)
    if email is not None:
        # Sent after the answer, so that its duration reveals nothing either.
        tasks.add_task(mail.send, email.to, email.subject, email.body)


@router.post("/password/reset", status_code=204)
def reset_password(data: PasswordReset, session: SessionDep, ip: ClientIp) -> None:
    service.reset_password(session, data, ip)
