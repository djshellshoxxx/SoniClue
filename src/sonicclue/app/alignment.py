"""Validity-gated independent-device alignment (spec 07, REQ-SYN-002).

Input arrays are selected raw channels in FS, beginning at frame zero. This
module never changes them. Gaps and invalid samples cannot be interpolated
into timing evidence: the current estimator assumes a contiguous recording.
Rejected mappings remain persistable but authorize no synchronized analysis.
"""

from __future__ import annotations

import uuid

import numpy as np

from ..domain.model import CaptureManifest, ClockMapping, QualityCode, QualityFlag, Severity, utcnow
from ..dsp import cross, levels, spectral
from ..sync import align, estimate_mapping

ALIGNMENT_VERSION = "1.1.0"


def _quality(manifest: CaptureManifest, samples: np.ndarray, channel: int) -> list[QualityFlag]:
    flags = [flag for flag in manifest.quality if flag.channel in (None, channel)]
    gaps = [gap for gap in manifest.gaps if gap.start_frame < len(samples)]
    if gaps:
        flags.append(QualityFlag(code=QualityCode.SYNC_INSUFFICIENT, severity=Severity.INVALID, channel=channel,
                                 message="recording gaps or input overflow prevent a continuous clock mapping; re-record"))
    flags.extend(levels.screen_channel(samples, manifest.sample_rate_hz, channel,
                                      [(gap.start_frame, gap.end_frame) for gap in gaps]).flags)
    config = next(ch for ch in manifest.channels if ch.index == channel)
    if config.agc == "on":
        flags.append(QualityFlag(code=QualityCode.AGC_ACTIVE, severity=Severity.INVALID, channel=channel,
                                 message="automatic gain control is ON: synchronized comparison is invalid"))
    if len(samples) < manifest.frames:
        flags.append(QualityFlag(code=QualityCode.PARTIAL_CAPTURE, severity=Severity.INFO, channel=channel,
                                 message=f"alignment uses only the first {len(samples) / manifest.sample_rate_hz:g} s; "
                                         "the clock mapping is not valid beyond the analyzed span"))
    return flags


def analyze_alignment(reference: CaptureManifest, other: CaptureManifest,
                      ref_samples: np.ndarray, other_samples: np.ndarray,
                      ref_channel: int, other_channel: int) -> dict:
    """Return mapping, quality flags and eligible coherence for two raw channels.

    The caller owns file loading and persistence. No I/O, state mutation, or
    physical qualification is performed here. Invalid inputs return a rejected
    mapping and an explanation instead of passing non-finite samples to FFTs.
    """
    flags = _quality(reference, ref_samples, ref_channel) + _quality(other, other_samples, other_channel)
    if any(flag.severity == Severity.INVALID for flag in flags):
        mapping = ClockMapping(
            id=f"clk-{uuid.uuid4().hex[:10]}", reference_capture_id=reference.id, other_capture_id=other.id,
            basis="common_event", offset_s=0.0, drift_ppm=0.0, residual_s=1.0, ambiguity_ratio=1.0,
            valid_to_s=min(len(ref_samples) / reference.sample_rate_hz, len(other_samples) / other.sample_rate_hz),
            eligible_max_freq_hz=0.0, method=f"quality-gated alignment {ALIGNMENT_VERSION}: invalid recording",
            created_utc=utcnow(),
        )
        return {"mapping": mapping, "flags": flags, "coherent": [], "n_averages": 0, "threshold": 1.0}

    mapping, timing_flags, resampled = estimate_mapping(
        ref_samples, reference.sample_rate_hz, other_samples, other.sample_rate_hz,
        ref_id=reference.id, other_id=other.id,
    )
    mapping = mapping.model_copy(update={
        "method": f"quality-gated alignment {ALIGNMENT_VERSION}; {mapping.method}",
        "valid_to_s": min(mapping.valid_to_s, len(ref_samples) / reference.sample_rate_hz,
                          len(other_samples) / other.sample_rate_hz),
    })
    flags += timing_flags
    out = {"mapping": mapping, "flags": flags, "coherent": [], "n_averages": 0, "threshold": 1.0}
    if mapping.eligible_max_freq_hz <= 0:
        return out
    aligned, valid = align(resampled, mapping, reference.sample_rate_hz, len(ref_samples))
    plan = spectral.plan_segments(valid, reference.sample_rate_hz, 2.0, 0.5, 8)
    if plan is None or not plan.sufficient:
        flags.append(QualityFlag(code=QualityCode.INSUFFICIENT_AVERAGES, severity=Severity.WARNING,
                                 message="aligned overlap too short for coherence"))
        out["mapping"] = mapping.model_copy(update={
            "eligible_max_freq_hz": 0.0,
            "method": f"{mapping.method}; synchronized analysis rejected: insufficient independent averages",
        })
        out["n_averages"] = 0 if plan is None else plan.n_eff
        return out
    frequencies, pxx, pyy, pxy = spectral.masked_csd(ref_samples, aligned, reference.sample_rate_hz, plan)
    coherence, _, ok = cross.coherence_and_transfer(pxx, pyy, pxy)
    threshold = max(cross.coherence_threshold(plan.n_eff, 0.05), 0.5)
    selected = np.flatnonzero(ok & (frequencies > 0) & (frequencies <= mapping.eligible_max_freq_hz) &
                              (coherence > threshold))
    if len(selected):
        strongest = selected[np.argsort(coherence[selected])[::-1][:15]]
        out["coherent"] = [(float(frequencies[k]), float(coherence[k])) for k in sorted(strongest)]
    out["n_averages"], out["threshold"] = plan.n_eff, threshold
    return out
