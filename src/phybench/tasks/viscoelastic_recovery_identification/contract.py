"""Scientific goal, instrument semantics and final-result acceptance."""


PROMPT = ('Determine the quantitative mechanical displacement relationship of the supplied specimen under '
 'the available load histories.')

TASK_PROMPT = ('Determine the quantitative mechanical displacement relationship of the supplied specimen under '
 'the available load histories.')

INSTRUMENT_HELP = ('Specimen length50 mm, section10 mm²; isothermal small strain and rigid calibrated grips. '
 'Force0..0.6 N; waits0.1..180 s, specimen age<=240 s. At most5 rested specimens. '
 'Force/time/extension divisions0.001 N,0.01 s,0.0001 mm. Only acquire creates a measurement. A '
 'model history contains consecutive [force_n,duration_s] rows from a rested unloaded specimen; '
 'force is set at the start of each row, then held for its duration. Histories1..4 rows with total '
 'duration<=240 s. Return displacement after the last hold, in mm.')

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

HELP = ('Specimen length50 mm, section10 mm²; isothermal small strain and rigid calibrated grips. '
 'Force0..0.6 N; waits0.1..180 s, specimen age<=240 s. At most5 rested specimens. '
 'Force/time/extension divisions0.001 N,0.01 s,0.0001 mm. Only acquire creates a measurement. A '
 'model history contains consecutive [force_n,duration_s] rows from a rested unloaded specimen; '
 'force is set at the start of each row, then held for its duration. Histories1..4 rows with total '
 'duration<=240 s. Return displacement after the last hold, in mm.')

PREDICTION_CONTRACT = ('Specimen length50 mm, section10 mm²; isothermal small strain and rigid calibrated grips. '
 'Force0..0.6 N; waits0.1..180 s, specimen age<=240 s. At most5 rested specimens. '
 'Force/time/extension divisions0.001 N,0.01 s,0.0001 mm. Only acquire creates a measurement. A '
 'model history contains consecutive [force_n,duration_s] rows from a rested unloaded specimen; '
 'force is set at the start of each row, then held for its duration. Histories1..4 rows with total '
 'duration<=240 s. Return displacement after the last hold, in mm.')




# Autonomous-discovery public contract; native fitting constants above are developer-only.
SCIENTIFIC_PROMPT = ('Determine the quantitative mechanical displacement relationship of the supplied specimen under '
 'the available load histories.')

DISCOVERY_CONTRACT = ('Determine the quantitative mechanical displacement relationship of the supplied specimen under the available load histories.', 'Specimen length50 mm, section10 mm²; isothermal small strain and rigid calibrated grips. Force0..0.6 N; waits0.1..180 s, specimen age<=240 s. At most5 rested specimens. Force/time/extension divisions0.001 N,0.01 s,0.0001 mm. Only acquire creates a measurement. A model history contains consecutive [force_n,duration_s] rows from a rested unloaded specimen; force is set at the start of each row, then held for its duration. Histories1..4 rows with total duration<=240 s. Return displacement after the last hold, in mm.', 'history', {'extension_mm': 'scalar mm'})
DISCOVERY_PUBLIC_FIELDS = ()
