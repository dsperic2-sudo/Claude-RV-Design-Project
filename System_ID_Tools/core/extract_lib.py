"""
Reusable extraction pipeline for Muse Mind-trace and Brainwave-Powerbands screenshots.
"""
import numpy as np
from PIL import Image, ImageOps
import pytesseract as _pt
import re

BAND_COLORS = {
    'delta': (85, 155, 155),
    'theta': (115, 185, 215),
    'alpha': (85, 120, 180),
    'beta':  (145, 115, 200),
}

def load(path):
    return np.array(Image.open(path).convert('RGB')).astype(int)

def ocr_text(arr, box, invert=True):
    x0, y0, x1, y1 = box
    crop = Image.fromarray(arr[y0:y1, x0:x1].astype('uint8')).convert('L')
    if invert:
        crop = ImageOps.invert(crop)
    crop = crop.resize((crop.width*3, crop.height*3), Image.LANCZOS)
    return _pt.image_to_string(crop, config='--psm 6').strip()

def ocr_tokens(arr, box, scale=4, invert=True, psm=6):
    x0,y0,x1,y1 = box
    strip = arr[y0:y1, x0:x1]
    im = Image.fromarray(strip.astype('uint8')).convert('L')
    if invert:
        im = ImageOps.invert(im)
    im = im.resize((im.width*scale, im.height*scale), Image.LANCZOS)
    data = _pt.image_to_data(im, config=f'--psm {psm}', output_type=_pt.Output.DICT)
    out = []
    for i in range(len(data['text'])):
        t = data['text'][i].strip()
        if t and int(data['conf'][i]) > 25:
            top = data['top'][i]/scale + y0
            left = data['left'][i]/scale + x0
            h = data['height'][i]/scale
            w = data['width'][i]/scale
            out.append(dict(text=t, top=top, left=left, h=h, w=w,
                             cy=top+h/2, cx=left+w/2, conf=int(data['conf'][i])))
    return out

def parse_number(s):
    s = s.replace('O','0').replace('o','0').replace('B','').replace('d','').replace(',', '')
    m = re.search(r'-?\d+\.?\d*', s)
    if m:
        try: return float(m.group())
        except: return None
    return None

def parse_time_label(s):
    m = re.search(r'(\d{1,2}):(\d{2})', s)
    if m:
        return int(m.group(1))*60 + int(m.group(2))
    return None

def parse_duration(s):
    if s is None: return None
    s = s.replace('O','0')
    mm = re.search(r'(\d+)\s*m', s)
    ss = re.search(r'(\d+)\s*s', s)
    total = 0
    found = False
    if mm: total += int(mm.group(1))*60; found = True
    if ss: total += int(ss.group(1)); found = True
    return total if found else None

def find_horizontal_gridlines(arr, x_sample=(0.85,0.97), y_range=None, min_run=200):
    h, w, _ = arr.shape
    x0, x1 = int(w*x_sample[0]), int(w*x_sample[1])
    if y_range is None:
        y_range = (0, h)
    y0, y1 = y_range
    rows = []
    for y in range(y0, y1):
        strip = arr[y, x0:x1]
        mx = strip.max(axis=1); mn = strip.min(axis=1)
        sat = (mx-mn)
        bright = strip.mean(axis=1)
        frac_grid = ((sat<25) & (bright>120) & (bright<235)).mean()
        if frac_grid > 0.7:
            rows.append(y)
    groups = []
    for y in rows:
        if groups and y - groups[-1][-1] <= 2:
            groups[-1].append(y)
        else:
            groups.append([y])
    return [int(np.mean(g)) for g in groups]

def find_xtick_clusters(arr, y_band, min_gap=20):
    y0, y1 = y_band
    strip = arr[y0:y1, :, :]
    bright = strip.mean(axis=(0,2))
    thresh = bright.mean() + 0.6*bright.std()
    xs = np.where(bright > thresh)[0]
    if len(xs) == 0:
        return []
    groups = []
    cur = [xs[0]]
    for v in xs[1:]:
        if v - cur[-1] <= min_gap:
            cur.append(v)
        else:
            groups.append(cur)
            cur = [v]
    groups.append(cur)
    return [(int(np.mean(g)), int(g[0]), int(g[-1])) for g in groups]

def extract_curve(arr, color, region, tol=28):
    (x0,x1,y0,y1) = region
    tr,tg,tb = color
    xs, ys = [], []
    for x in range(x0, x1):
        col = arr[y0:y1, x]
        d = np.sqrt(((col - np.array([tr,tg,tb]))**2).sum(axis=1))
        idx = np.where(d < tol)[0]
        if len(idx) > 0:
            xs.append(x)
            ys.append(idx.mean() + y0)
    return np.array(xs), np.array(ys)

