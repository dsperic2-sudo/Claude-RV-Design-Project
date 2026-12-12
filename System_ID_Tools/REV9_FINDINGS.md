# Rev 9 Findings Log

Working notes accumulated while pushing the analysis in `Technical_Description_Rev8_1.docx`
forward using the new 25-session pixel-extracted dataset
(`output/SystemID_Signals_PixelExtracted_2026-08-02.xlsx`). Intended to feed a future Rev 9
technical description update — not itself a revision, just the evidence trail.

Per project convention, each finding is tagged:
- **Observed evidence** — directly measured from source screenshots/pixels
- **Verified calculation** — arithmetic/statistics on observed evidence, reproducible
- **Engineering inference** — a reasoned interpretation, not independently confirmed
- **Live hypothesis** — actively being tested, not yet decided either way
- **Ruled out** — tested and rejected

---

## Finding 1 — Beta-negative vs. elapsed-time centerline correction (Rev 8 §2.5.2(b)): still undecidable

**Status: live hypothesis, tested twice, remains genuinely undecidable with this dataset (not a null result from a weak test — a quantified confirmation of the ambiguity Rev 8 already flagged).**

Rev 8 §2.5.2 asks whether the per-session centerline-placement correction needed on top of the
confirmed e(t) ≈ δ_z+θ_z model (Rev 7) tracks (a) a negatively-weighted beta term, or (b) elapsed
session time (which may just be standing in for beta, since beta rises ~monotonically across most
sessions).

