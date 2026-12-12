import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
from matplotlib.lines import Line2D

fig, ax = plt.subplots(figsize=(11, 15.8))
ax.set_xlim(-6.4, 7.6)
ax.set_ylim(-2.0, 22.3)
ax.axis("off")
plt.rcParams["font.family"] = "DejaVu Sans"
plt.rcParams["svg.fonttype"] = "none"

def box(x, y, w, h, title, body, style="solid", fc="white", ec="black", fontsize=9.6,
        title_fontsize=10.6, rev8=False):
    linestyle = {"solid":"-", "dashed":(0,(6,3)), "dotted":(0,(1,2.2))}[style]
    lw = 2.0 if rev8 else 1.4
    edge = "#b5390a" if rev8 else ec
    b = FancyBboxPatch((x-w/2, y-h/2), w, h, boxstyle="round,pad=0.09,rounding_size=0.09",
                        linewidth=lw, edgecolor=edge, facecolor=fc, linestyle=linestyle, zorder=3)
    ax.add_patch(b)
    ax.text(x, y+h/2-0.30, title, ha="center", va="top", fontsize=title_fontsize,
             fontweight="bold", zorder=4, color=("#b5390a" if rev8 else "black"))
    ax.text(x, y-h/2+0.28, body, ha="center", va="bottom", fontsize=fontsize, zorder=4,
             linespacing=1.45, color="#222222")
    return (x, y, w, h)

def arrow(b1, b2, style="solid", color="black", lw=1.5, connectionstyle="arc3,rad=0.0"):
    x1,y1,w1,h1 = b1
    x2,y2,w2,h2 = b2
    ls = {"solid":"-", "dashed":(0,(6,3)), "dotted":(0,(1,2.2))}[style]
    if abs(x1-x2) < 0.01:
        p1 = (x1, y1-h1/2) if y1 > y2 else (x1, y1+h1/2)
        p2 = (x2, y2+h2/2) if y1 > y2 else (x2, y2-h2/2)
    elif abs(y1-y2) < 0.01:
        p1 = (x1 - w1/2, y1) if x2 < x1 else (x1 + w1/2, y1)
        p2 = (x2 + w2/2, y2) if x2 < x1 else (x2 - w2/2, y2)
    else:
        p1 = (x1, y1-h1/2) if y1 > y2 else (x1, y1+h1/2)
        p2 = (x2, y2+h2/2) if y1 > y2 else (x2, y2-h2/2)
    a = FancyArrowPatch(p1, p2, arrowstyle="-|>", mutation_scale=15, linewidth=lw,
                         linestyle=ls, color=color, connectionstyle=connectionstyle, zorder=2)
    ax.add_patch(a)

def label(x, y, text, fontsize=8.2, color="#333333", ha="center", va="center", box_edge=None):
    kw = dict(ha=ha, va=va, fontsize=fontsize, color=color, zorder=5, linespacing=1.3)
    if box_edge:
        kw["bbox"] = dict(boxstyle="round,pad=0.2", fc="white", ec=box_edge, linewidth=0.7, alpha=0.97)
    ax.text(x, y, text, **kw)

# ============ TITLE ============
ax.text(0.6, 21.9, "FIG. 1  (Rev. 8)", ha="center", fontsize=19, fontweight="bold")
ax.text(0.6, 21.15,
        "calm(t) = tracked_level, held by a capture/tracking loop — not a static deadband; ramps, arcs,\n"
        "and plateaus are one mechanism, not three (§2.9.1). Calibration (130) sets the centerline\n"
        "reference (132) supplied to classifier 180, in addition to e(t)'s baseline normalization (§2.5.2).",
        ha="center", fontsize=10.6)

# ============ MAIN COLUMN ============
MW, MX = 5.3, 0.6
b100 = box(MX, 20.1, MW, 1.2, "EEG electrode array", "4-ch dry electrodes: TP9, TP10,\nAF7, AF8 — 256 Hz sample rate")
b110 = box(MX, 18.55, MW, 1.05, "Preprocessing module", "Notch/HP filter, DC removal,\nimpedance-based artifact gate")
b120 = box(MX, 17.05, MW, 1.05, "Spectral decomposition", "Windowed STFT / Welch PSD\nestimator, per channel")
b122 = box(MX, 15.55, MW, 1.05, "Per-band power extraction", "δ, θ, α, β, γ band power (dB),\ncross-channel averaged")
b130 = box(MX, 13.75, MW, 1.55, "Baseline calibration module",
           "~37–42 s fixed unscored window;\nmedian/MAD estimator recommended\n(robust to settling transient, §2.5.1)")
