# 24 Specification audit

Latest review cycle: 2026-12-02 (section 6). Historical audit date: 2026-10-22. The original audits below were performed by the implementation session. A separate review of specs 08 and 09 was completed for TASK-042 on 2026-10-22; findings and fixes are listed in section 4. Synthetic tests still do not establish real-world diagnostic accuracy (TASK-040).

Finding format: ID → severity → affected requirement → evidence → impact → correction → verification.

## 1 Audits performed

| # | Audit | Method | Result |
|---|---|---|---|
| 1 | Product completeness | master prompt §5-§20 checklist against `requirement-coverage.csv` | all R1 requirements implemented; hardware-dependent items UNEXECUTED; ASIO/ML/signing/licence BLOCKED |
| 2 | Scientific correctness | invariant catalog, independent references, counterexamples | F-17 fixed; INV-001..012 pass |
| 3 | Numerical methods and units | dB references, PSD scaling, calibration direction tests | pass |
| 4 | Sensor accuracy and calibration | calibrator rejection paths, relative-only enforcement, gain validity | pass (software); HQ-04/07 UNEXECUTED |
| 5 | Timing and synchronization | offset/drift/reset/ambiguity/unrelated tests | F-02, F-03 fixed |
| 6 | Diagnostic reasoning validity | ADV-001..010, demo ground truth | F-04, F-05, F-06, F-07, F-08 fixed |
| 7 | Modular architecture | AST dependency test (fails on injected violation); reusable-import test | F-16 fixed |
| 8 | Public interface completeness | 20 schemas, 47 examples, two validators | pass |
| 9 | State machines and concurrency | SM-001/003/004 transition tests; double start/stop; overflow; device loss | F-01 fixed |
| 10 | Data integrity | immutability, checksums, recovery, migration backup, damaged documents | pass |
| 11 | GUI/backend connectivity | feature-wiring matrix; offscreen GUI flow test | F-10, F-11, F-12 fixed |
| 12 | Security and privacy | untrusted-input table; archive attack fixtures; network import review | F-13 fixed |
| 13 | Licensing | dependency inventory from installed metadata; LGPL strategy | open: licence decision (BLOCKED) |
| 14 | Performance feasibility | benchmarks + profiling | F-09 fixed; reference hardware pending |
| 15 | Testing completeness | requirement → test mapping; must-fail per gate | pass; hardware tests UNEXECUTED |
| 16 | Build and deployment readiness | frozen-bundle smoke in a clean environment | Linux pass; F-15 fixed; Windows via CI |
| 17 | Development dependency ordering | milestone/backlog graph | pass |
| 18 | Multi-agent integration readiness | ownership map, contract owner, handoff | pass |

## 2 Findings corrected in this session

| ID | Sev | Req | Evidence | Impact | Correction | Verification |
|---|---|---|---|---|---|---|
| F-01 | High | REQ-ACQ-005 | `test_queue_overflow_*`: 108 544 frames for a 96 000-frame capture | captures longer than requested; timeline wrong | gap fill clamped to the duration in loop and drain | test passes |
| F-02 | High | REQ-SYN-003 | clock-reset fixture: MAD-based test missed the step; implausible drift crashed validation | false synchronization or crash | step detection on window-to-window deltas; drift > 2000 ppm → rejected with a flag | `test_sync_clock_reset_detected` |
| F-03 | Med | REQ-SYN-002 | aligned white-noise correlation 0.50 (half-sample rounding) | coherence underestimated after alignment | fractional-delay alignment; second drift-corrected pass (σ 62 → 2.2 µs) | `test_sync_offset_and_drift_recovered` (corr > 0.95) |
| F-04 | High | REQ-PRN-003 | demo: AC got a *strongly supported* structural path from fan-tone evidence | wrong mechanism attributed | frequency linkage of path evidence to the source's on/off frequencies | demo test asserts AC structural undetermined |
| F-05 | Med | REQ-DX-003 | AC *weakened*: quiet contact channel contradicted the mic effect | a real source down-ranked | contradiction only when no channel of the run shows an effect | demo test |
| F-06 | Med | REQ-DX-005 | PC on/off recommended to "test the AC"; completed tests re-recommended | misleading recommendations | indirect predictions; repeat down-weighting | demo next tests |
| F-07 | Low | REQ-PRN-003 | γ² = 0.06 listed as coherent (n = 58) | noise presented as shared excitation | practical minimum γ² 0.5 | demo evidence review |
| F-08 | Med | REQ-DX-001 | one experiment on two channels counted as two confirmations | inflated strength | independence per run; strong requires 2 runs, or measured repeatability plus a passed ABA check | adversarial + demo tests |
| F-09 | High | REQ-PERF-001 | 600 s × 2 ch analysis peaked at 3.27 GB | out-of-memory on 4 GB machines | block-wise kernels, float32 buffers, chunked passes, 600 s default cap | 0.93 GB; equivalence tests |
| F-10 | Med | REQ-SYN-002 | sync module had no UI/CLI path | backend feature inaccessible | `align_captures`, CLI `align`, GUI Align tab | `test_align_two_independent_devices_via_import` |
| F-11 | Med | REQ-ACQ-012 | no GUI audio import | feature only in CLI | Analysis → Import audio file | wiring matrix |
| F-12 | Low | REQ-REP-002 | clock mappings absent from reports | incomplete methodology | added to Comparisons section | test asserts "Clock mapping" in HTML |
| F-13 | High | REQ-STO-001 | SQLite URI built from raw paths ('#' truncates) | cases unopenable in some Windows profiles | percent-encoded URIs | `test_paths_with_spaces_and_hash` |
| F-14 | Low | REQ-ACQ-015 | demo isolation pads never applied (state overwritten) | demo under-reported isolation effect | SimWorld `pc_isolated` attribute | demo test |
| F-15 | Low | REQ-PKG-002 | bundle included GTK/pandas/lxml (426 MB unpacked) | size | excludes in the spec | rebuild size (final report) |
| F-16 | Med | arch | importer imported `storage` (forbidden direction) | coupling | copy/hash moved to the app | architecture test |
| F-17 | Low | REQ-DSP-003 | dead expression in the Q bandwidth computation | maintainability | rewritten with a comment | Q tests |

