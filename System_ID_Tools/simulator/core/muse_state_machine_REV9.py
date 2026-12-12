"""
muse_state_machine_REV9.py

Rev 9 update to core/muse_state_machine.py. Same clean-room design goal as the
original (reproduce OBSERVED BEHAVIOR of the Muse "Calm" trace/badge/reward
system; NOT a decompilation of Muse's real code). This file is NEW, not an
overwrite of the Rev 7/8 version -- see WHAT CHANGED below. The prior file is
left untouched.

WHAT CHANGED FROM THE ORIGINAL (core/muse_state_machine.py), AND WHY
----------------------------------------------------------------------
1. Calibrator default duration: 40.0s -> 46.0s. Rev 9 system identification
   directly measured this across 25 sessions with legible calibration-window
   data (mean 45.5s, median 46.0s, std 2.7s, range 38-50s) -- see
   Technical_Description_Rev9_1.docx SS2.5 and REV9_FINDINGS.md Finding 2.

2. composite_index() now optionally accepts a beta term AND/OR an
   elapsed-session-time term, matching SS2.5.2(b)'s two competing, UNCONFIRMED
   hypotheses for a centerline-placement correction. Both default to
   coefficient 0.0, which recovers the Rev 7/9 formula e(t) ~= delta_z +
   theta_z exactly -- i.e. "off" is still the documented default. Rev 9 tested
   both hypotheses directly (two independent methods) and found neither
   reached significance, because the two candidate predictors are themselves
   strongly rank-correlated in the available data (Spearman rho = 0.68-0.79).
   That is reported as a genuinely undecided question, not as "beta wins" or
   "time wins" -- so this file implements BOTH as switchable, off-by-default
   parameters for future A/B simulation, not as a resolved feature.
   IMPORTANT CAVEAT: the source document does not specify a functional form
   for the elapsed-time hypothesis (SS2.5.2(b) only says a term "keyed
   directly to elapsed time... might fit the same correction"). The specific
   form used here (a linear ramp normalized to elapsed_time_ref_s) is THIS
   FILE'S OWN engineering choice for making that hypothesis simulatable, not
   a confirmed detail of Rev 9 -- flagged here so it is never mistaken for
   one.

3. Baseline / Calibrator now also track beta (median, MAD), needed to
   z-score beta for use by the new optional term in (2). Delta/theta
   calibration logic is unchanged.

4. NEW: score_session() -- the original file built a per-tick trace but never
   aggregated it into dwell times or a badge percentage, so it was never
   actually comparable to a real session's reported badge. This adds that
   aggregation, using SS2.11's exact formula:
   floor(100 * calm_s / (active_s + neutral_s + calm_s)).

5. Zone classifier (classify_zone/ZoneParams) is UNCHANGED. Rev 8/9's
   centerline-placement hypothesis (element 132: baseline calibration may set
   the zone centerline itself, not only the z-score baseline) received only
   moderate, non-confirming support (R^2 ~= 0.35, Finding 4) and the pathway
   from 132 to 180 remains an explicitly hypothesized, untested dependency
   (Technical_Description_Rev9_1.docx SS2.5.2, FIG. 1 dotted connector). This
   file deliberately does NOT hard-code a per-session centerline-adjustment
   formula, because no such formula is confirmed -- doing so would present an
   inference as a fact. ZoneParams stays a flat, global, per-run setting.

6. RenderTracker (the bounded-rate ACQUIRE/CAPTURE/RELEASE mechanism, SS2.9.1)
   is UNCHANGED in structure. Rev 9 did not revise this mechanism -- it
   quantitatively CONFIRMED its central claim (captured plateaus occur at
   many different absolute levels, both across and within sessions: 12 of 44
   sessions show 2-5 distinct within-session capture episodes, n=55 plateaus
   total, std=0.274, no clustering -- REV9_FINDINGS.md Finding 5). That
   confirmation is a validation target for check_rev9_state_machine.py, not a
   code change here.

7. RewardQualifier, marker_visible, StalenessWatchdog: UNCHANGED.

Author: Rev 9 update, session-ID informed (System_ID_Tools/REV9_FINDINGS.md).
"""

from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Optional, List
import math


# =====================================================================
# 0. Upstream continuous estimator  (Technical_Description_Rev9_1.docx SS2.5-2.7)
# =====================================================================

@dataclass
class Baseline:
    """Robust per-session baseline, computed once calibration completes."""
    delta_median: float = 0.0
    delta_mad: float = 1.0
    theta_median: float = 0.0
    theta_mad: float = 1.0
    beta_median: float = 0.0
    beta_mad: float = 1.0
    locked: bool = False


