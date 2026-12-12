#!/usr/bin/env python3
"""
FIG. 1 (Rev. 9) -- signal-processing block diagram, extended from
Rev8Render/make_fig1_rev8.py using fig1_layout_engine.py's auto-height /
sequential-stack layout (see that module's docstring for why: the original
hand-picked box heights didn't fit their own text at this figure's geometry).

All Rev 7/Rev 8 wording, element numbers, and figure references are preserved
verbatim. New Rev 9 material (shown in blue, #1a5276) is additive:
  - box 130's calibration-window text refined to the SysID-measured figure
  - a consolidated Rev 9 findings-summary callout
  - a third revision paragraph at the bottom, alongside the existing Rev 7/8 ones
Rev 8's own claims (the 132 box, the 132->180 hypothesized pathway, the c*beta_z
term) are left exactly as Rev 8 stated them -- Rev 9 only adds what was tested,
it does not upgrade any Rev 8 hypothesis to fact.
"""
from fig1_layout_engine import Diagram, calc_h, calc_text_h, PAD_TOP, PAD_BOTTOM
from matplotlib.lines import Line2D

d = Diagram(xlim=(-6.4, 7.6))

MAIN_GAP = 0.45
MW, MX = 5.3, 0.6

# ============ MAIN COLUMN ============
main_specs = [
    ("b100", dict(title="EEG electrode array",
                  body="4-ch dry electrodes: TP9, TP10,\nAF7, AF8 \u2014 256 Hz sample rate")),
    ("b110", dict(title="Preprocessing module",
                  body="Notch/HP filter, DC removal,\nimpedance-based artifact gate")),
    ("b120", dict(title="Spectral decomposition",
                  body="Windowed STFT / Welch PSD\nestimator, per channel")),
    ("b122", dict(title="Per-band power extraction",
                  body="\u03b4, \u03b8, \u03b1, \u03b2, \u03b3 band power (dB),\ncross-channel averaged")),
    ("b130", dict(title="Baseline calibration module",
                  body="~46 s fixed unscored window (38\u201350 s,\nn=25, Rev. 9 SysID); median/MAD\nestimator recommended (\u00a72.5.1)",
                  rev9=True)),
    ("b140", dict(title="Composite index generator  e(t)",
                  body="e(t) \u2248 \u03b4_z + \u03b8_z \u2212 c\u00b7\u03b2_z\n(\u03b2 excluded in Rev. 7; c=0 recovers that\nform. c\u22600 is a live possibility \u2014 \u00a72.5.2)",
                  rev8=True)),
    ("b150", dict(title="EMA smoothing filter",
                  body="y[n] = \u03b1\u00b7e[n] + (1\u2212\u03b1)\u00b7y[n\u22121]\nsingle-pole IIR, \u03c4 \u2248 5\u201315 s")),
    ("b160", dict(title="Capture / tracking state machine",
                  body="3 modes: ACQUIRE (fast-follow) \u2192\nCAPTURE (bounded-rate move, \u0394E=est\u2212\ntracked_level) \u2192 RELEASE (\u00a72.9.1)")),
    ("b170", dict(title="Displayed calm(t) trace",
                  body="= tracked_level (not raw estimate);\nramps/arcs = bounded-rate motion")),
    ("b180", dict(title="Center-line zone classifier",
                  body="Baseline (130) + centerline\nreference (132) + magnitude\nthresholds, 3 zones",
                  rev8=True)),
    ("b190", dict(title="Dwell-time accumulator",
                  body="Per-zone elapsed seconds:\nActive, Neutral, Calm")),
    ("b195", dict(title="Badge percentage calculator",
                  body="floor( 100 \u00d7 Calm /\n(Active+Neutral+Calm) )")),
]

TITLE_AREA_H = 2.3
Y_TOP = 20.0 + TITLE_AREA_H

d.stack_column(main_specs, MX, Y_TOP, MW, MAIN_GAP)
names = [n for n, _ in main_specs]
for a, b in zip(names, names[1:]):
    d.arrow(d.boxes[a], d.boxes[b])

b130, b140, b160, b170, b180 = (d.boxes[n] for n in ("b130", "b140", "b160", "b170", "b180"))

