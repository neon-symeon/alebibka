from typing import Annotated

from fastapi import Depends, HTTPException, Request, status

from ..db import SessionDependency
from ..models import User


def get_current_user(request: Request, session: SessionDependency) -> User:
    """The signed-in user from the session cookie, or 401."""
    user_id = request.session.get("user_id")
    user = session.get(User, user_id) if user_id is not None else None
    if user is None or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not signed in")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def get_admin_user(user: CurrentUser) -> User:
    """The signed-in admin, or 403 for anyone else signed in (401 comes first)."""
    if not user.is_admin:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Admins only")

    return user


AdminUser = Annotated[User, Depends(get_admin_user)]
