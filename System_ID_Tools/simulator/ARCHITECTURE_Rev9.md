# System_ID_Tools: Architecture (Rev 9)

## Status and relationship to the old ARCHITECTURE.md

The original `ARCHITECTURE.md` (July 30 batch) describes several scripts —
`calibrate_params.py`, `sweep_slow_rate.py`, `test_beta_hypothesis.py`,
`run_analysis.py` — as if they were built. **They are not in this repo.**
Checked directly against the filesystem (2026-08-03): they don't exist
anywhere, and `IMPLEMENTATION_CHECKLIST.md` — a snapshot from the same era —
never lists them as completed either, only planned. Whether they were
written in a lost chat session or only ever described, there is no way to
tell from this repo, and no output artifact (results file, plot, parameter
table) exists anywhere to suggest they were ever run.

This document exists to not repeat that mistake. Every claim below about
"this exists" or "this works" was checked against the actual filesystem or
run directly, on 2026-08-03. Treat this file as the current source of truth
for what the Rev 9 simulation codebase actually is; treat the old
`ARCHITECTURE.md` as a historical record of the extraction/digitization
side (which it describes accurately) plus an aspirational, never-completed
plan for the simulation side.

---

## 1. What this codebase is for

Two separate things live under `System_ID_Tools/`, and this document is
about the second one:

1. **Extraction** — turning app screenshots into digitized signal data.
   Covered by the old `ARCHITECTURE.md` and `README.md`; unchanged here.
2. **Simulation** — running a forward model of the (reverse-engineered)
   Muse algorithm against real digitized EEG band power to see whether it
   reproduces the real observed calm trace and badge. This is the "reverse
   simulator" idea: EEG bands in, calm(t) and badge% out, compared against
   what actually happened.

As of this writing, (2) exists as a runnable model plus a diagnostic check,
**not** as a fitted or validated simulator. See §7 for exactly what's
missing and why that distinction matters.

Everything in (2) lives in its own folder, separate from the extraction
tooling/scripts/debug images that otherwise fill `System_ID_Tools/`:

```
System_ID_Tools/
├── output/
│   └── SystemID_Signals_PixelExtracted_2026-08-12.xlsx   <- master dataset (§3), NOT simulator-owned
├── simulator/                          <- everything in this document lives here
│   ├── ARCHITECTURE_Rev9.md            <- this file
│   ├── run_simulation.py               <- the "main" driver, one session at a time (§5.2)
│   ├── fit_params.py                   <- narrow grid search (§7, experiment 1)
│   ├── random_search.py                <- wide random search + plateau-count loss (§7, experiment 2)
│   ├── oracle_centerline_test.py       <- per-session ZoneParams oracle test (§7, experiment 3)
│   ├── regress_centerline.py           <- calibration-stats regression + LOOCV (§7, experiment 4)
│   ├── check_rev9_state_machine.py     <- 6-session untuned-defaults diagnostic (§4)
│   ├── core/
│   │   ├── muse_state_machine_REV9.py  <- the forward model itself
│   │   └── session_loader.py           <- shared xlsx -> SessionSample loader
│   └── results/
│       └── *.json                        <- saved output of each fit_params.py / random_search.py run
└── (extraction tooling, digitization scripts, debug PNGs -- unrelated, unchanged)
```

The master xlsx deliberately stays in `System_ID_Tools/output/`, not inside
`simulator/` — it's a general SysID artifact (also used by the Finding 1-5
analysis scripts, §5 of `Technical_Description_Rev9_1.docx`), not something
the simulator owns. `simulator/results/` holds only what `fit_params.py`
itself produces.

---

## 2. Code inventory (verified against disk, 2026-08-03)