# ============ TITLE (drawn after main column so we know its top y) ============
subtitle_text = (
    "calm(t) = tracked_level, held by a capture/tracking loop \u2014 not a static deadband; ramps, arcs,\n"
    "and plateaus are one mechanism, not three (\u00a72.9.1). Calibration (130) sets the centerline\n"
    "reference (132) supplied to classifier 180, in addition to e(t)'s baseline normalization (\u00a72.5.2).")
title_text = "FIG. 1  (Rev. 9)"
subtitle_bottom = Y_TOP + 0.35
subtitle_y = subtitle_bottom + calc_text_h(subtitle_text, 10.6)
title_y = subtitle_y + 0.25 + calc_text_h(title_text, 19)
d.raw_text(0.6, title_y, title_text, ha="center", va="top", fontsize=19, fontweight="bold")
d.raw_text(0.6, subtitle_y, subtitle_text, ha="center", va="top", fontsize=10.6)

# ============ NEW (Rev.8): box 132, centerline reference ============
b132 = d.box("b132", 5.15, b130[1], 2.55, "Centerline reference\n(132)",
             "Sets Calm/Neutral centerline\nsupplied to classifier 180 \u2014\ndistinct from 130's z-score\nbaseline for e(t) (\u00a72.5.2)",
             fontsize=8.4, title_fontsize=9.6, rev8=True)
d.arrow(b130, b132, color="#b5390a", lw=1.8)
corridor_x = 3.6

# ============ RIGHT COLUMN (reward path) ============
RW, RX = 3.7, 6.35
GAP_LABEL_SM = 0.75   # gap sized to fit a short 2-line label
GAP_LABEL_LG = 1.35   # gap sized to fit the 4-line pathway-hypothesis callout
GAP_TIGHT = 0.35

d.box("b200", RX, b140[1], RW, title="Reward qualification\nstate machine",
      body="dwell/cooldown, not instant\nthreshold (\u00a72.12)", fontsize=9.0, title_fontsize=10.0)
b200 = d.boxes["b200"]

y_top = b200[1] - b200[3] / 2 - GAP_LABEL_SM
d.label(RX, b200[1] - b200[3] / 2 - GAP_LABEL_SM / 2,
        "shares upstream estimate with 160,\nbut separate output logic", fontsize=7.6)
d.box("b210", RX, y_top - calc_h("Bird event\nemitted", "", 10.0, 9.0) / 2, RW,
      title="Bird event\nemitted", body="", fontsize=9.0, title_fontsize=10.0)
b210 = d.boxes["b210"]

y_top = b210[1] - b210[3] / 2 - GAP_TIGHT
h215 = max(calc_h("Marker\noverlay\n(215)", "2 rival\nhypotheses\n(\u00a72.13)", 8.6, 7.6),
           calc_h("Live\naudio\n(216)", "fires\ncontin-\nuously", 8.6, 7.6))
y_row = y_top - h215 / 2
b215 = d.box("b215", 5.5, y_row, 1.7, "Marker\noverlay\n(215)", "2 rival\nhypotheses\n(\u00a72.13)",
             fontsize=7.6, title_fontsize=8.6, h=h215)
b216 = d.box("b216", 7.2, y_row, 1.7, "Live\naudio\n(216)", "fires\ncontin-\nuously",
             fontsize=7.6, title_fontsize=8.6, h=h215)

y_top = y_row - h215 / 2 - GAP_LABEL_SM
d.label(RX, y_row - h215 / 2 - GAP_LABEL_SM / 2,
        "(a) storage is delta-encoded, or\n(b) render-mode gates the draw call \u2014 untested", fontsize=7.3)
d.box("b220", RX, y_top - calc_h("State-transition\nedge detector", "", 10.0, 9.0) / 2, RW,
      title="State-transition\nedge detector", body="", fontsize=9.0, title_fontsize=10.0)
b220 = d.boxes["b220"]

y_top = b220[1] - b220[3] / 2 - GAP_TIGHT
d.box("b230", RX, y_top - calc_h("Star / recovery\nevent counter", "", 10.0, 9.0) / 2, RW,
      title="Star / recovery\nevent counter", body="", fontsize=9.0, title_fontsize=10.0)
b230 = d.boxes["b230"]
d.label(RX, b230[1] - b230[3] / 2 - 0.4, "fires only on\nActive \u2192 Calm edge", fontsize=8.0)