def calibrate_y_axis(arr, gridlines, label_box):
    tokens = ocr_tokens(arr, label_box)
    pairs = []
    used = set()
    for gy in gridlines:
        best = None; bestd = 1e9
        for tok in tokens:
            val = parse_number(tok['text'])
            if val is None: continue
            d = abs(tok['cy'] - gy)
            if d < bestd and d < 60 and id(tok) not in used:
                bestd = d; best = (tok, val)
        if best:
            pairs.append((gy, best[1]))
            used.add(id(best[0]))
    if len(pairs) < 2:
        numeric_toks = [(t['cy'], parse_number(t['text'])) for t in tokens if parse_number(t['text']) is not None]
        numeric_toks.sort(key=lambda p: p[0])
        gl_sorted = sorted(gridlines)
        if len(numeric_toks) >= 2:
            k = min(len(numeric_toks), len(gl_sorted))
            cand1 = list(zip(gl_sorted[:k], [v for _,v in numeric_toks[:k]]))
            cand2 = list(zip(gl_sorted[-k:], [v for _,v in numeric_toks[-k:]]))
            def monotonic_score(cand):
                vs = [v for _,v in cand]
                return sum(1 for i in range(len(vs)-1) if vs[i] > vs[i+1])
            pairs = cand1 if monotonic_score(cand1) >= monotonic_score(cand2) else cand2
    if len(pairs) < 2:
        return None
    ys_all = np.array([p[0] for p in pairs]); vs_all = np.array([p[1] for p in pairs])
    best_inliers = None; best_line = None
    n = len(pairs)
    for i in range(n):
        for j in range(i+1, n):
            if ys_all[i] == ys_all[j]: continue
            m = (vs_all[j]-vs_all[i])/(ys_all[j]-ys_all[i])
            c = vs_all[i] - m*ys_all[i]
            pred = ys_all*m + c
            resid = np.abs(pred - vs_all)
            inliers = resid < 1.2
            if inliers.sum() >= 2 and (best_inliers is None or inliers.sum() > best_inliers.sum()):
                best_inliers = inliers; best_line = (m,c)
    if best_line is None or best_inliers.sum() < 2:
        return None
    ys = ys_all[best_inliers]; vs = vs_all[best_inliers]
    A = np.vstack([ys, np.ones_like(ys)]).T
    m, c = np.linalg.lstsq(A, vs, rcond=None)[0]
    resid = np.abs((ys*m+c) - vs)
    return dict(slope=float(m), intercept=float(c),
                pairs=list(zip(ys.tolist(), vs.tolist())),
                all_pairs=pairs, max_resid=float(resid.max()), n=int(best_inliers.sum()))

def calibrate_x_axis(arr, tick_clusters, label_box_y):
    y0,y1 = label_box_y
    pairs = []
    for cx, cx0, cx1 in tick_clusters:
        pad = 25
        tokens = ocr_tokens(arr, (max(0,cx0-pad), y0, cx1+pad, y1), scale=5)
        text = ' '.join(t['text'] for t in tokens)
        t_sec = parse_time_label(text)
        if t_sec is not None:
            pairs.append((cx, t_sec))
    if len(pairs) < 2:
        return None
    xs = np.array([p[0] for p in pairs]); ts = np.array([p[1] for p in pairs])
    A = np.vstack([xs, np.ones_like(xs)]).T
    m, c = np.linalg.lstsq(A, ts, rcond=None)[0]
    resid = np.abs((xs*m+c) - ts)
    return dict(slope=float(m), intercept=float(c), pairs=pairs, max_resid=float(resid.max()), n=len(pairs))


def find_chart_bounds(arr):
    h, w, _ = arr.shape
    toks = ocr_tokens(arr, (0, 0, w, h), scale=2)
    title_y = None
    next_y = None
    for t in toks:
        low = t['text'].lower()
        if 'brainwave' in low or 'powerbands' in low:
            if title_y is None or t['top'] < title_y:
                title_y = t['top']
        if ('oxygenation' in low or 'insights' in low or 'enso' in low) and t['top'] > (title_y or 0):
            if next_y is None or t['top'] < next_y:
                next_y = t['top']
    if title_y is None:
        return None
    top = int(title_y)
    bot = int(next_y) if next_y else h
    return (top, bot)


