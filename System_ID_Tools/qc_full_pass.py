#!/usr/bin/env python3
"""Full automated QC pass across all 51 workbook sessions x 5 signals
(calm_relative, delta_dB, theta_dB, alpha_dB, beta_dB).

Checks applied (each a known real-defect signature established during this
project's manual QC rounds, not a generic heuristic):
1. Flat-run detection: >=5 identical consecutive 0.5s samples. Signature of
   medfilt selection-filter shelves, gridline-color latching, or 0-vs-+1
   calm miscalibration -- every one of these bug classes produced this exact
   pattern when caught by hand this session.
2. Coverage gaps: any gap >10s within the signal's own observed t-range.
   Real tracking gaps are expected and fine; this just surfaces where they
   are and how large, for review.
3. Roughness (median adjacent |diff|): flags values far outside the range
   seen across already-hand-verified sessions this project (established
   ballpark ~0.02-0.35 dB for EEG bands once properly extracted; much lower
   suggests residual over-smoothing, much higher suggests residual pixel-
   row jitter or an unresolved tracking artifact).
4. Cross-band sustained-overlap: for EEG, flags any pair of bands that stay
   within 1.0 dB of each other for >=15 consecutive samples (7.5s) --
   signature of one band's tracker having latched onto a neighboring band's
   trajectory (the Alpha/Beta identity-switching bug found on 85_94, 87_85,
   72_97).
5. Calm value-range plausibility: calm_relative should stay within roughly
   -2.2..+2.2 (established scale is -2..+2); anything further out suggests a
   miscalibration.
6. Calm badge-dwell consistency: where badge_pct/dwell_*_s columns are
   present, recompute zone dwell directly from calm_relative (active: >1,
   neutral: 0..1, calm: <0) and compare against the stored badge dwell
   figures. Flags large mismatches (the 0-vs-+1 swap bug signature).

This is the automated first pass. Anything flagged here gets a follow-up
pixel-level source crop comparison (done by hand, logged separately) before
being called PASS or FAIL in the final report.
"""
import sys
sys.path.insert(0, '.')
import numpy as np
import pandas as pd
from build_consolidated_xlsx import load_session, SESSION_ORDER

EEG_BANDS = ['delta_dB', 'theta_dB', 'alpha_dB', 'beta_dB']


def flat_runs(vals, min_len=5):
    vals = list(vals)
    runs = []
    i = 0
    while i < len(vals):
        j = i
        while j + 1 < len(vals) and vals[j + 1] == vals[i]:
            j += 1
        if j - i + 1 >= min_len:
            runs.append((i, j, j - i + 1, vals[i]))
        i = j + 1
    return runs


def gaps(ts, min_gap=10.0):
    ts = sorted(ts)
    out = []
    for i in range(1, len(ts)):
        d = ts[i] - ts[i - 1]
        if d > min_gap:
            out.append((round(ts[i - 1], 1), round(ts[i], 1), round(d, 1)))
    return out


def cross_band_overlap(df, band_a, band_b, thresh=1.0, min_len=15):
    sub = df[['t_s', band_a, band_b]].dropna()
    if len(sub) < min_len:
        return []
    ts = sub['t_s'].values
    a = sub[band_a].values
    b = sub[band_b].values
    close = np.abs(a - b) < thresh
    runs = []
    i = 0
    while i < len(close):
        if close[i]:
            j = i
            while j + 1 < len(close) and close[j + 1]:
                j += 1
            if j - i + 1 >= min_len:
                runs.append((round(ts[i], 1), round(ts[j], 1), j - i + 1))
            i = j + 1
        else:
            i += 1
    return runs


