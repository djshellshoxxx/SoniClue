# Developer Overview

<a href="https://djshellshoxxx.github.io/circuitdriftlabs/"><img src="../../cdl-mark.svg" alt="Circuit Drift Labs" width="48" height="48"></a>

[Circuit Drift Labs](https://djshellshoxxx.github.io/circuitdriftlabs/) · [All projects](https://djshellshoxxx.github.io/circuitdriftlabs/#projects)

SonicClue is a local, offline tool for sound and vibration cause investigation. It captures or imports audio, analyzes measurements, compares controlled tests, and runs a deterministic diagnostic engine over an evidence ledger. It provides a PySide6 desktop GUI, a CLI, and a simulator. The project licence remains an owner decision; see [LICENSE-NOTICE.md](../../LICENSE-NOTICE.md).

## Stack

- Python 3.11+, setuptools and a `src` package layout.
- NumPy/SciPy for numerical work; Pydantic v2 for saved/exchanged documents.
- sounddevice/PortAudio for device I/O; soundfile for audio files; a simulator behind the same acquisition interface.
- PySide6/pyqtgraph for the optional GUI; matplotlib and reportlab for exports.
- Per-case SQLite plus checksummed capture chunks and derived files.
- pytest/hypothesis for verification; PyInstaller directory bundles and Linux AppImage staging for delivery.
- Ed25519/SHA-256 update verification; release signing and key provisioning remain separate gates.

Exact runtime versions are in `requirements.lock`; supported API ranges are in `pyproject.toml`.

## Design decisions

The [architecture](../specs/03-system-architecture.md) and [ADR register](../specs/decisions/decision-register.csv) record the choices and their limits.

**Layered package.** Domain and DSP code remain independent of GUI, acquisition, storage and orchestration. App services coordinate the workflows used by the GUI and CLI. `tests/test_contracts_architecture.py` enforces import restrictions and limits Qt imports to `gui`.

**Validated contracts.** Pydantic models define stored and exchanged documents. Generated JSON Schemas, examples, version checks and migration backups make contract changes reviewable.

**Controlled comparisons.** Comparability checks consider position, mounting, gain, AGC, processing and capture quality before the evidence can support a comparison. Each independent device has its own clock domain; shared-reference mappings can be rejected when timing is ambiguous.

**Ordinal, versioned reasoning.** Diagnostics produce support levels, evidence and unresolved questions rather than unvalidated probabilities. `RULESET_VERSION` and individual rule revisions identify the calculation. A frequency match or correlation alone cannot establish cause, and the engine can abstain.

**Explicit provenance.** Reports separate measured, calculated, inferred, user-provided and unresolved statements. Simulator output is labelled **SIMULATED**. No physical interface or sensor is currently hardware-qualified.

## Data flow

```mermaid
flowchart TD
    Input["Device, simulator or imported recording"] --> Capture["Capture chunks and manifest"]
    Capture --> Analysis["Analysis and DSP"]
    Capture --> Sync["Clock mappings"]
    Sync --> Analysis
    Analysis --> Compare["Controlled comparisons"]
    Compare --> Diagnosis["Evidence and diagnosis"]
    Analysis --> Report["Report document"]
    Diagnosis --> Report
    Report --> Export["HTML, PDF, JSON or CSV"]
```

`SonicClueApp` in `app/service.py` coordinates case storage and these operations. The [code map](Developer-Code-Map.md) identifies implementation entry points.

## Threads and lifecycle

The GUI runs on the Qt thread and receives background job completions through its shared GUI context. `JobRunner` supplies cancellation tokens to long operations. Capture sessions move callback data through a bounded queue to a writer thread, and any dropped span must remain visible as a gap. Case locking and atomic writes protect persisted data.

When changing lifecycle behavior, test pending, running, cancelled and failed operations, including switching or closing a case. Cancellation must not allow a worker to write through a closed store or into another case. Follow the current implementation and regression tests rather than assuming that a timeout proves a worker has stopped.

## Scope and verification limits

Windows 11 x64 is the primary target; Linux x64 is also supported. macOS and ARM64 are outside the selected scope. [Delivery status](../DELIVERY_STATUS.md) records source tests, frozen-bundle checks and their limits. Physical-device qualification, reference-machine benchmarks, real investigations and screen-reader walkthroughs require their own evidence.

See [Developer Build and Test](Developer-Build-and-Test.md) to run verification and [Developer Conventions](Developer-Conventions.md) before changing a contract or architecture decision.
