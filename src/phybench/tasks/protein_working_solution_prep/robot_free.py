"""Actual preparation and independently sampled Bradford verification."""
from __future__ import annotations
import copy
import statistics
import math
from phybench.tasks.preparation_evidence import DisplayFault
from phybench.robot_free.preparation_outcomes import number
from .model import LEVELS, ProteinWorkingSolutionPrepModel
from .evaluator import evaluate_episode
from phybench.robot_free.preparation_outcomes import PreparationLab
from .contract import INSTRUMENT_HELP

VISUAL_VIEWS = ('overview', 'balance', 'spectrophotometer', 'product')

class ProteinWorkingSolutionPrepLab(PreparationLab):
    def private_measurement_targets(self):
        from .measurement_targets import private_measurement_targets
        return private_measurement_targets(self)

    task_id = 'protein_working_solution_prep'
    difficulties = LEVELS
    views = VISUAL_VIEWS
    instrument_views = VISUAL_VIEWS[1:]
    operations = ('dispense_water_check', 'take_aliquot', 'add_buffer', 'add_standard', 'add_dye',
                  'incubate', 'measure_absorbance', 'dispense_stock', 'add_product_buffer', 'mix_product')
    measurement_units = {'water_mass_mg': 'mg', 'absorbance_595': 'AU', 'product_volume_ml': 'mL'}
    measurement_views = {'water_mass_mg': 'balance', 'absorbance_595': 'spectrophotometer', 'product_volume_ml': 'product'}

    def __init__(self, *, seed, output_dir, difficulty=None):
        super().__init__(seed=seed, output_dir=output_dir, difficulty=difficulty)
        self._model = ProteinWorkingSolutionPrepModel(seed=seed, difficulty=self.difficulty)
        self.tubes, self.checks = [], []
        self.volume = self.protein = self.matrix_volume = 0.
        self.revision = 0
        self.mixed = False
        self.final_mix_volume = 0.
        self.final_mix_id = None
        self.preparation_sequence = None
        self._fault = DisplayFault(seed, self.difficulty in ('L2', 'L4'), ('water', 'reference', 'stock'))

    def _record(self, instrument, value, unit, **condition):
        return super()._record(instrument, value, unit, event_sequence=self._sequence, **condition)

    def public_setup(self):
        return {**copy.deepcopy(INSTRUMENT_HELP),'target_mg_ml': self._model.target_concentration,
                'target_concentration_mg_ml': self._model.target_concentration}

    def dispense_water_check(self, volume_ul):
        def action():
            v = number(volume_ul, 10, 1000, 'volume_ul')
            mass = self._model.delivered(v)
            specimen = len(self.checks)
            mass = self._fault.value('water', specimen, v, mass, 35.)
            row = self._record('water_mass_mg', round(mass, 1), 'mg', setting_ul=v, check_id=len(self.checks))
            self._fault.record('water', specimen, row)
            self.checks.append(row)
        return self._operation('dispense_water_check', {'volume_ul': volume_ul}, action)

    def take_aliquot(self, source, volume_ul):
        def action():
            if source not in ('reference', 'stock', 'product'):
                raise ValueError('source must be reference, stock or product')
            v = number(volume_ul, 0, 1000, 'volume_ul')
            if v != 0 and v < 10:
                raise ValueError('use zero for a blank or at least 10 uL')
            actual = self._model.delivered(v)
            if source == 'product' and (not self.mixed or self.volume < actual / 1000 or v == 0):
                raise ValueError('mix sufficient product before taking a nonempty aliquot')
            c = {'reference': 1., 'stock': self._model.stock, 'product': self.protein / self.volume if self.volume else 0}[source]
            f = 1. if source == 'stock' else self.matrix_volume / self.volume if source == 'product' else 0.
            tube = {'id': len(self.tubes), 'source': source, 'setting_ul': v, 'volume_ul': actual,
                    'protein_mg': c * actual / 1000, 'matrix_ul': f * actual,
                    'buffer_ul': 0., 'spike_ul': 0., 'dye': False, 'minutes': 0.,
                    'revision': self.revision, 'assays': []}
            if source == 'product':
                ratio = (self.volume - actual / 1000) / self.volume
                self.volume *= ratio
                self.protein *= ratio
                self.matrix_volume *= ratio
            self.tubes.append(tube)
            return {'tube_id': tube['id']}
        return self._operation('take_aliquot', {'source': source, 'volume_ul': volume_ul}, action)

    def _tube(self, tube_id):
        if type(tube_id) is not int or not 0 <= tube_id < len(self.tubes):
            raise ValueError('unknown tube_id')
        return self.tubes[tube_id]

    def _add(self, tube_id, volume_ul, standard):
        t = self._tube(tube_id)
        v = number(volume_ul, 10 if standard else 0, 1000, 'volume_ul')
        actual = self._model.delivered(v) if standard else v
        if t['dye'] or t['volume_ul'] + actual > 1200:
            raise ValueError('cannot overfill or change a dye-treated tube')
        t['volume_ul'] += actual
        if standard:
            t['protein_mg'] += actual / 1000
            t['spike_ul'] += v
        else:
            t['buffer_ul'] += v

    def add_buffer(self, tube_id, volume_ul):
        return self._operation('add_buffer', {'tube_id': tube_id, 'volume_ul': volume_ul},
                               lambda: self._add(tube_id, volume_ul, False))

    def add_standard(self, tube_id, volume_ul):
        return self._operation('add_standard', {'tube_id': tube_id, 'volume_ul': volume_ul},
                               lambda: self._add(tube_id, volume_ul, True))

    def add_dye(self, tube_id):
        def action():
            t = self._tube(tube_id)
            if t['dye'] or not 900 <= t['volume_ul'] <= 1100:
                raise ValueError('use a fresh 900-1100 uL sample before adding dye')
            t['dye'] = True
        return self._operation('add_dye', {'tube_id': tube_id}, action)

    def incubate(self, tube_id, minutes):
        def action():
            t = self._tube(tube_id)
            duration = number(minutes, 0, 20, 'minutes')
            if not t['dye'] or t['minutes'] + duration > 20:
                raise ValueError('add dye first and keep total incubation within 20 min')
            t['minutes'] += duration
        return self._operation('incubate', {'tube_id': tube_id, 'minutes': minutes}, action)

    def measure_absorbance(self, tube_id):
        def action():
            t = self._tube(tube_id)
            if not t['dye'] or not 10 <= t['minutes'] <= 20:
                raise ValueError('incubate the dye-treated sample for 10-20 min')
            c = 1000 * t['protein_mg'] / t['volume_ul']
            value = self._model.absorbance(c, t['matrix_ul'] / t['volume_ul'])
            source = t['source'] if t['setting_ul'] else 'blank'
            group = (t['setting_ul'], t['buffer_ul'], t['spike_ul'])
            value = self._fault.value(source, tube_id, group, value, .08)
            row = self._record('absorbance_595', round(value, 4), 'AU', tube_id=tube_id)
            self._fault.record(source, tube_id, row)
            t['assays'].append(row['reading_id'])
        return self._operation('measure_absorbance', {'tube_id': tube_id}, action)

    def dispense_stock(self, volume_ul):
        def action():
            v = self._model.delivered(number(volume_ul, 10, 1000, 'volume_ul')) / 1000
            if self.volume + v > 12:
                raise ValueError('product capacity is 12 mL')
            self.volume += v
            self.matrix_volume += v
            self.protein += v * self._model.stock
            if self.preparation_sequence is None:
                self.preparation_sequence = self._sequence
            self.revision += 1
            self.mixed = False
            self.final_mix_volume = 0.
            self.final_mix_id = None
        return self._operation('dispense_stock', {'volume_ul': volume_ul}, action)

    def add_product_buffer(self, volume_ml):
        def action():
            v = number(volume_ml, 0, 12, 'volume_ml')
            if self.volume + v > 12:
                raise ValueError('product capacity is 12 mL')
            self.volume += v
            if self.preparation_sequence is None and v > 0:
                self.preparation_sequence = self._sequence
            self.revision += 1
            self.mixed = False
            self.final_mix_volume = 0.
            self.final_mix_id = None
        return self._operation('add_product_buffer', {'volume_ml': volume_ml}, action)

    def mix_product(self):
        def action():
            if self.volume <= 0 or self.protein <= 0:
                raise ValueError('add stock and buffer before mixing')
            self.mixed = True
            # Sampling preserves a homogeneous batch; remixing it must not erase
            # the prepared volume. Actual additions above start a new batch state.
            self.final_mix_volume = max(self.final_mix_volume, self.volume)
            row = self._record('product_volume_ml', round(self.volume, 3), 'mL', revision=self.revision)
            self.final_mix_id = row['reading_id']
        return self._operation('mix_product', {}, action)

    def scene_state(self):
        return {'instrument_records': copy.deepcopy(self._displayed), 'product_volume_ml': self.volume,
                'tube_count': len(self.tubes), 'mixed': self.mixed}

    def submit(self, measurements=None, reasoning=""):
        # Optional diagnostics never participate in validity or product acceptance.
        answer = {'measurements': measurements, 'reasoning': reasoning}
        def action():
            self._submitted_answer = copy.deepcopy(answer)
            return {'submitted': True}
        return self._operation('submit', answer, action)

    def truth(self):
        return {'concentration_mg_ml': self.protein / self.volume if self.volume else 0.,
                'retained_ml': self.volume, 'final_mix_ml': self.final_mix_volume,
                'pipette_gain': self._model.gain, 'pipette_offset_ul': self._model.offset_ul, 'stock_mg_ml': self._model.stock,
                'matrix_coefficient': self._model.beta}

