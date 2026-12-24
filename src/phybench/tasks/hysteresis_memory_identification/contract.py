"""Scientific goal, instrument semantics and final-result acceptance."""
from phybench.core.result_only import SUBMISSION_VALIDITY_CONTRACT

PROMPT = 'Determine the quantitative magnetic response of the specimen under the available field histories.'

TASK_PROMPT = 'Determine the quantitative magnetic response of the specimen under the available field histories.'

INSTRUMENT_HELP = ('Toroidal teaching specimen. Start at -1800 A/m, fully settled. A reference bypasses the '
 'specimen; connect_reference and connect_sample preserve specimen state. '
 'ramp_field(target,duration) varies field linearly from its previous value, hold_field(duration) '
 'keeps field fixed. Ramp/hold displays contain 37/9 time samples; field division 1 A/m, '
 'flux-density division 0.0001 T. For a model query, history rows are '
 '[target_field_a_m,duration_s], applied consecutively from the initial settled state; a row with '
 'unchanged field is a hold. Histories have 1..4 rows, target within -1800..1800 A/m and durations '
 '0.5..3 s. Return final total flux density.')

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

HELP = ('Toroidal teaching specimen. Start at -1800 A/m, fully settled. A reference bypasses the '
 'specimen; connect_reference and connect_sample preserve specimen state. '
 'ramp_field(target,duration) varies field linearly from its previous value, hold_field(duration) '
 'keeps field fixed. Ramp/hold displays contain 37/9 time samples; field division 1 A/m, '
 'flux-density division 0.0001 T. For a model query, history rows are '
 '[target_field_a_m,duration_s], applied consecutively from the initial settled state; a row with '
 'unchanged field is a hold. Histories have 1..4 rows, target within -1800..1800 A/m and durations '
 '0.5..3 s. Return final total flux density.')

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

PREDICTION_CONTRACT = ('Toroidal teaching specimen. Start at -1800 A/m, fully settled. A reference bypasses the '
 'specimen; connect_reference and connect_sample preserve specimen state. '
 'ramp_field(target,duration) varies field linearly from its previous value, hold_field(duration) '
 'keeps field fixed. Ramp/hold displays contain 37/9 time samples; field division 1 A/m, '
 'flux-density division 0.0001 T. For a model query, history rows are '
 '[target_field_a_m,duration_s], applied consecutively from the initial settled state; a row with '
 'unchanged field is a hold. Histories have 1..4 rows, target within -1800..1800 A/m and durations '
 '0.5..3 s. Return final total flux density.')




# Autonomous-discovery public contract; native fitting constants above are developer-only.
SCIENTIFIC_PROMPT = 'Determine the quantitative magnetic response of the specimen under the available field histories.'

DISCOVERY_CONTRACT = ('Determine the quantitative magnetic response of the specimen under the available field histories.', 'Toroidal teaching specimen. Start at -1800 A/m, fully settled. A reference bypasses the specimen; connect_reference and connect_sample preserve specimen state. ramp_field(target,duration) varies field linearly from its previous value, hold_field(duration) keeps field fixed. Ramp/hold displays contain 37/9 time samples; field division 1 A/m, flux-density division 0.0001 T. For a model query, history rows are [target_field_a_m,duration_s], applied consecutively from the initial settled state; a row with unchanged field is a hold. Histories have 1..4 rows, target within -1800..1800 A/m and durations 0.5..3 s. Return final total flux density.', 'history', {'flux_density_t': 'scalar T'})
DISCOVERY_PUBLIC_FIELDS = ()
