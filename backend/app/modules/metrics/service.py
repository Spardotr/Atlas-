"""Indicators of the dashboard (HU-24 to HU-27). Only aggregated figures leave this module."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from app.modules.metrics import repository
from app.shared.auth import VICE_DEAN, Actor, require_role
from app.shared.clock import Clock, bogota_today, previous_term, term_of
from app.shared.db import Database

GROWTH_GOAL_PCT = 30.0
VERIFIED_GOAL_PCT = 85.0
AUTHORIZED_GOAL_PCT = 100.0
RESPONSE_GOAL_PCT = 90.0  # KPI-1: answered within 48 hours
KRI1_LIMIT_PCT = 15.0  # KRI 1: alert when more than this share takes longer
RESPONSE_MONTHS = 6
STALE_AFTER = timedelta(days=182)  # six months without updates


def _pct(part: int, whole: int) -> float | None:
    return None if whole == 0 else round(part * 100 / whole, 1)


def last_months(today: date, count: int) -> list[date]:
    """First day of the current month and of the previous ones, oldest first."""
    months = []
    year, month = today.year, today.month
    for _ in range(count):
        months.append(date(year, month, 1))
        year, month = (year - 1, 12) if month == 1 else (year, month - 1)
    return months[::-1]


class MetricsService:
    def __init__(self, db: Database, clock: Clock) -> None:
        self._db = db
        self._clock = clock

    def indicators(self, actor: Actor) -> dict[str, Any]:
        require_role(actor, VICE_DEAN, message="Los indicadores son exclusivos de la Vicedecanatura.")
        current = term_of(bogota_today(self._clock))
        previous = previous_term(current)
        with self._db.connection() as conn:
            per_term = repository.applications_per_term(conn, [current, previous])
            records = repository.record_status(conn, stale_before=self._clock.now() - STALE_AFTER)
            coverage = repository.authorization_coverage(conn, current)  # applications of the current term
            response = repository.response_time_per_month(conn)
        return {
            "application_growth": self._growth(current, previous, per_term),
            "verified_records": {
                "total": records["total"],
                "verified": records["verified"],
                "verified_pct": _pct(records["verified"], records["total"]),
                "goal_pct": VERIFIED_GOAL_PCT,
                "meets_goal": (_pct(records["verified"], records["total"]) or 0) >= VERIFIED_GOAL_PCT,
                "stale_count": records["stale"],
            },
            "authorized_applications": {
                "term": current,
                "total": coverage["total"],
                "authorized": coverage["authorized"],
                "authorized_pct": _pct(coverage["authorized"], coverage["total"]),
                "goal_pct": AUTHORIZED_GOAL_PCT,
                "unauthorized_count": coverage["total"] - coverage["authorized"],
                "alert": coverage["total"] > coverage["authorized"],
            },
            "response_time": {
                "goal_pct": RESPONSE_GOAL_PCT,
                "months": [
                    self._month(month, response.get(month))
                    for month in last_months(bogota_today(self._clock), RESPONSE_MONTHS)
                ],
            },
        }

    @staticmethod
    def _month(month: date, row: dict[str, Any] | None) -> dict[str, Any]:
        """HU-27. Without measured applications there is no percentage: «Sin datos», not 0 %."""
        on_time, late, measured = (row["on_time"], row["late"], row["measured"]) if row else (0, 0, 0)
        return {
            "month": month.strftime("%Y-%m"),
            "measured": measured,
            "on_time_pct": _pct(on_time, measured),
            "late_pct": _pct(late, measured),
            # Compared before rounding: 15.04 % is already more than 15 %.
            "kri1_alert": late * 100 > KRI1_LIMIT_PCT * measured,
        }

    @staticmethod
    def _growth(current: str, previous: str, per_term: dict[str, int]) -> dict[str, Any]:
        now_count, before = per_term.get(current, 0), per_term.get(previous, 0)
        variation = None if before == 0 else round((now_count - before) * 100 / before, 1)
        return {
            "current_term": current,
            "previous_term": previous,
            "current": now_count,
            "previous": before,
            "variation_pct": variation,
            "goal_pct": GROWTH_GOAL_PCT,
            # HU-24: below 30 % shows "Bajo la meta". Without a previous term there is no variation.
            "below_goal": None if variation is None else variation < GROWTH_GOAL_PCT,
        }
