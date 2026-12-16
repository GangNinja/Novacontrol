"""Offline, deterministic benchmark for the Explore research relevance path.

Usage (from the repository root):

    PYTHONPATH=src python scripts/explore_benchmark.py
    PYTHONPATH=src python scripts/explore_benchmark.py --json out.json
    PYTHONPATH=src python scripts/explore_benchmark.py --baseline

The candidate pages are manually labelled fixtures in
``tests/fixtures/explore_benchmark.json``. They deliberately include
keyword-overlap distractors (cricket for a trade agreement, East Pakistan
history for a current story, a snake for Python). This measures the ranking and
answer-composition logic without making 60 live web requests, so it is
repeatable and does not depend on a search engine's current index. Live
retrieval is checked separately for the reproduced Bangladesh–Pakistan query.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import math
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "explore_benchmark.json"
K = 3


def _baseline_module():
    """Load the pre-remediation query module from HEAD without changing the tree."""
    source = subprocess.check_output(
        ["git", "show", "HEAD:src/novacontrol/explore/query.py"],
        cwd=ROOT,
        text=True,
        encoding="utf-8",
    )
    handle = tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8")
    try:
        handle.write(source)
        handle.close()
        spec = importlib.util.spec_from_file_location("explore_query_baseline", handle.name)
        assert spec and spec.loader
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        return module
    finally:
        Path(handle.name).unlink(missing_ok=True)


def _query_module():
    from novacontrol.explore import query

    return query


def _rank(case: dict[str, Any], module, *, baseline: bool) -> list[dict[str, Any]]:
    scored = []
    for candidate in case["candidates"]:
        title = candidate["title"]
        snippet = candidate["snippet"]
        url = candidate["url"]
        if not module.is_relevant(title, snippet, url, case["query"]):
            continue
        if not baseline and hasattr(module, "is_directly_relevant"):
            if not module.is_directly_relevant(title, snippet, url, case["query"]):
                continue
        scored.append(
            {
                **candidate,
                "score": module.relevance_score(title, snippet, url, case["query"]),
            }
        )
    scored.sort(key=lambda item: item["score"], reverse=True)
    # Match the production relevance cutoff: a candidate must score at least
    # half of the leader (absolute floor 1.0). Without this the benchmark would
    # credit the selector for padding a report with weak background pages that
    # ExploreService would never ship.
    if scored:
        floor = max(1.0, 0.5 * scored[0]["score"])
        scored = [item for item in scored if item["score"] >= floor]
    return scored[:K]


def _case_metrics(
    case: dict[str, Any], ranked: list[dict[str, Any]], *, baseline: bool
) -> dict[str, Any]:
    relevant_total = sum(1 for c in case["candidates"] if c["relevant"])
    selected = len(ranked)
    selected_relevant = sum(1 for c in ranked if c["relevant"])
    first_relevant = next((i + 1 for i, c in enumerate(ranked) if c["relevant"]), None)
    precision = selected_relevant / selected if selected else 0.0
    recall = selected_relevant / relevant_total if relevant_total else None
    coverage = selected_relevant / relevant_total if relevant_total else None
    irrelevant = (selected - selected_relevant) / selected if selected else 0.0
    if relevant_total:
        # Binary nDCG over the labelled positives in the candidate pool, using
        # the selected order. This is the standard definition and keeps the
        # denominator independent of the selector being measured.
        dcg = sum(
            (1.0 if item["relevant"] else 0.0) / math.log2(index + 2)
            for index, item in enumerate(ranked[:5])
        )
        ideal_hits = min(5, relevant_total)
        idcg = sum(1.0 / math.log2(index + 2) for index in range(ideal_hits))
        ndcg = dcg / idcg if idcg else 0.0
    else:
        ndcg = None
    abstained = selected == 0
    abstention_ok = None
    if case["abstain_required"]:
        abstention_ok = abstained
    return {
        "id": case["id"],
        "category": case["category"],
        "selected": [c["title"] for c in ranked],
        "selected_relevant": selected_relevant,
        "relevant_total": relevant_total,
        "precision": precision,
        "recall": recall,
        "coverage": coverage,
        "mrr": (1.0 / first_relevant) if first_relevant else 0.0,
        "ndcg": ndcg,
        "irrelevant_rate": irrelevant,
        "abstained": abstained,
        "abstention_ok": abstention_ok,
    }


def _answer_metrics(case: dict[str, Any], ranked: list[dict[str, Any]]) -> dict[str, Any]:
    from novacontrol.explore.models import ResearchSource
    from novacontrol.explore.query import parse_query
    from novacontrol.explore.synthesizer import synthesize_answer

    if not ranked:
        return {
            "answer": "",
            "expected_term_rate": 0.0,
            "misleading_terms": [],
            "citation_markers": 0,
            "claims": 0,
            "citation_coverage": 1.0,
        }
    sources = tuple(
        ResearchSource(
            title=item["title"],
            url=item["url"],
            snippet=item["snippet"],
            source_type=item["source_type"],
        )
        for item in ranked
    )
    frame = parse_query(case["query"])
    answer = synthesize_answer(case["query"], frame, sources, question=case["query"])
    normalized = answer.lower()
    expected = [term.lower() for term in case["expected_answer_terms"]]
    hits = sum(1 for term in expected if term in normalized)
    misleading = [term for term in case["misleading_terms"] if term.lower() in normalized]
    claims = [
        line.lstrip("• ").strip()
        for line in answer.splitlines()
        if line.strip()
        and not line.startswith("**")
        and not line.startswith("Sources:")
        and len(line.strip()) > 30
    ]
    cited = sum(1 for line in claims if re.search(r"\[\d+\]", line))
    return {
        "answer": answer,
        "expected_term_rate": hits / len(expected) if expected else 1.0,
        "misleading_terms": misleading,
        "citation_markers": cited,
        "claims": len(claims),
        "citation_coverage": cited / len(claims) if claims else 1.0,
    }


def evaluate(*, baseline: bool) -> dict[str, Any]:
    data = json.loads(FIXTURE.read_text(encoding="utf-8"))
    module = _baseline_module() if baseline else _query_module()
    rows = []
    answers = []
    for case in data["cases"]:
        ranked = _rank(case, module, baseline=baseline)
        row = _case_metrics(case, ranked, baseline=baseline)
        answer = _answer_metrics(case, ranked)
        row.update(answer)
        rows.append(row)
        answers.append(answer)

    retrieval = [r for r in rows if r["relevant_total"]]
    abstention = [r for r in rows if r["abstention_ok"] is not None]
    summary = {
        "mode": "baseline" if baseline else "current",
        "cases": len(rows),
        "retrieval_cases": len(retrieval),
        "mean_precision_at_3": sum(r["precision"] for r in retrieval) / len(retrieval),
        "mean_recall_at_3": sum(r["recall"] for r in retrieval) / len(retrieval),
        "mean_mrr": sum(r["mrr"] for r in retrieval) / len(retrieval),
        "mean_ndcg_at_3": sum(r["ndcg"] for r in retrieval) / len(retrieval),
        "mean_relevant_coverage": sum(r["coverage"] for r in retrieval) / len(retrieval),
        "mean_irrelevant_result_rate": sum(r["irrelevant_rate"] for r in rows) / len(rows),
        "cases_with_any_irrelevant_top3": sum(1 for r in rows if r["irrelevant_rate"] > 0),
        "abstention_cases": len(abstention),
        "abstention_accuracy": (
            sum(1 for r in abstention if r["abstention_ok"]) / len(abstention)
            if abstention
            else None
        ),
        "mean_expected_answer_term_rate": sum(r["expected_term_rate"] for r in rows) / len(rows),
        "answer_misleading_case_count": sum(1 for r in rows if r["misleading_terms"]),
        "mean_citation_coverage": sum(r["citation_coverage"] for r in rows) / len(rows),
    }
    by_category: dict[str, dict[str, float]] = {}
    for category in sorted({r["category"] for r in rows}):
        subset = [r for r in rows if r["category"] == category]
        by_category[category] = {
            "cases": len(subset),
            "precision": sum(r["precision"] for r in subset) / len(subset),
            "irrelevant_rate": sum(r["irrelevant_rate"] for r in subset) / len(subset),
        }
    summary["by_category"] = by_category
    summary["failures"] = [
        {
            "id": r["id"],
            "category": r["category"],
            "selected": r["selected"],
            "relevant_total": r["relevant_total"],
            "misleading_answer_terms": r["misleading_terms"],
            "abstention_ok": r["abstention_ok"],
        }
        for r in rows
        if r["irrelevant_rate"] > 0
        or (r["abstention_ok"] is False)
        or r["misleading_terms"]
    ]
    return {"summary": summary, "rows": rows}


# ────────────────────────────────────────────────────────────
# Live end-to-end latency (real providers, real pages)
# ────────────────────────────────────────────────────────────

LATENCY_MATRIX: tuple[dict[str, str], ...] = (
    {"id": "bd-pk-trade", "category": "current news", "query": "Bangladesh, Pakistan agree to trade essential goods"},
    {"id": "in-cn-talks", "category": "international relations", "query": "India China border talks latest round"},
    {"id": "ai-release", "category": "technology news", "query": "OpenAI new model release this week"},
    {"id": "py-gc", "category": "programming", "query": "how does garbage collection work in Python"},
    {"id": "aurora", "category": "general factual", "query": "what causes the northern lights"},
    {"id": "unesco-italy", "category": "named entities", "query": "UNESCO world heritage sites in Italy"},
    {"id": "berlin-wall", "category": "historical", "query": "why did the Berlin Wall fall in 1989"},
    {"id": "canberra", "category": "multi-part", "query": "what is the capital of Australia and when was it founded"},
    {"id": "mercury", "category": "ambiguous", "query": "mercury"},
    {"id": "insufficient", "category": "insufficient evidence", "query": "the 2042 Orbital Kestrel treaty signatories"},
)


def _percentile(values: list[float], percent: float) -> float:
    """Nearest-rank percentile over a small sample (the standard definition)."""
    if not values:
        return 0.0
    ordered = sorted(values)
    rank = max(1, math.ceil(percent / 100.0 * len(ordered)))
    return ordered[min(rank, len(ordered)) - 1]


def _latency_summary(rows: list[dict[str, Any]], phase: str) -> dict[str, Any]:
    totals = [row[f"{phase}_seconds"] for row in rows]
    stages = ("planning", "search", "retrieval", "synthesis")
    stage_p50: dict[str, float] = {}
    for stage in stages:
        samples = [
            float(row.get("timings", {}).get(stage, 0.0) or 0.0) for row in rows
        ]
        stage_p50[stage] = round(_percentile(samples, 50), 3)
    return {
        "count": len(totals),
        "p50": round(_percentile(totals, 50), 3),
        "p95": round(_percentile(totals, 95), 3),
        "p99": round(_percentile(totals, 99), 3),
        "max": round(max(totals), 3) if totals else 0.0,
        "min": round(min(totals), 3) if totals else 0.0,
        "over_deadline": sum(1 for value in totals if value > 5.0),
        "stage_p50": stage_p50,
    }


async def _live_latency(cases: tuple[dict[str, str], ...]) -> dict[str, Any]:
    """Run each case cold (new service) then warm (cached report) live.

    Cold = the first request after the service and its caches were created.
    Warm = the same question immediately after; it is served by the report cache.
    Only the cold phase exercises retrieval, so only it can prove the 5s ceiling.
    """
    from novacontrol.explore.models import ExploreRequest
    from novacontrol.explore.service import ExploreService

    # ONE service for the whole matrix, exactly like the running app: its search
    # cache and provider cooldowns are shared across questions.
    service = ExploreService()
    rows: list[dict[str, Any]] = []
    for case in cases:
        cold_started = time.perf_counter()
        report = await service.research(
            ExploreRequest(case["query"], include_videos=True, max_sources=6, max_videos=5)
        )
        cold_seconds = time.perf_counter() - cold_started
        warm_started = time.perf_counter()
        await service.research(
            ExploreRequest(case["query"], include_videos=True, max_sources=6, max_videos=5)
        )
        warm_seconds = time.perf_counter() - warm_started
        verification = dict(report.verification)
        rows.append(
            {
                "id": case["id"],
                "category": case["category"],
                "query": case["query"],
                "cold_seconds": cold_seconds,
                "warm_seconds": warm_seconds,
                "timings": verification.get("timings", {}),
                "deadline_met": verification.get("deadline_met"),
                "sources": len(report.sources),
                "pages_read": verification.get("timings", {}).get("retrieval") is not None,
                "answer_chars": len(report.answer),
                "partial": any("Partial answer" in warning for warning in report.warnings),
                "cricket_or_history_leak": any(
                    token in report.answer.lower()
                    for token in ("cricket", "asia cup", "1971")
                ) if case["id"] == "bd-pk-trade" else None,
                "warnings": list(report.warnings),
            }
        )
        print(
            f"{case['id']:<14} cold={cold_seconds:5.2f}s warm={warm_seconds:5.3f}s "
            f"sources={len(report.sources)} answer={len(report.answer)}ch",
            file=sys.stderr,
        )
    return {
        "matrix": [case["id"] for case in cases],
        "cold": _latency_summary(rows, "cold"),
        "warm": _latency_summary(rows, "warm"),
        "rows": rows,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--baseline", action="store_true", help="evaluate HEAD's pre-fix query logic")
    parser.add_argument("--json", type=Path, default=None)
    parser.add_argument("--verbose", action="store_true")
    parser.add_argument("--latency", action="store_true", help="live end-to-end latency across query categories")
    parser.add_argument("--latency-json", type=Path, default=None)
    args = parser.parse_args()

    if args.latency:
        import asyncio

        result = asyncio.run(_live_latency(LATENCY_MATRIX))
        print(json.dumps({"cold": result["cold"], "warm": result["warm"]}, indent=2))
        if args.latency_json:
            args.latency_json.parent.mkdir(parents=True, exist_ok=True)
            args.latency_json.write_text(json.dumps(result, indent=2, default=str), encoding="utf-8")
        return 0

    result = evaluate(baseline=args.baseline)
    print(json.dumps(result["summary"], indent=2))
    if args.verbose:
        for row in result["rows"]:
            print(
                f"{row['id']:<30} p={row['precision']:.2f} "
                f"irrel={row['irrelevant_rate']:.2f} selected={row['selected']}"
            )
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(result, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
