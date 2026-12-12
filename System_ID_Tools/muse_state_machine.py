"""
muse_state_machine.py

A clean-room, from-scratch design of a state machine intended to reproduce the
OBSERVED BEHAVIOR of the Muse "Calm" trace, badge, and bird-reward system, based
on black-box system identification (Rev. 7 technical description). This is NOT
a decompilation or reconstruction of Muse's actual code -- it is an independent
design built to satisfy the same observational targets.

Two independent finite-state machines share one upstream smoothed estimate y(t):

  1. RenderTracker   -- produces the displayed trace (tracked_level)
  2. RewardQualifier -- produces bird events (independent timing/hysteresis)

A stateless combinational rule gates visual marker display; audio is ungated.
A simple watchdog reproduces the "adjust headband" false-positive behavior.

Author: clean-room design per user specification, session-ID informed.
"""

from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Optional, List, Callable
import math


# =====================================================================
# 0. Upstream continuous estimator  (Rev.7 sections 2.5-2.7)
# =====================================================================

@dataclass
class Baseline:
    """Robust per-session baseline, computed once calibration completes."""
    delta_median: float = 0.0
    delta_mad: float = 1.0
    theta_median: float = 0.0
    theta_mad: float = 1.0
    locked: bool = False


def robust_z(value: float, median: float, mad: float) -> float:
    """MAD-based z-score. 1.4826*MAD approximates a normal std-dev."""
    scale = max(mad * 1.4826, 1e-6)
    return (value - median) / scale


class Calibrator:
    """
    Accumulates delta/theta samples for ~40s, then locks a robust baseline.
    Endpoint may optionally be gated on alpha stabilizing (Rev.7 SS2.5) rather
    than a hard timer; both modes are implemented.
    """

    def __init__(self, fixed_duration_s: float = 40.0,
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

    def update(self, delta: float, theta: float, alpha: float) -> bool:
        """Feed one sample during calibration. Returns True once locked."""
        if self.baseline.locked:
            return True

        self.delta_samples.append(delta)
        self.theta_samples.append(theta)
        self.alpha_samples.append(alpha)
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
            self.baseline = Baseline(
                delta_median=dmed,
                delta_mad=self._mad(self.delta_samples, dmed),
                theta_median=tmed,
                theta_mad=self._mad(self.theta_samples, tmed),
                locked=True,
            )
        return self.baseline.locked


class EMA:
    """Single-pole IIR smoothing filter (Rev.7 SS2.7)."""

    def __init__(self, tau_s: float = 10.0, dt: float = 1.0):
        self.alpha = 1.0 - math.exp(-dt / max(tau_s, 1e-6))
        self.y: Optional[float] = None

    def update(self, x: float) -> float:
        self.y = x if self.y is None else self.alpha * x + (1 - self.alpha) * self.y
        return self.y


def composite_index(delta: float, theta: float, baseline: Baseline) -> float:
    """e(t) ~= delta_z + theta_z  (Rev.7 SS2.6; beta/gamma excluded by design)."""
    dz = robust_z(delta, baseline.delta_median, baseline.delta_mad)
    tz = robust_z(theta, baseline.theta_median, baseline.theta_mad)
    return dz + tz


# =====================================================================
# 1. FSM 1 -- Render / Tracking state machine  (Rev.7 SS2.9.1)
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
    Implements FSM 1 from FIG. A:

        TRACKING --(|dE|<r_in for >=t_acquire_s)--> CAPTURED
        CAPTURED --(break_metric > r_out)---------> TRACKING

    tracked_level is the ONLY value that becomes the displayed trace.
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
# 2. FSM 2 -- Reward qualification state machine  (Rev.7 SS2.12)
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
    """
    Implements FSM 2 from FIG. A. Entirely independent of RenderTracker's
    mode -- this is what allows audio rewards to keep firing through a
    visually flat (CAPTURED) trace.
    """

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
# 3. Marker-visibility gate (combinational -- not a state machine)
# =====================================================================

def marker_visible(bird_event: bool, delta_level: float, epsilon: float = 0.05) -> bool:
    """Design choice: draw a visual marker only when the trace is actually
    moving this tick. Audio (not modeled as a function -- see driver loop)
    is always ungated. This reproduces 'audible birds through a flat trace,
    no visible marker' with a single, simple, testable rule."""
    return bird_event and (delta_level > epsilon)


# =====================================================================
# 4. Zone classifier + dwell/badge accounting  (Rev.7 SS2.10-2.11)
# =====================================================================

class Zone(Enum):
    CALM = auto()
    NEUTRAL = auto()
    ACTIVE = auto()


@dataclass
class ZoneParams:
    neutral_thresh: float = 0.5   # tracked_level above baseline(=0) by this -> Neutral
    active_thresh: float = 2.0    # tracked_level above baseline by this -> Active


def classify_zone(tracked_level: float, p: ZoneParams = ZoneParams()) -> Zone:
    if tracked_level <= p.neutral_thresh:
        return Zone.CALM
    if tracked_level <= p.active_thresh:
        return Zone.NEUTRAL
    return Zone.ACTIVE


# =====================================================================
# 5. Contact-quality watchdog (design choice: Hypothesis C, Rev.7 SS2.14)
# =====================================================================

class StalenessWatchdog:
    """Generic 'has the rendered output changed recently' monitor -- does
    NOT read RenderTracker's internal mode, only its output delta, per the
    Hypothesis-C design choice (simplest to implement, matches ~30s
    empirical trigger latency). Edge-triggered: fires once per stale
    episode, not on every tick while stale, matching observed single-prompt
    behavior rather than a repeating alarm."""

    def __init__(self, stale_thresh_s: float = 30.0, dt: float = 1.0):
        self.stale_thresh_s = stale_thresh_s
        self.dt = dt
        self.time_since_change = 0.0
        self._already_fired = False

    def update(self, delta_level: float, epsilon: float = 0.02) -> bool:
        """Returns True on the single tick the 'adjust headband' prompt fires."""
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
                 calib_duration_s: float = 40.0,
                 render_params: RenderTrackerParams = RenderTrackerParams(),
                 reward_params: RewardParams = RewardParams(),
                 zone_params: ZoneParams = ZoneParams(),
                 watchdog_stale_s: float = 30.0) -> List[SessionTick]:
    """
    Runs the full clean-room model over one session's raw delta/theta/alpha
    samples and returns a per-tick trace matching what would be visible in
    the app: tracked_level (the Calm trace), zone, bird events, marker
    visibility, and headband-prompt firing.
    """
    calibrator = Calibrator(fixed_duration_s=calib_duration_s, dt=dt)
    ema = EMA(tau_s=ema_tau_s, dt=dt)
    tracker = RenderTracker(render_params, dt=dt)
    reward = RewardQualifier(reward_params, dt=dt)
    watchdog = StalenessWatchdog(stale_thresh_s=watchdog_stale_s, dt=dt)

    out: List[SessionTick] = []
    for s in samples:
        if not calibrator.baseline.locked:
            calibrator.update(s.delta, s.theta, s.alpha)
            continue  # unscored calibration window; no output tick yet

        e = composite_index(s.delta, s.theta, calibrator.baseline)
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