def robust_z(value: float, median: float, mad: float) -> float:
    """MAD-based z-score. 1.4826*MAD approximates a normal std-dev."""
    scale = max(mad * 1.4826, 1e-6)
    return (value - median) / scale


class Calibrator:
    """
    Accumulates delta/theta/beta samples for a fixed unscored window, then
    locks a robust baseline. Rev 9 note: default duration refined from 40.0s
    to 46.0s (directly measured, n=25 sessions, 38-50s range) -- see module
    docstring point 1.
    """

    def __init__(self, fixed_duration_s: float = 46.0,
                 alpha_gate: bool = False,
                 alpha_stable_std_thresh: float = 0.8,
                 alpha_stable_window_s: float = 5.0,
                 dt: float = 1.0):
        self.fixed_duration_s = fixed_duration_s
        self.alpha_gate = alpha_gate
        self.alpha_stable_std_thresh = alpha_stable_std_thresh
        self.alpha_stable_window_s = alpha_stable_window_s
        self.dt = dt

        self.t = 0.0
        self.delta_samples: List[float] = []
        self.theta_samples: List[float] = []
        self.alpha_samples: List[float] = []
        self.beta_samples: List[float] = []
        self.baseline = Baseline()

    @staticmethod
    def _median(xs: List[float]) -> float:
        s = sorted(xs)
        n = len(s)
        if n == 0:
            return 0.0
        mid = n // 2
        return s[mid] if n % 2 else 0.5 * (s[mid - 1] + s[mid])

    @classmethod
    def _mad(cls, xs: List[float], med: float) -> float:
        if not xs:
            return 1.0
        devs = [abs(x - med) for x in xs]
        return max(cls._median(devs), 1e-6)

    def update(self, delta: float, theta: float, alpha: float, beta: float) -> bool:
        """Feed one sample during calibration. Returns True once locked."""
        if self.baseline.locked:
            return True

        self.delta_samples.append(delta)
        self.theta_samples.append(theta)
        self.alpha_samples.append(alpha)
        self.beta_samples.append(beta)
        self.t += self.dt

        ready = self.t >= self.fixed_duration_s
        if self.alpha_gate and self.t >= self.alpha_stable_window_s:
            window_n = max(1, int(self.alpha_stable_window_s / self.dt))
            recent = self.alpha_samples[-window_n:]
            mean = sum(recent) / len(recent)
            var = sum((a - mean) ** 2 for a in recent) / len(recent)
            std = math.sqrt(var)
            ready = ready or (std < self.alpha_stable_std_thresh and
                               self.t >= self.alpha_stable_window_s)

        if ready:
            dmed = self._median(self.delta_samples)
            tmed = self._median(self.theta_samples)
            bmed = self._median(self.beta_samples)
            self.baseline = Baseline(
                delta_median=dmed,
                delta_mad=self._mad(self.delta_samples, dmed),
                theta_median=tmed,
                theta_mad=self._mad(self.theta_samples, tmed),
                beta_median=bmed,
                beta_mad=self._mad(self.beta_samples, bmed),
                locked=True,
            )
        return self.baseline.locked


class EMA:
    """Single-pole IIR smoothing filter (Rev.9 SS2.7, unchanged from Rev.7)."""

    def __init__(self, tau_s: float = 10.0, dt: float = 1.0):
        self.alpha = 1.0 - math.exp(-dt / max(tau_s, 1e-6))
        self.y: Optional[float] = None

    def update(self, x: float) -> float:
        self.y = x if self.y is None else self.alpha * x + (1 - self.alpha) * self.y
        return self.y


@dataclass
class CompositeIndexParams:
    """
    Both coefficients default to 0.0, which recovers e(t) ~= delta_z + theta_z
    exactly (Rev.7/Rev.9 documented default). Non-zero values simulate the two
    competing, UNCONFIRMED SS2.5.2(b) hypotheses -- set at most one non-zero
    at a time for an honest A/B test; see module docstring point 2 for the
    important caveat on the elapsed-time term's functional form.
    """
    beta_coeff: float = 0.0             # hypothesis (a): c in e(t) ~= d_z+t_z-c*beta_z
    elapsed_time_coeff: float = 0.0     # hypothesis (b): this file's own operationalization
    elapsed_time_ref_s: float = 180.0   # normalization reference for the elapsed-time term


