# System_ID_Tools: Architecture & Design Rationale

## Overview

This codebase implements a **reverse-engineering pipeline** for the Muse calm-score algorithm:
1. Extract spectral EEG signals (delta, theta, alpha, beta) from screenshots
2. Model the system's behavior using a state machine (Calibrator → EMA → RenderTracker → RewardQualifier → Zone Classifier)
3. Validate against dwell/badge data
4. Export uniform timeseries for analysis

**Key constraint:** No access to Muse SDK or internal algorithms. All understanding is derived from:
- Screenshots of the app's visualizations
- Observed output (badge %, dwell times, calm traces)
- Manual digitization of raw signals

---

## Data Flow

```
Raw Screenshots
    ↓
[Manual Digitization]
    ↓
Sparse Anchor Points (t, value) tuples
    ↓
[Axis Calibration] (pixel → dB, pixel → seconds)
    ↓
EEG1 Signals + EEG2 Signals
    ↓
[Fusion] (combine + overlap sanity check)
    ↓
Per-band Continuous Timeseries
    ↓
[Interpolation] → uniform 2.5s grid
    ↓
Per-session DataFrame (all bands aligned)
    ↓
[Multi-sheet Excel Workbook]
    ↓
Input to FSM Analysis (muse_state_machine.py)
```

---

## Module Breakdown

### `locked_colors.py`
**Purpose:** Store immutable RGB codes for band curve detection.

**Content:**
```python
LOCKED_COLORS = {
    'delta': (0, 220, 255),    # Bright Cyan
    'theta': (0, 200, 255),    # Bright Cyan (very similar to delta!)
    'alpha': (0, 100, 255),    # Blue
    'beta': (180, 0, 180),     # Purple/Magenta
}
COLOR_TOLERANCE = 40
```

**Why immutable?** Once locked (extracted from reference image 45_97_EEG1.jpg, verified against 45_97_EEG2.jpg), these values are used for all subsequent extractions. Changing them invalidates all prior work.

**Historical note:** First attempted to auto-detect colors via HSV thresholding. Failed due to JPEG compression drift and delta/theta hue overlap. Manual lock is more reliable.

---

### `core/extract_lib.py`
**Source:** From first Claude chat (refined version with OCR + manual fallbacks).

**Functions:**
- `load(path)` — Load image as numpy array
- `ocr_text(arr, box)` — OCR rectangle to extract label text
- `ocr_tokens(arr, box)` — Extract token-level OCR with positions
- `parse_number(s)` — Parse dB value from noisy OCR
- `parse_time_label(s)` — Parse MM:SS time from axis label
- `find_horizontal_gridlines(arr, x_sample, y_range)` — Detect white gridlines (unreliable, see Known Issues)
- `analyze_eeg_image(path)` — Main entry: extract curves, calibrate axes, return (t, value) tuples

**Key design:** Prioritizes transparency over cleverness. Each transformation is explicit and can be inspected.

**Limitations:**
- Gridline detection fails when curves cross gridlines (curves erase the white pixels)
- OCR unreliable on low-contrast axis labels
- Color thresholding works but requires careful calibration per image

---

### `core/fuse_captures.py`
**Source:** From first Claude chat (tested on real double-capture pair S20_100c).

**Purpose:** Combine EEG1 (calibration + main session) with EEG2 (tail view) when two captures exist.

**Procedure:**
1. Calibrate each image independently to its own axis labels
2. Digitize curves separately in each image's pixel space
3. Convert pixels → (t, dB) using per-image calibration
4. Find overlap window (where EEG1's right edge meets EEG2's left edge)
5. Compute agreement in overlap (mean absolute difference)
6. Issue warning if agreement exceeds threshold (delta/alpha/beta: <1 dB, theta: up to 2 dB)
7. Concatenate timeseries in chronological order

**What it does NOT do:**
- Cross-correlation to align the two timeseries
- Math stitch (weighted average in overlap region)
- Rescaling to match amplitudes

These weren't needed: independent axis calibration + simple concatenation was sufficient for all tested sessions.