# =====================================================================
# 7. Minimal self-test / demo (synthetic data)
# =====================================================================

if __name__ == "__main__":
    import random
    random.seed(7)

    samples = []
    t = 0.0
    dt = 1.0
    # 0-45s: noisy settling transient (part of calibration)
    for i in range(45):
        samples.append(SessionSample(t, 8 + 6*math.sin(i/4) + random.gauss(0, 1.5),
                                      6 + 4*math.sin(i/5) + random.gauss(0, 1.2),
                                      5 + random.gauss(0, 1.0)))
        t += dt
    # 45-150s: quiet, low delta/theta -> should capture flat
    for i in range(105):
        samples.append(SessionSample(t, 3 + random.gauss(0, 0.6),
                                      2 + random.gauss(0, 0.6),
                                      9 + random.gauss(0, 0.5)))
        t += dt
    # 150-165s: a real intrusion (delta/theta spike large enough to break capture)
    for i in range(15):
        samples.append(SessionSample(t, 16 + random.gauss(0, 1.5),
                                      13 + random.gauss(0, 1.5),
                                      6 + random.gauss(0, 1.0)))
        t += dt
    # 165-260s: settles again at a (possibly different) quiet level
    for i in range(95):
        samples.append(SessionSample(t, 2.5 + random.gauss(0, 0.5),
                                      2.0 + random.gauss(0, 0.5),
                                      9 + random.gauss(0, 0.5)))
        t += dt

    ticks = run_session(samples)

    calm_s = sum(1 for tk in ticks if tk.zone is Zone.CALM) * dt
    neutral_s = sum(1 for tk in ticks if tk.zone is Zone.NEUTRAL) * dt
    active_s = sum(1 for tk in ticks if tk.zone is Zone.ACTIVE) * dt
    total = calm_s + neutral_s + active_s
    badge = math.floor(100 * calm_s / total) if total > 0 else 0
    n_birds = sum(1 for tk in ticks if tk.bird_event)
    n_markers = sum(1 for tk in ticks if tk.marker_shown)
    n_captured = sum(1 for tk in ticks if tk.render_mode is RenderMode.CAPTURED)
    n_prompts = sum(1 for tk in ticks if tk.headband_prompt)

    print(f"Ticks (post-calibration): {len(ticks)}")
    print(f"Badge: {badge}%   Active={active_s:.0f}s Neutral={neutral_s:.0f}s Calm={calm_s:.0f}s")
    print(f"Bird events (audio): {n_birds}   Visible markers: {n_markers}")
    print(f"Ticks in CAPTURED mode: {n_captured} / {len(ticks)}")
    print(f"Headband-adjust prompts fired: {n_prompts}")

    print("\nMode transitions:")
    prev_mode = None
    for tk in ticks:
        if tk.render_mode != prev_mode:
            print(f"  t={tk.t:5.0f}  -> {tk.render_mode.name:9s}  (tracked={tk.tracked_level:6.2f}, y={tk.y:6.2f})")
            prev_mode = tk.render_mode
    print()
    print("First 10 post-calibration ticks:")
    for tk in ticks[:10]:
        print(f"  t={tk.t:5.0f}  y={tk.y:6.2f}  tracked={tk.tracked_level:6.2f}  "
              f"mode={tk.render_mode.name:9s}  zone={tk.zone.name}")
