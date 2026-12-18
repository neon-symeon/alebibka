import pytest
from psycopg.errors import NotNullViolation
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session

from app.models import Recipe, Tag, User
from tests.helpers import saved_id


@pytest.mark.parametrize(
    ("first", "second"),
    [
        ("bezGlutenu", "bezGlutenu"),
        ("bezGlutenu", "bezglutenu"),
        ("żółtyŻurek", "żółtyżurek"),
    ],
    ids=["same", "ascii-case", "polish-case"],
)
def test_tag_names_are_unique_regardless_of_case(
    session: Session, user: User, first: str, second: str
) -> None:
    session.add(Tag(name=first, user_id=saved_id(user)))
    session.commit()
    session.add(Tag(name=second, user_id=saved_id(user)))

    with pytest.raises(IntegrityError, match="uq_tags_name_lower"):
        session.commit()


def test_tag_needs_an_author(session: Session) -> None:
    # user_id left out on purpose: the database must reject the row
    session.add(Tag(name="bezGlutenu"))  # pyright: ignore[reportCallIssue]

    with pytest.raises(IntegrityError) as error:
        session.commit()

    assert isinstance(error.value.orig, NotNullViolation)
    assert error.value.orig.diag.column_name == "user_id"


def test_tag_used_by_a_recipe_cannot_be_deleted(
    session: Session, barszcz: Recipe
) -> None:
    """RESTRICT, not CASCADE: deleting a tag must not take it out of a recipe."""
    session.delete(barszcz.tags[0])

    with pytest.raises(IntegrityError, match="recipe_tags_tag_id_fkey"):
        session.commit()