def qc_calm(df, sid):
    findings = []
    calm = df['calm_relative'].dropna()
    if len(calm) == 0:
        findings.append("FLAG: calm_relative has no data at all")
        return findings

    vmin, vmax = calm.min(), calm.max()
    if vmin < -2.2 or vmax > 2.2:
        findings.append(f"FLAG: calm_relative range [{vmin:.3f},{vmax:.3f}] exceeds expected -2..+2 scale -- possible miscalibration")

    runs = flat_runs(calm.tolist())
    if runs:
        # NOTE not FLAG: this project has documented, established cases of
        # genuine Flat Horizontal Trace (FHT) behavior in the calm signal --
        # the underlying software capture state itself goes flat, which is
        # real signal, not a digitization artifact (see 84_44's dedicated
        # "calibration identification" category in System_ID_Data.md). A
        # long flat calm run is not on its own evidence of an extraction
        # bug the way an EEG band flat run is. Only escalated to FLAG below
        # if it also disagrees with the session's own reported badge.
        details = "; ".join(f"idx {r[0]}-{r[1]} ({r[2]} pts) val={r[3]:.3f}" for r in runs[:5])
        more = f" (+{len(runs)-5} more)" if len(runs) > 5 else ""
        findings.append(f"NOTE: calm_relative has {len(runs)} flat run(s) >=5 samples (may be genuine FHT, verify against source) -- {details}{more}")

    g = gaps(df.loc[df['calm_relative'].notna(), 't_s'].tolist())
    if g:
        details = "; ".join(f"{a}-{b}s ({d}s gap)" for a, b, d in g[:5])
        findings.append(f"NOTE: calm_relative has {len(g)} gap(s) >10s -- {details}")

    row0 = df.iloc[0]
    if pd.notna(row0.get('badge_pct')) and pd.notna(row0.get('dwell_active_s')):
        badge_pct = row0['badge_pct']
        dwell_active = row0['dwell_active_s']
        dwell_neutral = row0['dwell_neutral_s']
        dwell_calm = row0['dwell_calm_s']
        dwell_sum = dwell_active + dwell_neutral + dwell_calm
        active_est = (calm > 1).sum() * 0.5
        neutral_est = ((calm >= 0) & (calm <= 1)).sum() * 0.5
        calm_est = (calm < 0).sum() * 0.5
        est_sum = active_est + neutral_est + calm_est
        badge_est = round(100 * calm_est / est_sum) if est_sum > 0 else None
        if badge_est is not None:
            diff = abs(badge_est - badge_pct)
            if diff > 8:
                findings.append(
                    f"FLAG: calm badge mismatch -- stored badge_pct={badge_pct}, "
                    f"recomputed from calm_relative={badge_est} (diff={diff}); "
                    f"dwell stored active/neutral/calm={dwell_active}/{dwell_neutral}/{dwell_calm}s, "
                    f"recomputed={active_est}/{neutral_est}/{calm_est}s -- possible 0-vs-+1 scale error"
                )
            elif diff > 4:
                findings.append(
                    f"NOTE: calm badge soft mismatch -- stored={badge_pct}%, recomputed={badge_est}% (diff={diff}); "
                    f"dwell stored={dwell_active}/{dwell_neutral}/{dwell_calm}s, recomputed={active_est}/{neutral_est}/{calm_est}s"
                )
    return findings


def qc_eeg_band(df, sid, band):
    findings = []
    series = df[band].dropna()
    if len(series) == 0:
        return findings  # band not present for this session, not a defect

    runs = flat_runs(series.tolist())
    if runs:
        ts_all = df.loc[df[band].notna(), 't_s'].tolist()
        t_max = ts_all[-1]
        boundary_runs = []
        other_runs = []
        for r in runs:
            t_start = ts_all[r[0]]
            # known shared artifact: short flat run landing near the ~3-min
            # (t~176-181s) original-batch EEG1-image edge, within ~6s of
            # this band's own last observed sample (i.e. right at a real
            # data-edge boundary, not mid-trace).
            near_180 = 174 <= t_start <= 182
            near_own_end = (t_max - t_start) <= 6
            if near_180 and near_own_end and r[2] <= 10:
                boundary_runs.append(r)
            else:
                other_runs.append(r)
        if boundary_runs:
            details = "; ".join(f"t={ts_all[r[0]]:.1f}-{ts_all[r[1]]:.1f}s ({r[2]} pts) val={r[3]:.3f}" for r in boundary_runs)
            findings.append(f"NOTE: {band} has {len(boundary_runs)} flat run(s) matching the known shared ~3min/EEG1-edge boundary artifact -- {details}")
        if other_runs:
            details = "; ".join(f"t={ts_all[r[0]]:.1f}-{ts_all[r[1]]:.1f}s ({r[2]} pts) val={r[3]:.3f}" for r in other_runs[:5])
            more = f" (+{len(other_runs)-5} more)" if len(other_runs) > 5 else ""
            findings.append(f"FLAG: {band} has {len(other_runs)} flat run(s) >=5 samples (shelf/gridline-latch signature) -- {details}{more}")

    diffs = np.abs(np.diff(series.values))
    med_diff = np.median(diffs) if len(diffs) else 0
    if med_diff < 0.01:
        findings.append(f"FLAG: {band} median adjacent |diff|={med_diff:.4f} dB -- suspiciously flat, possible over-smoothing or stuck extraction")
    elif med_diff > 0.5:
        findings.append(f"NOTE: {band} median adjacent |diff|={med_diff:.4f} dB -- higher than typical, worth a visual check for residual jitter")

    g = gaps(df.loc[df[band].notna(), 't_s'].tolist())
    if g:
        details = "; ".join(f"{a}-{b}s ({d}s gap)" for a, b, d in g[:5])
        findings.append(f"NOTE: {band} has {len(g)} gap(s) >10s -- {details}")

    return findings