**Method 1 — plateau-snapshot regression** (`analysis_centerline_beta_vs_time.py`):
Per session, robust (median/MAD) calibration-window baseline for delta/theta/beta; z-score
post-calibration; find the longest flat plateau in `calm_relative(t)` (proxy for the "resting
centerline offset"); regress plateau level against e1_z=δ_z+θ_z (Rev 7 baseline), take the
residual, correlate residual against beta_z and against elapsed-time-at-plateau separately.

- n=13 of 25 sessions had a usable plateau (rest excluded: no sustained flat segment — a real
  limitation, oscillating/jagged sessions don't have a clean "resting level").
- Naive OLS looked like a win for elapsed time (R²=0.275 vs 0.113 for beta), but a handful of
  sessions have extreme leverage (|z| up to 14) that dominates OLS. Spearman (rank, robust to
  outliers) shows **neither** hypothesis reaches significance (residual vs. beta: ρ=-0.25,
  p=0.42; residual vs. time: ρ=-0.28, p=0.35).
- **Beta and elapsed time are themselves strongly rank-correlated across sessions: ρ=0.79,
  p=0.0015.** This is the core reason disambiguation fails — not enough decoupling in the sample.

**Method 2 — whole-session badge-prediction SSE** (`analysis_badge_prediction_sse.py`):
Mirrors the original document's own methodology (badge-prediction SSE reduction test). Uses
ALL 25 sessions (delta/theta/beta have near-complete t=0-180s coverage, unlike calm_relative's
documented front-sliver gap). Predicted Calm% = fraction of post-calibration time where
δ_z+θ_z-c·β_z(-k·τ) < 0, threshold fixed at zero (per §2.5.2's own finding that the composite's
zero-crossing IS the Calm/Neutral boundary). c and k each grid-searched to minimize SSE.

- **Side finding, not the main question:** Model 1 (no correction) saturates at exactly 100%
  predicted-calm for 17 of 25 sessions, including real badges as low as 32% (session 42_32) and
  50% (48_50, 56_50). Traced 42_32 directly: delta/theta is *still climbing*, not yet reversed,
  when the fixed-duration calibration window closes (t=50s) — the calibration baseline gets
  computed from an unsettled window. No single global c or k can fix this (a smooth shift can't
  reproduce genuine oscillation). This looks like a concrete, dataset-backed instance of the same
  failure mode §2.5.2 already describes qualitatively (its two documented cases of a poor
  calibration-window lock producing a stuck trace) — worth citing as corroborating evidence in a
  Rev 9 write-up of that section.
- Restricting to the 8 sessions where Model 1 isn't saturated (all high-badge, 69-100%, the only
  sessions informative for this comparison): Model 2 (beta, best c=0.20) gives 91.1% SSE
  reduction; Model 3 (time, best k=4.40) gives 92.3%. **Statistically indistinguishable — same
  conclusion as Method 1, via a completely independent operationalization.**

**Conclusion for Rev 9 write-up:** two independent tests, one using calm_relative plateaus (n=13)
and one using raw band power against badge_pct (n=25, n=8 informative subset), both find beta and
elapsed-time corrections equally effective and cannot be separated — because the two predictors
are themselves highly collinear in this sample (rank ρ=0.79). This should be reported as
confirmed-inconclusive, not resolved in favor of either (a) or (b). Resolving it further would
need sessions where beta and elapsed-time decouple (a data-collection gap, not an analysis one) —
e.g. sessions with an unusually early or late beta rise relative to session progress.

Scripts: `analysis_centerline_beta_vs_time.py`, `analysis_badge_prediction_sse.py`.

**UPDATE (two new calibration-capable sessions, 73_90 and 77_90):** both scripts generalized to
handle variable session length (previously hardcoded to 180s; these run 3 and 6.5 min) via a
per-session duration override instead of a single global constant. 77_90 (3 min, standard 4-band
EEG1, no EEG2) digitized cleanly and was included in both re-runs. 73_90 (6m39s, EEG1 only, added
later by the user) was automatically excluded from both — diagnosed directly: its Beta trace has
zero resolved data points before t=43.5s, i.e. no Beta coverage at all within its own ~41s
calibration window. This is a genuine per-capture data gap (that specific screenshot's tracker
doesn't resolve Beta early), not a pipeline bug — logged and excluded rather than worked around.

Results with 77_90 folded in: plateau-snapshot test now n=14 (residual-vs-beta R²=0.151,
residual-vs-time R²=0.209 — same ordering as the original n=13 result, not decisive either way);
whole-session SSE test now n=26 of 27 (Model 2 beta: 41.9% reduction, Model 3 time: 42.5%
reduction — both essentially unchanged from the original 25-session run). **Conclusion unchanged:**
beta and elapsed-time remain statistically tied. Two additional sessions weren't enough to break
the collinearity; per the original conclusion, that likely needs sessions where the two predictors
decouple, not just more sessions in general.

**UPDATE 2 (79_98 and 81_98, two more 5-min sessions with clean flat traces and full-coverage
EEG1):** both digitized and verified (calm trace + EEG band shape checked against source before
use). Duration overrides extended to cover these (300s each). Re-ran both tests:

- Plateau-snapshot test, now n=16: residual-vs-beta R²=0.177 vs residual-vs-time R²=0.151 — for
  the first time, beta edges ahead of time in this test. Rank-based (Spearman, robust to
  leverage): residual-vs-beta ρ=-0.34 (p=0.20) vs residual-vs-time ρ=-0.17 (p=0.53) — same
  direction, beta now more consistent, but p=0.20 is still not significant at n=16.
- Whole-session SSE test, now n=27 (81_98 alone came out badly under-predicted by Model 1 -
  M1 predicted 60.3% against an actual 98% badge, a large single-session miss worth flagging for
  its own sake, separate from the beta/time question): Model 2 (beta) 44.4% reduction vs. Model 3
  (time) 44.0% -- again beta nominally ahead, by an even smaller margin than the plateau test.
- Beta/time collinearity (Spearman) is still high at ρ=0.68 (p=0.004), down somewhat from 0.79
  at n=13 but not broken.

**Reading:** this is the first sign of beta separating from elapsed-time in either test, but the
margins (R² 0.177 vs 0.151; SSE reduction 44.4% vs 44.0%) are small relative to what a p=0.20
rank correlation implies about sampling noise at this N. **Do not read this as beta "winning"** --
read it as: the four newest sessions nudged the needle a little in beta's direction without
breaking the underlying collinearity, consistent with needing more decoupled sessions (per the
original conclusion) rather than just more sessions. Worth re-checking again if/when more
calibration-capable sessions are added, to see if the beta-favoring trend continues or was noise
from this particular small batch.

**UPDATE 3 (80_92, 82_93):** 80_92 (10 min, EEG2 only, no EEG1) confirmed excluded from both
centerline tests as expected -- its Beta/Delta/Theta traces don't resolve any data until t=56.5s,
well past its own ~37s calibration window (same missing-early-coverage pattern as 73_90's Beta
gap, not a new issue). This session never flattens at all across its full 10 minutes despite a
92% badge (72 birds, 2 recoveries) -- a strong, extended confirmation of the "high badge without
visual flattening" claim, though it contributes to neither centerline test nor Finding 5's plateau
count (no plateau exists to find). Digitizing it also surfaced a real bug: `calm_trace_tracker.py`
had its own separate, older copy of `find_x_ticks` that never received the row-persistence fix
applied to `pixel_color_tracker.py`'s version earlier -- this session's 2 recovery-star icons sat
at the tick row and produced a phantom extra tick (11 detected instead of 10), same failure mode
as before. Ported the identical fix; regression-tested clean against 45_97, 24_85, 72_97.

82_93 (3m38s, full EEG1+EEG2) digitized cleanly and included in all three analyses. Centerline
tests now n=17 (plateau) / n=28 of 29 (SSE) -- beta stays marginally ahead of time in both
(plateau: R²=0.168 vs 0.146; SSE: 44.4% vs 44.0%), same small-margin pattern as Update 2, still
not decisive. Finding 5 now spans 44 sessions total; multi-plateau count unchanged at 12 (82_93 is
a single clean plateau, as expected from its description); cross-session distribution now n=55
plateaus (std=0.274, unchanged conclusion).

---

## Finding 2 — Calibration-window-length refinement (Rev 8 §2.5)

**Status: verified calculation (window length), inconclusive (independent cross-check).**

Rev 8 §2.5 estimates the calibration window as "~37-42s, clustering near 41 seconds," based on
"sessions with legible dwell-time data" (an unspecified, presumably small subset of the earlier
manually-digitized set).

**Verified calculation, all 25 sessions** (`analysis_calibration_window_length.py`):
`cal_end = 180 - (dwell_active_s + dwell_neutral_s + dwell_calm_s)` — direct arithmetic on the
app's own reported dwell breakdown, no new measurement needed.

- **mean=45.5s, median=46.0s, std=2.7s, range=38.0-50.0s across all 25 sessions.**
- This is a real refinement: tighter (std=2.7s vs. the qualitative "~37-42s" spread) AND centered
  noticeably higher than the prior ~41s estimate. Worth updating §2.5's stated figure to "~46s
  (38-50s range, n=25)" in a Rev 9 draft, sourced to this dataset.

**Attempted independent cross-check (inconclusive, do not cite as confirming or refuting §2.5's
crossover-coincidence claim):** tried to locate, per session, the time delta+theta power reaches
a local max and reverses (the mechanism §2.5 explicitly claims coincides with calibration's end),
purely from the digitized band-power series, to see if it lines up with the dwell-arithmetic
cal_end independent of it.

- A global-max search mostly finds an early (~8-10s) sharp spike instead — a fast contact-settling
  transient visible in nearly every session's delta/theta trace (also noted repeatedly during
  pixel extraction), not the later calibration-relevant feature.
- Direct inspection of two sessions (38_94, 58_81) shows a genuine double-peak structure: early
  settling spike, decline, then a second, broader rise-and-reversal later. For 38_94 that second
  peak sits at t=42s, matching its dwell-derived cal_end (42.0s) almost exactly — encouraging in
  isolation.
- But no simple heuristic tried generalizes across all 25: an unbounded "last local maximum"
  search picks up ordinary late-session noise (no prominence filtering); restricting the search
  window to [20s, 75s] produces a weak, slightly NEGATIVE correlation with cal_end_dwell (r=-0.41)
  across the full set, and several sessions just pin at the window's lower edge (real peak
  apparently earlier than 20s for those).
- **Conclusion: the calibration-window LENGTH estimate above is solid; the independent
  delta/theta-reversal cross-check is inconclusive with the peak-finding heuristics tried so far.**
  A better approach would need either genuine peak-prominence detection (minimum height/duration
  requirements, not just argmax) or manual visual annotation of the reversal point per session,
  neither attempted here. Do not treat this as evidence against §2.5's claimed mechanism --
  it's a tooling limitation, not a finding.

Script: `analysis_calibration_window_length.py`.

---

## Finding 3 — Badge formula re-verification (Rev 8 §2.11): confirmed, independent sample

**Status: verified calculation, confirmed.**

§2.11 claims `Badge % = floor(100 x Calm / (Active+Neutral+Calm))`, "verified against all sessions
with legible constituent data, with zero discrepancies, including confirmation that the function
is floor rather than round" — on the earlier (smaller, manually-digitized) sample.

Re-ran the identical check against all 25 sessions in the new dataset, using each session's own
reported `badge_pct` and `dwell_active_s/dwell_neutral_s/dwell_calm_s` (both directly read off the
badge screenshot, not derived from pixel-tracked traces — pure arithmetic, no new measurement
needed): **25/25 match `floor()` exactly.** 6 of the 25 (39_87, 43_59, 51_83, 52_69, 53_64, 55_71)
have a fractional `100*Calm/(A+N+C)` that specifically discriminates floor from round -- round()
would have given the wrong badge for all six -- so this isn't just consistency-by-coincidence, it
positively confirms floor over round on an independent sample.

No script needed beyond a one-off check; formula and full per-session table are in this repo's
conversation log if reproduction is wanted later.

---

## Finding 4 — Does calibration (130) set centerline placement (132)? (Rev 8 §2.5.2, first clause)

**Status: engineering inference, moderate support, not confirmed.**

This re-frames Finding 1's Model 1 baseline test (`plateau_level ~ e1_z`, where e1_z is built
entirely from calibration-window robust statistics) as a direct answer to §2.5.2's FIRST claim --
before getting to the beta-vs-time correction question, does the calibration-derived baseline
explain the resting centerline offset AT ALL?

