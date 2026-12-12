"""
fuse_captures.py

Implements the double-EEG "calibration-phase + end-of-session" fusion
procedure. Each capture is independently axis-calibrated (no assumption
of shared pixel scale). The overlapping time window between the two
captures is used first as a cross-check (do the two independent
extractions agree?), then as the stitch point.

STATUS: tested successfully against one real double-capture pair
(session S20_100c / files 34_100_EEG_2.jpg + 34_100_EEG.jpg) on
2026-07-28. Result: fusion succeeded; delta/alpha/beta overlap
agreement was good (<1 dB); theta overlap agreement was 2.1 dB,
exceeding the 1.5 dB warn threshold -- see README for what this
means and why it matters.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple
import numpy as np

from .extract_lib import analyze_eeg_image, BAND_COLORS


@dataclass
class FusedCurve:
    t: np.ndarray
    db: np.ndarray
    source: List[str]


@dataclass
class FusionResult:
    ok: bool
    notes: List[str] = field(default_factory=list)
    curves: Dict[str, FusedCurve] = field(default_factory=dict)
    overlap_window_s: Optional[Tuple[float, float]] = None
    overlap_agreement_dB: Dict[str, float] = field(default_factory=dict)
    calib_a: Optional[dict] = None
    calib_b: Optional[dict] = None


def _overlap_window(tA, tB):
    lo = max(tA.min(), tB.min())
    hi = min(tA.max(), tB.max())
    return (lo, hi) if hi > lo else None


def _mean_abs_diff_in_overlap(tA, dbA, tB, dbB, window):
    lo, hi = window
    mask_a = (tA >= lo) & (tA <= hi)
    if mask_a.sum() < 2:
        return None
    ta_ov = tA[mask_a]
    db_b_interp = np.interp(ta_ov, tB, dbB)
    return float(np.mean(np.abs(dbA[mask_a] - db_b_interp)))


def fuse_band_curve(tA, dbA, tB, dbB, window, stitch="midpoint"):
    if window is None:
        t = np.concatenate([tA, tB])
        db = np.concatenate([dbA, dbB])
        src = ["A"] * len(tA) + ["B"] * len(tB)
        order = np.argsort(t)
        return FusedCurve(t[order], db[order], [src[i] for i in order])

    lo, hi = window

    if stitch == "midpoint":
        mid = 0.5 * (lo + hi)
        keepA = tA < mid
        keepB = tB >= mid
        t = np.concatenate([tA[keepA], tB[keepB]])
        db = np.concatenate([dbA[keepA], dbB[keepB]])
        src = ["A"] * int(keepA.sum()) + ["B"] * int(keepB.sum())

    elif stitch == "average":
        outA = tA < lo
        outB = tB > hi
        t_out = np.concatenate([tA[outA], tB[outB]])
        db_out = np.concatenate([dbA[outA], dbB[outB]])
        src_out = ["A"] * int(outA.sum()) + ["B"] * int(outB.sum())

        inA = (tA >= lo) & (tA <= hi)
        t_grid = tA[inA]
        if len(t_grid) == 0:
            t_grid = tB[(tB >= lo) & (tB <= hi)]
        db_b_on_grid = np.interp(t_grid, tB, dbB)
        db_a_on_grid = np.interp(t_grid, tA, dbA)
        db_avg = 0.5 * (db_a_on_grid + db_b_on_grid)
        src_ov = ["A+B"] * len(t_grid)

        t = np.concatenate([t_out, t_grid])
        db = np.concatenate([db_out, db_avg])
        src = src_out + src_ov
    else:
        raise ValueError(f"unknown stitch mode: {stitch}")

    order = np.argsort(t)
    return FusedCurve(t[order], db[order], [src[i] for i in order])


def fuse_eeg_captures(path_calibration_phase, path_end_of_session,
                       stitch="midpoint", agreement_warn_dB=1.5):
    result = FusionResult(ok=False)

    ra = analyze_eeg_image(path_calibration_phase)
    rb = analyze_eeg_image(path_end_of_session)
    result.calib_a = {"ycal": ra.get("ycal"), "xcal": ra.get("xcal"), "gridlines": ra.get("gridlines")}
    result.calib_b = {"ycal": rb.get("ycal"), "xcal": rb.get("xcal"), "gridlines": rb.get("gridlines")}

    if not ra["ok"]:
        result.notes.append(f"Capture A (calibration-phase) extraction failed: {ra['notes']}")
        return result
    if not rb["ok"]:
        result.notes.append(f"Capture B (end-of-session) extraction failed: {rb['notes']}")
        return result

    bands_a = ra["curves"]
    bands_b = rb["curves"]
    common_bands = set(bands_a.keys()) & set(bands_b.keys())
    if not common_bands:
        result.notes.append("No band was successfully extracted from both captures.")
        return result

    ref_band = "delta" if "delta" in common_bands else sorted(common_bands)[0]
    tA_ref, _ = bands_a[ref_band]
    tB_ref, _ = bands_b[ref_band]
    window = _overlap_window(np.array(tA_ref), np.array(tB_ref))
    result.overlap_window_s = window

    if window is None:
        result.notes.append(
            "Captures A and B do not overlap in time -- fusing by simple "
            "concatenation. Verify there is no timestamp gap between them."
        )

    for band in common_bands:
        tA, dbA = (np.array(x) for x in bands_a[band])
        tB, dbB = (np.array(x) for x in bands_b[band])

        if window is not None:
            agree = _mean_abs_diff_in_overlap(tA, dbA, tB, dbB, window)
            if agree is not None:
                result.overlap_agreement_dB[band] = agree
                if agree > agreement_warn_dB:
                    result.notes.append(
                        f"{band}: mean overlap disagreement {agree:.2f} dB exceeds "
                        f"{agreement_warn_dB} dB -- check axis calibration on both "
                        f"captures before trusting the fused result for this band."
                    )

        result.curves[band] = fuse_band_curve(tA, dbA, tB, dbB, window, stitch=stitch)

    result.ok = True
    return result


def export_fused_csv(fusion, out_path):
    import csv
    with open(out_path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["t_s", "band", "dB", "source"])
        for band, curve in fusion.curves.items():
            for t, db, src in zip(curve.t, curve.db, curve.source):
                w.writerow([f"{t:.2f}", band, f"{db:.3f}", src])
