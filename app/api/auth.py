"""Google sign-in: login sends the browser to Google, callback brings it back."""

from authlib.integrations.starlette_client import OAuthError
from fastapi import APIRouter, HTTPException, Request, status
from fastapi.responses import RedirectResponse

from ..auth import oauth
from ..config import get_settings
from ..db import SessionDependency
from ..schemas import ErrorDetail, UserPublic
from ..services import get_or_create_google_user
from .dependencies import CurrentUser

router = APIRouter(prefix="/auth", tags=["auth"])

# where the browser lands after signing in; the front will take this over
AFTER_SIGN_IN = "/api/auth/me"


@router.get("/login")
async def login(request: Request):
    """Redirect to Google; Authlib keeps state and nonce in the session."""
    redirect_uri = request.url_for("callback")
    return await oauth.google.authorize_redirect(request, redirect_uri)


@router.get(
    "/callback",
    responses={status.HTTP_401_UNAUTHORIZED: {"model": ErrorDetail}},
)
async def callback(request: Request, session: SessionDependency) -> RedirectResponse:
    """Google returns here with a code; exchange it, sign the user in."""
    try:
        token = await oauth.google.authorize_access_token(request)
    except OAuthError as error:  # wrong state, user said no, expired code
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, f"Google sign-in failed: {error.error}"
        ) from error

    userinfo = token["userinfo"]  # claims of the ID token, checked by Authlib
    user = get_or_create_google_user(
        session,
        google_sub=userinfo["sub"],
        email=userinfo["email"],
        name=userinfo.get("name") or userinfo["email"],
        admin_emails=get_settings().admin_emails,
    )
    request.session["user_id"] = user.id
    return RedirectResponse(AFTER_SIGN_IN, status_code=status.HTTP_303_SEE_OTHER)


@router.get("/me", responses={status.HTTP_401_UNAUTHORIZED: {"model": ErrorDetail}})
def me(user: CurrentUser) -> UserPublic:
    return UserPublic.model_validate(user, from_attributes=True)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(request: Request) -> None:
    request.session.clear()
