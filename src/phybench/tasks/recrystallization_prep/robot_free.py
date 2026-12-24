"""Temperature scouting, sacrificial trials, and mass-conserving crystallization."""
from __future__ import annotations
import copy
import math
import statistics
from phybench.robot_free.preparation_outcomes import number
from .model import RecrystallizationPrepModel, SOLVENTS, SOLVENT_DENSITY, LEVELS, DisplayFault
from .evaluator import evaluate_episode
from phybench.robot_free.preparation_outcomes import PreparationLab
from .contract import INSTRUMENT_HELP

VISUAL_VIEWS = ('overview', 'balance', 'thermometer', 'melting_point', 'chromatography')

class RecrystallizationPrepLab(PreparationLab):
    def private_measurement_targets(self):
        from .measurement_targets import private_measurement_targets
        return private_measurement_targets(self)

    difficulties = LEVELS
    task_id = 'recrystallization_prep'
    views = VISUAL_VIEWS
    instrument_views = VISUAL_VIEWS[1:]
    operations = ('prepare_probe', 'set_probe_temperature', 'take_saturated_sample', 'evaporate_sample',
                  'weigh_sample', 'load_batch', 'add_solvent', 'heat_batch', 'hot_filter', 'cool_batch',
                  'collect_crystals', 'wash_crystals', 'dry_crystals', 'weigh_product',
                  'take_product_sample', 'measure_melting_range', 'assay_purity', 'assay_residual_solvent')
    measurement_units = {'residue_mass_g': 'g', 'temperature_c': 'C', 'product_mass_g': 'g',
                         'melting_onset_c': 'C', 'melting_clear_c': 'C', 'purity_fraction': 'fraction', 'headspace_area':'area', 'residual_solvent_fraction':'fraction'}
    measurement_views = {'residue_mass_g': 'balance', 'temperature_c': 'thermometer', 'product_mass_g': 'balance',
                         'melting_onset_c': 'melting_point', 'melting_clear_c': 'melting_point', 'purity_fraction': 'chromatography', 'headspace_area':'chromatography', 'residual_solvent_fraction':'chromatography'}

    def __init__(self, *, seed, output_dir, difficulty=None):
        super().__init__(seed=seed, output_dir=output_dir, difficulty=difficulty)
        self._model = RecrystallizationPrepModel(seed=seed, difficulty=self.difficulty)
        self.probes, self.residues, self.batches, self.samples = [], [], [], []
        self.feed_remaining = 2.
        self.weigh_count = 0
        self.solvent_used = 0.
        self._fault = DisplayFault(seed, self.difficulty in ('L2','L4'))

    def _record(self, instrument, value, unit, **condition):
        return super()._record(instrument, value, unit, event_sequence=self._sequence, **condition)

    def public_setup(self):
        return copy.deepcopy(INSTRUMENT_HELP)

    def _get(self, items, index, name):
        if type(index) is not int or not 0 <= index < len(items):
            raise ValueError('unknown ' + name)
        return items[index]

    def prepare_probe(self, solvent):
        def action():
            if solvent not in SOLVENTS:
                raise ValueError('unknown solvent')
            p = {'id': len(self.probes), 'solvent': solvent, 'temperature': 20.}
            self.probes.append(p)
            return {'probe_id': p['id']}
        return self._operation('prepare_probe', {'solvent': solvent}, action)

    def set_probe_temperature(self, probe_id, temperature_c):
        def action():
            p = self._get(self.probes, probe_id, 'probe_id')
            t = number(temperature_c, 20, 60, 'temperature_c')
            p['temperature'] = t
            specimen = (probe_id, self._sequence)
            value = self._fault.value('temperature', specimen, (p['solvent'], t), t, 4.)
            row = self._record('temperature_c', round(value, 1), 'C', probe_id=probe_id)
            self._fault.record('temperature', specimen, row)
        return self._operation('set_probe_temperature', {'probe_id': probe_id, 'temperature_c': temperature_c}, action)

    def take_saturated_sample(self, probe_id):
        def action():
            p = self._get(self.probes, probe_id, 'probe_id')
            sample = {'id': len(self.residues), 'probe_id': probe_id, 'solvent': p['solvent'],
                      'temperature': p['temperature'], 'mass': self._model.solubility(p['solvent'], p['temperature']),
                      'sample_sequence': self._sequence, 'dry': False, 'readings': []}
            self.residues.append(sample)
            return {'residue_id': sample['id']}
        return self._operation('take_saturated_sample', {'probe_id': probe_id}, action)

    def evaporate_sample(self, residue_id):
        def action():
            s = self._get(self.residues, residue_id, 'residue_id')
            s['dry'] = True
        return self._operation('evaporate_sample', {'residue_id': residue_id}, action)

    def weigh_sample(self, residue_id):
        def action():
            s = self._get(self.residues, residue_id, 'residue_id')
            if not s['dry']:
                raise ValueError('evaporate the saturated sample before weighing')
            value = self._fault.value('residue', residue_id, (s['solvent'], s['temperature']), s['mass'], .04)
            self.weigh_count += 1
            row = self._record('residue_mass_g', round(value, 4), 'g', residue_id=residue_id)
            s['readings'].append(row['reading_id'])
            self._fault.record('residue', residue_id, row)
        return self._operation('weigh_sample', {'residue_id': residue_id}, action)

    def load_batch(self, feed_mass_g, solvent):
        def action():
            mass = number(feed_mass_g, .05, 2., 'feed_mass_g')
            if solvent not in SOLVENTS or mass > self.feed_remaining + 1e-9:
                raise ValueError('unknown solvent or insufficient feed')
            mass=min(mass,self.feed_remaining)
            b = {'id': len(self.batches), 'feed_mass': mass, 'solvent': solvent, 'volume': 0.,
                 'target': mass * self._model.target_fraction, 'impurity': mass * (1 - self._model.target_fraction),
                 'temperature': 20., 'phase': 'loaded', 'washed': False, 'dry_minutes': 0., 'residual_solvent_g': 0.,
                 'load_sequence': self._sequence, 'revision': 0, 'product_readings': [], 'waste_target': 0., 'waste_impurity': 0.,
                 'solvent_added_g': 0., 'liquid_solvent_g': 0., 'waste_solvent_g': 0., 'evaporated_solvent_g': 0.}
            self.feed_remaining = max(0., self.feed_remaining - mass)
            self.batches.append(b)
            return {'batch_id': b['id']}
        return self._operation('load_batch', {'feed_mass_g': feed_mass_g, 'solvent': solvent}, action)

    def add_solvent(self, batch_id, volume_ml):
        def action():
            b = self._get(self.batches, batch_id, 'batch_id')
            v = number(volume_ml, .01, 50., 'volume_ml')
            if b['phase'] not in ('loaded', 'heated') or b['volume'] + v > 50:
                raise ValueError('add solvent before hot filtration; capacity is 50 mL')
            if self.solvent_used + v > 18 + 1e-9:
                raise ValueError('total solvent budget is 18 mL')
            self.solvent_used += v
            mass=v*SOLVENT_DENSITY[b['solvent']]
            b['solvent_added_g']+=mass;b['liquid_solvent_g']+=mass
            b['volume'] += v
            b['phase'] = 'loaded'
            b['revision']+=1
        return self._operation('add_solvent', {'batch_id': batch_id, 'volume_ml': volume_ml}, action)

    def heat_batch(self, batch_id, temperature_c):
        def action():
            b = self._get(self.batches, batch_id, 'batch_id')
            t = number(temperature_c, 20, 60, 'temperature_c')
            if b['phase'] not in ('loaded', 'heated') or b['volume'] <= 0:
                raise ValueError('load feed and solvent before heating')
            b['temperature'] = t
            b['hot_temperature'] = t
            b['phase'] = 'heated'
            self._record('temperature_c', round(t, 1), 'C', batch_id=batch_id)
            return {'appearance': 'clear target solution with filterable impurity' if b['volume'] * self._model.solubility(b['solvent'], t) >= b['target'] else 'undissolved target remains'}
        return self._operation('heat_batch', {'batch_id': batch_id, 'temperature_c': temperature_c}, action)

    def hot_filter(self, batch_id):
        def action():
            b = self._get(self.batches, batch_id, 'batch_id')
            if b['phase'] != 'heated' or b['volume'] * self._model.solubility(b['solvent'], b['temperature']) < b['target']:
                raise ValueError('dissolve the target completely before hot filtration')
            b['waste_impurity'] += b['impurity'] * .5
            b['impurity'] *= .5
            b['phase'] = 'filtered'
        return self._operation('hot_filter', {'batch_id': batch_id}, action)

    def cool_batch(self, batch_id, temperature_c):
        def action():
            b = self._get(self.batches, batch_id, 'batch_id')
            t = number(temperature_c, 20, 60, 'temperature_c')
            if b['phase'] != 'filtered' or t >= b['temperature']:
                raise ValueError('hot-filter before cooling to a lower temperature')
            b['temperature'] = t
            b['phase'] = 'cooled'
            self._record('temperature_c', round(t, 1), 'C', batch_id=batch_id)
        return self._operation('cool_batch', {'batch_id': batch_id, 'temperature_c': temperature_c}, action)

    def collect_crystals(self, batch_id):
        def action():
            b = self._get(self.batches, batch_id, 'batch_id')
            if b['phase'] != 'cooled':
                raise ValueError('cool the filtered solution before collecting crystals')
            target = max(0., b['target'] - b['volume'] * self._model.solubility(b['solvent'], b['temperature']))
            impurity = b['impurity'] * self._model.capture[b['solvent']]
            b['waste_target'] += b['target'] - target
            b['waste_impurity'] += b['impurity'] - impurity
            b['target'], b['impurity'] = target, impurity
            b['captured_impurity'] = impurity
            b['wash_volume'] = 0.
            b['residual_solvent_g'] = min(.15 * (target + impurity),b['liquid_solvent_g'])
            b['waste_solvent_g']+=b['liquid_solvent_g']-b['residual_solvent_g']
            b['liquid_solvent_g']=0.
            b['volume']=b['residual_solvent_g']/SOLVENT_DENSITY[b['solvent']]
            b['phase'] = 'collected'
            b['revision']+=1
        return self._operation('collect_crystals', {'batch_id': batch_id}, action)

    def wash_crystals(self, batch_id, volume_ml):
        def action():
            b = self._get(self.batches, batch_id, 'batch_id')
            v = number(volume_ml, .01, 5., 'volume_ml')
            if b['phase'] not in ('collected','washed'):
                raise ValueError('wash collected wet crystals before drying')
            if self.solvent_used + v > 18 + 1e-9:
                raise ValueError('total solvent budget is 18 mL')
            self.solvent_used += v
            b['wash_volume'] += v
            loss = min(b['target'], v * self._model.solubility(b['solvent'], 20))
            floor = self._model.wash_floor[b['solvent']]
            impurity_loss = max(0.,b['impurity']-floor*b['captured_impurity']) * (1-math.exp(-v/(b['feed_mass']*self._model.wash_tau[b['solvent']])))
            b['target'] -= loss
            b['impurity'] -= impurity_loss
            b['waste_target'] += loss
            b['waste_impurity'] += impurity_loss
            mass=v*SOLVENT_DENSITY[b['solvent']]
            b['solvent_added_g']+=mass
            available=b['residual_solvent_g']+mass
            b['residual_solvent_g']=min(.15*(b['target']+b['impurity']),available)
            b['waste_solvent_g']+=available-b['residual_solvent_g']
            b['volume']=b['residual_solvent_g']/SOLVENT_DENSITY[b['solvent']]
            b['revision']+=1
            b['washed'] = True
            # Repeated cold washing still cannot remove the trapped impurity.
            b['phase'] = 'washed'
        return self._operation('wash_crystals', {'batch_id': batch_id, 'volume_ml': volume_ml}, action)

    def dry_crystals(self, batch_id, minutes):
        def action():
            b = self._get(self.batches, batch_id, 'batch_id')
            duration = number(minutes, 1, 60, 'minutes')
            if b['phase'] not in ('collected', 'washed', 'drying', 'dry'):
                raise ValueError('collect crystals before drying')
            b['dry_minutes'] += duration
            before=b['residual_solvent_g']
            b['residual_solvent_g'] *= math.exp(-duration/self._model.drying_tau[b['solvent']])
            b['evaporated_solvent_g']+=before-b['residual_solvent_g']
            b['volume']=b['residual_solvent_g']/SOLVENT_DENSITY[b['solvent']]
            b['revision']+=1
            # Operation state must not certify a hidden quality threshold.
            b['phase'] = 'drying'
        return self._operation('dry_crystals', {'batch_id': batch_id, 'minutes': minutes}, action)

    def weigh_product(self, batch_id):
        def action():
            b = self._get(self.batches, batch_id, 'batch_id')
            if b['phase'] not in ('collected','washed','drying','dry'):
                raise ValueError('collect crystals before product weighing')
            r = self._record('product_mass_g', round(b['target'] + b['impurity'] + b['residual_solvent_g'], 4), 'g', batch_id=batch_id, revision=b['revision'])
            b['product_readings'].append(r['reading_id'])
        return self._operation('weigh_product', {'batch_id': batch_id}, action)

    def take_product_sample(self, batch_id):
        def action():
            b = self._get(self.batches, batch_id, 'batch_id')
            solid = b['target'] + b['impurity']
            total = solid + b['residual_solvent_g']
            if b['phase'] not in ('collected','washed','drying','dry') or total < .005:
                raise ValueError('collect at least 0.005 g of wet or dry product before sampling')
            purity = b['target'] / solid if solid else 0.
            fraction=.005/total
            s = {'id': len(self.samples), 'batch_id': batch_id, 'purity': purity, 'readings': [],
                 'residual_solvent_fraction': b['residual_solvent_g']/total,
                 'target': b['target']*fraction, 'impurity': b['impurity']*fraction,
                 'solvent_g': b['residual_solvent_g']*fraction,
                 'chromatography_portion_g': .002, 'melting_portion_g': .002, 'headspace_portion_g': .001,
                 'purity_result': None, 'melting_result': None}
            b['residual_solvent_g'] -= s['solvent_g']
            b['target'] -= s['target']
            b['impurity'] -= s['impurity']
            # The sampled wet cake carries its share of trapped impurity too.
            b['captured_impurity'] *= 1-fraction
            b['volume']=b['residual_solvent_g']/SOLVENT_DENSITY[b['solvent']]
            b['revision'] += 1
            self.samples.append(s)
            return {'sample_id': s['id'], 'sample_mass_g': .005}
        return self._operation('take_product_sample', {'batch_id': batch_id}, action)

    def measure_melting_range(self, sample_id):
        def action():
            s = self._get(self.samples, sample_id, 'sample_id')
            if s['melting_result'] is None:
                s['melting_result'] = self._model.melt(s['purity'])
                s['melting_portion_g'] = 0.
            lo, hi = s['melting_result']
            for instrument, value in (('melting_onset_c', lo), ('melting_clear_c', hi)):
                r = self._record(instrument, round(value, 1), 'C', sample_id=sample_id, batch_id=s['batch_id'])
                s['readings'].append(r['reading_id'])
        return self._operation('measure_melting_range', {'sample_id': sample_id}, action)

    def assay_purity(self, sample_id):
        def action():
            s = self._get(self.samples, sample_id, 'sample_id')
            if s['purity_result'] is None:
                s['purity_result'] = self._fault.value('purity', sample_id, s['batch_id'], s['purity'], -.06)
                s['chromatography_portion_g'] = 0.
            r = self._record('purity_fraction', round(s['purity_result'], 4), 'fraction', sample_id=sample_id, batch_id=s['batch_id'])
            s['readings'].append(r['reading_id'])
            self._fault.record('purity', sample_id, r)
        return self._operation('assay_purity', {'sample_id': sample_id}, action)

    def assay_residual_solvent(self,sample_id):
        def action():
            sample=self._get(self.samples,sample_id,'sample_id')
            # Exhaustive thermal-desorption headspace GC, NOT a static-headspace
            # partition law. A separate sealed 1 mg wet portion preserves the
            # original solvent, even after the dry capillary/HPLC portions run.
            if 'headspace_result' not in sample:
                area=round(1e8*.001*sample['residual_solvent_fraction'])
                sample['headspace_result']=(area,round(area/1e5,5))
                sample['headspace_portion_g']=0.
            area,value=sample['headspace_result']
            self._record('headspace_area',area,'area',sample_id=sample_id,batch_id=sample['batch_id'])
            self._record('residual_solvent_fraction',value,
                         'fraction',sample_id=sample_id,batch_id=sample['batch_id'])
        return self._operation('assay_residual_solvent',{'sample_id':sample_id},action)

    def scene_state(self):
        return {'instrument_records': copy.deepcopy(self._displayed),
                'batches': [{k: b[k] for k in ('id', 'volume', 'temperature', 'phase')} for b in self.batches]}

    def submit(self, batch_id, measurements=None, reasoning=None):
        if type(batch_id) is not int or not 0 <= batch_id < len(self.batches):
            return self._operation('submit', {}, lambda: self._get(self.batches, batch_id, 'batch_id'))
        answer = {'batch_id':batch_id,'measurements':measurements,'reasoning':reasoning}
        def action():
            self._submitted_answer=copy.deepcopy(answer)
            return {'submitted':True}
        return self._operation('submit',answer,action)

    def truth(self):
        is_unknown = self.difficulty in ('L3', 'L4')
        return {'model_family': 'quadratic_solubility' if is_unknown else 'exponential_solubility',
                'target_fraction': self._model.target_fraction, 'solvent_used_ml': self.solvent_used, 'feed_remaining_g': self.feed_remaining,
                'solubility_20_g_ml': self._model.s20, 'curvature': dict(self._model.curvature), 'occlusion': self._model.capture,
                'products': [{'batch_id': b['id'], 'purity': b['target'] / (b['target'] + b['impurity']) if b['target'] + b['impurity'] else 0.,
                              'retained_g': b['target'] + b['impurity'], 'recovery': b['target'] / (2 * self._model.target_fraction)} for b in self.batches]}

