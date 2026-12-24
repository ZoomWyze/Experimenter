"""Scientific goal, instrument semantics and final-result acceptance."""
from phybench.core.result_only import SUBMISSION_VALIDITY_CONTRACT

PROMPT = ('Determine the specimen linear density and the quantitative displacement profiles under the '
 'available driven conditions.')

TASK_PROMPT = ('Determine the specimen linear density and the quantitative displacement profiles under the '
 'available driven conditions.')

INSTRUMENT_HELP = ('String ends are fixed. Frequency5..250 Hz, tension2..8 N, length0.6..1 m, drive0.2..1 mm at '
 'x/length0.12. Two clock phases are sampled at25 positions x/length=index/24. Displacement '
 'readout step0.02 mm; frequency0.2 Hz, tension0.02 N and length0.002 m. Wait2..60 s acquires the '
 'periodic profiles. Return25-element displacement arrays for clock phases0 and90 degrees, and the '
 'specimen linear density in kg/m. Model queries use settings on the stated readout grids.')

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

HELP = ('String ends are fixed. Frequency5..250 Hz, tension2..8 N, length0.6..1 m, drive0.2..1 mm at '
 'x/length0.12. Two clock phases are sampled at25 positions x/length=index/24. Displacement '
 'readout step0.02 mm; frequency0.2 Hz, tension0.02 N and length0.002 m. Wait2..60 s acquires the '
 'periodic profiles. Return25-element displacement arrays for clock phases0 and90 degrees, and the '
 'specimen linear density in kg/m. Model queries use settings on the stated readout grids.')

PREDICTION_CONTRACT = ('String ends are fixed. Frequency5..250 Hz, tension2..8 N, length0.6..1 m, drive0.2..1 mm at '
 'x/length0.12. Two clock phases are sampled at25 positions x/length=index/24. Displacement '
 'readout step0.02 mm; frequency0.2 Hz, tension0.02 N and length0.002 m. Wait2..60 s acquires the '
 'periodic profiles. Return25-element displacement arrays for clock phases0 and90 degrees, and the '
 'specimen linear density in kg/m. Model queries use settings on the stated readout grids.')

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

TOLERANCES = {'frequency_hz': 0.1, 'tension_n': 0.01, 'length_m': 0.001, 'displacement_0_mm': 0.01, 'displacement_90_mm': 0.01}

SCIENTIFIC_PROMPT = ('Determine the specimen linear density and the quantitative displacement profiles under the '
 'available driven conditions.')

# Shared apparatus semantics; the autonomous public projection carries the same text.
INSTRUMENT_HELP += ' The drive setting is a calibrated excitation scale, not a prescribed local string displacement. The clock uses x(t)=Re[X exp(i 2 pi f t)]: phase 0 reports Re[X] and phase 90 reports -Im[X]. The two ends remain fixed. A flexible-string baseline relates the fundamental frequency to tension, length and linear density by f1=sqrt(T/mu)/(2 L).'
HELP += ' The drive setting is a calibrated excitation scale, not a prescribed local string displacement. The clock uses x(t)=Re[X exp(i 2 pi f t)]: phase 0 reports Re[X] and phase 90 reports -Im[X]. The two ends remain fixed. A flexible-string baseline relates the fundamental frequency to tension, length and linear density by f1=sqrt(T/mu)/(2 L).'
PREDICTION_CONTRACT += ' The drive setting is a calibrated excitation scale, not a prescribed local string displacement. The clock uses x(t)=Re[X exp(i 2 pi f t)]: phase 0 reports Re[X] and phase 90 reports -Im[X]. The two ends remain fixed. A flexible-string baseline relates the fundamental frequency to tension, length and linear density by f1=sqrt(T/mu)/(2 L).'

DISCOVERY_CONTRACT = ('Determine the specimen linear density and the quantitative displacement profiles under the available driven conditions.', 'The drive setting is a calibrated excitation scale, not a prescribed local string displacement. The clock uses x(t)=Re[X exp(i 2 pi f t)]: phase 0 reports Re[X] and phase 90 reports -Im[X]. The two ends remain fixed. A flexible-string baseline relates the fundamental frequency to tension, length and linear density by f1=sqrt(T/mu)/(2 L). String ends are fixed. Frequency5..250 Hz, tension2..8 N, length0.6..1 m, drive0.2..1 mm at x/length0.12. Two clock phases are sampled at25 positions x/length=index/24. Displacement readout step0.02 mm; frequency0.2 Hz, tension0.02 N and length0.002 m. Wait2..60 s acquires the periodic profiles. Return25-element displacement arrays for clock phases0 and90 degrees, and the specimen linear density in kg/m. Model queries use settings on the stated readout grids.', 'frequency_hz, tension_n, length_m, drive_mm', {'phase0_mm': '25-element array mm', 'phase90_mm': '25-element array mm', 'linear_density_kg_m': 'scalar kg/m'})
DISCOVERY_PUBLIC_FIELDS = ()