| File | Status | What it is |
|---|---|---|
| `simulator/core/muse_state_machine_REV9.py` | **Exists, runs** | The forward model: Calibrator, EMA, RenderTracker (3-mode bounded-rate capture, §2.9.1), RewardQualifier, zone classifier, `run_session()`, `score_session()`. New in this revision; see its own docstring for exactly what changed from the Rev 7/8 version and why. |
| `simulator/core/session_loader.py` | **Exists, runs** | Shared xlsx-to-`SessionSample` loader, factored out so `run_simulation.py`, `fit_params.py`, and `check_rev9_state_machine.py` don't each keep their own copy. |
| `simulator/run_simulation.py` | **Exists, runs** | The "main" entry point for one session: real EEG bands in, `calm_predicted(t)` + predicted badge out, compared against that session's real ground truth. See §5. |
| `simulator/fit_params.py` | **Exists, runs** | Grid search + held-out train/test split over `RenderTrackerParams`/`ZoneParams`. The actual replacement for the never-built `calibrate_params.py`. See §5 for its structure and its first real result (experiment 1 of 4, §7). |
| `simulator/random_search.py` | **Exists, runs** | Wider random search (13 parameters) plus a Finding-5-style plateau/episode-count loss term. Experiment 2 of 4, §7. |
| `simulator/oracle_centerline_test.py` | **Exists, runs** | Per-session `ZoneParams` oracle test — isolates how much of the badge error is attributable to classification-boundary placement specifically. Experiment 3 of 4, §7; this is the one that found something. |
| `simulator/regress_centerline.py` | **Exists, runs** | Regresses the oracle-fitted thresholds against each session's own calibration-window Baseline stats, validated with leave-one-out CV. Experiment 4 of 4, §7; the regression failed under honest validation, narrowing what's still unknown. |
| `simulator/check_rev9_state_machine.py` | **Exists, runs** | 6-session diagnostic check with untuned defaults (§4). Predates `run_simulation.py`/`session_loader.py`; still has its own inline loader copy rather than importing the shared one — worth reconciling later, not done in this revision. |
| `System_ID_Tools/core/muse_state_machine.py` (Rev 7/8, no `_REV9` suffix, **outside** `simulator/`) | Exists, stale | The version this one supersedes. Left untouched. Two more byte-identical or near-identical copies of this also exist at `System_ID_Tools/muse_state_machine.py` and the project root's `muse_state_machine.py` — these are dead duplication, not different versions; worth deleting at some point but not touched by this revision. |
| `simulator/results/*.json` | **Exists after running `fit_params.py` / `random_search.py`** | Each run's train/test split, best parameters found, and train/test loss — saved so results don't get lost the way the original calibration attempt apparently did (§1). |

---

## 3. The input dataset: `SystemID_Signals_PixelExtracted_2026-08-12.xlsx`

Location: `System_ID_Tools/output/SystemID_Signals_PixelExtracted_2026-08-12.xlsx`
(renamed from the `2026-08-02` build; same content, dated for today).

### Schema (one sheet per session, plus a `README` sheet)

```
legacy_sid, source_trace, source_eeg1, source_eeg2, t_s,
delta_dB, theta_dB, alpha_dB, beta_dB, calm_relative,
badge_pct, has_calibration_phase, dwell_active_s, dwell_neutral_s, dwell_calm_s
```

- `t_s` — time in seconds, 0.5s grid.
- `delta_dB`/`theta_dB`/`alpha_dB`/`beta_dB` — pixel-extracted band power.
  This is the simulator's **input**.
- `calm_relative` — pixel-extracted displayed calm trace (sign convention:
  negative = calm, 0 = Neutral/Calm boundary, +1 = Active/Neutral boundary).
  This is the simulator's **ground truth to compare against**, not an input.
