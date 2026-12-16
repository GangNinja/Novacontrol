"""Deterministic historical-bar quality and effective-read policy.

Every source record keeps its original OHLCV, provenance and conflict state.
The effective read is a separate, deterministic view:

1. Hard OHLCV/calendar errors are never effective.
2. Identical duplicates collapse to the earliest record at the best source
   precedence; the other records stay in the audit trail.
3. Conflicting duplicates are resolved only when a single record has the best
   source precedence (official exchange bhavcopy over secondary providers).
   Same-precedence conflicts are quarantined and no record is effective.
4. Nothing is deleted: raw rows and their flags are preserved.
"""

from __future__ import annotations

import hashlib
import math
from collections import Counter
from dataclasses import dataclass, replace
from datetime import date, datetime
from enum import StrEnum

from novacontrol.novamarket.forecasting.data_foundation.calendar_service import (
    CalendarCoverageError,
    exchange_for_instrument,
    is_session,
    normalize_exchange,
)


class QualityStatus(StrEnum):
    """Status of one bar in the audit trail."""

    VALID = "valid"
    WARNING = "valid_with_warning"
    INVALID = "invalid"
    QUARANTINED = "quarantined"


HARD_FLAGS: frozenset[str] = frozenset(
    {
        "missing_value",
        "non_finite_value",
        "non_positive_price",
        "high_below_low",
        "open_above_high",
        "open_below_low",
        "close_above_high",
        "close_below_low",
        "negative_volume",
        "non_finite_volume",
        "out_of_calendar",
        "weekend_session",
        "holiday_session",
        "calendar_out_of_coverage",
        "instrument_exchange_mismatch",
    }
)


@dataclass(frozen=True, slots=True)
class HistoricalBarRecord:
    """Source bar with raw values, adjusted values and provenance."""

    instrument_id: str
    exchange: str
    session_date: date
    provider: str
    source_type: str
    retrieved_at: str
    raw_open: float | None
    raw_high: float | None
    raw_low: float | None
    raw_close: float | None
    raw_volume: float | None
    adjusted_open: float | None = None
    adjusted_high: float | None = None
    adjusted_low: float | None = None
    adjusted_close: float | None = None
    adjusted_volume: float | None = None
    adjustment_factor: float = 1.0
    adjustment_provenance: str = ""
    source_url: str = ""
    source_sha256: str = ""
    raw_row_json: str = ""
    quality_status: QualityStatus = QualityStatus.VALID
    quality_flags: tuple[str, ...] = ()
    duplicate_class: str = "unique"
    conflict_class: str = "none"
    effective: bool = True
    effective_reason: str = "single_valid_record"

    def to_dict(self) -> dict[str, object]:
        return {
            "instrument_id": self.instrument_id,
            "exchange": self.exchange,
            "session_date": self.session_date.isoformat(),
            "provider": self.provider,
            "source_type": self.source_type,
            "retrieved_at": self.retrieved_at,
            "raw_open": self.raw_open,
            "raw_high": self.raw_high,
            "raw_low": self.raw_low,
            "raw_close": self.raw_close,
            "raw_volume": self.raw_volume,
            "adjusted_open": self.adjusted_open,
            "adjusted_high": self.adjusted_high,
            "adjusted_low": self.adjusted_low,
            "adjusted_close": self.adjusted_close,
            "adjusted_volume": self.adjusted_volume,
            "adjustment_factor": self.adjustment_factor,
            "adjustment_provenance": self.adjustment_provenance,
            "source_url": self.source_url,
            "source_sha256": self.source_sha256,
            "raw_row_json": self.raw_row_json,
            "quality_status": self.quality_status.value,
            "quality_flags": list(self.quality_flags),
            "duplicate_class": self.duplicate_class,
            "conflict_class": self.conflict_class,
            "effective": self.effective,
            "effective_reason": self.effective_reason,
        }


