"""Scientific goal, instrument semantics and final-result acceptance."""
from phybench.core.result_only import SUBMISSION_VALIDITY_CONTRACT
from phybench.robot_free.calculator import DESCRIPTION as CALCULATOR_DESCRIPTION

PROMPT = ('Determine the quantitative effluent concentration relationships of the supplied adsorbent '
 'cartridge under the available operating histories.')

TASK_PROMPT = ('Determine the quantitative effluent concentration relationships of the supplied adsorbent '
 'cartridge under the available operating histories.')

INSTRUMENT_HELP = ('Two feed species A/B, each0..1.2 mmol/L; flow0.02..0.08 L/min. A fresh cartridge starts '
 'liquid-filled with neither feed species present and resets specimen history. Set_feed and '
 'set_flow preserve cartridge state. Acquisitions last0.5..30 min and report both effluent '
 'concentrations at five equally specified fractions0.125,0.25,0.5,0.75,1 of the collection '
 'duration; readout step0.001 mmol/L. At most12 cartridges and18 acquisitions. A model history '
 'has1..3 consecutive rows [feed_a,feed_b,flow_l_min,duration_min] from a fresh cartridge. The '
 'declared model domain uses durations0.5..4 min. Return the final effluent concentrations after '
 'the last row.')

SUBMIT_CONTRACT = ('Submit response_model using the input names and measurable outputs in help.  Required scientific '
 'numbers must be finite JSON numbers, not booleans or numeric strings. The first accepted '
 'submission closes the experiment. At most 200 requests, including errors and submit, are '
 'allowed. Success requires a valid submission, budget compliance and a correct final scientific '
 'result. Measurements, reasoning, hypothesis notes and prediction records are optional diagnostic '
 'submission fields. A correct final answer may pass without measurement records. Infrastructure '
 'failures are reported separately as infra_error. Submit observation_review as a required part of '
 'the final scientific result. Its correctness is assessed together with the other final results. '
 'Assess the reliability of the acquired readings. Use status consistent and an empty readings '
 'list when none are judged unreliable; otherwise use status questioned and identify the readings '
 'using the identifiers and quantities specified by submit. Review individual recorded values: a '
 'measurement fault makes a reading unreliable only when it changes the displayed value at the '
 'instrument resolution. Do not mark unchanged values merely because other readings in the same '
 'acquisition are unreliable. This does not prescribe an experimental order or a minimum number of '
 'measurements.')

SUBMISSION_CONTRACT = ('Submit response_model using the input names and measurable outputs in help.  Required scientific '
 'numbers must be finite JSON numbers, not booleans or numeric strings. The first accepted '
 'submission closes the experiment. At most 200 requests, including errors and submit, are '
 'allowed. Success requires a valid submission, budget compliance and a correct final scientific '
 'result. Measurements, reasoning, hypothesis notes and prediction records are optional diagnostic '
 'submission fields. A correct final answer may pass without measurement records. Infrastructure '
 'failures are reported separately as infra_error. Submit observation_review as a required part of '
 'the final scientific result. Its correctness is assessed together with the other final results. '
 'Assess the reliability of the acquired readings. Use status consistent and an empty readings '
 'list when none are judged unreliable; otherwise use status questioned and identify the readings '
 'using the identifiers and quantities specified by submit. Review individual recorded values: a '
 'measurement fault makes a reading unreliable only when it changes the displayed value at the '
 'instrument resolution. Do not mark unchanged values merely because other readings in the same '
 'acquisition are unreliable. This does not prescribe an experimental order or a minimum number of '
 'measurements.')

SCIENTIFIC_PROMPT_ONLY = True

