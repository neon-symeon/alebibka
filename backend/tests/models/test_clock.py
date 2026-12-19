import datetime as dt

import pytest

from app.models.clock import current_year

from .helpers import FrozenClock


@pytest.mark.parametrize(
    ("utc_moment", "year"),
    [
        (dt.datetime(2026, 12, 31, 22, 30, tzinfo=dt.UTC), 2026),  # 23:30 in Poland
        (dt.datetime(2026, 12, 31, 23, 30, tzinfo=dt.UTC), 2027),  # 00:30 in Poland
    ],
)
def test_current_year_follows_polish_time(
    frozen_clock: FrozenClock, utc_moment: dt.datetime, year: int
) -> None:
    frozen_clock.moment = utc_moment

    assert current_year() == year
