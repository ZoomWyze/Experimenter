"""Scientific goal, instrument semantics and final-result acceptance."""
from phybench.robot_free.calculator import DESCRIPTION as CALCULATOR_DESCRIPTION
from phybench.core.result_only import SUBMISSION_VALIDITY_CONTRACT

PROMPT = ('Determine quantitative collected-water and permeate-conductivity relationships for the membrane '
 'under the available operating histories.')

TASK_PROMPT = ('Determine quantitative collected-water and permeate-conductivity relationships for the membrane '
 'under the available operating histories.')

INSTRUMENT_HELP = ('Area 0.010 m². Pressure 4..20 bar, crossflow 0.05..0.30 m/s, certified feed 0..50 mM. Each fresh '
 '600 mL bottle replaces the remaining feed. A fresh coupon resets specimen history; pressure/feed '
 'changes do not. A timed collection lasts 0.1..2 min and advances the apparatus. Water density 1 '
 'g/mL; pressure division 0.01 bar, mass 0.001 g, conductivity 0.001 mS/cm, time 0.01 min. '
 'Conductivity of a prepared salt standard is 0.12 times its concentration in mM. At most14 '
 'coupons,24 bottles,24 collection windows. Model history rows are '
 '[pressure_bar,crossflow_m_s,feed_mM,duration_min] on one fresh coupon; use1..4 rows. Each row '
 'has an independent fresh feed bottle. Return mass and conductivity of the last timed collection, '
 'not a snapshot or sum of all collectors.')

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

PREDICTION_CONTRACT = ('Area 0.010 m². Pressure 4..20 bar, crossflow 0.05..0.30 m/s, certified feed 0..50 mM. Each fresh '
 '600 mL bottle replaces the remaining feed. A fresh coupon resets specimen history; pressure/feed '
 'changes do not. A timed collection lasts 0.1..2 min and advances the apparatus. Water density 1 '
 'g/mL; pressure division 0.01 bar, mass 0.001 g, conductivity 0.001 mS/cm, time 0.01 min. '
 'Conductivity of a prepared salt standard is 0.12 times its concentration in mM. At most14 '
 'coupons,24 bottles,24 collection windows. Model history rows are '
 '[pressure_bar,crossflow_m_s,feed_mM,duration_min] on one fresh coupon; use1..4 rows. Each row '
 'has an independent fresh feed bottle. Return mass and conductivity of the last timed collection, '
 'not a snapshot or sum of all collectors.')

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

APPARATUS = {'goal': 'Determine quantitative collected-water and permeate-conductivity relationships for the '
         'membrane under the available operating histories.',
 'instruments': 'Area 0.010 m². Pressure 4..20 bar, crossflow 0.05..0.30 m/s, certified feed 0..50 '
                'mM. Each fresh 600 mL bottle replaces the remaining feed. A fresh coupon resets '
                'specimen history; pressure/feed changes do not. A timed collection lasts 0.1..2 '
                'min and advances the apparatus. Water density 1 g/mL; pressure division 0.01 bar, '
                'mass 0.001 g, conductivity 0.001 mS/cm, time 0.01 min. Conductivity of a prepared '
                'salt standard is 0.12 times its concentration in mM. At most14 coupons,24 '
                'bottles,24 collection windows. Model history rows are '
                '[pressure_bar,crossflow_m_s,feed_mM,duration_min] on one fresh coupon; use1..4 '
                'rows. Each row has an independent fresh feed bottle. Return mass and conductivity '
                'of the last timed collection, not a snapshot or sum of all collectors.',
 'model_inputs': 'history',
 'model_outputs': {'collection_mass_g': 'scalar g', 'permeate_conductivity_ms_cm': 'scalar mS/cm'},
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

HOLDOUT = [dict(pressure=11.0, crossflow=0.17, feed=35.0, duration=1.0), dict(pressure=17.0, crossflow=0.11, feed=35.0, duration=1.0)]





# Autonomous-discovery public contract; native fitting constants above are developer-only.
SCIENTIFIC_PROMPT = ('Determine quantitative collected-water and permeate-conductivity relationships for the membrane '
 'under the available operating histories.')

DISCOVERY_CONTRACT = ('Determine quantitative collected-water and permeate-conductivity relationships for the membrane under the available operating histories.', 'Area 0.010 m². Pressure 4..20 bar, crossflow 0.05..0.30 m/s, certified feed 0..50 mM. Each fresh 600 mL bottle replaces the remaining feed. A fresh coupon resets specimen history; pressure/feed changes do not. A timed collection lasts 0.1..2 min and advances the apparatus. Water density 1 g/mL; pressure division 0.01 bar, mass 0.001 g, conductivity 0.001 mS/cm, time 0.01 min. Conductivity of a prepared salt standard is 0.12 times its concentration in mM. At most14 coupons,24 bottles,24 collection windows. Model history rows are [pressure_bar,crossflow_m_s,feed_mM,duration_min] on one fresh coupon; use1..4 rows. Each row has an independent fresh feed bottle. Return mass and conductivity of the last timed collection, not a snapshot or sum of all collectors.', 'history', {'collection_mass_g': 'scalar g', 'permeate_conductivity_ms_cm': 'scalar mS/cm'})
DISCOVERY_PUBLIC_FIELDS = ()