def validate_ohlcv_values(
    open_price: float | None,
    high: float | None,
    low: float | None,
    close: float | None,
    volume: float | None,
) -> tuple[str, ...]:
    """Return deterministic flag names for one raw OHLCV tuple."""
    values = (open_price, high, low, close, volume)
    flags: set[str] = set()
    if any(value is None for value in values):
        flags.add("missing_value")
        return tuple(sorted(flags))
    numeric = [float(value) for value in values if value is not None]
    if any(not math.isfinite(value) for value in numeric):
        flags.add("non_finite_value")
        return tuple(sorted(flags))
    open_v, high_v, low_v, close_v, volume_v = numeric
    if min(open_v, high_v, low_v, close_v) <= 0.0:
        flags.add("non_positive_price")
    if volume_v < 0.0:
        flags.add("negative_volume")
    if volume_v == 0.0:
        flags.add("zero_volume")
    if high_v < low_v:
        flags.add("high_below_low")
    tolerance = 1e-6 * max(1.0, abs(high_v))
    if open_v > high_v + tolerance:
        flags.add("open_above_high")
    if open_v < low_v - tolerance:
        flags.add("open_below_low")
    if close_v > high_v + tolerance:
        flags.add("close_above_high")
    if close_v < low_v - tolerance:
        flags.add("close_below_low")
    return tuple(sorted(flags))


def classify_record(record: HistoricalBarRecord) -> HistoricalBarRecord:
    """Attach OHLCV, calendar and exchange-mapping flags to one record."""
    flags = set(record.quality_flags)
    flags.update(
        validate_ohlcv_values(
            record.raw_open,
            record.raw_high,
            record.raw_low,
            record.raw_close,
            record.raw_volume,
        )
    )
    if record.adjusted_open is not None:
        flags.update(
            flag
            for flag in validate_ohlcv_values(
                record.adjusted_open,
                record.adjusted_high,
                record.adjusted_low,
                record.adjusted_close,
                record.adjusted_volume,
            )
            if flag not in {"zero_volume", "missing_value"}
        )
    try:
        normalized = normalize_exchange(record.exchange)
        derived = exchange_for_instrument(record.instrument_id)
        if normalized != derived:
            flags.add("instrument_exchange_mismatch")
    except ValueError:
        flags.add("instrument_exchange_mismatch")
        normalized = record.exchange
    if isinstance(record.session_date, datetime) or not isinstance(record.session_date, date):
        flags.add("out_of_calendar")
    else:
        try:
            if not is_session(normalized, record.session_date):
                flags.add("out_of_calendar")
                if record.session_date.weekday() >= 5:
                    flags.add("weekend_session")
                else:
                    flags.add("holiday_session")
        except CalendarCoverageError:
            flags.add("calendar_out_of_coverage")
    hard = bool(flags & HARD_FLAGS)
    if hard:
        status = QualityStatus.INVALID
    elif flags:
        status = QualityStatus.WARNING
    else:
        status = QualityStatus.VALID
    return replace(record, quality_flags=tuple(sorted(flags)), quality_status=status)


def source_precedence(record: HistoricalBarRecord) -> int:
    """Lower rank wins: official exchange bhavcopy, then Yahoo, then fixture."""
    provider = record.provider.strip().lower()
    source_type = record.source_type.strip().lower()
    if source_type == "exchange_bhavcopy" or provider in {
        "official_bhavcopy",
        "nse_bhavcopy",
        "bse_bhavcopy",
    }:
        return 0
    if provider == "yahoo":
        return 1
    if provider == "fixture":
        return 2
    return 50


def _same_ohlcv(left: HistoricalBarRecord, right: HistoricalBarRecord) -> bool:
    pairs = (
        (left.raw_open, right.raw_open),
        (left.raw_high, right.raw_high),
        (left.raw_low, right.raw_low),
        (left.raw_close, right.raw_close),
        (left.raw_volume, right.raw_volume),
    )
    if any(a is None or b is None for a, b in pairs):
        return False
    return all(
        math.isclose(float(a), float(b), rel_tol=1e-9, abs_tol=1e-8)
        for a, b in pairs
        if a is not None and b is not None
    )


def _same_prices(left: HistoricalBarRecord, right: HistoricalBarRecord) -> bool:
    """Compare raw OHLC prices only; used for stale zero-volume detection."""
    pairs = (
        (left.raw_open, right.raw_open),
        (left.raw_high, right.raw_high),
        (left.raw_low, right.raw_low),
        (left.raw_close, right.raw_close),
    )
    if any(a is None or b is None for a, b in pairs):
        return False
    return all(
        math.isclose(float(a), float(b), rel_tol=1e-12, abs_tol=1e-12)
        for a, b in pairs
        if a is not None and b is not None
    )


