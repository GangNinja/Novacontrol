"""Date-grouped chronological splits with target-date purge and optional embargo."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime


@dataclass(frozen=True, slots=True)
class SplitSpec:
    """Explicit chronological evaluation boundaries for one horizon."""

    name: str
    horizon_sessions: int
    development_cut_date: date
    holdout_start_date: date
    embargo_sessions: int = 0

    def __post_init__(self) -> None:
        if self.horizon_sessions < 1:
            raise ValueError("horizon_sessions must be positive")
        if self.embargo_sessions < 0:
            raise ValueError("embargo_sessions must be non-negative")
        if self.development_cut_date > self.holdout_start_date:
            raise ValueError("development cut must not be after holdout start")

    def to_dict(self) -> dict[str, object]:
        return {
            "name": self.name,
            "horizon_sessions": self.horizon_sessions,
            "development_cut_date": self.development_cut_date.isoformat(),
            "holdout_start_date": self.holdout_start_date.isoformat(),
            "embargo_sessions": self.embargo_sessions,
        }


def chronological_split_indices(
    origins: Sequence[date],
    targets: Sequence[date],
    *,
    development_cut_date: date,
    holdout_start_date: date,
    embargo_sessions: int = 0,
) -> dict[str, list[int]]:
    """Assign row indices to train/validation/holdout or purge/embargo.

    * train: origin < development_cut and target < development_cut
    * validation: development_cut <= origin < holdout_start and
      target < holdout_start
    * holdout: origin >= holdout_start (its label is retained only when the
      exact target bar exists)
    * purged: a label window crosses a split boundary
    * embargo: first ``embargo_sessions`` origin sessions at validation and
      holdout starts (empty when ``embargo_sessions == 0``)

    All rows sharing an origin date always land in the same group.
    """
    if len(origins) != len(targets):
        raise ValueError("origins and targets must have the same length")
    if embargo_sessions < 0:
        raise ValueError("embargo_sessions must be non-negative")
    if development_cut_date > holdout_start_date:
        raise ValueError("development_cut_date must not be after holdout_start_date")
    normalized_origins: list[date] = []
    normalized_targets: list[date] = []
    for origin, target in zip(origins, targets, strict=True):
        if isinstance(origin, datetime) or isinstance(target, datetime):
            raise TypeError("origins and targets must be datetime.date values")
        if not isinstance(origin, date) or not isinstance(target, date):
            raise TypeError("origins and targets must be datetime.date values")
        if target <= origin:
            raise ValueError("every target date must be strictly after its origin")
        normalized_origins.append(origin)
        normalized_targets.append(target)
    groups: dict[str, list[int]] = {
        "train": [],
        "validation": [],
        "holdout": [],
        "purged": [],
        "embargo": [],
    }
    unique_origins = sorted(set(normalized_origins))
    validation_sessions = [
        day
        for day in unique_origins
        if development_cut_date <= day < holdout_start_date
    ]
    holdout_sessions = [day for day in unique_origins if day >= holdout_start_date]
    embargo_dates = set(validation_sessions[:embargo_sessions]) | set(
        holdout_sessions[:embargo_sessions]
    )
    for index, (origin, target) in enumerate(
        zip(normalized_origins, normalized_targets, strict=True)
    ):
        if origin >= holdout_start_date:
            if origin in embargo_dates:
                groups["embargo"].append(index)
            else:
                groups["holdout"].append(index)
        elif origin >= development_cut_date:
            if origin in embargo_dates:
                groups["embargo"].append(index)
            elif target < holdout_start_date:
                groups["validation"].append(index)
            else:
                groups["purged"].append(index)
        elif target < development_cut_date:
            groups["train"].append(index)
        else:
            groups["purged"].append(index)
    return groups


def split_audit(
    origins: Sequence[date],
    targets: Sequence[date],
    splits: dict[str, list[int]],
    spec: SplitSpec,
) -> dict[str, object]:
    """Verify date grouping, target purge and partition disjointness."""
    def dates_for(indices: Sequence[int]) -> tuple[set[date], set[date]]:
        return (
            {origins[index] for index in indices},
            {targets[index] for index in indices},
        )

    train_origins, train_targets = dates_for(splits.get("train", []))
    val_origins, val_targets = dates_for(splits.get("validation", []))
    hold_origins, hold_targets = dates_for(splits.get("holdout", []))
    all_indices = [index for indices in splits.values() for index in indices]
    date_groups: dict[date, set[str]] = {}
    for name, indices in splits.items():
        for index in indices:
            date_groups.setdefault(origins[index], set()).add(name)
    crossed = sorted(day.isoformat() for day, names in date_groups.items() if len(names) > 1)
    # A split's target dates must not overlap another split's origin dates
    # across the train/validation and validation/holdout boundaries.
    train_target_overlap_validation = sorted(
        day.isoformat() for day in (train_targets & val_origins)
    )
    validation_target_overlap_holdout = sorted(
        day.isoformat() for day in (val_targets & hold_origins)
    )
    checks = {
        "date_groups_never_cross_splits": not crossed,
        "train_targets_purged_before_development_cut": all(
            target < spec.development_cut_date for target in train_targets
        ),
        "validation_targets_purged_before_holdout_start": all(
            target < spec.holdout_start_date for target in val_targets
        ),
        "all_evaluation_targets_after_origins": all(
                            target > origin for origin, target in zip(origins, targets, strict=True)
            ),
        "every_row_assigned_once": len(all_indices) == len(set(all_indices)) == len(origins),
        "no_target_origin_overlap_train_validation": not train_target_overlap_validation,
        "no_target_origin_overlap_validation_holdout": not validation_target_overlap_holdout,
    }
    return {
        "spec": spec.to_dict(),
        "counts": {name: len(indices) for name, indices in splits.items()},
        "date_group_counts": {
            name: len({origins[index] for index in indices})
            for name, indices in splits.items()
        },
        "origin_range": {
            name: {
                "first": (
                    min(origins[index] for index in indices).isoformat() if indices else None
                ),
                "last": (
                    max(origins[index] for index in indices).isoformat() if indices else None
                ),
            }
            for name, indices in splits.items()
        },
        "target_range": {
            name: {
                "first": (
                    min(targets[index] for index in indices).isoformat() if indices else None
                ),
                "last": (
                    max(targets[index] for index in indices).isoformat() if indices else None
                ),
            }
            for name, indices in splits.items()
        },
        "checks": checks,
        "passed": all(checks.values()),
        "dates_crossing_splits": crossed,
        "train_target_origin_overlap": train_target_overlap_validation,
        "validation_target_origin_overlap": validation_target_overlap_holdout,
    }


__all__ = ["SplitSpec", "chronological_split_indices", "split_audit"]
