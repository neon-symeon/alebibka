import datetime as dt

import pytest
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.models import (
    Ingredient,
    Occasion,
    Recipe,
    RecipeIngredient,
    RecipeOccasion,
    RecipeTag,
    Tag,
    User,
)
from tests.helpers import saved_id

from .helpers import RECIPE, FrozenClock


def test_recipe_defaults(
    frozen_clock: FrozenClock, session: Session, user: User
) -> None:
    recipe = Recipe(title="Kutia", slug="kutia", user_id=saved_id(user))
    session.add(recipe)
    session.commit()
    session.refresh(recipe)

    assert recipe.source_year == 2026
    assert recipe.created_at == recipe.updated_at == frozen_clock.moment
    optional = ("description", "instructions", "time_minutes", "servings", "author")
    assert all(getattr(recipe, name) is None for name in optional)
    assert recipe.tags == recipe.occasions == recipe.ingredient_links == []


def test_recipe_keeps_its_tags_and_line_amounts(barszcz: Recipe) -> None:
    assert [tag.name for tag in barszcz.tags] == ["bezGlutenu"]
    amounts = [(line.quantity, line.unit) for line in barszcz.ingredient_links]
    assert amounts == [(1500, "g"), (400, "ml")]


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("time_minutes", 0),
        ("servings", 0),
        ("source_page", 0),
        ("source_year", 1799),
        ("source_year", 2101),
    ],
)
def test_recipe_numbers_outside_their_range_are_rejected(
    field: str, value: int
) -> None:
    with pytest.raises(ValidationError):
        Recipe.model_validate({**RECIPE, field: value})


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("time_minutes", 1),
        ("servings", 1),
        ("source_page", 1),
        ("source_year", 1800),
        ("source_year", 2100),
    ],
)
def test_recipe_numbers_at_the_edge_of_their_range_are_accepted(
    field: str, value: int
) -> None:
    assert getattr(Recipe.model_validate({**RECIPE, field: value}), field) == value


def test_timestamps_come_back_aware_in_utc(session: Session, barszcz: Recipe) -> None:
    session.expire_all()  # read the row again from the db

    assert barszcz.created_at.utcoffset() == dt.timedelta(0)
    assert barszcz.updated_at.utcoffset() == dt.timedelta(0)


def test_updated_at_changes_on_update(
    frozen_clock: FrozenClock, session: Session, barszcz: Recipe
) -> None:
    created = frozen_clock.moment
    frozen_clock.moment = created + dt.timedelta(minutes=5)

    barszcz.title = "Barszcz wigilijny"
    session.commit()
    session.refresh(barszcz)

    assert (barszcz.created_at, barszcz.updated_at) == (created, frozen_clock.moment)


def test_recipe_slugs_are_unique(session: Session, barszcz: Recipe) -> None:
    session.add(
        Recipe(title="Inny barszcz", slug=barszcz.slug, user_id=barszcz.user_id)
    )

    with pytest.raises(IntegrityError, match="ix_recipes_slug"):
        session.commit()


def test_recipe_can_belong_to_many_occasions(session: Session, barszcz: Recipe) -> None:
    barszcz.occasions = [
        Occasion(name="Wigilia", slug="wigilia"),
        Occasion(name="Wielkanoc", slug="wielkanoc"),
    ]
    session.commit()
    session.refresh(barszcz)

    assert sorted(o.slug for o in barszcz.occasions) == ["wielkanoc", "wigilia"]


def test_deleting_recipe_removes_its_links_but_keeps_shared_rows(
    session: Session, barszcz: Recipe, zakwas: Recipe
) -> None:
    barszcz.occasions = [Occasion(name="Wigilia", slug="wigilia")]
    session.commit()

    session.delete(barszcz)
    session.commit()

    # only the zakwas lines are left; the zakwas itself stays
    lines = session.exec(select(RecipeIngredient)).all()
    assert {line.recipe_id for line in lines} == {zakwas.id}
    assert session.exec(select(Recipe)).one() is zakwas
    assert session.exec(select(RecipeTag)).all() == []
    assert session.exec(select(RecipeOccasion)).all() == []
    names = session.exec(select(Ingredient.name).order_by(Ingredient.name)).all()
    assert names == ["buraki ćwikłowe", "czosnek"]
    assert session.exec(select(Tag)).one().name == "bezGlutenu"
    assert session.exec(select(Occasion)).one().slug == "wigilia"