@dataclass(frozen=True, slots=True)
class EffectiveReadResult:
    """All records (preserved) plus the deterministic effective subset."""

    records: tuple[HistoricalBarRecord, ...]
    summary: dict[str, object]

    @property
    def effective_records(self) -> tuple[HistoricalBarRecord, ...]:
        return tuple(record for record in self.records if record.effective)


def effective_read(
    records: list[HistoricalBarRecord] | tuple[HistoricalBarRecord, ...],
) -> EffectiveReadResult:
    """Classify and resolve duplicate/conflicting bars without deleting rows."""
    classified = [classify_record(record) for record in records]
    result = list(classified)
    groups: dict[tuple[str, date], list[int]] = {}
    for index, record in enumerate(result):
        groups.setdefault((record.instrument_id, record.session_date), []).append(index)

    for indices in groups.values():
        if len(indices) == 1:
            index = indices[0]
            if result[index].quality_status is QualityStatus.INVALID:
                result[index] = replace(
                    result[index],
                    effective=False,
                    effective_reason="invalid_record",
                )
            continue
        valid_indices = [
            index
            for index in indices
            if result[index].quality_status is not QualityStatus.INVALID
        ]
        for index in indices:
            if index not in valid_indices:
                result[index] = replace(
                    result[index],
                    effective=False,
                    effective_reason="invalid_record",
                    duplicate_class="invalid_duplicate",
                )
        if not valid_indices:
            continue
        close_values = [float(result[i].raw_close or 0.0) for i in valid_indices]
        close_tolerance = 1e-6 * max(1.0, max(abs(value) for value in close_values))
        close_conflict = (max(close_values) - min(close_values)) > close_tolerance
        ohlcv_conflict = any(
            not _same_ohlcv(result[valid_indices[0]], result[i])
            for i in valid_indices[1:]
        )
        if close_conflict or ohlcv_conflict:
            conflict_type = "conflicting_close" if close_conflict else "conflicting_ohlcv"
            best_rank = min(source_precedence(result[i]) for i in valid_indices)
            top = [i for i in valid_indices if source_precedence(result[i]) == best_rank]
            if len(top) == 1:
                winner = top[0]
                for i in valid_indices:
                    if i == winner:
                        result[i] = replace(
                            result[i],
                            duplicate_class="conflicting_duplicate",
                            conflict_class="resolved_by_precedence",
                            effective=True,
                            effective_reason=f"precedence:{result[i].provider}",
                            quality_status=QualityStatus.WARNING,
                        )
                    else:
                        result[i] = replace(
                            result[i],
                            duplicate_class="conflicting_duplicate",
                            conflict_class="secondary_conflict",
                            effective=False,
                            effective_reason="lower_precedence_conflict",
                        )
            else:
                for i in valid_indices:
                    result[i] = replace(
                        result[i],
                        duplicate_class="conflicting_duplicate",
                        conflict_class="unresolved_conflict",
                        effective=False,
                        effective_reason="quarantined_conflicting_duplicates",
                        quality_status=QualityStatus.QUARANTINED,
                        quality_flags=tuple(sorted({*result[i].quality_flags, conflict_type})),
                    )
        else:
            winner = min(
                valid_indices,
                key=lambda i: (
                    source_precedence(result[i]),
                    result[i].retrieved_at,
                    i,
                ),
            )
            for i in valid_indices:
                if i == winner:
                    result[i] = replace(
                        result[i],
                        duplicate_class="identical_duplicate",
                        effective=True,
                        effective_reason="earliest_precedence_instance",
                        quality_status=QualityStatus.WARNING
                        if result[i].quality_status is QualityStatus.VALID
                        else result[i].quality_status,
                    )
                else:
                    result[i] = replace(
                        result[i],
                        duplicate_class="identical_duplicate",
                        effective=False,
                        effective_reason="duplicate_superseded",
                    )

    effective_rows = [record for record in result if record.effective]
    summary: dict[str, object] = {
        "input_rows": len(records),
        "effective_rows": len(effective_rows),
        "instruments": len({record.instrument_id for record in effective_rows}),
        "sessions": len({record.session_date for record in effective_rows}),
        "invalid_rows": sum(
            1 for record in result if record.quality_status is QualityStatus.INVALID
        ),
        "warning_rows": sum(
            1 for record in result if record.quality_status is QualityStatus.WARNING
        ),
        "quarantined_rows": sum(
            1 for record in result if record.quality_status is QualityStatus.QUARANTINED
        ),
        "identical_duplicates_superseded": sum(
            1
            for record in result
            if record.duplicate_class == "identical_duplicate" and not record.effective
        ),
        "conflicts_resolved_by_precedence": sum(
            1
            for record in result
            if record.conflict_class == "resolved_by_precedence" and record.effective
        ),
        "conflicts_quarantined": sum(
            1
            for record in result
            if record.conflict_class == "unresolved_conflict"
        ),
    }
    return EffectiveReadResult(records=tuple(result), summary=summary)


