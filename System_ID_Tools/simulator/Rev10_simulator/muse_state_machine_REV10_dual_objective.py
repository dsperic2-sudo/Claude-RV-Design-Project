#!/usr/bin/env python3
"""
muse_state_machine_REV10.py

Revision 10 clean-room primary-operating-regime model for the mapping

    EEG(t) -> learned dynamics / state observer -> calm(t)

This is NOT a decompilation or claim about Muse proprietary code. It is a
cross-session system-identification model trained from synchronized EEG band
traces and displayed Calm traces.

Two operating modes are deliberately separated:

1. STRICT EEG-ONLY MODE
   Predicts the absolute Calm trace from calibration and post-calibration EEG
   alone. No observed Calm value from the held-out session is used.

2. STATE-INITIALIZED HYBRID MODE
   Uses the first observed Calm level as the initial state of the renderer,
   then blends a learned nonlinear dynamics model with the strict absolute
   observer. This is appropriate when the current displayed state is available
   at handoff. It must not be described as pure EEG-only prediction.

Revision 10 retains the strict EEG-only observer as a diagnostic module, but its
best-performing primary-regime path is a state-initialized renderer with a slowly
evolving latent hold-confidence state. The confidence state integrates the learned
HOLD/MOVE probability over time and imposes hysteresis-like persistence before the
displayed state is allowed to move. This model was selected using leave-one-session-
out analysis on the predeclared primary operating regime; calibration-failure
sessions remain a separate supervisory/abort class.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional, Tuple
import itertools
import math

import numpy as np
from sklearn.base import clone
from sklearn.cross_decomposition import PLSRegression
from sklearn.linear_model import LogisticRegression, Ridge, SGDClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler


BAND_NAMES = ("delta", "theta", "alpha", "beta")


@dataclass
class SessionArrays:
    sid: str
    t: np.ndarray
    delta: np.ndarray
    theta: np.ndarray
    alpha: np.ndarray
    beta: np.ndarray
    calm: Optional[np.ndarray]
    calibration_s: float
    session_duration_s: Optional[float] = None

    def bands(self) -> np.ndarray:
        return np.column_stack([self.delta, self.theta, self.alpha, self.beta])

    def duration(self) -> float:
        if self.session_duration_s is not None:
            return float(self.session_duration_s)
        return float(np.nanmax(self.t))


@dataclass
class StrictParams:
    ridge_alpha: float = 30000.0
    pls_components: int = 1
    dt: float = 0.5
    clip_low: float = -1.2
    clip_high: float = 1.2


@dataclass
class DynamicsParams:
    dt: float = 0.5
    movement_epsilon: float = 0.02
    classifier_alpha: float = 0.001
    delta_ridge_alpha: float = 1000.0
    clip_low: float = -1.2
    clip_high: float = 1.2

    # Revision 10 latent capture-state parameters.
    # hold_confidence approaches 1 when learned MOVE probability remains low.
    hold_confidence_alpha: float = 0.10
    release_probability_threshold: float = 0.25
    initial_hold_confidence: float = 0.80
    delta_clip: float = 0.06


@dataclass
class HybridParams:
    dynamic_weight: float = 0.40
    strict: StrictParams = field(default_factory=StrictParams)
    dynamics: DynamicsParams = field(default_factory=DynamicsParams)


def _fill_nan(x: np.ndarray) -> np.ndarray:
    x = np.asarray(x, dtype=float).copy()
    good = np.isfinite(x)
    if good.all():
        return x
    if not good.any():
        return np.zeros_like(x)
    idx = np.arange(len(x))
    x[~good] = np.interp(idx[~good], idx[good], x[good])
    return x


def _median_scale(x: np.ndarray) -> Tuple[float, float]:
    x = np.asarray(x, dtype=float)
    x = x[np.isfinite(x)]
    if len(x) == 0:
        return 0.0, 1.0
    med = float(np.median(x))
    mad = float(np.median(np.abs(x - med)))
    return med, max(1.4826 * mad, 1e-3)


def _ema(x: np.ndarray, tau_s: float, dt: float) -> np.ndarray:
    if tau_s <= 0:
        return np.asarray(x, dtype=float).copy()
    a = 1.0 - math.exp(-dt / tau_s)
    out = np.empty_like(x, dtype=float)
    out[0] = float(x[0])
    for i in range(1, len(x)):
        out[i] = a * float(x[i]) + (1.0 - a) * out[i - 1]
    return out


def _rolling_stats(x: np.ndarray, window_n: int) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    mean = np.empty(len(x), dtype=float)
    std = np.empty(len(x), dtype=float)
    slope = np.empty(len(x), dtype=float)
    for i in range(len(x)):
        start = max(0, i - window_n + 1)
        w = x[start:i + 1]
        mean[i] = float(np.mean(w))
        std[i] = float(np.std(w))
        if len(w) < 2:
            slope[i] = 0.0
        else:
            xx = np.arange(len(w), dtype=float)
            xc = xx - xx.mean()
            slope[i] = float(np.dot(xc, w - w.mean()) / (np.dot(xc, xc) + 1e-12))
    return mean, std, slope


def _rolling_covcorr(x: np.ndarray, y: np.ndarray, window_n: int) -> Tuple[np.ndarray, np.ndarray]:
    cov = np.empty(len(x), dtype=float)
    corr = np.empty(len(x), dtype=float)
    for i in range(len(x)):
        start = max(0, i - window_n + 1)
        xx = x[start:i + 1]
        yy = y[start:i + 1]
        if len(xx) < 2:
            cov[i] = 0.0
            corr[i] = 0.0
            continue
        xc = xx - xx.mean()
        yc = yy - yy.mean()
        cov[i] = float(np.mean(xc * yc))
        corr[i] = cov[i] / (float(np.std(xx) * np.std(yy)) + 1e-9)
    return cov, corr


def calibration_features(session: SessionArrays) -> Tuple[np.ndarray, List[str], List[Tuple[float, float]]]:
    t = np.asarray(session.t, dtype=float)
    b = np.column_stack([_fill_nan(x) for x in session.bands().T])
    mask = t <= session.calibration_s
    if int(mask.sum()) < 8:
        mask = np.arange(len(t)) < min(80, len(t))

    features: List[float] = []
    names: List[str] = []
    med_scales: List[Tuple[float, float]] = []

    for j, band_name in enumerate(BAND_NAMES):
        x = b[mask, j]
        med, scale = _median_scale(x)
        med_scales.append((med, scale))
        mean = float(np.mean(x))
        std = float(np.std(x))
        q10, q25, q75, q90 = np.quantile(x, [0.10, 0.25, 0.75, 0.90])
        tt = t[mask] - t[mask][0]
        if len(tt) >= 3:
            p2 = np.polyfit(tt, x, 2)
            slope = float(p2[1])
            curvature = float(p2[0])
        else:
            slope = 0.0
            curvature = 0.0
        quarter = max(1, len(x) // 4)
        end_start = float(np.median(x[-quarter:]) - np.median(x[:quarter]))
        peak_i = int(np.argmax(x))
        trough_i = int(np.argmin(x))
        denom = max(float(tt[-1]), 1e-6)
        vals = [
            med, scale, mean, std, float(q10), float(q25), float(q75), float(q90),
            slope, curvature, end_start, float(tt[peak_i] / denom),
            float(tt[trough_i] / denom), float(x.max() - med), float(med - x.min()),
        ]
        labels = (
            "med", "rscale", "mean", "std", "q10", "q25", "q75", "q90",
            "slope", "curv", "endstart", "peak_t", "trough_t", "peak_prom", "trough_prom",
        )
        features.extend(vals)
        names.extend([f"cal_{band_name}_{label}" for label in labels])

    z = np.column_stack([
        (b[mask, j] - med_scales[j][0]) / med_scales[j][1] for j in range(4)
    ])
    for a, c in itertools.combinations(range(4), 2):
        cv = float(np.cov(z[:, a], z[:, c], ddof=0)[0, 1]) if len(z) > 1 else 0.0
        if len(z) > 2 and np.std(z[:, a]) > 0 and np.std(z[:, c]) > 0:
            cr = float(np.corrcoef(z[:, a], z[:, c])[0, 1])
        else:
            cr = 0.0
        features.extend([cv, cr])
        names.extend([f"cal_cov_{a}{c}", f"cal_corr_{a}{c}"])

    covariance = np.cov(z.T, ddof=0) if len(z) > 1 else np.eye(4)
    eigenvalues = np.linalg.eigvalsh(covariance)
    features.extend(eigenvalues.tolist())
    features.extend([float(np.trace(covariance)), float(np.linalg.det(covariance + 1e-6 * np.eye(4)))])
    names.extend([f"cal_eig{i}" for i in range(4)])
    names.extend(["cal_cov_trace", "cal_cov_det"])
    features.extend([float(session.calibration_s), float(t[mask][0]), float(t[mask][-1]), float(mask.sum())])
    names.extend(["cal_duration", "cal_t0", "cal_tend", "cal_n"])
    return np.asarray(features, dtype=float), names, med_scales


def strict_features(session: SessionArrays, params: StrictParams) -> Tuple[np.ndarray, List[str], np.ndarray]:
    t = np.asarray(session.t, dtype=float)
    b = np.column_stack([_fill_nan(x) for x in session.bands().T])
    cfeat, cnames, med_scales = calibration_features(session)
    z = np.column_stack([(b[:, j] - med_scales[j][0]) / med_scales[j][1] for j in range(4)])

    blocks: List[np.ndarray] = [b, z]
    names: List[str] = [f"abs_{n}" for n in BAND_NAMES] + [f"z_{n}" for n in BAND_NAMES]

    composite = np.column_stack([
        z[:, 0] + z[:, 1], z[:, 2] + z[:, 3], z[:, 3] - z[:, 2],
        z[:, 2] - (z[:, 0] + z[:, 1]) / 2.0,
        z[:, 3] - (z[:, 0] + z[:, 1]) / 2.0,
        z[:, 0] - z[:, 1], z[:, 0] - z[:, 2], z[:, 0] - z[:, 3],
        z[:, 1] - z[:, 2], z[:, 1] - z[:, 3], z[:, 2] - z[:, 3],
        z[:, 0] * z[:, 1], z[:, 2] * z[:, 3], (z[:, 0] + z[:, 1]) ** 2,
    ])
    blocks.append(composite)
    names.extend([
        "z_dt_sum", "z_ab_sum", "z_b_minus_a", "z_a_minus_slow", "z_b_minus_slow",
        "z_d_minus_theta", "z_d_minus_alpha", "z_d_minus_beta", "z_theta_minus_alpha",
        "z_theta_minus_beta", "z_alpha_minus_beta", "z_dtheta_product", "z_ab_product", "z_dt_square",
    ])

    d1 = np.vstack([np.zeros(4), np.diff(z, axis=0)]) / params.dt
    d2 = np.vstack([np.zeros(4), np.diff(d1, axis=0)]) / params.dt
    blocks.extend([d1, d2])
    names.extend([f"dz1_{n}" for n in BAND_NAMES])
    names.extend([f"dz2_{n}" for n in BAND_NAMES])

    for tau in (1.0, 2.0, 5.0, 10.0, 20.0, 40.0):
        ez = np.column_stack([_ema(z[:, j], tau, params.dt) for j in range(4)])
        blocks.append(ez)
        names.extend([f"ema{tau:g}_{n}" for n in BAND_NAMES])
        blocks.append(_ema(z[:, 0] + z[:, 1], tau, params.dt).reshape(-1, 1))
        names.append(f"ema{tau:g}_dt")

    pairs = list(itertools.combinations(range(4), 2))
    for seconds in (2.0, 5.0, 10.0, 20.0, 40.0):
        window_n = max(2, int(round(seconds / params.dt)))
        columns: List[np.ndarray] = []
        local_names: List[str] = []
        for j, band_name in enumerate(BAND_NAMES):
            mean, std, slope = _rolling_stats(z[:, j], window_n)
            columns.extend([mean, std, slope])
            local_names.extend([
                f"roll{seconds:g}_mean_{band_name}",
                f"roll{seconds:g}_std_{band_name}",
                f"roll{seconds:g}_slope_{band_name}",
            ])
        if seconds >= 5.0:
            for a, c in pairs:
                cv, cr = _rolling_covcorr(z[:, a], z[:, c], window_n)
                columns.extend([cv, cr])
                local_names.extend([f"roll{seconds:g}_cov_{a}{c}", f"roll{seconds:g}_corr_{a}{c}"])
        blocks.append(np.column_stack(columns))
        names.extend(local_names)

    elapsed = np.maximum(0.0, t - session.calibration_s)
    post_duration = max(session.duration() - session.calibration_s, 1.0)
    phase = elapsed / post_duration
    time_features = np.column_stack([
        elapsed / 180.0,
        np.log1p(elapsed),
        phase,
        phase ** 2,
        np.sin(2.0 * np.pi * phase),
        np.cos(2.0 * np.pi * phase),
        (t <= session.calibration_s).astype(float),
    ])
    blocks.append(time_features)
    names.extend(["elapsed180", "log_elapsed", "phase", "phase2", "sin_phase", "cos_phase", "is_cal"])

    blocks.append(np.tile(cfeat, (len(t), 1)))
    names.extend(cnames)

    x = np.column_stack(blocks)
    x[~np.isfinite(x)] = 0.0
    return x, names, cfeat


def dynamics_features(session: SessionArrays, params: DynamicsParams) -> np.ndarray:
    t = np.asarray(session.t, dtype=float)
    bands = np.column_stack([_fill_nan(x) for x in session.bands().T])
    calibration = t <= session.calibration_s
    if int(calibration.sum()) < 8:
        calibration = np.arange(len(t)) < min(80, len(t))

    normalized = []
    for j in range(4):
        med, scale = _median_scale(bands[calibration, j])
        normalized.append((bands[:, j] - med) / scale)
    dz, tz, az, bz = normalized
    signals = np.column_stack([
        dz, tz, az, bz,
        dz + tz,
        az - (dz + tz) / 2.0,
        bz - az,
    ])

    blocks = [signals, np.vstack([np.zeros(signals.shape[1]), np.diff(signals, axis=0)])]
    for tau in (2.0, 5.0, 10.0, 20.0):
        blocks.append(np.column_stack([_ema(signals[:, j], tau, params.dt) for j in range(signals.shape[1])]))
    for seconds in (5.0, 10.0, 20.0):
        window_n = max(2, int(seconds / params.dt))
        columns: List[np.ndarray] = []
        for j in range(signals.shape[1]):
            columns.extend(_rolling_stats(signals[:, j], window_n))
        blocks.append(np.column_stack(columns))
    elapsed = np.maximum(0.0, t - session.calibration_s)
    blocks.append(np.column_stack([elapsed / 180.0, np.log1p(elapsed)]))
    x = np.column_stack(blocks)
    x[~np.isfinite(x)] = 0.0
    return x


class StrictEEGObserver:
    """Absolute Calm predictor with no held-out-session Calm input."""

    def __init__(self, params: StrictParams = StrictParams()):
        self.params = params
        self.calibration_scaler = StandardScaler()
        self.offset_model = PLSRegression(n_components=params.pls_components, scale=False)
        self.dynamic_scaler = StandardScaler()
        self.dynamic_model = Ridge(alpha=params.ridge_alpha, solver="lsqr")
        self._fit = False

    @staticmethod
    def _valid_mask(session: SessionArrays) -> np.ndarray:
        if session.calm is None:
            return np.asarray(session.t) > session.calibration_s
        return (np.asarray(session.t) > session.calibration_s) & np.isfinite(session.calm)

    def fit(self, sessions: Dict[str, SessionArrays]) -> "StrictEEGObserver":
        calibration_rows = []
        session_means = []
        dynamic_rows = []
        dynamic_targets = []
        sample_weights = []

        for session in sessions.values():
            if session.calm is None:
                raise ValueError("Training sessions require calm ground truth.")
            x, _, cfeat = strict_features(session, self.params)
            mask = self._valid_mask(session)
            if not np.any(mask):
                continue
            y = np.asarray(session.calm, dtype=float)[mask]
            session_mean = float(np.mean(y))
            calibration_rows.append(cfeat)
            session_means.append(session_mean)
            dynamic_rows.append(x[mask])
            dynamic_targets.append(y - session_mean)
            sample_weights.append(np.full(len(y), 1.0 / len(y)))

        c = np.vstack(calibration_rows)
        offsets = np.asarray(session_means, dtype=float)
        c_scaled = self.calibration_scaler.fit_transform(c)
        self.offset_model.fit(c_scaled, offsets)

        x_pool = np.vstack(dynamic_rows)
        y_pool = np.concatenate(dynamic_targets)
        weights = np.concatenate(sample_weights)
        weights *= len(weights) / weights.sum()
        x_scaled = self.dynamic_scaler.fit_transform(x_pool)
        self.dynamic_model.fit(x_scaled, y_pool, sample_weight=weights)
        self._fit = True
        return self

    def predict(self, session: SessionArrays) -> Tuple[np.ndarray, np.ndarray]:
        if not self._fit:
            raise RuntimeError("Call fit() before predict().")
        x, _, cfeat = strict_features(session, self.params)
        mask = np.asarray(session.t) > session.calibration_s
        if session.calm is not None:
            # Match the digitized ground-truth coverage when evaluating.
            mask &= np.isfinite(session.calm)
        offset = float(np.asarray(self.offset_model.predict(
            self.calibration_scaler.transform(cfeat.reshape(1, -1))
        )).ravel()[0])
        centered = self.dynamic_model.predict(self.dynamic_scaler.transform(x[mask]))
        pred = np.clip(offset + centered, self.params.clip_low, self.params.clip_high)
        return np.asarray(session.t)[mask], pred


class LatentCaptureDynamics:
    """
    Revision 10 state-initialized nonlinear renderer.

    The learned classifier supplies an instantaneous MOVE probability. A slowly
    evolving latent hold-confidence state integrates that probability:

        H[t] = (1-a) H[t-1] + a (1-P_move[t])

    The renderer remains fixed while (1-H[t]) is below the release threshold.
    When release is qualified, a bounded learned delta is applied.

    This is not claimed to be Muse's proprietary implementation. It is the
    lowest-error clean-room state observer found for the selected primary
    operating regime in the current dataset.
    """

    def __init__(self, params: DynamicsParams = DynamicsParams()):
        self.params = params
        self.move_classifier = Pipeline([
            ("scale", StandardScaler()),
            ("model", SGDClassifier(
                loss="log_loss",
                alpha=params.classifier_alpha,
                max_iter=1500,
                class_weight="balanced",
                random_state=3,
            )),
        ])
        self.delta_estimator = Pipeline([
            ("scale", StandardScaler()),
            ("model", Ridge(alpha=params.delta_ridge_alpha)),
        ])
        self._fit = False

    @staticmethod
    def _state_features(eeg_row: np.ndarray, history: List[float]) -> np.ndarray:
        current = history[-1]
        recent_delta = current - history[-2] if len(history) >= 2 else 0.0
        recent_velocity = (current - history[-4]) / 1.5 if len(history) >= 4 else 0.0
        return np.r_[eeg_row, current, recent_delta, recent_velocity]

    def fit(self, sessions: Dict[str, SessionArrays]) -> "LatentCaptureDynamics":
        rows: List[np.ndarray] = []
        move_labels: List[int] = []
        deltas: List[float] = []

        for session in sessions.values():
            if session.calm is None:
                raise ValueError("Training sessions require calm ground truth.")
            features = dynamics_features(session, self.params)
            calm = np.asarray(session.calm, dtype=float)
            valid = np.where(
                (np.asarray(session.t) > session.calibration_s) & np.isfinite(calm)
            )[0]

            for k in range(1, len(valid)):
                i = valid[k]
                previous = valid[k - 1]
                if i != previous + 1:
                    continue

                history = [float(calm[previous])]
                if previous >= 1 and np.isfinite(calm[previous - 1]):
                    history.insert(0, float(calm[previous - 1]))
                if previous >= 3 and np.isfinite(calm[previous - 3]):
                    while len(history) < 4:
                        history.insert(0, float(calm[previous - 3]))

                rows.append(self._state_features(features[i], history))
                delta = float(calm[i] - calm[previous])
                deltas.append(delta)
                move_labels.append(int(abs(delta) > self.params.movement_epsilon))

        x = np.asarray(rows, dtype=float)
        labels = np.asarray(move_labels, dtype=int)
        self.move_classifier.fit(x, labels)
        self.delta_estimator.fit(x, np.asarray(deltas, dtype=float))
        self._fit = True
        return self

    def predict(
        self,
        session: SessionArrays,
        initial_level: float,
    ) -> Tuple[np.ndarray, np.ndarray]:
        if not self._fit:
            raise RuntimeError("Call fit() before predict().")

        features = dynamics_features(session, self.params)
        calm = None if session.calm is None else np.asarray(session.calm, dtype=float)
        mask = np.asarray(session.t) > session.calibration_s
        if calm is not None:
            mask &= np.isfinite(calm)
        valid = np.where(mask)[0]

        if len(valid) <= 1:
            return np.array([], dtype=float), np.array([], dtype=float)

        history = [float(initial_level)] * 4
        hold_confidence = float(self.params.initial_hold_confidence)
        times: List[float] = []
        output: List[float] = []

        for i in valid[1:]:
            row = self._state_features(features[i], history).reshape(1, -1)
            move_probability = float(
                self.move_classifier.predict_proba(row)[0, 1]
            )

            a = float(self.params.hold_confidence_alpha)
            hold_confidence = (
                (1.0 - a) * hold_confidence
                + a * (1.0 - move_probability)
            )

            release_probability = 1.0 - hold_confidence
            if release_probability >= self.params.release_probability_threshold:
                delta = float(self.delta_estimator.predict(row)[0])
                delta = float(np.clip(
                    delta,
                    -self.params.delta_clip,
                    self.params.delta_clip,
                ))
                next_level = history[-1] + delta
            else:
                next_level = history[-1]

            next_level = float(np.clip(
                next_level,
                self.params.clip_low,
                self.params.clip_high,
            ))
            history = history[1:] + [next_level]
            times.append(float(session.t[i]))
            output.append(next_level)

        return np.asarray(times), np.asarray(output)


# Backward-compatible descriptive alias.
StateInitializedDynamics = LatentCaptureDynamics


class HybridCalmObserver:
    """Strict absolute observer plus state-initialized learned dynamics."""

    def __init__(self, params: HybridParams = HybridParams()):
        self.params = params
        self.strict = StrictEEGObserver(params.strict)
        self.dynamics = LatentCaptureDynamics(params.dynamics)
        self._fit = False

    def fit(self, sessions: Dict[str, SessionArrays]) -> "HybridCalmObserver":
        self.strict.fit(sessions)
        self.dynamics.fit(sessions)
        self._fit = True
        return self

    def predict_strict(self, session: SessionArrays) -> Tuple[np.ndarray, np.ndarray]:
        return self.strict.predict(session)

    def predict(self, session: SessionArrays, initial_level: Optional[float] = None) -> Tuple[np.ndarray, np.ndarray]:
        """
        If initial_level is None, return strict EEG-only prediction.
        If initial_level is supplied, blend state-initialized dynamics with the
        strict absolute observer using dynamic_weight.
        """
        if not self._fit:
            raise RuntimeError("Call fit() before predict().")
        strict_t, strict_y = self.strict.predict(session)
        if initial_level is None:
            return strict_t, strict_y

        dyn_t, dyn_y = self.dynamics.predict(session, float(initial_level))
        if len(dyn_t) == 0:
            return strict_t, strict_y

        strict_map = {round(float(t), 6): float(y) for t, y in zip(strict_t, strict_y)}
        times: List[float] = []
        output: List[float] = []
        w = float(self.params.dynamic_weight)
        for t, dy in zip(dyn_t, dyn_y):
            key = round(float(t), 6)
            if key not in strict_map:
                continue
            sy = strict_map[key]
            times.append(float(t))
            output.append((1.0 - w) * sy + w * float(dy))
        return np.asarray(times), np.asarray(output)



# =====================================================================
# Revision 10 dual-objective capture-state observer
# =====================================================================

@dataclass(frozen=True)
class EventDefinition:
    """Frozen rules used to derive captured/flat intervals from training traces."""
    dt: float = 0.5
    window_s: float = 5.0
    range_threshold: float = 0.03
    slope_threshold_per_s: float = 0.006
    min_plateau_s: float = 5.0
    fill_gap_s: float = 1.0
    event_tolerance_s: float = 3.0


def _boolean_runs(mask: np.ndarray) -> List[Tuple[int, int]]:
    mask = np.asarray(mask, dtype=bool)
    out: List[Tuple[int, int]] = []
    start: Optional[int] = None
    for i, value in enumerate(mask):
        if value and start is None:
            start = i
        elif not value and start is not None:
            out.append((start, i - 1))
            start = None
    if start is not None:
        out.append((start, len(mask) - 1))
    return out


def extract_plateau_mask(
    calm: np.ndarray,
    definition: EventDefinition = EventDefinition(),
) -> np.ndarray:
    """
    Convert a rendered Calm trace into a frozen CAPTURED/MOVING target mask.

    A sample is provisionally flat when the local range and local linear slope
    remain below fixed tolerances. Short gaps are filled and short candidate
    runs are removed. These rules are training labels for the clean-room model;
    they are not claims about Muse's proprietary implementation.
    """
    y = np.asarray(calm, dtype=float)
    n = len(y)
    half = max(1, int(round(definition.window_s / definition.dt)) // 2)
    mask = np.zeros(n, dtype=bool)

    for i in range(n):
        start = max(0, i - half)
        stop = min(n, i + half + 1)
        window = y[start:stop]
        if len(window) < 3 or not np.all(np.isfinite(window)):
            continue
        xx = np.arange(len(window), dtype=float) * definition.dt
        xc = xx - xx.mean()
        slope = float(np.dot(xc, window - window.mean()) / (np.dot(xc, xc) + 1e-12))
        mask[i] = (
            float(np.ptp(window)) <= definition.range_threshold
            and abs(slope) <= definition.slope_threshold_per_s
        )

    max_gap = int(round(definition.fill_gap_s / definition.dt))
    for start, stop in _boolean_runs(~mask):
        if start > 0 and stop < n - 1 and stop - start + 1 <= max_gap:
            mask[start:stop + 1] = True

    min_len = int(round(definition.min_plateau_s / definition.dt))
    for start, stop in _boolean_runs(mask):
        if stop - start + 1 < min_len:
            mask[start:stop + 1] = False
    return mask


def _plateau_transitions(mask: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    mask = np.asarray(mask, dtype=bool)
    starts = np.flatnonzero(mask & ~np.r_[False, mask[:-1]])
    ends = np.flatnonzero(mask & ~np.r_[mask[1:], False])
    return starts[starts > 0], ends[ends < len(mask) - 1]


@dataclass
class DualObjectiveParams:
    """Default parameters from the strict nested Revision 10 event-aware run."""
    dynamics: DynamicsParams = field(default_factory=DynamicsParams)
    event_definition: EventDefinition = field(default_factory=EventDefinition)
    event_horizon_s: float = 3.0
    hazard_C: float = 0.05

    capture_threshold: float = 0.70
    release_threshold: float = 0.70
    capture_dwell_s: float = 0.50
    release_dwell_s: float = 1.00
    minimum_hold_s: float = 2.00
    minimum_move_s: float = 1.00

    target_gain: float = 0.50
    hold_gain: float = 0.00
    move_clip: float = 0.06
    hold_clip: float = 0.02
    clip_low: float = -1.20
    clip_high: float = 1.20


@dataclass
class DualObjectivePrediction:
    time: np.ndarray
    calm: np.ndarray
    captured: np.ndarray
    capture_probability: np.ndarray
    release_probability: np.ndarray
    base_calm: np.ndarray


class DualObjectiveCalmObserver:
    """
    Revision 10 multi-head observer.

    Head 1 is the state-initialized multiscale EEG dynamics observer already
    used by LatentCaptureDynamics. Head 2 consists of separate capture and
    release hazard classifiers trained from frozen plateau/event labels.

    The continuous head supplies the target coordinate. The hazard head
    supplies explicit ACQUIRE/HOLD/RELEASE state logic. This preserves RMSE and
    trace correlation while directly fitting the state-machine events that a
    pointwise coordinate loss underweights.
    """

    def __init__(self, params: DualObjectiveParams = DualObjectiveParams()):
        self.params = params
        self.base = LatentCaptureDynamics(params.dynamics)
        self.capture_classifier = Pipeline([
            ("scale", StandardScaler()),
            ("model", LogisticRegression(
                C=params.hazard_C,
                class_weight="balanced",
                solver="liblinear",
                max_iter=1000,
                random_state=3,
            )),
        ])
        self.release_classifier = Pipeline([
            ("scale", StandardScaler()),
            ("model", LogisticRegression(
                C=params.hazard_C,
                class_weight="balanced",
                solver="liblinear",
                max_iter=1000,
                random_state=3,
            )),
        ])
        self._fit = False

    @staticmethod
    def _event_features(
        eeg_row: np.ndarray,
        history: List[float],
        previous_hold: bool,
        dwell_s: float,
    ) -> np.ndarray:
        current = history[-1]
        recent_delta = current - history[-2] if len(history) >= 2 else 0.0
        recent_velocity = (current - history[-4]) / 1.5 if len(history) >= 4 else 0.0
        return np.r_[
            eeg_row,
            current,
            recent_delta,
            recent_velocity,
            float(previous_hold),
            min(float(dwell_s), 30.0) / 30.0,
        ]

    @staticmethod
    def _valid_indices(session: SessionArrays) -> np.ndarray:
        mask = np.asarray(session.t) > session.calibration_s
        if session.calm is not None:
            mask &= np.isfinite(np.asarray(session.calm, dtype=float))
        return np.where(mask)[0]

    def fit(self, sessions: Dict[str, SessionArrays]) -> "DualObjectiveCalmObserver":
        self.base.fit(sessions)
        capture_rows: List[np.ndarray] = []
        capture_labels: List[int] = []
        release_rows: List[np.ndarray] = []
        release_labels: List[int] = []
        horizon_n = max(1, int(round(self.params.event_horizon_s / self.params.dynamics.dt)))

        for session in sessions.values():
            if session.calm is None:
                raise ValueError("Training sessions require Calm ground truth.")
            features = dynamics_features(session, self.params.dynamics)
            valid = self._valid_indices(session)
            if len(valid) < 3:
                continue
            y = np.asarray(session.calm, dtype=float)[valid]
            f = features[valid]
            state = extract_plateau_mask(y, self.params.event_definition)
            starts, ends = _plateau_transitions(state)
            starts_list = [int(v) for v in starts]
            ends_list = [int(v) for v in ends]

            previous_hold = bool(state[0])
            dwell_s = self.params.dynamics.dt
            for k in range(1, len(y)):
                history = list(y[max(0, k - 4):k])
                while len(history) < 4:
                    history.insert(0, float(y[0]))
                row = self._event_features(f[k], history, previous_hold, dwell_s)

                if previous_hold:
                    label = int(any(0 <= event - (k - 1) <= horizon_n for event in ends_list))
                    release_rows.append(row)
                    release_labels.append(label)
                else:
                    label = int(any(0 <= event - k <= horizon_n for event in starts_list))
                    capture_rows.append(row)
                    capture_labels.append(label)

                if bool(state[k]) == previous_hold:
                    dwell_s += self.params.dynamics.dt
                else:
                    previous_hold = bool(state[k])
                    dwell_s = self.params.dynamics.dt

        if len(set(capture_labels)) < 2 or len(set(release_labels)) < 2:
            raise ValueError("Capture/release training labels require both event and non-event samples.")

        self.capture_classifier.fit(np.asarray(capture_rows), np.asarray(capture_labels))
        self.release_classifier.fit(np.asarray(release_rows), np.asarray(release_labels))
        self._fit = True
        return self

    def predict(
        self,
        session: SessionArrays,
        initial_level: float,
    ) -> DualObjectivePrediction:
        if not self._fit:
            raise RuntimeError("Call fit() before predict().")

        valid = self._valid_indices(session)
        if len(valid) <= 1:
            empty = np.array([], dtype=float)
            return DualObjectivePrediction(empty, empty, empty.astype(bool), empty, empty, empty)

        features = dynamics_features(session, self.params.dynamics)[valid]
        time = np.asarray(session.t, dtype=float)[valid]
        _, base_tail = self.base.predict(session, float(initial_level))
        base_calm = np.r_[float(initial_level), np.asarray(base_tail, dtype=float)]
        base_calm = base_calm[:len(time)]

        history = [float(initial_level)] * 4
        state = "MOVE"
        state_dwell = 0.0
        qualifier = 0.0

        output = np.empty(len(time), dtype=float)
        captured = np.zeros(len(time), dtype=bool)
        capture_probability = np.zeros(len(time), dtype=float)
        release_probability = np.zeros(len(time), dtype=float)
        output[0] = float(initial_level)

        dt = self.params.dynamics.dt
        for k in range(1, len(time)):
            row = self._event_features(
                features[k], history, state == "HOLD", state_dwell
            ).reshape(1, -1)

            if state == "MOVE":
                p_capture = float(self.capture_classifier.predict_proba(row)[0, 1])
                capture_probability[k] = p_capture
                if state_dwell >= self.params.minimum_move_s and p_capture >= self.params.capture_threshold:
                    qualifier += dt
                else:
                    qualifier = 0.0

                if qualifier >= self.params.capture_dwell_s:
                    state = "HOLD"
                    state_dwell = 0.0
                    qualifier = 0.0
                    difference = float(base_calm[k] - history[-1])
                    next_level = history[-1] + float(np.clip(
                        self.params.hold_gain * difference,
                        -self.params.hold_clip,
                        self.params.hold_clip,
                    ))
                else:
                    difference = float(base_calm[k] - history[-1])
                    next_level = history[-1] + float(np.clip(
                        self.params.target_gain * difference,
                        -self.params.move_clip,
                        self.params.move_clip,
                    ))
                    state_dwell += dt
            else:
                p_release = float(self.release_classifier.predict_proba(row)[0, 1])
                release_probability[k] = p_release
                if state_dwell >= self.params.minimum_hold_s and p_release >= self.params.release_threshold:
                    qualifier += dt
                else:
                    qualifier = 0.0

                if qualifier >= self.params.release_dwell_s:
                    state = "MOVE"
                    state_dwell = 0.0
                    qualifier = 0.0
                    difference = float(base_calm[k] - history[-1])
                    next_level = history[-1] + float(np.clip(
                        self.params.target_gain * difference,
                        -self.params.move_clip,
                        self.params.move_clip,
                    ))
                else:
                    difference = float(base_calm[k] - history[-1])
                    next_level = history[-1] + float(np.clip(
                        self.params.hold_gain * difference,
                        -self.params.hold_clip,
                        self.params.hold_clip,
                    ))
                    state_dwell += dt

            next_level = float(np.clip(
                next_level, self.params.clip_low, self.params.clip_high
            ))
            history = history[1:] + [next_level]
            output[k] = next_level
            captured[k] = state == "HOLD"

        return DualObjectivePrediction(
            time=time,
            calm=output,
            captured=captured,
            capture_probability=capture_probability,
            release_probability=release_probability,
            base_calm=base_calm,
        )

    def predict_trace(
        self,
        session: SessionArrays,
        initial_level: float,
    ) -> Tuple[np.ndarray, np.ndarray]:
        result = self.predict(session, initial_level)
        return result.time, result.calm

def macro_trace_metrics(truth: Dict[str, np.ndarray], pred: Dict[str, np.ndarray]) -> Dict[str, float]:
    rmses: List[float] = []
    maes: List[float] = []
    correlations: List[float] = []
    for sid in truth:
        y = np.asarray(truth[sid], dtype=float)
        p = np.asarray(pred[sid], dtype=float)
        n = min(len(y), len(p))
        y = y[:n]
        p = p[:n]
        rmses.append(float(np.sqrt(np.mean((y - p) ** 2))))
        maes.append(float(np.mean(np.abs(y - p))))
        if np.std(y) > 1e-9 and np.std(p) > 1e-9:
            correlations.append(float(np.corrcoef(y, p)[0, 1]))
    return {
        "macro_rmse": float(np.mean(rmses)),
        "macro_mae": float(np.mean(maes)),
        "macro_pearson": float(np.mean(correlations)) if correlations else float("nan"),
        "sessions": float(len(rmses)),
    }


__all__ = [
    "SessionArrays",
    "StrictParams",
    "DynamicsParams",
    "HybridParams",
    "StrictEEGObserver",
    "LatentCaptureDynamics",
    "StateInitializedDynamics",
    "HybridCalmObserver",
    "EventDefinition",
    "extract_plateau_mask",
    "DualObjectiveParams",
    "DualObjectivePrediction",
    "DualObjectiveCalmObserver",
    "strict_features",
    "dynamics_features",
    "macro_trace_metrics",
]
