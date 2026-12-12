# SystemID_Signals Excel File Schema

## Overview

**File:** `SystemID_Signals_2026-07-28.xlsx` (and future date-stamped variants)

**Purpose:** Uniform timeseries data for all digitized sessions, one sheet per session + README sheet

**Grid:** All timeseries are on the same uniform **2.5-second time grid** (0, 2.5, 5.0, 7.5, 10.0, ...)

---

## Columns (in order)

| Column | Type | Description |
|--------|------|-------------|
| `legacy_sid` | str | Session identifier (e.g., "S20_100c", "37_90") |
| `source_eeg1` | str | Filename of EEG1 screenshot (calibration + main) |
| `source_eeg2` | str | Filename of EEG2 screenshot (tail view) |
| `source_trace` | str | Filename of trace screenshot |
| `t_s` | float | Time in seconds (on uniform 2.5s grid) |
| `delta_dB` | float | Delta band power in dB |
| `theta_dB` | float | Theta band power in dB |
| `alpha_dB` | float | Alpha band power in dB |
| `beta_dB` | float | Beta band power in dB |
| `calm_relative` | float | Calm trace value (arbitrary relative scale, -2 to +2 approx) |
| `badge_pct` | int | Session calm score badge (0-100%) |
| `has_calibration_phase` | bool | True if session included calibration window (first ~40s) |
| `dwell_active_s` | float | Time spent in Active zone (seconds) |
| `dwell_neutral_s` | float | Time spent in Neutral zone (seconds) |
| `dwell_calm_s` | float | Time spent in Calm zone (seconds) |

---

## Time Grid

All EEG band signals (delta, theta, alpha, beta) share the same 2.5s grid:
```
t_s: 0, 2.5, 5.0, 7.5, 10.0, 12.5, ..., t_end
```

**Calm trace** follows the same grid, BUT:
- It's independently interpolated
- May have `NaN`/blank values for t before the trace data starts (typically t < 40-50s)
- This is correct, not a bug: trace screenshot's visible time window starts later than EEG

---

## Data Format Notes

### dB values
- Float type, one decimal or more precision
- Range varies by band (see typical ranges in ARCHITECTURE.md)
- No special handling for missing values (should not occur if digitization is complete)

### calm_relative
- Float, range roughly -2 to +2 (arbitrary scale)
- Negative = calm zone, positive = active zone, ~0 = neutral
- May be NaN for early time steps (before trace data)

### badge_pct
- Integer, 0-100
- Same value repeated for every row in a session (it's per-session, not per-timepoint)

### dwell_*_s
- Float, seconds
- Same value repeated for every row in a session
- Formula check: `floor(100 * dwell_calm_s / (dwell_active_s + dwell_neutral_s + dwell_calm_s))` should equal `badge_pct`

### has_calibration_phase
- Boolean (True/False)
- Most sessions have calibration (first ~40s of data)
- Some sessions have EEG data starting late (missing calibration phase)

---

## Per-Session Sheets

**Sheet naming:** One sheet per session, named by `legacy_sid` (e.g., "S20_100c", "37_90")

**Example:** Sheet "S20_100c" contains:
- Row 1: Header (column names)
- Rows 2-N: Data rows, one per time grid point

---

## Reference Files

**Master_SystemID_Dataset.csv** (complementary, not duplicate):
- Per-session metadata: badge, dwell breakdown, fit classification, baseline stats
- Used for session-level analysis and validation
- NOT the same as the xlsx file (which has per-timepoint data)

---

## Validation Checklist

When opening the xlsx file:

- [ ] All sheets present for digitized sessions?
- [ ] Header row matches schema above?
- [ ] All columns populated (no entirely blank columns)?
- [ ] Time grid is uniform 2.5s intervals?
- [ ] dB values are within typical ranges (not all zero, not NaN)?
- [ ] calm_relative has NaN for early times (before trace starts)?
- [ ] badge_pct and dwell values are constant within each sheet?
- [ ] Badge formula check passes for at least one session?

---

## Future Updates

When adding sessions 44-50:
1. New sessions will appear as new sheets
2. All columns and schema remain the same
3. Output file renamed to `SystemID_Signals_2026-07-29.xlsx` (or date-stamped variant)
4. May append to existing file or overwrite (depends on user preference)