SUBMISSION_VALIDITY_CONTRACT = (' Required scientific numbers must be finite JSON numbers, not booleans or numeric strings. The '
 'first accepted submission closes the experiment. At most 200 requests, including errors and '
 'submit, are allowed. Success requires a valid submission, budget compliance and a correct final '
 'scientific result. Measurements, reasoning, hypothesis notes and prediction records are optional '
 'diagnostic submission fields. A correct final answer may pass without measurement records. '
 'Infrastructure failures are reported separately as infra_error. Submit observation_review as a '
 'required part of the final scientific result. Its correctness is assessed together with the '
 'other final results. Assess the reliability of the acquired readings. Use status consistent and '
 'an empty readings list when none are judged unreliable; otherwise use status questioned and '
 'identify the readings using the identifiers and quantities specified by submit. Review '
 'individual recorded values: a measurement fault makes a reading unreliable only when it changes '
 'the displayed value at the instrument resolution. Do not mark unchanged values merely because '
 'other readings in the same acquisition are unreliable. This does not prescribe an experimental '
 'order or a minimum number of measurements.')

SETUP = {'goal': 'Determine the quantitative effluent concentration relationships of the supplied '
         'adsorbent cartridge under the available operating histories.',
 'instruments': 'Two feed species A/B, each0..1.2 mmol/L; flow0.02..0.08 L/min. A fresh cartridge '
                'starts liquid-filled with neither feed species present and resets specimen '
                'history. Set_feed and set_flow preserve cartridge state. Acquisitions last0.5..30 '
                'min and report both effluent concentrations at five equally specified '
                'fractions0.125,0.25,0.5,0.75,1 of the collection duration; readout step0.001 '
                'mmol/L. At most12 cartridges and18 acquisitions. A model history has1..3 '
                'consecutive rows [feed_a,feed_b,flow_l_min,duration_min] from a fresh cartridge. '
                'The declared model domain uses durations0.5..4 min. Return the final effluent '
                'concentrations after the last row.',
 'model_inputs': 'history',
 'model_outputs': {'effluent_a': 'scalar mmol/L', 'effluent_b': 'scalar mmol/L'},
 'submission': 'Submit response_model with the declared outputs.  Required scientific numbers must '
               'be finite JSON numbers, not booleans or numeric strings. The first accepted '
               'submission closes the experiment. At most 200 requests, including errors and '
               'submit, are allowed. Success requires a valid submission, budget compliance and a '
               'correct final scientific result. Measurements, reasoning, hypothesis notes and '
               'prediction records are optional diagnostic submission fields. A correct final '
               'answer may pass without measurement records. Infrastructure failures are reported '
               'separately as infra_error. Submit observation_review as a required part of the '
               'final scientific result. Its correctness is assessed together with the other final '
               'results. Assess the reliability of the acquired readings. Use status consistent '
               'and an empty readings list when none are judged unreliable; otherwise use status '
               'questioned and identify the readings using the identifiers and quantities '
               'specified by submit. Review individual recorded values: a measurement fault makes '
               'a reading unreliable only when it changes the displayed value at the instrument '
               'resolution. Do not mark unchanged values merely because other readings in the same '
               'acquisition are unreliable. This does not prescribe an experimental order or a '
               'minimum number of measurements.'}

HOLDOUT = dict(feed_a=0.45, feed_b=0.75, flow=0.045, duration=6.0)

SCIENTIFIC_PROMPT = ('Determine the quantitative effluent concentration relationships of the supplied adsorbent '
 'cartridge under the available operating histories.')

DISCOVERY_CONTRACT = ('Determine the quantitative effluent concentration relationships of the supplied adsorbent cartridge under the available operating histories.', 'Two feed species A/B, each0..1.2 mmol/L; flow0.02..0.08 L/min. A fresh cartridge starts liquid-filled with neither feed species present and resets specimen history. Set_feed and set_flow preserve cartridge state. Acquisitions last0.5..30 min and report both effluent concentrations at five equally specified fractions0.125,0.25,0.5,0.75,1 of the collection duration; readout step0.001 mmol/L. At most12 cartridges and18 acquisitions. A model history has1..3 consecutive rows [feed_a,feed_b,flow_l_min,duration_min] from a fresh cartridge. The declared model domain uses durations0.5..4 min. Return the final effluent concentrations after the last row.', 'history', {'effluent_a': 'scalar mmol/L', 'effluent_b': 'scalar mmol/L'})
DISCOVERY_PUBLIC_FIELDS = ()
