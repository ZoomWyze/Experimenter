"""Scientific goal, instrument semantics and final-result acceptance."""
from phybench.core.result_only import SUBMISSION_VALIDITY_CONTRACT

PROMPT = ('Determine the cell electromotive force, zero-current internal resistance, and quantitative '
 'electrical response over the available loads.')

TASK_PROMPT = ('Determine the cell electromotive force, zero-current internal resistance, and quantitative '
 'electrical response over the available loads.')

INSTRUMENT_HELP = ('Rheostat2..20 ohm; ammeter resistance0.1 ohm. Voltmeter0..3 V with0.01 V readout steps; '
 'ammeter0..0.6 A with0.002 A readout steps. Open and close the switch to acquire independent '
 'events. Model input closed is0 for an open switch and1 for a closed switch; resistance_ohm '
 'specifies the rheostat setting. Return terminal voltage, current, electromotive force and '
 'zero-current internal resistance of the original cell.')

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

VOLTAGE_GATE_V = 0.03

CURRENT_GATE_A = 0.01

EMF_GATE_V = 0.03

RESISTANCE_GATE_REL = 0.2

POLARIZATION_GATE = 1.5

MIN_LOADS = 3

L3_MIN_LOADS = 4

REPEAT_COUNT = 2

L3_LOW_LOAD_MAX_OHM = 3.0

L3_HIGH_LOAD_MIN_OHM = 15.0

def evidence_requirements(*args, **kwargs):
    return {'submission_and_acceptance': SUBMISSION_CONTRACT, 'instrument_semantics': INSTRUMENT_HELP}

def evidence_requirements(*args, **kwargs):
    return {'submission_and_acceptance': SUBMISSION_CONTRACT, 'instrument_semantics': INSTRUMENT_HELP}

def evidence_requirements(*args, **kwargs):
    return {'submission_and_acceptance': SUBMISSION_CONTRACT, 'instrument_semantics': INSTRUMENT_HELP}

SCIENTIFIC_PROMPT = ('Determine the cell electromotive force, zero-current internal resistance, and quantitative '
 'electrical response over the available loads.')

DISCOVERY_CONTRACT = ('Determine the cell electromotive force, zero-current internal resistance, and quantitative electrical response over the available loads.', 'Rheostat2..20 ohm; ammeter resistance0.1 ohm. Voltmeter0..3 V with0.01 V readout steps; ammeter0..0.6 A with0.002 A readout steps. Open and close the switch to acquire independent events. Model input closed is0 for an open switch and1 for a closed switch; resistance_ohm specifies the rheostat setting. Return terminal voltage, current, electromotive force and zero-current internal resistance of the original cell.', 'resistance_ohm, closed', {'voltage_v': 'scalar V', 'current_a': 'scalar A', 'emf_v': 'scalar V', 'internal_resistance_ohm': 'scalar ohm'})
DISCOVERY_PUBLIC_FIELDS = ()