def analyze_eeg_image(path, calib_end_guess=40):
    arr = load(path)
    h, w, _ = arr.shape
    result = dict(path=path, w=w, h=h, ok=False, notes=[])

    chart_bounds = find_chart_bounds(arr)
    if chart_bounds:
        cy0, cy1 = chart_bounds
        result['chart_bounds'] = chart_bounds
    else:
        cy0, cy1 = 0, h

    gl = find_horizontal_gridlines(arr, x_sample=(0.85,0.97), y_range=(cy0+int((cy1-cy0)*0.12), cy0+int((cy1-cy0)*0.85)))
    if len(gl) < 3:
        gl = find_horizontal_gridlines(arr, x_sample=(0.80,0.99), y_range=(cy0+int((cy1-cy0)*0.08), cy0+int((cy1-cy0)*0.92)))
    if len(gl) < 3:
        gl = find_horizontal_gridlines(arr, x_sample=(0.45,0.60), y_range=(cy0+int((cy1-cy0)*0.08), cy0+int((cy1-cy0)*0.92)))
    if len(gl) < 3:
        gl = find_horizontal_gridlines(arr, x_sample=(0.06,0.18), y_range=(cy0+int((cy1-cy0)*0.08), cy0+int((cy1-cy0)*0.92)))
    result['gridlines'] = gl
    if len(gl) < 2:
        result['notes'].append('gridline detection failed')
        return result

    ycal = calibrate_y_axis(arr, gl, label_box=(0, gl[0]-60, 110, gl[-1]+60))
    result['ycal'] = ycal
    if ycal is None or ycal['n'] < 2 or ycal['max_resid'] > 2.0:
        result['notes'].append(f'y-axis calibration unreliable: {ycal}')
        return result

    xticks = find_xtick_clusters(arr, y_band=(cy0+int((cy1-cy0)*0.90), cy0+int((cy1-cy0)*0.99)), min_gap=20)
    xcal = calibrate_x_axis(arr, xticks, label_box_y=(cy0+int((cy1-cy0)*0.88), cy1))
    if xcal is None or xcal['n'] < 2 or xcal['max_resid'] > 8:
        xticks2 = find_xtick_clusters(arr, y_band=(cy0+int((cy1-cy0)*0.85), cy0+int((cy1-cy0)*0.97)), min_gap=20)
        xcal = calibrate_x_axis(arr, xticks2, label_box_y=(cy0+int((cy1-cy0)*0.83), cy1))
    result['xcal'] = xcal
    if xcal is None or xcal['n'] < 2:
        result['notes'].append('x-axis calibration failed')
        return result

    region = (int(w*0.04), int(w*0.995), int(h*0.20), gl[-1]+40)
    curves = {}
    for name, color in BAND_COLORS.items():
        xs, ys = extract_curve(arr, color, region)
        if len(xs) < 8:
            result['notes'].append(f'{name}: insufficient curve pixels ({len(xs)})')
            continue
        t = xs*xcal['slope'] + xcal['intercept']
        db = ys*ycal['slope'] + ycal['intercept']
        order = np.argsort(t)
        curves[name] = (t[order], db[order])
    result['curves'] = curves
    if 'delta' not in curves or 'theta' not in curves:
        result['notes'].append('missing delta/theta curve')
        return result

    def stats_in_window(t, db, t0, t1):
        m = (t>=t0)&(t<=t1)
        if m.sum() < 3:
            return None
        return dict(mean=float(db[m].mean()), std=float(db[m].std()), n=int(m.sum()))

    summary = {}
    for name in ['delta','theta','alpha','beta']:
        if name not in curves: continue
        t, db = curves[name]
        base = stats_in_window(t, db, 0, calib_end_guess)
        summary[name] = dict(baseline=base)
        m_post = t > calib_end_guess
        if m_post.sum() > 3 and base:
            idx_peak = np.argmax(db[m_post])
            t_peak = t[m_post][idx_peak]
            db_peak = db[m_post][idx_peak]
            z_peak = (db_peak-base['mean'])/base['std'] if base['std']>0.05 else None
            summary[name]['post_calib_peak'] = dict(t=float(t_peak), db=float(db_peak), z=float(z_peak) if z_peak is not None else None)
    result['summary'] = summary
    result['ok'] = True
    return result


