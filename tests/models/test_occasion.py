import pytest
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session

from app.models import Occasion, Recipe


@pytest.mark.parametrize(
    ("name", "slug"),
    [("Wigilia", "wigilia-2"), ("Wigilia 2", "wigilia")],
    ids=["same-name", "same-slug"],
)
def test_occasion_name_and_slug_are_unique(
    session: Session, name: str, slug: str
) -> None:
    session.add(Occasion(name="Wigilia", slug="wigilia"))
    session.commit()
    session.add(Occasion(name=name, slug=slug))

    with pytest.raises(IntegrityError):
        session.commit()


def test_occasion_used_by_a_recipe_cannot_be_deleted(
    session: Session, barszcz: Recipe
) -> None:
    wigilia = Occasion(name="Wigilia", slug="wigilia")
    barszcz.occasions = [wigilia]
    session.commit()

    session.delete(wigilia)
    with pytest.raises(IntegrityError):
        session.commit()
