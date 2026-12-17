import datetime as dt

import pytest
from sqlmodel import Session

from app.models import (
    Ingredient,
    Recipe,
    RecipeIngredient,
    ShopSection,
    Tag,
    User,
    clock,
)

from .helpers import FrozenClock, saved_id


@pytest.fixture
def frozen_clock(monkeypatch: pytest.MonkeyPatch) -> FrozenClock:
    frozen = FrozenClock(dt.datetime(2026, 12, 17, 12, 0, tzinfo=dt.UTC))

    class FrozenDatetime(dt.datetime):
        @classmethod
        def now(cls, tz: dt.tzinfo | None = None) -> dt.datetime:
            return frozen.moment.astimezone(tz)

    # only the clock module sees the frozen time; the datetime module stays intact
    monkeypatch.setattr(clock, "datetime", FrozenDatetime)
    return frozen


@pytest.fixture
def warzywa(session: Session) -> ShopSection:
    """A shop aisle shared by every vegetable on the shopping list."""
    warzywa = ShopSection(name="warzywa")
    session.add(warzywa)
    session.commit()
    return warzywa


@pytest.fixture
def buraki(session: Session, warzywa: ShopSection) -> Ingredient:
    """A product on the shop shelf, shared by every recipe that uses beets."""
    buraki = Ingredient(name="buraki ćwikłowe", section=warzywa)
    session.add(buraki)
    session.commit()
    return buraki


@pytest.fixture
def czosnek(session: Session, warzywa: ShopSection) -> Ingredient:
    czosnek = Ingredient(name="czosnek", section=warzywa)
    session.add(czosnek)
    session.commit()
    return czosnek


@pytest.fixture
def zakwas(
    session: Session, user: User, buraki: Ingredient, czosnek: Ingredient
) -> Recipe:
    """Zakwas buraczany with its own ingredient lines: 1000 g of beets and garlic."""
    zakwas = Recipe(
        title="Zakwas buraczany",
        slug="zakwas-buraczany",
        user_id=saved_id(user),
        ingredient_links=[
            RecipeIngredient(ingredient=buraki, quantity=1000, unit="g", position=0),
            RecipeIngredient(ingredient=czosnek, quantity=5, unit="ząbki", position=1),
        ],
    )
    session.add(zakwas)
    session.commit()
    session.refresh(zakwas)
    return zakwas


@pytest.fixture
def barszcz(session: Session, user: User, buraki: Ingredient, zakwas: Recipe) -> Recipe:
    """Barszcz czerwony na zakwasie: 1500 g of beets and 400 ml of the zakwas."""
    barszcz = Recipe(
        title="Barszcz czerwony na zakwasie",
        slug="barszcz-czerwony-na-zakwasie",
        user_id=saved_id(user),
        servings=4,
        source_title="Święta bez pszenicy",
        source_page=147,
        tags=[Tag(name="bezGlutenu")],
        ingredient_links=[
            RecipeIngredient(ingredient=buraki, quantity=1500, unit="g", position=0),
            RecipeIngredient(sub_recipe=zakwas, quantity=400, unit="ml", position=1),
        ],
    )
    session.add(barszcz)
    session.commit()
    session.refresh(barszcz)
    return barszcz
