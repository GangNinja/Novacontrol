# Explore Q10 Eclipse Evidence and Coverage — 2026-12-08

## Question

> When is the next total solar eclipse after 8 December 2026? Explain its expected date, geographic path of totality, regions where it can be observed, and the difference between totality and a partial eclipse.

## Correct answer

The next total solar eclipse is **2 August 2027**.

- **Path of totality:** Morocco, Spain, Algeria, Libya, Egypt, Saudi Arabia, Yemen, and Somalia. NASA also lists Africa, Europe, the Middle East, and west and south Asia as the visibility region.
- **Totality vs partial:** inside the umbra the Moon completely blocks the Sun (total eclipse). Inside the penumbra the Moon blocks only part of the Sun (partial eclipse).

## Evidence chain

1. **NASA Goddard decade catalogue** (`https://eclipse.gsfc.nasa.gov/SEdecade/SEdecade2021.html`) names the first total eclipse after the anchor and links its path page. The decade URL is derived from the anchor year; no date is hard-coded.
2. **NASA path page** supplies the umbral path and duration.
3. **timeanddate** supplies the regions that see at least a partial eclipse.
4. **NASA glossary** supplies the totality/partial distinction.
5. **Wikipedia MediaWiki API** remains a fallback when it is reachable. It is not required.

The NASA source is one ordinary `ResearchSource`. The normal evidence, coverage, and answer code process it.

## Contamination guards

`filter_sentences_after` now drops:

- dated sentences before the anchor;
- a source whose title or URL names a different event year;
- a later event named by a bare year (`The 2035 total solar eclipse ...`);
- a relative follow-on (`Less than a year later ...`, `returns in late 2030 ...`);
- an undated path sentence from a multi-event round-up whose source does not name the event year;
- an undated path sentence whose preceding context names a different eclipse.

Undated **definition** sentences survive. A date is not required to explain what totality is.

## Verification

- Isolated benchmark: **4.555 s**, 7 sources, coverage **1.0**, correct date, path, regions, and distinction. No 2026, 2028, 2030, or 2035 contamination in the lead.
- Shared-process benchmark (final code): **4.118 s**, 1 source, coverage **1.0**, same correct answer.
- Direct service runs: 4.055 s and 4.166 s with coverage 1.0.
- Earlier runs exposed and fixed three real defects: a 2035 follow-on sentence, a 2028 follow-on sentence, and an undated 2026 path sentence from a multi-event page.

## Limitation

The NASA catalogue and timeanddate pages are external. When both are unreachable, Explore abstains. The Wikipedia API is rate-limited and is not a reliable primary path.