b140 = box(MX, 11.75, MW, 1.55, "Composite index generator  e(t)",
           "e(t) ≈ δ_z + θ_z − c·β_z\n(β excluded in Rev. 7; c=0 recovers that\nform. c≠0 is a live possibility — §2.5.2)",
           rev8=True)
b150 = box(MX, 9.95, MW, 1.05, "EMA smoothing filter", "y[n] = α·e[n] + (1−α)·y[n−1]\nsingle-pole IIR, τ ≈ 5–15 s")
b160 = box(MX, 8.35, MW, 1.35, "Capture / tracking state machine",
           "3 modes: ACQUIRE (fast-follow) →\nCAPTURE (bounded-rate move, ΔE=est−\ntracked_level) → RELEASE (§2.9.1)")
b170 = box(MX, 6.75, MW, 1.05, "Displayed calm(t) trace", "= tracked_level (not raw estimate);\nramps/arcs = bounded-rate motion")
b180 = box(MX, 5.15, MW, 1.05, "Center-line zone classifier", "Baseline (130) + centerline\nreference (132) + magnitude\nthresholds, 3 zones", rev8=True)
b190 = box(MX, 3.55, MW, 1.05, "Dwell-time accumulator", "Per-zone elapsed seconds:\nActive, Neutral, Calm")
b195 = box(MX, 1.95, MW, 1.05, "Badge percentage calculator", "floor( 100 × Calm /\n(Active+Neutral+Calm) )")

for a,b in [(b100,b110),(b110,b120),(b120,b122),(b122,b130),(b130,b140),(b140,b150),
            (b150,b160),(b160,b170),(b170,b180),(b180,b190),(b190,b195)]:
    arrow(a,b)

# ============ NEW (Rev.8): box 132, centerline reference ============
b132 = box(5.15, 13.75, 2.55, 1.55, "Centerline reference\n(132)",
           "Sets Calm/Neutral centerline\nsupplied to classifier 180 —\ndistinct from 130's z-score\nbaseline for e(t) (§2.5.2)",
           fontsize=8.4, title_fontsize=9.6, rev8=True)
arrow(b130, b132, color="#b5390a", lw=1.8)
# Route 132 -> 180 as an elbow path down the corridor between the main and right
# columns (x ~3.5-3.6), rather than a direct curve that would cross intervening boxes.
corridor_x = 3.6
path_x = [b132[0]-b132[2]/2, corridor_x, corridor_x]
path_y = [b132[1],           b132[1],   b180[1]]
ax.plot(path_x, path_y, linestyle=(0,(1,2.2)), color="#b5390a", linewidth=1.8, zorder=2)
arrow((corridor_x, b180[1], 0, 0), b180, style="dotted", color="#b5390a", lw=1.8)
label(5.55, 9.6, "pathway from 132 to 180\nis itself hypothesized —\nsee dotted-line convention\n(§2.5.2, Rev. 8)", fontsize=7.6, color="#b5390a",
      box_edge="#b5390a", ha="left")

# ============ RIGHT COLUMN (reward path) ============
RW, RX = 3.7, 6.35
b200 = box(RX, 11.75, RW, 1.35, "Reward qualification\nstate machine", "dwell/cooldown, not instant\nthreshold (§2.12)", fontsize=9.0, title_fontsize=10.0)
b210 = box(RX, 9.95, RW, 0.85, "Bird event\nemitted", "", fontsize=9.0, title_fontsize=10.0)
b215 = box(5.5, 8.15, 1.7, 1.15, "Marker\noverlay\n(215)", "2 rival\nhypotheses\n(§2.13)", fontsize=7.6, title_fontsize=8.6)
b216 = box(7.2, 8.15, 1.7, 1.15, "Live\naudio\n(216)", "fires\ncontin-\nuously", fontsize=7.6, title_fontsize=8.6)
b220 = box(RX, 6.75, RW, 1.0, "State-transition\nedge detector", "", fontsize=9.0, title_fontsize=10.0)
b230 = box(RX, 5.15, RW, 1.0, "Star / recovery\nevent counter", "", fontsize=9.0, title_fontsize=10.0)
label(RX, 4.35, "fires only on\nActive → Calm edge", fontsize=8.0)

