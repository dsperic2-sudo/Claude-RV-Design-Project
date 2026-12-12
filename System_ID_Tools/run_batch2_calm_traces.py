#!/usr/bin/env python3
"""Digitizes calm_relative(t) for the second SysID_DataSet batch (sessions
61-76, minus dupes), which are longer sessions (5-15 min) with variable
tick spacing depending on duration. Ticks verified visually per-session
before use (see conversation log) since a wrong-but-evenly-spaced tick
guess passes calibrate_calm_trace's internal residual check silently."""
from run_calm_trace_batch import run_calm_trace
from plot_calm_trace_batch import plot_calm_comparison

DB2 = "C:/Users/PC/eric/IH-SYNC/Claude_RV+Design_Project/EEG_Trace_Database/SysID_DataSet"

# (filename_stem, ticks, total_duration_s, badge_pct, dwell_active_s, dwell_neutral_s, dwell_calm_s)
SESSIONS = [
    ("61_100",     [60,90,120,150,180,210,240,270,300], 300.0, 100, 0, 0, 242),
    ("62_94",      [120,240,360,480,600,720,840],        900.0, 94,  8, 36, 815),
    ("63_95 (1)",  [60,90,120,150,180,210,240,270,300], 300.0, 95,  0, 12, 230),
    ("64_99 (1)",  [120,240,360,480,600,720,840],        900.0, 99,  0, 8, 847),
    ("65_100",     [60,120,180,240,300,360,420,480,540,600], 600.0, 100, 0, 0, 559),
    ("66_97",      [60,120,180,240,300,360,420,480,540,600], 600.0, 97,  0, 12, 547),
    ("67_98",      [120,240,360,480,600],                 716.0, 98,  0, 12, 659),
    ("69_98",      [60,90,120,150,180,210,240,270,300], 300.0, 98,  0, 4, 238),
    ("70_94",      [60,120,180,240,300,360,420],          471.0, 94,  0, 25, 401),
    ("71_83",      [120,240,360,480,600,720,840],        900.0, 83,  0, 138, 721),
    ("72_97",      [60,120,180,240,300,360,420,480],      525.0, 97,  0, 12, 476),
    ("73_90",      [60,120,180,240,300,360],               399.0, 90,  0, 33, 325),
    ("74_80",      [60,120,180,240,300,360],               416.0, 80,  0, 73, 302),
    ("76_93",      [60,120,180,240,300,360,420,480,540,600], 600.0, 93,  0, 36, 523),
]

for stem, ticks, dur, badge, act, neu, calm in SESSIONS:
    sid = stem.split(" ")[0]  # strip " (1)" suffix for output naming
    print(f"=== {sid} (duration={dur:.0f}s) ===")
    img_path = f"{DB2}/{stem}.jpg"
    calm_json = f"data/session_{sid}_calm_relative_0p5s.json"
    run_calm_trace(img_path, ticks, calm_json, total_duration=dur)
    plot_calm_comparison(img_path, calm_json, f"session_{sid}_calm_trace_comparison.png", sid, t_range=(0, dur))
    print()
