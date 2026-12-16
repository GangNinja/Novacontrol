# NovaMarket — Documentation Recovery Report

**Date:** 7 December 2026
**Scope:** NovaMarket documentation only
**Outcome:** **NOT RECOVERED — no recoverable copy was found.** No missing section was reconstructed or presented as original.

---

## 1. What was overwritten

| Item | Detail |
|---|---|
| File | `docs/NOVAMARKET_FULL_REAL_USER_ACCEPTANCE_2026-12-06.md` |
| Original role | Full real-user acceptance report for 2026-12-06 (sections 1–10; 44/44 primary screens and the supporting evidence narrative) |
| Git state | **Untracked.** It was never committed on `feature/novamarket`. |
| Failure | On 2026-12-07 at approximately **20:27 IST**, while appending a dated addendum, the report was replaced instead of appended to. Sections 1–7 were lost. |
| Current state | The replacement content was moved to `docs/NOVAMARKET_REMEDIATION_ADDENDUM_2026-12-07.md`. The original path no longer exists. |

The addendum preserves the surviving original tail (sections 8–10) verbatim in its appendix. That appendix is the only surviving original text.

---

## 2. Artifacts preserved before and during recovery

| Artifact | SHA-256 | Size | Lines |
|---|---|---:|---:|
| `docs/NOVAMARKET_REMEDIATION_ADDENDUM_2026-12-07.md` | `ef388c373d9cd05ca862f89301051d8d13360080752fcd59ea49f7d14811ebec` | 15,464 B | 249 |
| `.runtime/doc-recovery-2026-12-07/addendum-preserved.md` | `ef388c373d9cd05ca862f89301051d8d13360080752fcd59ea49f7d14811ebec` | 15,464 B | 249 |

The second file is a byte-identical preservation copy made before any further recovery attempt. Neither file was modified after the copy.

Retained evidence that was not part of the report file:

- `docs/evidence/novamarket-final-acceptance-2026-12-06/` — nine before/after screenshots (dashboard, portfolios, Prediction Intelligence, manual trading, modal, instrument picker, mobile).
- `.runtime/nvm-final/final-remediation-after-tests.json` and `.runtime/nvm-final/final-remediation-last.json` — live reconciliation evidence.
- `.runtime/nvm-acceptance/` — disposable-stack workflow and backtest evidence.
- The repository's test, build and API-reference outputs described in the addendum.

---

## 3. Recovery sources inspected

| Source | Method | Result |
|---|---|---|
| Git working tree | `git status --porcelain` (145 entries) | The report is absent; the path is not tracked. |
| Git history | `git log`, `git reflog -8` | No commit ever contained the report. Reflog only shows the five feature commits and old checkouts. |
| Git stash | `git stash list` | Empty. |
| Git dangling objects | `git fsck --lost-found`; every dangling blob tested with `git cat-file -p` for the report title and `44/44 primary screens` | 44 dangling objects; **no** blob contains the report. Nothing was written into `.git/lost-found/other`. |
| Filesystem, project | `find` for `*FULL_REAL_USER_ACCEPTANCE*`; content search for `44/44 primary screens` | Only the addendum and its preservation copy contain the phrase. The original filename exists nowhere under `NovaControl/`. |
| VS Code local history | `%APPDATA%/Roaming/Code/User/History`; searched entries and file contents for the filename and phrase | No entry. The file was written by tooling, not edited in VS Code, so no Timeline copy exists. |
| Windows temporary files | `%LOCALAPPDATA%/Temp`; content search | No match. |
| Freebuff application data | `%APPDATA%/Roaming/Freebuff`; content search (binary-safe) | No match. Chat text is stored remotely; no local copy of the report was found. |
| OneDrive version history | Opened `https://onedrive.live.com/` in the packaged browser | Redirected to the Microsoft 365 marketing page — the browser profile is **not signed in**, so version history could not be reached. Local OneDrive metadata does not expose file contents. |
| OneDrive local folder | Project and parent folder inspection | Only the current addendum exists; no conflict copy, `.bak`, or previous-version file. |
| Recycle Bin / deleted-file recovery | Not attempted programmatically | The overwrite was an in-place write, not a delete; a Recycle Bin copy is unlikely. Not claimed as checked. |

**Conclusion:** no candidate containing original sections 1–7 was found. Recovery was stopped at this point, as required. No text was invented to fill the gap.

---

## 4. What remains unrecoverable

- **Sections 1–7 of the original report**, including:
  - the acceptance scope, environment and method;
  - the 44/44 primary-screen results;
  - the per-surface PASS/PARTIAL observations;
  - the workflow matrix and any screenshots referenced outside the nine retained files;
  - the original findings that preceded the financial reconciliation and limitations sections.
- Any wording in the surviving sections that was not copied into the addendum appendix.

The addendum's appendix is **not** a reconstruction. It is a verbatim copy of the tail that survived the overwrite, and it is labelled as such.

---

## 5. Remaining operator action (only if the original is still wanted)

OneDrive may still hold a server-side version of the file, because the file lived under `OneDrive/Desktop` and was synced:

1. In **File Explorer**, right-click `NovaMarket\docs\NOVAMARKET_REMEDIATION_ADDENDUM_2026-12-07.md` (the file retained the item identity when it was renamed).
2. Choose **Version history** (or **Show more options → Version history**).
3. Look for a version dated **2026-12-07 before 20:27 IST** or **2026-12-06** whose size is larger than 15,464 bytes.
4. **Restore as a copy**, not in place. Save it as `docs/NOVAMARKET_FULL_REAL_USER_ACCEPTANCE_2026-12-06.recovered.md`.
5. Check that it contains headings for sections 1–7 and the original 44/44 screen table before treating it as recovered.
6. Only then merge the addendum appendix into the recovered report, with a provenance note.

If File Explorer offers no earlier version, the original is unrecoverable through this environment. Do not reconstruct it from memory.

---

## 6. Provenance statement

- The addendum was produced during the 2026-12-07 remediation and is **not** a recovered original.
- Its appendix is the only text that survived from the 2026-12-06 report.
- No historical section was recreated, paraphrased into an original voice, or back-dated.
- Git history was not rewritten, and nothing was committed, pushed or stashed.