def detect_stale_records(
    records: list[HistoricalBarRecord] | tuple[HistoricalBarRecord, ...],
) -> list[dict[str, object]]:
    """Find zero-volume bars that simply repeat prior OHLC or close levels."""
    grouped: dict[str, list[HistoricalBarRecord]] = {}
    for record in records:
        grouped.setdefault(record.instrument_id, []).append(record)
    stale: list[dict[str, object]] = []
    for instrument_id in sorted(grouped):
        series = sorted(grouped[instrument_id], key=lambda item: item.session_date)
        previous: HistoricalBarRecord | None = None
        repeated_close = 0
        previous_close: float | None = None
        for record in series:
            flags: list[str] = []
            volume = record.raw_volume
            close = record.raw_close
            if close is not None and previous_close is not None:
                if math.isclose(close, previous_close, rel_tol=1e-12, abs_tol=1e-12):
                    repeated_close += 1
                else:
                    repeated_close = 0
            else:
                repeated_close = 0
            if volume is not None and volume == 0.0 and previous is not None:
                if _same_prices(previous, record):
                    flags.append("stale_zero_volume")
                if (
                    repeated_close >= 2
                    and close is not None
                    and previous_close is not None
                    and math.isclose(close, previous_close, rel_tol=1e-12, abs_tol=1e-12)
                ):
                    flags.append("stale_repeated_close")
            if flags:
                stale.append(
                    {
                        "instrument_id": instrument_id,
                        "session_date": record.session_date.isoformat(),
                        "flags": flags,
                    }
                )
            previous = record
            previous_close = close if close is not None else previous_close
    return stale


def detect_abnormal_jumps(
    records: list[HistoricalBarRecord] | tuple[HistoricalBarRecord, ...],
    *,
    threshold: float = 0.35,
) -> list[dict[str, object]]:
    """Detect residual adjusted close/open discontinuities above threshold."""
    if not math.isfinite(threshold) or not 0.0 < threshold < 1.0:
        raise ValueError("threshold must be within (0, 1)")
    grouped: dict[str, list[HistoricalBarRecord]] = {}
    for record in records:
        grouped.setdefault(record.instrument_id, []).append(record)
    jumps: list[dict[str, object]] = []
    for instrument_id in sorted(grouped):
        series = sorted(grouped[instrument_id], key=lambda item: item.session_date)
        for index in range(1, len(series)):
            previous, current = series[index - 1], series[index]
            prev_close = previous.adjusted_close or previous.raw_close
            close = current.adjusted_close or current.raw_close
            open_price = current.adjusted_open or current.raw_open
            if prev_close is None or close is None or open_price is None or prev_close <= 0.0:
                continue
            close_return = close / prev_close - 1.0
            open_gap = open_price / prev_close - 1.0
            if abs(close_return) >= threshold or abs(open_gap) >= threshold:
                jumps.append(
                    {
                        "instrument_id": instrument_id,
                        "previous_date": previous.session_date.isoformat(),
                        "session_date": current.session_date.isoformat(),
                        "previous_close": prev_close,
                        "close": close,
                        "open": open_price,
                        "close_return": round(close_return, 6),
                        "open_gap": round(open_gap, 6),
                    }
                )
    return jumps