def composite_index(delta: float, theta: float, beta: float, elapsed_s: float,
                     baseline: Baseline,
                     params: CompositeIndexParams = CompositeIndexParams()) -> float:
    """e(t) ~= delta_z + theta_z [- beta_coeff*beta_z] [- elapsed_time_coeff*elapsed_s/ref]."""
    dz = robust_z(delta, baseline.delta_median, baseline.delta_mad)
    tz = robust_z(theta, baseline.theta_median, baseline.theta_mad)
    e = dz + tz
    if params.beta_coeff:
        bz = robust_z(beta, baseline.beta_median, baseline.beta_mad)
        e -= params.beta_coeff * bz
    if params.elapsed_time_coeff:
        e -= params.elapsed_time_coeff * (elapsed_s / max(params.elapsed_time_ref_s, 1e-6))
    return e


# =====================================================================
# 1. FSM 1 -- Render / Tracking state machine  (Rev.9 SS2.9.1, unchanged
#    structurally from Rev.7; Rev.9 quantitatively confirmed its central
#    claim -- see module docstring point 6)
# =====================================================================

class RenderMode(Enum):
    TRACKING = auto()   # a.k.a. ACQUIRE / high-variance following
    CAPTURED = auto()   # bounded-rate tracking of a locked-on level


@dataclass
class RenderTrackerParams:
    r_in: float = 1.2          # |dE| must stay below this to ACQUIRE capture
    r_out: float = 3.0         # break_metric above this RELEASES capture
    t_acquire_s: float = 4.0   # dwell required inside r_in before capture locks
    inner_tol: float = 0.35    # |dE| below this while captured -> literally flat
    slow_rate: float = 0.6     # max |tracked_level change| per second while CAPTURED
    fast_rate: float = 100.0   # effectively immediate while TRACKING
    var_window_s: float = 8.0  # window for local variance / velocity estimate
    var_weight: float = 1.0
    vel_weight: float = 1.0
    disp_weight: float = 1.0
    release_var_thresh: float = 2.2
    release_vel_thresh: float = 1.6


class RenderTracker:
    """
    Implements FSM 1:

        TRACKING --(|dE|<r_in for >=t_acquire_s)--> CAPTURED
        CAPTURED --(break_metric > r_out)---------> TRACKING

    tracked_level is the ONLY value that becomes the displayed trace.
    NOTE ON PARAMETERS: r_in/r_out/slow_rate/etc. below are carried over
    UNCHANGED from the Rev.7/8 file. They were never fit against real data --
    no parameter-search script was ever found to exist in this project despite
    being described in System_ID_Tools/README.md and ARCHITECTURE.md (checked
    directly against the filesystem; see IMPLEMENTATION_CHECKLIST.md, which
    does not list any such script as built). Treat these as untuned defaults,
    not calibrated values, until a real fitting pass is done.
    """

    def __init__(self, params: RenderTrackerParams = RenderTrackerParams(), dt: float = 1.0):
        self.p = params
        self.dt = dt
        self.mode = RenderMode.TRACKING
        self.tracked_level: Optional[float] = None
        self._below_rin_time = 0.0
        self._recent_y: List[float] = []
        self.last_delta_level = 0.0  # for the marker gate / watchdog

    def _local_variance_and_velocity(self, y: float):
        n = max(1, int(self.p.var_window_s / self.dt))
        self._recent_y.append(y)
        if len(self._recent_y) > n:
            self._recent_y.pop(0)
        if len(self._recent_y) < 2:
            return 0.0, 0.0
        mean = sum(self._recent_y) / len(self._recent_y)
        var = sum((v - mean) ** 2 for v in self._recent_y) / len(self._recent_y)
        vel = (self._recent_y[-1] - self._recent_y[0]) / (len(self._recent_y) * self.dt)
        return var, vel

    def update(self, y: float) -> float:
        if self.tracked_level is None:
            self.tracked_level = y

        dE = y - self.tracked_level
        local_var, velocity = self._local_variance_and_velocity(y)
        prev_level = self.tracked_level

        if self.mode is RenderMode.TRACKING:
            max_step = self.p.fast_rate * self.dt
            self.tracked_level = _move_toward(self.tracked_level, y, max_step)

            if abs(dE) < self.p.r_in:
                self._below_rin_time += self.dt
            else:
                self._below_rin_time = 0.0

            if self._below_rin_time >= self.p.t_acquire_s:
                self.mode = RenderMode.CAPTURED

        else:  # CAPTURED
            break_metric = (self.p.disp_weight * abs(dE)
                             + self.p.var_weight * local_var
                             + self.p.vel_weight * abs(velocity))
            hard_break = (abs(dE) > self.p.r_out
                          or local_var > self.p.release_var_thresh
                          or abs(velocity) > self.p.release_vel_thresh)

            if hard_break or break_metric > self.p.r_out:
                self.mode = RenderMode.TRACKING
                self._below_rin_time = 0.0
                max_step = self.p.fast_rate * self.dt
                self.tracked_level = _move_toward(self.tracked_level, y, max_step)
            elif abs(dE) < self.p.inner_tol:
                pass  # genuinely flat: no motion at all
            else:
                max_step = self.p.slow_rate * self.dt
                self.tracked_level = _move_toward(self.tracked_level, y, max_step)

        self.last_delta_level = abs(self.tracked_level - prev_level)
        return self.tracked_level


