"""Public single-step operations; both tracks share every physical event."""
import copy
import numpy as np
from phybench.robot_free.preparation_outcomes import number
from .model import Model, Batch, MW, MOLAR_VOLUME, LEVELS, wash_split, distill
from .contract import INSTRUMENT_HELP
from .evaluator import evaluate_episode
from phybench.robot_free.preparation_outcomes import PreparationLab
from phybench.robot_free.evidence_receipts import delivered_views, mark
from phybench.core.outcomes import require_numbers

VISUAL_VIEWS = ('overview', 'analysis', 'balance', 'reaction', 'separation', 'fractions')
CHANNELS = ('gc_ester', 'gc_alcohol', 'acid_value', 'water_percent')
UNITS = ('area', 'area', 'mgKOH/g', 'wt%')

class ExperimentLab(PreparationLab):
    def private_measurement_targets(self):
        from .measurement_targets import private_measurement_targets
        return private_measurement_targets(self)

    difficulties = LEVELS
    task_id = 'isopentyl_acetate_prep'
    views = VISUAL_VIEWS
    instrument_views = ('analysis', 'balance', 'fractions')
    operations = ('weigh', 'aliquot', 'add_acid', 'react', 'take_sample', 'assay',
                  'commit_plan', 'wash', 'separate', 'dry', 'set_heater',
                  'collect_fraction', 'transfer_fraction')
    measurement_units = dict(zip(CHANNELS, UNITS), mass='g', head_temperature='C')
    measurement_views = {**{x: 'analysis' for x in CHANNELS}, 'mass': 'balance',
                         'head_temperature': 'fractions'}

    def __init__(self, **kw):
        super().__init__(**kw)
        self._model = Model(self.seed, self.difficulty)
        self.batches = {'feed': Batch(self._model.initial.copy()),
                        'product': Batch(np.zeros(5), kind='product', origin='product')}
        self.samples, self.pilots = {}, {}
        self.assays, self.weights, self.fractions, self.transfers = [], [], [], []
        self.waste = np.zeros(5)
        self.added = np.zeros(5)
        self.acid_used = self.water_used = self.drying_used = self.scout_used = 0.
        self.plan = None
        self.phases = None
        self.heater = False
        self.last_assay = None
        rng = np.random.default_rng([int(self.seed), 482917])
        self.anomaly_event = int(rng.integers(0,4))
        self.anomaly_channel = int(rng.integers(0,2))
        self.anomaly_delta = float(rng.choice([-1.,1.])*6.)
        self.anomaly_used = False
        self.original_mass = float(self._model.initial @ MW)

    def public_setup(self):
        return copy.deepcopy(INSTRUMENT_HELP)

    def on_capture_succeeded(self,name,arguments,observation):
        views=delivered_views(observation)
        if 'analysis' in views and self.last_assay is not None:
            mark(self,self.assays[self.last_assay]['ids'])
        for view in views-{'analysis'}:
            latest=[r for r in self._displayed if self.measurement_views[r['instrument']]==view]
            if latest:mark(self,[latest[-1]['reading_id']])

    def capture_request(self,name,arguments,result):
        if self.visual_only and name=='assay' and result.get('success'):
            return dict(view='analysis',capture_mode='single',tag='assay')
        return super().capture_request(name,arguments,result)

    def read_instruments(self):
        def action():
            if self.visual_only:raise ValueError('use observe to read the instrument image')
            ids=set(self.assays[self.last_assay]['ids']) if self.last_assay is not None else set()
            ids.update(r['reading_id'] for k,r in self._latest.items() if k not in CHANNELS)
            return dict(current=self._public_rows([r for r in self._displayed if r['reading_id'] in ids]))
        return self._operation('read_instruments',{},action)

    def _batch(self, batch_id, process=False):
        if not isinstance(batch_id, str) or batch_id not in self.batches:
            raise ValueError('unknown batch identity')
        if self.phases and self.phases['batch'] == batch_id:
            raise ValueError('separate the two liquid layers first')
        return self.batches[batch_id]

    def weigh(self, batch_id):
        def action():
            b = self._batch(batch_id)
            rid = self._record('mass', round(b.mass, 2), 'g', batch=batch_id)['reading_id']
            self.weights.append(dict(batch=batch_id, revision=b.revision, mass=b.mass,
                                     ids=[rid], sequence=self._calls))
        return self._operation('weigh', dict(batch_id=batch_id), action)

    def aliquot(self, mass_g):
        def action():
            m = number(mass_g, .5, 1.5, 'mass_g')
            b = self._batch('feed')
            if self.scout_used+m > 3.+1e-9 or b.mass <= m:
                raise ValueError('scouting inventory exceeded')
            n = b.moles*(m/b.mass)
            key = 'pilot'+str(len(self.pilots)+1)
            self.batches[key] = Batch(n.copy(), origin=key)
            self.pilots[key] = dict(initial=n.copy(), mass=m, sequence=self._calls)
            b.moles -= n
            b.revision += 1
            self.scout_used += m
            return dict(batch_id=key, dispensed_mass_g=m)
        return self._operation('aliquot', dict(mass_g=mass_g), action)

    def add_acid(self, batch_id, moles):
        def action():
            b = self._batch(batch_id, True)
            n = number(moles, .0001, .65, 'moles')
            if b.kind != 'reaction' or self.acid_used+n > .70+1e-10:
                raise ValueError('reaction vessel or acid inventory unavailable')
            b.moles[0] += n
            b.acid_added += n
            b.revision += 1
            self.acid_used += n
            self.added[0] += n
        return self._operation('add_acid', dict(batch_id=batch_id, moles=moles), action)

    def react(self, batch_id, minutes):
        def action():
            b = self._batch(batch_id, True)
            t = number(minutes, 1, 90, 'minutes')
            if b.kind != 'reaction' or b.elapsed+t > 120.+1e-9:
                raise ValueError('reaction state or residence time unavailable')
            self._model.advance(b, t)
            return dict(elapsed_min=b.elapsed, thermostat_C=80.)
        return self._operation('react', dict(batch_id=batch_id, minutes=minutes), action)

    def take_sample(self, batch_id):
        def action():
            if batch_id in ('blank', 'standard'):
                if sum(s['batch'] == batch_id for s in self.samples.values()) >= 10:
                    raise ValueError('certified sample inventory exhausted')
                f = np.array([0., 0., 0., 1., 0.]) if batch_id == 'blank' else np.array([0., .2, .8, 0., 0.])
                n = .04*f/MW
                snapshot = dict(revision=0, elapsed=0., acid_added=0., source_mass=.04, kind='standard')
            else:
                b = self._batch(batch_id)
                if b.mass < .08:
                    raise ValueError('insufficient liquid for an independent sample')
                n = b.moles*(.04/b.mass)
                snapshot = dict(revision=b.revision, elapsed=b.elapsed, acid_added=b.acid_added,
                                source_mass=b.mass, kind=b.kind)
                b.moles -= n
            key = 'sample'+str(len(self.samples))
            self.samples[key] = dict(batch=batch_id, moles=n.copy(), sequence=self._calls, **snapshot)
            return dict(sample_id=key, dispensed_mass_g=.04)
        return self._operation('take_sample', dict(batch_id=batch_id), action)

    def assay(self, sample_id):
        def action():
            if not isinstance(sample_id, str) or sample_id not in self.samples:
                raise ValueError('unknown sample identity')
            old = next((a for a in self.assays if a['sample'] == sample_id), None)
            if old:
                self.last_assay = old['index']
                return dict(event=old['index'], original_reading_ids=list(old['ids']), recalled=True)
            s = self.samples[sample_id]
            values = list(self._model.channels(s['moles']))
            # One of the first four *new reaction samples*, random GC channel/sign.
            # Standards and fractions are unaffected; replay keeps the same event.
            eligible = s['kind'] == 'reaction'
            index = sum(a['kind']=='reaction' for a in self.assays)
            if self.difficulty in ('L2','L4') and eligible and index == self.anomaly_event:
                values[self.anomaly_channel] += self.anomaly_delta
                self.anomaly_used = True
            eid = len(self.assays)
            ids = [self._record(k, round(v, d), u, event=eid, sample=sample_id)['reading_id']
                   for k, u, v, d in zip(CHANNELS, UNITS, values, (3, 3, 2, 3))]
            self.assays.append(dict(index=eid, sample=sample_id, batch=s['batch'], ids=ids,
                                    sequence=self._calls, **{k: s[k] for k in ('revision','elapsed','acid_added','kind')}))
            self.last_assay = eid
            return dict(event=eid)
        return self._operation('assay', dict(sample_id=sample_id), action)

    def commit_plan(self, acid_mol, minutes, predicted_ester_percent):
        def action():
            a = number(acid_mol, .01, .65, 'acid_mol')
            t = number(minutes, 30, 90, 'minutes')
            p = number(predicted_ester_percent, 0, 100, 'predicted_ester_percent')
            self.plan = dict(acid_mol=a, minutes=t, predicted_ester_percent=p, sequence=self._calls)
        return self._operation('commit_plan', dict(acid_mol=acid_mol, minutes=minutes,
                                                   predicted_ester_percent=predicted_ester_percent), action)

    def wash(self, volume_ml):
        def action():
            b = self._batch('feed', True)
            v = number(volume_ml, 5, 100, 'volume_ml')
            if b.kind not in ('reaction','washed') or self.water_used+v > 250 or self.heater:
                raise ValueError('cold wash state, water inventory or heater condition invalid')
            upper, lower, total = wash_split(b, v)
            self.phases = dict(batch='feed', upper=upper, lower=lower)
            b.moles = total
            b.revision += 1
            self.added[3] += v/MOLAR_VOLUME[3]
            self.water_used += v
            return dict(layers=['upper','lower'], settling_complete=True)
        return self._operation('wash', dict(volume_ml=volume_ml), action)

    def separate(self, retain_layer):
        def action():
            if not self.phases or retain_layer not in ('upper','lower'):
                raise ValueError('choose an existing upper or lower liquid layer')
            b = self.batches['feed']
            other = 'lower' if retain_layer == 'upper' else 'upper'
            self.waste += self.phases[other]
            b.moles = self.phases[retain_layer].copy()
            b.revision += 1
            b.kind = 'washed'
            b.route.append(dict(step='wash', retained=retain_layer, sequence=self._calls))
            self.phases = None
        return self._operation('separate', dict(retain_layer=retain_layer), action)

    def dry(self, mass_g):
        def action():
            b = self._batch('feed', True)
            g = number(mass_g, .1, 5, 'mass_g')
            if b.kind not in ('washed','dried') or self.drying_used+g > 5 or self.heater:
                raise ValueError('drying requires separated cold organic liquid and available agent')
            removed = np.zeros(5)
            removed[3] = min(b.moles[3], .9*g/MW[3])
            after = b.moles-removed
            organic_mass = float(after[[0,1,2,4]] @ MW[[0,1,2,4]])
            fraction = min(1., .02*g/max(organic_mass,1e-12))
            removed[[0,1,2,4]] += after[[0,1,2,4]]*fraction
            self.waste += removed
            b.moles -= removed
            b.kind = 'dried'
            b.revision += 1
            self.drying_used += g
        return self._operation('dry', dict(mass_g=mass_g), action)

    def set_heater(self, enabled):
        def action():
            if not isinstance(enabled, bool):
                raise ValueError('enabled must be boolean')
            if enabled and (self.phases or self.batches['feed'].kind not in ('dried','still')):
                raise ValueError('load a separated dried batch before heating the still')
            self.heater = enabled
            return dict(heater_on=enabled)
        return self._operation('set_heater', dict(enabled=enabled), action)

    def collect_fraction(self, mass_g):
        def action():
            b = self._batch('feed', True)
            g = number(mass_g, .2, 4, 'mass_g')
            if not self.heater or b.kind not in ('dried','still') or b.mass-g < .5 or len(self.fractions) >= 16:
                raise ValueError('still heater, safe pot residue or receiver capacity invalid')
            pot, collected, temperature = distill(b, g)
            key = 'fraction'+str(len(self.fractions)+1)
            b.moles = pot
            b.kind = 'still'
            b.revision += 1
            self.batches[key] = Batch(collected, kind='fraction', origin='feed')
            rid = self._record('head_temperature', round(temperature,1), 'C', batch=key)['reading_id']
            self.fractions.append(dict(batch=key, ids=[rid], sequence=self._calls, mass=g))
            return dict(batch_id=key, collected_mass_g=g)
        return self._operation('collect_fraction', dict(mass_g=mass_g), action)

    def transfer_fraction(self, batch_id, mass_g):
        def action():
            b = self._batch(batch_id)
            g = number(mass_g, .01, 30, 'mass_g')
            if b.kind != 'fraction' or g > b.mass+1e-10:
                raise ValueError('transfer requires sufficient real fraction material')
            g = min(g, b.mass)
            n = b.moles*g/max(b.mass,1e-12)
            product = self.batches['product']
            b.moles -= n
            b.revision += 1
            product.moles += n
            product.revision += 1
            self.transfers.append(dict(batch=batch_id, mass=g, sequence=self._calls, revision=product.revision))
        return self._operation('transfer_fraction', dict(batch_id=batch_id,mass_g=mass_g), action)

    def submit(self, measurements=None, ester_percent=None, ester_yield_percent=None, reasoning=None):
        def action():
            # All four fields are optional diagnostics, including incorrect types.
            ep,yp = ester_percent,ester_yield_percent
            self._submitted_answer = copy.deepcopy(dict(measurements=measurements, ester_percent=ep,
                ester_yield_percent=yp, reasoning=reasoning))
            return dict(submitted=True)
        return self._operation('submit', dict(measurements=measurements, ester_percent=ester_percent,
            ester_yield_percent=ester_yield_percent, reasoning=reasoning), action)

    def truth(self):
        return self._model.truth()

    def scene_state(self):
        return dict(displayed=copy.deepcopy(self._displayed), assays=copy.deepcopy(self.assays),
                    last_assay=self.last_assay, heater=self.heater,
                    liquid_volumes={k:b.volume for k,b in self.batches.items()},
                    phases=bool(self.phases), fraction_count=len(self.fractions),
                    product_mass=self.batches['product'].mass)

class VisualLab(ExperimentLab):
    visual_only = True

def create_lab(*, seed, output_dir, difficulty=None):
    return ExperimentLab(seed=seed, output_dir=output_dir, difficulty=difficulty)

def create_visual_lab(*, seed, output_dir, difficulty=None):
    return VisualLab(seed=seed, output_dir=output_dir, difficulty=difficulty)

def reference_solve(lab):
    from .reference import solve
    return solve(lab)

DEMO_SHOTS = {'assay':('analysis',), 'weigh':('balance',), 'react':('reaction',),
              'wash':('separation',), 'collect_fraction':('fractions',)}


# Current developer reference: fitted displays, current public final submission.
from phybench.robot_free.current_reference import current_reference as _current_reference
reference_solve = _current_reference(reference_solve)
