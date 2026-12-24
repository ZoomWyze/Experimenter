"""Scientific goal, instrument semantics and final-result acceptance."""
from phybench.core.result_only import SUBMISSION_VALIDITY_CONTRACT

PROMPT = ('Determine the quantitative complex impedance relationship of the supplied electrochemical cell '
 'over the available frequencies.')

TASK_PROMPT = ('Determine the quantitative complex impedance relationship of the supplied electrochemical cell '
 'over the available frequencies.')

INSTRUMENT_HELP = ('Frequency0.01..10000 Hz, selected to0.0001 Hz; sinusoidal excitation5..10 mV. A certified100 ohm '
 'resistor is available. Acquire settles five cycles then integrates3..10 integer cycles. Real and '
 'imaginary impedance readouts have0.1 ohm steps. Model input frequency_hz is the selected '
 'frequency; return signed real and imaginary impedance of the cell in ohm.')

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

HELP = ('Frequency0.01..10000 Hz, selected to0.0001 Hz; sinusoidal excitation5..10 mV. A certified100 ohm '
 'resistor is available. Acquire settles five cycles then integrates3..10 integer cycles. Real and '
 'imaginary impedance readouts have0.1 ohm steps. Model input frequency_hz is the selected '
 'frequency; return signed real and imaginary impedance of the cell in ohm.')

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

SUPPORT_CONTRACT = ('Frequency0.01..10000 Hz, selected to0.0001 Hz; sinusoidal excitation5..10 mV. A certified100 ohm '
 'resistor is available. Acquire settles five cycles then integrates3..10 integer cycles. Real and '
 'imaginary impedance readouts have0.1 ohm steps. Model input frequency_hz is the selected '
 'frequency; return signed real and imaginary impedance of the cell in ohm.')

PREDICTION_CONTRACT = ('Frequency0.01..10000 Hz, selected to0.0001 Hz; sinusoidal excitation5..10 mV. A certified100 ohm '
 'resistor is available. Acquire settles five cycles then integrates3..10 integer cycles. Real and '
 'imaginary impedance readouts have0.1 ohm steps. Model input frequency_hz is the selected '
 'frequency; return signed real and imaginary impedance of the cell in ohm.')

FIELDS = ('rs', 'rct', 'capacitance_uf', 'sigma', 'tau')

SCIENTIFIC_PROMPT = ('Determine the quantitative complex impedance relationship of the supplied electrochemical cell '
 'over the available frequencies.')

DISCOVERY_CONTRACT = ('Determine the quantitative complex impedance relationship of the supplied electrochemical cell over the available frequencies.', 'Frequency0.01..10000 Hz, selected to0.0001 Hz; sinusoidal excitation5..10 mV. A certified100 ohm resistor is available. Acquire settles five cycles then integrates3..10 integer cycles. Real and imaginary impedance readouts have0.1 ohm steps. Model input frequency_hz is the selected frequency; return signed real and imaginary impedance of the cell in ohm.', 'frequency_hz', {'real_ohm': 'scalar ohm', 'imag_ohm': 'scalar ohm'})
DISCOVERY_PUBLIC_FIELDS = ()