Reusing Finding 1's n=13 plateau regression: r=-0.595, R²=0.354 (Pearson); rank-based Spearman
was weaker (rho=-0.33, p=0.27, not significant at n=13). Reusing Finding 1's whole-session n=25
test: Model 1 (pure calibration-based delta_z+theta_z, threshold=0) correctly predicts direction
for most sessions but saturates at exactly 100% for 17/25, including sessions with real badges as
low as 32%.

**Reading:** calibration-window statistics clearly carry SOME of the signal that determines
centerline placement -- a purely uninformed / calibration-blind model would show no relationship
at all, and Model 1 is far from that. But R²=0.354 (and a non-significant rank correlation at
n=13) means a large share of the variance in where a session's resting level actually lands is
NOT explained by calibration-window delta/theta statistics alone, and the widespread saturation
in the n=25 test shows the calibration-based estimate is frequently badly wrong in absolute terms
for lower-badge sessions specifically. This is consistent with -- not proof of -- section 2.5.2's
own claim that calibration "sets the placement of the centerline... in addition to" the z-scoring
baseline: there being unexplained variance is exactly what motivates looking for a session-specific
correction term in the first place (Finding 1). Should be reported in a Rev 9 draft as supporting
but incomplete evidence, not as confirmation.

No new script -- synthesizes Finding 1's existing regression output under a different question.

