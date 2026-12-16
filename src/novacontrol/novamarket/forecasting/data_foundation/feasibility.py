"""Feasibility report for point-in-time fundamentals and news.

No integration is enabled.  The report records which official sources expose
publication timestamps and why a trustworthy historical panel is not available
from free, reproducible sources.
"""

from __future__ import annotations

from datetime import UTC, datetime


def build_feasibility_report() -> dict[str, object]:
    """Return the disabled-integration feasibility and coverage report."""
    return {
        "generated_at": datetime.now(UTC).isoformat(),
        "version": "phase7-feasibility-v1",
        "integration_enabled": False,
        "decision": "DISABLED",
        "no_paid_credentials": True,
        "no_scraping_violation": True,
        "feature_names_added": [],
        "fundamentals": {
            "available": False,
            "bulk_point_in_time_available": False,
            "publication_timestamps_available": True,
            "restatement_history_available": "partial",
            "sources": [
                {
                    "name": "NSE financial results",
                    "url": (
                        "https://www.nseindia.com/companies-listing/"
                        "corporate-filings-financial-results"
                    ),
                    "access": "public page; broadcast and revised timestamps shown",
                    "limitation": (
                        "undocumented API date filter is unreliable; no free bulk archive"
                    ),
                },
                {
                    "name": "BSE financial results",
                    "url": "https://www.bseindia.com/corporates/Comp_ResultsNew",
                    "access": "public page and XBRL links",
                    "limitation": "no single original-versus-restated version chain",
                },
                {
                    "name": "NSE Data & Analytics corporate data",
                    "url": (
                        "https://www.nseindia.com/market-data/"
                        "corporate-data-subscription"
                    ),
                    "access": "paid subscription",
                    "limitation": "excluded by the no-paid-services rule",
                },
                {
                    "name": "BSE market data products",
                    "url": "https://www.bseindia.com/marketdata-products",
                    "access": "paid products",
                    "limitation": "excluded by the no-paid-services rule",
                },
            ],
            "limitations": [
                "No free, bulk, point-in-time fundamentals archive with original and "
                "restated versions.",
                "Publication timestamps exist per filing, but reconstructing historical "
                "versions requires manual XBRL diffing.",
                "Using today's values for historical dates would introduce look-ahead bias.",
            ],
        },
        "news": {
            "available": False,
            "original_timestamps_available": "partial",
            "update_timestamps_available": "partial",
            "sources": [
                {
                    "name": "NSE corporate announcements",
                    "url": (
                        "https://www.nseindia.com/companies-listing/"
                        "corporate-filings-announcements"
                    ),
                    "access": "public filings with broadcast timestamps",
                    "limitation": "primary disclosures, not a licensed news archive",
                },
                {
                    "name": "BSE corporate announcements",
                    "url": "https://www.bseindia.com/corporates/ann",
                    "access": "public filings with dissemination timestamps",
                    "limitation": "revision semantics are not a clean structured field",
                },
                {
                    "name": "NSE RSS feeds",
                    "url": "https://www.nseindia.com/rss-feed",
                    "access": "current-day feeds only",
                    "limitation": "no historical archive",
                },
            ],
            "limitations": [
                "No free authoritative historical news archive with original and update "
                "timestamps.",
                "Commercial archives are licensed and excluded.",
                "Exchange filings are usable primary disclosures but are not a general "
                "news sentiment corpus.",
                "Using an article's current updated text at its original date would "
                "introduce look-ahead bias.",
            ],
        },
        "requirements_for_future_integration": [
            "A licensed or official archive with original publication and update timestamps.",
            "A stable instrument/entity mapping keyed by ISIN.",
            "An as-of read that returns only versions available at the origin timestamp.",
            "A leakage audit proving no later revision or article update enters "
            "historical features.",
        ],
        "reasons": [
            "Free official sources do not provide a complete, reproducible point-in-time panel.",
            "The no-paid-services and no-scraping-violation rules exclude the available "
            "commercial archives.",
            "The forecasting dataset therefore remains price/volume-only.",
        ],
    }


__all__ = ["build_feasibility_report"]
