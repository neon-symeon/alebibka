import pytest
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session

from app.models import Occasion, Recipe


@pytest.mark.parametrize(
    ("name", "slug", "constraint"),
    [
        ("wigilia", "wigilia-2", "uq_occasions_name_squeezed"),
        ("WIGI LIA", "wigilia-2", "uq_occasions_name_squeezed"),
        ("Wigilia 2", "wigilia", "occasions_slug_key"),
        ("Wigilia 2", "wigi-lia", "uq_occasions_slug_squeezed"),
    ],
    ids=["name-in-other-case", "name-with-spaces", "same-slug", "slug-with-dashes"],
)
def test_occasions_differing_only_in_case_spaces_or_dashes_clash(
    session: Session, name: str, slug: str, constraint: str
) -> None:
    session.add(Occasion(name="Wigilia", slug="wigilia"))
    session.commit()
    session.add(Occasion(name=name, slug=slug))

    with pytest.raises(IntegrityError, match=constraint):
        session.commit()


def test_polish_letters_clash_through_the_slug(session: Session) -> None:
    """The slug is ASCII, so "Boże Narodzenie" and "bozenarodzenie" meet there."""
    session.add(
        Occasion.model_validate({"name": "Boże Narodzenie", "slug": "Boże Narodzenie"})
    )
    session.commit()
    session.add(
        Occasion.model_validate({"name": "bozenarodzenie", "slug": "bozenarodzenie"})
    )

    with pytest.raises(IntegrityError, match="uq_occasions_slug_squeezed"):
        session.commit()


def test_occasion_used_by_a_recipe_cannot_be_deleted(
    session: Session, barszcz: Recipe
) -> None:
    wigilia = Occasion(name="Wigilia", slug="wigilia")
    barszcz.occasions = [wigilia]
    session.commit()

    session.delete(wigilia)
    with pytest.raises(IntegrityError, match="recipe_occasions_occasion_id_fkey"):
        session.commit()