**Output:** `FusionResult` dataclass with:
- `.ok` — Boolean: agreement within threshold?
- `.curves` — Dict of fused FusedCurve objects (t, db, source)
- `.overlap_window_s` — (t_start, t_end) of overlap
- `.overlap_agreement_dB` — Per-band agreement metrics

---

### `core/muse_state_machine.py`
**Source:** From second Claude chat (clean-room implementation based on observed behavior).

**Model:**
The Muse calm-score algorithm is modeled as:

1. **Calibrator** — During first 40s, establishes baseline for z-score normalization
   - Reads delta, theta during silent baseline
   - Computes mean, std across calibration window
   - Critical finding: baseline mu/sigma ALSO affect zone centerline placement (unresolved)

2. **EMA Filters** — Exponential moving average smoothing
   - Separate EMA per band
   - Configurable time constant (default ~5-10s)

3. **RenderTracker** — Renders the calm trace at 2Hz
   - Takes EMA-smoothed input
   - Outputs displayed calm_relative trace
   - Drives dwell counter

4. **RewardQualifier** — Temporal qualification of "calm" episodes
   - Minimum dwell time in calm zone before badge increments
   - State machine: ACQUIRE → CAPTURE → RELEASE
   - Prevents noise from inflating badge

5. **ZoneParams** — Classification into active/neutral/calm zones
   - `active_thresh`, `neutral_thresh` (thresholds in z-space)
   - **Known issue:** `neutral_thresh=0.5` makes "calm" = `<= 0.5`, not a proper bounded zone
   - This ambiguity affects zone classification; parameter sweep recommended

**Entry point:** `run_session(delta, theta, alpha, beta, calib_window_s=40, **params) → badge_pct, dwell, trace`

---

### `core/interpolation.py`
**Sources:** `interp()` from `run_sysid.py` (first chat); `interp_range()` from `interp_range.py` (second chat).

**Problem:** Sparse anchor points must be resampled to uniform 2.5s grid for Excel output.

**Two implementations (NOT interchangeable):**

#### `interp(points, dt, t_end)`
```python
def interp(points, dt, t_end):
    """Linear interpolation, assumes t_start=0."""
    t_grid = np.arange(0, t_end + dt, dt)
    t_vals, vals = zip(*points)
    return np.interp(t_grid, t_vals, vals)
```
- Assumes series starts at t=0
- ⚠️ **Bug:** If series has gap (e.g., first point at t=45), will extrapolate backward and produce nonsense values for t < 45
- Safe for: delta, theta, alpha, beta (all start near t=0-10s)
- Unsafe for: calm (typically starts t=45-55s)

#### `interp_range(points, dt, t_start, t_end)`
```python
def interp_range(points, dt, t_start, t_end):
    """Linear interpolation, respects series' actual time range."""
    # Doesn't extrapolate before first point
    t_grid = np.arange(t_start, t_end + dt, dt)
    t_vals, vals = zip(*points)
    return np.interp(t_grid, t_vals, vals)
```
- Uses series' own first and last timestamps
- Correct for any series regardless of start time
- Safe for: calm, or any other series with late start

**Usage in `build_full_signal_file.py`:**
```python
delta_interp = interp(delta_points, dt=2.5, t_end=170)   # Uses interp()
calm_interp = interp_range(calm_points, dt=2.5, 
                           t_start=calm_points[0][0], 
                           t_end=max(t_end, calm_points[-1][0]))  # Uses interp_range()
```

---

### `data_models/manifest.py`
**Source:** From first Claude chat.

**Purpose:** Legacy session registry with filename mappings.

**Format:**
```python
SESSIONS = [
    dict(sid="S01_Fig26", trace="Fig26.png", eeg=["Fig27.png"], badge=100, ...),
    ...
]
```

**Status:** Kept for reference; not used in new build pipeline (second chat uses inline dicts in `build_full_signal_file.py` instead).

**Consider:** Migrate to unified format if extending to many more sessions.

---

### `digitized_data/sessions_*.py`
**Purpose:** Store raw digitized anchor points by batch.

