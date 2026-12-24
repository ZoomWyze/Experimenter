"""Public diffractometer controls; same events and displays on both tracks."""
from phybench.core.sparse_observation import sparse_fault
import copy,secrets
from pathlib import Path
from phybench.core.outcomes import OutcomeLabMixin,require_numbers
from phybench.robot_free.evidence_receipts import received,mark
import numpy as np
from phybench.robot_free.measured_lab import MeasuredLab,number
from .model import Model,spectrum
from .contract import PROMPT,HELP,SUBMISSION_CONTRACT,PREDICTION_CONTRACT
from .evaluator import evaluate_episode
VISUAL_VIEWS=('overview','diffractogram','peak_readings','goniometer')
class ExperimentLab(OutcomeLabMixin,MeasuredLab):
    def private_measurement_targets(self):
        from .measurement_targets import private_measurement_targets
        return private_measurement_targets(self)

    difficulties = ("L1", "L2", "L3", "L4")
    task_id='powder_lattice_identification'
    views=VISUAL_VIEWS;instrument_views=('diffractogram','peak_readings')
    operations=('load_sample','set_scan','set_wavelength','acquire','calculate_response','commit_prediction')
    measurement_units={'two_theta':'deg'}
    measurement_views={'two_theta':'peak_readings'}
    def __init__(self,**kw):
        super().__init__(**kw);self._model=Model(self.seed,self.difficulty)
        self.sample='unknown';self.start=18.;self.stop=48.;self.mode='survey';self.wavelength=.15406
        self.events=[];self.lock=None;self.predictions=[];self._episode=secrets.token_hex(8);self._evidence_receipts=set();self._queued_visual_receipts=set()
    def public_setup(self):
        from phybench.core.discovery_contract import help_observation, REMOVED_TOOLS
        names = ["help", "state_hypothesis", *getattr(self, "operations", ()),
                 "observe" if self.visual_only else "read_instruments", "submit"]
        return help_observation(self, {"tools": [name for name in names if name not in REMOVED_TOOLS]})
    def load_sample(self,sample):
        def action():
            if sample not in ('standard','unknown'):raise ValueError('sample must be standard or unknown')
            self.sample=sample
        return self._operation('load_sample',dict(sample=sample),action)
    def set_scan(self,start_deg,stop_deg,mode):
        def action():
            a=number(start_deg,18,100,'start_deg');b=number(stop_deg,18,100,'stop_deg')
            if not 0<b-a<=30 or mode not in ('survey','fine'):raise ValueError('scan width must be positive and at most 30 degrees; mode survey or fine')
            self.start,self.stop,self.mode=a,b,mode
        return self._operation('set_scan',dict(start_deg=start_deg,stop_deg=stop_deg,mode=mode),action)
    def set_wavelength(self,wavelength_nm):
        def action():
            w=number(wavelength_nm,.13,.15406,'wavelength_nm')
            if w not in (.13,.15406):raise ValueError('select .130 or .15406 nm')
            self.wavelength=w
        return self._operation('set_wavelength',dict(wavelength_nm=wavelength_nm),action)
    def acquire(self):
        def action():
            if len(self.events)>=16:raise ValueError('acquisition allowance exhausted')
            if self.sample=='standard' and self.wavelength!=.15406:raise ValueError('standard certification applies at .15406 nm')
            resolution=.06 if self.mode=='fine' else .35
            if self.sample=='standard':values=np.array([a+self._model.offset for a in (28.44,47.30,56.12) if self.start<=a+self._model.offset<=self.stop])
            else:values=spectrum(self._model.a,self._model.c,self._model.centering,self.wavelength,self.start,self.stop,resolution,self._model.offset)
            if len(values)>27:raise ValueError('more than 27 lines; narrow the scan window')
            eid=len(self.events);ids=[];first_unknown=sparse_fault(self.seed, self.task_id, sum(e['sample']=='unknown' for e in self.events))
            values=np.round(values,2)
            if self.difficulty in ('L2', 'L4') and self.sample=='unknown' and first_unknown and len(values):values[0]+=0.24
            for j,value in enumerate(values):ids.append(self._record('two_theta',round(float(value),2),'deg',event=eid,peak=j)['reading_id'])
            self.events.append(dict(index=eid,event_id=f'{self._episode}-e{eid:03d}',acquired_request=self._calls,sample=self.sample,start=self.start,stop=self.stop,mode=self.mode,wavelength=self.wavelength,ids=ids))
            return dict(event=eid,peak_count=len(values))
        return self._operation('acquire',{},action)
    def calculate_response(self,a_nm,c_nm,centering,zero_deg,wavelength_nm,start_deg,stop_deg,mode):
        args=locals().copy();args.pop('self')
        def action():
            a=number(a_nm,.3,.6,'a_nm');c=number(c_nm,.3,.6,'c_nm');z=number(zero_deg,-.5,.5,'zero_deg');w=number(wavelength_nm,.13,.15406,'wavelength_nm')
            lo=number(start_deg,18,100,'start_deg');hi=number(stop_deg,18,100,'stop_deg')
            if centering not in ('P','I') or mode not in ('survey','fine') or not 0<hi-lo<=30:raise ValueError('invalid candidate spectrum settings')
            return {'synthetic_centroids_deg':spectrum(a,c,centering,w,lo,hi,.06 if mode=='fine' else .35,z).tolist(),'source':'candidate calculation, not an instrument reading'}
        return self._operation('calculate_response',args,action)
    def commit_prediction(self,centering,symmetry,a_nm,c_nm,zero_deg,predictions,wavelength_nm=.13,start_deg=18.,stop_deg=48.):
        args=dict(centering=centering,symmetry=symmetry,a_nm=a_nm,c_nm=c_nm,zero_deg=zero_deg,predictions=predictions,wavelength_nm=wavelength_nm,start_deg=start_deg,stop_deg=stop_deg)
        def action():
            from .evaluator import scientific_problem
            problem=scientific_problem(args)
            if problem:raise ValueError(problem)
            if require_numbers(args,('wavelength_nm','start_deg','stop_deg')):raise ValueError('target fields must be finite JSON numbers')
            w=number(wavelength_nm,.13,.15406,'wavelength_nm');lo=number(start_deg,18,100,'start_deg');hi=number(stop_deg,18,100,'stop_deg')
            if w not in (.13,.15406) or not 0<hi-lo<=30:raise ValueError('invalid target scan')
            if any(e['sample']=='unknown' and e['wavelength']==w and max(lo,e['start'])<min(hi,e['stop'])-1e-10 for e in self.events):raise ValueError('target interior must not overlap an earlier unknown scan at this wavelength')
            if not isinstance(predictions,list) or len(predictions)!=2 or any(isinstance(v,bool) or not isinstance(v,(int,float)) or not np.isfinite(v) for v in predictions) or not lo<=predictions[0]<predictions[1]<=hi:raise ValueError('two ascending finite target peaks inside the window required')
            self.lock=dict(**args,event_count=len(self.events),lock_request=self._calls,obtained_ids=[r['reading_id'] for r in self._displayed if received(self,r['reading_id'])]);self.predictions.append(copy.deepcopy(self.lock));return dict(prediction_id=str(len(self.predictions)-1))
        return self._operation('commit_prediction',args,action)
    def _record(self,instrument,value,unit,**condition):
        row=dict(reading_id=f'{self._episode}-r{len(self._displayed):04d}',instrument=instrument,value=float(value),unit=unit,**condition);self._displayed.append(row);self._latest[instrument]=row;return row
    def read_instruments(self):
        def action():
            if self.visual_only:raise ValueError('use observe for the current spectrum')
            ids=set(self.events[-1]['ids']) if self.events else set();return dict(current=copy.deepcopy([r for r in self._displayed if r['reading_id'] in ids]))
        return self._operation('read_instruments',{},action)
    def reference_readings(self):raise ValueError('CPU tests must explicitly use privileged_reference_readings')
    def submit(self, measurements=None, reasoning="", *, centering=None, symmetry=None, a_nm=None, c_nm=None, zero_deg=None):
        answer = dict(measurements=measurements, reasoning=reasoning, centering=centering, symmetry=symmetry, a_nm=a_nm, c_nm=c_nm, zero_deg=zero_deg)
        def action():
            from .evaluator import submission_problem
            for key in ('centering', 'symmetry', 'a_nm', 'c_nm', 'zero_deg'):
                if answer[key] is None and self.lock is not None:
                    answer[key] = copy.deepcopy(self.lock.get(key))
            problem = submission_problem(self, answer)
            if problem: raise ValueError(problem)
            self._submitted_answer = copy.deepcopy(answer)
            return {"submitted": True}
        return self._operation("submit", answer, action)
    def truth(self):return self._model.truth()
    def scene_state(self):return copy.deepcopy(dict(displayed=self._displayed,events=self.events,sample=self.sample,start=self.start,stop=self.stop,wavelength=self.wavelength,mode=self.mode))
    def on_capture_prepared(self,name,arguments,observation):
        frames=[observation]+list(observation.get('frames',[]));ids=list(self.events[-1]['ids']) if self.events else []
        self._prepared_capture=(name,copy.deepcopy(arguments),[(str(Path(f['image_path']).resolve()),list(ids) if (f.get('view') or f.get('camera'))=='peak_readings' else []) for f in frames if isinstance(f,dict) and f.get('image_path')])
    def on_model_images_selected(self,name,arguments,selected_images):
        pending=getattr(self,'_prepared_capture',None);self._prepared_capture=None
        if pending is None or pending[0]!=name or pending[1]!=arguments:return
        paths={str(Path(f['image_path']).resolve()) for f in selected_images if f.get('image_path')};self._queued_visual_receipts.update(i for path,ids in pending[2] if path in paths for i in ids)
    def on_model_inputs_delivered(self):
        if self._submitted_answer is None:mark(self,self._queued_visual_receipts)
        self._queued_visual_receipts=set()
    def capture_request(self,name,arguments,result):
        if not self.visual_only or not result.get('success') or name not in ('acquire','observe'):return None
        return dict(view='peak_readings' if name=='acquire' else arguments.get('view','overview'),capture_mode='single',tag=f'{self._episode}-{self._calls}-{arguments.get("tag",name)}'[:63])
class VisualLab(ExperimentLab):
    visual_only=True
    def privileged_reference_readings(self):
        ids=set(self.events[-1]['ids']) if self.events else set();rows=copy.deepcopy([r for r in self._displayed if r['reading_id'] in ids]);self._display_oracle=True;mark(self,ids);return rows

def create_lab(**kw):return ExperimentLab(**kw)
def create_visual_lab(**kw):return VisualLab(**kw)
def reference_solve(lab,alternative=False,submit=True):
    from .reference import solve
    return solve(lab,alternative=alternative,submit=submit)
DEMO_SHOTS={'acquire':('diffractogram','peak_readings')}


# Current developer reference: fitted displays, current public final submission.
from phybench.robot_free.current_reference import current_reference as _current_reference
reference_solve = _current_reference(reference_solve)
