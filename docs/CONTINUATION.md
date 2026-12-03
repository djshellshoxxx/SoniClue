# SonicClue continuation handoff

Updated 2026-12-02 (Pacific). Read [Delivery coordination](DELIVERY_STATUS.md)
for evidence and [the canonical backlog](specs/matrices/backlog.csv) for product
status. Do not replace that backlog with another task list.

## Resume from the published integration

Repository: `djshellshoxxx/SoniClue`. Starting main was
`110eec6753400c214b26787f5a7ae51e80b757eb`. Work is published in existing
[PR #8](https://github.com/djshellshoxxx/SoniClue/pull/8), branch
`claude/relaxed-pasteur-x7uju6`; no replacement PR is needed. Application commit
`f57a0a0d1b9cdcf9bb7004faca7cd951d70d2da8` exactly matches verified source tree
`64b6269dc0f870eddb3f757135e5b4b64d2a77db`; subsequent checkpoint commits only
update engineering records. Fetch the **current** main/PR head and inspect its
checks before acting. If PR #8 has already merged, do not republish its fixes.

The original heads of PRs #8, #9 and #11 are explicit parents of the published
application commit. PR #9/#11 were closed as consolidated; no branches were
deleted. All implementation workers are finished and have no outstanding edits.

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

1. Inspect PR #8's latest head and both Linux/Windows test and standalone-build
   gates. Do not use success from a superseded SHA. If checks fail, reproduce and
   repair the failure on this existing branch, then review/retest. If checks are
   still queued, preserve that pending status rather than treating it as a pass.
2. When current-head required checks pass and review remains satisfied, merge
   with the expected head SHA, verify integrated main and inspect wiki-sync.
   Distinguish a genuinely published wiki from the workflow's documented skip
   for a disabled or uninitialized wiki. The original #9/#11 heads are preserved;
   there is no remaining branch-content recovery task.
3. Preserve the completed GUI repair: all seven new widget regressions failed on
   the old source, then passed after independent review; all 22 existing GUI cases
   also pass. Case changes clear stale rendered/actionable evidence, while
   same-case refresh retains legitimate current results. No GUI repair remains.
4. Local frozen build/smoke also passed (clean `5c8ac0e`, tree identical to f57a0a0).
   Build id and source/archive hashes are in DELIVERY_STATUS. The host used
   glibc 2.41, so this does not substitute for CI's Ubuntu 22.04/Windows gates.
5. Continue with newly demonstrated software defects or external qualifications
   as resources become available. Avoid repeating completed audits or claiming
   physical accuracy from synthetic data. Keep the existing backlog current.

Verification commands below apply to subsequent changes. The complete local
333-test gate already passed; an initial SIGKILL interruption was separately
recorded and followed by a successful full rerun. The restored runtime audit
covers all 32 pins and reports no known advisories.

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
Live merge/CI status is recorded on PR #8; this file preserves the publication
checkpoint and continuation criteria. No release or deployment was performed.
