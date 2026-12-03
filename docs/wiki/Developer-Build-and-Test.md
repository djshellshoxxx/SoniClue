# Developer Build and Test

<a href="https://djshellshoxxx.github.io/circuitdriftlabs/"><img src="../../cdl-mark.svg" alt="Circuit Drift Labs" width="48" height="48"></a>

[Circuit Drift Labs](https://djshellshoxxx.github.io/circuitdriftlabs/) · [All projects](https://djshellshoxxx.github.io/circuitdriftlabs/#projects)

## Toolchain and setup

Use Python 3.11 or newer; CI and release dependency pins are verified on Python 3.11. Create a virtual environment, activate it with the command for your shell, then install the checked-in runtime pins and development extras:

```sh
python -m venv .venv
# POSIX: . .venv/bin/activate
# PowerShell: .venv/Scripts/Activate.ps1
python -m pip install -r requirements.lock
python -m pip install -e ".[gui,dev]"
python -m pip check
```

`gui` adds PySide6 and pyqtgraph. `dev` adds pytest, hypothesis, jsonschema and PyInstaller. Linux also needs PortAudio, libsndfile and Qt system libraries. Use the Linux install step in the [CI workflow](../../.github/workflows/ci.yml) as the current package list; Windows audio libraries come with their Python wheels.

## Run

```sh
sonicclue                 # desktop GUI
sonicclue-cli --help      # CLI
python -m sonicclue --help # the same CLI entry point
sonicclue-cli demo        # full SIMULATED investigation and report
```

`SONICCLUE_WORKSPACE` overrides the default `Documents/SonicClue` case directory.

## Verification

Run from the repository root:

```sh
python tools/gen_schemas.py --check
python docs/specs/contracts/validate_examples.py
python tools/gen_test_vectors.py --check
python tools/check_prompt_embedding.py
```

For the full test suite on a headless Linux machine:

```sh
QT_QPA_PLATFORM=offscreen python -m pytest -p no:cacheprovider -q
```

In PowerShell, set the environment variable before running pytest:

```powershell
$env:QT_QPA_PLATFORM = "offscreen"
python -m pytest -p no:cacheprovider -q
```

The suite covers numerical invariants, adversarial diagnoses, storage and archive integrity, acquisition, analysis, calibration, synchronization, app/CLI workflows, GUI behavior, and architectural imports. Record the actual result and commit when reporting a test run; a static test count is not evidence for a newer revision. Physical qualification remains separate.

After intentionally changing models or numerical fixtures, regenerate the corresponding files with `python tools/gen_schemas.py` or `python tools/gen_test_vectors.py`, then review the generated diff. For performance measurements:

```sh
python tools/benchmark.py --out docs/specs/research/benchmark-local.json
```

A cloud or development machine benchmark does not qualify the owner-designated reference machine.

## Packaging and CI

```sh
python packaging/build.py
```

The build writes a temporary build ID, creates a PyInstaller directory bundle, adds documentation/notices/SBOM and `BUILD_INFO.json`, runs frozen CLI and offscreen GUI smoke checks with isolated settings, then writes the archive and checksums. `--skip-smoke` is a debugging option; it does not establish a verified build.

CI tests and builds on Ubuntu 22.04 and Windows with Python 3.11. Linux bundles also run with networking disabled in minimal Ubuntu 22.04 and Fedora 40 containers. The dependency audit is informational. These checks do not replace desktop, screen-reader, or physical-device qualification. See [delivery status](../DELIVERY_STATUS.md) for the recorded evidence and limitations.

An existing Linux bundle can be staged as an AppImage with `packaging/build_appimage.py`; its [delivery instructions](../DELIVERY_STATUS.md) specify the verified tool and extraction-mode check. Normal FUSE mounting still needs its own qualification.

A release maintainer updates the version and release notes, checks the outstanding licence/signing/qualification decisions, and tags the approved revision as `v<version>`. The release workflow creates a **draft** with the built bundles and checksums.

## Wiki publication

Edit these Markdown sources alongside the code. [Wiki sync](../../.github/workflows/wiki-sync.yml) publishes current `main`, converts page links to wiki routes, pins links outside this directory to the source commit, and copies the repository's local brand assets. It preserves independently authored wiki pages and rejects failed pushes instead of overwriting remote history.

GitHub requires the first wiki page to be created before its wiki Git repository is available. A disabled or uninitialized wiki is reported explicitly; authentication, network, page-preparation, and push failures fail the workflow. The job uses the same repository's `GITHUB_TOKEN` and needs no additional credential. Check the actual Wiki sync run before claiming publication succeeded.

## Troubleshooting

- Headless Qt errors: set `QT_QPA_PLATFORM=offscreen` and install the system libraries listed in CI.
- Missing PortAudio on Linux: install `libportaudio2` before using the source checkout.
- Stale schemas: regenerate from the changed model and review the result; do not edit generated schemas manually.
