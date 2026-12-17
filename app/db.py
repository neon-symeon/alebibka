from collections.abc import Iterator
from functools import lru_cache
from typing import Annotated

from fastapi import Depends
from sqlalchemy import Engine
from sqlmodel import Session, create_engine

from .config import get_settings


@lru_cache
def get_engine() -> Engine:
    """
    One engine per process, created on first use, so tests never need DATABASE_URL.
    """

    return create_engine(str(get_settings().database_url), pool_pre_ping=True)


def get_session() -> Iterator[Session]:
    with Session(get_engine()) as session:
        yield session


SessionDependency = Annotated[Session, Depends(get_session)]


# Polish alphabetical order for text columns: "ć" after "c", "ż" last. Without it
# PostgreSQL on MyDevil (C.UTF-8) compares character codes, so "wypieki" < "wędliny".
POLISH_COLLATION = "pl-PL-x-icu"
