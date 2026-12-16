# DF-6 — UI Automation Control-Type Mapping (identifiers, names, live proof)

Date: 2026-11-28/29. Repository `main` @ `dc01bca`; work uncommitted.
Predecessor: [DF6_UIA_ELEMENT_DISCOVERY_REPORT.md](DF6_UIA_ELEMENT_DISCOVERY_REPORT.md) §8.2.

> **Group 1 is not closed.** This closes one software gap. No requirement row moved.

---

## 1. The gap, stated exactly

Windows reports a control's type as a **number**: the live probe's TextBox reported
`CurrentControlType = 50004`, and the discovery layer stored that as the string
`"50004"`. A request written by a person says `"CheckBox"` or `"Edit"`. The old
comparison was a case-folded string compare, so:

* `control_type="Edit"` never matched a real Edit (`"Edit" != "50004"`);
* the same request matched perfectly against a *simulated* tree that used names;
* an unrecognized identifier could be compared to a name and "almost" match nothing
  in particular, because there was no notion of unknown.

Simulated and live behaviour therefore disagreed, and a human-readable filter was
unreliable against real Windows UIA.

## 2. Implementation — one module, one normalization

`src/novacontrol/desktop/uia_control_types.py` (new, 190 lines) is the only mapping:

| Surface | Meaning |
| --- | --- |
| `CONTROL_TYPE_IDS: dict[int, str]` | `50000 → "Button"` … `50040 → "AppBar"`, all 41 identifiers |
| `CONTROL_TYPES: dict[str, int]` | the inverse view, keyed by the normalized name |
| `control_type_name(value)` | canonical display name; unknown numeric → `"Unknown(50099)"`; `0`/empty → `""` |
| `control_type_key(value)` | matching key (`"checkbox"`); **unknown → `""`** |
| `control_type_id(value)` | the raw identifier, kept as diagnostic metadata |
| `is_known_control_type(value)` | whether the value maps to anything |

Normalization is `[^a-z0-9]` removal + lower-case, so `CheckBox`, `check box`,
`check_box` and `CHECK-BOX` are one key while the display name stays `CheckBox`.

**Unknown identifiers never masquerade.** `control_type_name(50099)` is
`"Unknown(50099)"` and `control_type_key(50099)` is `""`. Because the ranking filter
rejects an element whose key is empty *and* rejects a request whose key is empty, an
unknown type can satisfy no specific request, and two different unknown identifiers
cannot be "the same type" as each other (pinned by
`test_an_unknown_type_does_not_satisfy_another_unknown`).

**Parity is structural, not duplicated.** `UiaElement.__post_init__` normalizes
`control_type` for *every* backend — COM, simulated, or a test fixture — and fills
`control_type_id` from the raw value. There is no second table in the COM backend,
the discovery layer or the controller:

* `ComtypesUiaBackend._describe` keeps passing the raw `CurrentControlType`; the
  element normalizes it and keeps the number in `control_type_id` (also serialized
  in `to_dict()` diagnostics).
* `rank_candidates` compares `control_type_key(element.control_type)` against
  `control_type_key(request.control_type)`, so a request and a provider meet in the
  same comparison whatever spelling each used.
* `ComtypesUiaBackend.resolve` fails closed: a requested type with no key returns no
  elements instead of silently dropping the type condition and matching everything.

Scoring, ownership, containment, authorization and pattern validation were **not
touched**: the mapping changes one filter's comparison, and the additive ranking and
tie-is-ambiguous rule are unchanged.

## 3. Source and validation of the identifiers

The 41 identifiers are the `UIA_*ControlTypeId` constants of the UI Automation API as
exposed by the `UIAutomationCore` typelib on this machine — not values recalled from
documentation. Verified two ways:

1. `test_the_table_matches_the_installed_typelib` (`tests/test_df6_uia_control_types.py`)
   loads the typelib through the same `comtypes.client.GetModule` call the backend
   uses, then asserts **set equality in both directions**:
   `{int(v) for v in UIA_*ControlTypeId} == set(CONTROL_TYPE_IDS)`, count 41, and
   `UIA_<Name>ControlTypeId == id` for every entry. Adding a constant to Windows or
   misspelling a name fails the test.
2. Independent spot check before writing the table:
   `UIA_ButtonControlTypeId = 50000`, `UIA_EditControlTypeId = 50004`,
   `UIA_AppBarControlTypeId = 50040`, 41 `*ControlTypeId` names in `vars(module)`.

The live probe then confirmed the mapping end-to-end: the TextBox's element carries
`control_type: "Edit"` with `control_type_id: 50004`, and the checkbox carries
`"CheckBox"` with `50002`.

## 4. Tests — 18 new, all passing

`tests/test_df6_uia_control_types.py`:

