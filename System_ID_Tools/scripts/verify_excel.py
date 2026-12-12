#!/usr/bin/env python3
"""Verify the generated Excel file contents."""

from pathlib import Path
from openpyxl import load_workbook

xlsx_path = Path(__file__).parent.parent.parent / 'data' / 'SystemID_Signals_2026-07-30.xlsx'

print(f"Verifying: {xlsx_path}")
print(f"File exists: {xlsx_path.exists()}")
print(f"File size: {xlsx_path.stat().st_size / 1024:.1f} KB\n")

wb = load_workbook(xlsx_path)

print(f"Sheets: {wb.sheetnames}\n")

# Check README
ws = wb['README']
print("README sheet:")
for row in ws.iter_rows(min_row=1, max_row=3, values_only=True):
    print(f"  {row}")

# Check first data sheet (Session 44)
ws = wb['Session 44']
print("\nSession 44 sheet:")
print(f"  Dimensions: {ws.dimensions}")
print(f"  Max row: {ws.max_row}")

# Read header
print(f"  Headers: ", end='')
for col in range(1, 12):
    val = ws.cell(1, col).value
    print(f"{val} ", end='')
print()

# Sample data rows
print(f"  Sample rows:")
for row in range(2, min(6, ws.max_row+1)):
    t_s = ws.cell(row, 1).value
    delta = ws.cell(row, 2).value
    theta = ws.cell(row, 3).value
    alpha = ws.cell(row, 4).value
    beta = ws.cell(row, 5).value
    calm = ws.cell(row, 6).value
    badge = ws.cell(row, 7).value

    delta_str = f"{delta:.2f}" if delta and delta == delta else "NaN"
    theta_str = f"{theta:.2f}" if theta and theta == theta else "NaN"
    alpha_str = f"{alpha:.2f}" if alpha and alpha == alpha else "NaN"
    beta_str = f"{beta:.2f}" if beta and beta == beta else "NaN"
    calm_str = f"{calm:.2f}" if calm and calm == calm else "NaN"

    print(f"    t={t_s:.1f}s: delta={delta_str}, theta={theta_str}, alpha={alpha_str}, beta={beta_str}, calm={calm_str}, badge={badge}")

print(f"\n  Metadata check:")
for row in range(2, min(6, ws.max_row+1)):
    badge_pct = ws.cell(row, 7).value
    has_cal = ws.cell(row, 8).value
    active = ws.cell(row, 9).value
    neutral = ws.cell(row, 10).value
    calm = ws.cell(row, 11).value
    if row == 2:
        print(f"    badge_pct={badge_pct}, has_calibration={has_cal}, dwell=(active={active}, neutral={neutral}, calm={calm})")

# Check all sessions
print(f"\nAll sessions in workbook:")
for sheet_name in wb.sheetnames:
    if sheet_name != 'README':
        ws = wb[sheet_name]
        row_count = ws.max_row - 1  # Exclude header
        print(f"  {sheet_name}: {row_count} data rows")
