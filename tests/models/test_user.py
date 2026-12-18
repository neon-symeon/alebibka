import pytest
from psycopg.errors import NotNullViolation
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session

from app.models import Ingredient, Tag, User
from tests.helpers import saved_id

from .helpers import USER


def test_new_user_is_active_and_not_admin(user: User) -> None:
    assert (user.is_active, user.is_admin) == (True, False)


def test_user_needs_google_sub(session: Session) -> None:
    # google_sub left out on purpose: the database must reject the row
    session.add(User(email="ola@example.com", name="Ola"))  # pyright: ignore[reportCallIssue]

    with pytest.raises(IntegrityError) as error:
        session.commit()

    # the column comes from the server's diagnostic field, not from the message text,
    # whose language follows lc_messages; NOT NULL has no constraint name to match
    assert isinstance(error.value.orig, NotNullViolation)
    assert error.value.orig.diag.column_name == "google_sub"


def test_user_name_and_email_are_stripped() -> None:
    user = User.model_validate({**USER, "email": " ola@example.com ", "name": "  Ola "})
    assert (user.email, user.name) == ("ola@example.com", "Ola")


@pytest.mark.parametrize(
    ("field", "typed"), [("name", "  "), ("email", "  "), ("google_sub", "")]
)
def test_user_rejects_empty_required_text(field: str, typed: str) -> None:
    with pytest.raises(ValidationError):
        User.model_validate({**USER, field: typed})


@pytest.mark.parametrize(
    ("email", "google_sub", "constraint"),
    [
        ("a@example.com", "2", "ix_users_email"),
        ("b@example.com", "1", "users_google_sub_key"),
    ],
    ids=["same-email", "same-google-sub"],
)
def test_user_email_and_google_sub_are_unique(
    session: Session, email: str, google_sub: str, constraint: str
) -> None:
    session.add(User(email="a@example.com", name="A", google_sub="1"))
    session.commit()
    session.add(User(email=email, name="B", google_sub=google_sub))

    with pytest.raises(IntegrityError, match=constraint):
        session.commit()


@pytest.mark.usefixtures("recipes")
def test_user_with_recipes_cannot_be_deleted(session: Session, user: User) -> None:
    # recipes, not barszcz: no ingredients or tags of this user, so no other foreign
    # key can refuse the delete first
    session.delete(user)

    with pytest.raises(IntegrityError, match="recipes_user_id_fkey"):
        session.commit()


def test_user_with_ingredients_cannot_be_deleted(
    session: Session, user: User, buraki: Ingredient
) -> None:
    session.delete(user)

    with pytest.raises(IntegrityError, match="ingredients_user_id_fkey"):
        session.commit()


def test_user_with_tags_cannot_be_deleted(session: Session, user: User) -> None:
    session.add(Tag(name="bezGlutenu", user_id=saved_id(user)))
    session.commit()
    session.delete(user)

    with pytest.raises(IntegrityError, match="tags_user_id_fkey"):
        session.commit()
