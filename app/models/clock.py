"""Current time for model defaults: timestamps in UTC, the calendar in Poland."""

from datetime import UTC, datetime
from zoneinfo import ZoneInfo

# The users and the cooking calendar are Polish; a year or date shown to them follows
# Polish time, so a recipe added at 00:30 on 1 January gets the new year.
LOCAL_ZONE = ZoneInfo("Europe/Warsaw")


def utc_now() -> datetime:
    return datetime.now(UTC)


def current_year() -> int:
    return datetime.now(LOCAL_ZONE).year
