"""The one exchange-specific ranked + combined stock universe.

The service reads the SAME NM-14 board the OrderBlock and TradingWatch screens
show, ranks each exchange independently, merges the operator's additional
selections, and persists every ranking and universe snapshot.  It is a reader:
it cannot order, cannot fetch and cannot change a strategy or risk control.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from typing import Any

from .ranking import (
    COMBINED_EXCHANGE,
    COMBINED_METHODOLOGY_NAME,
    COMBINED_METHODOLOGY_VERSION,
    DEFAULT_MIN_MAGNITUDE,
    METHODOLOGY_NAME,
    METHODOLOGY_VERSION,
    SUPPORTED_EXCHANGES,
    CombinedRankingResult,
    eligibility_reason,
    normalize_exchange,
    rank_all,
    rank_combined,
)
from .store import UniverseStore

SOURCE_TOP = "AUTO_TOP_20"
SOURCE_BOTTOM = "AUTO_BOTTOM_20"
SOURCE_USER = "USER_SELECTED"


def _exclusion_from_text(listing: Mapping[str, Any]) -> dict[str, str] | None:
    """One listing's stored reason, split into the code the UI filters on."""

    if listing.get("eligible"):
        return None
    text = str(listing.get("eligibility") or "").strip()
    code, separator, detail = text.partition(":")
    return {
        "instrument_id": str(listing.get("instrument_id") or ""),
        "exchange": normalize_exchange(listing.get("exchange")),
        "symbol": str(listing.get("symbol") or ""),
        "code": code.strip() if separator else "EXCLUDED",
        "detail": detail.strip() if separator else text,
    }


