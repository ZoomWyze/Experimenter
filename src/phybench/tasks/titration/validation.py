"""Public forward-prediction field grammar; locks live on the episode."""
from .contract import PREDICTION_CONTRACT as PROMPT
FIELDS={'sample_id','volume_1_ml','ph_1','volume_2_ml','ph_2'}
def validation_details(lab,answer,truth=None):
 from .evidence import assess
 _,d=assess(lab,answer)
 return dict(passed=any(p['passed'] for p in d['prediction_attempts']),attempts=d['prediction_attempts'])
def validated(lab,answer,truth=None):return validation_details(lab,answer,truth)['passed']
