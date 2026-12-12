#!/usr/bin/env python3
"""
run_rev10_event_objective.py

Reconstructed top-level Revision 10 dual-objective driver.

It loads SystemID_Signals_PixelExtracted_2026-08-03.xlsx, freezes the
22-session primary operating-regime corpus, derives plateau/event labels, runs
session-wise leave-one-session-out validation, and writes predictions, metrics,
and selected configuration tables.

The code before the ``# Outer LOSO`` marker is deliberately importable by
muse_state_machine_REV10_final_integrated.py.  That file historically executed
this prefix to reuse the data preparation, metrics, and observer definitions.

This is a clean-room reconstruction from the preserved Rev. 10 model library,
reports, CSV outputs, and final integration script.  It does not claim to be
byte-identical to the missing original driver.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

import numpy as np
import pandas as pd
from scipy.stats import ttest_rel, wilcoxon
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

_THIS_DIR = Path(globals().get("__file__", "/mnt/data/run_rev10_event_objective.py")).resolve().parent
if str(_THIS_DIR) not in sys.path:
    sys.path.insert(0, str(_THIS_DIR))

from muse_state_machine_REV10_dual_objective import (
    BAND_NAMES,
    DynamicsParams,
    EventDefinition,
    LatentCaptureDynamics,
    SessionArrays,
    DualObjectiveCalmObserver,
    DualObjectiveParams,
    dynamics_features,
    extract_plateau_mask,
)

BASE = _THIS_DIR
DEFAULT_WORKBOOK = BASE / "SystemID_Signals_PixelExtracted_2026-08-03.xlsx"
DT = 0.5

# Frozen primary operating regime.  42_32, 48_50, and 52_69 are the separate
# abort/poor-handoff class.  82_93 is excluded from full-session LOSO because
# its synchronized worksheet stops at 180 s while the session continued to
# approximately 218 s.
CORE: List[str] = [
    "24_85", "34_100", "37_90", "38_94", "39_87", "41_97",
    "43_59", "44_87", "45_97", "46_80", "47_90", "49_94",
    "50_94", "51_83", "53_64", "54_74", "55_71", "56_50",
    "57_97", "58_81", "59_90", "60_77",
]
ABORT_CLASS = ["42_32", "48_50", "52_69"]
PARTIAL_SESSION = ["82_93"]

PRIMARY_EVENT = EventDefinition(
    dt=DT,
    window_s=5.0,
    range_threshold=0.03,
    slope_threshold_per_s=0.006,
    min_plateau_s=5.0,
    fill_gap_s=1.0,
    event_tolerance_s=3.0,
)


def _numeric(series: pd.Series) -> np.ndarray:
    return pd.to_numeric(series, errors="coerce").to_numpy(dtype=float)


def _fill_interp(t: np.ndarray, x: np.ndarray) -> np.ndarray:
    out = np.asarray(x, dtype=float).copy()
    good = np.isfinite(t) & np.isfinite(out)
    if not np.any(good):
        return np.zeros_like(out)
    if np.all(good):
        return out
    out[~good] = np.interp(t[~good], t[good], out[good])
    return out


def _calibration_end(df: pd.DataFrame, t: np.ndarray) -> float:
    """Infer the score handoff from duration minus displayed dwell totals."""
    dwell = []
    for name in ("dwell_active_s", "dwell_neutral_s", "dwell_calm_s"):
        values = _numeric(df[name]) if name in df else np.array([])
        finite = values[np.isfinite(values)]
        dwell.append(float(finite[0]) if len(finite) else 0.0)
    total_dwell = float(sum(dwell))
    tmax = float(np.nanmax(t))
    if total_dwell > 0 and 20.0 <= tmax - total_dwell <= 70.0:
        return float(tmax - total_dwell)
    # The observed Rev. 9/10 calibration distribution is 38–50 s.
    return 46.0


def _load_session(workbook: Path, sid: str) -> SessionArrays:
    df = pd.read_excel(workbook, sheet_name=sid)
    t = _numeric(df["t_s"])
    keep = np.isfinite(t)
    t = t[keep]
    order = np.argsort(t)
    t = t[order]

    bands = []
    for name in ("delta_dB", "theta_dB", "alpha_dB", "beta_dB"):
        x = _numeric(df[name])[keep][order]
        bands.append(_fill_interp(t, x))
    calm = _numeric(df["calm_relative"])[keep][order]
    # Calm is expected to begin at/after handoff.  Preserve NaN before scoring.
    calibration_s = _calibration_end(df, t)
    return SessionArrays(
        sid=sid,
        t=t,
        delta=bands[0],
        theta=bands[1],
        alpha=bands[2],
        beta=bands[3],
        calm=calm,
        calibration_s=calibration_s,
        session_duration_s=float(np.nanmax(t)),
    )


def load_sessions(workbook: Path = DEFAULT_WORKBOOK,
                  ids: Sequence[str] = CORE) -> Dict[str, SessionArrays]:
    if not workbook.exists():
        raise FileNotFoundError(f"Workbook not found: {workbook}")
    return {sid: _load_session(workbook, sid) for sid in ids}


RAW_SESSIONS: Dict[str, SessionArrays] = load_sessions()


def _postcal_arrays(session: SessionArrays) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    calm = np.asarray(session.calm, dtype=float)
    valid = (np.asarray(session.t) > session.calibration_s) & np.isfinite(calm)
    idx = np.where(valid)[0]
    if len(idx) < 2:
        raise ValueError(f"{session.sid}: fewer than two valid post-calibration samples")
    return idx, np.asarray(session.t)[idx], calm[idx]


# Final-script-compatible prepared dictionary.
session_data: Dict[str, Dict[str, np.ndarray]] = {}
for _sid, _session in RAW_SESSIONS.items():
    _idx, _times, _truth = _postcal_arrays(_session)
    _all_features = dynamics_features(_session, DynamicsParams(dt=DT))
    _mask = extract_plateau_mask(_truth, PRIMARY_EVENT)
    session_data[_sid] = {
        "session": _session,
        "indices": _idx,
        "times": _times,
        "truth": _truth,
        "features": _all_features[_idx],
        "mask": _mask,
    }


def fit_classifier(x: np.ndarray, y: np.ndarray, alpha: float = 0.001):
    """Regularized probability classifier with a stable constant fallback."""
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=int)
    if len(y) == 0:
        return ("constant_probability", 0.5)
    if len(np.unique(y)) < 2:
        return ("constant_probability", float(np.mean(y)))
    # Match the regularization convention of the preserved SGD/logistic models
    # approximately while remaining deterministic and easy to reproduce.
    c = 1.0 / max(alpha * len(y), 1e-6)
    model = Pipeline([
        ("scale", StandardScaler()),
        ("model", LogisticRegression(
            C=c, class_weight="balanced", solver="liblinear",
            max_iter=2000, random_state=3,
        )),
    ])
    model.fit(x, y)
    return model


def probability(row: np.ndarray, model) -> float:
    if isinstance(model, tuple) and model[0] == "constant_probability":
        return float(model[1])
    return float(model.predict_proba(np.asarray(row, dtype=float).reshape(1, -1))[0, 1])


def fit_ridge(x: np.ndarray, y: np.ndarray, alpha: float = 1000.0):
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    model = Pipeline([
        ("scale", StandardScaler()),
        ("model", Ridge(alpha=alpha)),
    ])
    model.fit(x, y)
    return model


def regression(row: np.ndarray, model) -> float:
    return float(model.predict(np.asarray(row, dtype=float).reshape(1, -1))[0])


def plateau_mask(y: np.ndarray,
                 definition: EventDefinition = PRIMARY_EVENT) -> np.ndarray:
    return extract_plateau_mask(np.asarray(y, dtype=float), definition)


def _transitions(mask: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    m = np.asarray(mask, dtype=bool)
    d = np.diff(m.astype(int))
    starts = np.where(d == 1)[0] + 1
    ends = np.where(d == -1)[0] + 1
    if len(m) and m[0]:
        starts = np.r_[0, starts]
    # We do not count a terminal truncated plateau as a release.
    return starts.astype(int), ends.astype(int)


def _match_events(true_idx: np.ndarray, pred_idx: np.ndarray,
                  tolerance_n: int) -> Tuple[int, int, int, List[float]]:
    true_idx = list(map(int, true_idx))
    pred_idx = list(map(int, pred_idx))
    used = set()
    errors: List[float] = []
    tp = 0
    for truth in true_idx:
        candidates = [(abs(pred - truth), j, pred) for j, pred in enumerate(pred_idx)
                      if j not in used and abs(pred - truth) <= tolerance_n]
        if candidates:
            _, j, pred = min(candidates)
            used.add(j)
            tp += 1
            errors.append((pred - truth) * DT)
    fp = len(pred_idx) - len(used)
    fn = len(true_idx) - tp
    return tp, fp, fn, errors


def _safe_corr(y: np.ndarray, p: np.ndarray) -> float:
    if len(y) < 3 or np.std(y) < 1e-12 or np.std(p) < 1e-12:
        return float("nan")
    return float(np.corrcoef(y, p)[0, 1])


def trace_metrics(y: np.ndarray, p: np.ndarray,
                  definition: EventDefinition = PRIMARY_EVENT) -> Dict[str, float]:
    y = np.asarray(y, dtype=float)
    p = np.asarray(p, dtype=float)
    n = min(len(y), len(p))
    y, p = y[:n], p[:n]
    good = np.isfinite(y) & np.isfinite(p)
    y, p = y[good], p[good]
    if len(y) < 2:
        raise ValueError("Need at least two finite paired samples")

    tm = plateau_mask(y, definition)
    pm = plateau_mask(p, definition)
    inter = int(np.sum(tm & pm))
    union = int(np.sum(tm | pm))
    tp_state = inter
    fp_state = int(np.sum(~tm & pm))
    fn_state = int(np.sum(tm & ~pm))
    iou = inter / union if union else 1.0
    f1 = 2 * tp_state / (2 * tp_state + fp_state + fn_state) if (2 * tp_state + fp_state + fn_state) else 1.0

    hold_delta = np.diff(p)
    true_hold_for_delta = tm[1:]
    hold_drift = float(np.mean(np.abs(hold_delta[true_hold_for_delta])) / DT) if np.any(true_hold_for_delta) else float("nan")
    hold_rmse = float(np.sqrt(np.mean((y[tm] - p[tm]) ** 2))) if np.any(tm) else float("nan")

    move = ~tm[1:]
    dy = np.diff(y)
    dp = np.diff(p)
    directional = move & (np.abs(dy) > 0.002)
    direction_acc = float(np.mean(np.sign(dy[directional]) == np.sign(dp[directional]))) if np.any(directional) else float("nan")

    ts, te = _transitions(tm)
    ps, pe = _transitions(pm)
    tol = max(1, int(round(definition.event_tolerance_s / definition.dt)))
    ctp, cfp, cfn, cerr = _match_events(ts, ps, tol)
    rtp, rfp, rfn, rerr = _match_events(te, pe, tol)

    return {
        "rmse": float(np.sqrt(np.mean((y - p) ** 2))),
        "mae": float(np.mean(np.abs(y - p))),
        "corr": _safe_corr(y, p),
        "plateau_iou": float(iou),
        "plateau_f1": float(f1),
        "hold_drift": hold_drift,
        "hold_rmse": hold_rmse,
        "direction_acc": direction_acc,
        "release_tp": int(rtp), "release_fp": int(rfp), "release_fn": int(rfn),
        "recapture_tp": int(ctp), "recapture_fp": int(cfp), "recapture_fn": int(cfn),
        "release_timing_mae_s": float(np.mean(np.abs(rerr))) if rerr else float("nan"),
        "recapture_timing_mae_s": float(np.mean(np.abs(cerr))) if cerr else float("nan"),
    }


def _event_f1(m: Mapping[str, float], prefix: str) -> float:
    tp = float(m[f"{prefix}_tp"]); fp = float(m[f"{prefix}_fp"]); fn = float(m[f"{prefix}_fn"])
    den = 2 * tp + fp + fn
    return 2 * tp / den if den else 1.0


def compound_loss(m: Mapping[str, float], coordinate_weight: float = 0.55) -> float:
    """Dual coordinate/event objective used for configuration selection."""
    corr = float(m.get("corr", 0.0))
    if not np.isfinite(corr):
        corr = 0.0
    coordinate = 0.70 * float(m["rmse"]) + 0.30 * (1.0 - corr) / 2.0
    state = (
        0.40 * (1.0 - float(m["plateau_iou"]))
        + 0.20 * (1.0 - float(m["plateau_f1"]))
        + 0.20 * (1.0 - _event_f1(m, "release"))
        + 0.20 * (1.0 - _event_f1(m, "recapture"))
    )
    return float(coordinate_weight * coordinate + (1.0 - coordinate_weight) * state)


class CurrentLatent:
    """Compatibility wrapper around the preserved latent capture dynamics."""
    def __init__(self):
        self.model = LatentCaptureDynamics(DynamicsParams(dt=DT))

    def fit(self, ids: Sequence[str]) -> "CurrentLatent":
        self.model.fit({sid: RAW_SESSIONS[sid] for sid in ids})
        return self

    def predict(self, sid: str, initial: float) -> np.ndarray:
        t, tail = self.model.predict(RAW_SESSIONS[sid], float(initial))
        truth = session_data[sid]["truth"]
        # LatentCaptureDynamics returns valid[1:], so restore the supplied initial.
        out = np.r_[float(initial), np.asarray(tail, dtype=float)]
        if len(out) < len(truth):
            out = np.pad(out, (0, len(truth) - len(out)), mode="edge")
        return out[:len(truth)]


@dataclass(frozen=True)
class EventFSMConfig:
    capture_threshold: float = 0.50
    release_threshold: float = 0.50
    capture_dwell_s: float = 2.0
    release_dwell_s: float = 0.5
    minimum_hold_s: float = 3.0
    minimum_move_s: float = 1.0
    target_gain: float = 1.0
    move_clip: float = 0.06
    hold_gain: float = 0.10
    hold_clip: float = 0.01


FIXED_CFG = EventFSMConfig()


class DualHead:
    """Compatibility wrapper for the preserved dual-objective observer."""
    def __init__(self):
        self.model: Optional[DualObjectiveCalmObserver] = None

    @staticmethod
    def _params(cfg: EventFSMConfig) -> DualObjectiveParams:
        return DualObjectiveParams(
            event_definition=PRIMARY_EVENT,
            capture_threshold=cfg.capture_threshold,
            release_threshold=cfg.release_threshold,
            capture_dwell_s=cfg.capture_dwell_s,
            release_dwell_s=cfg.release_dwell_s,
            minimum_hold_s=cfg.minimum_hold_s,
            minimum_move_s=cfg.minimum_move_s,
            target_gain=cfg.target_gain,
            move_clip=cfg.move_clip,
            hold_gain=cfg.hold_gain,
            hold_clip=cfg.hold_clip,
            dynamics=DynamicsParams(dt=DT),
        )

    def fit(self, ids: Sequence[str], cfg: EventFSMConfig = FIXED_CFG) -> "DualHead":
        self.model = DualObjectiveCalmObserver(self._params(cfg))
        self.model.fit({sid: RAW_SESSIONS[sid] for sid in ids})
        return self

    def predict(self, sid: str, initial: float,
                cfg: EventFSMConfig = FIXED_CFG) -> np.ndarray:
        # The final integrated script fits with FIXED_CFG and calls with FIXED_CFG.
        if self.model is None:
            raise RuntimeError("Call fit() before predict().")
        result = self.model.predict(RAW_SESSIONS[sid], float(initial))
        truth = session_data[sid]["truth"]
        out = np.asarray(result.calm, dtype=float)
        if len(out) < len(truth):
            out = np.pad(out, (0, len(truth) - len(out)), mode="edge")
        return out[:len(truth)]


def _aligned_prior(sid: str, column: str,
                   target_t: np.ndarray,
                   prior_csv: Path) -> np.ndarray:
    """Interpolate only inside the source domain; never endpoint-extrapolate."""
    prior = pd.read_csv(prior_csv)
    g = prior[prior["session"] == sid].sort_values("time_s")
    if g.empty:
        return np.full(len(target_t), np.nan)
    source_t = g["time_s"].to_numpy(float)
    source_y = g[column].to_numpy(float)
    out = np.full(len(target_t), np.nan)
    inside = (target_t >= source_t.min()) & (target_t <= source_t.max())
    out[inside] = np.interp(target_t[inside], source_t, source_y)
    return out


# -----------------------------------------------------------------------------
# Outer LOSO
# -----------------------------------------------------------------------------


def _aggregate(metrics: Mapping[str, Mapping[str, float]]) -> Dict[str, float]:
    rows = list(metrics.values())
    keys = ["rmse", "mae", "corr", "plateau_iou", "plateau_f1",
            "hold_drift", "hold_rmse", "direction_acc"]
    out = {k: float(np.nanmean([r[k] for r in rows])) for k in keys}
    for prefix in ("release", "recapture"):
        tp = int(sum(int(r[f"{prefix}_tp"]) for r in rows))
        fp = int(sum(int(r[f"{prefix}_fp"]) for r in rows))
        fn = int(sum(int(r[f"{prefix}_fn"]) for r in rows))
        out[f"{prefix}_tp"] = tp; out[f"{prefix}_fp"] = fp; out[f"{prefix}_fn"] = fn
        den = 2 * tp + fp + fn
        out[f"{prefix}_f1_micro"] = float(2 * tp / den) if den else 1.0
    out["compound_loss"] = float(np.mean([compound_loss(r, 0.55) for r in rows]))
    return out


def _paired(a: Mapping[str, Mapping[str, float]],
            b: Mapping[str, Mapping[str, float]], key: str,
            alternative: str) -> Dict[str, float]:
    x = np.asarray([a[s][key] for s in CORE], dtype=float)
    y = np.asarray([b[s][key] for s in CORE], dtype=float)
    good = np.isfinite(x) & np.isfinite(y)
    x, y = x[good], y[good]
    try:
        wp = float(wilcoxon(x, y, alternative=alternative).pvalue)
    except Exception:
        wp = float("nan")
    try:
        tp = float(ttest_rel(x, y, alternative=alternative).pvalue)
    except Exception:
        tp = float("nan")
    return {"mean_a": float(np.mean(x)), "mean_b": float(np.mean(y)),
            "wilcoxon_p": wp, "t_p": tp}


def run_loso(output_dir: Path = BASE,
             prior_csv: Path = BASE / "REV10_1_LOSO_predictions(1).csv",
             smoke: bool = False) -> Dict[str, object]:
    ids = CORE[:1] if smoke else CORE
    predictions: List[Dict[str, float]] = []
    metric_rows: List[Dict[str, float]] = []
    selected_rows: List[Dict[str, float]] = []
    all_metrics: Dict[str, Dict[str, Dict[str, float]]] = {
        "rev9": {}, "current": {}, "dual": {}
    }

    # Small predeclared grid.  Selection is nested: each outer test session is
    # excluded when choosing among these configurations on the training folds.
    configs = [
        EventFSMConfig(.45, .45, 2.0, .5, 3.0, 1.0, 1.0, .06, .10, .01),
        EventFSMConfig(.50, .50, 2.0, .5, 3.0, 1.0, 1.0, .06, .10, .01),
        EventFSMConfig(.55, .50, 3.0, .5, 5.0, 1.0, 1.0, .06, .05, .01),
    ]

    for oi, test_sid in enumerate(ids):
        train = ([s for s in CORE if s != test_sid][:4] if smoke else [s for s in CORE if s != test_sid])
        truth = session_data[test_sid]["truth"]
        times = session_data[test_sid]["times"]

        current = CurrentLatent().fit(train)
        p_current = current.predict(test_sid, float(truth[0]))

        # Inner two-way cross-fit score for configuration selection.
        if smoke:
            cfg_losses = [0.0] + [float("inf")] * (len(configs) - 1)
            best_i = 0
            best_cfg = configs[0]
        else:
            halves = [train[::2], train[1::2]]
            cfg_losses = []
            for cfg in configs:
                fold_losses = []
                for valid_ids in halves:
                    fit_ids = [s for s in train if s not in valid_ids]
                    if not fit_ids or not valid_ids:
                        continue
                    model = DualHead().fit(fit_ids, cfg)
                    for sid in valid_ids:
                        yy = session_data[sid]["truth"]
                        pp = model.predict(sid, float(yy[0]), cfg)
                        fold_losses.append(compound_loss(trace_metrics(yy, pp), .55))
                cfg_losses.append(float(np.mean(fold_losses)) if fold_losses else float("inf"))
            best_i = int(np.argmin(cfg_losses))
            best_cfg = configs[best_i]

        dual = DualHead().fit(train, best_cfg)
        p_dual = dual.predict(test_sid, float(truth[0]), best_cfg)

        p_rev9 = _aligned_prior(test_sid, "rev9_pred", times, prior_csv) if prior_csv.exists() else np.full(len(times), np.nan)
        valid_r9 = np.isfinite(p_rev9)
        # Metrics for Rev9 are computed strictly on its actual timestamp domain.
        if np.sum(valid_r9) >= 3:
            m_rev9 = trace_metrics(truth[valid_r9], p_rev9[valid_r9])
        else:
            m_rev9 = {k: float("nan") for k in trace_metrics(truth, p_current).keys()}
        m_current = trace_metrics(truth, p_current)
        m_dual = trace_metrics(truth, p_dual)
        all_metrics["rev9"][test_sid] = m_rev9
        all_metrics["current"][test_sid] = m_current
        all_metrics["dual"][test_sid] = m_dual

        row = {"session": test_sid, "best_config_index": best_i, **asdict(best_cfg)}
        for name, mm in (("rev9", m_rev9), ("current_rev10", m_current), ("dual_rev10", m_dual)):
            for key, value in mm.items():
                row[f"{name}_{key}"] = value
        metric_rows.append(row)
        selected_rows.append({"session": test_sid, "best_config_index": best_i,
                              "inner_compound_loss": cfg_losses[best_i], **asdict(best_cfg)})

        true_mask = plateau_mask(truth)
        dual_mask = plateau_mask(p_dual)
        for i, t in enumerate(times):
            predictions.append({
                "session": test_sid, "time_s": float(t), "calm_real": float(truth[i]),
                "rev9_pred": float(p_rev9[i]) if np.isfinite(p_rev9[i]) else np.nan,
                "current_rev10_pred": float(p_current[i]),
                "dual_rev10_pred": float(p_dual[i]),
                "true_captured": int(true_mask[i]),
                "dual_predicted_captured": int(dual_mask[i]),
            })
        print(f"{oi+1:02d}/{len(ids)} {test_sid} cfg={best_i}", flush=True)

    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(metric_rows).to_csv(out / "REV10_DUAL_OBJECTIVE_REGENERATED_LOSO_METRICS.csv", index=False)
    pd.DataFrame(predictions).to_csv(out / "REV10_DUAL_OBJECTIVE_REGENERATED_LOSO_PREDICTIONS.csv", index=False)
    pd.DataFrame(selected_rows).to_csv(out / "REV10_DUAL_OBJECTIVE_REGENERATED_SELECTED_CONFIGS.csv", index=False)

    macro = {name: _aggregate(mm) for name, mm in all_metrics.items()}
    tests = {
        "rmse_dual_vs_current": _paired(all_metrics["dual"], all_metrics["current"], "rmse", "less"),
        "corr_dual_vs_current": _paired(all_metrics["dual"], all_metrics["current"], "corr", "greater"),
        "iou_dual_vs_current": _paired(all_metrics["dual"], all_metrics["current"], "plateau_iou", "greater"),
    } if not smoke else {}
    summary = {
        "core": ids,
        "abort_class": ABORT_CLASS,
        "partial_session_excluded": PARTIAL_SESSION,
        "workbook": str(DEFAULT_WORKBOOK),
        "event_definition": asdict(PRIMARY_EVENT),
        "macro": macro,
        "tests": tests,
        "reconstruction_note": "Reconstructed driver; endpoint extrapolation bug removed.",
    }
    (out / "REV10_DUAL_OBJECTIVE_REGENERATED_SUMMARY.json").write_text(
        json.dumps(summary, indent=2, allow_nan=True), encoding="utf-8"
    )
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=BASE)
    parser.add_argument("--smoke", action="store_true", help="Run only two outer folds")
    args = parser.parse_args()
    result = run_loso(args.output_dir, smoke=args.smoke)
    print(json.dumps(result["macro"], indent=2, allow_nan=True))


if __name__ == "__main__":
    main()
