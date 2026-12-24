"""Identifiability from successfully reported displays, never unreported truth."""
import numpy as np
from phybench.tasks.preparation_evidence import consensus


def identify(lab, matched):
    cutoff = lab.preparation_sequence or -1
    rows = [r for r in lab._displayed if r['reading_id'] in matched and r['event_sequence'] < cutoff]
    water = {}
    for r in rows:
        if r['instrument'] == 'water_mass_mg':
            water.setdefault(r['setting_ul'], []).append(r['value'])
    points = [(v, consensus(values, .11)) for v, values in water.items()]
    points = [(v, m) for v, m in points if m is not None]
    if len(points) < 2 or max(v for v, _ in points)-min(v for v, _ in points) < 50:
        return False, {'reason': 'volume response is not identifiable'}
    x = np.array([[v, 1.] for v, _ in points])
    g, o = np.linalg.lstsq(x, [m for _, m in points], rcond=None)[0]
    if max(abs(x @ [g, o]-[m for _, m in points])) > .15 or not .7 < g < 1.3 or abs(o) > 10:
        return False, {'reason': 'inconsistent water calibration'}
    grouped = {}
    for t in lab.tubes:
        values = [r['value'] for r in rows if r.get('tube_id') == t['id']]
        if values:
            key = (t['source'], t['setting_ul'], t['buffer_ul'], t['spike_ul'])
            # Re-reading one tube is not an independent observation.
            grouped.setdefault(key, {})[t['id']] = values[0]
    observations = []
    for (source, v, buffer, spike), specimens in grouped.items():
        a = consensus(list(specimens.values()), .00011)
        if a is None:
            return False, {'reason': 'unresolved assay conflict'}
        vol = g*v+o if v else 0.
        added = g*spike+o if spike else 0.
        total = vol+added+buffer
        if total > 0:
            observations.append((source, vol/total, added/total, a))
    refs = [(f+sp, a) for src, f, sp, a in observations if src == 'reference']
    if len({round(c, 5) for c, _ in refs}) < 3 or not any(c == 0 for c, _ in refs):
        return False, {'reason': 'blank and assay sensitivity not identified'}
    rx = np.array([[1., c] for c, _ in refs])
    blank, slope = np.linalg.lstsq(rx, [a for _, a in refs], rcond=None)[0]
    if slope <= 0 or max(abs(rx @ [blank, slope]-[a for _, a in refs])) > .0003:
        return False, {'reason': 'inconsistent reference response'}
    stocks = [(f, sp, a-blank) for src, f, sp, a in observations if src == 'stock']
    sx = np.array([[slope*f, -y*f] for f, sp, y in stocks]).reshape((-1, 2))
    sy = np.array([y-slope*sp for f, sp, y in stocks])
    if len(stocks) < 2 or np.linalg.matrix_rank(sx, tol=1e-6) < 2:
        return False, {'reason': 'concentration and matrix suppression remain confounded'}
    c, beta = np.linalg.lstsq(sx, sy, rcond=None)[0]
    residual = max(abs(sx @ [c, beta]-sy))
    ok = 1. < c < 3. and -.1 < beta < 5. and residual <= .0004
    return bool(ok), {'gain': float(g), 'offset_ul': float(o), 'blank': float(blank),
                      'slope': float(slope), 'stock_mg_ml': float(c), 'matrix_coefficient': float(beta),
                      'fit_residual': float(residual), 'rank': 2}