---

## Finding 5 — State-machine vs. static-deadband: flat plateaus at many different absolute levels (Rev 8 §2.9.1)

**Status: engineering inference, real support, cross-session evidence solid / within-session evidence suggestive (n=1 clean example).**

§2.9.1 explicitly predicts flat plateaus should occur "at many different absolute levels of y(t)
... rather than clustering at one or a few fixed values" -- offered as the key observation a
static, absolute-reference deadband model cannot explain, but a displacement-from-last-capture
model can.

**Cross-session test** (`analysis_multiple_plateaus.py`, reusing Finding 1's plateau data,
n=13 sessions with a clean dominant plateau): resting levels range from **-0.823 to +0.500**
(std=0.33) -- spanning deep-Calm to Neutral territory, no clustering near a single fixed
reference. This is the specific signature the state-machine model predicts and a static deadband
(which would pull every session back toward the SAME fixed point after baseline normalization)
would not produce. Solid support.

**Within-session test** (same script, all sessions, all sufficiently-long plateaus not just the
longest): a stronger, more specific version of the same claim -- does the SAME session's tracker
release and re-capture at a genuinely different level? Only 2 of 25 sessions have multiple
distinct capture episodes long enough (>=15s) to compare at all; most 3-minute sessions are
probably just too short for multiple qualifying release/re-capture cycles -- a real limitation on
this specific test's statistical power, not a negative finding. Of the 2: session 41_97's two
plateaus differ by only 0.13 (within measurement noise). Session **52_69** shows a genuine
example: -0.04 around t=123s (16s duration) then -0.76 around t=157s (21s duration) -- a 0.71
spread, well beyond noise, a direct instance of release-then-recapture at a materially different
absolute level within one session. Suggestive, not statistically strong alone (n=1 clean case).

