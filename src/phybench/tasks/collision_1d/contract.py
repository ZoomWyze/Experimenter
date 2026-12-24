"""Scientific goal, instrument semantics and final-result acceptance."""
from phybench.core.result_only import SUBMISSION_VALIDITY_CONTRACT

PROMPT = ('Determine restitution and the quantitative velocity relationship across one-dimensional cart '
 'collisions.')

TASK_PROMPT = ('Determine restitution and the quantitative velocity relationship across one-dimensional cart '
 'collisions.')

INSTRUMENT_HELP = 'Calibrated cart masses 200,350,500 g. Configure signed approach velocities -0.8..0.8 m/s with velocity_a_m_s-velocity_b_m_s=0.25..1.20 m/s. Calibrate each selected mass first. The mass scale resolves 0.001 kg. Bidirectional coast calibrations have twelve samples at 0.005 m/s divisions over 0.5..5 s, with initial speed magnitude 0.15..0.80 m/s. Double photogate separation 0.10 m, timestamp division 0.000001 s relative to the measured contact marker; beam order specifies direction. The closest beam is crossed 0.02 s before or after contact. Missing crossings have no timing pair. Only the latest event of each instrument can be reopened. Model inputs are the selected masses in grams and signed velocities immediately before contact. Return both signed velocities immediately after contact and restitution. Momentum is p=m*v; restitution is the relative separation speed divided by relative approach speed. Use the full available approach domain.'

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

INSTRUMENT_CONTRACT = 'Calibrated cart masses 200,350,500 g. Configure signed approach velocities -0.8..0.8 m/s with velocity_a_m_s-velocity_b_m_s=0.25..1.20 m/s. Calibrate each selected mass first. The mass scale resolves 0.001 kg. Bidirectional coast calibrations have twelve samples at 0.005 m/s divisions over 0.5..5 s, with initial speed magnitude 0.15..0.80 m/s. Double photogate separation 0.10 m, timestamp division 0.000001 s relative to the measured contact marker; beam order specifies direction. The closest beam is crossed 0.02 s before or after contact. Missing crossings have no timing pair. Only the latest event of each instrument can be reopened. Model inputs are the selected masses in grams and signed velocities immediately before contact. Return both signed velocities immediately after contact and restitution. Momentum is p=m*v; restitution is the relative separation speed divided by relative approach speed. Use the full available approach domain.'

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



DISCOVERY_CONTRACT = ('Determine restitution and the quantitative velocity relationship across one-dimensional cart collisions.', 'Calibrated cart masses 200,350,500 g. Configure signed approach velocities -0.8..0.8 m/s with velocity_a_m_s-velocity_b_m_s=0.25..1.20 m/s. Calibrate each selected mass first. The mass scale resolves 0.001 kg. Bidirectional coast calibrations have twelve samples at 0.005 m/s divisions over 0.5..5 s, with initial speed magnitude 0.15..0.80 m/s. Double photogate separation 0.10 m, timestamp division 0.000001 s relative to the measured contact marker; beam order specifies direction. The closest beam is crossed 0.02 s before or after contact. Missing crossings have no timing pair. Only the latest event of each instrument can be reopened. Model inputs are the selected masses in grams and signed velocities immediately before contact. Return both signed velocities immediately after contact and restitution. Momentum is p=m*v; restitution is the relative separation speed divided by relative approach speed. Use the full available approach domain.', 'mass_a_g, mass_b_g, velocity_a_m_s, velocity_b_m_s', {'velocity_a_after_m_s': 'scalar m/s', 'velocity_b_after_m_s': 'scalar m/s', 'restitution': 'scalar dimensionless'})
DISCOVERY_PUBLIC_FIELDS = ('allowed_masses_g', 'velocity_range_m_s', 'relative_speed_range_m_s', 'gate_spacing_m', 'timestamp_noise_std_s', 'mass_calibration_noise_std_kg', 'restitution_jitter_std')