def _move_toward(current: float, target: float, max_change: float) -> float:
    diff = target - current
    if diff > max_change:
        return current + max_change
    if diff < -max_change:
        return current - max_change
    return target


# =====================================================================
# 2. FSM 2 -- Reward qualification state machine  (SS2.12, unchanged)
# =====================================================================

class RewardState(Enum):
    OUTSIDE = auto()
    CANDIDATE = auto()
    COOLDOWN = auto()


@dataclass
class RewardParams:
    enter_thresh: float = -0.5   # y(t) must drop to/below this to become a candidate
    exit_thresh: float = 0.3     # y(t) above this exits candidacy/cooldown early
    qualify_s: float = 6.0       # sustained dwell required before a reward fires
    cooldown_s: float = 8.0      # refractory period after each reward


class RewardQualifier:
    """Implements FSM 2. Entirely independent of RenderTracker's mode."""

    def __init__(self, params: RewardParams = RewardParams(), dt: float = 1.0):
        self.p = params
        self.dt = dt
        self.state = RewardState.OUTSIDE
        self.dwell = 0.0
        self.cooldown = 0.0

    def update(self, y: float) -> bool:
        """Returns True exactly on the tick a bird_event fires."""
        fired = False

        if self.state is RewardState.OUTSIDE:
            if y <= self.p.enter_thresh:
                self.state = RewardState.CANDIDATE
                self.dwell = 0.0

        elif self.state is RewardState.CANDIDATE:
            if y > self.p.exit_thresh:
                self.state = RewardState.OUTSIDE
                self.dwell = 0.0
            else:
                self.dwell += self.dt
                if self.dwell >= self.p.qualify_s:
                    fired = True
                    self.state = RewardState.COOLDOWN
                    self.cooldown = 0.0

        elif self.state is RewardState.COOLDOWN:
            self.cooldown += self.dt
            if y > self.p.exit_thresh:
                self.state = RewardState.OUTSIDE
                self.cooldown = 0.0
            elif self.cooldown >= self.p.cooldown_s:
                self.state = RewardState.CANDIDATE
                self.dwell = 0.0

        return fired


# =====================================================================
# 3. Marker-visibility gate (combinational -- not a state machine, unchanged)
# =====================================================================

def marker_visible(bird_event: bool, delta_level: float, epsilon: float = 0.05) -> bool:
    return bird_event and (delta_level > epsilon)


# =====================================================================
# 4. Zone classifier + dwell/badge accounting  (SS2.10-2.11)
# =====================================================================

class Zone(Enum):
    CALM = auto()
    NEUTRAL = auto()
    ACTIVE = auto()


@dataclass
class ZoneParams:
    """
    UNCHANGED from Rev.7/8. Flat, global, per-run thresholds in the same
    z-scored space as tracked_level. Rev 9's Finding 4 tested whether
    calibration statistics predict a per-session centerline shift (the
    element-132 hypothesis) and found only moderate, non-confirming support
    (R^2 ~= 0.35) -- not enough to justify hard-coding a specific per-session
    adjustment formula here. See module docstring point 5.
    """
    neutral_thresh: float = 0.5   # tracked_level above baseline(=0) by this -> Neutral
    active_thresh: float = 2.0    # tracked_level above baseline by this -> Active


def classify_zone(tracked_level: float, p: ZoneParams = ZoneParams()) -> Zone:
    if tracked_level <= p.neutral_thresh:
        return Zone.CALM
    if tracked_level <= p.active_thresh:
        return Zone.NEUTRAL
    return Zone.ACTIVE


# =====================================================================
# 5. Contact-quality watchdog (design choice: Hypothesis C, unchanged)
# =====================================================================