**Conclusion for Rev 9 draft:** the cross-session evidence is a solid, dataset-wide confirmation
of this specific prediction. The within-session evidence was real but thin at first pass (limited
by session length, not contradicted) -- see the update below, which resolves this limitation.

Script: `analysis_multiple_plateaus.py`.

**UPDATE (second SysID_DataSet batch, longer calm-only sessions, no EEG):** the user supplied 14
new sessions ranging 5-15 minutes (vs. the original batch's fixed 3 minutes), specifically to
test whether session length was the limiting factor for the within-session test. It was. Digitized
all 14 (`run_batch2_calm_traces.py`; tick spacing varies by duration -- 30s for 5-min sessions,
60s for 7-10 min, 120s for 15-min -- verified visually per-session since a wrong-but-evenly-spaced
tick guess passes the calibration's internal residual check silently, see script comments) and
re-ran the within-session test on all 39 sessions combined (`analysis_multiple_plateaus_v2.py`):

- Multi-plateau sessions: **12 of 39** (up from 2 of 25). Of the 14 new sessions alone, **10 of 14
  (71%)** show multiple distinct capture episodes, vs. 2 of 25 (8%) in the original 3-minute batch
  -- confirms session length, not the underlying phenomenon's rarity, was the limiting factor.
- Within-session level spreads: mean=0.36, median=0.28, range 0.009-0.926 (n=12 sessions).
  **5 of 12 clearly exceed 2x the plateau-detection tolerance** (i.e. unambiguously two different
  levels, not measurement noise pretending to be two plateaus).
- Some sessions now show THREE to FIVE distinct capture episodes within one recording (66_97: 5,
  72_97: 4, 74_80: 5) -- direct, repeated confirmation of release-then-recapture-at-a-different-
  level within a single session, the specific mechanism section 2.9.1 describes.
- One session (76_93) shows a spread of only 0.009 -- essentially the same level recaptured twice
  -- included for honesty; not every multi-episode session shows a different level, consistent
  with the model (recapture COULD land near the same spot by chance) but not proof either way on
  its own.
- Cross-session level distribution also strengthened: n=51 plateaus total (up from 13), still
  spanning a wide range (min=-0.896, max=+0.500, std=0.275) with no clustering.

**Revised conclusion: no longer a thin, single-example finding.** Both the cross-session and
within-session predictions of section 2.9.1 are now solidly supported by this dataset. This is
ready to cite in a Rev 9 draft as confirmed engineering inference, not just suggestive.

Scripts: `run_batch2_calm_traces.py` (digitization), `analysis_multiple_plateaus_v2.py` (combined
39-session analysis).

**UPDATE 2 (73_90, 77_90, 79_98, 81_98 added; 42 sessions total):** 73_90 (moved from the
calm-only batch to the full-EEG batch once its EEG1 was added) turned out to be a genuine
3-episode multi-plateau session in its own right: -0.61 (40s) -> -0.76 (97s) -> -0.90 (17s),
spread 0.28 -- another concrete example, independent of the 12 already logged. 77_90, 79_98, and
81_98 (the "iconic clean calibration" sessions) are each single, sustained-plateau sessions as
expected from their description, contributing to the cross-session level distribution (now n=54
plateaus total, min=-0.896, max=+0.500, std=0.276 -- unchanged conclusion, still no clustering)
but not to the within-session multi-episode count. Multi-plateau session count: still 12 (73_90
replacing itself, no net change in count, but the total pool grew to 42 sessions).

---

## Finding 6 — [not yet started]
