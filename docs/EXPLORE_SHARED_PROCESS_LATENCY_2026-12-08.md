# Explore Shared-Process Latency — 2026-12-08

## Method

- One uvicorn process per shared trial, on a unique loopback port.
- The same 12 holdout questions, in the same order.
- A fresh report cache per trial. No cache warming, no fixture, no reduced evidence.
- Wall-clock time from request start to report.
- Deadline: **5.0 s** per question.

## Isolated process

Final isolated run: **12/12 deadline met**, median **3.572 s**, max **4.555 s**.

| Question | Time |
|---|---:|
| Q01 Suez | 3.800 |
| Q02 lithium-ion | 2.878 |
| Q03 EU AI Act | 3.868 |
| Q04 semiconductor news | 3.049 |
| Q05 Kourou | 4.421 |
| Q06 Arctic sea ice | 2.993 |
| Q07 financial crises | 3.293 |
| Q08 Mekong | 3.936 |
| Q09 databases | 2.648 |
| Q10 eclipse | 4.555 |
| Q11 Channel Tunnel | 3.941 |
| Q12 quantum ocean | 3.344 |

This run had a provider outage: 11 of 12 questions returned zero sources. The timings are valid deadline measurements, but the answers are abstentions. Q10 used the NASA fallback and answered correctly.

## Shared process

| Trial | Median | Max | Deadline misses |
|---|---:|---:|---:|
| 1 | 3.926 | 4.170 | 0/12 |
| 2 | 3.857 | 4.593 | 0/12 |
| 3 (final code) | 3.909 | 4.442 | 0/12 |

All **36** shared queries finished under 5.0 s. No query needed a cache hit.

Q10 shared times: **4.170 / 3.982 / 4.118 s**. Q05 shared times: **4.154 / 4.423 / 4.442 s**.

## What changed

- The NASA eclipse lookup starts **with** the search, not after it, so its slower handshake does not add to the deadline.
- The Launch Library lookup also starts with the search.
- The Wikipedia fallback runs concurrently with the NASA lookup. If NASA succeeds, the Wikipedia task is cancelled.
- The NASA glossary is fetched concurrently and appended to the eclipse source, so the totality/partial distinction does not need a second wait.

## Limitation

The shared trials ran while free search surfaces were intermittent. Several questions returned zero sources and abstained inside the deadline. The latency result is valid; the answer-quality result for those questions is not. Q05 shared runs hit a Launch Library 2 HTTP 429; direct Q05 runs before the throttle succeeded in **2.752 s** and **2.729 s**.