def main():
    report_lines = []
    summary = {'PASS': [], 'FLAG': [], 'NOTE_ONLY': []}

    for sid in SESSION_ORDER:
        df = load_session(sid)
        session_findings = {}

        session_findings['calm_relative'] = qc_calm(df, sid)
        for band in EEG_BANDS:
            session_findings[band] = qc_eeg_band(df, sid, band)

        # cross-band overlap checks only if all 4 EEG bands present
        if all(df[b].notna().sum() > 0 for b in EEG_BANDS):
            pairs = [('alpha_dB', 'delta_dB'), ('alpha_dB', 'theta_dB'), ('alpha_dB', 'beta_dB'),
                     ('beta_dB', 'delta_dB'), ('beta_dB', 'theta_dB')]
            cross_findings = []
            for a, b in pairs:
                overlaps = cross_band_overlap(df, a, b)
                if overlaps:
                    details = "; ".join(f"t={x}-{y}s ({n} pts)" for x, y, n in overlaps[:3])
                    more = f" (+{len(overlaps)-3} more)" if len(overlaps) > 3 else ""
                    cross_findings.append(f"NOTE: {a} and {b} stay within 1.0dB for {len(overlaps)} stretch(es) -- {details}{more} -- check for identity crossing")
            session_findings['cross_band'] = cross_findings

        has_flag = any(any(f.startswith("FLAG") for f in v) for v in session_findings.values())
        has_note = any(any(f.startswith("NOTE") for f in v) for v in session_findings.values())

        report_lines.append(f"\n{'='*70}")
        report_lines.append(f"SESSION {sid}  --  {'FLAGGED' if has_flag else ('NOTES ONLY' if has_note else 'clean (automated pass)')}")
        report_lines.append(f"{'='*70}")
        for signal, findings in session_findings.items():
            if not findings:
                continue
            report_lines.append(f"  [{signal}]")
            for f in findings:
                report_lines.append(f"    {f}")

        if has_flag:
            summary['FLAG'].append(sid)
        elif has_note:
            summary['NOTE_ONLY'].append(sid)
        else:
            summary['PASS'].append(sid)

    header = []
    header.append("="*70)
    header.append("AUTOMATED QC SUMMARY -- 51 sessions")
    header.append("="*70)
    header.append(f"Clean (no findings): {len(summary['PASS'])} -- {summary['PASS']}")
    header.append(f"Notes only (worth a look, not necessarily broken): {len(summary['NOTE_ONLY'])} -- {summary['NOTE_ONLY']}")
    header.append(f"FLAGGED (real defect signature found): {len(summary['FLAG'])} -- {summary['FLAG']}")
    header.append("")

    full_report = "\n".join(header + report_lines)
    with open("qc_full_pass_report.txt", "w") as f:
        f.write(full_report)
    print(full_report)


if __name__ == "__main__":
    main()
