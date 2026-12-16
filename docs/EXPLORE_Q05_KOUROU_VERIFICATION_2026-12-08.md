# Explore Q05 Kourou Launch Verification — 2026-12-08

## Question

> What rocket launches are currently scheduled from Europe's Guiana Space Centre at Kourou during the next 90 days? List the mission, launch vehicle, scheduled date or window, and whether the date is confirmed or tentative. Include only events supported by verifiable sources.

## Result

The answer now lists three in-window events from the public Launch Library 2 catalogue:

| Mission | Vehicle | Date or window | Status |
|---|---|---|---|
| Metop-SG B1 | Ariane 62 | Fri, 18 Dec 2026, 00:36 UTC | Confirmed |
| IRIDE 1 | Vega-C | December 2026 | Tentative |
| Galileo L15 (FOC FM28 & FM31) | Ariane 62 | February 2027 | Tentative |

The answer marks the confirmed event and both tentative windows. It does not list past launches, undated rows, or events outside the 90-day window.

## Evidence path

`src/novacontrol/explore/launch_schedule.py` reads:

`https://ll.thespacedevs.com/2.2.0/launch/upcoming/?limit=100&search=guiana`

Raw response: `tmp/explore_holdout_defect_closure_2026-12-08/q05_launch_library_response.json`.

The adapter keeps only rows whose pad location contains the named place. It maps `Go` and `Go for Launch` to **confirmed**; every other status is **tentative**. It formats month-precision NET values as a month, not a false exact day. The source is one ordinary `ResearchSource`; the normal schedule extractor, window filter, and coverage code process it.

No mission name or date is hard-coded. The place token comes from the question (`launch_place`).

## Verification

- Direct service runs before the month-window fix: **2.752 s** and **2.729 s**, coverage **1.0**, one confirmed and two tentative events.
- Saved-response replay after the fix: **3 events**, coverage **1.0**, one confirmed (Metop-SG B1) and two tentative (IRIDE 1, Galileo L15). PLATO (March 2027) is outside the 90-day window and is not listed.
- Isolated benchmark run: the API returned HTTP 429 during the run, so that run abstained. This is an external rate limit, not a code failure.
- The answer carries the normal single-source warning: one independent domain (`ll.thespacedevs.com`). The catalogue is authoritative for its own rows, but the answer is not cross-checked against a second independent schedule source.

## Limitation

Launch Library 2 throttles bursts. When it returns 429, Explore abstains instead of inventing a schedule. A later retry succeeds. The answer is therefore **verified with a single-source limitation**, not a two-source confirmation.
