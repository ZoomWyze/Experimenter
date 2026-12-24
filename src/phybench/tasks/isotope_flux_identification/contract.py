"""Scientific goal, instrument semantics and final-result acceptance."""
from phybench.core.result_only import SUBMISSION_VALIDITY_CONTRACT

PROMPT = ('Determine oxidative branch flux and the quantitative isotope-distribution response of the '
 'supplied carbon-labeling specimen.')

TASK_PROMPT = ('Determine oxidative branch flux and the quantitative isotope-distribution response of the '
 'supplied carbon-labeling specimen.')

INSTRUMENT_HELP = ('Six equilibrated tracer preparations are available in order '
 '100000,010000,110000,000001,000111,111111. Fragment channels are '
 'GAP_full,GAP_C23,GAP_C1,R5P_full,F6P_full in that order. A tracer 1 has 99% 13C, a 0 has natural '
 'abundance 1.07%. Parent peaks report label counts, not positions. Ion areas are 10000 times '
 'fraction with 1-count divisions. Supplied reference has four equal bins. Fresh injections create '
 'independent records; reopening preserves them. Model inputs tracer_index=0..5 and '
 'channel_index=0..4 select these preparations/channels. Return a seven-element mass-fraction '
 'vector in M+0..M+6 order, padding bins beyond the fragment carbon count with zero. GAP_full '
 'retains all three GAP carbons, GAP_C23 retains positions2,3 and GAP_C1 position1; R5P_full '
 'retains five carbons and F6P_full six. The known one-way reference transfers G6P abcdef to F6P '
 'abcdef; oxidative cleavage removes carbon1 into CO2, and pentose rearrangements conserve the '
 'remaining carbon atoms. Reference carbon maps: TKT1 X5P abcde + R5P fghij -> GAP cde + S7P '
 'abfghij; TAL S7P abcdefg + GAP hij -> F6P abchij + E4P defg; TKT2 X5P abcde + E4P fghi -> F6P '
 'abfghi + GAP cde; aldolase/TPI F6P abcdef -> GAP cba + GAP def. Net glucose uptake is normalized '
 'to1; oxidative loss exports one CO2 per oxidative branch flux. An unknown natural-abundance '
 'input and a non-exchanging pentose reservoir can affect isotope fractions. Oxidative flux is '
 'in0.1..0.8 mol per mol net glucose input. No molecular-name assignment is required.')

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

HELP = ('Six equilibrated tracer preparations are available in order '
 '100000,010000,110000,000001,000111,111111. Fragment channels are '
 'GAP_full,GAP_C23,GAP_C1,R5P_full,F6P_full in that order. A tracer 1 has 99% 13C, a 0 has natural '
 'abundance 1.07%. Parent peaks report label counts, not positions. Ion areas are 10000 times '
 'fraction with 1-count divisions. Supplied reference has four equal bins. Fresh injections create '
 'independent records; reopening preserves them. Model inputs tracer_index=0..5 and '
 'channel_index=0..4 select these preparations/channels. Return a seven-element mass-fraction '
 'vector in M+0..M+6 order, padding bins beyond the fragment carbon count with zero. GAP_full '
 'retains all three GAP carbons, GAP_C23 retains positions2,3 and GAP_C1 position1; R5P_full '
 'retains five carbons and F6P_full six. The known one-way reference transfers G6P abcdef to F6P '
 'abcdef; oxidative cleavage removes carbon1 into CO2, and pentose rearrangements conserve the '
 'remaining carbon atoms. Reference carbon maps: TKT1 X5P abcde + R5P fghij -> GAP cde + S7P '
 'abfghij; TAL S7P abcdefg + GAP hij -> F6P abchij + E4P defg; TKT2 X5P abcde + E4P fghi -> F6P '
 'abfghi + GAP cde; aldolase/TPI F6P abcdef -> GAP cba + GAP def. Net glucose uptake is normalized '
 'to1; oxidative loss exports one CO2 per oxidative branch flux. An unknown natural-abundance '
 'input and a non-exchanging pentose reservoir can affect isotope fractions. Oxidative flux is '
 'in0.1..0.8 mol per mol net glucose input. No molecular-name assignment is required.')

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

