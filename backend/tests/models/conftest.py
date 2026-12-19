import datetime as dt

import pytest

from app.models import clock

from .helpers import FrozenClock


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
