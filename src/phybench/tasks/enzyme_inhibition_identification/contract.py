"""Scientific goal, instrument semantics and final-result acceptance."""
from phybench.core.result_only import SUBMISSION_VALIDITY_CONTRACT

PROMPT = ('Determine the quantitative reaction-progress relationship of the enzyme system over the '
 'available preparations and elapsed times.')

TASK_PROMPT = ('Determine the quantitative reaction-progress relationship of the enzyme system over the '
 'available preparations and elapsed times.')

INSTRUMENT_HELP = ('Fresh1 mL cuvettes, fixed pH and25 C. Substrate stock10 mM,5..800 uL; inhibitor stock5 mM,0..300 '
 'uL; total stock volumes<=980 uL, fill remaining volume with buffer. measure_standard uses a '
 'supplied product concentration to calibrate the photometer. Absorbance readout step0.0001 AU. '
 'Add enzyme to start a fresh reaction; acquire duration10..120 s returns initial, midpoint and '
 'final readings at0.1 s time steps. Model inputs are initial substrate and inhibitor '
 'concentrations in mM and elapsed seconds; model time is0 or5..120 s. Return indicated absorbance '
 'for a fresh preparation.')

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

HELP = ('Fresh1 mL cuvettes, fixed pH and25 C. Substrate stock10 mM,5..800 uL; inhibitor stock5 mM,0..300 '
 'uL; total stock volumes<=980 uL, fill remaining volume with buffer. measure_standard uses a '
 'supplied product concentration to calibrate the photometer. Absorbance readout step0.0001 AU. '
 'Add enzyme to start a fresh reaction; acquire duration10..120 s returns initial, midpoint and '
 'final readings at0.1 s time steps. Model inputs are initial substrate and inhibitor '
 'concentrations in mM and elapsed seconds; model time is0 or5..120 s. Return indicated absorbance '
 'for a fresh preparation.')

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

PREDICTION_CONTRACT = ('Fresh1 mL cuvettes, fixed pH and25 C. Substrate stock10 mM,5..800 uL; inhibitor stock5 mM,0..300 '
 'uL; total stock volumes<=980 uL, fill remaining volume with buffer. measure_standard uses a '
 'supplied product concentration to calibrate the photometer. Absorbance readout step0.0001 AU. '
 'Add enzyme to start a fresh reaction; acquire duration10..120 s returns initial, midpoint and '
 'final readings at0.1 s time steps. Model inputs are initial substrate and inhibitor '
 'concentrations in mM and elapsed seconds; model time is0 or5..120 s. Return indicated absorbance '
 'for a fresh preparation.')

FIELDS = ('vmax', 'km', 'ki', 'rho', 'ks')

SCIENTIFIC_PROMPT = ('Determine the quantitative reaction-progress relationship of the enzyme system over the '
 'available preparations and elapsed times.')

DISCOVERY_CONTRACT = ('Determine the quantitative reaction-progress relationship of the enzyme system over the available preparations and elapsed times.', 'Fresh1 mL cuvettes, fixed pH and25 C. Substrate stock10 mM,5..800 uL; inhibitor stock5 mM,0..300 uL; total stock volumes<=980 uL, fill remaining volume with buffer. measure_standard uses a supplied product concentration to calibrate the photometer. Absorbance readout step0.0001 AU. Add enzyme to start a fresh reaction; acquire duration10..120 s returns initial, midpoint and final readings at0.1 s time steps. Model inputs are initial substrate and inhibitor concentrations in mM and elapsed seconds; model time is0 or5..120 s. Return indicated absorbance for a fresh preparation.', 'substrate_mm, inhibitor_mm, time_s', {'absorbance': 'scalar AU'})
DISCOVERY_PUBLIC_FIELDS = ()
