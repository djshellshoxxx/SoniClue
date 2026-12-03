# Delivery coordination

## Verified engineering checkpoint — 2026-12-02 (Pacific)

Repository: `djshellshoxxx/SoniClue`. Starting main revision:
`110eec6753400c214b26787f5a7ae51e80b757eb`.
The published integration candidate reuses `claude/relaxed-pasteur-x7uju6` /
[PR #8](https://github.com/djshellshoxxx/SoniClue/pull/8). Application commit
`f57a0a0d1b9cdcf9bb7004faca7cd951d70d2da8` preserves the original PR #8, #9 and
#11 heads as parents. Its tree `64b6269dc0f870eddb3f757135e5b4b64d2a77db` exactly
matches the tested local source. PR #9 and #11 are closed as consolidated;
their branches remain intact. Later changes to this checkpoint are ledger-only.
The live merge and current-head CI status are maintained on PR #8. No new feature scope,
public schema, diagnostic threshold or hardware qualification was introduced.

Acceptance: reproduce material defects, repair them, obtain independent review,
run the integrated tests and contract checks, then require Linux/Windows CI and
standalone-build gates on the published candidate before merging. Keep main
stable and preserve the history and useful content of the existing branches.

## Engineering ledger

The authoritative product backlog is [backlog.csv](specs/matrices/backlog.csv).
This table records the current execution and integration state, not new product
requirements.

| Task | Implemented outcome | Ownership and review | State |
|---|---|---|---|
| TASK-044 | Job submission barrier and drain before case changes; owned captures; retryable finalization and startup rollback | lifecycle worker; storage/fresh integration reviewers | Integrated locally; independently reviewed; full suite passes |
| TASK-045 | Confined derived paths; immutable capture records; read-only archive preflight; journal validation; raw-file mode restoration; atomic capture/audit commit; malformed-orphan isolation | storage worker and fresh integration worker; lifecycle/wiki reviewers | Integrated locally; focused regressions pass |
| TASK-046 | Raw-channel quality gates, zero eligibility for insufficient averages, 1800-second input bound and actual loaded-duration bounds | coordinator; wiki/fresh integration reviewers | Integrated locally; 31 alignment/sync tests pass |
| TASK-047 | Case-scoped queued GUI callbacks, explicit global callbacks, busy cleanup, recoverable window close failures and cleared case-specific rendered evidence | wiki/GUI worker; coordinator review | Integrated locally; 29 GUI tests pass |
| TASK-048 | Pillow 12.3.0 → 13.0.0; runtime lock regenerated from installed metadata | coordinator; official release-note compatibility check | Audit reports no known lock advisories; report/GUI tests pass |
| TASK-049 | Offline documentation tree and local brand assets in bundles; documentation included in source fingerprint | coordinator; independent wiki-worker review | Integrated; four release-metadata tests and local frozen build/smoke pass |
| TASK-050 | Developer wiki consolidation, correct GitHub-wiki routing, authenticated serialized publication without force pushing | wiki worker; coordinator review | Source published in PR #8; redundant PR #9/#11 closed; actual wiki publication is a post-merge gate |

Workers used isolated worktrees. The coordinator owns source integration, shared
specification edits, dependency changes and PR mutations. No worker branch was
force-pushed or deleted. All assigned worker patches are complete and integrated;
no worker owns outstanding source edits. Detailed findings are in
[the specification audit](specs/24-specification-audit.md).

## Verification in this execution

- Baseline at exact starting main: **231 passed in 179.04 seconds** on Linux,
  CPython **3.12.16**, pinned runtime plus GUI/dev tools and native PortAudio.
- Integrated full suite at application revision `60406b2`: **333 passed in 94.23 seconds**, with no skipped tests. CPython **3.12.16**, offscreen Qt, native PortAudio and one BLAS/OMP/MKL thread. Measured maximum child RSS: **819576 KiB**. The earlier combined attempt was externally terminated with SIGKILL after 247 completed cases under shared-host resource pressure; it is recorded as interrupted, not passed. The environment restarted, source survived, and the pinned runtime was restored before this complete rerun.
- Generated contracts: **94 files current**; **47/47** contract examples;
  **12/12** numerical vectors; **422/422** prompt checks; `pip check` passed.
- Actual defect reproductions preceded repairs: cross-case writes, drain
  timeouts, capture ownership/finalization, invalid alignment evidence, immutable
  overwrite and path escapes, stale GUI delivery, accepted Qt close events after
  exceptions, partial capture/audit commits, and malformed recovery entries.
- Storage regressions: **23 passed**; five atomicity/recovery additions were
  independently rerun and passed. A real simulated capture also retained its
  files and handle after an injected SQL audit failure, then saved exactly once
  after retry; integrity verification passed.
- GUI regressions plus existing GUI tests: **29 passed** offscreen. Seven additional widget cases reproduced old analysis/comparison evidence remaining visible under a new case, then passed after repair. A fresh reviewer also inspected core screens at 1280×800 and completed a short simulated GUI workflow. This covers
  lifecycle behavior, not manual desktop rendering or screen-reader access.
- Runtime lock audit initially reported **42 known advisories, all against
  Pillow 12.3.0**. After the sole runtime-pin change to Pillow **13.0.0**, the
  audit reported **no known vulnerabilities found**. This is a point-in-time
  dependency result, not a claim that every old advisory was reachable.
- The complete updated lock resolves with binary wheels for Windows x64 / Python 3.11 (pip dry-run). This is dependency-resolution evidence, not Windows execution.
- Post-upgrade report/GUI/AppImage/release tests: **28 passed in 99.67 seconds**.
- Wiki: all **12** Markdown pages staged with local assets and valid routes;
  YAML/Bash syntax checked; **10** offline Git-publication scenarios passed,
  including authentication/network/push failures and preservation of unrelated
  wiki pages. Actual GitHub wiki publication has not yet run successfully.
- Eight focused checks confirmed useful original PR #8 behavior and test intents
  remain present in the stronger implementation.
- **Local frozen Linux build and all smoke checks passed** on clean local commit
  `5c8ac0e` (same tree as published application commit `f57a0a0`). Checks covered
  version, numerical self-test, simulated investigation/HTML report, simulator and
  native PortAudio listing (zero physical devices), and all 11 GUI screens.
  Build id: `5c8ac0ef00d6-20261203T035102Z`; source SHA-256:
  `cbcb19e6b49fc0fbfc1bcb305d99f05f498d830dec50ed2c0adb6ff67507be90`.
  Archive: 176.6 MB; SHA-256:
  `d3e60a24bbcdbd549985924375e0fe8426a4c2cab4f2c1df571cb56f83b19eff`.
  The build host uses glibc 2.41. This does not replace Ubuntu 22.04 portability,
  Windows execution or clean desktop VM qualification.
- Final restored-environment audit covered all 32 pinned runtime dependencies and
  reported **zero known advisories**. `pip check` also passed.

Commands for a prepared environment:

```bash
QT_QPA_PLATFORM=offscreen PYTHONPATH=src PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -p no:cacheprovider -ra
python tools/gen_schemas.py --check
python docs/specs/contracts/validate_examples.py
python tools/gen_test_vectors.py --check
python tools/check_prompt_embedding.py
python -m pip check
python -m pip_audit -r requirements.lock --no-deps --disable-pip --progress-spinner off
git diff --check
```

## Branch and PR reconciliation

| Branch / PR | Preserved content and disposition |
|---|---|
| PR #8, original `f57a584bbf06d864c84b57b90b43f75caba0c61c` | 1800-second alignment cap retained; old cancellation replaced by tested quiescence; all five original regression intents recovered or strengthened. Published as combined application commit `f57a0a0`; latest CI/merge state is on PR #8. |
| PR #9, original `ae58e15a5b4bb425f5b9a37edc407951aa6084ed` | Developer pages/navigation and corrected workflow published as ancestry-preserving commit `1159e8f248ebd715492f44db7080600db2525590`. Its exact head is a parent of the published PR #8 candidate; PR #9 is closed as consolidated. |
| PR #11, `e6eecf4de90d11944c356a6f659e4581ac148580` | Its six sidebar links are present in PR #9; its historical verification report is preserved below. Its exact head is also a parent of the published candidate; PR #11 is closed as consolidated and its branch retained. |
| `claude/code-audit`, `79afee3` | Tree matches squash-merge `9cbec5a` (PR #12); no unique implementation to recover. |
| `claude/multidevice-updater`, `e88b2e0` | Tree matches squash-merge `6d52f5a` (PR #10). Verification library exists; production updater integration is not complete or enabled. |
| `claude/spec-prompt-and-handoff`, `d4c3eb4` | Tree matches squash-merge `02eba89` (PR #2). |
| `claude/sonicclue-v0.1.0`, `e1cb81a`; `codex/portable-release-and-capture-fixes`, `1677bfb` | Ancestors of starting main; useful work already integrated. |
| `claude/access-test-base` / `claude/access-test-head` | Only the identical three-line throwaway API-access document; PR #1 explicitly marked it as an access test. Retained without deletion. |

At publication, main was still the starting revision; no merge had bypassed the
required checks. The first candidate's PR/push CI runs were 47031270172/47031263012;
later ledger-only commits may supersede those runs. Always use the **current PR
head**, its current checks and its expected SHA for a merge. The live integration
record is [PR #8](https://github.com/djshellshoxxx/SoniClue/pull/8); pending,
cancelled or superseded checks are not successful current-head verification.
PR #9's earlier run 47024021466 had passed Linux/Windows tests and the Windows
standalone build when its work was consolidated; those results do not replace
PR #8's final-head gates.

## Historical evidence retained during consolidation

These records describe earlier authors' reports and are not this execution's
verification results:

- PR #8 on **2026-10-14**, head `f57a584` / documentation correction `839b68e`,
  reported **203 tests on Linux/Python 3.11**. `839b68e` corrected a transient
  zero-count typo. Its session-4 note recorded streamed full-length analysis
  (TASK-012) and audit work via PR #7; later AppImage and multi-device software
  superseded its then-open implementation list.
- PR #11 on **2026-10-21**, head `e6eecf4`, reported
  `QT_QPA_PLATFORM=offscreen pytest` exiting zero in a Linux/Python **3.13**
  scratch environment with `[gui,dev]`. The report supplied no exact test count.
- The previous delivery cycle recorded **231 Linux/Python 3.11.17 tests**,
  contract checks and portable Linux smoke tests in offline Ubuntu 22.04 and
  Fedora 40 containers. Its source base was `b03e1c8732f86d889ab667d188a093c9c0d1aa61`,
  build `b03e1c8732f8-20261031T053743Z`, source SHA-256
  `d1f97260b9d4610b93f8d4fddae12040dda7cfb5134b96f6e07210b34051dff7`.
  PR #13 subsequently merged that work. Starting-main CI run
  [46856209854](https://github.com/djshellshoxxx/SoniClue/actions/runs/46856209854)
  passed Linux/Windows tests and standalone builds; those results do not validate
  the current unmerged candidate.

## Remaining release gates and constraints

- Current-head Linux/Windows tests and standalone bundle builds, followed by
  verified integration and the actual wiki publication outcome.
- TASK-020 clean Windows/Ubuntu desktop VM walkthrough and HQ-09; AppImage normal
  FUSE launch and manual desktop use remain unqualified. Container smoke is a
  narrower software-portability check.
- TASK-021 reference-machine designation, performance and sustained capture;
  TASK-022..025 physical interface/sensor/clock/calibrator qualification.
- TASK-032 signing credentials and TASK-033 owner-selected project licence;
  ASIO licensing and sensor-bridge board/firmware decisions remain blocked.
- TASK-040 held-out real investigations and TASK-043 manual NVDA/Orca testing.
  Synthetic tests establish neither physical accuracy nor real-world diagnostic
  accuracy. ML remains excluded/deferred by the existing decisions.
- TASK-034 is a tested signature-verification library only. There is no automatic
  download/install workflow; DEC-018 and production-signing prerequisites remain.

No release tag, deployment or hardware-qualified claim was made. After source
merge, verify the integrated main revision and inspect the actual wiki-sync run;
its expected absent/uninitialized-wiki outcome must be distinguished from a
successful publication. Next-worker
instructions are maintained in [CONTINUATION.md](CONTINUATION.md).
