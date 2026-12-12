# Manual Digitization Guide for EEG Sessions

**Reference:** See `../../README.md` for overview; `../../ARCHITECTURE.md` for automation attempts and why they failed.

---

## Quick Overview

For each session (e.g., 44), manually extract four frequency band timeseries (**delta, theta, alpha, beta**) from the EEG screenshots, plus the **calm** trace from the trace screenshot. Data format: sparse `(time_seconds, value_dB)` anchor points, later interpolated to uniform 2.5s grid.

---

## Digitization Workflow (Per Session)

### Step 1: Gather Files
For session N (e.g., 44):
- **Trace image:** `44_87.jpg` — shows the rendered calm-score trace over time
- **EEG view 1:** `44_87_EEG1.jpg` — default Muse view (shows partial session, usually after calibration starts)
- **EEG view 2:** `44_87_EEG2.jpg` — time-shifted view (shows **calibration window 0–40s**)

### Step 2: Extract Badge & Dwell from Trace Screenshot

Open `44_87.jpg` (the trace image, not the EEG charts):

1. **Badge percentage** — Look for a large number (e.g., "87%") or read from filename
2. **Dwell breakdown** — Find the "Mind Session" summary box (usually top-left):
   - `active_s`: Active time in seconds
   - `neutral_s`: Neutral time in seconds
   - `calm_s`: Calm time in seconds
   - Total session length = sum of the three

Example from session 44:
```
badge_pct = 87
dwell_active_s = 0
dwell_neutral_s = 17
dwell_calm_s = 121
Total = 0 + 17 + 121 = 138 seconds
```

### Step 3: Extract EEG Bands from EEG1 + EEG2 Screenshots

#### Understanding the Layout

Each EEG screenshot shows:
- **Y-axis (left):** Power in dB, with **gridlines labeled** at specific values (e.g., -5, 0, 5, 10, 15 dB)
- **X-axis (bottom):** Time in seconds from session start (e.g., 0:00, 1:00, 2:00, etc.)
- **Colored curves:** One per frequency band
  - **Delta:** Teal-green
  - **Theta:** Cyan (light blue) — *tricky: very close to delta in color*
  - **Alpha:** Blue
  - **Beta:** Orange or red

#### Calibration Window (EEG2)

- EEG2 shows **t=0:00 to ~45s** (the full calibration phase)
- Sample **densely** here: pick anchor points every 5–10 seconds, especially at peaks/troughs
- This is where the baseline is established; relative shape matters

#### Rest of Session (EEG1)

- EEG1 typically shows **t=40s to end**
- Sample **sparser**: every 15–20 seconds unless there are obvious inflection points
- Use the overlap between EEG1's left edge and EEG2's right edge to sanity-check alignment

---

## Data Extraction: Band by Band

### For Delta (Teal-Green Line)

1. **Identify the delta curve** — it's the lower, teal-green colored line
2. **Read gridline values** — note which dB values the gridlines represent (usually labeled on the y-axis)
3. **Pick anchor points** at:
   - **t=0s** (start of calibration in EEG2)
   - Every **5–10s in calibration window** (0–40s)
   - **Peaks** and **troughs** wherever they occur
   - **Gridline crossings** (where the curve crosses a horizontal gridline)
   - Every **15–20s in the rest of session** (after 40s, from EEG1)
   - **End of session**

4. **Read value at each anchor point** — estimate the dB value by comparing curve position to gridlines
   - If a gridline is at 10 dB and your curve is halfway between that and the next gridline at 5 dB, read ~7.5 dB
   - Precision: **±1 dB is acceptable** (this is approximate by design)

5. **Record as tuple:** `(time_seconds, value_dB)`

**Example (session 44 delta):**
```python
s44_delta = [
    (0, 10),      # start of calibration
    (5, 8),       # early calibration
    (10, 9),      # peak around 10s
    (15, 5),      # drop
    (20, 4),      # steady low
    (30, 2),      # baseline settling
    (40, 3),      # end calibration
    (50, 2),      # post-calibration
    (60, 1),
    ...
    (135, 2)      # end of session
]
```

### For Theta (Cyan Line)

- Same process as delta
- Cyan is **very close in hue to delta** (teal) — trace the line carefully to avoid confusion
- Theta is usually slightly **higher in amplitude** than delta in quiet sessions

### For Alpha (Blue Line)