path_x = [b132[0] - b132[2] / 2, corridor_x, corridor_x]
path_y = [b132[1], b132[1], b180[1]]
d.plot_line(path_x, path_y, linestyle=(0, (1, 2.2)), color="#b5390a", linewidth=1.8, zorder=2)
d.arrow((corridor_x, b180[1], 0, 0), b180, style="dotted", color="#b5390a", lw=1.8)

d.arrow(b140, b200, connectionstyle="arc3,rad=-0.18")
d.arrow(b200, b210)
d.arrow(b210, b215, connectionstyle="arc3,rad=0.12")
d.arrow(b210, b216, connectionstyle="arc3,rad=-0.12")
d.arrow(b170, b220, connectionstyle="arc3,rad=0.18")
d.arrow(b220, b230)

# ============ NEW (Rev.9): consolidated system-identification summary ============
d.label(4.0, b230[1] - b230[3] / 2 - 1.3,
        "Rev. 9 SysID summary (44 pixel-extracted sessions):\n"
        "\u2022 Calibration window (130) refined: ~46 s\n"
        "   (38\u201350 s range, n=25) \u2014 was \u201c~37\u201342 s\u201d\n"
        "\u2022 State machine (160) many-different-levels\n"
        "   claim now quantitatively confirmed: 12/44\n"
        "   sessions show 3\u20135 recapture episodes\n"
        "   landing at materially different levels\n"
        "\u2022 \u03b2 vs. elapsed-time in e(t) (140, \u00a72.5.2(b)):\n"
        "   tested 2 independent ways \u2014 still UNDECIDED;\n"
        "   the two predictors stay rank-correlated\n"
        "   (\u03c1=0.68\u20130.79) even as n grew, not a data-\n"
        "   volume problem\n"
        "\u2022 132\u2192180 pathway (Rev. 8 hypothesis): moderate,\n"
        "   not confirming support (R\u00b2\u22480.35) \u2014 still a\n"
        "   hypothesis, not upgraded to fact\n"
        "\u2022 Badge formula (195, \u00a72.11): floor() reconfirmed\n"
        "   exactly on an independent sample\n"
        "(see System_ID_Tools/REV9_FINDINGS.md)",
        fontsize=7.3, color="#1a5276", ha="left", va="top", box_edge="#1a5276")

# ============ LEFT AUXILIARY BOXES ============
LW, LX = 3.3, -4.7
b100 = d.boxes["b100"]
left_specs = [
    ("b102", dict(title="fNIRS optical\nsensor array",
                  body="2-wavelength HbO/HbR\n(Athena hardware, optional)", style="dashed",
                  fontsize=8.6, title_fontsize=9.6)),
    ("b135", dict(title="Role of alpha (\u03b1)\n(135)",
                  body="used only to help set the\nbaseline reference here \u2014\nnot an ongoing term in e(t)\n(140)",
                  style="dashed", fontsize=8.4, title_fontsize=9.4)),
    ("b240", dict(title="Hemodynamic\nindex (HbO/HbR)\n(240)",
                  body="Parallel branch, not fused\ninto e(t); lags EEG by\n~5\u201310 s", style="dashed",
                  fontsize=8.4, title_fontsize=9.4)),
    ("b115", dict(title="Contact-quality /\nheadband-adjust\nheuristic (115)",
                  body="~30s hold w/ no update \u2192\nfalse \u201cadjust headband\u201d prompt.\n3 hypotheses (\u00a72.14): (A) raw\nelectrode data (B) reads 160's\nheld state (C) generic display-\nstaleness watchdog",
                  style="dashed", fontsize=7.8, title_fontsize=8.8)),
]
left_total_h = sum(calc_h(s["title"], s["body"], s["title_fontsize"], s["fontsize"]) for _, s in left_specs)
left_top = b100[1] + b100[3] / 2
left_bottom_target = b160[1] - b160[3] / 2
left_gap = max(0.3, (left_top - left_bottom_target - left_total_h) / (len(left_specs) - 1))
d.stack_column(left_specs, LX, left_top, LW, left_gap)
b102, b135, b240, b115 = (d.boxes[n] for n in ("b102", "b135", "b240", "b115"))

d.arrow(b102, b240, style="dashed", color="#555555")
d.arrow(b135, b130, style="dotted", color="#555555", connectionstyle="arc3,rad=0.15")
d.arrow(b115, b160, style="dotted", color="#555555", connectionstyle="arc3,rad=-0.15")
d.label(-2.5, b240[1], "?", fontsize=15, color="#333333", ha="center")

