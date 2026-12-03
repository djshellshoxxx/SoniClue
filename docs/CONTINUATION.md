# SonicClue continuation handoff

Updated 2026-12-02 (Pacific). Read [Delivery coordination](DELIVERY_STATUS.md)
for evidence and [the canonical backlog](specs/matrices/backlog.csv) for product
status. Do not replace that backlog with another task list.

## Resume the existing integration

Repository: `djshellshoxxx/SoniClue`. Starting main:
`110eec6753400c214b26787f5a7ae51e80b757eb`.
Reuse existing PR #8 / `claude/relaxed-pasteur-x7uju6`; no new PR is needed.
Its original remote head was `f57a584bbf06d864c84b57b90b43f75caba0c61c`.
The current local application source is `60406b2` (including the independently
reviewed GUI correction originally committed as `91c6329`). All worker patches
are integrated locally; workers are finished. Root owns the remaining build,
ledger and remote integration steps.

## Work already completed and independently reviewed

- Job cancellation/submission barrier, safe case transitions, owned capture
  handles, retryable finalization and bounded shutdown. Startup/stop races are
  covered at input validation, input open, stream start and blocked output open.
- Atomic capture document/audit commits; immutable capture metadata; confined
  derived paths; read-only archive preflight; validated recovery journals;
  malformed-orphan isolation and imported raw-file mode restoration.
- Alignment validity gates reject invalid recordings and insufficient averages;
  load at most 1800 seconds and bound validity to both actual loaded durations.
- Queued GUI completions stay with their originating store; explicit global
  jobs still deliver; failed window close remains visible and retryable.
- Pillow 13.0.0 runtime security update; report/GUI tests, pip consistency check,
  no-known-advisory lock audit and Windows/Python 3.11 binary resolution passed.
- Bundle documentation preserves relative guide/wiki paths and local branding;
  source fingerprints include shipped documentation.
- Developer wiki source and safe publication workflow recovered from PR #9;
  all useful original PR #8 code/test intents and PR #11 sidebar links preserved.
  Historical author-reported verification is retained in DELIVERY_STATUS.

## Current verification and exact next steps

Baseline **231 tests** passed on Python 3.12.16. The complete integrated source
now passes **333 tests in 94.23 seconds**, with no skips, under offscreen Qt and
one BLAS/OMP/MKL thread. Maximum measured child RSS was 819576 KiB. The earlier
combined attempt was externally SIGKILLed after 247 completed cases; the environment
restarted and the pinned runtime was restored before the successful full rerun.
Contracts: 94 files, examples: 47/47, numerical vectors: 12/12 and prompt checks: 422/422 passed.

1. Preserve the completed GUI repair. All seven new widget regressions failed on
   the original source and pass on the patch; the independent reviewer reran all
   seven, and all 22 existing GUI cases still pass. Case changes clear old rendered
   analysis/comparison evidence immediately, while ordinary same-case refreshes
   retain legitimate current results. No further GUI implementation is pending.

2. Verify any subsequent changes with the commands below; the integrated code
   suite already passed. Record actual counts and resource interruptions separately. Do not disable assertions,
   weaken numerical thresholds or substitute historical results.
3. Build/smoke the frozen application if the environment permits; exact-head
   Linux/Windows CI and standalone builds remain required for merge. Local
   container/offscreen tests cannot qualify physical devices or desktop VMs.
4. Publish an ancestry-preserving PR #8 candidate with the reviewed PR #9 head
   `1159e8f248ebd715492f44db7080600db2525590` retained as a parent. Preserve original
   PR #8 history as well. Recheck remote refs before writing; use expected-head
   leases without force. Merge only after independent review and current-head
   tests/build gates pass; then verify main and actual wiki publication.
5. Close redundant PR #9/#11 only after their useful content/history is safely
   preserved in the combined candidate or merged main. No branch deletion is
   necessary. Existing merged/squashed branch dispositions are in DELIVERY_STATUS.
6. Reassess remaining actionable software defects without repeating the same
   audit. External/manual gates stay open until actual evidence is available.

```bash
python -m pip install -r requirements.lock
python -m pip install -e '.[gui,dev]' pip-audit
QT_QPA_PLATFORM=offscreen PYTHONPATH=src PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -p no:cacheprovider -ra
python tools/gen_schemas.py --check
python docs/specs/contracts/validate_examples.py
python tools/gen_test_vectors.py --check
python tools/check_prompt_embedding.py
python -m pip check
python -m pip_audit -r requirements.lock --no-deps --disable-pip --progress-spinner off
git diff --check
python packaging/build.py
```

## Constraints and unavailable qualifications

Read AGENTS.md, the binding `docs/prompts/implementation-handoff.md` and relevant
specifications before edits. Preserve CDL branding, immutable original evidence,
local-first behavior and existing public contracts. No schema changes or new
production feature scope were introduced. No ASIO, ML or automatic updater scope
may be silently added. The updater is a verification library, not a completed
installation workflow.

No physical audio interface/sensor is qualified. Remaining gates include actual
hardware and reference-machine tests, real-world diagnostic validation, clean
Windows/Ubuntu desktop and AppImage/FUSE walkthroughs, NVDA/Orca accessibility,
owner-selected licence, signing credentials, ASIO licensing and bridge hardware.
The last checked main is unchanged; CI run 47024021466 for PR #9 passed Linux/Windows tests; standalone builds were
still running/queued at the last check. Pending builds are not passed. No release or deployment occurred.
