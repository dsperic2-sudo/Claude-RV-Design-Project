# System_ID_Tools: Muse EEG Reverse Engineering Pipeline

**Purpose:** Automated extraction and analysis of EEG spectral data (delta, theta, alpha, beta frequencies) and calm-score traces from Muse app screenshots into reproducible signal files.

**Status:** Production-ready for sessions 1-43 (July 28 batch); ready to extend to sessions 44+ with new digitized data.

---

## Quick Start

### Build the Excel workbook (after adding new sessions)
```bash
cd System_ID_Tools/scripts
python3 build_full_signal_file.py
```

Output: `SystemID_Signals_YYYY-MM-DD.xlsx` in current directory (move to `data/` manually or patch script).

### Run parameter calibration (tune FSM thresholds)
```bash
python3 calibrate_params.py
```

### Run analysis pipeline (full FSM simulation)
```bash
python3 run_analysis.py
```

---

## Directory Structure

```
System_ID_Tools/
├── README.md                          # This file
├── ARCHITECTURE.md                    # Design decisions, known issues, roadmap
│
├── locked_colors.py                   # IMMUTABLE: RGB codes for curve detection
│
├── core/                              # Core extraction & processing modules
│   ├── extract_lib.py                 # OCR, axis calibration, curve detection
│   ├── fuse_captures.py               # EEG1+EEG2 combination logic
│   ├── muse_state_machine.py          # Full FSM (Calibrator, EMA, RenderTracker, etc.)
│   └── interpolation.py               # Signal interpolation (interp, interp_range)
│
├── data_models/                       # Data structures & schemas
│   ├── manifest.py                    # Session metadata registry (legacy)
│   └── session_data.py                # Unified session digitization format
│
├── digitized_data/                    # Raw digitized anchor points by batch
│   ├── sessions_37_43.py              # 7 calibration sessions (inline in build_full_signal_file.py)
│   ├── sessions_23_33.py              # 6 additional sessions
│   ├── sessions_batch4_template.py    # Template + instructions for 44-50
│   └── DIGITIZATION_GUIDE.md          # Manual digitization methodology
│
├── scripts/                           # Runnable entry points
│   ├── build_full_signal_file.py      # Main: build xlsx from digitized data
│   ├── calibrate_params.py            # Parameter grid-search (FSM tuning)
│   ├── sweep_slow_rate.py             # Threshold sweep analysis
│   ├── test_beta_hypothesis.py        # Beta band hypothesis testing
│   └── run_analysis.py                # Full pipeline (simulation + validation)
│
├── data/                              # Output & reference data
│   ├── SystemID_Signals_2026-07-28.xlsx  # 13 sessions, uniform 2.5s grid
│   ├── Master_SystemID_Dataset.csv       # Session metadata (39 sessions)
│   ├── Master_SystemID_Dataset.json      # Same, JSON format
│   └── DATA_SCHEMA.md                    # Excel schema & field descriptions
│
└── outputs/                           # Generated analysis results
    └── (analysis outputs here)
```

---

## Key Concepts

### Signal Representation
- **Raw signals:** Sparse anchor points `List[(t_seconds, value)]` extracted from screenshots
- **EEG bands:** delta, theta, alpha, beta — power in dB from Muse "Brainwave Powerbands" chart
- **Calm trace:** Arbitrary relative scale (-2 = deep calm, 0 = neutral, +2 = active)
- **Badge:** % calm score from Muse app (0-100)
- **Dwell:** Time in each zone (active_s, neutral_s, calm_s)

### Processing Pipeline
1. **Digitization:** Manual extraction of anchor points from screenshots → Python tuples
2. **Calibration:** Independent axis calibration per EEG screenshot (pixel → dB, pixel → time)
3. **Fusion:** Combine EEG1 (calibration + main) + EEG2 (tail) using overlap as sanity check
4. **Interpolation:** Sparse points → uniform 2.5s time grid (0, 2.5, 5.0, 7.5, ...)
5. **Assembly:** Per-session DataFrame with all columns at uniform time grid
6. **Output:** Multi-sheet Excel workbook

### Interpolation (Critical)
- **`interp(points, dt, t_end)`** (from `run_sysid.py`):
  - Assumes series starts at t=0
  - ⚠️ Bug: Will extrapolate backward if series starts later
  - Use for: delta, theta, alpha, beta (all start near t=0)

