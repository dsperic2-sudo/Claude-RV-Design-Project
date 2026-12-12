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
EEG2 = '../EEG_Trace_Database/52_69_EEG2.jpg'

calib1 = calibrate_image(EEG1, [0, 30, 60, 90, 120], db_scale_top=18, db_scale_bottom=1, include_gamma=True)
calib2 = calibrate_image(EEG2, [60, 90, 120, 150, 180], db_scale_top=18, db_scale_bottom=1, include_gamma=True)

df = pd.read_csv('data/session_52_69_full_table_0p5s.csv')

colors = {
    'delta_dB': (56/255, 165/255, 159/255),
    'theta_dB': (75/255, 180/255, 215/255),
    'alpha_dB': (70/255, 116/255, 193/255),
    'beta_dB': (140/255, 100/255, 212/255),
}

def make_overlay(calib, img_path, t_range, db_range, out_path, title):
    img = np.array(Image.open(img_path))
    x0, x1 = calib['plot_x_range']
    y0, y1 = calib['plot_y_range']
    t_from_x = calib['t_from_x']
    db_from_y = calib['db_from_y']
    crop = img[y0:y1, x0:x1]
    extent = [t_from_x(x0), t_from_x(x1), db_from_y(y1), db_from_y(y0)]

    fig, ax = plt.subplots(figsize=(16, 9), facecolor='#1a1730')
    ax.imshow(crop, extent=extent, aspect='auto')
    for col, c in colors.items():
        band = col.replace('_dB', '')
        sub = df[['t_s', col]].dropna()
        sub = sub[(sub.t_s >= t_range[0]) & (sub.t_s <= t_range[1])]
        ax.plot(sub.t_s, sub[col], 'o--', color='white', linewidth=1.2, markersize=3, alpha=0.95)
        ax.plot(sub.t_s, sub[col], 'o--', color=c, linewidth=1.0, markersize=2.5, alpha=0.9, label=band)
    ax.set_xlim(t_range)
    ax.set_ylim(db_range)
    ax.set_title(title, color='white', fontsize=13)
    ax.legend(loc='upper right', facecolor='#1a1730', labelcolor='white')
    ax.tick_params(colors='white')
    ax.grid(True, alpha=0.2)
    plt.tight_layout()
    plt.savefig(out_path, dpi=110, facecolor='#1a1730')
    plt.close()
    print('saved', out_path)

make_overlay(calib1, EEG1, (0, 17), (0, 19), '52_69_zoom_0_17.png', '52_69 EEG1 t=0-17 (delta/alpha/beta flags)')
make_overlay(calib1, EEG1, (28, 40), (4, 15), '52_69_zoom_28_40.png', '52_69 EEG1 t=28-40 (theta/alpha flags)')
make_overlay(calib1, EEG1, (40, 50), (3, 15), '52_69_zoom_40_50.png', '52_69 EEG1 t=40-50 (beta flags)')
make_overlay(calib2, EEG2, (150, 165), (2, 10), '52_69_zoom_150_165.png', '52_69 EEG2 t=150-165 (theta flag)')
make_overlay(calib1, EEG1, (50, 60), (4, 14), '52_69_zoom_e1_50_60.png', '52_69 EEG1 t=50-60 (near end)')
make_overlay(calib2, EEG2, (55, 65), (4, 14), '52_69_zoom_e2_55_65.png', '52_69 EEG2 t=55-65 (beta E1/E2 diff)')
