"""Scientific goal, instrument semantics and final-result acceptance."""
from phybench.core.result_only import SUBMISSION_VALIDITY_CONTRACT
from phybench.robot_free.calculator import DESCRIPTION as CALCULATOR_DESCRIPTION

PROMPT = 'Determine quantitative longitudinal and transverse voltage relationships of the supplied specimen.'

TASK_PROMPT = 'Determine quantitative longitudinal and transverse voltage relationships of the supplied specimen.'

INSTRUMENT_HELP = ('Certified thickness 0.0005 m and longitudinal length/width ratio 3. Perpendicular field -2..2 T; '
 'signed current magnitude 0.05..1 mA. Digital field/current/voltage divisions are 0.001 T,0.001 '
 'mA,0.001 mV. An acquisition reports longitudinal and transverse voltages at its actual field and '
 'current. Return the signed indicated voltages.')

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

HELP = ('Certified thickness 0.0005 m and longitudinal length/width ratio 3. Perpendicular field -2..2 T; '
 'signed current magnitude 0.05..1 mA. Digital field/current/voltage divisions are 0.001 T,0.001 '
 'mA,0.001 mV. An acquisition reports longitudinal and transverse voltages at its actual field and '
 'current. Return the signed indicated voltages.')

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

PREDICTION_CONTRACT = ('Certified thickness 0.0005 m and longitudinal length/width ratio 3. Perpendicular field -2..2 T; '
 'signed current magnitude 0.05..1 mA. Digital field/current/voltage divisions are 0.001 T,0.001 '
 'mA,0.001 mV. An acquisition reports longitudinal and transverse voltages at its actual field and '
 'current. Return the signed indicated voltages.')




# Autonomous-discovery public contract; native fitting constants above are developer-only.
SCIENTIFIC_PROMPT = 'Determine quantitative longitudinal and transverse voltage relationships of the supplied specimen.'

DISCOVERY_CONTRACT = ('Determine quantitative longitudinal and transverse voltage relationships of the supplied specimen.', 'Certified thickness 0.0005 m and longitudinal length/width ratio 3. Perpendicular field -2..2 T; signed current magnitude 0.05..1 mA. Digital field/current/voltage divisions are 0.001 T,0.001 mA,0.001 mV. An acquisition reports longitudinal and transverse voltages at its actual field and current. Return the signed indicated voltages.', 'field_t, current_ma', {'longitudinal_mv': 'scalar mV', 'transverse_mv': 'scalar mV'})
DISCOVERY_PUBLIC_FIELDS = ()