- **`interp_range(points, dt, t_start, t_end)`** (from `interp_range.py`):
  - Starts at series' own first timestamp
  - ✅ Correct for: calm trace (typically starts t=45-55s)
  - Use for: Any series with late start time

---

## Adding New Sessions (44-50)

### Step 1: Digitize (Manual or Automated)
Create or extend digitization module:

**Option A: Create `digitized_data/sessions_44_50.py`**
```python
# Sessions 44-50, July 29 capture

s44_delta = [(0, 10), (5, 8), (10, 9), ..., (end, value)]
s44_theta = [(0, 8), (5, 7), (10, 8), ..., (end, value)]
s44_alpha = [(0, 6), (5, 6), (10, 7), ..., (end, value)]
s44_beta = [(0, 2), (5, 2), (10, 3), ..., (end, value)]
s44_calm = [(45, -0.3), (55, -1.0), ..., (end, value)]
s44_badge = 87
s44_dwell = {'active_s': 0, 'neutral_s': 17, 'calm_s': 121}
s44_files = {'trace': '44_87.jpg', 'eeg1': '44_87_EEG1.jpg', 'eeg2': '44_87_EEG2.jpg'}

# ... repeat for sessions 45-50
```

**Option B: Use `build_full_signal_file.py`'s interactive mode**
- Script prompts for axis calibration per image
- Extracts curves by color
- Prompts for anchor point verification

### Step 2: Integrate into Build Script
Edit `scripts/build_full_signal_file.py`:
```python
from digitized_data.sessions_44_50 import (s44_delta, s44_theta, ..., s50_dwell, s50_files)

# Add to build process:
S("44_87", s44_files, s44_badge, delta=s44_delta, theta=s44_theta, 
  alpha=s44_alpha, beta=s44_beta, calm=s44_calm, has_calib=True, dwell=s44_dwell)
# ... repeat for 45-50
```

### Step 3: Run Build
```bash
cd scripts/
python3 build_full_signal_file.py
mv SystemID_Signals_*.xlsx ../data/
```

Output file: `SystemID_Signals_2026-07-29.xlsx` (append to existing)

---

## File Dependencies

### Core Modules
- `locked_colors.py` — No dependencies (immutable reference)
- `extract_lib.py` — Needs: PIL, numpy, pytesseract (optional), cv2 (optional)
- `muse_state_machine.py` — Needs: numpy
- `fuse_captures.py` — Needs: numpy, extract_lib

### Build Scripts
- `build_full_signal_file.py` — Needs: pandas, openpyxl, all core modules
- `calibrate_params.py` — Needs: numpy, muse_state_machine
- Others — Check script headers

### Install Dependencies
```bash
pip install pillow numpy scipy pandas openpyxl opencv-python pytesseract scikit-learn
```

---

## Known Issues & TODOs

| Issue | Impact | Status |
|-------|--------|--------|
| Automation (delta/theta separation) | Manual digitization required | Documented; retry strategy documented in ARCHITECTURE.md |
| Interp bug (assumes t=0) | Silent errors if misused | Use correct function per signal type |
| ZoneParams.neutral_thresh ambiguity | FSM zone classification | Open problem, flagged but not fixed |
| Baseline calibration → centerline coupling | Unresolved finding | Affects zone classification |
| build_full_signal_file.py writes to CWD | Manual move needed | Patch output path or run from scripts/ |

See `ARCHITECTURE.md` for detailed discussion.

---

## Testing & Validation

### Badge Formula (Sanity Check)
```
badge_pct = floor(100 * calm_s / (active_s + neutral_s + calm_s))
```
Should match badge from trace screenshot exactly for all digitized sessions.

### EEG1/EEG2 Overlap Agreement
When digitizing sessions with two captures:
- Extract both independently with own axis calibration
- Check overlap window (t=40-45s approx)
- Curves should agree within ±1 dB (theta may be up to ±2 dB)
- If not, re-check axis calibration or anchor points

### Signal Ranges (Typical)
- **Delta/Theta:** 0-20 dB range typical
- **Alpha:** 5-15 dB range, quite stable
- **Beta:** 0-10 dB range
- **Calm:** -2 to +2 (arbitrary relative scale)

---

## Questions?

Refer to:
- `ARCHITECTURE.md` — Design decisions, failed attempts, roadmap
- `digitized_data/DIGITIZATION_GUIDE.md` — Manual extraction methodology
- `data/DATA_SCHEMA.md` — Excel file structure
- Individual script headers — Purpose and usage

