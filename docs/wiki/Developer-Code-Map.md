# Developer Code Map

<a href="https://djshellshoxxx.github.io/circuitdriftlabs/"><img src="../../cdl-mark.svg" alt="Circuit Drift Labs" width="48" height="48"></a>

[Circuit Drift Labs](https://djshellshoxxx.github.io/circuitdriftlabs/) · [All projects](https://djshellshoxxx.github.io/circuitdriftlabs/#projects)

Paths are relative to the repository root. The Python package is `src/sonicclue`; search for the named symbol rather than relying on line numbers that change between revisions.

## Application packages

| Area | Main files and symbols | Responsibility |
| --- | --- | --- |
| Contracts | `domain/model.py`, `domain/errors.py`, `domain/units.py` | Pydantic documents, validation, typed errors and units; no device or GUI I/O |
| Numerical routines | `dsp/levels.py`, `spectral.py`, `tonal.py`, `transient.py`, `cross.py`, `resample.py`, `stats.py`, `signals.py` | Reusable level, spectral, event, cross-channel and statistical calculations |
| Acquisition | `acquisition/backends.py`, `session.py`, `multi.py`, `importer.py` | PortAudio/simulator backends, bounded capture queues, independent device sessions and lossless import |
| Sensors | `sensors/calibration.py`, `capabilities.py`, `bridge.py` | Calibration, capability assessment and bridge protocol decoding; hardware firmware remains separate |
| Synchronization | `sync/__init__.py`: `estimate_mapping()`, `align()` | Clock offset/drift estimation, ambiguity rejection and alignment |
| Analysis | `analysis/pipeline.py`: `analyze()`, `tone_level_at()`, `band_power()`; `analysis/spool.py`: `ChannelSpool` | Capture analysis, derived queries and disk-spooled long captures |
| Comparison | `compare/compare.py`: `compare()`, `Item`; `compare/comparability.py` | Controlled group comparisons, validity checks and uncertainty |
| Diagnosis | `diagnostics/engine.py`: `diagnose()`, `DiagnosticInputs`, `RULESET_VERSION`; `next_tests.py` | Versioned ordinal evidence rules, abstention and next-test suggestions |
| Procedures | `procedures/definitions/procedures.json` | Declarative guided tests and acceptance gates |
| Stimulus | `stimulus/` | Signal generation, audition, arming and output safety interlocks |
| Storage | `storage/store.py`: `CaseStore`, `Workspace`; `files.py`, `archive.py`, `writer.py`, `migrations.py` | SQLite cases, atomic writes, archives, chunk journals and migration backups |
| Reports | `reporting/builder.py`: `build_report()`; `render.py`: `render_html()`, `render_pdf()`, `render_json()`, `render_csv_zip()` | Evidence documents and rendered exports |
| Qualification | `qualification/` | Loopback qualification workflows; a software check alone does not qualify a device |
| App services | `app/service.py`: `SonicClueApp`, `CaptureSpec`, `CaptureHandle`, `MultiCaptureHandle`, `default_workspace()` | Case lifecycle and shared GUI/CLI orchestration, including `start_capture()` and `start_multi_capture()` |
| App helpers | `app/jobs.py`: `JobRunner`, `CancelToken`; `app/demo.py`: `run_demo()`; `app/updater.py` | Background cancellation, labelled simulator workflow and signed update verification |
| Interfaces | `cli/main.py`, `__main__.py`; `gui/main.py`, `gui/screens_*.py`, `gui/common.py` | CLI/module entry points and Qt screens; only `gui` imports Qt |

## Development and delivery

| Location | Purpose |
| --- | --- |
| `pyproject.toml`, `requirements.lock` | Package metadata, extras, entry points and exact runtime pins |
| `tests/` | Numerical/adversarial, workflow, integrity, packaging and offscreen GUI tests |
| `tests/test_contracts_architecture.py` | Generated contracts/examples/vectors and enforced dependency rules |
| `tools/gen_schemas.py`, `gen_test_vectors.py`, `check_prompt_embedding.py` | Reproducible contracts, fixtures and specification prompt checks |
| `tools/benchmark.py`, `gen_notices.py` | Measured performance and third-party notices/runtime inventory |
| `packaging/build.py`, `sonicclue.spec`, `entry_cli.py`, `entry_gui.py` | Standalone bundle, native dependencies and frozen program entry points |
| `packaging/pyi_rth_portaudio.py`, `build_appimage.py` | Bundled audio-library discovery and Linux AppImage staging |
| `.github/workflows/ci.yml` | Linux/Windows test and build jobs, Linux offline container smoke tests, draft releases |
| `.github/workflows/wiki-sync.yml` | Reviewed Markdown sources to the initialized GitHub wiki |
| `docs/specs/` | Normative requirements, ADRs, schemas, examples, matrices and validation records |
| `docs/DELIVERY_STATUS.md`, `docs/CONTINUATION.md` | Recorded verification, ownership, limitations and handoff |

## Common changes

- **Contract field:** change `domain/model.py`, regenerate schemas/examples, and update the corresponding spec and migration if needed.
- **Capture behavior:** use `acquisition/` for device/session mechanics and `app/service.py` for case persistence and lifecycle. Keep disk I/O out of callbacks.
- **Numerical result:** implement the calculation in `dsp/`, wire it through `analysis/pipeline.py`, and add an independent-reference or invariant test.
- **Diagnostic rule:** change `diagnostics/engine.py`, update the rule revision and `RULESET_VERSION`, and add an adversarial test for what it must not conclude.
- **User action:** expose it through `SonicClueApp`, then the CLI parser or the relevant GUI screen. Keep Qt inside `gui/`.
- **Report:** change document content in `reporting/builder.py` and presentation in `reporting/render.py`; preserve statement classes and redaction.
- **Release:** change `packaging/` and the CI workflow together where applicable, then run source and frozen-program verification separately.

The [system architecture](../specs/03-system-architecture.md), [module contracts](../specs/04-module-contracts.md) and ADRs describe the intended boundaries. See [Developer Conventions](Developer-Conventions.md) for the change rules.