def assess_quality(
    records: list[HistoricalBarRecord] | tuple[HistoricalBarRecord, ...],
    effective: EffectiveReadResult,
    *,
    jump_threshold: float = 0.35,
) -> dict[str, object]:
    """Summarize hard checks and soft warnings for a record set."""
    classified = list(effective.records)
    effective_records = list(effective.effective_records)
    all_flag_counts = Counter(
        flag for record in classified for flag in record.quality_flags
    )
    effective_flag_counts = Counter(
        flag for record in effective_records for flag in record.quality_flags
    )
    residual_jumps = detect_abnormal_jumps(effective_records, threshold=jump_threshold)
    stale = detect_stale_records(effective_records)
    hard_counts = {
        flag: int(all_flag_counts.get(flag, 0))
        for flag in sorted(HARD_FLAGS)
        if all_flag_counts.get(flag, 0)
    }
    checks = {
        "no_missing_or_non_finite_values": not (
            all_flag_counts.get("missing_value", 0)
            or all_flag_counts.get("non_finite_value", 0)
            or all_flag_counts.get("non_finite_volume", 0)
        ),
        "ohlc_relationships_valid": not any(
            all_flag_counts.get(flag, 0)
            for flag in (
                "non_positive_price",
                "high_below_low",
                "open_above_high",
                "open_below_low",
                "close_above_high",
                "close_below_low",
            )
        ),
        "volumes_non_negative": all_flag_counts.get("negative_volume", 0) == 0,
        "all_sessions_on_verified_calendar": not any(
            all_flag_counts.get(flag, 0)
            for flag in (
                "out_of_calendar",
                "weekend_session",
                "holiday_session",
                "calendar_out_of_coverage",
                "instrument_exchange_mismatch",
            )
        ),
        "no_unresolved_duplicate_conflicts": effective.summary.get(
            "conflicts_quarantined", 0
        )
        == 0,
        "no_stale_zero_volume_rows": len(stale) == 0,
        "no_residual_abnormal_jumps": len(residual_jumps) == 0,
    }
    warning_counts = {
        flag: int(count)
        for flag, count in sorted(all_flag_counts.items())
        if flag not in HARD_FLAGS
    }
    return {
        "rows_total": len(classified),
        "rows_effective": len(effective_records),
        "instruments": len({record.instrument_id for record in effective_records}),
        "sessions": len({record.session_date for record in effective_records}),
        "hard_flag_counts": hard_counts,
        "soft_flag_counts": warning_counts,
        "effective_flag_counts": dict(sorted(effective_flag_counts.items())),
        "duplicate_summary": effective.summary,
        "stale_rows": stale,
        "residual_abnormal_jumps": residual_jumps,
        "jump_threshold": jump_threshold,
        "checks": checks,
        "passed": all(checks.values()),
        "note": (
            "Raw records are preserved; checks apply to the effective read after "
            "calendar, OHLCV, duplicate and conflict validation."
        ),
    }


def canonical_effective_hash(
    records: list[HistoricalBarRecord] | tuple[HistoricalBarRecord, ...],
) -> str:
    """Stable SHA-256 of effective raw and adjusted values plus provenance."""
    ordered = sorted(records, key=lambda record: (record.instrument_id, record.session_date))
    lines: list[str] = []
    for record in ordered:
        raw = (
            f"{float(record.raw_open or 0.0):.8f}|"
            f"{float(record.raw_high or 0.0):.8f}|"
            f"{float(record.raw_low or 0.0):.8f}|"
            f"{float(record.raw_close or 0.0):.8f}|"
            f"{float(record.raw_volume or 0.0):.4f}"
        )
        adjusted = (
            f"{float(record.adjusted_open or 0.0):.8f}|"
            f"{float(record.adjusted_high or 0.0):.8f}|"
            f"{float(record.adjusted_low or 0.0):.8f}|"
            f"{float(record.adjusted_close or 0.0):.8f}|"
            f"{float(record.adjusted_volume or 0.0):.6f}"
        )
        lines.append(
            f"{record.instrument_id}|{record.session_date.isoformat()}|{raw}|{adjusted}|"
            f"{record.adjustment_factor:.10f}|{record.provider}|{record.source_sha256}"
        )
    return hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()


__all__ = [
    "HARD_FLAGS",
    "EffectiveReadResult",
    "HistoricalBarRecord",
    "QualityStatus",
    "assess_quality",
    "canonical_effective_hash",
    "classify_record",
    "detect_abnormal_jumps",
    "detect_stale_records",
    "effective_read",
    "source_precedence",
    "validate_ohlcv_values",
]
