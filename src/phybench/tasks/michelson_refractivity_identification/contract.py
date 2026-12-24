"""Scientific goal, instrument semantics and final-result acceptance."""
from phybench.core.result_only import SUBMISSION_VALIDITY_CONTRACT

PROMPT = ('Determine a quantitative fringe-count relationship for the gas-cell apparatus over its '
 'controllable domain.')

TASK_PROMPT = ('Determine a quantitative fringe-count relationship for the gas-cell apparatus over its '
 'controllable domain.')

INSTRUMENT_HELP = ('Gas-cell optical length20 mm, wavelength632.8 nm; vacuum-referenced zero. Pressure20..120 kPa '
 'in0.1 kPa settings. Temperature is measured, not controlled, and remains fixed for the specimen. '
 'Wait at least2 s for a stable acquisition. Pressure/temperature divisions0.1, fringe '
 'division0.01. Reopening preserves acquisition controls and counts; new stable waits acquire '
 'independently. Quantitative model domain is pressure80..120 kPa at the specimen temperature; '
 'temperature_c is the displayed temperature supplied with each query.')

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

HELP = ('Gas-cell optical length20 mm, wavelength632.8 nm; vacuum-referenced zero. Pressure20..120 kPa '
 'in0.1 kPa settings. Temperature is measured, not controlled, and remains fixed for the specimen. '
 'Wait at least2 s for a stable acquisition. Pressure/temperature divisions0.1, fringe '
 'division0.01. Reopening preserves acquisition controls and counts; new stable waits acquire '
 'independently. Quantitative model domain is pressure80..120 kPa at the specimen temperature; '
 'temperature_c is the displayed temperature supplied with each query.')

PREDICTION_CONTRACT = ('Gas-cell optical length20 mm, wavelength632.8 nm; vacuum-referenced zero. Pressure20..120 kPa '
 'in0.1 kPa settings. Temperature is measured, not controlled, and remains fixed for the specimen. '
 'Wait at least2 s for a stable acquisition. Pressure/temperature divisions0.1, fringe '
 'division0.01. Reopening preserves acquisition controls and counts; new stable waits acquire '
 'independently. Quantitative model domain is pressure80..120 kPa at the specimen temperature; '
 'temperature_c is the displayed temperature supplied with each query.')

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

PRESSURE_RANGE = (20.0, 120.0)

TARGET_COUNTS = (8.0, 12.0)

TARGET_TOLERANCE = 0.15

MODEL_RESIDUAL_TOLERANCE = 0.15

WINDOW_TERM_TOLERANCE = 0.35

PUBLIC_READING_FIELDS = ('reading_id', 'instrument', 'pressure_kpa', 'temperature_c', 'fringe_count', 'direction')

TOLERANCES = {'pressure_kpa': 0.05, 'temperature_c': 0.05, 'fringe_count': 0.005}

def public_reading(row):
    """Explicit allowlist shared by numerical output and privileged visual reference."""
    return {key: row[key] for key in PUBLIC_READING_FIELDS if key in row}


# Autonomous-discovery public contract; native fitting constants above are developer-only.
SCIENTIFIC_PROMPT = ('Determine a quantitative fringe-count relationship for the gas-cell apparatus over its '
 'controllable domain.')

DISCOVERY_CONTRACT = ('Determine a quantitative fringe-count relationship for the gas-cell apparatus over its controllable domain.', 'Gas-cell optical length20 mm, wavelength632.8 nm; vacuum-referenced zero. Pressure20..120 kPa in0.1 kPa settings. Temperature is measured, not controlled, and remains fixed for the specimen. Wait at least2 s for a stable acquisition. Pressure/temperature divisions0.1, fringe division0.01. Reopening preserves acquisition controls and counts; new stable waits acquire independently. Quantitative model domain is pressure80..120 kPa at the specimen temperature; temperature_c is the displayed temperature supplied with each query.', 'pressure_kpa, temperature_c', {'fringe_count': 'scalar fringe'})
DISCOVERY_PUBLIC_FIELDS = ()