arrow(b140, b200, connectionstyle="arc3,rad=-0.18")
arrow(b200, b210)
arrow(b210, b215, connectionstyle="arc3,rad=0.12")
arrow(b210, b216, connectionstyle="arc3,rad=-0.12")
arrow(b170, b220, connectionstyle="arc3,rad=0.18")
arrow(b220, b230)
label(RX, 10.75, "shares upstream estimate with 160,\nbut separate output logic", fontsize=7.6)
label(6.35, 7.15, "(a) storage is delta-encoded, or\n(b) render-mode gates the draw call — untested",
      fontsize=7.3)

# ============ LEFT AUXILIARY BOXES ============
LW, LX = 3.3, -4.7
b102 = box(LX, 20.1, LW, 1.35, "fNIRS optical\nsensor array",
           "2-wavelength HbO/HbR\n(Athena hardware, optional)", style="dashed", fontsize=8.6, title_fontsize=9.6)
b135 = box(LX, 14.55, LW, 1.55, "Role of alpha (α)\n(135)",
           "used only to help set the\nbaseline reference here —\nnot an ongoing term in e(t)\n(140)",
           style="dashed", fontsize=8.4, title_fontsize=9.4)
b240 = box(LX, 10.9, LW, 1.4, "Hemodynamic\nindex (HbO/HbR)\n(240)",
           "Parallel branch, not fused\ninto e(t); lags EEG by\n~5–10 s", style="dashed", fontsize=8.4, title_fontsize=9.4)
b115 = box(LX, 7.6, LW, 1.9, "Contact-quality /\nheadband-adjust\nheuristic (115)",
           "~30s hold w/ no update →\nfalse \"adjust headband\" prompt.\n3 hypotheses (§2.14): (A) raw\nelectrode data (B) reads 160's\nheld state (C) generic display-\nstaleness watchdog",
           style="dashed", fontsize=7.8, title_fontsize=8.8)

arrow(b102, b240, style="dashed", color="#555555")
arrow(b135, b130, style="dotted", color="#555555", connectionstyle="arc3,rad=0.15")
arrow(b115, b160, style="dotted", color="#555555", connectionstyle="arc3,rad=-0.15")
label(-2.5, 9.55, "?", fontsize=15, color="#333333", ha="center")

# ============ LEGEND ============
leg_y0 = -0.35
ax.text(-6.0, leg_y0+0.95, "Legend", fontsize=11.5, fontweight="bold")
legend_lines = [
    ("solid", "black", "Primary signal-processing path"),
    ("dashed", "black", "Parallel / optional / auxiliary branch"),
    ("dotted", "#555555", "Hypothesized dependency. \u201c?\u201d marks an unconfirmed hypothesis."),
]
ly = leg_y0 + 0.42
for style, color, text in legend_lines:
    ls = {"solid":"-", "dashed":(0,(6,3)), "dotted":(0,(1,2.2))}[style]
    ax.add_line(Line2D([-6.0,-5.2], [ly,ly], linestyle=ls, color=color, linewidth=1.8))
    ax.text(-5.0, ly, text, fontsize=9.2, va="center")
    ly -= 0.48

ax.text(-6.0, ly-0.05,
        "Rev. 7 (structural): element 160 replaced — was a static deadband hold, now a 3-mode\n"
        "capture/tracking loop (§2.9.1), explaining ramps and arcs as one mechanism. Element 200\n"
        "reframed as a temporal reward-qualification state machine (§2.12), not an instantaneous tap.",
        fontsize=8.8, va="top")

ax.text(-6.0, ly-1.05,
        "Rev. 8 (this revision, shown in red): system identification indicates baseline calibration\n"
        "module 130 also produces a centerline reference, newly given reference numeral 132, supplied\n"
        "to classifier 180 in addition to 130's z-score baseline for generator 140 (§2.5.2). The pathway\n"
        "from 132 to 180 is itself a hypothesized dependency (dotted, per legend). Composite index\n"
        "generator 140's formula is extended with an optional −c·β_z term; c=0 recovers Rev. 7 exactly\n"
        "and remains a live possibility pending further testing.",
        fontsize=8.8, color="#b5390a", va="top")

plt.tight_layout()
plt.savefig("/home/claude/diagram/signal_processing_flow_rev8_v2.png", dpi=210, bbox_inches="tight", facecolor="white")
plt.savefig("/home/claude/diagram/signal_processing_flow_rev8.svg", bbox_inches="tight", facecolor="white")
print("saved")