**Format (from second chat):**
```python
s44_delta = [(0, 10), (5, 8), (10, 9), ..., (170, 3)]
s44_theta = [(0, 8), (5, 7), (10, 8), ..., (170, 2)]
s44_alpha = [(0, 6), (5, 6), (10, 7), ..., (170, 9)]
s44_beta = [(0, 2), (5, 2), (10, 3), ..., (170, 2)]
s44_calm = [(45, -0.3), (55, -1.0), (60, -1.5), ..., (170, -1.5)]
s44_badge = 87
s44_dwell = {'active_s': 0, 'neutral_s': 17, 'calm_s': 121}
s44_files = {'trace': '44_87.jpg', 'eeg1': '44_87_EEG1.jpg', 'eeg2': '44_87_EEG2.jpg'}
```

**Why tuples, not DataFrames?** Tuples are:
- Lightweight and transparent (easy to eyeball and verify)
- Immutable (can't accidentally modify)
- Version-controllable (no library version dependencies)
- Human-readable (can see all data at a glance)

**Organization:** Group by batch/date so lineage is clear.

---

### `scripts/build_full_signal_file.py`
**Source:** From second Claude chat (refactored for this codebase).

**Purpose:** Main entry point. Build Excel workbook from digitized data.

**Workflow:**
1. Import digitized data from `digitized_data/sessions_*.py`
2. For each session:
   - Interpolate each band to 2.5s grid
   - Align calm trace (using interp_range)
   - Combine into one DataFrame per session
3. Write multi-sheet workbook (one sheet per session + README)

**Output schema:**
```
legacy_sid, source_eeg1, source_eeg2, source_trace, t_s,
delta_dB, theta_dB, alpha_dB, beta_dB, calm_relative,
badge_pct, has_calibration_phase, dwell_active_s, dwell_neutral_s, dwell_calm_s
```

**Known issue:** Writes to current working directory (scripts/). Patch output path or move file after build.

---

### `scripts/calibrate_params.py`
**Source:** From second Claude chat.

**Purpose:** Grid-search over FSM parameters to minimize badge prediction error.

**Approach:**
- Use 7+ sessions with known badges
- Sweep: `neutral_thresh`, `slow_rate`, `release_threshold`
- For each combo: run FSM simulation, compute badge MSE
- Find combination with lowest MSE

**Output:** Parameter recommendations + visualization of search space.

---

## Known Issues & Open Problems

### 1. Delta/Theta Color Separation (FAILED AUTOMATION ATTEMPT)
**Problem:** Delta (0, 220, 255) and Theta (0, 200, 255) are nearly identical in RGB space.

**Impact:** Auto-detection via color thresholding can't distinguish them.

**Attempted fixes:**
- HSV thresholding: Failed (hue overlap, JPEG compression noise)
- K-means clustering on legend swatches: Works but still requires manual separation
- Gridline-based detection: Doesn't work in curve-dense regions

**Current workaround:** Manual digitization (human can see they're different, even if RGB is similar).

**Future retry strategy (from second chat):**
1. Sample legend-dot colors PER-IMAGE (colors drift slightly per screenshot)
2. Use nearest-color matching instead of fixed global thresholds
3. Derive y-axis calibration from OCR'd label positions (left margin), not gridline detection
4. Manually verify first few anchor points per session, then trust automation

---

### 2. Gridline Detection (PARTIALLY FAILED)
**Problem:** Finding horizontal gridlines via brightness/saturation fails when curves cross them (curves erase white pixels).

**Impact:** Can't auto-derive y-axis scale in high-curve-density regions.

**Current workaround:** OCR axis labels instead of detecting gridlines.

**Status:** Works well enough when combined with OCR fallback.

---

### 3. Baseline Calibration → Centerline Coupling (UNRESOLVED)
**Observation:** Sessions with different baseline calibration show different zone centerlines for the same underlying signal.

**Impact:** Zone classification (active/neutral/calm) is not purely data-driven; it depends on calibration history.

**Status:** Documented but not fixed. Flagged in `muse_state_machine.py`.

**Recommendation:** This is a finding about the app's real behavior, not a bug. Calibrate all sessions with same setup if possible.

---

### 4. ZoneParams.neutral_thresh Ambiguity
**Current setting:** `neutral_thresh = 0.5`

**Interpretation:** Everything `z <= 0.5` is classified as "calm", not a bounded [active_thresh, neutral_thresh] zone.

**Impact:** Zone classification is asymmetric; "calm" and "active" are not balanced.

**Status:** Identified during parameter sweep. Not fixed.

**Recommendation:** Run `calibrate_params.py` to find optimal thresholds per user.

---

### 5. build_full_signal_file.py Output Path
**Issue:** Writes to current working directory (scripts/) instead of data/.

**Workaround:** Run from scripts/, then move output, or patch the script:
```python
# Change this:
wb.save(f"SystemID_Signals_{date}.xlsx")

# To this:
output_dir = Path(__file__).parent.parent / "data"
output_dir.mkdir(exist_ok=True)
wb.save(output_dir / f"SystemID_Signals_{date}.xlsx")
```

---

## Design Decisions

### Why Sparse Anchor Points (Not Full Timeseries)?
- Screenshots show compressed time; can't read every individual data point
- Humans can identify peaks/troughs and gridline crossings
- Sparse points + linear interpolation captures 90%+ of the shape
- Manual effort is proportional to feature complexity (peaks/troughs), not time length

### Why Separate EEG1 + EEG2 (Not Single Capture)?
- Muse app doesn't let you scroll the full session on one screen
- EEG1 = calibration window + most of session
- EEG2 = tail of session + may show different time range
- Separate calibration per view is necessary (app rescales y-axis per view)

### Why Linear Interpolation (Not Splines)?
- Sparse data doesn't support higher-order fitting
- Peaks/troughs already captured as anchor points
- Linear is transparent and predictable
- Reduces overfitting risk

### Why 2.5s Grid (Not Variable)?
- Matches typical Muse render frequency (0.4 Hz nominal, but user sees updates ~every 2.5s)
- Coarse enough to smooth high-frequency noise
- Fine enough to capture meaningful changes in calm/zone transitions
- Uniform grid simplifies Excel output and downstream analysis

### Why Python Tuples (Not CSV)?
- Transparent and version-controllable
- Immutable prevents accidental modifications
- No library dependencies
- Can eyeball data without opening a file
- Human-readable

---

## Future Work

### Phase 1: Complete Sessions 44-50
- [ ] Digitize sessions 44-50 (manual or semi-automated)
- [ ] Create `digitized_data/sessions_44_50.py`
- [ ] Integrate into `build_full_signal_file.py`
- [ ] Generate `SystemID_Signals_2026-07-29.xlsx`
- [ ] Validate badges match via formula check

### Phase 2: Improve Automation
- [ ] Retry color-based curve detection using per-image legend sampling
- [ ] Implement OCR-based axis label detection (left margin + bottom margin)
- [ ] Build confidence scoring for auto-detected anchor points
- [ ] Add manual verification UI for low-confidence extractions

### Phase 3: Expand FSM Model
- [ ] Investigate baseline calibration → centerline coupling (is it real or measurement artifact?)
- [ ] Separate zone threshold calibration from EMA tuning
- [ ] Test on longer sessions (>10 min) to validate stability
- [ ] Compare against multiple users' calibration preferences

### Phase 4: Production Integration
- [ ] Package as CLI tool or web service
- [ ] Add config file support (per-user thresholds, session directories)
- [ ] Implement continuous validation (badge formula, overlap agreement)
- [ ] Generate diagnostic reports per session (calibration quality, outliers, warnings)

---

## References

**Original technical documentation:**
- `Technical_Description_Rev8_1.docx` (CLAUDE.md project document)
- `FIG. 1 Rev. 8` (signal-processing block diagram)

**Key papers/references:**
- Muse hardware: EEG bands, sampling rates (not directly available, inferred from behavior)
- EMA smoothing: standard signal processing
- Z-score normalization: standard statistics
- State machines: RewardQualifier pattern from behavioral neuroscience

