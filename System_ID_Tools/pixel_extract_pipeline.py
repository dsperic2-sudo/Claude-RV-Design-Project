#!/usr/bin/env python3
"""
Full pixel-based color-tracking extraction pipeline for Session 45.

1. Calibrate EEG1 and EEG2 screenshots (pixel -> time, pixel -> dB).
2. Extract dense per-band traces by color-matching every pixel column.
3. Reject outlier points (isolated pixels far from local trend - false color matches).
4. Resample each band's cleaned trace onto a uniform 0.5s grid via linear
   interpolation between real extracted points.
5. Merge EEG1 + EEG2: both screenshots show the SAME underlying signal in
   their overlapping time window, so where both have data we average them;
   outside the overlap we use whichever image covers that time.
6. Save final sampled dataset + interpolate to 10 Hz for plotting.
"""
import json
import numpy as np
from pixel_color_tracker import calibrate_image, extract_band_traces_assigned, BAND_COLORS

EEG1_PATH = "C:/Users/PC/eric/IH-SYNC/Claude_RV+Design_Project/EEG_Trace_Database/45_97_EEG1.jpg"
EEG2_PATH = "C:/Users/PC/eric/IH-SYNC/Claude_RV+Design_Project/EEG_Trace_Database/45_97_EEG2.jpg"


def reject_outliers(trace, window_s=3.0, max_dev=3.0):
    """
    Remove points that deviate more than max_dev dB from the local median
    (computed over a +/- window_s neighborhood). Removes stray false-color
    matches while preserving real transient peaks (window is wide enough
    that a single spurious point doesn't set its own local median).
    """
    if len(trace) < 5:
        return trace
    trace_sorted = sorted(trace, key=lambda p: p[0])
    ts = np.array([p[0] for p in trace_sorted])
    vs = np.array([p[1] for p in trace_sorted])

    keep = np.ones(len(ts), dtype=bool)
    for i in range(len(ts)):
        lo = ts[i] - window_s
        hi = ts[i] + window_s
        neighborhood = (ts >= lo) & (ts <= hi)
        neighborhood[i] = False
        if neighborhood.sum() < 3:
            continue
        local_median = np.median(vs[neighborhood])
        if abs(vs[i] - local_median) > max_dev:
            keep[i] = False

    return list(zip(ts[keep].tolist(), vs[keep].tolist()))


def reject_single_sample_spikes(trace, kernel=5, spike_dev=1.2):
    """
    Remove isolated single-column glitches (a lone mis-colored pixel from JPEG
    compression / anti-aliasing) using a small rolling median filter on the
    dense raw pixel trace. A point surviving in a multi-point real ripple will
    stay close to its local median (several neighboring columns agree); a
    single bad pixel will stand out against its immediate neighbors and gets
    dropped. Operates on the ordered raw trace BEFORE resampling.
    """
    if len(trace) < kernel:
        return trace
    trace_sorted = sorted(trace, key=lambda p: p[0])
    ts = np.array([p[0] for p in trace_sorted])
    vs = np.array([p[1] for p in trace_sorted])

    half = kernel // 2
    med = np.copy(vs)
    for i in range(len(vs)):
        lo = max(0, i - half)
        hi = min(len(vs), i + half + 1)
        med[i] = np.median(vs[lo:hi])

    keep = np.abs(vs - med) <= spike_dev
    return list(zip(ts[keep].tolist(), vs[keep].tolist()))


def despike_single_points(sorted_times, sorted_vals, dev_threshold=1.0):
    """
    Final cleanup pass on the resampled/merged grid: fix isolated single-point
    spikes (a lone sample that deviates sharply from BOTH neighbors, which
    then return to agreeing with each other) by replacing with the local
    linear interpolation. Real signal features span multiple consecutive
    samples (ripples, transients); a true single-point outlier is a residual
    tracking/seeding artifact, most common at trace boundaries where there is
    no established trajectory yet to disambiguate against.
    """
    vals = list(sorted_vals)
    n = len(vals)
    for i in range(1, n - 1):
        left, mid, right = vals[i - 1], vals[i], vals[i + 1]
        if abs(left - right) < dev_threshold and abs(mid - (left + right) / 2) > dev_threshold:
            vals[i] = (left + right) / 2.0
    return vals


