#!/usr/bin/env python3
"""
Generate HTML/SVG plot of EEG traces with proper colors.
"""

import sys
from pathlib import Path
import numpy as np
from openpyxl import load_workbook

sys.path.insert(0, str(Path(__file__).parent.parent))
from locked_colors import LOCKED_COLORS

xlsx_path = Path(__file__).parent.parent.parent / 'data' / 'SystemID_Signals_2026-07-30.xlsx'
wb = load_workbook(xlsx_path)

def plot_session_html(session_num):
    """Generate HTML plot of EEG traces."""
    sheet_name = f'Session {session_num}'

    if sheet_name not in wb.sheetnames:
        print(f"ERROR: Sheet '{sheet_name}' not found")
        return

    ws = wb[sheet_name]

    # Read data
    t_data = []
    bands_data = {'delta': [], 'theta': [], 'alpha': [], 'beta': [], 'gamma': []}

    for row in range(2, ws.max_row + 1):
        t = ws.cell(row, 1).value
        delta = ws.cell(row, 2).value
        theta = ws.cell(row, 3).value
        alpha = ws.cell(row, 4).value
        beta = ws.cell(row, 5).value
        gamma = ws.cell(row, 6).value

        if t is None or delta is None:
            continue

        t_data.append(float(t))
        bands_data['delta'].append(float(delta) if delta else 0)
        bands_data['theta'].append(float(theta) if theta else 0)
        bands_data['alpha'].append(float(alpha) if alpha else 0)
        bands_data['beta'].append(float(beta) if beta else 0)
        bands_data['gamma'].append(float(gamma) if gamma else 0)

    if not t_data:
        print(f"ERROR: No data found")
        return

    # Convert to numpy arrays
    t_data = np.array(t_data)
    for band in bands_data:
        bands_data[band] = np.array(bands_data[band])

    # Find data ranges
    t_min, t_max = t_data.min(), t_data.max()
    all_data = np.concatenate([bands_data[b] for b in bands_data])
    y_min, y_max = all_data.min(), all_data.max()

    # SVG dimensions
    svg_width = 1200
    svg_height = 600
    margin_left = 80
    margin_right = 40
    margin_top = 50
    margin_bottom = 60

    plot_width = svg_width - margin_left - margin_right
    plot_height = svg_height - margin_top - margin_bottom

    def scale_x(t):
        return margin_left + (t - t_min) / (t_max - t_min) * plot_width

    def scale_y(val):
        return margin_top + plot_height - (val - y_min) / (y_max - y_min) * plot_height

    # Generate SVG
    svg_lines = [
        f'<svg width="{svg_width}" height="{svg_height}" xmlns="http://www.w3.org/2000/svg">',
        '<style>text { font-family: Arial, sans-serif; font-size: 11px; } .title { font-size: 18px; font-weight: bold; }</style>',
        '<defs><marker id="arrowhead" markerWidth="10" markerHeight="10" refX="9" refY="3" orient="auto"><polygon points="0 0, 10 3, 0 6" fill="#333"/></marker></defs>',
    ]

    # Background
    svg_lines.append(f'<rect width="{svg_width}" height="{svg_height}" fill="white"/>')

    # Title
    svg_lines.append(f'<text x="{svg_width//2}" y="30" text-anchor="middle" class="title">Session {session_num}: EEG Spectral Bands (Hz Power in dB)</text>')

    # Grid
    svg_lines.append(f'<line x1="{margin_left}" y1="{margin_top}" x2="{margin_left}" y2="{margin_top + plot_height}" stroke="#333" stroke-width="2"/>')
    svg_lines.append(f'<line x1="{margin_left}" y1="{margin_top + plot_height}" x2="{svg_width - margin_right}" y2="{margin_top + plot_height}" stroke="#333" stroke-width="2"/>')

    # Gridlines
    for t_tick in range(0, int(t_max) + 1, 20):
        x = scale_x(t_tick)
        svg_lines.append(f'<line x1="{x}" y1="{margin_top}" x2="{x}" y2="{margin_top + plot_height}" stroke="#ddd" stroke-width="1"/>')
        svg_lines.append(f'<text x="{x}" y="{margin_top + plot_height + 20}" text-anchor="middle">{t_tick}s</text>')

    # Y gridlines
    y_ticks = np.linspace(y_min, y_max, 8)
    for y_val in y_ticks:
        y = scale_y(y_val)
        svg_lines.append(f'<line x1="{margin_left}" y1="{y}" x2="{svg_width - margin_right}" y2="{y}" stroke="#eee" stroke-width="1"/>')
        svg_lines.append(f'<text x="{margin_left - 10}" y="{y + 4}" text-anchor="end">{y_val:.1f}</text>')

    # Calibration phase marker (60s line)
    x_60 = scale_x(60)
    svg_lines.append(f'<line x1="{x_60}" y1="{margin_top}" x2="{x_60}" y2="{margin_top + plot_height}" stroke="#999" stroke-width="1" stroke-dasharray="5,5" opacity="0.5"/>')
    svg_lines.append(f'<text x="{x_60}" y="{margin_top - 10}" text-anchor="middle" font-size="10" fill="#666">Steady-state</text>')

    # Plot curves in order (top to bottom): gamma, beta, alpha, theta, delta
    band_order = ['gamma', 'beta', 'alpha', 'theta', 'delta']

    for band in band_order:
        color = LOCKED_COLORS[band]
        color_hex = f'#{color[0]:02x}{color[1]:02x}{color[2]:02x}'

        data = bands_data[band]
        points = []
        for i, t in enumerate(t_data):
            x = scale_x(t)
            y = scale_y(data[i])
            points.append(f"{x},{y}")

        path_data = " ".join([f"L {p}" for p in points])
        if path_data:
            path_data = f"M {points[0]} {path_data}"
            svg_lines.append(f'<path d="{path_data}" fill="none" stroke="{color_hex}" stroke-width="2" opacity="0.8"/>')

    # Labels
    svg_lines.append(f'<text x="{svg_width // 2}" y="{svg_height - 5}" text-anchor="middle" font-size="12">Time (seconds)</text>')
    svg_lines.append(f'<text x="20" y="{svg_height // 2}" text-anchor="middle" font-size="12" transform="rotate(-90, 20, {svg_height // 2})">Power (dB)</text>')

    # Legend
    legend_x = svg_width - margin_right - 200
    legend_y = margin_top + 20
    for i, band in enumerate(band_order):
        color = LOCKED_COLORS[band]
        color_hex = f'#{color[0]:02x}{color[1]:02x}{color[2]:02x}'
        y_pos = legend_y + i * 25

        svg_lines.append(f'<line x1="{legend_x}" y1="{y_pos}" x2="{legend_x + 20}" y2="{y_pos}" stroke="{color_hex}" stroke-width="2"/>')
        svg_lines.append(f'<text x="{legend_x + 30}" y="{y_pos + 5}" font-weight="bold">{band.capitalize()}</text>')

    svg_lines.append('</svg>')

    html_content = f"""<!DOCTYPE html>
<html>
<head>
    <title>Session {session_num} EEG Plot</title>
    <style>
        body {{ font-family: Arial, sans-serif; margin: 20px; background: #f5f5f5; }}
        .container {{ background: white; padding: 20px; border-radius: 8px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }}
        .info {{ margin-top: 20px; display: grid; grid-template-columns: 1fr 1fr; gap: 20px; }}
        .info-box {{ background: #f9f9f9; padding: 15px; border-left: 4px solid #333; }}
        .info-box h3 {{ margin-top: 0; font-size: 14px; }}
        .info-box p {{ margin: 5px 0; font-size: 12px; }}
    </style>
</head>
<body>
    <div class="container">
        <h1>Session {session_num} EEG Spectral Analysis</h1>
        {''.join(svg_lines)}

        <div class="info">
            <div class="info-box">
                <h3>Calibration Phase (0-60s)</h3>
                <p><b>Gamma:</b> {bands_data['gamma'][0]:.2f} dB</p>
                <p><b>Beta:</b> {bands_data['beta'][0]:.2f} dB</p>
                <p><b>Alpha:</b> {bands_data['alpha'][0]:.2f} dB</p>
                <p><b>Theta:</b> {bands_data['theta'][0]:.2f} dB</p>
                <p><b>Delta:</b> {bands_data['delta'][0]:.2f} dB</p>
            </div>
            <div class="info-box">
                <h3>Steady-State Phase (60-150s)</h3>
                <p><b>Gamma:</b> {bands_data['gamma'][-1]:.2f} dB</p>
                <p><b>Beta:</b> {bands_data['beta'][-1]:.2f} dB</p>
                <p><b>Alpha:</b> {bands_data['alpha'][-1]:.2f} dB</p>
                <p><b>Theta:</b> {bands_data['theta'][-1]:.2f} dB</p>
                <p><b>Delta:</b> {bands_data['delta'][-1]:.2f} dB</p>
            </div>
        </div>
    </div>
</body>
</html>"""

    output_path = Path(__file__).parent.parent.parent / 'data' / f'Session_{session_num}_EEG_Plot.html'
    with open(output_path, 'w') as f:
        f.write(html_content)

    print(f"Saved: {output_path}")

if __name__ == '__main__':
    plot_session_html(47)
