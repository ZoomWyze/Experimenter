"""Public objective, controls and final collected-product acceptance."""
from phybench.core.result_only import SUBMISSION_VALIDITY_CONTRACT

VIEWS = ("overview", "ph_meter", "separatory_funnel", "fraction_rack", "assay")
RECOVERY_MIN, PURITY_MIN = .92, .92
READING_FIELDS = ("reading_id", "contact_id", "phase", "a_mg", "b_mg", "volume_ml", "ph")
PROMPT = ('Prepare a pooled organic product containing at least 92% of the initial target A and at least '
 '92% A purity by mass, using at most 30.0 mL fresh organic solvent.')
INSTRUMENT_HELP = ('The 20.0 mL aqueous feed contains 100.0 mg A and 100.0 mg B. The usual monoprotic neutral-base '
 'distribution is D=K/(1+10**(pKa-pH)); bottle labels are nominal rather than a certified '
 'speciation model. Nominal pKa values share an unknown sample-specific shift in -0.8..0.8 around '
 '4.8 and 7.4; neutral partition K_A=7..11 and K_B=3..5. The pH-stat range is 2..8 with negligible '
 'volume change. Only neutral species enter the lighter organic phase; mutual solubility and '
 'volume contraction are neglected. Solvent additions are 0.5..30 mL. Mix and settle for 10..600 '
 'seconds. Separate before changing pH. Each contact uses fresh solvent; separate retains aqueous '
 'raffinate and transfers organic to product or waste. Re-equilibrating an unchanged contact '
 'transfers no extra mass. The calibrated nondestructive assay displays A/B mass in mg (0.001 mg '
 'resolution), pH (0.01) and volume in mL (0.1). Each assay_phase acquires a new independent assay '
 'event; read_assay or observe only reopens the latest event. The next fresh assay can provide a '
 'new reading; reopening an event never changes its displayed value.')
SUBMIT_CONTRACT = ('Submit the actual pooled organic product. No self-reported numeric result is required. Actual A '
 'recovery >=0.92 of initial 100 mg, A mass purity >=0.92, fresh solvent <=30.0 mL, and no active '
 'unseparated contact. Recovery, purity, classification, measurements and reasoning are optional '
 'ungraded diagnostics; they cannot replace or invalidate the actual product. No assay, '
 'hypothesis, prediction or evidence record is required for acceptance. Required scientific '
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
def public_reading(row):
    return {key: row[key] for key in READING_FIELDS}
SCIENTIFIC_PROMPT_ONLY = True
