# Revision 10 State-Switching Sandbox Analysis

## Scope

This experiment deliberately isolates the Render FSM from the calibration and centerline problem.

The dataset was rebuilt around sessions that contain useful switching evidence:

- clear three-minute EEG switchers, including `42_32`;
- `73_90` and the 10-minute `80_92`, using borrowed robust calibration only because their own calibration EEG was incomplete;
- long trace-only 10-minute and 15-minute runs used to identify output-state morphology, dwell, release, recapture, and ramp behavior.

Trace-only sessions were not assigned invented EEG. They contribute only to state-machine output parameterization.

## Sandbox corpus

- selected sessions: **18**
- EEG-capable switching sessions: **9**
- long/trace-only switching sessions: **9**
- identified HOLD segments: **60**
- identified MOVE segments: **74**

The corpus includes the 15-minute traces `62_94` and `64_99`, multiple 10-minute traces, the approximately 12-minute `67_98`, and the clear above-line to below-line switching sequence in `42_32`.

## Observable state morphology

### HOLD

- median duration: **24.5 seconds**
- 75th-percentile duration: **71.1 seconds**
- median within-hold range: **0.010 Calm units**
- median absolute movement rate: **0.00066 Calm units/second**

### MOVE

- median duration: **17.5 seconds**
- median range: **0.411 Calm units**
- median absolute movement rate: **0.0331 Calm units/second**

The long-run traces strongly support asymmetric hysteresis: capture requires sustained local stability, while release is comparatively rapid once instability appears.

## Output-morphology FSM

A causal state recognizer was fitted only to the switching sandbox. It uses recent rendered-trace range and slope with explicit acquisition and release dwell.

Best exploratory parameterization:

- local observation window: **3.0 seconds**
- acquire when local range is at most **0.040**
- acquire when absolute local slope is at most **0.010 units/second**
- acquisition dwell: **3.0 seconds**
- release when local range reaches **0.120**
- release when absolute local slope reaches **0.008 units/second**
- release dwell: **0.5 second**
- minimum HOLD before release: **3.0 seconds**

Leave-one-session-out parameter re-selection across all 18 switching sessions:

- state IoU: **0.778**
- state F1: **0.855**
- release F1: **0.792**
- recapture F1: **0.558**

The held-out parameter selections were stable:

- median acquisition range: **0.015**
- median release range: **0.080**
- median acquisition dwell: **2.0 seconds**
- median release dwell: **0.5 second**

This is the strongest finding of the sandbox analysis. The observable renderer is well represented by a narrow stability gate, a wider release gate, slow qualification into capture, and fast release.

## EEG-triggered switching model

The EEG subset used causal calibration-normalized band levels, derivatives, rolling means, rolling variability, slopes, and explicit hysteresis.

`73_90` and `80_92` used a frozen borrowed robust baseline. All other EEG sessions used their own calibration.

Best exploratory state parameters:

- HOLD probability required for acquisition: **0.45**
- HOLD probability at or below **0.25** permits release
- acquisition dwell: **1.5 seconds**
- release dwell: **0.5 second**
- minimum HOLD duration: **10 seconds**
- minimum MOVE duration: **1 second**

Leave-one-session-out results:

- state IoU: **0.349**
- state F1: **0.477**
- release micro F1: **0.140**
- recapture micro F1: **0.091**

The EEG-trigger model is much weaker than the output-morphology FSM. This gap is itself informative: switching is clearly visible in the rendered trace, but the four combined band-power traces do not fully reveal the application’s release and recapture trigger.

## Revision 10 state-machine implication

The state-switching sandbox supports a four-stage renderer:

```text
TRACKING / MOVE
    ↓ narrow stability evidence
ACQUIRING
    ↓ approximately 2–3 seconds qualified dwell
CAPTURED / HOLD
    ↓ minimum persistence plus larger instability evidence
RELEASING
    ↓ approximately 0.5-second qualification
TRACKING / MOVE
```

Important consequences:

1. First acquisition and recapture should not use identical logic.
2. A separate `RELEASING` state is justified.
3. Acquisition is slower and stricter than release.
4. The release boundary is several times wider than the acquisition boundary.
5. Long trace-only sessions are valid for renderer parameter identification even though they cannot identify the EEG trigger.
6. `42_32` is useful state-switching evidence despite being an abort-class calibration outcome.

## What was and was not “fudged”

- `73_90` and `80_92`: real post-calibration EEG, frozen borrowed robust calibration baseline.
- Trace-only long sessions: no synthetic EEG was created; only the observable state-machine morphology was fitted.
- Absolute zone placement and badge prediction were intentionally excluded.
- The analysis was not optimized to make every session look successful; it was optimized to identify HOLD, MOVE, release, and recapture behavior.

## Remaining limitation

The renderer-side hysteresis is now much better constrained than it was in Revision 9.

The incomplete piece remains the upstream trigger:

`EEG / hidden estimator → release and recapture hazard`

The low EEG-trigger event F1 suggests missing variables, potentially:

- per-channel or left/right asymmetry;
- gamma;
- signal-quality or artifact-gate state;
- raw spectral structure;
- or a proprietary internal state not represented in the extracted combined bands.

## Recommended integration into Revision 10

Use the morphology-derived values as priors for the explicit renderer:

- acquisition dwell around 2–3 seconds;
- minimum HOLD persistence;
- separate fast `RELEASING` state;
- release qualification around 0.5 second;
- acquisition boundary much narrower than release boundary.

Then fit only the EEG-derived hazard that drives these transitions. Do not let the mixed full corpus repeatedly redefine the renderer parameters; the switching sandbox is now the more appropriate source for those values.