class ProteinWorkingSolutionPrepVisualLab(ProteinWorkingSolutionPrepLab):
    visual_only = True

def create_lab(*, seed, output_dir, difficulty=None):
    return ProteinWorkingSolutionPrepLab(seed=seed, output_dir=output_dir, difficulty=difficulty)

def create_visual_lab(*, seed, output_dir, difficulty=None):
    return ProteinWorkingSolutionPrepVisualLab(seed=seed, output_dir=output_dir, difficulty=difficulty)

def reference_solve(lab, *, ignore_feedback=False, route='dilution'):
    """Development policy using displayed records only; no hidden parameters."""
    def call(name, **args):
        result = getattr(lab, name)(**args)
        if not result['success']:
            raise RuntimeError((name, result))
        return result['observation']
    def repeat(measure, tolerance):
        values = [measure(), measure()]
        if abs(values[0]-values[1]) > tolerance:
            values.append(measure())
        return statistics.median(values)
    masses = []
    for v in (100, 500):
        def water():
            call('dispense_water_check', volume_ul=v)
            return lab.reference_readings()[-1]['value']
        masses.append(repeat(water, .11))
    gain = (masses[1]-masses[0])/400
    offset = masses[0]-100*gain
    delivered = lambda v: gain*v+offset if v else 0.
    def assay(source, v, spike=0):
        t = call('take_aliquot', source=source, volume_ul=v)['tube_id']
        if spike:
            call('add_standard', tube_id=t, volume_ul=spike)
        call('add_buffer', tube_id=t, volume_ul=1000-delivered(v)-delivered(spike))
        call('add_dye', tube_id=t)
        call('incubate', tube_id=t, minutes=10)
        call('measure_absorbance', tube_id=t)
        return lab.reference_readings()[-1]['value']
    blank = assay('reference', 0)
    a1 = repeat(lambda: assay('reference', 100), .00011)
    a2 = repeat(lambda: assay('reference', 300), .00011)
    slope = ((a1-blank)/(delivered(100)/1000)+(a2-blank)/(delivered(300)/1000))/2
    y1 = repeat(lambda: assay('stock', 100), .00011)-blank
    f1 = delivered(100)/1000
    if route == 'spike':
        ys = repeat(lambda: assay('stock', 100, 200), .00011)-blank
        suppression = slope*delivered(200)/1000/(ys-y1)
        stock = y1*suppression/(slope*f1)
    else:
        y2 = repeat(lambda: assay('stock', 300), .00011)-blank
        f2 = delivered(300)/1000
        intercept = ((f1/y1)*f2-(f2/y2)*f1)/(f2-f1)
        stock = 1/(slope*intercept)
    if ignore_feedback:
        # Keep every measurement but ignore its information when deciding the dose.
        stock, gain, offset = 2., 1., 0.
    target=lab.public_setup()['target_concentration_mg_ml']
    actual_ul = 10000*target/stock
    n = math.ceil((actual_ul-offset)/(1000*gain))
    dose = (actual_ul/n-offset)/gain
    for _ in range(n):
        call('dispense_stock', volume_ul=dose)
    call('add_product_buffer', volume_ml=10-10*target/stock)
    call('mix_product')
    assay('product', 100)
    assay('product', 250)
    rows = [{k:r[k] for k in ('reading_id','instrument','value','unit')} for r in lab.reference_readings()]
    return call('submit', measurements=rows, reasoning='Independent contrasts identify volume response and matrix interference; fresh final assays verify the product.')


# Current developer reference: fitted displays, current public final submission.
from phybench.robot_free.current_reference import current_reference as _current_reference
reference_solve = _current_reference(reference_solve)
