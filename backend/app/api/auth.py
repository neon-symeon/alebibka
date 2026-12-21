"""Google sign-in: login sends the browser to Google, callback brings it back."""

from typing import Any
from urllib.parse import urlparse

from authlib.integrations.starlette_client import OAuthError
from fastapi import APIRouter, HTTPException, Request, status
from fastapi.responses import RedirectResponse

from ..auth import oauth
from ..config import get_settings
from ..db import SessionDependency
from ..schemas import AgentRequestAnswer, AgentRequestPublic, Problem, UserPublic
from ..services import get_or_create_google_user
from ..services import oauth as agent_oauth
from .dependencies import CurrentUser

router = APIRouter(prefix="/auth", tags=["auth"])

# where the browser lands after signing in: the home page, which asks /me who it is
AFTER_SIGN_IN = "/"


def is_local_path(path: str) -> bool:
    """A path on this site and nothing else, safe to redirect to after signing in.

    "//host" and "/\\host" look like paths but browsers read them as another site, so
    only a single leading "/" passes, and no scheme or host.
    """
    if not path.startswith("/") or path.startswith(("//", "/\\")):
        return False
    parsed = urlparse(path)
    return not parsed.scheme and not parsed.netloc


@router.get("/login")
async def login(request: Request, next: str | None = None):
    """Redirect to Google; Authlib keeps state and nonce in the session.

    next is a path on this site to return to afterwards (the agent consent page);
    any other value is ignored.
    """
    if next is not None and is_local_path(next):
        request.session["next"] = next
    redirect_uri = request.url_for("callback")
    return await oauth.google.authorize_redirect(request, redirect_uri)


@router.get(
    "/callback",
    responses={status.HTTP_401_UNAUTHORIZED: {"model": Problem}},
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
    destination = request.session.pop("next", None) or AFTER_SIGN_IN
    return RedirectResponse(destination, status_code=status.HTTP_303_SEE_OTHER)


@router.get("/me", responses={status.HTTP_401_UNAUTHORIZED: {"model": Problem}})
def me(user: CurrentUser) -> UserPublic:
    return UserPublic.model_validate(user, from_attributes=True)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(request: Request) -> None:
    request.session.clear()


# the answers the three consent endpoints add to the 200: not signed in, no such request
REQUEST_ERRORS: dict[int | str, dict[str, Any]] = {
    status.HTTP_401_UNAUTHORIZED: {"model": Problem},
    status.HTTP_404_NOT_FOUND: {"model": Problem},
}


@router.get(
    "/agent-requests/{secret}",
    responses=REQUEST_ERRORS,
)
def read_agent_request(
    secret: str, session: SessionDependency, user: CurrentUser
) -> AgentRequestPublic:
    """The consent page asks who wants in; 404 when the request is unknown or expired."""
    request = agent_oauth.find_request(session, secret)
    client = agent_oauth.get_client(session, request.client_id) if request else None
    if request is None or client is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Request not found or expired")
    redirect_uri = str(request.params["redirect_uri"])
    return AgentRequestPublic(
        client_name=client.client_name or "agent",
        redirect_host=urlparse(redirect_uri).netloc,
        expires_at=request.expires_at,
    )


@router.post(
    "/agent-requests/{secret}/approve",
    responses=REQUEST_ERRORS,
)
def approve_agent_request(
    secret: str, session: SessionDependency, user: CurrentUser
) -> AgentRequestAnswer:
    """ "Allow": the agent gets a code that belongs to the signed-in user."""
    url = agent_oauth.approve_request(session, secret, user)
    if url is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Request not found or expired")
    return AgentRequestAnswer(redirect_url=url)


@router.post(
    "/agent-requests/{secret}/deny",
    responses=REQUEST_ERRORS,
)
def deny_agent_request(
    secret: str, session: SessionDependency, user: CurrentUser
) -> AgentRequestAnswer:
    """ "Deny": the agent is told access was refused."""
    url = agent_oauth.deny_request(session, secret)
    if url is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Request not found or expired")
    return AgentRequestAnswer(redirect_url=url)
