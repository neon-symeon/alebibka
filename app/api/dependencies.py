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
