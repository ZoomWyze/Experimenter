"""Public aliquot, photometry and preparation operations with inventory accounting."""
from __future__ import annotations
import copy
import numpy as np
from phybench.robot_free.preparation_outcomes import number
from phybench.robot_free.preparation_outcomes import PreparationLab
from .model import LEVELS, SpectralModel, WAVELENGTHS, STANDARD_MM, BATCH_ML, targets
from .contract import SUBMISSION_CONTRACT

VISUAL_VIEWS = ('overview','spectrophotometer','dispenser','flask','instruments')
SOURCES = ('blank','standard_a','standard_b','stock_a','stock_b','product')


class SpectralMixturePrepLab(PreparationLab):
    def private_measurement_targets(self):
        from .measurement_targets import private_measurement_targets
        return private_measurement_targets(self)

    task_id = 'spectral_mixture_prep'
    difficulties = LEVELS
    views = VISUAL_VIEWS
    instrument_views = ('spectrophotometer','dispenser','flask')
    operations = ('take_aliquot','fill_sample','mix_sample','measure_absorbance',
                  'transfer_stock','fill_batch','mix_batch')
    measurement_units = {'aliquot_ml':'mL','sample_volume_ml':'mL','absorbance':'AU',
                         'transfer_ml':'mL','batch_volume_ml':'mL'}
    measurement_views = {name:('spectrophotometer' if name=='absorbance' else 'flask' if name=='batch_volume_ml' else 'dispenser')
                         for name in measurement_units}

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._model = SpectralModel(self.seed,self.difficulty)
        self.samples, self.exposures = [], []
        self.inventory = {name:150. for name in SOURCES if name!='product'}
        self.batch_amount = np.zeros(2)
        self.batch_volume = 0.
        self.batch_mixed = False
        self.revision = 0
        self.transfers, self.batch_records = [], []
        self.mixed_batch_record = None
        self.active_sample, self.active_wavelength = None, 450

    def public_setup(self):
        return {'goal':'Prepare a homogeneous two-component mixture meeting both targets.',
                'target_concentrations_mm':targets(self.seed).tolist(),'target_volume_ml':BATCH_ML,
                'concentration_tolerance_relative':.04,'minimum_remaining_ml':50.,
                'wavelengths_nm':list(WAVELENGTHS),'path_length_cm':1.,
                'standard_concentration_mm':STANDARD_MM,'stock_nominal_mm':2.5,
                'stock_inventory_ml':150.,'absorbance_resolution_au':.001,
                'quantitative_absorbance_range':[0.,1.5],'volume_resolution_ml':.01,
                'sources':list(SOURCES),'sample_capacity_ml':10.,
                'model':'Nonreacting teaching absorbers A and B; the usual photometric reference is affine in concentration. '
                        'Certified pure standards are supplied. Stock labels are nominal, '
                        'not a certified composition. These are teaching spectra, not measured dye spectra.',
                'submission':SUBMISSION_CONTRACT}

    def _sample(self, sample_id):
        if isinstance(sample_id,bool) or not isinstance(sample_id,int) or not 0<=sample_id<len(self.samples):
            raise ValueError('unknown sample_id')
        return self.samples[sample_id]

    def take_aliquot(self, source, volume_ml):
        def action():
            if source not in SOURCES:
                raise ValueError('unknown source')
            actual = self._model.dispense(number(volume_ml,.5,9.,'volume_ml'))
            if len(self.samples)>=18:
                raise ValueError('sample vial inventory exhausted')
            if source=='product':
                if not self.batch_mixed or self.batch_volume<actual:
                    raise ValueError('a mixed batch with sufficient volume is required')
                concentration = self.batch_amount/self.batch_volume
            else:
                if self.inventory[source]<actual:
                    raise ValueError('insufficient source inventory')
                concentration = {'blank':np.zeros(2),'standard_a':np.array([STANDARD_MM,0.]),
                    'standard_b':np.array([0.,STANDARD_MM]),'stock_a':self._model.stocks[:,0],
                    'stock_b':self._model.stocks[:,1]}[source]
            sid = len(self.samples)
            sample = {'sequence':self._sequence,'id':sid,'source':source,'volume':actual,'amount':concentration*actual,
                      'mixed':False,'revision':self.revision,'volume_ids':[]}
            if source=='product':
                self.batch_amount -= sample['amount']
                self.batch_volume = round(self.batch_volume-actual,2)
                r = self._record('batch_volume_ml',self.batch_volume,'mL',revision=self.revision)
                self.batch_records.append(r['reading_id'])
            else:
                self.inventory[source] -= actual
            r = self._record('aliquot_ml',actual,'mL',sample_id=sid,source=source)
            sample['aliquot_id'] = r['reading_id']
            self.samples.append(sample)
            self.active_sample = sid
            return {'sample_id':sid,'source':source}
        return self._operation('take_aliquot',dict(source=source,volume_ml=volume_ml),action)

    def fill_sample(self, sample_id):
        def action():
            s = self._sample(sample_id)
            if s['mixed']:
                raise ValueError('fill before mixing; use a new sample for another dilution')
            s['volume'] = 10.
            r = self._record('sample_volume_ml',10.,'mL',sample_id=sample_id)
            s['volume_ids'].append(r['reading_id'])
            self.active_sample = sample_id
        return self._operation('fill_sample',dict(sample_id=sample_id),action)

    def mix_sample(self, sample_id):
        def action():
            s = self._sample(sample_id)
            s['mixed'] = True
            r = self._record('sample_volume_ml',s['volume'],'mL',sample_id=sample_id)
            s['volume_ids'].append(r['reading_id'])
            self.active_sample = sample_id
        return self._operation('mix_sample',dict(sample_id=sample_id),action)

    def measure_absorbance(self, sample_id, wavelength_nm):
        def action():
            s = self._sample(sample_id)
            if isinstance(wavelength_nm,bool) or wavelength_nm not in WAVELENGTHS:
                raise ValueError('select 450, 550 or 650 nm')
            if not s['mixed']:
                raise ValueError('mix before loading the cuvette')
            value = self._model.display(s['amount']/s['volume'], wavelength_nm,
                                        sample_id=sample_id, source=s['source'])
            status='LOW' if value<0 else 'HIGH' if value>1.5 else 'OK'
            value=max(0.,min(1.5,value))
            r = self._record('absorbance',value,'AU',sample_id=sample_id,wavelength_nm=wavelength_nm,range_status=status)
            if self._model.last_suspect and self._model.anomaly_id is None:
                self._model.anomaly_id = r['reading_id']
            self.exposures.append(dict(reading_id=r['reading_id'],sample_id=sample_id,wavelength=wavelength_nm,value=value))
            self.active_sample,self.active_wavelength = sample_id,wavelength_nm
            return {'sample_id':sample_id,'wavelength_nm':wavelength_nm,'within_range':status=='OK'}
        return self._operation('measure_absorbance',dict(sample_id=sample_id,wavelength_nm=wavelength_nm),action)

    def transfer_stock(self, source, volume_ml):
        def action():
            if source not in ('stock_a','stock_b'):
                raise ValueError('source must be stock_a or stock_b')
            actual = self._model.dispense(number(volume_ml,.1,70.,'volume_ml'))
            if self.inventory[source]<actual or self.batch_volume+actual>BATCH_ML:
                raise ValueError('insufficient stock or batch capacity')
            self.inventory[source] -= actual
            self.batch_amount += self._model.stocks[:,0 if source=='stock_a' else 1]*actual
            self.batch_volume += actual
            self.batch_mixed = False
            self.revision += 1
            r = self._record('transfer_ml',actual,'mL',source=source,revision=self.revision)
            self.transfers.append(r['reading_id'])
            return {'batch_revision':self.revision}
        return self._operation('transfer_stock',dict(source=source,volume_ml=volume_ml),action)

    def fill_batch(self):
        def action():
            if not self.transfers:
                raise ValueError('transfer stocks before filling to the 100 mL mark')
            self.batch_volume = BATCH_ML
            self.batch_mixed = False
            self.revision += 1
            r = self._record('batch_volume_ml',self.batch_volume,'mL',revision=self.revision)
            self.batch_records.append(r['reading_id'])
            return {'batch_revision':self.revision}
        return self._operation('fill_batch',{},action)

    def mix_batch(self):
        def action():
            if self.batch_volume<=0:
                raise ValueError('add liquid before mixing')
            self.batch_mixed = True
            r = self._record('batch_volume_ml',self.batch_volume,'mL',revision=self.revision)
            self.batch_records.append(r['reading_id'])
            self.mixed_batch_record = r
            return {'batch_revision':self.revision}
        return self._operation('mix_batch',{},action)

    def submit(self, batch_revision: int, stock_a_mm=None, stock_b_mm=None,
               product_a_mm=None, product_b_mm=None, stock_model=None,
               measurements: list | None = None, reasoning: str = ""):
        answer=dict(batch_revision=batch_revision,stock_a_mm=stock_a_mm,stock_b_mm=stock_b_mm,
                    product_a_mm=product_a_mm,product_b_mm=product_b_mm,stock_model=stock_model,
                    measurements=[] if measurements is None else measurements,reasoning=reasoning)
        def action():
            if isinstance(batch_revision,bool) or not isinstance(batch_revision,int) or batch_revision != self.revision:
                raise ValueError('submit the current batch revision')
            self._submitted_answer=copy.deepcopy(answer)
            return {'submitted':True}
        return self._operation('submit',answer,action)

    def truth(self):
        return {'stock_matrix_mm':self._model.stocks.tolist(),'stock_model':self._model.family,
                'product_mm':(self.batch_amount/max(self.batch_volume,1e-12)).tolist(),
                'target_mm':targets(self.seed).tolist(),'remaining_ml':self.batch_volume,
                'anomaly_id':self._model.anomaly_id}

    def scene_state(self):
        return {'instrument_records':copy.deepcopy(list(self._latest.values())),
                'sample_id':self.active_sample,'wavelength_nm':self.active_wavelength,
                'batch_volume_ml':self.batch_volume,'mixed':self.batch_mixed}


