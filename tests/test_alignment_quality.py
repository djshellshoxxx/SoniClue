"""Independent-device alignment must not turn invalid recordings into evidence."""

import numpy as np
import pytest

from sonicclue.domain.errors import ValidationError
from sonicclue.domain.model import ChunkRef, Gap, QualityCode, QualityFlag, Severity

from conftest import make_manifest


FS = 8000.0


def save_capture(app, capture_id, data, *, gaps=(), quality=()):
    store = app._s()
    writer = store.new_capture_writer(capture_id, FS, 1, header={})
    writer.write(data[:, None])
    chunks = [ChunkRef(**chunk) for chunk in writer.close()]
    manifest = make_manifest(len(data), cid=capture_id, fs=FS).model_copy(update={
        "case_id": store.case.id, "chunks": chunks, "gaps": list(gaps), "quality": list(quality),
    })
    store.save_capture(manifest)
    return manifest


def captures(app, *, problem=None):
    app.open_case(app.create_case("Alignment quality"))
    ref = np.random.default_rng(73).normal(0, 0.05, int(12 * FS)).astype(np.float32)
    other = ref.copy()
    gaps, quality = [], []
    if problem == "clipped":
        other[12000:12010] = 1.0
    elif problem == "nonfinite":
        other[12000] = np.nan
    elif problem == "gap":
        other[12000:16000] = 0.0
        gaps = [Gap(start_frame=12000, end_frame=16000, reason="dropout")]
    elif problem == "overflow":
        gaps = [Gap(start_frame=12000, end_frame=12000, reason="input_overflow")]
    elif problem == "invalid_quality":
        quality = [QualityFlag(code=QualityCode.CLOCK_RESET, severity=Severity.INVALID,
                               message="Device clock restarted")]
    a = save_capture(app, "cap-ref001", ref)
    b = save_capture(app, "cap-other1", other, gaps=gaps, quality=quality)
    return a, b


@pytest.mark.parametrize("problem", ["clipped", "nonfinite", "gap", "overflow", "invalid_quality"])
def test_invalid_recording_cannot_produce_coherence(app, problem):
    a, b = captures(app, problem=problem)
    result = app.align_captures(a.id, b.id, "mic", "mic")
    assert result["mapping"].eligible_max_freq_hz == 0
    assert result["coherent"] == []
    assert any(flag.severity == Severity.INVALID for flag in result["flags"])
    stored = app._s().get("clock_mapping", result["mapping"].id)
    assert stored.eligible_max_freq_hz == 0


def test_valid_shared_reference_remains_eligible(app):
    a, b = captures(app)
    result = app.align_captures(a.id, b.id, "mic", "mic")
    assert result["mapping"].eligible_max_freq_hz > 1000
    assert result["n_averages"] >= 8
    assert result["coherent"]
    assert all(coherence > 0.99 for _, coherence in result["coherent"])


def test_alignment_reads_at_most_thirty_minutes(app, monkeypatch):
    a, b = captures(app)
    read = app.capture_data
    requested = []

    def capture_data(capture_id, start_s=0.0, end_s=None):
        requested.append(end_s)
        return read(capture_id, start_s, end_s)

    monkeypatch.setattr(app, "capture_data", capture_data)
    result = app.align_captures(a.id, b.id, "mic", "mic")
    assert len(requested) == 2
    assert all(end is not None and 0 < end <= 1800 for end in requested)
    assert result["mapping"].valid_to_s <= 12


def test_alignment_marks_a_limited_time_span(app):
    a, b = captures(app)
    app.settings["max_analysis_seconds"] = 5
    result = app.align_captures(a.id, b.id, "mic", "mic")
    assert result["mapping"].valid_to_s <= 5
    assert any(flag.code == QualityCode.PARTIAL_CAPTURE for flag in result["flags"])


@pytest.mark.parametrize("seconds", [0, -1, float("nan"), float("inf")])
def test_alignment_rejects_invalid_time_limit(app, seconds):
    a, b = captures(app)
    app.settings["max_analysis_seconds"] = seconds
    with pytest.raises(ValidationError, match="max_analysis_seconds"):
        app.align_captures(a.id, b.id, "mic", "mic")


def test_alignment_rejects_unknown_channel_with_domain_error(app):
    a, b = captures(app)
    with pytest.raises(ValidationError, match="channel"):
        app.align_captures(a.id, b.id, "missing", "mic")


def test_mapping_validity_cannot_exceed_either_loaded_duration():
    from sonicclue.app.alignment import analyze_alignment

    samples = np.random.default_rng(5).normal(0, 0.05, 96000).astype(np.float32)
    reference = make_manifest(len(samples), cid="cap-ref001", fs=8000.0)
    other = make_manifest(len(samples), cid="cap-other1", fs=8007.0)
    result = analyze_alignment(reference, other, samples, samples.copy(), 0, 0)
    assert result["mapping"].valid_to_s <= min(len(samples) / 8000.0, len(samples) / 8007.0)


def test_insufficient_averages_cannot_authorize_synchronized_analysis():
    from sonicclue.app.alignment import analyze_alignment

    samples = np.random.default_rng(73).normal(0, 0.05, 1200).astype(np.float32)
    reference = make_manifest(len(samples), cid="cap-ref001", fs=400.0)
    other = make_manifest(len(samples), cid="cap-other1", fs=400.0)
    result = analyze_alignment(reference, other, samples, samples.copy(), 0, 0)
    assert any(flag.code == QualityCode.INSUFFICIENT_AVERAGES for flag in result["flags"])
    assert result["mapping"].eligible_max_freq_hz == 0
    assert result["coherent"] == []
    assert result["n_averages"] < 8
