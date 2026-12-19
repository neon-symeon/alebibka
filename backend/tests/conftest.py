"""Fixtures for every test: a PostgreSQL database and a session rolled back after it.

The test database address and the fake keys are set earlier, in tests/environment.py,
which pytest loads before this file (see [tool.pytest.ini_options] in pyproject.toml).
"""

import shutil
from collections.abc import Callable, Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlmodel import Session, SQLModel, create_engine

import app.models  # registers every table in SQLModel.metadata
from app import app
from app.api.dependencies import get_current_user
from app.config import get_settings
from app.db import get_session
from app.models import (
    Ingredient,
    Occasion,
    Recipe,
    RecipeIngredient,
    ShopSection,
    Tag,
    User,
)
from tests.environment import TEST_DATABASE_URL
from tests.helpers import saved_id


@pytest.fixture(scope="session")
def engine() -> Iterator[Engine]:
    """One engine for the whole run, with tables built fresh from the models.

    drop_all first removes what the previous run left behind, so a changed model never
    meets an old table. Migrations are not used: the data migration with the Christmas
    Eve recipes needs an admin and would fill the tables with recipes.
    """
    engine = create_engine(TEST_DATABASE_URL)
    SQLModel.metadata.drop_all(engine)
    SQLModel.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture(autouse=True)
def empty_media_dir() -> Iterator[None]:
    """Remove the photos a test saved, so the next one starts with an empty folder.

    The folder itself stays: app/main.py serves it from the moment the app is
    imported (tests/environment.py names it). Without this, a file left by one test
    can make another pass by chance, e.g. when both save a photo with the same name.
    """
    yield
    media_dir = get_settings().media_dir
    for path in media_dir.iterdir():
        if path.is_dir():
            shutil.rmtree(path)
        else:
            path.unlink()


@pytest.fixture
def session(engine: Engine) -> Iterator[Session]:
    """A session inside a transaction that is rolled back after the test.

    With create_savepoint, session.commit() in a test or in the app only releases the
    session's SAVEPOINT; the outer transaction stays open, and rolling it back removes
    everything the test wrote. Recipe from the SQLAlchemy docs, "Joining a Session into
    an External Transaction (such as for test suites)".

    The outer transaction is never committed, so a DEFERRABLE INITIALLY DEFERRED
    constraint would never be checked here: a test expecting the database to reject a
    row would stop catching the error. Every constraint today is checked at once.
    """
    with engine.connect() as connection:
        transaction = connection.begin()
        with Session(
            bind=connection, join_transaction_mode="create_savepoint"
        ) as session:
            yield session
        transaction.rollback()


@pytest.fixture
def client(session: Session) -> Iterator[TestClient]:
    """The app with a fresh session per request, like get_session in app/db.py.

    Each request gets its own session on the test's connection, closed when the
    request ends, so a relationship read after that fails here as in production.
    Its commit only releases its own SAVEPOINT, so the test's rollback still removes
    everything.
    """

    def get_test_session() -> Iterator[Session]:
        with Session(
            bind=session.connection(), join_transaction_mode="create_savepoint"
        ) as request_session:
            yield request_session

    app.dependency_overrides[get_session] = get_test_session

    with TestClient(app) as client:
        yield client

    app.dependency_overrides.clear()


@pytest.fixture
def user(session: Session) -> User:
    """A saved user who owns the recipes in tests."""
    user = User(
        email="szymon@example.com", name="Szymon", google_sub="google-sub-szymon"
    )
    session.add(user)
    session.commit()
    session.refresh(user)

    return user


@pytest.fixture
def admin(session: Session) -> User:
    """A saved admin: may add, change and delete shop sections and occasions."""
    admin = User(
        email="admin@example.com",
        name="Admin",
        google_sub="google-sub-admin",
        is_admin=True,
    )
    session.add(admin)
    session.commit()
    session.refresh(admin)

    return admin


@pytest.fixture
def sign_in_as(client: TestClient) -> Callable[[User], None]:
    """Sign a user in without Google: get_current_user returns them.

    The override replaces only get_current_user, so get_admin_user, which depends
    on it, still runs and still answers 403 to a user who is not an admin. Without a
    call to sign_in_as the real get_current_user runs and answers 401. The client
    fixture clears every override after the test. Google sign-in itself is tested in
    test_auth.py.
    """

    def sign_in(user: User) -> None:
        app.dependency_overrides[get_current_user] = lambda: user

    return sign_in


@pytest.fixture
def warzywa(session: Session) -> ShopSection:
    """A shop aisle shared by every vegetable on the shopping list."""
    warzywa = ShopSection(name="warzywa")
    session.add(warzywa)
    session.commit()
    return warzywa


@pytest.fixture
def buraki(session: Session, user: User, warzywa: ShopSection) -> Ingredient:
    """A product on the shop shelf, shared by every recipe that uses beets."""
    buraki = Ingredient(name="buraki ćwikłowe", section=warzywa, user_id=saved_id(user))
    session.add(buraki)
    session.commit()

    return buraki


@pytest.fixture
def czosnek(session: Session, user: User, warzywa: ShopSection) -> Ingredient:
    czosnek = Ingredient(name="czosnek", section=warzywa, user_id=saved_id(user))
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
    """Barszcz czerwony na zakwasie: 1500 g of beets and 400 ml of the zakwas.

    The lines are added in reverse position order, so a test that gets them back as
    0, 1 proves the order_by on Recipe.ingredient_links, not the insertion order.
    """
    barszcz = Recipe(
        title="Barszcz czerwony na zakwasie",
        slug="barszcz-czerwony-na-zakwasie",
        user_id=saved_id(user),
        servings=4,
        source_title="Święta bez pszenicy",
        source_page=147,
        tags=[Tag(name="bezGlutenu", user_id=saved_id(user))],
        ingredient_links=[
            RecipeIngredient(sub_recipe=zakwas, quantity=400, unit="ml", position=1),
            RecipeIngredient(ingredient=buraki, quantity=1500, unit="g", position=0),
        ],
    )
    session.add(barszcz)
    session.commit()
    session.refresh(barszcz)

    return barszcz


@pytest.fixture
def wigilia(session: Session) -> Occasion:
    wigilia = Occasion(name="Wigilia", slug="wigilia")
    session.add(wigilia)
    session.commit()

    return wigilia


@pytest.fixture
def wielkanoc(session: Session) -> Occasion:
    wielkanoc = Occasion(name="Wielkanoc", slug="wielkanoc")
    session.add(wielkanoc)
    session.commit()

    return wielkanoc


@pytest.fixture
def recipes(
    session: Session, user: User, wigilia: Occasion, wielkanoc: Occasion
) -> None:
    """Six recipes whose titles sort differently in Polish than by character code.

    Ć comes before Z in Polish, after it by code. Sernik is for both occasions;
    Czekolada has no occasion, tag or ingredient line.
    """
    owner = saved_id(user)
    session.add_all(
        [
            Recipe(title="Żurek", slug="zurek", user_id=owner, occasions=[wigilia]),
            Recipe(title="Ćwikła", slug="cwikla", user_id=owner, occasions=[wigilia]),
            Recipe(
                title="Zupa grzybowa", slug="zupa", user_id=owner, occasions=[wigilia]
            ),
            Recipe(
                title="Mazurek", slug="mazurek", user_id=owner, occasions=[wielkanoc]
            ),
            Recipe(
                title="Sernik",
                slug="sernik",
                user_id=owner,
                occasions=[wigilia, wielkanoc],
            ),
            Recipe(title="Czekolada", slug="czekolada", user_id=owner, occasions=[]),
        ]
    )
    session.commit()