## 3 Open findings (accepted or blocked)

| ID | Sev | Description | Disposition |
|---|---|---|---|
| O-01 | High | no hardware qualification | BLOCKED (RISK-001; TASK-022..025) |
| O-02 | High | thresholds validated on synthetic data only | VALIDATION_REQUIRED (TASK-040) |
| O-03 | Med | the original broader specification audit was performed by the implementation session; specs 08 and 09 received separate review | PARTIALLY RESOLVED (TASK-042); broader independent audit remains unperformed |
| O-04 | Med | Windows bundle verified only through CI | see final report; TASK-020 |
| O-05 | Med | long analyses require local spool disk space above 600 s | TASK-012 done; see spec 16 §5 |

## 4 TASK-042 independent review (2026-10-22)

An independent reviewer checked specs 08 and 09 against diagnostic and comparison code and added adversarial tests.

| Finding | Severity | Issue | Correction and verification |
|---|---|---|---|
| R-01 | High | An insignificant generic comparison carrying a procedure run ID could count as an ABA stability check without a completed equipment-state A-B-A run. | Require a completed `equipment_state` run, all three captured steps, matching run/step IDs, the same target state sequence, and unchanged other equipment; adversarial test distinguishes a one-state effect from verified ABA evidence. |
| R-02 | High | Invalid quality flags outside clipping, silence, AGC and calibration mismatch could fail to generate artifact evidence and abstention reasons. | Surface every invalid quality flag as measurement-quality evidence; test non-finite samples. |
| R-03 | Medium | Electrical-hum chain-noise inference did not verify gain and measurement validity across connected/terminated captures. | Check comparability before inference; changed gain or clipping creates NOT COMPARABLE evidence and no chain-noise claim. |
| R-04 | Low | Repeated measured comparisons with zero observed variance could report zero uncertainty. | Document and test the 0.25 dB `u95` floor. |
| O-06 | Low | no screen-reader test | TASK-043 |
| O-07 | Med | Python callback allocation on slow machines | RISK-004, TASK-021 |
| O-08 | Low | very long spectrograms skip samples between frames (display only) | documented in spec 08 |

## 5 Historical scenario walkthroughs

| Scenario | Path | Expected | Verified by | Status |
|---|---|---|---|---|
| Microphone-only | wizard → devices (mic) → baseline → on/off → diagnose | tier 1; relative levels; source supported/strong; no path claims | GUI test, CLI test, adversarial on/off test | PASS (simulated) |
| Calibrated acquisition | calibrator capture → calibrate → assign → analyse | tier 5; dB SPL with uncertainty; gain change → fallback + flag | `test_inv006_*` | PASS (synthetic); HQ-04 UNEXECUTED |
| Contact sensors | mic + pickup → coherence → airborne control → isolation | coherence alone undetermined; airborne control + isolation → structural strong | ADV-003 test, demo | PASS (simulated) |
| Accelerometers | accel channel, calibration in m/s² | tier 3/5; physical only when calibrated | tier test, bridge import test | PASS (software); HQ-07 UNEXECUTED |
| Synchronized capture | two imports → align | mapping with σ; eligibility; ambiguous/unrelated rejected | align test | PASS (synthetic); HQ-05 UNEXECUTED |
| Failed capture | device loss / overflow / cancel | partial kept + flags / gaps / discard | acquisition tests | PASS |
| Invalid calibration | gain mismatch / expired / wrong sensor / relative-only | relative fallback with flags; refusal | calibration tests | PASS |
| Conflicting hypotheses | two sources, residual, unstable ABA | multiple explanations; additional source; run evidence invalidated | ADV-001, instability test, demo | PASS |
| Damaged case files | tampered chunk, broken document, stale lock, crash | detected / unreadable shown / reclaimed / recovered | storage tests | PASS |
| Offline installation | frozen bundle, empty HOME, no network | runs; self-test; demo; GUI | build smoke (Linux) | PASS (Linux); Windows CI |
| Report exports | HTML/PDF/JSON/CSV, redaction | classes visible; redacted; versioned | report test | PASS |

