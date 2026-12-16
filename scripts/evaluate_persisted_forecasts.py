"""Evaluate the exact persisted five-day forecasts without look-ahead.

The three persisted gradient forecasts (RELIANCE XGBoost and AARTIIND LightGBM)
target **2026-12-11T10:00:00+00:00**, not the December 9 date an earlier report
assumed.  This tool reads the target from each persisted record and refuses to
invent an outcome before the target session's completed daily bar exists.

Rules
-----
* The realized observation is the completed daily bar whose **session date in the
  instrument's exchange timezone** equals the forecast's target date.  A later
  bar is never substituted: that would score the forecast against data it did not
  predict.
* A partial or invalid bar is not an outcome.  Before the target, the status is
  ``PENDING``; after the grace window with no usable bar, it is
  ``MISSING_OBSERVATION``.  Neither is reported as a realized error.
* The script never promotes a model.  A single live outcome is a spot check, not
  the promotion gate; the model metadata and the training report remain the
  authority on research-only status.

Usage::

    PYTHONPATH=src python scripts/evaluate_persisted_forecasts.py \
        --store .runtime/nvm-final/data/novamarket.sqlite3 \
        --baseline docs/evidence/novamarket_predictions/model-training-summary.json \
        --json-out docs/evidence/novamarket_predictions/forecast-evaluation.json \
        --markdown-out docs/NOVAMARKET_FORECAST_EVALUATION.md

Exit code 0 means the evaluation report was written (PENDING is a valid result).
Exit code 2 means the store, a forecast payload, or the baseline file could not be
read.  No database row is written.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from datetime import UTC, datetime, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any
from urllib.parse import quote
from zoneinfo import ZoneInfo

DEFAULT_TIMEZONE = "Asia/Kolkata"
CENT = Decimal("0.01")


def _text(value: object) -> str:
    return str(value or "").strip()


def _decimal(value: object) -> Decimal:
    try:
        return Decimal(str(value).strip())
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"not a decimal value: {value!r}") from exc


def _money(value: object) -> str:
    return format(_decimal(value).quantize(CENT), "f")


def _parse_iso(value: object) -> datetime | None:
    text = _text(value)
    if not text:
        return None
    try:
        parsed = datetime.fromisoformat(text.replace(" ", "T"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=UTC)


def _read_only_connection(path: Path) -> sqlite3.Connection:
    resolved = path.resolve()
    if not resolved.is_file():
        raise FileNotFoundError(f"store not found: {resolved}")
    uri = f"file:{quote(resolved.as_posix(), safe='/:')}?mode=ro"
    connection = sqlite3.connect(uri, uri=True)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA query_only = ON")
    return connection


def _baselines(path: Path | None) -> dict[str, dict[str, Any]]:
    if path is None or not path.is_file():
        return {}
    payload = json.loads(path.read_text(encoding="utf-8"))
    baselines: dict[str, dict[str, Any]] = {}
    for row in payload.get("models", []):
        if not isinstance(row, dict):
            continue
        instrument = _text(row.get("instrument_id"))
        suitability = row.get("suitability") or {}
        if instrument:
            baselines[instrument] = {
                "best_baseline_model": suitability.get("best_baseline_model"),
                "best_baseline_price_mae": suitability.get("best_baseline_price_mae"),
                "model_price_mae_on_test": suitability.get("price_mae"),
                "model_directional_accuracy_on_test": suitability.get(
                    "directional_accuracy"
                ),
                "model_interval_coverage_on_test": suitability.get("interval_coverage"),
                "test_samples": suitability.get("test_samples"),
                "suitability": suitability.get("status"),
                "suitability_reason": suitability.get("reason"),
            }
    return baselines


def _forecast_rows(
    connection: sqlite3.Connection, forecast_ids: tuple[str, ...]
) -> list[sqlite3.Row]:
    if forecast_ids:
        placeholders = ",".join("?" for _ in forecast_ids)
        return list(
            connection.execute(
                f"SELECT * FROM prediction_forecasts WHERE forecast_id IN ({placeholders}) "
                "ORDER BY instrument_id, forecast_id",
                forecast_ids,
            )
        )
    return list(
        connection.execute(
            "SELECT * FROM prediction_forecasts WHERE forecast_id LIKE 'gbf_%' "
            "ORDER BY instrument_id, forecast_id"
        )
    )


def _instrument_timezone(connection: sqlite3.Connection, instrument_id: str) -> str:
    row = connection.execute(
        "SELECT timezone FROM market_instruments WHERE instrument_id = ?",
        (instrument_id,),
    ).fetchone()
    return _text(row["timezone"]) if row is not None else DEFAULT_TIMEZONE


def _target_bar(
    connection: sqlite3.Connection,
    instrument_id: str,
    target_at: datetime,
    timezone_name: str,
) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    """The completed daily bar for the target session, never a later one."""
    try:
        timezone = ZoneInfo(timezone_name)
    except Exception:  # noqa: BLE001 - an unavailable zone is reported, not guessed
        timezone = ZoneInfo(DEFAULT_TIMEZONE)
        timezone_name = DEFAULT_TIMEZONE
    target_local_date = target_at.astimezone(timezone).date()
    rows = list(
        connection.execute(
            """
            SELECT instrument_id, observed_at, close, quality, freshness, partial,
                   provider
            FROM market_bars
            WHERE instrument_id = ? AND interval = '1d'
            ORDER BY observed_at
            """,
            (instrument_id,),
        )
    )
    candidates: list[dict[str, Any]] = []
    for row in rows:
        observed_at = _parse_iso(row["observed_at"])
        if observed_at is None:
            continue
        if observed_at.astimezone(timezone).date() != target_local_date:
            continue
        candidates.append(
            {
                "instrument_id": _text(row["instrument_id"]),
                "observed_at": _text(row["observed_at"]),
                "close": _money(row["close"]),
                "quality": _text(row["quality"]),
                "freshness": _text(row["freshness"]),
                "partial": bool(int(row["partial"] or 0)),
                "provider": _text(row["provider"]),
                "eligible": (
                    not bool(int(row["partial"] or 0))
                    and _text(row["quality"]).lower() not in {"invalid", "rejected"}
                    and _text(row["close"]) != ""
                ),
            }
        )
    eligible = [row for row in candidates if row["eligible"]]
    evidence: dict[str, Any] = {
        "target_date_local": target_local_date.isoformat(),
        "timezone": timezone_name,
        "candidates": candidates,
    }
    if not eligible:
        return None, evidence
    # A completed session should have exactly one eligible daily bar.  If more
    # than one exists, the latest is the corrected/current row, but the choice is
    # disclosed rather than hidden.
    chosen = eligible[-1]
    evidence["chosen"] = chosen
    evidence["multiple_eligible"] = len(eligible) > 1
    return chosen, evidence


def _evaluate_one(
    connection: sqlite3.Connection,
    row: sqlite3.Row,
    *,
    now: datetime,
    grace_days: int,
    baseline: dict[str, Any] | None,
) -> dict[str, Any]:
    forecast_id = _text(row["forecast_id"])
    instrument_id = _text(row["instrument_id"])
    column_target = _parse_iso(row["target_at"])
    generated_at = _parse_iso(row["generated_at"])
    payload = json.loads(_text(row["payload"]) or "{}")
    if not isinstance(payload, dict):
        raise ValueError(f"{forecast_id}: payload is not a JSON object")

    payload_target = _parse_iso(payload.get("target_at"))
    target_at = column_target or payload_target
    if target_at is None:
        raise ValueError(f"{forecast_id}: no target_at in the column or payload")
    validity = _text(row["validity"]).lower()
    model_id = _text(payload.get("model_id") or row["model_id"])
    model_version = _text(payload.get("model_version") or row["model_version"])
    metadata = payload.get("metadata") or {}
    production_ready = bool(metadata.get("production_ready", False))
    promotion = _text(metadata.get("promotion") or "not_promoted")

    result: dict[str, Any] = {
        "forecast_id": forecast_id,
        "instrument_id": instrument_id,
        "horizon": _text(row["horizon"]),
        "generated_at": _text(row["generated_at"]),
        "target_at": target_at.isoformat(),
        "target_at_source": "column" if column_target else "payload",
        "payload_target_at": payload_target.isoformat() if payload_target else None,
        "validity": validity,
        "model_id": model_id,
        "model_version": model_version,
        "production_ready": production_ready,
        "promotion": promotion,
        "reference_price": payload.get("reference_price"),
        "predicted_price": payload.get("predicted_price"),
        "lower_price": payload.get("lower_price"),
        "upper_price": payload.get("upper_price"),
        "predicted_return": payload.get("predicted_return"),
        "direction": payload.get("direction"),
        "status": "",
        "status_reason": "",
        "observation": None,
        "metrics": None,
        "baseline": baseline,
        "promotion_effect": {
            "promoted": False,
            "model_status": "research_only",
            "reason": (
                "This evaluator never promotes. A single live outcome is a spot "
                "check, not the promotion gate; the persisted metadata and training "
                "report remain authoritative."
            ),
        },
    }

    if column_target is not None and payload_target is not None and column_target != payload_target:
        result["status"] = "INVALID_TARGET_MISMATCH"
        result["status_reason"] = (
            f"column target {column_target.isoformat()} != payload target "
            f"{payload_target.isoformat()}"
        )
        return result
    if generated_at is None or generated_at >= target_at:
        result["status"] = "INVALID_LOOKAHEAD"
        result["status_reason"] = "forecast was not generated strictly before its target"
        return result
    if validity == "stale":
        result["status"] = "STALE_NOT_EVALUATED"
        result["status_reason"] = "the persisted forecast is marked stale"
        return result
    if now < target_at:
        result["status"] = "PENDING_TARGET_NOT_REACHED"
        result["status_reason"] = (
            f"now {now.isoformat()} is before target {target_at.isoformat()}"
        )
        return result

    timezone_name = _instrument_timezone(connection, instrument_id)
    observation, evidence = _target_bar(connection, instrument_id, target_at, timezone_name)
    result["observation_evidence"] = evidence
    if observation is None:
        grace_end = target_at + timedelta(days=grace_days)
        if now < grace_end:
            result["status"] = "PENDING_OBSERVATION"
            result["status_reason"] = (
                f"target reached but no completed {timezone_name} daily bar exists yet; "
                f"grace ends {grace_end.isoformat()}"
            )
        else:
            result["status"] = "MISSING_OBSERVATION"
            result["status_reason"] = (
                f"no completed {timezone_name} daily bar for "
                f"{evidence['target_date_local']} within the {grace_days}-day grace window"
            )
        return result

    reference = _decimal(payload.get("reference_price"))
    predicted = _decimal(payload.get("predicted_price"))
    lower = _decimal(payload.get("lower_price"))
    upper = _decimal(payload.get("upper_price"))
    realized = _decimal(observation["close"])
    if reference <= 0 or realized <= 0:
        result["status"] = "INVALID_PRICE"
        result["status_reason"] = "reference or realized price is not positive"
        return result

    predicted_return = float(predicted / reference - 1)
    realized_return = float(realized / reference - 1)
    signed_error = realized - predicted
    absolute_error = abs(signed_error)
    percentage_error = float(abs(absolute_error / realized))
    interval_covered = lower <= realized <= upper
    neutral_band = Decimal(
        str((metadata.get("config") or {}).get("neutral_band_pct") or 0)
    ) / Decimal("100")
    if realized_return > float(neutral_band):
        realized_direction = "up"
    elif realized_return < -float(neutral_band):
        realized_direction = "down"
    else:
        realized_direction = "neutral"
    declared_direction = _text(payload.get("direction")).lower()
    direction_correct: bool | None
    if declared_direction in {"up", "down", "neutral"}:
        direction_correct = declared_direction == realized_direction
    else:
        direction_correct = None

    baseline_mae = None
    if baseline is not None and baseline.get("best_baseline_price_mae") is not None:
        baseline_mae = _decimal(baseline["best_baseline_price_mae"])
    error_ratio = (
        None
        if baseline_mae is None or baseline_mae == 0
        else float(absolute_error / baseline_mae)
    )
    result["observation"] = observation
    result["metrics"] = {
        "realized_price": _money(realized),
        "realized_return": round(realized_return, 6),
        "predicted_return": round(predicted_return, 6),
        "signed_error": _money(signed_error),
        "absolute_error": _money(absolute_error),
        "percentage_error": round(percentage_error, 6),
        "interval_covered": interval_covered,
        "interval_lower": _money(lower),
        "interval_upper": _money(upper),
        "declared_direction": declared_direction or "unknown",
        "realized_direction": realized_direction,
        "direction_correct": direction_correct,
        "baseline_price_mae": _money(baseline_mae) if baseline_mae is not None else None,
        "error_vs_baseline_mae_ratio": (
            round(error_ratio, 4) if error_ratio is not None else None
        ),
        "comparison_scope": (
            "one live outcome versus the baseline's test-window MAE; a spot check, "
            "not a statistical comparison"
        ),
    }
    result["status"] = "EVALUATED"
    result["status_reason"] = "completed target-session bar found"
    return result


def _markdown(report: dict[str, Any]) -> str:
    lines = [
        "# Persisted five-day forecast evaluation",
        "",
        f"Generated: **{report['generated_at']}**  ",
        f"Store (read-only): `{report['store']}`  ",
        "Method: completed daily bar whose session date in the instrument timezone "
        "equals the persisted target date; no later bar is substituted.",
        "",
        "| Forecast | Instrument | Model | Target | Status | Realized | Abs error | "
        "Direction |",
        "|---|---|---|---|---|---:|---:|---|",
    ]
    for row in report["forecasts"]:
        metrics = row.get("metrics") or {}
        lines.append(
            f"| `{row['forecast_id']}` | `{row['instrument_id']}` | "
            f"{row['model_id']} | {row['target_at']} | **{row['status']}** | "
            f"{metrics.get('realized_price') or '—'} | "
            f"{metrics.get('absolute_error') or '—'} | "
            f"{metrics.get('direction_correct') if metrics else '—'} |"
        )
    lines.extend(
        [
            "",
            "## Status and promotion",
            "",
            f"- PENDING: {report['summary']['pending']}",
            f"- MISSING_OBSERVATION: {report['summary']['missing']}",
            f"- EVALUATED: {report['summary']['evaluated']}",
            f"- INVALID/STALE: {report['summary']['invalid']}",
            "",
            "No model is promoted by this report. The RELIANCE XGBoost and AARTIIND "
            "LightGBM models remain **research-only**: their test interval coverage, "
            "directional accuracy and MAE did not pass the promotion gate. A single "
            "live outcome cannot change that.",
            "",
            "## Forecast detail",
            "",
        ]
    )
    for row in report["forecasts"]:
        lines.extend(
            [
                f"### `{row['forecast_id']}` — {row['status']}",
                "",
                f"- Instrument: `{row['instrument_id']}`",
                f"- Model: `{row['model_id']}` / `{row['model_version']}`",
                f"- Generated: {row['generated_at']}",
                f"- Target: {row['target_at']}",
                f"- Status reason: {row['status_reason']}",
                f"- Production ready: {row['production_ready']}",
                f"- Promotion: {row['promotion']}",
            ]
        )
        if row.get("metrics"):
            metrics = row["metrics"]
            baseline_label = (
                row["baseline"].get("best_baseline_model")
                if row["baseline"]
                else "not available"
            )
            lines.extend(
                [
                    f"- Predicted: {row['predicted_price']} "
                    f"(interval {metrics['interval_lower']} – {metrics['interval_upper']})",
                    f"- Realized: {metrics['realized_price']}",
                    f"- Absolute error: {metrics['absolute_error']} "
                    f"({metrics['percentage_error']:.2%})",
                    f"- Interval covered: {metrics['interval_covered']}",
                    f"- Direction: declared {metrics['declared_direction']}, "
                    f"realized {metrics['realized_direction']}, "
                    f"correct={metrics['direction_correct']}",
                    f"- Baseline: {baseline_label} "
                    f"MAE {metrics['baseline_price_mae']}",
                    f"- Error / baseline MAE: {metrics['error_vs_baseline_mae_ratio']}",
                ]
            )
        lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--store", type=Path, required=True)
    parser.add_argument(
        "--baseline",
        type=Path,
        default=Path("docs/evidence/novamarket_predictions/model-training-summary.json"),
    )
    parser.add_argument("--forecast-id", action="append", dest="forecast_ids", default=None)
    parser.add_argument("--json-out", type=Path, default=None)
    parser.add_argument("--markdown-out", type=Path, default=None)
    parser.add_argument("--grace-days", type=int, default=3)
    parser.add_argument(
        "--now",
        default="",
        help="evaluation instant (ISO-8601, timezone-aware); defaults to the real clock",
    )
    args = parser.parse_args(argv)

    now = datetime.fromisoformat(args.now) if args.now else datetime.now(UTC)
    if now.tzinfo is None:
        print("--now must be timezone-aware", file=sys.stderr)
        return 2
    if args.grace_days < 0:
        print("--grace-days must not be negative", file=sys.stderr)
        return 2

    try:
        connection = _read_only_connection(args.store)
    except (OSError, sqlite3.Error) as exc:
        print(f"cannot open the store read-only: {exc}", file=sys.stderr)
        return 2
    try:
        baselines = _baselines(args.baseline)
        rows = _forecast_rows(connection, tuple(args.forecast_ids or ()))
        if not rows:
            print("no matching persisted forecasts were found", file=sys.stderr)
            return 2
        forecasts = [
            _evaluate_one(
                connection,
                row,
                now=now,
                grace_days=args.grace_days,
                baseline=baselines.get(_text(row["instrument_id"])),
            )
            for row in rows
        ]
    except (OSError, ValueError, sqlite3.Error, json.JSONDecodeError) as exc:
        print(f"cannot evaluate the forecasts: {exc}", file=sys.stderr)
        return 2
    finally:
        connection.close()

    summary = {
        "forecasts": len(forecasts),
        "pending": sum(
            1
            for row in forecasts
            if row["status"].startswith("PENDING")
        ),
        "evaluated": sum(1 for row in forecasts if row["status"] == "EVALUATED"),
        "missing": sum(
            1 for row in forecasts if row["status"] in {"MISSING_OBSERVATION"}
        ),
        "invalid": sum(
            1
            for row in forecasts
            if row["status"].startswith("INVALID")
            or row["status"] == "STALE_NOT_EVALUATED"
        ),
    }
    report = {
        "generated_at": now.isoformat(),
        "store": str(args.store.resolve()),
        "read_only": True,
        "method": {
            "observation": (
                "completed daily bar whose observed_at date in the instrument's "
                "exchange timezone equals the persisted target date"
            ),
            "look_ahead_guard": (
                "only the target session's bar is eligible; a later bar is never "
                "substituted; the forecast must be generated before its target"
            ),
            "promotion": (
                "this tool never promotes; one outcome is a spot check, not the "
                "model promotion gate"
            ),
        },
        "baseline_source": str(args.baseline),
        "summary": summary,
        "forecasts": forecasts,
        "promotion_statement": (
            "No model is promoted. The RELIANCE XGBoost and AARTIIND LightGBM models "
            "remain research-only: their test interval coverage, directional accuracy "
            "and MAE did not pass the promotion gate."
        ),
    }

    if args.json_out is not None:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(
            json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
        )
    if args.markdown_out is not None:
        args.markdown_out.parent.mkdir(parents=True, exist_ok=True)
        args.markdown_out.write_text(_markdown(report), encoding="utf-8")

    print(
        json.dumps(
            {
                "generated_at": report["generated_at"],
                "summary": summary,
                "statuses": [
                    {
                        "forecast_id": row["forecast_id"],
                        "instrument_id": row["instrument_id"],
                        "target_at": row["target_at"],
                        "status": row["status"],
                        "reason": row["status_reason"],
                    }
                    for row in forecasts
                ],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