class SpectralMixturePrepVisualLab(SpectralMixturePrepLab):
    visual_only = True


def create_lab(*,seed,output_dir,difficulty=None):
    return SpectralMixturePrepLab(seed=seed,output_dir=output_dir,difficulty=difficulty)


def create_visual_lab(*,seed,output_dir,difficulty=None):
    return SpectralMixturePrepVisualLab(seed=seed,output_dir=output_dir,difficulty=difficulty)


def reference_solve(lab):
    """Development solver; visual mode is explicitly a privileged CPU display oracle."""
    readings=[]
    def call(name,**args):
        result=getattr(lab,name)(**args)
        if not result['success']:
            raise RuntimeError(result['message'])
        rows=lab.reference_readings()[len(readings):] if lab.visual_only else result['observation']['readings']
        readings.extend(rows)
        return result['observation'],rows
    setup,_=call('help')
    def assay(source,diluted=False,aliquot_ml=2.):
        info,rows=call('take_aliquot',source=source,volume_ml=aliquot_ml)
        sid=info['sample_id']
        aliquot=next(r['value'] for r in rows if r['instrument']=='aliquot_ml')
        if diluted:
            call('fill_sample',sample_id=sid)
        _,rows=call('mix_sample',sample_id=sid)
        volume=rows[-1]['value']
        values=[]
        for wavelength in WAVELENGTHS:
            _,rows=call('measure_absorbance',sample_id=sid,wavelength_nm=wavelength)
            values.append(rows[-1]['value'])
        return np.array(values),volume/aliquot
    blank,_=assay('blank')
    a,_=assay('standard_a')
    b,_=assay('standard_b')
    a_low,a_factor=assay('standard_a',True)
    b_low,b_factor=assay('standard_b',True)
    from scipy.optimize import least_squares
    standard=setup['standard_concentration_mm']
    data=[(0,standard,a-blank),(1,standard,b-blank),
          (0,standard/a_factor,a_low-blank),(1,standard/b_factor,b_low-blank)]
    initial=np.column_stack((a-blank,b-blank))/standard
    def residual(p):
        response=p[1:].reshape(3,2)
        return np.concatenate([response[:,j]*c+p[0]*(response[:,j]*c)**2-y for j,c,y in data])
    fit=least_squares(residual,np.r_[.1,initial.ravel()],bounds=(np.r_[0.,np.zeros(6)],np.r_[2.,np.full(6,3.)]),
                      xtol=1e-12,ftol=1e-12,gtol=1e-12)
    curvature=float(fit.x[0]);response=fit.x[1:].reshape(3,2)
    lab._reference_photometer_calibration=(blank,response,curvature)
    def linearize(values):
        y=values-blank
        return 2*y/(1+np.sqrt(np.maximum(0,1+4*curvature*y)))
    stocks=[]
    for source in ('stock_a','stock_b'):
        estimates=[]
        for aliquot_ml in (2.,2.,3.):
            values,factor=assay(source,True,aliquot_ml)
            pair_estimates=[np.linalg.solve(response[[i,j]],linearize(values)[[i,j]])*factor
                            for i,j in ((0,1),(0,2),(1,2))]
            estimates.append(np.median(pair_estimates,axis=0))
        stocks.append(np.maximum(0.,np.median(estimates,axis=0)))
    matrix=np.column_stack(stocks)
    amounts=np.linalg.solve(matrix,np.array(setup['target_concentrations_mm'])*BATCH_ML)
    for source,volume in zip(('stock_a','stock_b'),amounts):
        call('transfer_stock',source=source,volume_ml=round(float(volume),2))
    call('fill_batch')
    call('mix_batch')
    products=[]
    for _ in range(2):
        values,factor=assay('product')
        products.append(np.linalg.lstsq(response,linearize(values),rcond=None)[0]*factor)
    product=np.mean(products,axis=0)
    call('submit',batch_revision=lab.revision,stock_a_mm=stocks[0].tolist(),stock_b_mm=stocks[1].tolist(),
         product_a_mm=float(product[0]),product_b_mm=float(product[1]),
         stock_model='cross_contaminated' if max(matrix[0,1],matrix[1,0])>.1 else 'pure_stocks',
         measurements=[{k:r[k] for k in ('reading_id','instrument','value','unit')} for r in readings],
         reasoning='Independent stock spectra, actual volumes and new product samples support the result.')


def evaluate_episode(lab,answer):
    from .evaluator import evaluate_episode as evaluate
    return evaluate(lab,answer)


# Current developer reference: fitted displays, current public final submission.
from phybench.robot_free.current_reference import current_reference as _current_reference
reference_solve = _current_reference(reference_solve)