def despike_short_runs(sorted_vals, kernel=7, dev_threshold=1.3):
    """
    Broader cleanup pass for short glitch RUNS (a handful of consecutive
    samples that jump away and back), not just single points. The joint
    multi-band assignment tracker occasionally "loses lock" for a couple
    columns during a dense multi-curve crossing and briefly snaps onto an
    incorrect nearby cluster before reacquiring the true curve -- this shows
    up as a short spike-and-return plateau lasting ~1-2 seconds. A rolling
    median filter with a window wider than these glitches (but much
    narrower than genuine multi-second signal features like the calibration
    peak) flags and corrects them without touching real transients.
    """
    from scipy.signal import medfilt
    vals = np.array(sorted_vals)
    if len(vals) < kernel:
        return sorted_vals
    med = medfilt(vals, kernel_size=kernel)
    out = np.where(np.abs(vals - med) > dev_threshold, med, vals)
    return out.tolist()


def truncate_after_gap(trace, gap_thresh_s=5.0, jump_thresh_db=4.0):
    """
    Drop everything from the start of an internal gap onward, but ONLY when
    the value also jumps implausibly across that gap -- a gap alone isn't
    enough to distrust the reacquisition.

    Why both conditions: the joint per-column tracker (extract_band_traces_
    assigned) keeps a short trajectory history to disambiguate crossings,
    capping how far a band's value can jump between adjacent columns. A wide
    gap means that history ran empty (nothing passed the color/saturation
    filters for several consecutive seconds), so the jump-cap no longer
    applies once a match reappears. Confirmed on session 39_87: Beta becomes
    hard to color-match for ~15s in both EEG1 and EEG2 independently, and
    after the gap each image's tracker reacquires onto a DIFFERENT wrong
    band's line -- a persistent mislock (existing despike_short_runs already
    handles brief 1-2s flickers, this is not that). The tell there was a
    large value jump across the gap (~7-13 dB).

    But a wide gap with a SMALL jump across it is a different, benign case --
    confirmed on session 44_87: Beta drops out for ~7s right near EEG2's
    seed column, then reacquires within 1 dB of where it left off. Nothing
    about that is suspicious; truncating it would discard ~45s of otherwise
    good data for no reason. Requiring both a wide gap AND an implausible
    jump (more than reject_outliers' own 3 dB/3s local-deviation budget
    would allow for a jump this size) targets the actual failure mode
    instead of any gap whatsoever. Only truncates ONE band's trace, not the
    whole image -- the other 3 bands are typically unaffected.
    """
    if len(trace) < 2:
        return trace
    trace_sorted = sorted(trace, key=lambda p: p[0])
    for i in range(1, len(trace_sorted)):
        gap = trace_sorted[i][0] - trace_sorted[i - 1][0]
        jump = abs(trace_sorted[i][1] - trace_sorted[i - 1][1])
        if gap > gap_thresh_s and jump > jump_thresh_db:
            return trace_sorted[:i]
    return trace_sorted


def resample_uniform(trace, t_start, t_end, dt):
    """Linearly interpolate a cleaned (time,value) trace onto a uniform grid."""
    if len(trace) < 2:
        return {}
    trace_sorted = sorted(trace, key=lambda p: p[0])
    ts = np.array([p[0] for p in trace_sorted])
    vs = np.array([p[1] for p in trace_sorted])
    ts_unique, idx = np.unique(ts, return_index=True)
    vs_unique = vs[idx]

    grid = np.round(np.arange(t_start, t_end + 1e-9, dt), 2)
    valid = (grid >= ts_unique[0]) & (grid <= ts_unique[-1])
    result = {}
    if valid.sum() > 0:
        vals = np.interp(grid[valid], ts_unique, vs_unique)
        for t, v in zip(grid[valid], vals):
            result[round(float(t), 1)] = float(v)
    return result


