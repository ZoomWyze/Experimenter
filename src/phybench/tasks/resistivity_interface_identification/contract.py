"""Scientific goal, instrument semantics and final-result acceptance."""
from phybench.core.result_only import SUBMISSION_VALIDITY_CONTRACT

PROMPT = ('Determine a quantitative electrical transfer relationship across the available electrode '
 'geometries and signed currents.')

TASK_PROMPT = ('Determine a quantitative electrical transfer relationship across the available electrode '
 'geometries and signed currents.')

INSTRUMENT_HELP = ('Nineteen surface electrodes at x=-18,-16,...,18 m on y=0. A Wenner array connects A,M,N,B at '
 'center-1.5spacing,center-0.5spacing,center+0.5spacing,center+1.5spacing; all contacts must be '
 'installed electrodes. Spacing2,4,6,8,10,12 m; integer center-6..6 m. Signed current '
 'magnitude0.05..1 mA. Current division0.001 mA, voltage0.001 mV. Return the signed indicated '
 'voltage. Air surface is insulating and far-field potential decays.')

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

HELP = ('Nineteen surface electrodes at x=-18,-16,...,18 m on y=0. A Wenner array connects A,M,N,B at '
 'center-1.5spacing,center-0.5spacing,center+0.5spacing,center+1.5spacing; all contacts must be '
 'installed electrodes. Spacing2,4,6,8,10,12 m; integer center-6..6 m. Signed current '
 'magnitude0.05..1 mA. Current division0.001 mA, voltage0.001 mV. Return the signed indicated '
 'voltage. Air surface is insulating and far-field potential decays.')

PREDICTION_CONTRACT = ('Nineteen surface electrodes at x=-18,-16,...,18 m on y=0. A Wenner array connects A,M,N,B at '
 'center-1.5spacing,center-0.5spacing,center+0.5spacing,center+1.5spacing; all contacts must be '
 'installed electrodes. Spacing2,4,6,8,10,12 m; integer center-6..6 m. Signed current '
 'magnitude0.05..1 mA. Current division0.001 mA, voltage0.001 mV. Return the signed indicated '
 'voltage. Air surface is insulating and far-field potential decays.')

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

LIMITS = {'rho_upper': 0.08, 'rho_lower': 0.08, 'depth_m': 0.08, 'dip_deg': 2.0, 'offset_mv': 0.015}

TOLERANCES = {'center_m': 0.0005, 'spacing_m': 0.0005, 'current_ma': 0.0005, 'voltage_mv': 0.0005}


# Autonomous-discovery public contract; native fitting constants above are developer-only.
SCIENTIFIC_PROMPT = ('Determine a quantitative electrical transfer relationship across the available electrode '
 'geometries and signed currents.')

DISCOVERY_CONTRACT = ('Determine a quantitative electrical transfer relationship across the available electrode geometries and signed currents.', 'Nineteen surface electrodes at x=-18,-16,...,18 m on y=0. A Wenner array connects A,M,N,B at center-1.5spacing,center-0.5spacing,center+0.5spacing,center+1.5spacing; all contacts must be installed electrodes. Spacing2,4,6,8,10,12 m; integer center-6..6 m. Signed current magnitude0.05..1 mA. Current division0.001 mA, voltage0.001 mV. Return the signed indicated voltage. Air surface is insulating and far-field potential decays.', 'center_m, spacing_m, current_ma', {'voltage_mv': 'scalar mV'})
DISCOVERY_PUBLIC_FIELDS = ()
