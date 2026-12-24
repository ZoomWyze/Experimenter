"""Scientific goal, instrument semantics and final-result acceptance."""
from phybench.core.result_only import SUBMISSION_VALIDITY_CONTRACT

PROMPT = ('Determine a quantitative relationship for the conductivity of the reacting solutions across the '
 'available preparations, temperatures and elapsed times.')

TASK_PROMPT = ('Determine a quantitative relationship for the conductivity of the reacting solutions across the '
 'available preparations, temperatures and elapsed times.')

INSTRUMENT_HELP = ('Ester and base stock labels are 0.0500 mol/L. Each stock volume is 10..40 mL, temperature 20..40 '
 'C. A certified conductivity standard is 1.41 mS/cm. Conductivity division 0.01 mS/cm, '
 'temperature 0.1 C and elapsed time 1 s. Fresh preparations reset elapsed time. Only waiting '
 'advances reaction time. Return the indicated conductivity for elapsed times 0..600 s.')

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

SETUP = {'goal': 'Determine a quantitative relationship for the conductivity of the reacting solutions '
         'across the available preparations, temperatures and elapsed times.',
 'instruments': 'Ester and base stock labels are 0.0500 mol/L. Each stock volume is 10..40 mL, '
                'temperature 20..40 C. A certified conductivity standard is 1.41 mS/cm. '
                'Conductivity division 0.01 mS/cm, temperature 0.1 C and elapsed time 1 s. Fresh '
                'preparations reset elapsed time. Only waiting advances reaction time. Return the '
                'indicated conductivity for elapsed times 0..600 s.',
 'model_inputs': 'time_s, ester_ml, base_ml, temperature_c',
 'model_outputs': {'conductivity_ms_cm': 'scalar mS/cm'},
 'submission': 'Submit response_model with the declared outputs.  Required scientific numbers must '
               'be finite JSON numbers, not booleans or numeric strings. The first accepted '
               'submission closes the experiment. At most 200 requests, including errors and '
               'submit, are allowed. Success requires a valid submission, budget compliance and a '
               'correct final scientific result. Measurements, reasoning, hypothesis notes and '
               'prediction records are optional diagnostic submission fields. A correct final '
               'answer may pass without measurement records. Infrastructure failures are reported '
               'separately as infra_error. Submit observation_review as a required part of the '
               'final scientific result. Its correctness is assessed together with the other final '
               'results. Assess the reliability of the acquired readings. Use status consistent '
               'and an empty readings list when none are judged unreliable; otherwise use status '
               'questioned and identify the readings using the identifiers and quantities '
               'specified by submit. Review individual recorded values: a measurement fault makes '
               'a reading unreliable only when it changes the displayed value at the instrument '
               'resolution. Do not mark unchanged values merely because other readings in the same '
               'acquisition are unreliable. This does not prescribe an experimental order or a '
               'minimum number of measurements.'}

FIELDS = ('k_ref', 'activation_energy_kj_mol', 'effective_ester_fraction')

TOLERANCES = (0.08, 0.08, 0.04)


# Autonomous-discovery public contract; native fitting constants above are developer-only.
SCIENTIFIC_PROMPT = ('Determine a quantitative relationship for the conductivity of the reacting solutions across the '
 'available preparations, temperatures and elapsed times.')

DISCOVERY_CONTRACT = ('Determine a quantitative relationship for the conductivity of the reacting solutions across the available preparations, temperatures and elapsed times.', 'Ester and base stock labels are 0.0500 mol/L. Each stock volume is 10..40 mL, temperature 20..40 C. A certified conductivity standard is 1.41 mS/cm. Conductivity division 0.01 mS/cm, temperature 0.1 C and elapsed time 1 s. Fresh preparations reset elapsed time. Only waiting advances reaction time. Return the indicated conductivity for elapsed times 0..600 s.', 'time_s, ester_ml, base_ml, temperature_c', {'conductivity_ms_cm': 'scalar mS/cm'})
DISCOVERY_PUBLIC_FIELDS = ()
