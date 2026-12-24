"""Scientific goal, instrument semantics and final-result acceptance."""
from phybench.core.result_only import SUBMISSION_VALIDITY_CONTRACT

PROMPT = ('Determine a quantitative stopping-potential relationship of the supplied photoemission apparatus '
 'over its available controls.')

TASK_PROMPT = ('Determine a quantitative stopping-potential relationship of the supplied photoemission apparatus '
 'over its available controls.')

INSTRUMENT_HELP = ('Frequencies5,5.75,6.5,7.25,8 times10^14 Hz; intensity0.25..1 in0.01 steps, reverse bias0..3.6 V '
 'in0.01 steps. Frequency display uses10^14 Hz units at0.01 divisions, intensity0.01, voltage0.01 '
 'V and photocurrent0.001 nA. apply_voltage acquires a fresh complete event. Stopping potential is '
 'the reverse voltage where the physical photocurrent becomes zero; estimate it from the '
 'current-voltage response. Return volts. Reopening an event preserves the original displayed '
 'values.')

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

HELP = ('Frequencies5,5.75,6.5,7.25,8 times10^14 Hz; intensity0.25..1 in0.01 steps, reverse bias0..3.6 V '
 'in0.01 steps. Frequency display uses10^14 Hz units at0.01 divisions, intensity0.01, voltage0.01 '
 'V and photocurrent0.001 nA. apply_voltage acquires a fresh complete event. Stopping potential is '
 'the reverse voltage where the physical photocurrent becomes zero; estimate it from the '
 'current-voltage response. Return volts. Reopening an event preserves the original displayed '
 'values.')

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

PREDICTION_CONTRACT = ('Frequencies5,5.75,6.5,7.25,8 times10^14 Hz; intensity0.25..1 in0.01 steps, reverse bias0..3.6 V '
 'in0.01 steps. Frequency display uses10^14 Hz units at0.01 divisions, intensity0.01, voltage0.01 '
 'V and photocurrent0.001 nA. apply_voltage acquires a fresh complete event. Stopping potential is '
 'the reverse voltage where the physical photocurrent becomes zero; estimate it from the '
 'current-voltage response. Return volts. Reopening an event preserves the original displayed '
 'values.')

UNITS = dict(frequency_Hz='x10^14 Hz', intensity='relative', bias_V='V', photocurrent='nA')

TOLERANCES = dict(frequency_Hz=0.005, intensity=0.005, bias_V=0.005, photocurrent=0.0005)


# Autonomous-discovery public contract; native fitting constants above are developer-only.
SCIENTIFIC_PROMPT = ('Determine a quantitative stopping-potential relationship of the supplied photoemission apparatus '
 'over its available controls.')

DISCOVERY_CONTRACT = ('Determine a quantitative stopping-potential relationship of the supplied photoemission apparatus over its available controls.', 'Frequencies5,5.75,6.5,7.25,8 times10^14 Hz; intensity0.25..1 in0.01 steps, reverse bias0..3.6 V in0.01 steps. Frequency display uses10^14 Hz units at0.01 divisions, intensity0.01, voltage0.01 V and photocurrent0.001 nA. apply_voltage acquires a fresh complete event. Stopping potential is the reverse voltage where the physical photocurrent becomes zero; estimate it from the current-voltage response. Return volts. Reopening an event preserves the original displayed values.', 'frequency_hz, intensity', {'stopping_potential_v': 'scalar V'})
DISCOVERY_PUBLIC_FIELDS = ()