| Test | Proves |
| --- | --- |
| `test_every_identifier_maps_to_its_canonical_name` | all 41 round-trip name → id → key |
| `test_names_are_unique` | no two identifiers share a name |
| `test_the_table_matches_the_installed_typelib` | the table is the platform's table |
| `test_unknown_numeric_identifier_is_explicit` | `Unknown(50099)`, empty key, no match |
| `test_zero_and_empty_are_not_a_control_type` | `0`/`""`/`None` are "no type" |
| `test_case_and_separator_insensitive_matching` | six spellings → `CheckBox`/50002 |
| `test_a_custom_name_is_kept_but_never_matches` | a caller's label is display-only |
| `test_control_types_are_the_inverse_of_the_table` | the inverse view is derived |
| `test_describe_turns_the_numeric_identifier_into_a_canonical_name` | COM path: `50004 → "Edit"`, id kept |
| `test_describe_keeps_an_unknown_identifier_explicit` | COM path: `50099 → Unknown(50099)` |
| `test_simulated_and_com_elements_share_semantics` | COM and simulated agree field for field |
| `test_a_request_type_is_normalized_the_same_way` | request `"check box"` matches `50002` |
| `test_a_human_readable_filter_matches_a_com_backed_checkbox` | `"CheckBox"` selects the 50002 element |
| `test_edit_text_button_and_checkbox_stay_distinct` | Edit/Text/Button/CheckBox each select only their own |
| `test_an_unknown_type_cannot_satisfy_a_specific_request` | unknown element → `NO_MATCH` + `control_type` rejection |
| `test_an_unknown_requested_type_matches_nothing` | an unrecognized request type matches nothing |
| `test_an_unknown_type_does_not_satisfy_another_unknown` | `Unknown(50099)` ≠ `50098` |
| `test_ranking_stays_deterministic_with_unknown_types` | only the CheckBox survives, rejections named |

The COM tests drive `ComtypesUiaBackend._describe` with a fake *element* whose property
surface is the one the backend reads (`CurrentControlType`, `GetRuntimeId`, …); the
pattern/ancestor/owner probes are replaced on the backend instance because they talk
to live COM. That exercises the real normalization code without claiming a live run.

## 5. Live Windows verification (executed)

Harness `tmp/campaign1/verify_mapping_live.py` against the disposable probe
(`tmp/group1/uia_probe_app.ps1`, which gained one **CheckBox** — `chkInclude`,
"Include subfolders" — so the checkbox case could be checked on a real element;
no existing control changed). Read-only: no input is sent.

**13 checks, 13 passed.**

| Check | Evidence |
| --- | --- |
| M1 live Edit reports a name + identifier | `control_type: "Edit"`, `control_type_id: 50004` |
| M2 human-readable `Edit` filter | `unique_match` on `txtMessage` |
| M3 human-readable `CheckBox` filter | `unique_match`, `50002`, `patterns: [InvokePattern, TogglePattern]`, `ancestors: [NovaUiaProbe]` |
| M4 human-readable `Button` filter | `unique_match`, `reasons: [name_exact, control_type_match, pattern:InvokePattern]` |
| M5a types stay distinct | `"Apply"` + `CheckBox` → `no_match` |
| M5b unknown type | `"Frobnicator"` → `no_match` |
| M6a sentence → typed request | name/type/context extracted (`("NovaUiaProbe",)`) |
| M6b producer request reaches the backend | `unique_match` on `chkInclude` (see the integration report) |
| M7 ambiguity non-actionable | `ambiguous`, 2 candidates, `action_parameters: {}` |
| M8 reacquisition is cheaper | see §6 |
| M9 no input | probe counters `keys 0/0`, `mouse 0/0`, `clicks 0/0` |
| C1 cleanup | probe process exited |

Evidence: `docs/evidence/df6_uia_mapping_20261129T000143/evidence_mapping.json`
(sha256 `6ff89d91f3bde22360a441c56544649755f8aab11827e669b08150cebec49c1f`).

## 6. Performance — the second read is now selector-scoped

The previous report listed "two full tree enumerations" as a cost. The
reacquisition pass is now `backend.resolve(target)` (a UIA property condition on the
chosen control's name or automation id, evaluated by the provider) instead of a second
`enumerate_window` (every descendant, described one by one). It is still a **fresh**
read, so stale detection is unchanged: the runtime id, name, pid and window identity
are compared against the selected candidate exactly as before, and any difference is
`STALE`.

Measured on the same live probe, 5 iterations each, medians:

| Strategy | Median | Elements described |
| --- | --- | --- |
| Two full enumerations (previous) | 373.34 ms | 22 (11 per pass, 9-control tree) |
| Enumerate + selector-scoped reacquire (now) | 261.51 ms | 12 |

≈30 % less wall time and 10 fewer elements described on a 9-control window. The gap
grows with tree size, because the second pass no longer costs
`O(descendants)`. The bound is unchanged (`UIA_CALL_TIMEOUT_SECONDS`, 10 s), and a
timeout during reacquisition is still reported as `STALE` with the abandoned-thread
wording; the freshness guarantee was not traded away.

## 7. Limitations

1. A **non-numeric** unknown string is preserved as a display label (`"Frobnicator"`)
   but has no matching key, so it selects nothing. That is deliberate: a caller's
   label is not a control type.
2. `control_type_key` treats a numeric identifier outside the platform table as
   unknown even if a future Windows version adds a type the table lacks — the typelib
   test is what forces the table to keep up.
3. Accessible names are not labels (the probe's TextBox name is `"Message:"`, the
   associated label), so a description should use the accessible name or the
   automation id.
