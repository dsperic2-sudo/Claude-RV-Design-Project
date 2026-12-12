The reverse engineering project allows for the creation of equivalent "calm score" traces using entirely different EEG metrics because it has successfully decoupled the underlying physiological data from the discrete state machine that controls the visual output
.
The project's central discovery is that the Muse app does not simply display a filtered version of your brainwaves; it uses a Render/Tracking Finite-State Machine (FSM 1) that observes a smoothed input estimate (y(t))
. This FSM "locks on" or enters a CAPTURED mode when the input stays within a specific tolerance, producing the characteristic flat horizontal trace as a rendering side-effect
.
The Metric-Modular Framework
If you were to continue this project with the Muse SDK at hand, you could replace the standard Delta/Theta composite index with a Metric Module containing any quantifiable EEG feature. The architecture would function as follows:
New Metric Inputs: Instead of e(t)≈δ 
z
​
 (t)+θ 
z
​
 (t)
, you would feed the state machine metrics such as:
Alpha Stability: Variance of Alpha power over a rolling window.
IH Coherence: Magnitude Squared Coherence between hemispheres, calculated as C 
xy
​
 (f)= 
S 
xx
​
 (f)S 
yy
​
 (f)
∣S 
xy
​
 (f)∣ 
2
 
​
 .
Phase Locking: Measuring the consistency of the phase relationship between different sensor sites.
Attention Stability: A composite of SMR elevation and Theta inhibition
.
Smoothing and State Tracking: This new metric would be smoothed (via EMA) to become y(t) and then fed into the RenderTracker
.
Resulting Flat Trace: Regardless of whether you are training Alpha stability or IH coherence, if the operator uses a "loop algorithm" (like the Torus or Orbital Loop) to keep that specific metric's trajectory inside the tracker's capture region, the output will be a perfectly horizontal line
.
Achieving "Equivalent" Traces
The project demonstrates that the "flat trace" is not a measurement of a specific frequency, but a rendered signature of persistent set-membership
.
Hidden-State Estimation: The Metric Module computes a hidden state (z(t)) from the raw EEG
.
Hysteretic Capture: The state machine remains in CAPTURED mode as long as the displacement between the actual metric and the rendered level (ΔE) stays below the inner tolerance (e.g., 0.35 dB)
.
Loop Algorithms: By using a self-sustaining attentional control law like the Orbital Loop, the user avoids "correction impulses" and creates bounded trajectories in whatever metric is being measured
.
Path Forward with the Muse SDK
With access to the SDK, the project would transition from a descriptive model to a Human Augmentation BCI
. You would:
Build the Wrapper: Create a software layer that consumes raw 256 Hz EEG from the TP9/TP10/AF7/AF8 sites
.
Implement Custom State Machines: Use the Clean-Room Python implementation provided in the sources to drive the UX
.
Cross-Metric Validation: You could run multiple state machines in parallel—one for the original "Calm Score" and one for "Metric X"—to see how stability in one correlates with the other. This would allow you to determine if "Stabilized Flow" in Alpha power automatically produces the Delta/Theta suppression currently used by Muse to define "Calm"
.
Ultimately, this project proves that a flat trace is a loop algorithm signature rather than just a "low noise" indicator
. This allows the Dojo system to evolve beyond a simple meditation aid into a generic attentional stability trainer for any EEG metric chosen by the operator.