PREDICTION_CONTRACT = ('Six equilibrated tracer preparations are available in order '
 '100000,010000,110000,000001,000111,111111. Fragment channels are '
 'GAP_full,GAP_C23,GAP_C1,R5P_full,F6P_full in that order. A tracer 1 has 99% 13C, a 0 has natural '
 'abundance 1.07%. Parent peaks report label counts, not positions. Ion areas are 10000 times '
 'fraction with 1-count divisions. Supplied reference has four equal bins. Fresh injections create '
 'independent records; reopening preserves them. Model inputs tracer_index=0..5 and '
 'channel_index=0..4 select these preparations/channels. Return a seven-element mass-fraction '
 'vector in M+0..M+6 order, padding bins beyond the fragment carbon count with zero. GAP_full '
 'retains all three GAP carbons, GAP_C23 retains positions2,3 and GAP_C1 position1; R5P_full '
 'retains five carbons and F6P_full six. The known one-way reference transfers G6P abcdef to F6P '
 'abcdef; oxidative cleavage removes carbon1 into CO2, and pentose rearrangements conserve the '
 'remaining carbon atoms. Reference carbon maps: TKT1 X5P abcde + R5P fghij -> GAP cde + S7P '
 'abfghij; TAL S7P abcdefg + GAP hij -> F6P abchij + E4P defg; TKT2 X5P abcde + E4P fghi -> F6P '
 'abfghi + GAP cde; aldolase/TPI F6P abcdef -> GAP cba + GAP def. Net glucose uptake is normalized '
 'to1; oxidative loss exports one CO2 per oxidative branch flux. An unknown natural-abundance '
 'input and a non-exchanging pentose reservoir can affect isotope fractions. Oxidative flux is '
 'in0.1..0.8 mol per mol net glucose input. No molecular-name assignment is required.')

DISCOVERY_CONTRACT = ('Determine oxidative branch flux and the quantitative isotope-distribution response of the supplied carbon-labeling specimen.', 'Six equilibrated tracer preparations are available in order 100000,010000,110000,000001,000111,111111. Fragment channels are GAP_full,GAP_C23,GAP_C1,R5P_full,F6P_full in that order. A tracer 1 has 99% 13C, a 0 has natural abundance 1.07%. Parent peaks report label counts, not positions. Ion areas are 10000 times fraction with 1-count divisions. Supplied reference has four equal bins. Fresh injections create independent records; reopening preserves them. Model inputs tracer_index=0..5 and channel_index=0..4 select these preparations/channels. Return a seven-element mass-fraction vector in M+0..M+6 order, padding bins beyond the fragment carbon count with zero. GAP_full retains all three GAP carbons, GAP_C23 retains positions2,3 and GAP_C1 position1; R5P_full retains five carbons and F6P_full six. The known one-way reference transfers G6P abcdef to F6P abcdef; oxidative cleavage removes carbon1 into CO2, and pentose rearrangements conserve the remaining carbon atoms. Reference carbon maps: TKT1 X5P abcde + R5P fghij -> GAP cde + S7P abfghij; TAL S7P abcdefg + GAP hij -> F6P abchij + E4P defg; TKT2 X5P abcde + E4P fghi -> F6P abfghi + GAP cde; aldolase/TPI F6P abcdef -> GAP cba + GAP def. Net glucose uptake is normalized to1; oxidative loss exports one CO2 per oxidative branch flux. An unknown natural-abundance input and a non-exchanging pentose reservoir can affect isotope fractions. Oxidative flux is in0.1..0.8 mol per mol net glucose input. No molecular-name assignment is required.', 'tracer_index, channel_index', {'mass_fractions': 'seven-element array, dimensionless fractions', 'oxidative_flux': 'scalar mol per mol net glucose input'})
DISCOVERY_PUBLIC_FIELDS = ()