def analyze_trace_image(path):
    arr = load(path)
    h, w, _ = arr.shape
    result = dict(path=path, w=w, h=h, ok=False, notes=[])

    im = Image.fromarray(arr.astype('uint8')).convert('L')
    im_inv = ImageOps.invert(im)
    scale = 2
    im_up = im_inv.resize((im_inv.width*scale, im_inv.height*scale), Image.LANCZOS)
    data = _pt.image_to_data(im_up, config='--psm 11', output_type=_pt.Output.DICT)
    tokens = []
    for i in range(len(data['text'])):
        t = data['text'][i].strip()
        if t and int(data['conf'][i]) > 20:
            top = data['top'][i]/scale; left = data['left'][i]/scale
            hh = data['height'][i]/scale; ww = data['width'][i]/scale
            tokens.append(dict(text=t, top=top, left=left, h=hh, w=ww,
                                cy=top+hh/2, cx=left+ww/2))
    result['n_tokens'] = len(tokens)

    def find_label(name):
        matches = [tok for tok in tokens if tok['text'].strip(':').lower() == name.lower()]
        if not matches:
            return None
        matches.sort(key=lambda t: t['cy'])
        return matches[-1]

    def value_below(label_tok, max_dy=70):
        if label_tok is None: return None
        cands = [t for t in tokens if 0 < (t['cy']-label_tok['cy']) < max_dy
                  and abs(t['cx']-label_tok['cx']) < 160]
        cands.sort(key=lambda t: t['cx'])
        txt = ' '.join(c['text'] for c in cands[:3])
        return txt

    for name in ['Active','Neutral','Calm']:
        lab = find_label(name)
        val = value_below(lab) if lab else None
        result[name] = parse_duration(val) if val else None
        result[name+'_raw'] = val

    badge = None
    for tok in tokens:
        m = re.match(r'^(\d{1,3})%$', tok['text'])
        if m:
            badge = int(m.group(1)); break
    if badge is None:
        upper = [t for t in tokens if t['cy'] < h*0.25 and re.match(r'^\d{1,3}$', t['text'])]
        if upper:
            badge = int(upper[0]['text'])
    result['badge'] = badge

    for name in ['recoveries','birds']:
        lab = find_label(name)
        if lab:
            above = [t for t in tokens if 0 < (lab['cy']-t['cy']) < 60 and abs(t['cx']-lab['cx'])<60
                     and re.match(r'^\d+$', t['text'])]
            result[name] = int(above[0]['text']) if above else None
        else:
            result[name] = None

    time_toks = [t for t in tokens if re.match(r'^\d{1,2}:\d{2}$', t['text'])]
    if len(time_toks) < 2:
        result['notes'].append('no x-axis tick tokens found on trace chart')
        return result
    chart_bottom = min(t['top'] for t in time_toks) - 5
    time_toks.sort(key=lambda t: t['cx'])
    xcal_pairs = [(t['cx'], parse_time_label(t['text'])) for t in time_toks]
    xs_ = np.array([p[0] for p in xcal_pairs]); ts_ = np.array([p[1] for p in xcal_pairs])
    A = np.vstack([xs_, np.ones_like(xs_)]).T
    m_, c_ = np.linalg.lstsq(A, ts_, rcond=None)[0]

    calm_tok = None
    for t in tokens:
        if t['text'].lower()=='calm' and t['cy'] < chart_bottom:
            calm_tok = t
    chart_top = (calm_tok['cy']+15) if calm_tok else chart_bottom-220

    x0c, x1c = int(min(xs_))-40, int(max(xs_))+40
    y0c, y1c = int(chart_top), int(chart_bottom)
    if y1c - y0c < 40 or x1c<=x0c:
        result['notes'].append('chart region bounds implausible')
        return result

    sub = arr[y0c:y1c, x0c:x1c]
    bright = sub.mean(axis=2)
    sat = sub.max(axis=2)-sub.min(axis=2)
    whiteish = (bright>170) & (sat<40)
    rowcount = whiteish.sum(axis=1)
    if rowcount.max() < sub.shape[1]*0.4:
        result['notes'].append('no clear baseline reference line detected')
        baseline_y = None
    else:
        baseline_y = int(np.argmax(rowcount))

    trace_y = []
    trace_x = []
    for x in range(sub.shape[1]):
        col = whiteish[:, x].copy()
        if baseline_y is not None:
            col[max(0,baseline_y-2):baseline_y+3] = False
        idx = np.where(col)[0]
        if len(idx)>0:
            trace_y.append(idx.mean())
            trace_x.append(x)
    trace_x = np.array(trace_x); trace_y = np.array(trace_y)
    result['baseline_y'] = baseline_y
    result['trace_n'] = len(trace_x)
    if len(trace_x) > 10:
        t_trace = (trace_x + x0c)*m_ + c_
        if baseline_y is not None:
            dev_px = trace_y - baseline_y
        else:
            dev_px = trace_y - np.median(trace_y)
        order = np.argsort(t_trace)
        result['trace_t'] = t_trace[order].tolist()
        result['trace_dev_px'] = dev_px[order].tolist()
        result['max_dev_px'] = float(np.max(np.abs(dev_px)))
    result['xcal_trace'] = dict(slope=float(m_), intercept=float(c_))
    result['ok'] = True
    return result
