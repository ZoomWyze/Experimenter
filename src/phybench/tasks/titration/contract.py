"""Scientific goal, instrument semantics and final-result acceptance."""


PROMPT = ('Determine a quantitative pH relationship for titration of the supplied sample with standardized '
 'titrant.')

TASK_PROMPT = ('Determine a quantitative pH relationship for titration of the supplied sample with standardized '
 'titrant.')

INSTRUMENT_HELP = ('Each fresh aliquot contains25.00 mL sample and50 mL water, at25 C. Standard NaOH0.1000 mol/L, '
 'burette50 mL capacity and0.1 mL divisions with0.01 mL meniscus estimation; additions0.05..25 mL '
 'rounded to0.05 mL. pH display0.01. Delivered volume is the difference from the initial burette '
 'reading. Six aliquots and200 requests. A model query supplies cumulative delivered titrant0..48 '
 'mL on the0.05 mL control grid. Return physical pH of that mixed solution.')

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

HELP = ('Each fresh aliquot contains25.00 mL sample and50 mL water, at25 C. Standard NaOH0.1000 mol/L, '
 'burette50 mL capacity and0.1 mL divisions with0.01 mL meniscus estimation; additions0.05..25 mL '
 'rounded to0.05 mL. pH display0.01. Delivered volume is the difference from the initial burette '
 'reading. Six aliquots and200 requests. A model query supplies cumulative delivered titrant0..48 '
 'mL on the0.05 mL control grid. Return physical pH of that mixed solution.')

PREDICTION_CONTRACT = ('Each fresh aliquot contains25.00 mL sample and50 mL water, at25 C. Standard NaOH0.1000 mol/L, '
 'burette50 mL capacity and0.1 mL divisions with0.01 mL meniscus estimation; additions0.05..25 mL '
 'rounded to0.05 mL. pH display0.01. Delivered volume is the difference from the initial burette '
 'reading. Six aliquots and200 requests. A model query supplies cumulative delivered titrant0..48 '
 'mL on the0.05 mL control grid. Return physical pH of that mixed solution.')

ENDPOINT_WINDOW_ML = 0.6

ENDPOINT_POINTS = 3

RECHECK_WINDOW_ML = 1.2

OVERSHOOT_ML = 1.5

ANOMALY_RECHECK_WINDOW_ML = 2.5

def evidence_requirements(*args, **kwargs):
    return {'submission_and_acceptance': SUBMISSION_CONTRACT, 'instrument_semantics': INSTRUMENT_HELP}

def evidence_requirements(*args, **kwargs):
    return {'submission_and_acceptance': SUBMISSION_CONTRACT, 'instrument_semantics': INSTRUMENT_HELP}

def evidence_requirements(*args, **kwargs):
    return {'submission_and_acceptance': SUBMISSION_CONTRACT, 'instrument_semantics': INSTRUMENT_HELP}

# Common to every track and hidden configuration; no level mapping.
SPECIMEN_DOMAIN_CONTRACT = ('Each fresh aliquot contains25.00 mL sample and50 mL water, at25 C. Standard NaOH0.1000 mol/L, '
 'burette50 mL capacity and0.1 mL divisions with0.01 mL meniscus estimation; additions0.05..25 mL '
 'rounded to0.05 mL. pH display0.01. Delivered volume is the difference from the initial burette '
 'reading. Six aliquots and200 requests. A model query supplies cumulative delivered titrant0..48 '
 'mL on the0.05 mL control grid. Return physical pH of that mixed solution.')
for _name in ('INSTRUMENT_HELP', 'HELP', 'SUBMIT_CONTRACT', 'SUBMISSION_CONTRACT', 'SUBMISSION_VALIDITY_CONTRACT'):
    if isinstance(globals().get(_name), str):
        globals()[_name] += ' ' + SPECIMEN_DOMAIN_CONTRACT


# Autonomous-discovery public contract; native fitting constants above are developer-only.
SCIENTIFIC_PROMPT = ('Determine a quantitative pH relationship for titration of the supplied sample with standardized '
 'titrant.')


# Public response-model description.
DISCOVERY_CONTRACT = ('Determine a quantitative pH relationship for titration of the supplied sample with standardized titrant.', 'Each fresh aliquot contains25.00 mL sample and50 mL water, at25 C. Standard NaOH0.1000 mol/L, burette50 mL capacity and0.1 mL divisions with0.01 mL meniscus estimation; additions0.05..25 mL rounded to0.05 mL. pH display0.01. Delivered volume is the difference from the initial burette reading. Six aliquots and200 requests. A model query supplies cumulative delivered titrant0..48 mL on the0.05 mL control grid. Return physical pH of that mixed solution.', 'delivered_ml', {'ph': 'scalar pH'})