# ============ LEGEND + REVISION NOTES ============
b195 = d.boxes["b195"]
leg_top = min(b195[1] - b195[3] / 2, d.boxes["b230"][1] - d.boxes["b230"][3] / 2) - 0.9
d.raw_text(-6.0, leg_top, "Legend", fontsize=11.5, fontweight="bold")
legend_lines = [
    ("solid", "black", "Primary signal-processing path"),
    ("dashed", "black", "Parallel / optional / auxiliary branch"),
    ("dotted", "#555555", "Hypothesized dependency. \u201c?\u201d marks an unconfirmed hypothesis."),
]
ly = leg_top - 0.5
for style, color, text in legend_lines:
    ls = {"solid": "-", "dashed": (0, (6, 3)), "dotted": (0, (1, 2.2))}[style]
    d.ops.append(lambda ax, ly=ly, ls=ls, color=color: ax.add_line(
        Line2D([-6.0, -5.2], [ly, ly], linestyle=ls, color=color, linewidth=1.8)))
    d.raw_text(-5.0, ly, text, fontsize=9.2, va="center")
    ly -= 0.42

rev7_text = ("Rev. 7 (structural): element 160 replaced \u2014 was a static deadband hold, now a 3-mode\n"
             "capture/tracking loop (\u00a72.9.1), explaining ramps and arcs as one mechanism. Element 200\n"
             "reframed as a temporal reward-qualification state machine (\u00a72.12), not an instantaneous tap.")
ly = d.text_block(-6.0, ly, rev7_text, fontsize=8.8, color="black", gap_before=0.15)

rev8_text = ("Rev. 8: system identification indicates baseline calibration module 130 also produces a\n"
             "centerline reference, newly given reference numeral 132, supplied to classifier 180 in addition\n"
             "to 130's z-score baseline for generator 140 (\u00a72.5.2). The pathway from 132 to 180 is itself a\n"
             "hypothesized dependency (dotted, per legend). Composite index generator 140's formula is\n"
             "extended with an optional \u2212c\u00b7\u03b2_z term; c=0 recovers Rev. 7 exactly and remains a live\n"
             "possibility pending further testing.")
ly = d.text_block(-6.0, ly, rev8_text, fontsize=8.8, color="#b5390a", gap_before=0.3)

rev9_text = ("Rev. 9 (this revision, shown in blue): black-box system identification against a pixel-\n"
             "extracted dataset of 44 sessions (SystemID_Signals_PixelExtracted_2026-08-02.xlsx) refines\n"
             "element 130's calibration window to ~46 s (38\u201350 s range, n=25) and provides the first\n"
             "quantitative, multi-session confirmation of \u00a72.9.1's central claim: capture episodes plateau\n"
             "at many different absolute levels, both across AND within sessions (12 of 44 sessions show a\n"
             "release/re-capture landing at a materially different level; some show 3\u20135 such episodes in one\n"
             "session). Section 2.5.2(b)'s beta-vs-elapsed-time question (generator 140) was tested via two\n"
             "independent methods and remains UNDECIDED \u2014 not for lack of testing, but because the two\n"
             "candidate predictors are themselves strongly rank-correlated in this dataset (\u03c1=0.68\u20130.79);\n"
             "further resolution requires sessions where they decouple. The 132\u2192180 pathway (Rev. 8) receives\n"
             "moderate but not confirming support (R\u00b2\u22480.35) and remains a hypothesis, per legend \u2014 not\n"
             "upgraded to fact. Badge formula (element 195, \u00a72.11) reconfirmed exactly on an independent\n"
             "sample. See System_ID_Tools/REV9_FINDINGS.md for full methodology and per-finding detail.")
ly = d.text_block(-6.0, ly, rev9_text, fontsize=8.8, color="#1a5276", gap_before=0.3)

# ============ RENDER ============
OUT_DIR = r"C:\Users\PC\eric\IH-SYNC\Claude_RV+Design_Project"
d.render(y_top=title_y + 0.35, y_bottom=ly - 0.3,
         out_paths=[OUT_DIR + r"\signal_processing_flow_rev9.png",
                    OUT_DIR + r"\signal_processing_flow_rev9.svg"])
print("saved")
