#!/usr/bin/env python3
"""
fit_params.py -- grid search over RenderTrackerParams/ZoneParams to minimize
a combined badge-error + trace-shape loss on a TRAIN split of the gold
26-session corpus (ARCHITECTURE_Rev9.md SS3: Tier 1 + 82_93), then reports
HELD-OUT performance on a TEST split that never influenced the search.

This is the replacement for the never-built calibrate_params.py (see
ARCHITECTURE_Rev9.md SS1/SS6 for why the original doesn't exist). Results
are saved to results/fit_results_<timestamp>.json so this run's findings
don't get lost the way the original attempt apparently did.

Usage:
    python3 fit_params.py
"""
import sys
import json
import itertools
import random
import dataclasses
from pathlib import Path
from datetime import datetime, timezone

sys.path.insert(0, str(Path(__file__).parent / "core"))
import muse_state_machine_REV9 as msm  # noqa: E402
from session_loader import load_sessions  # noqa: E402
from run_simulation import simulate_session, compare  # noqa: E402

XLSX_PATH = Path(__file__).parent.parent / "output" / "SystemID_Signals_PixelExtracted_2026-08-12.xlsx"
OUT_DIR = Path(__file__).parent / "results"

# Tier 1 (25 sessions) + 82_93, per ARCHITECTURE_Rev9.md SS3's "gold" corpus.
GOLD_SESSIONS = [
    "24_85", "34_100", "37_90", "38_94", "39_87", "41_97", "42_32", "43_59", "44_87", "45_97",
    "46_80", "47_90", "48_50", "49_94", "50_94", "51_83", "52_69", "53_64", "54_74", "55_71",
    "56_50", "57_97", "58_81", "59_90", "60_77", "82_93",
]

W_BADGE = 0.5
W_TRACE = 0.5


def train_test_split(sessions, test_frac=0.3, seed=0):
    rng = random.Random(seed)
    shuffled = sessions[:]
    rng.shuffle(shuffled)
    n_test = max(1, round(len(sessions) * test_frac))
    return shuffled[n_test:], shuffled[:n_test]


def session_loss(loaded, render_params, zone_params) -> float:
    calm_predicted, score = simulate_session(loaded, render_params=render_params, zone_params=zone_params)
    corr, badge_diff = compare(loaded, calm_predicted, score)
    badge_term = min(abs(badge_diff) / 100.0, 1.0)          # 0 = exact badge match, 1 = 100pp off
    trace_term = (1.0 - corr) / 2.0 if corr is not None else 1.0  # 0 = perfect corr, 1 = corr=-1
    return W_BADGE * badge_term + W_TRACE * trace_term


def mean_loss(loaded_sessions, render_params, zone_params) -> float:
    losses = [session_loss(loaded, render_params, zone_params) for loaded in loaded_sessions]
    return sum(losses) / len(losses)


def search(train_loaded):
    """
    Grid ranges are NOT arbitrary -- they start from check_rev9_state_machine.py's
    diagnostic findings (ARCHITECTURE_Rev9.md SS4): release was firing far too
    rarely at the Rev.7/8 defaults (r_out=3.0, release_var_thresh=2.2), and the
    zone thresholds (0.5/2.0) were an order of magnitude too small for real
    e(t)'s dynamic range (observed as wide as -22 to -4 in one session).
    """
    r_out_grid = [1.0, 1.5, 2.0, 2.5]
    release_var_grid = [0.6, 1.0, 1.4]
    neutral_thresh_grid = [1.0, 3.0, 6.0, 10.0]
    active_thresh_grid = [4.0, 8.0, 15.0, 25.0]

    best = None
    n_tried = 0
    for r_out, rel_var, nthr, athr in itertools.product(
            r_out_grid, release_var_grid, neutral_thresh_grid, active_thresh_grid):
        if nthr >= athr:
            continue
        render_params = msm.RenderTrackerParams(r_out=r_out, release_var_thresh=rel_var)
        zone_params = msm.ZoneParams(neutral_thresh=nthr, active_thresh=athr)
        loss = mean_loss(train_loaded, render_params, zone_params)
        n_tried += 1
        if best is None or loss < best[0]:
            best = (loss, render_params, zone_params)
    return best, n_tried


def main():
    train_ids, test_ids = train_test_split(GOLD_SESSIONS)
    print(f"gold corpus: {len(GOLD_SESSIONS)} sessions -> "
          f"{len(train_ids)} train / {len(test_ids)} held-out test")
    print(f"test sessions (never used in the search): {test_ids}\n")

    train_loaded = list(load_sessions(XLSX_PATH, train_ids).values())
    test_loaded = list(load_sessions(XLSX_PATH, test_ids).values())

    (train_loss, best_render, best_zone), n_tried = search(train_loaded)
    test_loss = mean_loss(test_loaded, best_render, best_zone)

    # Baseline for comparison: the untuned Rev.7/8 defaults, on the same test split.
    default_test_loss = mean_loss(test_loaded, msm.RenderTrackerParams(), msm.ZoneParams())

    print(f"grid points evaluated: {n_tried}")
    print(f"best train loss:        {train_loss:.4f}")
    print(f"held-out test loss:      {test_loss:.4f}")
    print(f"  (untuned-default test loss for comparison: {default_test_loss:.4f})")
    print(f"best render params: {dataclasses.asdict(best_render)}")
    print(f"best zone params:   {dataclasses.asdict(best_zone)}")

    OUT_DIR.mkdir(exist_ok=True)
    result = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "train_ids": train_ids,
        "test_ids": test_ids,
        "grid_points_evaluated": n_tried,
        "train_loss": train_loss,
        "test_loss": test_loss,
        "default_test_loss": default_test_loss,
        "render_params": dataclasses.asdict(best_render),
        "zone_params": dataclasses.asdict(best_zone),
        "loss_weights": {"W_BADGE": W_BADGE, "W_TRACE": W_TRACE},
    }
    out_path = OUT_DIR / f"fit_results_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}.json"
    out_path.write_text(json.dumps(result, indent=2))
    print(f"\nsaved: {out_path}")


if __name__ == "__main__":
    main()