## 6 Independent integration review (2026-12-02)

The coordinator assigned separate storage, lifecycle and branch/GUI workers, then
invoked a fresh integration reviewer. Each substantial repair received review by
someone other than its implementer. New adversarial cases reproduced the reported
defects before repair. The combined local suite passed all 333 cases after the startup/shutdown and
GUI refresh repairs. Remote integration/build gates remain separate; see
`../DELIVERY_STATUS.md` for the exact state.

| ID | Severity | Requirement | Evidence and impact | Correction and verification |
|---|---|---|---|---|
| I-01 | High | REQ-WF-014 | A delayed background job wrote an old investigation's annotation into the newly opened case; timeout could close resources still in use. | Submission barrier plus cancel/drain, refusal of worker self-waits, and preservation of store/lock on timeout; `test_case_lifecycle_regressions.py`. |
| I-02 | High | REQ-ACQ-009 | Pending and concurrent finalization, failed startup and cancellation cleanup could lose ownership or delete files before the writer stopped. | App-owned handles, serialized retryable persistence, and drain-confirmed rollback; lifecycle regressions. |
| I-03 | High | REQ-ACQ-007 | Shutdown during a blocked device-start check marked the session done before a writer subsequently started, permitting evidence deletion and closure of its store. | Startup completion tracking, admission barriers, retryable bounded shutdown and overtaken-output muting; all six deterministic startup/shutdown regressions pass with independent review. |
| I-04 | High | REQ-STO-005/006 | Derived-array paths and recovery journals could reference outside the case; writable archive preflight could normalize evidence before validation. | Confined paths; validate journal ownership/references before file access; read-only preflight; storage regressions. |
| I-05 | High | REQ-STO-001 | Capture replacement could rewrite immutable metadata; an audit-write failure left a persisted record whose importer cleanup deleted its raw files. | Reject duplicate IDs before manifest writes; capture document and audit in one transaction; direct retry and audio/bridge import SQL-failure tests. |
| I-06 | Medium | REQ-STO-005 | A directory named like a partial WAV passed import preflight then broke recovery after installation, leaving an unopenable case. | Per-orphan error containment preserves unexpected entries and records recovery failure; import and repeated-open regressions. |
| I-07 | High | REQ-SYN-002/003 | Clipping, gaps, non-finite samples or invalid flags could authorize coherent evidence. A short overlap still reported positive frequency eligibility with fewer than eight averages. | Raw-channel validity gates and zero-eligibility rejection; 31 alignment/synchronization tests passed, including clean-reference preservation. |
| I-08 | Medium | REQ-SYN-002 | The mapping's valid span could extend beyond the shorter loaded recording; unbounded app loading ignored the recovered PR #8 cap. | Bound to both actual durations and at most 1800 seconds per input; explicit partial-span flag and finite-positive setting validation. |
| I-09 | Medium | REQ-UI-001 | Queued Qt results/errors from a finished job could populate a different or reopened case. Shutdown exceptions still left the Qt close event accepted and hid the window. | Store-identity completion scope, explicit global opt-outs and ignored close event until successful shutdown; 29 offscreen GUI tests passed, including the additional case-refresh repairs below. |
| I-10 | High | REQ-SEC-003 | Runtime dependency audit reported 42 advisories for Pillow 12.3.0. | Regenerated runtime lock with Pillow 13.0.0, reviewed compatibility, reran reports/GUI and audit: no known lock advisories reported. This does not establish exploitability of each historical advisory. |
| I-11 | Medium | REQ-PKG-001/002 | Bundles flattened documentation and omitted README wiki/branding paths; source fingerprint omitted shipped docs. | Preserve the document tree/assets and include them in provenance; four release-metadata tests passed. |
| I-12 | Medium | delivery | Developer wiki publication hid operational failures and had incorrect routes/concurrent update risks. | Authenticated serialized publication, correct source/wiki links, local assets and explicit errors; ten offline Git scenarios passed; actual remote publication pending. |
| I-13 | High | REQ-UI-001 / REQ-WF-014 | Actual GUI inspection showed old tones, quality flags, actionable capture references and a Comparable: yes result still visible after switching to an empty case. Dashboard counts also lagged the current-case summary. | Clear case-specific rendered/actionable state immediately on case change while retaining same-case refresh results and spectrogram attachment; seven widget regressions failed before repair and passed after independent review. |

## 7 Readiness

* Specification complete for R1 scope: **yes**, except items explicitly BLOCKED (licence, signing, ASIO, bridge hardware, ML) and hardware validation (UNEXECUTED).
* Contracts remain single-sourced and generated. Current software verification and unresolved integration gates are recorded in `../DELIVERY_STATUS.md`; historical walkthrough results do not certify a later source revision.
* Implementation readiness for the next session: see `25-implementation-handoff.md`. Remaining work includes current-head CI/integration, hardware qualification, real-world validation, signing/licence (owner) and R2 items. Streamed long analysis is already implemented (TASK-012).
