import sys
sys.path.insert(0, '.')
import json
import numpy as np
import pandas as pd
from pixel_color_tracker import (calibrate_image, extract_band_traces_linear, resample_uniform, GAMMA_COLOR)

EEG1 = '../EEG_Trace_Database/49_94_EEG1.jpg'
EEG2 = '../EEG_Trace_Database/49_94_EEG2.jpg'

OVERRIDE = {
    'delta': (41.0, 183.0, 171.0),
    'theta': (66.0, 208.0, 255.0),
    'alpha': (64.5, 131.0, 231.0),
    'beta': (151.0, 121.0, 209.0),
    'gamma': GAMMA_COLOR,
}

calib1 = calibrate_image(EEG1, [0, 30, 60, 90, 120], db_scale_top=19, db_scale_bottom=1, include_gamma=True)
calib1['band_colors'] = OVERRIDE
calib2 = calibrate_image(EEG2, [60, 90, 120, 150, 180], db_scale_top=19, db_scale_bottom=1, include_gamma=True)
calib2['band_colors'] = OVERRIDE

traces1 = extract_band_traces_linear(calib1)

seed_db = {}
for band in ['delta', 'theta', 'alpha', 'beta', 'gamma']:
    pts = [(t, v) for t, v in traces1[band] if 59 <= t <= 61]
    if pts:
        seed_db[band] = float(np.mean([v for _, v in pts]))
print('seed_db for EEG2 from EEG1 overlap:', seed_db)

traces2 = extract_band_traces_linear(calib2, seed_db=seed_db if seed_db else None)

res1 = {b: dict(resample_uniform(traces1[b], 0, 125, 0.5)) for b in traces1}
res2 = {b: dict(resample_uniform(traces2[b], 58, 200, 0.5)) for b in traces2}

json.dump({b: traces1[b] for b in traces1}, open('49_94_raw_traces_eeg1.json', 'w'))
json.dump({b: traces2[b] for b in traces2}, open('49_94_raw_traces_eeg2.json', 'w'))

df = pd.read_csv('data/session_49_94_full_table_0p5s.csv')
band_col = {'delta': 'delta_dB', 'theta': 'theta_dB', 'alpha': 'alpha_dB', 'beta': 'beta_dB'}

out_lines = []
for band, col in band_col.items():
    out_lines.append(f"=== {band} (threshold 0.7) ===")
    for _, row in df.iterrows():
        t = row['t_s']
        csv_v = row[col]
        if pd.isna(csv_v):
            continue
        tr = round(t * 2) / 2
        e1 = res1[band].get(tr)
        e2 = res2[band].get(tr)
        flags = []
        if e1 is not None and e2 is not None:
            if abs(e1 - e2) > 0.7:
                flags.append(f"E1/E2diff={abs(e1-e2):.2f}")
        best = e1 if e1 is not None else e2
        if best is not None and abs(best - csv_v) > 0.7:
            flags.append(f"CSVdiff={abs(best-csv_v):.2f}")
        if flags:
            out_lines.append(f"  t={t} EEG1={round(e1,3) if e1 is not None else None} EEG2={round(e2,3) if e2 is not None else None} CSV={csv_v} {flags}")

open('49_94_diff_out.txt', 'w').write('\n'.join(out_lines))
print('wrote 49_94_diff_out.txt, lines:', len(out_lines))
