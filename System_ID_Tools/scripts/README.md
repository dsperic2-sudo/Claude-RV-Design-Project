# System_ID_Tools Scripts

Runnable entry points for the extraction and analysis pipeline.

## Main Scripts

### build_full_signal_file.py
**Purpose:** Build Excel workbook from digitized session data

**Usage:**
```bash
cd scripts/
python3 build_full_signal_file.py
```

**Output:** `SystemID_Signals_YYYY-MM-DD.xlsx` in current directory (move to `../data/` manually)

**How it works:**
1. Imports digitized data from `digitized_data/*.py` modules
2. Interpolates each signal band to uniform 2.5s grid
3. Combines all bands + calm trace + metadata into per-session DataFrame
4. Writes multi-sheet Excel workbook

**To add sessions 44-50:**
1. Fill in `digitized_data/sessions_batch4_template.py` with extracted anchor points
2. Import new session module in `build_full_signal_file.py`
3. Add S() calls for each new session
4. Run script

### calibrate_params.py
**Purpose:** Grid-search over FSM parameters to find optimal badge-prediction thresholds

**Usage:**
```bash
python3 calibrate_params.py
```

**Output:** Parameter recommendations, visualization of search space

**Configuration:** Edit thresholds being swept (neutral_thresh, slow_rate, etc.)

### sweep_slow_rate.py
**Purpose:** Analyze effect of slow_rate parameter on zone classification

**Usage:**
```bash
python3 sweep_slow_rate.py
```

**Depends on:** Sessions with known ground-truth badges

### test_beta_hypothesis.py
**Purpose:** Test beta-band weighting hypothesis (e(t)=delta_z+theta_z+w*beta_z)

**Usage:**
```bash
python3 test_beta_hypothesis.py
```

---

## Adding New Sessions

### Workflow

1. **Digitize:** Open screenshots in `EEG_Trace_Database/`, manually extract anchor points
   - Follow guide in `digitized_data/DIGITIZATION_GUIDE.md`
   - Record as tuples: `(time_seconds, value)`

2. **Fill template:** Edit `digitized_data/sessions_batch4_template.py`
   - Copy example for session 44
   - Fill in for sessions 45-50
   - Verify badge formula: `floor(100 * calm_s / (active_s+neutral_s+calm_s))`

3. **Integrate:** Update `build_full_signal_file.py`
   ```python
   # Add import at top:
   from digitized_data.sessions_batch4_template import (
       s44_delta, s44_theta, s44_alpha, s44_beta, s44_calm, s44_badge, s44_dwell, s44_files,
       ... (and 45-50)
   )
   
   # Add S() call for each session:
   S("44_87", s44_files, s44_badge, 
     delta=s44_delta, theta=s44_theta, alpha=s44_alpha, beta=s44_beta, calm=s44_calm,
     has_calib=True, dwell=s44_dwell)
   ```

4. **Build:** Run `build_full_signal_file.py`
   ```bash
   cd scripts/
   python3 build_full_signal_file.py
   mv SystemID_Signals_*.xlsx ../data/
   ```

5. **Verify:** Open generated Excel file
   - Check sheets for all sessions
   - Verify columns populated
   - Spot-check a few badge calculations

---

## File Dependencies

Each script imports from:
- `core/` — Extraction, interpolation, FSM modules
- `data_models/` — Session manifest
- `digitized_data/` — Raw digitized anchor points

Make sure `__init__.py` files exist in each directory.

---

## Troubleshooting

### ModuleNotFoundError
- Check that you're running from `scripts/` directory
- Verify `__init__.py` exists in parent directories (core/, data_models/, digitized_data/)
- Run with: `python3 -c "import sys; sys.path.insert(0, '..'); ..."`

### Column mismatch in Excel output
- Verify all sessions have same columns (legacy_sid, source_*, t_s, delta_dB, etc.)
- Check that files dict matches schema: `{'trace': '...', 'eeg1': '...', 'eeg2': '...'}`

### Badge mismatch
- Verify dwell numbers from image: `floor(100 * calm_s / (active_s+neutral_s+calm_s))` must equal badge_pct
- If off, re-check dwell_calm_s, dwell_active_s, dwell_neutral_s values

---

## Next Steps

See `../README.md` for full project overview and future phases.
