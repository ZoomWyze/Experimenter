"""Scientific goal, instrument semantics and final-result acceptance."""
from phybench.core.result_only import SUBMISSION_VALIDITY_CONTRACT

PROMPT = ('Determine a quantitative reciprocal-lattice metric and reflection-selection relationship from '
 'the powder diffraction measurements.')

TASK_PROMPT = ('Determine a quantitative reciprocal-lattice metric and reflection-selection relationship from '
 'the powder diffraction measurements.')

INSTRUMENT_HELP = ('One monatomic random powder phase. Wavelength0.130 or0.15406 nm. Certified standard '
 'peaks28.44,47.30,56.12 degrees apply at0.15406 nm. Instrument displays two-theta in degrees; '
 'survey/fine resolving limits0.35/0.06 degrees, centroids quantized0.01 degree. Scan18..100 '
 'degrees, span<=30 degrees, at most16 acquisitions. Close lines form multiplicity-weighted '
 'centroids. A model query supplies integer indices h,k,l in 0..2 except000; return reciprocal '
 'squared spacing1/d² in nm^-2 and whether the reflection is allowed (0 or1), plus the '
 'angular-zero calibration in degrees. This is a general indexed reciprocal-metric answer format; '
 'no metric symmetry, centering type or parameterization is prescribed.')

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

HELP = ('One monatomic random powder phase. Wavelength0.130 or0.15406 nm. Certified standard '
 'peaks28.44,47.30,56.12 degrees apply at0.15406 nm. Instrument displays two-theta in degrees; '
 'survey/fine resolving limits0.35/0.06 degrees, centroids quantized0.01 degree. Scan18..100 '
 'degrees, span<=30 degrees, at most16 acquisitions. Close lines form multiplicity-weighted '
 'centroids. A model query supplies integer indices h,k,l in 0..2 except000; return reciprocal '
 'squared spacing1/d² in nm^-2 and whether the reflection is allowed (0 or1), plus the '
 'angular-zero calibration in degrees. This is a general indexed reciprocal-metric answer format; '
 'no metric symmetry, centering type or parameterization is prescribed.')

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

PREDICTION_CONTRACT = ('One monatomic random powder phase. Wavelength0.130 or0.15406 nm. Certified standard '
 'peaks28.44,47.30,56.12 degrees apply at0.15406 nm. Instrument displays two-theta in degrees; '
 'survey/fine resolving limits0.35/0.06 degrees, centroids quantized0.01 degree. Scan18..100 '
 'degrees, span<=30 degrees, at most16 acquisitions. Close lines form multiplicity-weighted '
 'centroids. A model query supplies integer indices h,k,l in 0..2 except000; return reciprocal '
 'squared spacing1/d² in nm^-2 and whether the reflection is allowed (0 or1), plus the '
 'angular-zero calibration in degrees. This is a general indexed reciprocal-metric answer format; '
 'no metric symmetry, centering type or parameterization is prescribed.')



# Common to every track and hidden configuration; no level mapping.
SPECIMEN_DOMAIN_CONTRACT = ('One monatomic random powder phase. Wavelength0.130 or0.15406 nm. Certified standard '
 'peaks28.44,47.30,56.12 degrees apply at0.15406 nm. Instrument displays two-theta in degrees; '
 'survey/fine resolving limits0.35/0.06 degrees, centroids quantized0.01 degree. Scan18..100 '
 'degrees, span<=30 degrees, at most16 acquisitions. Close lines form multiplicity-weighted '
 'centroids. A model query supplies integer indices h,k,l in 0..2 except000; return reciprocal '
 'squared spacing1/d² in nm^-2 and whether the reflection is allowed (0 or1), plus the '
 'angular-zero calibration in degrees. This is a general indexed reciprocal-metric answer format; '
 'no metric symmetry, centering type or parameterization is prescribed.')
for _name in ('INSTRUMENT_HELP', 'HELP', 'SUBMIT_CONTRACT', 'SUBMISSION_CONTRACT', 'SUBMISSION_VALIDITY_CONTRACT'):
    if isinstance(globals().get(_name), str):
        globals()[_name] += ' ' + SPECIMEN_DOMAIN_CONTRACT


# Autonomous-discovery public contract; native fitting constants above are developer-only.
SCIENTIFIC_PROMPT = ('Determine a quantitative reciprocal-lattice metric and reflection-selection relationship from '
 'the powder diffraction measurements.')

DISCOVERY_CONTRACT = ('Determine a quantitative reciprocal-lattice metric and reflection-selection relationship from the powder diffraction measurements.', 'One monatomic random powder phase. Wavelength0.130 or0.15406 nm. Certified standard peaks28.44,47.30,56.12 degrees apply at0.15406 nm. Instrument displays two-theta in degrees; survey/fine resolving limits0.35/0.06 degrees, centroids quantized0.01 degree. Scan18..100 degrees, span<=30 degrees, at most16 acquisitions. Close lines form multiplicity-weighted centroids. A model query supplies integer indices h,k,l in 0..2 except000; return reciprocal squared spacing1/d² in nm^-2 and whether the reflection is allowed (0 or1), plus the angular-zero calibration in degrees. This is a general indexed reciprocal-metric answer format; no metric symmetry, centering type or parameterization is prescribed.', 'h, k, l', {'inverse_d2_nm2': 'scalar nm^-2', 'allowed': 'scalar 0 or 1', 'zero_deg': 'scalar degree'})
DISCOVERY_PUBLIC_FIELDS = ()
