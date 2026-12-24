"""Scientific goal, instrument semantics and final-result acceptance."""
from phybench.core.result_only import SUBMISSION_VALIDITY_CONTRACT

PROMPT = ('Determine the reaction molar enthalpy and the quantitative temperature history of the supplied '
 'reacting solutions.')

TASK_PROMPT = ('Determine the reaction molar enthalpy and the quantitative temperature history of the supplied '
 'reacting solutions.')

INSTRUMENT_HELP = ('Two50 mL,1.00 mol/L stocks react in1:1 stoichiometry. Density1 g/mL, solution specific heat4.18 '
 'J/(g K), negligible cup heat capacity. Thermometer10..50 C, readout step0.05 C. '
 'place_thermometer reads each initial liquid or cup; mix combines both stocks and starts time. '
 'Only wait advances time after mixing. Model time_s is elapsed time0..600 s after mixing. Return '
 'mixture temperature and reaction enthalpy in kJ/mol of reacted equivalents; exothermic enthalpy '
 'is negative.')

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

POST_MIX_READINGS = 3

REPEAT_COUNT = 3

READING_GATE_C = 0.1

PREDICTION_GUIDE = 'Optional notebook tool. Its records and predictions never determine scientific correctness or success.'

def evidence_requirements(*args, **kwargs):
    return {'submission_and_acceptance': SUBMISSION_CONTRACT, 'instrument_semantics': INSTRUMENT_HELP}

def evidence_requirements(*args, **kwargs):
    return {'submission_and_acceptance': SUBMISSION_CONTRACT, 'instrument_semantics': INSTRUMENT_HELP}

def evidence_requirements(*args, **kwargs):
    return {'submission_and_acceptance': SUBMISSION_CONTRACT, 'instrument_semantics': INSTRUMENT_HELP}

SCIENTIFIC_PROMPT = ('Determine the reaction molar enthalpy and the quantitative temperature history of the supplied '
 'reacting solutions.')

DISCOVERY_CONTRACT = ('Determine the reaction molar enthalpy and the quantitative temperature history of the supplied reacting solutions.', 'Two50 mL,1.00 mol/L stocks react in1:1 stoichiometry. Density1 g/mL, solution specific heat4.18 J/(g K), negligible cup heat capacity. Thermometer10..50 C, readout step0.05 C. place_thermometer reads each initial liquid or cup; mix combines both stocks and starts time. Only wait advances time after mixing. Model time_s is elapsed time0..600 s after mixing. Return mixture temperature and reaction enthalpy in kJ/mol of reacted equivalents; exothermic enthalpy is negative.', 'time_s', {'temperature_c': 'scalar C', 'enthalpy_kj_mol': 'scalar kJ/mol'})
DISCOVERY_PUBLIC_FIELDS = ()
