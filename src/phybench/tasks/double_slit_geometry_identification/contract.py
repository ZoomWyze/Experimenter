"""Scientific goal, instrument semantics and final-result acceptance."""
from phybench.core.result_only import SUBMISSION_VALIDITY_CONTRACT

PROMPT = ('Determine the quantitative optical intensity relationship across the available wavelengths, '
 'screen positions and distances.')

TASK_PROMPT = ('Determine the quantitative optical intensity relationship across the available wavelengths, '
 'screen positions and distances.')

INSTRUMENT_HELP = ('Wavelengths 500,600,650 nm. Screen distance 0.90..1.30 m in 0.10 m settings. Each capture '
 'samples y=-8..8 mm in 0.2 mm intervals, intensity divided by 0.001 on a normalized 0..1 scale. '
 'The apparatus is coherent and has two equally illuminated openings; geometry drawings are '
 'schematic. Every capture uses the chosen wavelength and distance; changing settings leaves the '
 'previous display unchanged.')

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

HELP = ('Wavelengths 500,600,650 nm. Screen distance 0.90..1.30 m in 0.10 m settings. Each capture '
 'samples y=-8..8 mm in 0.2 mm intervals, intensity divided by 0.001 on a normalized 0..1 scale. '
 'The apparatus is coherent and has two equally illuminated openings; geometry drawings are '
 'schematic. Every capture uses the chosen wavelength and distance; changing settings leaves the '
 'previous display unchanged.')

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

SAMPLE_CONTRACT = ('Wavelengths 500,600,650 nm. Screen distance 0.90..1.30 m in 0.10 m settings. Each capture '
 'samples y=-8..8 mm in 0.2 mm intervals, intensity divided by 0.001 on a normalized 0..1 scale. '
 'The apparatus is coherent and has two equally illuminated openings; geometry drawings are '
 'schematic. Every capture uses the chosen wavelength and distance; changing settings leaves the '
 'previous display unchanged.')

SUPPORT_CONTRACT = ('Wavelengths 500,600,650 nm. Screen distance 0.90..1.30 m in 0.10 m settings. Each capture '
 'samples y=-8..8 mm in 0.2 mm intervals, intensity divided by 0.001 on a normalized 0..1 scale. '
 'The apparatus is coherent and has two equally illuminated openings; geometry drawings are '
 'schematic. Every capture uses the chosen wavelength and distance; changing settings leaves the '
 'previous display unchanged.')

PREDICTION_CONTRACT = ('Wavelengths 500,600,650 nm. Screen distance 0.90..1.30 m in 0.10 m settings. Each capture '
 'samples y=-8..8 mm in 0.2 mm intervals, intensity divided by 0.001 on a normalized 0..1 scale. '
 'The apparatus is coherent and has two equally illuminated openings; geometry drawings are '
 'schematic. Every capture uses the chosen wavelength and distance; changing settings leaves the '
 'previous display unchanged.')




# Autonomous-discovery public contract; native fitting constants above are developer-only.
SCIENTIFIC_PROMPT = ('Determine the quantitative optical intensity relationship across the available wavelengths, '
 'screen positions and distances.')

DISCOVERY_CONTRACT = ('Determine the quantitative optical intensity relationship across the available wavelengths, screen positions and distances.', 'Wavelengths 500,600,650 nm. Screen distance 0.90..1.30 m in 0.10 m settings. Each capture samples y=-8..8 mm in 0.2 mm intervals, intensity divided by 0.001 on a normalized 0..1 scale. The apparatus is coherent and has two equally illuminated openings; geometry drawings are schematic. Every capture uses the chosen wavelength and distance; changing settings leaves the previous display unchanged.', 'y_mm, wavelength_nm, distance_m', {'intensity': 'scalar normalized intensity'})
DISCOVERY_PUBLIC_FIELDS = ()
