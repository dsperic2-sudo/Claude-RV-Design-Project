import sys
sys.path.insert(0, '.')
import numpy as np
import pandas as pd
from PIL import Image
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from pixel_color_tracker import calibrate_image

EEG1 = '../EEG_Trace_Database/52_69_EEG1.jpg'
calib1 = calibrate_image(EEG1, [0, 30, 60, 90, 120], db_scale_top=18, db_scale_bottom=1, include_gamma=True)

df = pd.read_csv('data/session_52_69_full_table_0p5s.csv')

img = np.array(Image.open(EEG1))
x0, x1 = calib1['plot_x_range']
y0, y1 = calib1['plot_y_range']
t_from_x = calib1['t_from_x']
db_from_y = calib1['db_from_y']
crop = img[y0:y1, x0:x1]
extent = [t_from_x(x0), t_from_x(x1), db_from_y(y1), db_from_y(y0)]

fig, ax = plt.subplots(figsize=(16, 9), facecolor='#1a1730')
ax.imshow(crop, extent=extent, aspect='auto')

sub = df[['t_s', 'beta_dB']].dropna()
sub = sub[(sub.t_s >= 0) & (sub.t_s <= 6)]
ax.plot(sub.t_s, sub.beta_dB, 'o--', color='red', linewidth=1.0, markersize=4, alpha=0.9, label='beta (current CSV)')

# pixel-search evidence points (strict + fallback)
evidence = {0.5:3.03,0.75:3.26,1.0:3.50,1.25:3.74,1.5:3.97,1.75:4.09,2.0:4.33,2.25:4.55,2.5:4.74,
            2.9:4.51,3.0:4.51,3.2:4.06,3.5:3.96,3.8:4.08,4.0:4.02,4.2:4.34,4.5:6.46,4.75:6.54,5.0:6.69,5.5:6.94,6.0:7.25}
ts = sorted(evidence.keys())
vs = [evidence[t] for t in ts]
ax.plot(ts, vs, 'x', color='yellow', markersize=8, markeredgewidth=2, label='pixel-search evidence')

ax.set_xlim(0, 6)
ax.set_ylim(2, 9)
ax.set_title('52_69 beta t=0-6: current CSV (red) vs pixel-search evidence (yellow x)', color='white')
ax.legend(loc='upper left', facecolor='#1a1730', labelcolor='white')
ax.tick_params(colors='white')
ax.grid(True, alpha=0.2)
plt.tight_layout()
plt.savefig('52_69_beta_verify.png', dpi=110, facecolor='#1a1730')
print('saved')