def reconcile_combined(
    ranking: Mapping[str, Any], universe: Mapping[str, Any]
) -> dict[str, Any]:
    """Project an older stored combined ranking onto its current universe.

    Rankings are persisted append-only.  A read must still reconcile the
    company-level exclusion table and the coverage counts when the stored
    payload predates those fields, otherwise the page would show 123 listing
    rows beside a 98-company summary.  Nothing is written here.
    """

    payload = dict(ranking)
    companies = [dict(item) for item in (universe.get("companies") or ())]
    if not companies:
        return payload

    excluded_companies: list[dict[str, Any]] = []
    for company in companies:
        if company.get("eligible"):
            continue
        listings = [dict(item) for item in (company.get("listings") or ())]
        reasons = company.get("exclusion_reasons")
        if not isinstance(reasons, list) or not reasons:
            reasons = [
                reason
                for listing in listings
                if (reason := _exclusion_from_text(listing)) is not None
            ]
        codes = sorted({str(item.get("code") or "EXCLUDED") for item in reasons})
        excluded_companies.append(
            {
                "company_key": company.get("company_key") or "",
                "company_name": company.get("company_name")
                or company.get("symbol")
                or "",
                "symbol": company.get("symbol") or "",
                "instrument_id": company.get("instrument_id") or "",
                "selected_exchange": company.get("selected_exchange") or "",
                "market_data_at": company.get("market_data_at") or "",
                "identity_source": company.get("identity_source") or "",
                "nse": company.get("nse"),
                "bse": company.get("bse"),
                "listings": listings,
                "eligible": False,
                "eligibility": company.get("eligibility") or "",
                "exclusion_codes": codes,
                "exclusion_reasons": reasons,
            }
        )

    listing_exclusions = list(payload.get("excluded") or ())
    company_counts: dict[str, int] = {}
    listing_counts: dict[str, int] = {}
    examples: dict[str, str] = {}
    for company in excluded_companies:
        for code in company.get("exclusion_codes", []):
            company_counts[code] = company_counts.get(code, 0) + 1
    for item in listing_exclusions:
        code = str(item.get("code") or "EXCLUDED")
        listing_counts[code] = listing_counts.get(code, 0) + 1
        examples.setdefault(code, str(item.get("detail") or ""))
    for item in excluded_companies:
        for exclusion_reason in item.get("exclusion_reasons", []):
            examples.setdefault(
                str(exclusion_reason.get("code") or "EXCLUDED"),
                str(exclusion_reason.get("detail") or ""),
            )

    eligible = sum(1 for company in companies if company.get("eligible"))
    listing_count = sum(len(company.get("listings") or ()) for company in companies)
    eligible_listings = sum(
        1
        for company in companies
        for listing in (company.get("listings") or ())
        if listing.get("eligible")
    )
    nse_listings = sum(
        1
        for company in companies
        for listing in (company.get("listings") or ())
        if normalize_exchange(listing.get("exchange")) == "NSE"
    )
    bse_listings = listing_count - nse_listings
    dual_listed = sum(
        1
        for company in companies
        if {
            normalize_exchange(listing.get("exchange"))
            for listing in (company.get("listings") or ())
        }
        >= {"NSE", "BSE"}
    )
    nse_only = sum(
        1
        for company in companies
        if {
            normalize_exchange(listing.get("exchange"))
            for listing in (company.get("listings") or ())
        }
        == {"NSE"}
    )
    selected_sources: dict[str, int] = {}
    for company in companies:
        if not company.get("eligible"):
            continue
        source = normalize_exchange(company.get("selected_exchange"))
        if source:
            selected_sources[source] = selected_sources.get(source, 0) + 1

    coverage = dict(payload.get("coverage") or {})
    coverage.update(
        {
            "companies": len(companies),
            "eligible_companies": eligible,
            "fresh_ranking_eligible_companies": eligible,
            "considered_companies": len(companies),
            "excluded_companies": len(excluded_companies),
            "nse_listings": nse_listings,
            "bse_listings": bse_listings,
            "listing_count": listing_count,
            "eligible_listings": eligible_listings,
            "fresh_ranking_eligible_listings": eligible_listings,
            "listing_observations": listing_count,
            "excluded_listings": len(listing_exclusions),
            "dual_listed_companies": dual_listed,
            "nse_only_companies": nse_only,
            "bse_only_companies": len(companies) - dual_listed - nse_only,
            "selected_sources": dict(sorted(selected_sources.items())),
            "partial_coverage": bool(
                excluded_companies or coverage.get("snapshot_mixed")
            ),
        }
    )
    payload.update(
        {
            "considered": len(companies),
            "eligible": eligible,
            "coverage": coverage,
            "excluded_listing_count": len(listing_exclusions),
            "excluded_companies": excluded_companies,
        }
    )

    report = dict(payload.get("slot_report") or {})
    for side in ("top", "bottom"):
        row = dict(report.get(side) or {})
        if not row:
            continue
        # Older persisted snapshots used the bare word "eligible".  Project the
        # stored explanation onto the current, explicit population name without
        # recalculating or rewriting the snapshot itself.
        reason_text = str(row.get("reason") or "")
        if reason_text:
            reason_text = reason_text.replace(
                "no eligible company", "no fresh ranking-eligible company"
            )
            reason_text = reason_text.replace(
                "eligible companies were available",
                "fresh ranking-eligible companies were available",
            )
            reason_text = reason_text.replace(
                "eligible company was available",
                "fresh ranking-eligible company was available",
            )
            row["reason"] = reason_text
        row.update(
            {
                "considered": len(companies),
                "eligible": eligible,
                "excluded": len(excluded_companies),
                "excluded_listings": len(listing_exclusions),
                "exclusion_counts": dict(sorted(company_counts.items())),
                "exclusion_listing_counts": dict(sorted(listing_counts.items())),
                "exclusion_examples": dict(sorted(examples.items())),
            }
        )
        report[side] = row
    payload["slot_report"] = report
    return payload


@dataclass(frozen=True, slots=True)
class UniverseMember:
    instrument_id: str
    exchange: str
    symbol: str
    name: str
    sources: tuple[str, ...]
    ranking_membership: tuple[Mapping[str, Any], ...]
    score: float | None
    direction: str
    price: float | None
    change_pct: float | None
    market_data_at: str
    order_block_status: str = ""
    order_block_direction: str = ""
    sector: str | None = None
    eligible: bool = True
    eligibility: str = ""

    @property
    def user_selected(self) -> bool:
        return SOURCE_USER in self.sources

    def to_dict(self) -> dict[str, Any]:
        return {
            "instrument_id": self.instrument_id,
            "exchange": self.exchange,
            "symbol": self.symbol,
            "name": self.name,
            "sources": list(self.sources),
            "user_selected": self.user_selected,
            "ranking_membership": [dict(item) for item in self.ranking_membership],
            "score": self.score,
            "direction": self.direction,
            "price": self.price,
            "change_pct": self.change_pct,
            "market_data_at": self.market_data_at,
            "order_block_status": self.order_block_status,
            "order_block_direction": self.order_block_direction,
            "sector": self.sector,
            "eligible": self.eligible,
            "eligibility": self.eligibility,
        }


