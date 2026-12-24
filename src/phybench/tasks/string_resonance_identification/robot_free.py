"""Event-linked string measurements and scene-state replay."""
from __future__ import annotations
from phybench.core.sparse_observation import sparse_fault
import copy,secrets,json
from pathlib import Path
from phybench.core.outcomes import OutcomeLabMixin
from phybench.robot_free.evidence_receipts import mark,received
from phybench.robot_free.user_arithmetic import UserArithmetic
from phybench.robot_free.measured_lab import MeasuredLab, number
from .model import StringModel, PROFILE_X
from .contract import PROMPT,HELP,SUBMISSION_CONTRACT,PREDICTION_CONTRACT

VISUAL_VIEWS = ('overview','instruments','generator','tension_meter','length_scale',
                'string_profile','string_phase_0','string_phase_90',
                'string_phase_0_table','string_phase_90_table')


class StringLab(UserArithmetic,OutcomeLabMixin,MeasuredLab):
    def private_measurement_targets(self):
        from .measurement_targets import private_measurement_targets
        return private_measurement_targets(self)

    difficulties = ("L1", "L2", "L3", "L4")
    task_id = 'string_resonance_identification'
    views = VISUAL_VIEWS
    instrument_views = ('generator','string_phase_0_table','string_phase_90_table')
    operations = ('set_frequency','set_tension','set_length','set_drive_amplitude','wait','record_acquisition','correct_readings')
    measurement_units = {'frequency_hz':'Hz','tension_n':'N','length_m':'m',
                         'displacement_0_mm':'mm','displacement_90_mm':'mm'}
    measurement_views = {k: ('string_phase_0_table' if k=='displacement_0_mm' else
        'string_phase_90_table' if k=='displacement_90_mm' else 'generator') for k in measurement_units}

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._model = StringModel(self.seed,self.difficulty)
        self._config = self._model.config
        self.frequency,self.length,self.force,self.drive = 20.,.8,4.,1.
        self.records = []
        self.anomaly_id = None
        self.anomaly_ids = set()
        self._notebook = {}
        self._episode=secrets.token_hex(8);self._evidence_receipts=set();self._queued_visual_receipts=set();self.predictions=[]

    def public_setup(self):
        from phybench.core.discovery_contract import help_observation
        return help_observation(self, {"tools":["help","state_hypothesis",*getattr(self,"operations",()),"observe" if self.visual_only else "read_instruments","submit"]})

    def _record(self,instrument,value,unit,**condition):
        row=dict(reading_id=f'{self._episode}-r{len(self._displayed):05d}',instrument=instrument,value=float(value),unit=unit,**condition);self._displayed.append(row);self._latest[instrument]=row;return row

    def state_hypothesis(self,statement,prediction=''):
        def action():
            if not isinstance(statement,str) or not statement.strip():raise ValueError('provide a nonempty statement')
            self._hypotheses.append(dict(statement=statement,prediction=str(prediction)))
            from .evaluator import parse_prediction
            p=parse_prediction(prediction)
            if p is not None:
                key=(p['length_m'],p['tension_n'])
                if any((r['length'],r['force'])==key for r in self.records):raise ValueError('prediction condition was already acquired')
                if any((r['length_m'],r['tension_n'])==key for r in self.predictions):raise ValueError('first prediction for this pair is already locked')
                self.predictions.append(dict(**p,sequence=self._sequence,lock_request=self._calls,obtained_ids=[r['reading_id'] for r in self._displayed if received(self,r['reading_id'])]))
                return dict(prediction_locked=True)
            return dict(hypothesis_recorded=True,prediction_locked=False)
        return self._operation('state_hypothesis',dict(statement=statement,prediction=prediction),action)

    def _acquisition_table(self):
        """Reformat displayed values only; never fit a mode or use hidden settings."""
        if self.visual_only or not self.records:
            return {}
        rows = self._displayed[-53:]
        return {'acquisition_table': {
            'sample_id': rows[0]['sample_id'],
            'frequency_hz': rows[0]['value'],
            'tension_n': rows[1]['value'],
            'length_m': rows[2]['value'],
            'displacement_unit': 'mm',
            'index_order': '00 through 24; x/L=index/24',
            'displacement_0_mm': [round(r['value'], 2) for r in rows[3:28]],
            'displacement_90_mm': [round(r['value'], 2) for r in rows[28:53]],
            'profile_columns': ['index', 'x_over_L', 'phase_0_mm', 'phase_90_mm'],
            'profile_rows': [[i, i/24, rows[3+i]['value'], rows[28+i]['value']] for i in range(25)],
        }}

    def record_acquisition(self,sample_id,frequency_hz,tension_n,length_m,displacement_0_mm,displacement_90_mm):
        """Store candidate-transcribed values, never copy or validate against display truth."""
        arguments = dict(sample_id=sample_id,frequency_hz=frequency_hz,tension_n=tension_n,
            length_m=length_m,displacement_0_mm=displacement_0_mm,displacement_90_mm=displacement_90_mm)
        def action():
            if isinstance(sample_id,bool) or not isinstance(sample_id,int) or not 0<=sample_id<len(self.records):
                raise ValueError('sample_id must identify an existing acquisition')
            for values in (displacement_0_mm,displacement_90_mm):
                if not isinstance(values,list) or len(values)!=len(PROFILE_X):
                    raise ValueError('each phase must contain all 25 transcribed values, index 00 through 24')
            values = [frequency_hz,tension_n,length_m,*displacement_0_mm,*displacement_90_mm]
            identities = self._public_rows(self._displayed[sample_id*53:(sample_id+1)*53])
            rows = [dict(reading_id=r['reading_id'],instrument=r['instrument'],unit=r['unit'],value=v)
                    for r,v in zip(identities,values)]
            self.validate_measurements(rows)
            self._notebook[sample_id] = copy.deepcopy(rows)
            return {'recorded_sample_id':sample_id,'saved_acquisitions':sorted(self._notebook),
                    'message':'Transcription stored, not checked for correctness. Re-record this sample to correct it.'}
        return self._operation('record_acquisition',arguments,action)

    def correct_readings(self,measurements):
        """Patch saved transcriptions by identity without consulting their values."""
        def action():
            self.validate_measurements(measurements)
            saved = {r['reading_id']:r for rows in self._notebook.values() for r in rows}
            seen = set()
            for row in measurements:
                old = saved.get(row['reading_id'])
                if old is None or row['reading_id'] in seen:
                    raise ValueError('each correction must name a distinct saved reading_id')
                if any(old[k] != row[k] for k in ('instrument','unit')):
                    raise ValueError('corrections must preserve the saved instrument and unit')
                seen.add(row['reading_id'])
            for row in measurements:
                saved[row['reading_id']]['value'] = row['value']
            return {'corrected_reading_ids':sorted(seen),
                    'message':'Transcription updated, not checked for correctness.'}
        return self._operation('correct_readings',{'measurements':measurements},action)

    def _set(self,name,value,low,high,attr,arg):
        def action():
            v = number(value,low,high,arg)
            setattr(self,attr,v)
        return self._operation(name,{arg:value},action)

    def set_frequency(self,hz):
        return self._set('set_frequency',hz,5.,250.,'frequency','hz')

    def set_tension(self,newton):
        return self._set('set_tension',newton,2.,8.,'force','newton')

    def set_length(self,metre):
        return self._set('set_length',metre,.6,1.,'length','metre')

    def set_drive_amplitude(self,mm):
        return self._set('set_drive_amplitude',mm,.2,1.,'drive','mm')

    def wait(self,seconds):
        def action():
            number(seconds,2.,60.,'seconds')
            a,b = self._model.profile(self.frequency,self.length,self.force,self.drive)
            sample,first = len(self.records),len(self._displayed)
            frequency = round(self.frequency/.2)*.2
            if self._config['anomaly']['enabled'] and sparse_fault(self.seed, self.task_id, sample):
                frequency += self._config['anomaly']['frequency_offset_hz']
                if self.anomaly_id is None:
                    self.anomaly_id = str(first)
                self.anomaly_ids.add(str(first))
            for name,value,unit in [('frequency_hz',frequency,'Hz'),
                    ('tension_n',round(self.force/.02)*.02,'N'),('length_m',round(self.length/.002)*.002,'m')]:
                self._record(name,value,unit,sample_id=sample)
            for instrument,values in [('displacement_0_mm',a),('displacement_90_mm',b)]:
                for x,value in zip(PROFILE_X,values):
                    self._record(instrument,value,'mm',sample_id=sample,x_fraction=float(x))
            self.records.append(dict(sample_id=sample,length=self.length,force=self.force,
                frequency=self.frequency,drive=self.drive,y0=a,y90=b,
                ids=[r['reading_id'] for r in self._displayed[first:]],sequence=self._sequence,acquired_request=self._calls))
            return self._acquisition_table()
        return self._operation('wait',{'seconds':seconds},action)

    def submit(self, linear_density_kg_m, nominal_consistency, measurements=None, reasoning='', *, bending_rigidity_nm2=0.0):
        answer = dict(linear_density_kg_m=linear_density_kg_m,nominal_consistency=nominal_consistency,
                      measurements=measurements,reasoning=reasoning)
        answer['bending_rigidity_nm2'] = bending_rigidity_nm2
        def action():
            from .evaluator import submission_problem
            problem=submission_problem(self,answer)
            if problem:raise ValueError(problem)
            if nominal_consistency not in ('within_nominal','outside_nominal'):
                raise ValueError('unknown nominal classification')
            # Preserve the legacy raw-row submission and add compact incremental transcription.
            # Explicit final rows replace saved rows by identity; every value remains candidate-authored.
            self._submitted_answer = copy.deepcopy(answer)
            return {'submitted':True}
        return self._operation('submit',answer,action)

    def truth(self):
        return {'linear_density_kg_m':self._model.mu,'bending_rigidity_nm2':self._model.bending_rigidity_nm2,'damping':self._model.damping,
                'nominal_consistency':'within_nominal' if self._model.mu<=.002 else 'outside_nominal',
                'anomaly_id':self.anomaly_id}

    def read_instruments(self):
        def action():
            if self.visual_only:
                raise ValueError('use observe to read the instrument image')
            # Reopening the acquisition preserves both phases and all reading identities.
            return {'current':self._public_rows(self._displayed[-53:] if self.records else []),
                    **self._acquisition_table()}
        return self._operation('read_instruments',{},action)

    def scene_state(self):
        return {'instrument_records':copy.deepcopy(list(self._latest.values())),
                'profile':copy.deepcopy(self.records[-1]) if self.records else None,
                'length_setting_m':self.length,'tension_setting_n':self.force,'drive_mm':self.drive}

    def reference_readings(self):raise ValueError('CPU tests must explicitly use privileged_reference_readings')
    def privileged_reference_readings(self):
        rows=copy.deepcopy(self._displayed);mark(self,[r['reading_id'] for r in rows]);return rows
    def capture_request(self,name,arguments,result):
        if not self.visual_only or not result.get('success') or name not in ('wait','observe'):return None
        view=arguments.get('view','instruments') if name=='observe' else 'instruments'
        request=dict(view=view,tag=f'{self._episode}-{self._calls}-{arguments.get("tag",name)}'[:63],capture_mode='single')
        if view=='instruments':request.update(view='generator',capture_mode='views',views=list(self.instrument_views))
        return request
    def on_capture_prepared(self,name,arguments,observation):
        frames=[observation]+list(observation.get('frames',[]));record=self.records[-1] if self.records else None;entries=[]
        for f in frames:
            if not isinstance(f,dict) or not f.get('image_path'):continue
            view=f.get('view') or f.get('camera');ids=[]
            if record:
                if view in ('generator','tension_meter','length_scale'):ids=record['ids'][:3]
                elif view in ('string_phase_0','string_phase_0_table'):ids=record['ids'][3:28]
                elif view in ('string_phase_90','string_phase_90_table'):ids=record['ids'][28:53]
            entries.append((str(Path(f['image_path']).resolve()),list(ids)))
        self._prepared_capture=(name,copy.deepcopy(arguments),entries)
    def on_model_images_selected(self,name,arguments,selected_images):
        pending=getattr(self,'_prepared_capture',None);self._prepared_capture=None
        if pending is None or pending[0]!=name or pending[1]!=arguments:return
        paths={str(Path(f['image_path']).resolve()) for f in selected_images if f.get('image_path')};self._queued_visual_receipts.update(i for path,ids in pending[2] if path in paths for i in ids)
    def on_model_inputs_delivered(self):mark(self,self._queued_visual_receipts);self._queued_visual_receipts.clear()


class StringVisualLab(StringLab):
    visual_only = True


def create_lab(*,seed,output_dir,difficulty=None):
    return StringLab(seed=seed,output_dir=output_dir,difficulty=difficulty)


def create_visual_lab(*,seed,output_dir,difficulty=None):
    return StringVisualLab(seed=seed,output_dir=output_dir,difficulty=difficulty)


def reference_solve(lab, **options):
    from .result_reference import solve
    return solve(lab)


from .evaluator import evaluate_episode  # noqa: E402


# Current developer reference: fitted displays, current public final submission.
from phybench.robot_free.current_reference import current_reference as _current_reference
reference_solve = _current_reference(reference_solve)
