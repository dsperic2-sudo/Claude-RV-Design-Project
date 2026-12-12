#!/usr/bin/env python3
"""
random_search.py -- wider parameter search than fit_params.py's initial grid
(ARCHITECTURE_Rev9.md Sec.7 point 1). fit_params.py's grid covered 2 of
RenderTrackerParams's ~8 fields plus ZoneParams's 2 fields (156 combinations)
and found nothing that beat the untuned defaults on held-out data. This
script:

  1. Searches 7 RenderTrackerParams fields + all 4 RewardParams fields +
     both ZoneParams fields (13 dimensions) via random sampling, which
     covers a wider space per evaluation than extending the grid would
     (a full grid at even 3 points/dim over 13 dims is ~1.6 million combos;
     random sampling trades completeness for breadth at a fixed budget).

  2. Adds a THIRD loss term (Sec.7 point 3): does the simulated RenderTracker
     release-and-recapture about as many times, for THIS session specifically,
     as the real calm_relative(t) trace does? This is computed directly from
     each session's own real trace (same rolling-window flatness detector
     style as REV9_FINDINGS.md Finding 5's analysis_multiple_plateaus_v2.py,
     reimplemented here in pure Python, no numpy dependency) -- not just
     compared against Finding 5's aggregate 44-session statistics. It is also
     computed from RenderTracker's own mode history (CAPTURED-run lengths),
     independent of ZoneParams -- so this term is diagnostic specifically for
     RenderTrackerParams, decoupled from the zone-threshold scale problem
     described in ARCHITECTURE_Rev9.md Sec.4.

Same 26-session gold corpus and train/test split as fit_params.py (same
list order + seed=0 => same split, so results are directly comparable).

Usage:
    python3 random_search.py [n_samples]      # default: 3000
"""
import sys
import json
import random
import dataclasses
from pathlib import Path
from datetime import datetime, timezone

sys.path.insert(0, str(Path(__file__).parent / "core"))
import muse_state_machine_REV9 as msm  # noqa: E402
from session_loader import load_sessions  # noqa: E402
from run_simulation import simulate_session_full, compare  # noqa: E402
from fit_params import GOLD_SESSIONS, train_test_split  # noqa: E402

XLSX_PATH = Path(__file__).parent.parent / "output" / "SystemID_Signals_PixelExtracted_2026-08-12.xlsx"
OUT_DIR = Path(__file__).parent / "results"

W_BADGE = 0.34
W_TRACE = 0.33
W_PLATEAU = 0.33
DT = 0.5

# Real-trace plateau detection: same style/constants as Finding 5's
# analysis_multiple_plateaus_v2.py (REV9_FINDINGS.md), reimplemented in pure
# Python against this session's own calm_relative(t).
PLATEAU_TOL = 0.15
PLATEAU_WIN_S = 10.0
MIN_PLATEAU_S = 15.0
MIN_GAP_S = 5.0


