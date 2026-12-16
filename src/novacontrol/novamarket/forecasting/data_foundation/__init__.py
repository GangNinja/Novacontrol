"""Phase 6 historical forecasting data foundation.

Reusable, evidence-oriented components for corporate-action integrity, a
point-in-time instrument universe, verified exchange sessions, deterministic
data quality, and leakage-safe features and labels.
"""

from __future__ import annotations

from novacontrol.novamarket.forecasting.data_foundation.calendar_service import (
    CalendarCoverageError,
    CalendarError,
    SessionCompleteness,
    UnknownExchangeError,
    UnknownSessionError,
    audit_instrument_calendar,
    audit_session_completeness,
    exchange_for_instrument,
    is_session,
    local_session_date,
    next_session,
    previous_session,
    session_lag,
    sessions_between,
    shift_sessions,
)

__all__ = [
    "CalendarCoverageError",
    "CalendarError",
    "SessionCompleteness",
    "UnknownExchangeError",
    "UnknownSessionError",
    "audit_instrument_calendar",
    "audit_session_completeness",
    "exchange_for_instrument",
    "is_session",
    "local_session_date",
    "next_session",
    "previous_session",
    "session_lag",
    "sessions_between",
    "shift_sessions",
]
