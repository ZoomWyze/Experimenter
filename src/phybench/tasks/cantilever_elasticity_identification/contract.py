"""Scientific goal, instrument semantics and final-result acceptance."""
from phybench.core.result_only import SUBMISSION_VALIDITY_CONTRACT

PROMPT = ('Determine Young modulus and the quantitative incremental tip-deflection relationship across the '
 'available beam lengths and loads.')

TASK_PROMPT = ('Determine Young modulus and the quantitative incremental tip-deflection relationship across the '
 'available beam lengths and loads.')

INSTRUMENT_HELP = ('Rectangular uniform beam, small elastic deflections. Marked free lengths 100,140,180,220 mm and '
 'calibrated loads 0.5,1.0,1.5 N. Measure width and thickness with the caliper at 0.01 mm '
 'divisions; length division 1 mm, load 0.01 N, dial 0.01 mm over 0..12 mm. Unload before changing '
 'length or load. Acquire an unloaded zero for each setting and subtract it from the loaded dial '
 'reading. New acquisitions create independent events; reopening preserves the event. The usual '
 'rigid-support Euler-Bernoulli reference is deflection=F*L**3/(3*E*I), with rectangular second '
 'moment I=width*thickness**3/12. Model inputs select one marked length and one calibrated load. '
 'Return incremental tip deflection in mm and Young modulus in GPa.')

SUBMIT_CONTRACT = ('Submit response_model with the inputs and measurable outputs in help.  Required scientific '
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

SUBMISSION_CONTRACT = ('Submit response_model with the inputs and measurable outputs in help.  Required scientific '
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



DISCOVERY_CONTRACT = ('Determine Young modulus and the quantitative incremental tip-deflection relationship across the available beam lengths and loads.', 'Rectangular uniform beam, small elastic deflections. Marked free lengths 100,140,180,220 mm and calibrated loads 0.5,1.0,1.5 N. Measure width and thickness with the caliper at 0.01 mm divisions; length division 1 mm, load 0.01 N, dial 0.01 mm over 0..12 mm. Unload before changing length or load. Acquire an unloaded zero for each setting and subtract it from the loaded dial reading. New acquisitions create independent events; reopening preserves the event. The usual rigid-support Euler-Bernoulli reference is deflection=F*L**3/(3*E*I), with rectangular second moment I=width*thickness**3/12. Model inputs select one marked length and one calibrated load. Return incremental tip deflection in mm and Young modulus in GPa.', 'length_mm, load_n', {'deflection_mm': 'scalar mm', 'young_modulus_gpa': 'scalar GPa'})
DISCOVERY_PUBLIC_FIELDS = ()
