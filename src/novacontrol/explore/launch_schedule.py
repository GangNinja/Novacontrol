"""Public launch-schedule evidence for a spaceport question.

Search engines often return a schedule page whose dates are rendered by
JavaScript, so the page reader sees only navigation text. Launch Library 2
publishes the same facts as a public JSON API (mission, vehicle, operator,
NET date and status). This adapter turns that response into ONE ordinary
``ResearchSource`` with a Markdown table, so the existing schedule extractor
and answer composer do the rest.

It is a data source, not a second research pipeline: no answer text, no
hard-coded mission, no hard-coded date. If the API is unavailable the caller
keeps its normal search results and abstains when they contain no schedule.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
import json
import re
from typing import cast
from urllib.parse import quote_plus
from urllib.request import Request, urlopen

from novacontrol.explore.models import ResearchSource
from novacontrol.explore.query import _proper_tokens

_API = "https://ll.thespacedevs.com/2.2.0/launch/upcoming/"
_USER_AGENT = "NovaControl-Explore/1.0"
_PLACE_STOPWORDS = frozenset({
    "europe", "european", "space", "centre", "center", "spaceport",
    "rocket", "rockets", "launch", "launches", "mission", "missions",
    "scheduled", "schedule", "next", "upcoming", "days", "day",
})


def launch_place(question: str) -> str:
    """The named spaceport token to ask the public launch catalogue for."""
    tokens = [
        token for token in _proper_tokens(question)
        if token not in _PLACE_STOPWORDS and len(token) > 3
    ]
    if not tokens:
        return ""
    # Prefer the place name over a city when both are present ("Guiana" over
    # "Kourou"); otherwise use the longest distinctive token.
    for preferred in ("guiana", "canaveral", "baikonur", "tanegashima", "wellington"):
        if preferred in tokens:
            return preferred
    return max(tokens, key=len)


def _fetch(place: str, timeout: float) -> dict[str, object]:
    url = f"{_API}?limit=100&search={quote_plus(place)}"
    request = Request(url, headers={"User-Agent": _USER_AGENT, "Accept": "application/json"})
    with urlopen(request, timeout=timeout) as response:
        return cast(
            dict[str, object],
            json.loads(response.read(2_000_000).decode("utf-8", errors="replace")),
        )


def _row(launch: dict[str, object], place: str) -> tuple[str, str] | None:
    pad = cast(dict[str, object], launch.get("pad") or {})
    location = cast(dict[str, object], pad.get("location") or {})
    location_name = str(location.get("name") or "")
    if place.lower() not in location_name.lower():
        return None
    net = str(launch.get("net") or "")
    try:
        when = datetime.fromisoformat(net.replace("Z", "+00:00")).astimezone(UTC)
    except ValueError:
        return None
    precision_data = cast(dict[str, object], launch.get("net_precision") or {})
    precision = str(precision_data.get("name") or "")
    if precision.lower() in {"month", "quarter", "year", "half"}:
        when_text = when.strftime("%B %Y")
    else:
        when_text = when.strftime("%a, %b %d, %Y, %H:%M UTC")
    name = str(launch.get("name") or "").strip()
    rocket_data = cast(dict[str, object], launch.get("rocket") or {})
    configuration = cast(dict[str, object], rocket_data.get("configuration") or {})
    rocket = str(configuration.get("name") or "")
    if "|" in name:
        vehicle, mission = [part.strip() for part in name.split("|", 1)]
    else:
        vehicle, mission = rocket, name
    provider_data = cast(dict[str, object], launch.get("launch_service_provider") or {})
    provider = str(provider_data.get("name") or "")
    status_data = cast(dict[str, object], launch.get("status") or {})
    status = str(status_data.get("name") or "TBD")
    confirmed = status.lower().strip() in {"go", "go for launch"}
    table = (
        f"| {when_text} | {vehicle} \\| {mission} | {provider} | {rocket} | {status} |"
    )
    sentence = (
        f"{mission} ({vehicle}, {provider}) is scheduled for {when_text}. "
        f"Status: {'confirmed' if confirmed else 'tentative'}."
    )
    return table, sentence


async def launch_library_source(
    question: str, *, timeout: float = 2.5
) -> tuple[ResearchSource, ...]:
    """One source of upcoming launches for the question's named spaceport."""
    if not re.search(r"\blaunch(?:es)?\b", question, re.IGNORECASE):
        return ()
    place = launch_place(question)
    if not place:
        return ()
    try:
        payload = await asyncio.wait_for(
            asyncio.to_thread(_fetch, place, timeout), timeout=timeout + 0.2
        )
    except Exception:
        return ()
    results = payload.get("results") if isinstance(payload, dict) else None
    if not isinstance(results, list):
        return ()
    rows = [row for launch in results if isinstance(launch, dict) and (row := _row(launch, place))]
    if not rows:
        return ()
    content = (
        f"Upcoming launches from {place.title()} (Launch Library 2). "
        "Dates are NET targets and can move.\n\n"
        "| When (UTC) | Launch | Provider | Rocket | Status |\n"
        "| --- | --- | --- | --- | --- |\n"
        + "\n".join(table for table, _sentence in rows)
        + "\n\n"
        + "\n".join(sentence for _table, sentence in rows)
    )
    return (
        ResearchSource(
            title=f"Launch Library 2 upcoming launches for {place.title()}",
            url=f"{_API}?search={quote_plus(place)}",
            snippet=f"Upcoming launches from {place.title()} with mission, vehicle, operator and NET date.",
            source_type="reference",
            source_class="reference",
            publisher="thespacedevs.com",
            content=content,
            retrieved_at=datetime.now(UTC).isoformat(),
        ),
    )
