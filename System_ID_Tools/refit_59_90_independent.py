#!/usr/bin/env python3
"""Re-extract 59_90 with extract_band_traces (independent per-column) instead
of extract_band_traces_assigned (Hungarian) -- checking if the delta/theta/alpha
crossing region (~t=125-170s, where they run close together) is glitchy because
the joint tracker is swapping identities there, same failure mode as 64_99."""
import sys, json
sys.path.insert(0, '.')
import numpy as np
from pixel_color_tracker import calibrate_image, extract_band_traces, BAND_COLORS
from pixel_extract_pipeline import (reject_outliers, reject_single_sample_spikes,
    truncate_after_gap, resample_uniform, despike_single_points, despike_short_runs)

calib1 = calibrate_image('../EEG_Trace_Database/SysID_DataSet/59_90_EEG1.jpg', [0,30,60,90,120], db_scale_top=22, db_scale_bottom=2)
calib2 = calibrate_image('../EEG_Trace_Database/SysID_DataSet/59_90_EEG2.jpg', [60,90,120,150,180], db_scale_top=22, db_scale_bottom=2)

traces1_raw = extract_band_traces(calib1)
traces2_raw = extract_band_traces(calib2)

total_duration = 180.0
dt = 0.5
final = {}
for band in BAND_COLORS:
    t1 = truncate_after_gap(reject_single_sample_spikes(reject_outliers(traces1_raw[band])))
    t2 = truncate_after_gap(reject_single_sample_spikes(reject_outliers(traces2_raw[band])))
    grid1 = resample_uniform(t1, 0, total_duration, dt)
    grid2 = resample_uniform(t2, 0, total_duration, dt)
    merged = {}
    for t in sorted(set(grid1) | set(grid2)):
        v1, v2 = grid1.get(t), grid2.get(t)
        merged[t] = (v1+v2)/2 if v1 is not None and v2 is not None else (v1 if v1 is not None else v2)
    mt = sorted(merged.keys())
    mv = [merged[t] for t in mt]
    mv = despike_single_points(mt, mv, dev_threshold=1.0)
    mv = despike_short_runs(mv, kernel=7, dev_threshold=1.3)
    final[band] = dict(zip(mt, mv))
    print(band, len(final[band]))

with open('data/session_59_90_pixel_extracted_INDEPENDENT_0p5s.json', 'w') as f:
    json.dump({b: {str(t): v for t, v in vals.items()} for b, vals in final.items()}, f)
print('saved')