def real_episode_count(loaded, dt=DT):
    pairs = [(t, c) for t, c in zip(loaded.t, loaded.calm_real) if c is not None]
    n = len(pairs)
    if n < 5:
        return 0
    tt = [p[0] for p in pairs]
    cc = [p[1] for p in pairs]
    win = max(3, int(round(PLATEAU_WIN_S / dt)))

    flat = [False] * n
    for i in range(n):
        lo, hi = max(0, i - win // 2), min(n, i + win // 2 + 1)
        if hi - lo < 3:
            continue
        window_vals = cc[lo:hi]
        if max(window_vals) - min(window_vals) <= PLATEAU_TOL:
            flat[i] = True

    runs, cur_start, last_true = [], None, None
    for i in range(n):
        if flat[i]:
            if cur_start is None:
                cur_start = i
            last_true = i
        elif cur_start is not None and (tt[i] - tt[last_true]) > MIN_GAP_S:
            runs.append((cur_start, last_true))
            cur_start = None
    if cur_start is not None:
        runs.append((cur_start, last_true))

    return sum(1 for start, end in runs if tt[end] - tt[start] >= MIN_PLATEAU_S)


def sim_episode_count(ticks, dt=DT, min_dur_s=MIN_PLATEAU_S):
    """CAPTURED-mode run count, independent of ZoneParams."""
    count, cur_start = 0, None
    for i, tick in enumerate(ticks):
        if tick.render_mode is msm.RenderMode.CAPTURED:
            if cur_start is None:
                cur_start = i
        else:
            if cur_start is not None:
                if (i - cur_start) * dt >= min_dur_s:
                    count += 1
                cur_start = None
    if cur_start is not None and (len(ticks) - cur_start) * dt >= min_dur_s:
        count += 1
    return count


def session_loss(loaded, real_episodes, render_params, reward_params, zone_params):
    ticks, calm_predicted, score = simulate_session_full(
        loaded, render_params=render_params, reward_params=reward_params, zone_params=zone_params)
    corr, badge_diff = compare(loaded, calm_predicted, score)

    badge_term = min(abs(badge_diff) / 100.0, 1.0)
    trace_term = (1.0 - corr) / 2.0 if corr is not None else 1.0
    plateau_term = min(abs(sim_episode_count(ticks) - real_episodes) / 2.0, 1.0)

    return W_BADGE * badge_term + W_TRACE * trace_term + W_PLATEAU * plateau_term


def mean_loss(loaded_sessions, real_episodes_by_sid, render_params, reward_params, zone_params):
    losses = [session_loss(loaded, real_episodes_by_sid[loaded.sid], render_params, reward_params, zone_params)
              for loaded in loaded_sessions]
    return sum(losses) / len(losses)


def sample_params(rng):
    render_params = msm.RenderTrackerParams(
        r_in=rng.uniform(0.3, 3.0),
        r_out=rng.uniform(0.8, 6.0),
        t_acquire_s=rng.uniform(1.0, 15.0),
        inner_tol=rng.uniform(0.05, 1.5),
        slow_rate=rng.uniform(0.1, 5.0),
        release_var_thresh=rng.uniform(0.2, 4.0),
        release_vel_thresh=rng.uniform(0.2, 4.0),
    )
    reward_params = msm.RewardParams(
        enter_thresh=rng.uniform(-3.0, 0.0),
        exit_thresh=rng.uniform(0.0, 3.0),
        qualify_s=rng.uniform(2.0, 15.0),
        cooldown_s=rng.uniform(2.0, 20.0),
    )
    neutral_thresh = rng.uniform(0.5, 15.0)
    active_thresh = neutral_thresh + rng.uniform(1.0, 20.0)  # enforce active > neutral by construction
    zone_params = msm.ZoneParams(neutral_thresh=neutral_thresh, active_thresh=active_thresh)
    return render_params, reward_params, zone_params


def main():
    n_samples = int(sys.argv[1]) if len(sys.argv) > 1 else 3000
    seed = 0  # same seed as fit_params.py's default -> identical train/test split, directly comparable

    train_ids, test_ids = train_test_split(GOLD_SESSIONS, seed=seed)
    print(f"gold corpus: {len(GOLD_SESSIONS)} sessions -> "
          f"{len(train_ids)} train / {len(test_ids)} held-out test (same split as fit_params.py)")
    print(f"random search budget: {n_samples} samples over 13 parameters "
          f"(RenderTrackerParams x7, RewardParams x4, ZoneParams x2)\n")

    train_loaded = list(load_sessions(XLSX_PATH, train_ids).values())
    test_loaded = list(load_sessions(XLSX_PATH, test_ids).values())
    all_loaded = train_loaded + test_loaded
    real_episodes_by_sid = {loaded.sid: real_episode_count(loaded) for loaded in all_loaded}
    print("real (ground-truth) episode counts per session:",
          {sid: real_episodes_by_sid[sid] for sid in train_ids + test_ids}, "\n")

    rng = random.Random(seed)
    best = None
    for i in range(n_samples):
        render_params, reward_params, zone_params = sample_params(rng)
        loss = mean_loss(train_loaded, real_episodes_by_sid, render_params, reward_params, zone_params)
        if best is None or loss < best[0]:
            best = (loss, render_params, reward_params, zone_params)
        if (i + 1) % 500 == 0:
            print(f"  ...{i + 1}/{n_samples} evaluated, best train loss so far: {best[0]:.4f}")

    train_loss, best_render, best_reward, best_zone = best
    test_loss = mean_loss(test_loaded, real_episodes_by_sid, best_render, best_reward, best_zone)

    default_test_loss = mean_loss(test_loaded, real_episodes_by_sid,
                                   msm.RenderTrackerParams(), msm.RewardParams(), msm.ZoneParams())
    # fit_params.py's earlier grid-search result, for a three-way comparison
    prior_grid_render = msm.RenderTrackerParams(r_out=2.5, release_var_thresh=1.0)
    prior_grid_zone = msm.ZoneParams(neutral_thresh=6.0, active_thresh=8.0)
    prior_grid_test_loss = mean_loss(test_loaded, real_episodes_by_sid,
                                      prior_grid_render, msm.RewardParams(), prior_grid_zone)

    print(f"\nbest train loss:              {train_loss:.4f}")
    print(f"held-out test loss (this run): {test_loss:.4f}")
    print(f"  untuned-default test loss:   {default_test_loss:.4f}")
    print(f"  prior narrow-grid test loss: {prior_grid_test_loss:.4f}  (fit_params.py's earlier result)")
    print(f"\nbest render params: {dataclasses.asdict(best_render)}")
    print(f"best reward params: {dataclasses.asdict(best_reward)}")
    print(f"best zone params:   {dataclasses.asdict(best_zone)}")

    OUT_DIR.mkdir(exist_ok=True)
    result = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "n_samples": n_samples,
        "train_ids": train_ids, "test_ids": test_ids,
        "real_episode_counts": real_episodes_by_sid,
        "train_loss": train_loss, "test_loss": test_loss,
        "default_test_loss": default_test_loss,
        "prior_narrow_grid_test_loss": prior_grid_test_loss,
        "render_params": dataclasses.asdict(best_render),
        "reward_params": dataclasses.asdict(best_reward),
        "zone_params": dataclasses.asdict(best_zone),
        "loss_weights": {"W_BADGE": W_BADGE, "W_TRACE": W_TRACE, "W_PLATEAU": W_PLATEAU},
    }
    out_path = OUT_DIR / f"random_search_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}.json"
    out_path.write_text(json.dumps(result, indent=2))
    print(f"\nsaved: {out_path}")


if __name__ == "__main__":
    main()