class StalenessWatchdog:
    def __init__(self, stale_thresh_s: float = 30.0, dt: float = 1.0):
        self.stale_thresh_s = stale_thresh_s
        self.dt = dt
        self.time_since_change = 0.0
        self._already_fired = False

    def update(self, delta_level: float, epsilon: float = 0.02) -> bool:
        if delta_level > epsilon:
            self.time_since_change = 0.0
            self._already_fired = False
            return False
        self.time_since_change += self.dt
        if self.time_since_change >= self.stale_thresh_s and not self._already_fired:
            self._already_fired = True
            return True
        return False


# =====================================================================
# 6. Top-level session driver
# =====================================================================

@dataclass
class SessionSample:
    t: float
    delta: float
    theta: float
    alpha: float
    beta: float = 0.0


@dataclass
class SessionTick:
    t: float
    y: float
    tracked_level: float
    render_mode: RenderMode
    zone: Zone
    bird_event: bool
    marker_shown: bool
    headband_prompt: bool


def run_session(samples: List[SessionSample],
                 dt: float = 1.0,
                 ema_tau_s: float = 10.0,
                 calib_duration_s: float = 46.0,
                 composite_params: CompositeIndexParams = CompositeIndexParams(),
                 render_params: RenderTrackerParams = RenderTrackerParams(),
                 reward_params: RewardParams = RewardParams(),
                 zone_params: ZoneParams = ZoneParams(),
                 watchdog_stale_s: float = 30.0) -> List[SessionTick]:
    """
    Runs the full model over one session's raw delta/theta/alpha/beta samples
    and returns a per-tick trace: tracked_level (the Calm trace), zone, bird
    events, marker visibility, and headband-prompt firing.

    calib_duration_s default is Rev.9's measured ~46s (was 40s in the Rev.7/8
    file). composite_params defaults to (0, 0) coefficients, i.e. the
    documented e(t) ~= delta_z + theta_z formula -- pass non-zero beta_coeff
    or elapsed_time_coeff only when deliberately testing SS2.5.2(b)'s
    competing hypotheses.
    """
    calibrator = Calibrator(fixed_duration_s=calib_duration_s, dt=dt)
    ema = EMA(tau_s=ema_tau_s, dt=dt)
    tracker = RenderTracker(render_params, dt=dt)
    reward = RewardQualifier(reward_params, dt=dt)
    watchdog = StalenessWatchdog(stale_thresh_s=watchdog_stale_s, dt=dt)

    session_start_t = samples[0].t if samples else 0.0
    out: List[SessionTick] = []
    for s in samples:
        if not calibrator.baseline.locked:
            calibrator.update(s.delta, s.theta, s.alpha, s.beta)
            continue  # unscored calibration window; no output tick yet

        elapsed_s = s.t - session_start_t
        e = composite_index(s.delta, s.theta, s.beta, elapsed_s, calibrator.baseline, composite_params)
        y = ema.update(e)

        tracked = tracker.update(y)
        zone = classify_zone(tracked, zone_params)
        fired = reward.update(y)
        shown = marker_visible(fired, tracker.last_delta_level)
        prompt = watchdog.update(tracker.last_delta_level)

        out.append(SessionTick(
            t=s.t, y=y, tracked_level=tracked, render_mode=tracker.mode,
            zone=zone, bird_event=fired, marker_shown=shown, headband_prompt=prompt,
        ))
    return out


@dataclass
class SessionScore:
    dwell_active_s: float
    dwell_neutral_s: float
    dwell_calm_s: float
    badge_pct: int
    n_ticks: int


def score_session(ticks: List[SessionTick], dt: float = 1.0) -> SessionScore:
    """
    NEW in Rev 9: the original file never aggregated a tick trace into dwell
    times / badge percentage, so simulated output was never actually
    comparable to a real session's reported badge. This applies SS2.11's
    formula exactly: floor(100 * calm_s / (active_s + neutral_s + calm_s)).
    """
    active_s = neutral_s = calm_s = 0.0
    for tick in ticks:
        if tick.zone is Zone.ACTIVE:
            active_s += dt
        elif tick.zone is Zone.NEUTRAL:
            neutral_s += dt
        else:
            calm_s += dt
    total = active_s + neutral_s + calm_s
    badge = math.floor(100 * calm_s / total) if total > 0 else 0
    return SessionScore(dwell_active_s=active_s, dwell_neutral_s=neutral_s,
                         dwell_calm_s=calm_s, badge_pct=badge, n_ticks=len(ticks))
