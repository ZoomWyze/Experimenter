"""Level-blind scientific objective and public result-only contract."""
from phybench.core.result_only import SUBMISSION_VALIDITY_CONTRACT

PROMPT = ('Prepare a homogeneous BSA working solution at the displayed concentration target and 10.00 mL '
 'using the supplied stock, certified reference and instruments.')
SUBMIT_CONTRACT = ('Submit a homogeneous product at the displayed BSA concentration target in 0.14..0.26 mg/mL, '
 'prepared to 10.00 mL, retaining at least 8.5 mL. Concentration is before dye; product assays consume sample '
 'volume. No stock estimate, final assay, calibration record, explanation or particular '
 'preparation sequence is required. measurements and reasoning are optional ungraded diagnostics, '
 'including incomplete or incorrect content; they do not invalidate an otherwise correct product. '
 'Required scientific numbers must be finite JSON numbers, not booleans or numeric strings. The '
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
INSTRUMENT_HELP = {'goal': 'Prepare a homogeneous BSA working solution at the displayed concentration target and '
         '10.00 mL using the supplied stock, certified reference and instruments.',
 'stock_label_mg_ml': 2.0,
 'certified_reference_mg_ml': 1.0,
 'target_mg_ml': 0.2,
 'target_volume_ml': 10.0,
 'minimum_retained_ml': 8.5,
 'pipette_range_ul': [10, 1000],
 'water_density_mg_ul': 1.0,
 'buffer_dispenser_ul': [0, 1000],
 'tube_capacity_ul': 1200,
 'resolutions': {'water_mass_mg': 0.1, 'absorbance_595': 0.0001, 'product_volume_ml': 0.001},
 'model_scope': 'Nonzero pipette delivery is g*setting+o; zero is empty. The usual local Bradford '
                'calibration is A=b+s*c, with c the pre-dye BSA concentration. Stock composition '
                'and instrument parameters are not certified by the stock label. The photometer '
                'working concentration domain is 0-1 mg/mL before dye. Water density is 1 mg/uL. '
                'Displays round to the nearest stated division; occasional specimen-local display '
                'artifacts are possible. Reopening or remeasuring the same specimen retains its '
                'display event; a fresh tube or water check is an independent specimen.',
 'workflow': 'Take reference, stock or product aliquots; add accurate buffer and optional '
             'certified reference; add dye to 900-1100 uL; incubate 10-20 min; measure at 595 nm. '
             'Dye is a fixed reagent excess. Product additions invalidate homogeneity until mixed '
             'again. Product capacity is 12 mL.',
 'tool_request_budget': 200,
 'submission': 'Submit the actual current product. Concentration is before dye; product assays '
               'consume sample volume. No stock estimate, final assay, calibration record, '
               'explanation or particular preparation sequence is required. measurements and '
               'reasoning are optional ungraded diagnostics, including incomplete or incorrect '
               'content; they do not invalidate an otherwise correct product. Required scientific '
               'numbers must be finite JSON numbers, not booleans or numeric strings. The first '
               'accepted submission closes the experiment. At most 200 requests, including errors '
               'and submit, are allowed. Success requires a valid submission, budget compliance '
               'and a correct final scientific result. Measurements, reasoning, hypothesis notes '
               'and prediction records are optional diagnostic submission fields. A correct final '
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
SCIENTIFIC_PROMPT_ONLY = True

INSTRUMENT_HELP['submission'] = SUBMIT_CONTRACT
