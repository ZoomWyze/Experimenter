"""Finite specimen inventory, explicit parent mixtures and independent gel imaging."""
from phybench.core.sparse_observation import sparse_fault
import copy,math,secrets
from pathlib import Path
from phybench.core.outcomes import OutcomeLabMixin
from phybench.robot_free.evidence_receipts import mark,received
from phybench.robot_free.measured_lab import MeasuredLab,number
from .model import RestrictionModel,Fragment,redigest,partial_redigest,spectrum,resolved_spectrum,resolved_groups
from .contract import PROMPT,HELP,SUBMISSION_CONTRACT,PREDICTION_CONTRACT
VISUAL_VIEWS=('overview','reaction_rack','gel','recovery_station','band_table','instruments')
class RestrictionLab(OutcomeLabMixin,MeasuredLab):
    def private_measurement_targets(self):
        from phybench.core.observation_targets import event_channel_targets
        return event_channel_targets(self, ('distance',), row_filter=lambda row, event: str(row.get('band')) == '0')

    difficulties = ("L1", "L2", "L3", "L4")
    task_id='restriction_map_identification';views=VISUAL_VIEWS;instrument_views=('gel','band_table')
    operations=('take_aliquot','add_enzyme','incubate','load_lane','run_gel','image_lane','select_band','recover_band','partial_digest','commit_prediction')
    measurement_units={'distance':'mm','signal':'ng'};measurement_views={'distance':'gel','signal':'gel'}
    def __init__(self,**kwargs):
        super().__init__(**kwargs);self._model=RestrictionModel(self.seed,self.difficulty);self.tubes={};self.lanes={};self.events=[];self.predictions=[];self.remaining=12;self.selected=None;self.unknown_images=0;self._episode=secrets.token_hex(8);self._evidence_receipts=set();self._queued_visual_receipts=set()
    def public_setup(self):return dict(goal=PROMPT,instrument_help=HELP,submission_contract=SUBMISSION_CONTRACT,prediction_contract=PREDICTION_CONTRACT,views=list(self.views),maximum_tool_requests=200)
    def _record(self,instrument,value,unit,**condition):
        row=dict(reading_id=f'{self._episode}-r{len(self._displayed):04d}',instrument=instrument,value=float(value),unit=unit,**condition);self._displayed.append(row);self._latest[instrument]=row;return row
    def take_aliquot(self):
        def action():
            if not self.remaining or len(self.tubes)>=12:raise ValueError('no remaining aliquot or tube')
            key=str(len(self.tubes));self.tubes[key]=dict(parent=None,fragments=None,enzymes='',digested=False,recipe=dict(kind='base',enzymes='',partial=False));self.remaining-=1;return dict(tube=key,remaining_aliquots=self.remaining)
        return self._operation('take_aliquot',{},action)
    def add_enzyme(self,tube,enzyme):
        def action():
            t=self.tubes[str(tube)]
            if t.get('loaded'):raise ValueError('tube has been consumed by gel loading')
            if enzyme not in ('A','B'):raise ValueError('enzyme must be A or B')
            if enzyme in t['enzymes']:raise ValueError('enzyme already added')
            t['enzymes']+=enzyme;t['recipe']['enzymes']=t['enzymes'];t['digested']=False;return dict(tube=str(tube),enzyme=enzyme)
        return self._operation('add_enzyme',dict(tube=tube,enzyme=enzyme),action)
    def incubate(self,tube,minutes=60):
        def action():
            number(minutes,60,120,'minutes');t=self.tubes[str(tube)]
            if t.get('loaded'):raise ValueError('tube has been consumed by gel loading')
            if not t['enzymes']:raise ValueError('add enzyme before incubation')
            t['fragments']=self._model.digest(t['enzymes']) if t['parent'] is None else redigest(t['parent'],t['enzymes']);t['digested']=True;t.pop('partial',None);t['recipe']['partial']=False
            return dict(tube=str(tube),incubation_minutes=minutes)
        return self._operation('incubate',dict(tube=tube,minutes=minutes),action)
    def load_lane(self,tube):
        def action():
            if len(self.lanes)>=16:raise ValueError('gel lane capacity reached')
            if tube=='ladder':fs=[Fragment(x,(),(),50.) for x in [500,1000,2000,4000,8000,16000]];source='ladder'
            else:
                t=self.tubes[str(tube)]
                if t.get('loaded'):raise ValueError('tube already consumed; take an independent aliquot')
                if not t['digested']:raise ValueError('complete digestion before loading')
                fs=copy.deepcopy(t['fragments']);source=str(tube);t['loaded']=True
            lane=str(len(self.lanes));self.lanes[lane]=dict(fragments=fs,source=source,ran=False,recipe=dict(kind='ladder') if source=='ladder' else copy.deepcopy(t['recipe']),excisions=[],revision=0,loaded_request=self._calls);return dict(lane=lane)
        return self._operation('load_lane',dict(tube=tube),action)
    def run_gel(self,lane):
        def action():self.lanes[str(lane)]['ran']=True;return dict(lane=str(lane))
        return self._operation('run_gel',dict(lane=lane),action)
    def image_lane(self,lane):
        def action():
            l=self.lanes[str(lane)]
            if not l['ran']:raise ValueError('run the lane before imaging')
            is_sample=l['source']!='ladder';anomaly=is_sample and sparse_fault(self.seed, self.task_id, self.unknown_images) and self.difficulty in ('L2', 'L4');eid=f'{self._episode}-e{len(self.events):03d}';start=len(self._displayed)
            for i,(length,mass) in enumerate(resolved_spectrum(l['fragments'],self._model.distance)):
                self._record('distance',round(self._model.distance(length)+(.7 if anomaly and i==0 else 0),1),'mm',event_id=eid,band=str(i),lane=str(lane))
                self._record('signal',round(mass,1),'ng',event_id=eid,band=str(i),lane=str(lane))
            if is_sample:self.unknown_images+=1
            self.events.append(dict(event_id=eid,lane=str(lane),source=l['source'],anomaly=anomaly,acquired_request=self._calls,recipe=copy.deepcopy(l['recipe']),excisions=copy.deepcopy(l['excisions']),revision=l['revision'],reading_ids=[x['reading_id'] for x in self._displayed[start:]]))
            return dict(event_id=eid,lane=str(lane))
        return self._operation('image_lane',dict(lane=lane),action)
    def select_band(self,lane,distance_mm):
        def action():
            d=number(distance_mm,0,100,'distance_mm');l=self.lanes[str(lane)]
            if not l['ran'] or l['source']=='ladder':raise ValueError('select an experimental gel lane')
            groups=resolved_groups(l['fragments'],self._model.distance)
            candidates=[g for g in groups if abs(sum(self._model.distance(x)*m for x,m in g)/sum(m for x,m in g)-d)<=.2]
            if len(candidates)>1:raise ValueError('selection overlaps multiple resolved bands; select a band center')
            lengths={x for g in candidates for x,m in g}
            fs=[f for f in l['fragments'] if round(f.length,8) in lengths]
            if not fs:raise ValueError('selected region contains no recoverable band')
            event=next((e for e in reversed(self.events) if e['lane']==str(lane)),None)
            selection=dict(parent_event=event['event_id'] if event else None,distance_mm=d,selected_request=self._calls,obtained_ids=[r['reading_id'] for r in self._displayed if received(self,r['reading_id'])])
            self.selected=(str(lane),copy.deepcopy(fs),selection);return dict(lane=str(lane),selected_center_mm=d)
        return self._operation('select_band',dict(lane=lane,distance_mm=distance_mm),action)
    def recover_band(self):
        def action():
            if self.selected is None or len(self.tubes)>=12:raise ValueError('select a band and provide free tube capacity')
            lane,fs,selection=self.selected;key=str(len(self.tubes));parent=[Fragment(f.length,f.sites_a,f.sites_b,.8*f.mass_ng) for f in fs]
            self.tubes[key]=dict(parent=parent,parent_lane=lane,fragments=parent,enzymes='',digested=False,recipe=dict(kind='recovered',selection=copy.deepcopy(selection),enzymes='',partial=False));self.selected=None
            # Excising a physical band consumes it; independent lanes require new aliquots.
            for f in fs:self.lanes[lane]['fragments'].remove(f)
            self.lanes[lane].setdefault('excisions',[]).append(copy.deepcopy(selection));self.lanes[lane]['revision']=self.lanes[lane].get('revision',0)+1
            return dict(tube=key,parent_lane=lane)
        return self._operation('recover_band',{},action)
    def partial_digest(self,tube):
        def action():
            t=self.tubes[str(tube)]
            if t['parent'] is None or len(t['enzymes'])!=1:raise ValueError('select one enzyme on a recovered parent tube')
            if any(x['source']==str(tube) for x in self.lanes.values()):raise ValueError('tube already loaded')
            t['fragments']=partial_redigest(t['parent'],t['enzymes'],.5);t['digested']=True;t['partial']=True;t['recipe']['partial']=True
            return dict(tube=str(tube),calibrated_cleavage_probability=.5)
        return self._operation('partial_digest',dict(tube=tube),action)
    def commit_prediction(self,tube,fragment_lengths_bp):
        def action():
            t=self.tubes[str(tube)]
            if any(p['tube']==str(tube) for p in self.predictions):raise ValueError('this tube already has a prediction; use another unseen sample')
            if t.get('partial') or t['parent'] is None or not t['digested']:raise ValueError('predict a completed parent-fragment redigest before loading')
            parent=next((e for e in self.events if e['event_id']==t['recipe']['selection']['parent_event']),None)
            if parent is None or parent['recipe']['kind']!='base' or parent['recipe']['enzymes'] not in ('A','B'):raise ValueError('prediction requires a parent recovered directly from a complete original A or B lane')
            if any(x['source']==str(tube) for x in self.lanes.values()):raise ValueError('sample already loaded')
            if not isinstance(fragment_lengths_bp,list) or not fragment_lengths_bp:raise ValueError('provide predicted fragment lengths including multiplicities')
            values=[number(x,100,20000,'fragment_length_bp') for x in fragment_lengths_bp]
            self.predictions.append(dict(tube=str(tube),lengths=sorted(values),recipe=copy.deepcopy(t['recipe']),after_event=len(self.events),lock_request=self._calls,obtained_ids=[r['reading_id'] for r in self._displayed if received(self,r['reading_id'])]));return dict(prediction_locked=True)
        return self._operation('commit_prediction',dict(tube=tube,fragment_lengths_bp=fragment_lengths_bp),action)
    def submit(self, total_length_bp, sites_a_bp, sites_b_bp, measurements=None, reasoning=''):
        answer=dict(total_length_bp=total_length_bp,sites_a_bp=sites_a_bp,sites_b_bp=sites_b_bp,measurements=measurements,reasoning=reasoning)
        def action():
            from .evaluator import submission_problem
            problem=submission_problem(self,answer)
            if problem:raise ValueError(problem)
            self._submitted_answer=copy.deepcopy(answer);return dict(submitted=True)
        return self._operation('submit',answer,action)
    def read_instruments(self):
        def action():
            if self.visual_only:raise ValueError('use observe to read the latest image')
            ids=set(self.events[-1]['reading_ids']) if self.events else set()
            return dict(current=copy.deepcopy([r for r in self._displayed if r['reading_id'] in ids]))
        return self._operation('read_instruments',{},action)
    def reference_readings(self):raise ValueError('CPU tests must explicitly use privileged_reference_readings')
    def privileged_reference_readings(self):
        rows=copy.deepcopy(self._displayed);mark(self,[r['reading_id'] for r in rows]);return rows
    def capture_request(self,name,arguments,result):
        if not self.visual_only or not result.get('success') or name not in ('image_lane','observe'):return None
        return dict(view='band_table' if name=='image_lane' else arguments.get('view','overview'),capture_mode='single',tag=f'{self._episode}-{self._calls}-{arguments.get("tag",name)}'[:63])
    def on_capture_prepared(self,name,arguments,observation):
        frames=[observation]+list(observation.get('frames',[]));ids=list(self.events[-1]['reading_ids']) if self.events else []
        self._prepared_capture=(name,copy.deepcopy(arguments),[(str(Path(f['image_path']).resolve()),list(ids) if (f.get('view') or f.get('camera'))=='band_table' else []) for f in frames if isinstance(f,dict) and f.get('image_path')])
    def on_model_images_selected(self,name,arguments,selected_images):
        pending=getattr(self,'_prepared_capture',None);self._prepared_capture=None
        if pending is None or pending[0]!=name or pending[1]!=arguments:return
        paths={str(Path(f['image_path']).resolve()) for f in selected_images if f.get('image_path')};self._queued_visual_receipts.update(i for path,ids in pending[2] if path in paths for i in ids)
    def on_model_inputs_delivered(self):mark(self,self._queued_visual_receipts);self._queued_visual_receipts.clear()
    def on_model_images_discarded(self):self._queued_visual_receipts.clear()
    def scene_state(self):return copy.deepcopy(dict(displayed=self._displayed,events=self.events,tube_count=len(self.tubes),lane_count=len(self.lanes),remaining=self.remaining))
    def truth(self):return self._model.truth()
class RestrictionVisualLab(RestrictionLab):visual_only=True
def create_lab(**kwargs):return RestrictionLab(**kwargs)
def create_visual_lab(**kwargs):return RestrictionVisualLab(**kwargs)
from .evaluator import evaluate_episode
from .reference_agent import reference_solve


# Current developer reference: fitted displays, current public final submission.
from phybench.robot_free.current_reference import current_reference as _current_reference
reference_solve = _current_reference(reference_solve)