- Usually the **most stable**, flat trace (especially if the session was calm)
- Sample a bit less densely than delta/theta
- Often shows values in the 8–12 dB range and doesn't change much

### For Beta (Orange/Red Line)

- Often lower amplitude than alpha/theta
- Usually noisier (more high-frequency jitter)
- Sample every 15–20s; denser only at obvious peaks/troughs

---

## Calm Trace (from Trace Screenshot)

Open `44_87.jpg` (the trace image, not the EEG charts):

1. **Identify the calm trace** — it's a single line showing the displayed "Calm" score
2. **Understand the scale:**
   - **Negative values (roughly -2 to 0):** Calm zone
   - **Zero:** Neutral centerline
   - **Positive values (roughly 0 to +2):** Active zone
   - *No labels on the trace axis* — this is an **arbitrary relative scale**, not dB

3. **Pick anchor points:**
   - **Start:** First visible point (usually ~40–50s, after calibration phase)
   - **Peaks and troughs:** Every obvious inflection
   - **Roughly every 15s** if the trace is stable/flat
   - **Every 5–10s** if it's noisy/moving
   - **End:** Last visible point

4. **Read value by visual position:**
   - Estimate vertical position as a fraction of the trace's range
   - Use the centerline (zero) as reference
   - Negative = calm, Positive = active; magnitude ≈ how extreme

**Example (session 44 calm):**
```python
s44_calm = [
    (45, -0.3),    # start, slightly calm
    (55, -1.0),    # getting calmer
    (65, -1.5),    # deep calm
    (75, -1.0),    # relax slightly
    (85, -0.5),
    ...
    (135, -1.5)    # end, deep calm
]
```

---

## Combining EEG1 + EEG2

**Do NOT try to mathematically stitch them.** Instead:

1. **Digitize EEG2 independently** (0–45s) using its own y-axis scale
2. **Digitize EEG1 independently** (40–175s) using its own y-axis scale
3. **Look at the overlap** (roughly t=40–45s) — check that delta/theta/alpha/beta from EEG2's tail roughly match EEG1's head
   - If they're wildly different (off by >5 dB), re-check your readings
   - If they're close, you've likely read both correctly
4. **Concatenate the point-lists** in time order (EEG2 points, then EEG1 points)

---

## Format for Python File

Fill in the template in `sessions_batch4_template.py` following this pattern:

```python
# Session 44

s44_delta = [(0, 10), (5, 8), (10, 9), ...]
s44_theta = [(0, 8), (5, 7), (10, 8), ...]
s44_alpha = [(0, 6), (5, 6), (10, 7), ...]
s44_beta = [(0, 2), (5, 2), (10, 3), ...]
s44_calm = [(45, -0.3), (55, -1.0), ...]
s44_badge = 87
s44_dwell = {'active_s': 0, 'neutral_s': 17, 'calm_s': 121}
s44_files = {'trace': '44_87.jpg', 'eeg1': '44_87_EEG1.jpg', 'eeg2': '44_87_EEG2.jpg'}

# ... repeat for sessions 45–50
```

---

## Sanity Checks

### Badge Formula Validation
```
badge_pct = floor(100 * calm_s / (active_s + neutral_s + calm_s))
```
Should match the badge from the trace screenshot exactly for all digitized sessions.

### EEG1/EEG2 Overlap Agreement
When digitizing sessions with two captures:
- Extract both independently with own axis calibration
- Check overlap window (t=40-45s approx)
- Curves should agree within ±1 dB (theta may be up to ±2 dB)
- If not, re-check axis calibration or anchor points

### Signal Ranges (Typical)
- **Delta/Theta:** 0–20 dB range typical
- **Alpha:** 5–15 dB range, quite stable
- **Beta:** 0–10 dB range
- **Calm:** -2 to +2 (arbitrary relative scale)

---

## Tools You Might Use

- **Screenshot viewer:** Any image viewer (Windows Photos, macOS Preview, etc.)
- **Ruler/Grid overlay:** Optional — helps align your eye with gridlines
- **Text editor:** To transcribe the Python data
- **Calculator:** To verify badge formula

---

**Estimated time per session:** 15–20 minutes once you get the hang of it.

Good luck! Once you have all sessions filled in `sessions_batch4_template.py`, integration is straightforward:
1. Update imports in `build_full_signal_file.py`
2. Add S() calls for each session
3. Run `python3 build_full_signal_file.py`
4. Output: `SystemID_Signals_2026-07-29.xlsx`
