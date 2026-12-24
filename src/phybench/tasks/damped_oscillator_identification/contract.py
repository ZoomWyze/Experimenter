"""Scientific goal, instrument semantics and final-result acceptance."""
from phybench.core.result_only import SUBMISSION_VALIDITY_CONTRACT

PROMPT = ('Determine quantitative free and driven motion relationships of the apparatus over its available '
 'controls.')

TASK_PROMPT = ('Determine quantitative free and driven motion relationships of the apparatus over its available '
 'controls.')

INSTRUMENT_HELP = ('Set frequency 2..5 Hz and calibrated force divided by stiffness 0.10..0.30 mm. A free record '
 'starts at a nominal 1 mm envelope and has nine times 0.0..0.8 s at 0.1 s intervals. The '
 'generator reports frequency at 0.01 Hz and drive at 0.001 mm; motion amplitude resolves 0.001 '
 'mm, lag phase 0.1 deg. Driven amplitude and phase are steady periodic measurements. '
 'Free-envelope and driven-response outputs are independent experimental modes.')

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

HELP = ('Set frequency 2..5 Hz and calibrated force divided by stiffness 0.10..0.30 mm. A free record '
 'starts at a nominal 1 mm envelope and has nine times 0.0..0.8 s at 0.1 s intervals. The '
 'generator reports frequency at 0.01 Hz and drive at 0.001 mm; motion amplitude resolves 0.001 '
 'mm, lag phase 0.1 deg. Driven amplitude and phase are steady periodic measurements. '
 'Free-envelope and driven-response outputs are independent experimental modes.')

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

PREDICTION_CONTRACT = ('Set frequency 2..5 Hz and calibrated force divided by stiffness 0.10..0.30 mm. A free record '
 'starts at a nominal 1 mm envelope and has nine times 0.0..0.8 s at 0.1 s intervals. The '
 'generator reports frequency at 0.01 Hz and drive at 0.001 mm; motion amplitude resolves 0.001 '
 'mm, lag phase 0.1 deg. Driven amplitude and phase are steady periodic measurements. '
 'Free-envelope and driven-response outputs are independent experimental modes.')

FIELDS = ('natural_frequency_hz', 'damping_ratio')

LIMITS = (0.06, 0.15)


# Autonomous-discovery public contract; native fitting constants above are developer-only.
SCIENTIFIC_PROMPT = ('Determine quantitative free and driven motion relationships of the apparatus over its available '
 'controls.')

DISCOVERY_CONTRACT = ('Determine quantitative free and driven motion relationships of the apparatus over its available controls.', 'Set frequency 2..5 Hz and calibrated force divided by stiffness 0.10..0.30 mm. A free record starts at a nominal 1 mm envelope and has nine times 0.0..0.8 s at 0.1 s intervals. The generator reports frequency at 0.01 Hz and drive at 0.001 mm; motion amplitude resolves 0.001 mm, lag phase 0.1 deg. Driven amplitude and phase are steady periodic measurements. Free-envelope and driven-response outputs are independent experimental modes.', 'frequency_hz, drive_mm, time_s', {'amplitude_mm': 'scalar mm', 'phase_deg': 'scalar lag degrees', 'decay_mm': 'scalar envelope mm'})
DISCOVERY_PUBLIC_FIELDS = ()
