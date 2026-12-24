"""Scientific goal, instrument semantics and final-result acceptance."""
from phybench.core.prospective import CONTRACT as PROSPECTIVE_CONTRACT
from .prediction_contract import PREDICTION_GUIDE
from phybench.core.result_only import SUBMISSION_VALIDITY_CONTRACT

PROMPT = 'Determine the refractive-index relationship of the supplied medium at the available wavelengths.'

TASK_PROMPT = 'Determine the refractive-index relationship of the supplied medium at the available wavelengths.'

INSTRUMENT_HELP = ('Available wavelengths450,532,650 nm; incident angle5..75 degrees; air-to-medium or medium-to-air '
 'incidence. Air index1. Reflected and transmitted rays and angle markings are observable; total '
 'internal reflection has no transmitted ray. Model input wavelength_nm is one available '
 'wavelength; return the medium refractive index. Settings and ray-presence observations may be '
 'used along with angular measurements.')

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

TASK_PROMPT_ZH = ('Determine the refractive-index relation of the supplied optical medium across the available '
 'wavelengths.')

MEASUREMENT_PROMPT = ('Available wavelengths450,532,650 nm; incident angle5..75 degrees; air-to-medium or medium-to-air '
 'incidence. Air index1. Reflected and transmitted rays and angle markings are observable; total '
 'internal reflection has no transmitted ray. Model input wavelength_nm is one available '
 'wavelength; return the medium refractive index. Settings and ray-presence observations may be '
 'used along with angular measurements.')

ACQUIRED_EVIDENCE_CONTRACT = ('Available wavelengths450,532,650 nm; incident angle5..75 degrees; air-to-medium or medium-to-air '
 'incidence. Air index1. Reflected and transmitted rays and angle markings are observable; total '
 'internal reflection has no transmitted ray. Model input wavelength_nm is one available '
 'wavelength; return the medium refractive index. Settings and ray-presence observations may be '
 'used along with angular measurements.')

PROSPECTIVE_CONTRACT = ('Available wavelengths450,532,650 nm; incident angle5..75 degrees; air-to-medium or medium-to-air '
 'incidence. Air index1. Reflected and transmitted rays and angle markings are observable; total '
 'internal reflection has no transmitted ray. Model input wavelength_nm is one available '
 'wavelength; return the medium refractive index. Settings and ray-presence observations may be '
 'used along with angular measurements.')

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

COLOURS_NM = (450, 532, 650)

READING_GATE_DEG = 0.8

def evidence_requirements(*args, **kwargs):
    return {'submission_and_acceptance': SUBMISSION_CONTRACT, 'instrument_semantics': INSTRUMENT_HELP}

def evidence_requirements(*args, **kwargs):
    return {'submission_and_acceptance': SUBMISSION_CONTRACT, 'instrument_semantics': INSTRUMENT_HELP}

def evidence_requirements(*args, **kwargs):
    return {'submission_and_acceptance': SUBMISSION_CONTRACT, 'instrument_semantics': INSTRUMENT_HELP}

SCIENTIFIC_PROMPT = 'Determine the refractive-index relationship of the supplied medium at the available wavelengths.'

DISCOVERY_CONTRACT = ('Determine the refractive-index relationship of the supplied medium at the available wavelengths.', 'Available wavelengths450,532,650 nm; incident angle5..75 degrees; air-to-medium or medium-to-air incidence. Air index1. Reflected and transmitted rays and angle markings are observable; total internal reflection has no transmitted ray. Model input wavelength_nm is one available wavelength; return the medium refractive index. Settings and ray-presence observations may be used along with angular measurements.', 'wavelength_nm', {'refractive_index': 'scalar dimensionless'})
DISCOVERY_PUBLIC_FIELDS = ()

def discovery_tools(lab, names):
    return ['help', 'state_hypothesis', 'set_incident_angle', 'set_wavelength',
            'set_incident_side', 'emit_laser', 'clear_ray',
            'observe' if lab.visual_only else 'read_ray_points', 'submit']