class RecrystallizationPrepVisualLab(RecrystallizationPrepLab):
    visual_only = True

def create_lab(*, seed, output_dir, difficulty=None):
    return RecrystallizationPrepLab(seed=seed, output_dir=output_dir, difficulty=difficulty)

def create_visual_lab(*, seed, output_dir, difficulty=None):
    return RecrystallizationPrepVisualLab(seed=seed, output_dir=output_dir, difficulty=difficulty)

def reference_solve(lab, *, ignore_feedback=False, solvent='methanol'):
    """Adaptive pilot policy using event-linked instrument displays only."""
    def call(name, **args):
        r = getattr(lab, name)(**args)
        if not r['success']:
            raise RuntimeError((name, r))
        return r['observation']
    def repeat(measure, tolerance):
        values = [measure(), measure()]
        if abs(values[0]-values[1]) > tolerance:
            values.append(measure())
        return statistics.median(values)
    call('state_hypothesis', statement='Solubility and washing jointly constrain yield, purity and solvent use.',
         prediction='Increasing wash removes contamination but sacrifices target; a measured pilot can be scaled.')
    p = call('prepare_probe', solvent=solvent)['probe_id']
    solubility = {}
    for temperature in (20, 40, 60):
        def temp():
            call('set_probe_temperature', probe_id=p, temperature_c=temperature)
            return lab.reference_readings()[-1]['value']
        repeat(temp, .11)
        def residue():
            s = call('take_saturated_sample', probe_id=p)['residue_id']
            call('evaporate_sample', residue_id=s)
            call('weigh_sample', residue_id=s)
            return lab.reference_readings()[-1]['value']
        solubility[temperature] = repeat(residue, .00011)
    volume_ratio = .94/solubility[60]
    def prepare(mass, wash, ratio=volume_ratio):
        b = call('load_batch', feed_mass_g=mass, solvent=solvent)['batch_id']
        call('add_solvent', batch_id=b, volume_ml=mass*ratio)
        call('heat_batch', batch_id=b, temperature_c=60)
        call('hot_filter', batch_id=b)
        call('cool_batch', batch_id=b, temperature_c=20)
        call('collect_crystals', batch_id=b)
        call('wash_crystals', batch_id=b, volume_ml=mass*wash)
        call('dry_crystals', batch_id=b, minutes=45)
        call('weigh_product', batch_id=b)
        return b
    wash = .25
    for pilot_count, candidate in enumerate((.25, 1.2, 1.5), start=1):
        pilot = prepare(.05, candidate)
        def purity():
            s = call('take_product_sample', batch_id=pilot)['sample_id']
            call('assay_purity', sample_id=s)
            return lab.reference_readings()[-1]['value']
        measured = repeat(purity, .00011)
        wash = candidate
        if measured >= .987:
            break
    mass = round(2-.05*pilot_count, 8)
    if ignore_feedback:
        wash = .25
        # Retain the full scouting trajectory; ignore wash feedback in the decision.
    b = prepare(mass, wash)
    for _ in range(2):
        s = call('take_product_sample', batch_id=b)['sample_id']
        call('assay_purity', sample_id=s)
        call('measure_melting_range', sample_id=s)
    call('weigh_product', batch_id=b)
    rows = [{k:r[k] for k in ('reading_id','instrument','value','unit')} for r in lab.reference_readings()]
    return call('submit', batch_id=b, measurements=rows, reasoning='Selected measured pilot conditions were scaled; final independent purity and melting measurements verify the retained solid.')


# Current developer reference: fitted displays, current public final submission.
from phybench.robot_free.current_reference import current_reference as _current_reference
reference_solve = _current_reference(reference_solve)