def run_extraction(eeg1_path, eeg2_path, eeg1_ticks, eeg2_ticks, db_scale_top,
                    samples_out_path, tenhz_out_path, total_duration=180.0, db_scale_bottom=0.0,
                    gridline_y_range=None):
    """
    Run the full two-image pixel-extraction pipeline for one session.

    eeg1_path/eeg2_path: pass whichever image covers the EARLIER time window
        as eeg1_path and whichever covers the LATER window as eeg2_path --
        based on each image's own tick labels, not its filename. Naming is
        inconsistent across sessions (some datasets' "EEG1" file is actually
        the later-starting image), so always verify by reading the ticks.
    eeg1_ticks / eeg2_ticks: time values (seconds) for each image's x-axis
        tick marks, read visually off the screenshot (e.g. [0,30,60,90,120]
        for ticks labeled 0:00, 0:30, 1:00, 1:30, 2:00).
    db_scale_top / db_scale_bottom: the dB values of the top/bottom
        gridlines, read visually off the y-axis labels -- both vary session
        to session (e.g. session 24_85 uses -1..24, not the usual 0..N).
    """
    calib1 = calibrate_image(eeg1_path, eeg1_ticks, db_scale_top=db_scale_top, db_scale_bottom=db_scale_bottom,
                              gridline_y_range=gridline_y_range)
    calib2 = calibrate_image(eeg2_path, eeg2_ticks, db_scale_top=db_scale_top, db_scale_bottom=db_scale_bottom,
                              gridline_y_range=gridline_y_range)

    x0_1, x1_1 = calib1['plot_x_range']
    x0_2, x1_2 = calib2['plot_x_range']
    t1_start, t1_end = calib1['t_from_x'](x0_1), calib1['t_from_x'](x1_1)
    t2_start, t2_end = calib2['t_from_x'](x0_2), calib2['t_from_x'](x1_2)
    print(f"EEG1 covers t = {t1_start:.1f} to {t1_end:.1f}")
    print(f"EEG2 covers t = {t2_start:.1f} to {t2_end:.1f}")

    # Both images use automatic best-separated-column bidirectional tracking
    # (find_best_seed_column in pixel_color_tracker.py) -- each independently
    # finds the point in ITS OWN image where all 4 bands are most cleanly
    # separated and tracks outward from there. Earlier versions cross-seeded
    # EEG2 from EEG1's value at EEG2's start column and tracked forward only;
    # that failed on session 24_85 because EEG2's own visible window happens
    # to START inside a dense multi-band crossing, so even a correct seed
    # got immediately dragged onto the wrong (Beta's) trajectory within a
    # couple of seconds, before continuity had anything reliable to anchor
    # to. Self-seeded bidirectional tracking sidesteps this by finding its
    # own clean anchor elsewhere in the image and tracking INTO the crossing
    # with established momentum, the same fix that solved the delta/theta
    # merge in session 45.
    traces1_raw = extract_band_traces_assigned(calib1)
    traces2_raw = extract_band_traces_assigned(calib2)

    dt = 0.5

    traces1_clean = {}
    for band in BAND_COLORS:
        cleaned = reject_single_sample_spikes(reject_outliers(traces1_raw[band]))
        truncated = truncate_after_gap(cleaned)
        if len(truncated) < len(cleaned):
            print(f"  WARNING: EEG1 {band} has a >5s tracking gap at t={truncated[-1][0]:.1f} "
                  f"-- discarding {len(cleaned) - len(truncated)} points after it (see "
                  f"truncate_after_gap docstring)")
        traces1_clean[band] = truncated

    # Validation only (no longer used to seed tracking): compare each band's
    # value where the two images overlap. A big mismatch here would suggest
    # one image's tracker locked onto the wrong band somewhere -- worth
    # checking by eye if this prints a large number for any band.
    t2_col0 = calib2['t_from_x'](calib2['plot_x_range'][0])
    for band, trace in traces1_clean.items():
        trace_sorted = sorted(trace, key=lambda p: p[0])
        ts = np.array([p[0] for p in trace_sorted])
        vs = np.array([p[1] for p in trace_sorted])
        if len(ts) >= 2 and ts.min() <= t2_col0 <= ts.max():
            eeg1_val_at_overlap = float(np.interp(t2_col0, ts, vs))
            trace2_sorted = sorted(traces2_raw[band], key=lambda p: p[0])
            if trace2_sorted:
                t2s = np.array([p[0] for p in trace2_sorted])
                v2s = np.array([p[1] for p in trace2_sorted])
                eeg2_val_at_overlap = float(np.interp(t2_col0, t2s, v2s))
                diff = abs(eeg1_val_at_overlap - eeg2_val_at_overlap)
                flag = "  <-- CHECK THIS" if diff > 2.0 else ""
                print(f"  overlap check {band}: EEG1={eeg1_val_at_overlap:.2f} "
                      f"EEG2={eeg2_val_at_overlap:.2f} diff={diff:.2f}{flag}")

    final_samples = {}
    for band in BAND_COLORS:
        t1_clean = traces1_clean[band]
        t2_clean = reject_single_sample_spikes(reject_outliers(traces2_raw[band]))
        t2_clean_truncated = truncate_after_gap(t2_clean)
        if len(t2_clean_truncated) < len(t2_clean):
            print(f"  WARNING: EEG2 {band} has a >5s tracking gap at t={t2_clean_truncated[-1][0]:.1f} "
                  f"-- discarding {len(t2_clean) - len(t2_clean_truncated)} points after it (see "
                  f"truncate_after_gap docstring)")
        t2_clean = t2_clean_truncated

        grid1 = resample_uniform(t1_clean, 0, total_duration, dt)
        grid2 = resample_uniform(t2_clean, 0, total_duration, dt)

        merged = {}
        all_times = sorted(set(grid1.keys()) | set(grid2.keys()))
        for t in all_times:
            v1 = grid1.get(t)
            v2 = grid2.get(t)
            if v1 is not None and v2 is not None:
                merged[t] = (v1 + v2) / 2.0  # both images agree on this time -> average
            elif v1 is not None:
                merged[t] = v1
            else:
                merged[t] = v2

        # final despike passes on the merged grid: single-point spikes first,
        # then short multi-point glitch runs from occasional tracker re-lock
        merged_times = sorted(merged.keys())
        merged_vals = [merged[t] for t in merged_times]
        despiked_vals = despike_single_points(merged_times, merged_vals, dev_threshold=1.0)
        despiked_vals = despike_short_runs(despiked_vals, kernel=7, dev_threshold=1.3)
        merged = dict(zip(merged_times, despiked_vals))

        final_samples[band] = merged
        print(f"{band}: EEG1 grid={len(grid1)} EEG2 grid={len(grid2)} merged={len(merged)}")

    # Save the 0.5s sampled data (the actual "ADC output")
    out_samples = {band: {str(t): v for t, v in sorted(vals.items())}
                    for band, vals in final_samples.items()}
    with open(samples_out_path, 'w') as f:
        json.dump(out_samples, f, indent=2)
    print(f"Saved 0.5s samples: {samples_out_path}")

    # Interpolate to 10 Hz for plotting (linear interpolation between real extracted samples only)
    out_10hz = {}
    for band, vals in final_samples.items():
        ts = np.array(sorted(vals.keys()))
        vs = np.array([vals[t] for t in ts])
        grid = np.round(np.arange(0, total_duration + 0.001, 0.1), 1)
        valid = (grid >= ts.min()) & (grid <= ts.max())
        interp_vals = np.interp(grid[valid], ts, vs)
        out_10hz[band] = {str(round(t, 1)): float(v) for t, v in zip(grid[valid], interp_vals)}

    with open(tenhz_out_path, 'w') as f:
        json.dump(out_10hz, f, indent=2)
    print(f"Saved 10 Hz interpolated: {tenhz_out_path}")


def main():
    run_extraction(
        eeg1_path=EEG1_PATH,
        eeg2_path=EEG2_PATH,
        eeg1_ticks=[0, 30, 60, 90, 120],
        eeg2_ticks=[60, 90, 120, 150, 180],
        db_scale_top=19,
        samples_out_path="C:/Users/PC/eric/IH-SYNC/Claude_RV+Design_Project/System_ID_Tools/data/session_45_pixel_extracted_0p5s.json",
        tenhz_out_path="C:/Users/PC/eric/IH-SYNC/Claude_RV+Design_Project/System_ID_Tools/data/session_45_pixel_extracted_10hz.json",
    )


if __name__ == "__main__":
    main()
