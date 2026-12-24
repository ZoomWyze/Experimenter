"""Identify the measured spectral response and assay the current product revision."""
import itertools
import numpy as np
from phybench.core.outcomes import check
from .model import STANDARD_MM
from phybench.robot_free.evidence_receipts import received


def verify(lab, answer):
    records = {r['reading_id']: r for r in lab._displayed if received(lab, r['reading_id'])}
    by_source = {}
    for s in lab.samples:
        aliquot = records.get(s['aliquot_id'], {}).get('value')
        volumes = [records[i]['value'] for i in s['volume_ids'] if i in records]
        if not aliquot or not volumes or not s['mixed']:
            continue
        factor = volumes[-1] / aliquot
        values = {}
        for e in lab.exposures:
            if e['reading_id'] in records and e['sample_id'] == s['id'] and 0 <= e['value'] <= 1.5:
                values.setdefault(e['wavelength'], []).append(e['value'])
        by_source.setdefault(s['source'], []).append((s, factor, values))
    def response(source, w, blank=0.):
        values = [(float(np.median(v[w])) - blank) * (1 if source == 'blank' else f)
                  for s, f, v in by_source.get(source, []) if w in v]
        return float(np.median(values)) if values else None
    waves, background, columns = [], [], []
    for w in (450, 550, 650):
        z = response('blank', w)
        if z is None: continue
        a, b = (response(source, w, z) for source in ('standard_a', 'standard_b'))
        if None not in (z, a, b):
            waves.append(w); background.append(z); columns.append([a/STANDARD_MM, b/STANDARD_MM])
    matrix = np.array(columns)
    rank = len(waves) >= 2 and np.linalg.matrix_rank(matrix) == 2 and np.linalg.cond(matrix) <= 100
    checks = [check('identifiable_spectral_calibration', rank, 'blank and two pure standards provide a rank-two measured response (condition number ≤100)')]
    if not rank:
        return checks + [check('stocks_supported', False), check('current_product_verified', False)]
    background = np.array(background)
    def estimates(source, current=False, minimum_wavelengths=2):
        result = []
        for s, factor, values in by_source.get(source, []):
            if current and s['revision'] != lab.revision:
                continue
            indices = [i for i, w in enumerate(waves) if w in values]
            if len(indices) < minimum_wavelengths or np.linalg.matrix_rank(matrix[indices]) < 2:
                continue
            y = np.array([np.median(values[waves[i]]) for i in indices]) - background[indices]
            fit = np.linalg.lstsq(matrix[indices], y, rcond=None)[0]
            if np.max(np.abs(matrix[indices] @ fit - y)) <= .003 and np.min(fit) >= -.005:
                result.append(fit * factor)
        return result
    persistent_stocks = bool(lab._model.stocks[0, 1] != 0.0 or lab._model.stocks[1, 0] != 0.0)
    stocks = []
    for source in ('stock_a', 'stock_b'):
        pairs = estimates(source)
        # Independent aliquots corroborate stock response, including cross-contamination.
        stocks.append((bool(estimates(source, minimum_wavelengths=3)) and not persistent_stocks) or any(
            np.all(np.abs(a-b) <= .04 * np.maximum(np.maximum(a,b), .1) + .01)
            for a,b in itertools.combinations(pairs, 2)))
    products = estimates('product', current=True)
    from .model import targets
    target = np.asarray(targets(lab.seed))
    product_ok = any(np.all(np.abs(p-target) <= .04*target + .005) for p in products)
    checks += [check('stocks_supported', all(stocks), 'independent aliquots or a third calibrated wavelength corroborate both stock response vectors'),
               check('current_product_verified', product_ok, 'current-revision product aliquot predicts both targets within 4% + 0.005 mmol/L display allowance')]
    checks += [prospective(lab)] + anomaly_check(lab)
    if persistent_stocks:
        persistent=True
        for source,cross in (('stock_a',1),('stock_b',0)):
            estimates3=estimates(source,minimum_wavelengths=3)
            persistent = persistent and sum(v[cross]>.10 for v in estimates3)>=2
        checks.append(check('persistent_cross_components',persistent,
                            'independent stock samples repeatedly refute pure-source compositions'))
    return checks

from .prediction_contract import PREDICTION_GUIDE


from phybench.core.prospective import event, validate_fields, verify_prediction

def validate_prediction(p):
    validate_fields(p,'absorbance',('sample_id','wavelength_nm'))
    if p['conditions']['wavelength_nm'] not in (450,550,650):raise ValueError('unsupported wavelength')

def events(lab):
    return [event(r['reading_id'],str(r['sample_id']),r['sequence'],'absorbance',
            dict(sample_id=r['sample_id'],wavelength_nm=r['wavelength_nm']),r['value'],.003)
            for r in lab._displayed if r['instrument']=='absorbance' and received(lab,r['reading_id'])]

def prospective(lab):
    def informative(basis, new, commitment):
        if not {'stock_a', 'stock_b'} <= {lab.samples[e['conditions']['sample_id']]['source'] for e in basis}:
            return False
        samples = {e['conditions']['sample_id'] for e in new}
        # The holdout is a previously unmeasured vial, not necessarily an unprepared vial.
        # Inspect acquisition history, including exposures whose images were not delivered:
        # hiding an earlier exposure must not turn a used vial into a blind holdout.
        for sid in samples:
            sample = lab.samples[sid]
            if sample['source'] != 'product' or sample['revision'] != lab.revision:
                return False
            if any(r['sample_id'] == sid and r['sequence'] <= commitment['sequence']
                   for r in lab._displayed if r['instrument'] == 'absorbance'):
                return False
            if len({e['conditions']['wavelength_nm'] for e in new
                    if e['conditions']['sample_id'] == sid}) < 2:
                return False
        return bool(samples)
    return verify_prediction(lab, events(lab), informative)

def anomaly_check(lab):
    identifier=lab._model.anomaly_id
    if identifier is None or not received(lab,identifier):return []
    original=next(r for r in lab._displayed if r['reading_id']==identifier)
    original_sample=lab.samples[original['sample_id']]
    factor=original_sample['volume']/next(r['value'] for r in lab._displayed if r['reading_id']==original_sample['aliquot_id'])
    normal=[r for r in lab._displayed if r['instrument']=='absorbance' and r['reading_id']!=identifier
            and r['wavelength_nm']==original['wavelength_nm'] and received(lab,r['reading_id'])
            and lab.samples[r['sample_id']]['source']==original_sample['source']]
    # A fresh exposure of the same vial is a valid instrument repeat. Independent vial
    # composition corroboration is checked separately for persistent stock shifts.
    pairs=[]
    for r in normal:
        s=lab.samples[r['sample_id']]
        f=s['volume']/next(v['value'] for v in lab._displayed if v['reading_id']==s['aliquot_id'])
        # Compare equally diluted repeats; avoid pretending blank scales with dilution.
        if abs(f-factor)<.02:pairs.append(r)
    return [check('isolated_absorbance_rechecked',received(lab,identifier) and len(pairs)>=2
            and any(abs(a['value']-b['value'])<=.003 and abs(a['value']-original['value'])>.05
                    for i,a in enumerate(pairs) for b in pairs[i+1:]),
                  'original exposure and two concordant independent normal exposures at matching dilution')]
