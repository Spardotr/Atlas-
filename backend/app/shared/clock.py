"""Time source. Services read the time from a Clock so tests can fix it."""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Protocol
from zoneinfo import ZoneInfo

BOGOTA = ZoneInfo("America/Bogota")


class Clock(Protocol):
    def now(self) -> datetime: ...


class SystemClock:
    def now(self) -> datetime:
        return datetime.now(timezone.utc)


class FixedClock:
    def __init__(self, now: datetime) -> None:
        self._now = now

    def now(self) -> datetime:
        return self._now

    def set(self, now: datetime) -> None:
        self._now = now


def bogota_today(clock: Clock) -> date:
    return clock.now().astimezone(BOGOTA).date()


def term_of(day: date) -> str:
    """Academic term: 'YYYY-1' from January to June, 'YYYY-2' from July to December."""
    return f"{day.year}-{1 if day.month <= 6 else 2}"


def previous_term(term: str) -> str:
    year, half = term.split("-")
    return f"{year}-1" if half == "2" else f"{int(year) - 1}-2"
