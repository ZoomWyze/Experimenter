"""Scientific goal, instrument semantics and final-result acceptance."""
from phybench.core.result_only import SUBMISSION_VALIDITY_CONTRACT

PROMPT = ('Determine the quantitative steady temperature relationship along the supplied rod over the '
 'available heating powers.')

TASK_PROMPT = ('Determine the quantitative steady temperature relationship along the supplied rod over the '
 'available heating powers.')

INSTRUMENT_HELP = ('Insulated rod200 mm long and20 mm diameter; cold end at20 C. Five thermometer channels are '
 'at0,50,100,150,200 mm. Power5..15 W at0.1 W divisions; temperature0.1 C. wait_steady '
 'for600..3600 s acquires a steady profile. A model query supplies power and one installed '
 'thermometer coordinate. Return absolute temperature.')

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

HELP = ('Insulated rod200 mm long and20 mm diameter; cold end at20 C. Five thermometer channels are '
 'at0,50,100,150,200 mm. Power5..15 W at0.1 W divisions; temperature0.1 C. wait_steady '
 'for600..3600 s acquires a steady profile. A model query supplies power and one installed '
 'thermometer coordinate. Return absolute temperature.')

PREDICTION_CONTRACT = ('Insulated rod200 mm long and20 mm diameter; cold end at20 C. Five thermometer channels are '
 'at0,50,100,150,200 mm. Power5..15 W at0.1 W divisions; temperature0.1 C. wait_steady '
 'for600..3600 s acquires a steady profile. A model query supplies power and one installed '
 'thermometer coordinate. Return absolute temperature.')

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




# Autonomous-discovery public contract; native fitting constants above are developer-only.
SCIENTIFIC_PROMPT = ('Determine the quantitative steady temperature relationship along the supplied rod over the '
 'available heating powers.')

DISCOVERY_CONTRACT = ('Determine the quantitative steady temperature relationship along the supplied rod over the available heating powers.', 'Insulated rod200 mm long and20 mm diameter; cold end at20 C. Five thermometer channels are at0,50,100,150,200 mm. Power5..15 W at0.1 W divisions; temperature0.1 C. wait_steady for600..3600 s acquires a steady profile. A model query supplies power and one installed thermometer coordinate. Return absolute temperature.', 'power_w, position_mm', {'temperature_c': 'scalar C'})
DISCOVERY_PUBLIC_FIELDS = ()