- `badge_pct`, `dwell_*_s` — read directly from the app's own summary
  overlay, not derived from the curve. `badge_pct` is the other ground
  truth to compare against (via `score_session()`'s `badge_pct` output).
- `beta_estimated` / `delta_estimated` — present only on sheets `39_87` and
  `58_81` respectively. `TRUE` marks rows where that band is a
  source-anchored linear-estimate patch, not a directly extracted value.
  Both sessions are otherwise usable; just don't treat those specific
  segments as ground truth if you're debugging a fit residual there.

### The three tiers, and what each is actually good for in simulation

The xlsx's own README sheet documents these tiers for extraction purposes;
this section re-frames them for *simulation* purposes, which is a stricter
requirement than "has some data" — the simulator specifically needs a real
calibration window (to lock a `Baseline`) plus continuous band power
afterward (to drive `RenderTracker`).

**Tier 1 — 25 sessions, full EEG1+EEG2, all 3 minutes.**
`24_85, 34_100, 37_90, 38_94, 39_87, 41_97, 42_32, 43_59, 44_87, 45_97,
46_80, 47_90, 48_50, 49_94, 50_94, 51_83, 52_69, 53_64, 54_74, 55_71,
56_50, 57_97, 58_81, 59_90, 60_77`
Every one of these starts at `t_s=0.5` and runs continuously to `t_s=179.5`
or `180.0` with band-power gaps only where the extraction pipeline itself
has known, documented limits (see `beta_estimated`/`delta_estimated`
above). **This is the primary fitting corpus.**

**Tier 2 — 6 later sessions, EEG coverage varies per session.** Checked
individually (not just "has EEG" — where the data actually starts/stops):

| session | band data starts | band data ends | usable for calibration? | notes |
|---|---|---|---|---|
| `82_93` | t=0.5 | t=180.0 | **Yes — full, tier-1 quality** | 0 nulls in all 4 bands; treat as a 26th tier-1 session. |
| `81_98` | t=0.5 (beta from t=6) | t=242.0 | **Yes**, essentially complete | Small early beta gap only; real calibration window intact. |
| `77_90` | t=0.5 | t=134.0 | **Yes, but truncated** | Real calibration window intact, but EEG1 coverage stops at 134s — real badge reflects a longer session than we have data for, so badge comparison isn't apples-to-apples past that point. |
| `79_98` | t=14.0 | t=243.0 | Partial | Missing first 14s of calibration; usable with a caveat, not ideal. |
| `73_90` | t=32.5 | t=389.0 | **No** | Missing the first 32.5s entirely, and beta specifically missing through t=43 — a real gap inside its own calibration window. Not usable for baseline-fitting; usable as a long post-calibration structural test (see below). |
| `80_92` | t=56.5 | t=599.5 | **No** | Rows don't exist before t=56.5 at all — there is no calibration-window band-power data for this session, full stop. |

**Tier 3 — 13 sessions, calm trace only, no EEG at all.**
`61_100, 62_94, 63_95, 64_99, 65_100, 66_97, 67_98, 69_98, 70_94, 71_83,
72_97, 74_80, 76_93`
These cannot feed the simulator's input under any circumstance — there is
no band power to read. Their only use is as independent, long-duration
ground truth for the calm trace *shape* (this is exactly the dataset
Finding 5 was built from). They can validate whether a fitted simulator's
*aggregate statistics* (plateau count distribution, level spread) are in
the right ballpark, but never on a session-by-session, input-matched basis.

### Recommended session sets

- **Full closed-loop fitting corpus (26 sessions):** all of Tier 1, plus
  `82_93`. Real calibration window, full session duration, both ground
  truths (`calm_relative` and `badge_pct`) present and reliable.
- **Calibration-plus-early-tracking-only (2-3 sessions):** `77_90`,
  `81_98`, optionally `79_98` with its 14s caveat. Useful for testing the
  `Calibrator`/`composite_index` stage specifically, or for early-dynamics
  checks, but don't use these for full-session badge validation.
- **Post-calibration-only, long-duration structural tests (2 sessions):**
  `73_90` (from t=43 onward, once beta is available) and `80_92` (from
  t=56.5 onward, its only available range). Neither can validate the
  `Calibrator`, but both give several minutes of continuous real band
  power to drive `RenderTracker`+`RewardQualifier` — exactly the kind of
  long real input `check_rev9_state_machine.py` doesn't currently have
  (its 6-session check is all ~3-minute tier-1 data). Feed these with a
  **borrowed** baseline (e.g., the median baseline fitted across the Tier-1
  corpus) rather than a real one, and label any result accordingly — it is
  testing "does the tracker structurally recapture multiple times on long
  real input," not "does this session's badge come out right."
- **Tier 3 (13 sessions):** aggregate-only sanity check, per above. Not
  part of the fitting or per-session validation loop.

---

## 4. How to run what exists today

```python
import sys; sys.path.insert(0, "System_ID_Tools/simulator/core")
import muse_state_machine_REV9 as msm

samples = [msm.SessionSample(t=t, delta=d, theta=th, alpha=a, beta=b)
           for t, d, th, a, b in your_rows]  # from the xlsx, dt=0.5

ticks = msm.run_session(samples, dt=0.5)          # default params (untuned)
score = msm.score_session(ticks, dt=0.5)          # -> dwell_*_s, badge_pct

print(score.badge_pct)  # compare against the session's real badge_pct
```

`check_rev9_state_machine.py` does exactly this over 6 tier-1 sessions and
prints a comparison table. Run it directly:

```bash
cd System_ID_Tools/simulator
python3 check_rev9_state_machine.py
```

Its most recent run (2026-08-03, untuned defaults) found two concrete,
specific problems worth fixing before any real fitting attempt — not just
"badge doesn't match":

1. **RELEASE almost never fires.** 4 of 6 sessions capture once near the
   start and hold in bounded-rate `CAPTURED` mode for the rest of the
   session, never releasing and re-capturing. This directly contradicts
   Finding 5 (12 of 44 real sessions show 2-5 distinct capture episodes).
   `RenderTrackerParams.r_out` / `release_var_thresh` / `release_vel_thresh`
   are almost certainly too loose relative to how much real digitized band
   power actually moves.
2. **Zone thresholds are the wrong scale.** `ZoneParams` (0.5 / 2.0) assumes
   roughly unit z-score range, but real `e(t) = delta_z + theta_z` computed
   from actual digitized bands swings much wider (observed range for one
   session: -22 to -4). Several sessions saturate at simulated badge 100
   regardless of real outcome as a direct result.

Any fitting work (§7) should expect to widen the release thresholds and
rescale (or make session-relative) the zone thresholds before badge
predictions will be meaningful at all.

---

## 5. Code architecture: the main driver and the parameter-fitting loop

This section walks through the actual call structure — a `main.py`-style
tour, using the real files, not illustrative pseudocode. Everything below
was run on 2026-08-03; output shown is real.

### 5.1 Data flow, end to end

```
SystemID_Signals_PixelExtracted_2026-08-12.xlsx  (one sheet per session)
              |
              v
   simulator/core/session_loader.py :: load_sessions(xlsx_path, [session_ids])
              |   forward-fills small band-power gaps; leaves calm_relative
              |   gaps alone (real ground-truth limitation, not papered over)
              v
   LoadedSession(sid, samples=[SessionSample(t, delta, theta, alpha, beta), ...],
                 calm_real=[...], t=[...], badge_real=int)
              |
              v
   run_simulation.py :: simulate_session(loaded, render_params, zone_params, ...)
              |   calls simulator/core/muse_state_machine_REV9.py :: run_session(samples, ...)
              |   -> List[SessionTick] (one per post-calibration timestep)
              |   calls :: score_session(ticks) -> SessionScore(dwell_*, badge_pct)
              v
   calm_predicted = {t: tick.tracked_level for tick in ticks}   <- THE predicted trace
   score.badge_pct                                              <- THE predicted badge
              |
              v
   run_simulation.py :: compare(loaded, calm_predicted, score)
              |   correlation(calm_predicted vs loaded.calm_real)
              |   badge_diff = score.badge_pct - loaded.badge_real
              v
        (corr, badge_diff)   <- what gets scored, reported, or fed into a fitting loss
```

`run_simulation.py` is the "main" for a *single* session — it exists so the
whole chain can be understood and debugged one session at a time before
`fit_params.py` calls the same two functions hundreds of times over a
parameter grid.

### 5.2 The main driver, `run_simulation.py`

```python
def simulate_session(loaded, render_params=None, reward_params=None,
                      zone_params=None, composite_params=None,
                      calib_duration_s=46.0, dt=0.5):
    """The single call that turns real EEG bands into calm_predicted(t) + a predicted badge."""
    ticks = msm.run_session(
        loaded.samples, dt=dt, calib_duration_s=calib_duration_s,
        render_params=render_params or msm.RenderTrackerParams(),
        reward_params=reward_params or msm.RewardParams(),
        zone_params=zone_params or msm.ZoneParams(),
        composite_params=composite_params or msm.CompositeIndexParams(),
    )
    score = msm.score_session(ticks, dt=dt)
    calm_predicted = {round(tick.t, 2): tick.tracked_level for tick in ticks}
    return calm_predicted, score


def compare(loaded, calm_predicted, score):
    """Trace correlation + badge error against the session's real ground truth."""
    pred_at_t = [calm_predicted.get(round(tt, 2)) for tt in loaded.t]
    corr = _correlation(pred_at_t, loaded.calm_real)
    badge_diff = score.badge_pct - loaded.badge_real
    return corr, badge_diff
```

Run directly against one real session:

```bash
$ python3 run_simulation.py 45_97
session 45_97  (default, untuned parameters)
  real badge  = 97
  pred badge  = 100  (diff +3)
  trace correlation (predicted vs real calm_relative) = +0.106

$ python3 run_simulation.py 52_69
session 52_69  (default, untuned parameters)
  real badge  = 69
  pred badge  = 100  (diff +31)
  trace correlation (predicted vs real calm_relative) = -0.567
```

This is the same untuned-defaults behavior `check_rev9_state_machine.py`
already surfaced (§4) — `run_simulation.py` is that same check, refactored
into a reusable two-function shape so a fitting loop can call it in
isolation, one session at a time, without re-implementing anything.

### 5.3 The parameter-fitting loop, `fit_params.py`

```python
GOLD_SESSIONS = [ ... 26 sessions, Tier 1 + 82_93, per SS3 ... ]

def train_test_split(sessions, test_frac=0.3, seed=0):
    rng = random.Random(seed)
    shuffled = sessions[:]; rng.shuffle(shuffled)
    n_test = max(1, round(len(sessions) * test_frac))
    return shuffled[n_test:], shuffled[:n_test]     # (train, test) -- disjoint


def session_loss(loaded, render_params, zone_params):
    calm_predicted, score = simulate_session(loaded, render_params=render_params, zone_params=zone_params)
    corr, badge_diff = compare(loaded, calm_predicted, score)
    badge_term = min(abs(badge_diff) / 100.0, 1.0)
    trace_term = (1.0 - corr) / 2.0 if corr is not None else 1.0
    return 0.5 * badge_term + 0.5 * trace_term       # combined loss -- badge alone isn't enough (SS4)


def search(train_loaded):
    for r_out, rel_var, nthr, athr in itertools.product(r_out_grid, release_var_grid,
                                                          neutral_thresh_grid, active_thresh_grid):
        ...
        loss = mean_loss(train_loaded, render_params, zone_params)   # averaged over ALL train sessions
        # keep the (params, loss) with the lowest training loss


def main():
    train_ids, test_ids = train_test_split(GOLD_SESSIONS)      # test never touched during search
    best_params = search(load_sessions(XLSX_PATH, train_ids))
    test_loss = mean_loss(load_sessions(XLSX_PATH, test_ids), *best_params)  # the honest number
    ... save train_ids, test_ids, best_params, train_loss, test_loss to simulator/results/fit_results_*.json
```

The loop structure is: **for each candidate parameter set, run every
training session through `simulate_session()`+`compare()`, average the
per-session loss, keep the lowest.** Then — critically — re-run that one
winning parameter set on the *held-out* test sessions, which never
influenced the search, and report that number as the real one. A "good"
training loss with no held-out check would be worthless; it would just mean
the parameters were tuned to that specific noise.

Real run, 2026-08-03:

```
$ python3 fit_params.py
gold corpus: 26 sessions -> 18 train / 8 held-out test
test sessions (never used in the search): ['50_94', '24_85', '59_90', '54_74', '42_32', '41_97', '43_59', '46_80']

grid points evaluated: 156
best train loss:        0.3381
held-out test loss:      0.3149
  (untuned-default test loss for comparison: 0.3143)
best render params: {..., 'r_out': 2.5, 'release_var_thresh': 1.0, ...}
best zone params:   {'neutral_thresh': 6.0, 'active_thresh': 8.0}

saved: System_ID_Tools/simulator/results/fit_results_20260803T191320Z.json
```

**Read this result honestly, not optimistically: it did not work yet.**
Held-out test loss (0.3149) came out essentially identical to the untuned
Rev.7/8 defaults (0.3143) — this narrow a search, over only 2 of the ~8
available render parameters plus the 2 zone thresholds, did not find
anything that generalizes better than doing nothing. That is a real,
useful negative result, not a bug: it means the fitting *harness* now
works end-to-end (loads real data, searches, holds out a real test set,
saves results instead of losing them) — but the *search itself* is not yet
wide or well-targeted enough to draw any conclusion about the model. See
§7 for what a wider attempt needs.

---

## 6. Open, unconfirmed model questions the simulator exists to test

These are carried over from `Technical_Description_Rev9_1.docx` and
`REV9_FINDINGS.md` — the simulator's real purpose is eventually helping
adjudicate them, not just reproducing badges:

- **§2.5.2(b): beta term vs. elapsed-time term.** `CompositeIndexParams`
  in `muse_state_machine_REV9.py` implements both as switchable,
  off-by-default coefficients specifically so they can be A/B'd once real
  fitting exists. Rev 9's static analysis found this genuinely undecided
  (the two predictors are collinear, rho=0.68-0.79) — a closed-loop
  simulation fit might separate them where the static test couldn't,
  *if* held-out sessions where beta and elapsed time diverge can be found
  in the fitting corpus. Worth checking for such sessions before assuming
  this will resolve anything new.
- **§2.5.2 first clause / element 132: does calibration set the zone
  centerline?** Deliberately **not** implemented as a per-session
  adjustment in `ZoneParams` (see that class's docstring) — Finding 4 found
  only moderate, non-confirming support (R^2 ~= 0.35). **Update, 2026-08-03:**
  `oracle_centerline_test.py` found that letting each of the 26 gold
  sessions pick its own `ZoneParams` (tracking dynamics left at global
  defaults) drops mean badge error from 23.7 to 2.8 points (5/26 to 21/26
  sessions within 5 points), and the fitted per-session thresholds span
  -16.77 to +19.64 — a strong, independent structural signal alongside
  Finding 4's own statistical one, and alongside direct visual observation
  across many sessions (flat-100 sessions sitting at visibly different
  distances from centerline; sessions crossing from above centerline to
  below it mid-session). **This is still not the same as knowing what
  determines each session's centerline** — the oracle test is an upper
  bound, not a predictor — but the balance of evidence has shifted enough
  that this is now the best-supported concrete next thing to chase, not
  just one hypothesis among several. See §7.

---

## 7. Status: four experiments, and what they actually showed

Four real runs exist now, in order, each changing what the next one
tested. Read in sequence, they tell a coherent story — not "we haven't
found the right parameters yet," but "the error was never mostly in the
parameters we were searching," and then, once that specific place was
found: "we can prove it's the dominant cause, but we can't yet predict it
from the data we have."

1. **`fit_params.py`, narrow grid (156 combos, 2 of ~8 `RenderTrackerParams`
   fields + 2 `ZoneParams` fields):** held-out test loss 0.3149 vs. 0.3143
   untuned-default — no real improvement.

2. **`random_search.py`, wide random search (3000 samples, 13 parameters
   across `RenderTrackerParams`/`RewardParams`/`ZoneParams`, plus a third
   loss term matching Finding 5's plateau/episode count per session):**
   held-out test loss 0.2706 vs. 0.2716 untuned-default — a 0.4% relative
   improvement, i.e. still no real improvement, despite dramatically more
   search. This is the result that mattered: it rules out "just search
   harder" as the fix, because a 3000-point, 13-dimensional search over
   *global* parameters found nothing a coin flip wouldn't have.

3. **`oracle_centerline_test.py`, per-session `ZoneParams` fit against each
   session's own real badge (tracking dynamics left at global defaults):**
   mean badge error dropped from 23.7 to 2.8 (5/26 to 21/26 sessions within
   5 points), by changing *only* the classification boundary, per session.
   Fitted thresholds ranged from -16.77 to +19.64 (§6). This is the
   experiment that explains why (1) and (2) failed: they were searching
   for one global classification boundary to fit 26 sessions that each
   apparently need a different one. No amount of search over a
   single shared threshold could have found that, because for most
   threshold placements there may not BE one that works for all sessions
   simultaneously.

**What this means for "is the model off":** not globally. The tracking
mechanism (`RenderTracker`'s bounded-rate capture/release, matching
§2.9.1) produces badge predictions within 5 points for 81% of sessions
*once given the right classification boundary* — using otherwise fully
untuned defaults. The specific, localized thing that's off is exactly
where §2.5.2/element 132 already said to look: centerline placement.

**What's still not explained:** the oracle test is an upper bound, not a
predictor — it doesn't say *how* to get each session's centerline from
calibration data alone (Finding 4 tried a specific formula and got only
R^2~=0.35; the oracle-fitted thresholds above are a cleaner, simulator-
derived target that a fresh regression attempt could test against
calibration-window statistics directly — not yet done). Seven sessions
(`43_59, 47_90, 48_50, 51_83, 53_64, 54_74, 56_50`) also didn't fully close
even at their best-fit threshold (5-7 points residual) — a smaller,
separate problem in the dynamics, not investigated yet.

**Update, 2026-08-03 -- 4th experiment, `regress_centerline.py`:** tried
exactly that. In-sample, the best single predictor (`theta_median` from the
Calibrator's own Baseline) correlated with the oracle-fitted `neutral_thresh`
at Spearman rho=-0.577 (R^2=0.265) — a real, moderate signal, and the sign
matched a sensible physical story (tighter calibration-window variance
should amplify later z-scores). Several other baseline stats
(`delta_median`, `delta_mad`, `theta_mad`) showed similar moderate
strength.

**Under leave-one-out cross-validation, it failed outright.** Refitting the
regression 26 times (holding out each session in turn, exactly the honesty
check this project has used throughout) and predicting that session's
threshold produced mean badge error of **28.8 — worse than the untuned
global default (23.7)**, with only 2/26 sessions within 5 points (vs. 5/26
for the default, 21/26 for the oracle ceiling). The moderate in-sample R^2
did not survive being asked to generalize; several held-out predictions
collapsed to extreme values (thresholds effectively forcing badge to 0 or
100).

This independently reconfirms Finding 4's original "moderate, not
confirming" verdict, via a completely different route (a concrete
simulator-derived oracle target instead of Finding 4's original abstract
formulation) — and sharpens it: not just "not significant," but "unstable
enough to actively hurt if used naively" at n=26 with a single linear
predictor. **The centerline-placement problem itself is not in doubt** (the
oracle result stands: it is the dominant, quantified source of badge
error). **What remains genuinely unsolved is deriving it from the
calibration data actually available** — six baseline numbers
(delta/theta/beta median+MAD) are not enough, at least not linearly, at
this sample size. Candidates not yet tried: multi-predictor regression
(thin at n=26), non-linear relationships, or a signal not captured by
calibration summary statistics at all -- e.g. something in the alpha
band's stabilization dynamics (the still-untested "alpha gates calibration
end" hypothesis in SS2.5) or the shape/trajectory of the calibration
window rather than just its median/MAD summary.