@dataclass(frozen=True, slots=True)
class UniverseSnapshot:
    exchange: str
    generated_at: str
    members: tuple[UniverseMember, ...]
    auto_members: int
    user_only_members: int
    methodology_version: str = METHODOLOGY_VERSION

    @property
    def snapshot_id(self) -> str:
        return f"uni_{self.exchange}_{self.generated_at}"

    def to_dict(self) -> dict[str, Any]:
        return {
            "exchange": self.exchange,
            "snapshot_id": self.snapshot_id,
            "generated_at": self.generated_at,
            "methodology_version": self.methodology_version,
            "auto_members": self.auto_members,
            "user_only_members": self.user_only_members,
            "member_count": len(self.members),
            "members": [item.to_dict() for item in self.members],
        }


def _float(value: object) -> float | None:
    try:
        parsed = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    return parsed if parsed == parsed else None


class UniverseService:
    """Rank, merge and persist the exchange-specific universes."""

    def __init__(
        self,
        provider: Callable[[], Mapping[str, Any]],
        path: str,
        *,
        clock: Callable[[], datetime] | None = None,
        limit: int = 20,
        min_magnitude: float = DEFAULT_MIN_MAGNITUDE,
    ) -> None:
        self._provider = provider
        self._clock = clock or (lambda: datetime.now(UTC))
        self._limit = max(1, min(int(limit), 100))
        self._min_magnitude = abs(float(min_magnitude))
        self.store = UniverseStore(path, clock=self._clock)

    # -- reads ---------------------------------------------------------------
    def _snapshot(self) -> dict[str, Any]:
        payload = self._provider()
        return dict(payload) if isinstance(payload, Mapping) else {}

    @staticmethod
    def _rows(snapshot: Mapping[str, Any]) -> list[dict[str, Any]]:
        rows = snapshot.get("instruments")
        if not isinstance(rows, Sequence):
            return []
        return [dict(row) for row in rows if isinstance(row, Mapping)]

    def _membership_index(self, exchange: str) -> dict[str, list[dict[str, Any]]]:
        ranking = self.store.latest_ranking(exchange) or {}
        index: dict[str, list[dict[str, Any]]] = {}
        for kind in ("top", "bottom"):
            for position, entry in enumerate(ranking.get(kind) or (), start=1):
                instrument_id = str(entry.get("instrument_id") or "")
                if not instrument_id:
                    continue
                index.setdefault(instrument_id, []).append(
                    {
                        "list": kind,
                        "position": position,
                        "score": entry.get("score"),
                        "run_id": ranking.get("run_id"),
                        "generated_at": ranking.get("generated_at"),
                    }
                )
        return index

    def _build(self, exchange: str, *, now: datetime) -> UniverseSnapshot:
        ranking = self.store.latest_ranking(exchange) or {}
        membership = self._membership_index(exchange)
        members: dict[str, UniverseMember] = {}
        auto = 0
        for kind, source in (("top", SOURCE_TOP), ("bottom", SOURCE_BOTTOM)):
            for entry in ranking.get(kind) or ():
                instrument_id = str(entry.get("instrument_id") or "")
                if not instrument_id or instrument_id in members:
                    continue
                auto += 1
                members[instrument_id] = UniverseMember(
                    instrument_id=instrument_id,
                    exchange=exchange,
                    symbol=str(entry.get("symbol") or ""),
                    name=str(entry.get("name") or entry.get("symbol") or ""),
                    sources=(source,),
                    ranking_membership=tuple(membership.get(instrument_id, ())),
                    score=_float(entry.get("score")),
                    direction=str(entry.get("direction") or ""),
                    price=_float(entry.get("price")),
                    change_pct=_float(entry.get("change_pct")),
                    market_data_at=str(entry.get("market_data_at") or ""),
                    order_block_status=str(entry.get("order_block_status") or ""),
                    order_block_direction=str(entry.get("order_block_direction") or ""),
                    sector=entry.get("sector"),
                )
        user_only = 0
        for selection in self.store.selections(exchange):
            instrument_id = str(selection.get("instrument_id") or "")
            if not instrument_id:
                continue
            existing = members.get(instrument_id)
            if existing is not None:
                members[instrument_id] = replace(
                    existing,
                    sources=tuple(dict.fromkeys((*existing.sources, SOURCE_USER))),
                )
                continue
            user_only += 1
            members[instrument_id] = UniverseMember(
                instrument_id=instrument_id,
                exchange=exchange,
                symbol=str(selection.get("symbol") or ""),
                name=str(selection.get("name") or selection.get("symbol") or ""),
                sources=(SOURCE_USER,),
                ranking_membership=(),
                score=None,
                direction="unranked",
                price=_float(selection.get("price")),
                change_pct=_float(selection.get("change_pct")),
                market_data_at=str(selection.get("as_of") or ""),
                eligible=True,
                eligibility="selected outside the ranked lists",
            )
        ordered = list(members.values())
        return UniverseSnapshot(
            exchange=exchange,
            generated_at=now.isoformat(),
            members=tuple(ordered),
            auto_members=auto,
            user_only_members=user_only,
        )

    def combined(self, exchange: str = "", *, persist: bool = False) -> dict[str, Any]:
        target = normalize_exchange(exchange) if exchange else ""
        exchanges = (target,) if target else SUPPORTED_EXCHANGES
        now = self._clock()
        snapshots = []
        for item in exchanges:
            snapshot = self._build(item, now=now)
            if persist:
                self.store.save_universe(snapshot.to_dict())
            snapshots.append(snapshot.to_dict())
        # The combined universe is already persisted by refresh().  Reuse it
        # so a page read does not re-analyse every stored bar; fall back to one
        # live build only when no combined snapshot exists yet.
        combined_payload = self.store.latest_universe(COMBINED_EXCHANGE)
        if not combined_payload:
            rows = self._rows(self._snapshot())
            combined = rank_combined(
                rows, now=now, limit=self._limit, min_magnitude=self._min_magnitude
            )
            if persist:
                combined_payload = self.store.save_universe(combined.universe())
            else:
                combined_payload = combined.universe()
        return {
            "ok": True,
            "generated_at": now.isoformat(),
            "methodology_version": METHODOLOGY_VERSION,
            "exchanges": snapshots,
            "combined": combined_payload,
        }

    def rankings(self, exchange: str = "") -> dict[str, Any]:
        target = normalize_exchange(exchange) if exchange else ""
        exchanges = (target,) if target else SUPPORTED_EXCHANGES
        out: dict[str, Any] = {}
        for item in exchanges:
            out[item] = self.store.latest_ranking(item) or {
                "exchange": item,
                "top": [],
                "bottom": [],
                "excluded": [],
                "generated_at": "",
                "market_data_at": "",
                "slot_report": {},
            }
        combined = reconcile_combined(
            self.store.latest_ranking(COMBINED_EXCHANGE)
            or {
                "exchange": COMBINED_EXCHANGE,
                "top": [],
                "bottom": [],
                "excluded": [],
                "generated_at": "",
                "market_data_at": "",
                "slot_report": {},
                "coverage": {},
            },
            self.store.latest_universe(COMBINED_EXCHANGE) or {},
        )
        return {
            "ok": True,
            "rankings": out,
            "combined": combined,
            "methodology_version": METHODOLOGY_VERSION,
            "combined_methodology_version": COMBINED_METHODOLOGY_VERSION,
        }

    def status(self) -> dict[str, Any]:
        exchanges: dict[str, Any] = {}
        for item in SUPPORTED_EXCHANGES:
            ranking = self.store.latest_ranking(item)
            universe = self.store.latest_universe(item)
            exchanges[item] = {
                "latest_ranking_at": (ranking or {}).get("generated_at", ""),
                "market_data_at": (ranking or {}).get("market_data_at", ""),
                "top": len((ranking or {}).get("top") or ()),
                "bottom": len((ranking or {}).get("bottom") or ()),
                "excluded": len((ranking or {}).get("excluded") or ()),
                "combined_members": len((universe or {}).get("members") or ()),
                "selections": len(self.store.selections(item)),
                "slot_report": (ranking or {}).get("slot_report") or {},
            }
        combined_universe = self.store.latest_universe(COMBINED_EXCHANGE) or {}
        combined_ranking = reconcile_combined(
            self.store.latest_ranking(COMBINED_EXCHANGE) or {}, combined_universe
        )
        combined_coverage = combined_ranking.get("coverage") or {}
        combined_companies = combined_universe.get("companies") or ()
        # The per-exchange block is a view of the one combined universe, not a
        # second ranking.  Keep its coverage counts on that same basis so the
        # page cannot show 101 + 26 listings and then call the universe 98.
        for item in SUPPORTED_EXCHANGES:
            listings = [
                listing
                for company in combined_companies
                for listing in (company.get("listings") or ())
                if normalize_exchange(listing.get("exchange")) == item
            ]
            covered = [
                company
                for company in combined_companies
                if any(
                    normalize_exchange(listing.get("exchange")) == item
                    for listing in (company.get("listings") or ())
                )
            ]
            exchanges[item].update(
                {
                    "combined_members": len(covered),
                    "combined_listings": len(listings),
                    "combined_eligible_listings": sum(
                        1 for listing in listings if listing.get("eligible")
                    ),
                    "combined_selected_sources": sum(
                        1 for listing in listings if listing.get("selected")
                    ),
                }
            )
        return {
            "ok": True,
            "methodology": METHODOLOGY_NAME,
            "methodology_version": METHODOLOGY_VERSION,
            "combined_methodology": COMBINED_METHODOLOGY_NAME,
            "combined_methodology_version": COMBINED_METHODOLOGY_VERSION,
            "limit": self._limit,
            "min_magnitude": self._min_magnitude,
            "exchanges": exchanges,
            "combined": {
                "latest_ranking_at": combined_ranking.get("generated_at", ""),
                "market_data_at": combined_ranking.get("market_data_at", ""),
                "top": len(combined_ranking.get("top") or ()),
                "bottom": len(combined_ranking.get("bottom") or ()),
                "eligible": combined_ranking.get("eligible", 0),
                "companies": combined_coverage.get("companies", 0),
                "excluded_companies": combined_coverage.get("excluded_companies", 0),
                "excluded_listings": combined_coverage.get("excluded_listings", 0),
                "listing_count": combined_coverage.get("listing_count", 0),
                "eligible_listings": combined_coverage.get("eligible_listings", 0),
                "dual_listed_companies": combined_coverage.get("dual_listed_companies", 0),
                "selected_sources": combined_coverage.get("selected_sources", {}),
                "snapshot_mixed": combined_coverage.get("snapshot_mixed", False),
                "members": len(combined_universe.get("companies") or ()),
                "slot_report": combined_ranking.get("slot_report") or {},
            },
        }

    # -- writes --------------------------------------------------------------
    def refresh(self, *, exchanges: Sequence[str] | None = None) -> dict[str, Any]:
        snapshot = self._snapshot()
        rows = self._rows(snapshot)
        now = self._clock()
        results = rank_all(
            rows, now=now, limit=self._limit, min_magnitude=self._min_magnitude
        )
        wanted = (
            {normalize_exchange(item) for item in exchanges}
            if exchanges
            else set(SUPPORTED_EXCHANGES)
        )
        stored: dict[str, Any] = {}
        universes: list[dict[str, Any]] = []
        for exchange, result in results.items():
            if exchange not in wanted:
                continue
            payload = self.store.save_ranking(result.to_dict())
            stored[exchange] = payload
            snapshot_row = self._build(exchange, now=now)
            universes.append(self.store.save_universe(snapshot_row.to_dict()))
        combined: CombinedRankingResult = rank_combined(
            rows, now=now, limit=self._limit, min_magnitude=self._min_magnitude
        )
        combined_payload = self.store.save_ranking(combined.to_dict())
        combined_universe = self.store.save_universe(combined.universe())
        return {
            "ok": True,
            "generated_at": now.isoformat(),
            "market_data_at": max(
                [
                    *(item.get("market_data_at") or "" for item in stored.values()),
                    combined.market_data_at,
                ],
                default="",
            ),
            "scanned": len(rows),
            "rankings": stored,
            "combined": combined_payload,
            "universes": universes,
            "combined_universe": combined_universe,
            "scan": snapshot.get("scan") or {},
            "coverage": snapshot.get("coverage") or {},
        }

    def select(
        self,
        instrument_id: str,
        *,
        exchange: str = "",
        actor: str = "",
    ) -> dict[str, Any]:
        key = str(instrument_id or "").strip()
        if not key:
            raise ValueError("instrument_id is required")
        snapshot = self._snapshot()
        row = next(
            (
                item
                for item in self._rows(snapshot)
                if str(item.get("instrument_id") or "") == key
            ),
            None,
        )
        target = normalize_exchange(exchange) if exchange else ""
        if row is None:
            raise ValueError(f"unknown or unloaded instrument {key!r}")
        detected = normalize_exchange(row.get("exchange"))
        if target and detected != target:
            raise ValueError(
                f"instrument {key!r} belongs to {detected or 'an unknown exchange'}, not {target}"
            )
        if detected not in SUPPORTED_EXCHANGES:
            raise ValueError(f"instrument {key!r} is not an NSE/BSE instrument")
        now = self._clock()
        selection = {
            "instrument_id": key,
            "exchange": detected,
            "symbol": str(row.get("symbol") or ""),
            "name": str(row.get("name") or row.get("symbol") or ""),
            "price": _float(row.get("last_price")),
            "change_pct": _float(row.get("change_pct")),
            "as_of": str(row.get("as_of") or ""),
            "added_at": now.isoformat(),
            "added_by": str(actor or ""),
            "source": SOURCE_USER,
        }
        self.store.add_selection(selection)
        universe = self.combined(detected, persist=True)["exchanges"][0]
        member = next(
            (item for item in universe["members"] if item["instrument_id"] == key), None
        )
        return {"ok": True, "selection": selection, "member": member, "universe": universe}

    def unselect(self, instrument_id: str) -> dict[str, Any]:
        key = str(instrument_id or "").strip()
        if not key:
            raise ValueError("instrument_id is required")
        existing = self.store.selection(key)
        removed = self.store.remove_selection(key)
        if not removed:
            return {"ok": False, "removed": False, "instrument_id": key}
        exchange = str((existing or {}).get("exchange") or "")
        universe = (
            self.combined(exchange, persist=True)["exchanges"][0] if exchange else None
        )
        return {"ok": True, "removed": True, "instrument_id": key, "universe": universe}

    def search(
        self, query: str = "", *, exchange: str = "", limit: int = 25
    ) -> dict[str, Any]:
        target = normalize_exchange(exchange) if exchange else ""
        needle = str(query or "").strip().lower()
        snapshot = self._snapshot()
        memberships = {
            item: self._membership_index(item) for item in SUPPORTED_EXCHANGES
        }
        selected = {
            str(item.get("instrument_id") or "") for item in self.store.selections()
        }
        now = self._clock()
        rows = []
        for row in self._rows(snapshot):
            row_exchange = normalize_exchange(row.get("exchange"))
            if row_exchange not in SUPPORTED_EXCHANGES:
                continue
            if target and row_exchange != target:
                continue
            symbol = str(row.get("symbol") or "")
            name = str(row.get("name") or "")
            if needle and needle not in symbol.lower() and needle not in name.lower():
                continue
            instrument_id = str(row.get("instrument_id") or "")
            reason = eligibility_reason(row, now=now)
            rows.append(
                {
                    "instrument_id": instrument_id,
                    "exchange": row_exchange,
                    "symbol": symbol,
                    "name": name,
                    "price": _float(row.get("last_price")),
                    "change_pct": _float(row.get("change_pct")),
                    "as_of": row.get("as_of"),
                    "sector": row.get("sector"),
                    "ranking_membership": memberships.get(row_exchange, {}).get(
                        instrument_id, []
                    ),
                    "user_selected": instrument_id in selected,
                    "eligible": reason is None,
                    "eligibility": "" if reason is None else f"{reason[0]}: {reason[1]}",
                }
            )
            if len(rows) >= max(1, min(int(limit), 100)):
                break
        return {"ok": True, "query": query, "exchange": target, "instruments": rows}

    # -- autonomous hand-off --------------------------------------------------
    def eligible_instruments(self, exchange: str) -> list[str]:
        """Stable instrument ids the autonomous engine may evaluate."""

        universe = self.combined(exchange)["exchanges"][0]
        return [
            str(item["instrument_id"])
            for item in universe.get("members") or ()
            if item.get("eligible")
        ]
