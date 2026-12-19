from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from ..db import SessionDependency
from ..models import User
from ..services.api_token import find_user_by_secret

bearer = HTTPBearer(auto_error=False, description="A personal token (abp_...)")


def get_current_user(
    request: Request,
    session: SessionDependency,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> User:
    """The signed-in user from a personal token or the session cookie, or 401.

    A Bearer header (the scheme in any letter case) decides alone: a wrong or empty
    token is 401 even when a cookie is present, so an agent never acts as someone
    else by accident (e.g. "Bearer ${TOKEN}" with the variable unset). Without it the session cookie decides. Another scheme, e.g. Basic from
    a proxy in front of a test server, is left alone and the cookie decides.
    """
    user = None
    if credentials is not None:
        user = find_user_by_secret(session, credentials.credentials)
    elif request.headers.get("Authorization", "").partition(" ")[0].lower() == "bearer":
        pass  # a Bearer header with no token: 401, the cookie does not stand in
    elif (user_id := request.session.get("user_id")) is not None:
        user = session.get(User, user_id)
    if user is None or not user.is_active:
        # the WWW-Authenticate challenge is added to every 401 (api/problems.py)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not signed in")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def get_admin_user(user: CurrentUser) -> User:
    """The signed-in admin, or 403 for anyone else signed in (401 comes first)."""
    if not user.is_admin:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Admins only")

    return user


AdminUser = Annotated[User, Depends(get_admin_user)]
