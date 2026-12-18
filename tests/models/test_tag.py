import pytest
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session

from app.models import Tag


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
    session: Session, first: str, second: str
) -> None:
    session.add(Tag(name=first))
    session.commit()
    session.add(Tag(name=second))

    with pytest.raises(IntegrityError, match="uq_tags_name_lower"):
        session.commit()
