"""Public scientific target, instruments and actual final-product contract."""
from phybench.core.result_only import SUBMISSION_VALIDITY_CONTRACT
PROMPT = ('Prepare a crystalline target product from the finite 2 g impure feed: chromatographic target '
 'purity >=0.985, target recovery >=0.60 of original target, residual preparation solvent mass '
 'fraction <=0.002, and total preparation solvent <=18 mL.')
INSTRUMENT_HELP = {'goal': 'Prepare a crystalline target product from the finite 2 g impure feed: chromatographic '
         'target purity >=0.985, target recovery >=0.60 of original target, residual preparation '
         'solvent mass fraction <=0.002, and total preparation solvent <=18 mL.',
 'feed_mass_g': 2.0,
 'feed_target_fraction_range': [0.85, 0.91],
 'solvents': ['methanol', 'toluene'],
 'temperature_range_c': [20, 60],
 'saturated_sample_ml': 1.0,
 'probe_scope': 'An independent pure-target reservoir with excess solid supplies each 1 mL '
                'saturated aliquot. Probe material is separate from the 2 g impure feed.',
 'model_scope': 'The ideal local reference is log s(T)=log s20+k*(T-20), with one unknown '
                'intercept and slope per solvent shared across temperatures. Hot filtration '
                'removes half the impurity, then a solvent-dependent fraction is captured by '
                'crystals. Washing removes accessible impurity exponentially in cumulative '
                'wash-volume/feed-mass; a trapped fraction remains. Cold wash dissolves target at '
                'its 20 C solubility. Unknown coefficients are teaching parameters, not literature '
                'solvent data. Displays are quantized; sparse specimen-local artifacts may occur. '
                'Re-reading specimens retains the stored display.',
 'solvent_budget_ml': 18.0,
 'resolutions': {'residue_mass_g': 0.0001,
                 'temperature_c': 0.1,
                 'product_mass_g': 0.0001,
                 'melting_onset_c': 0.1,
                 'melting_clear_c': 0.1,
                 'purity_fraction': 0.0001,
                 'residual_solvent_fraction': 1e-05},
 'workflow': 'Dissolve before hot filtration, cool before collecting crystals. Washing is optional '
             'and repeatable. Drying physically removes retained solvent exponentially with a '
             'specimen/solvent-specific time constant; it does not change dry target/impurity '
             'mass. Collected cake holds solvent up to 15% of dry mass, limited by available '
             'mother liquor; washing replenishes this holdup and drains excess to waste. Densities '
             'at 20 C are methanol 0.7918 and toluene 0.8669 g/mL. Added solvent equals liquid + '
             'cake + waste + evaporated + sampled solvent; drying transfers cake solvent to vapor '
             'without altering dry solids. No prescribed drying duration is graded: the retained '
             'solvent fraction and actual product determine success. weigh_product includes '
             'residual solvent and may be repeated during drying; take_product_sample accepts wet '
             'or dry collected products, including failing residual solvent; a 0.005 g TOTAL wet '
             'sample removes target, impurity and solvent proportionally. Drying state records the '
             'operation and never certifies quality. Both dissolved/wash solvent count toward 18 '
             'mL. Independent pure probe reservoirs are separate.',
 'tool_request_budget': 200,
 'submission': 'Submit existing integer batch_id of the actual product. Require true '
               'chromatographic purity >=0.985, original-target recovery >=0.60, actual residual '
               'solvent fraction <=0.002, total preparation solvent <=18 mL. No fixed drying time, '
               'wash route, sample count, melting range or minimum-mass duplicate gate. '
               'measurements and reasoning of any JSON type are optional and cannot replace or '
               'invalidate the actual product. Required scientific numbers must be finite JSON '
               'numbers, not booleans or numeric strings. The first accepted submission closes the '
               'experiment. At most 200 requests, including errors and submit, are allowed. '
               'Success requires a valid submission, budget compliance and a correct final '
               'scientific result. Measurements, reasoning, hypothesis notes and prediction '
               'records are optional diagnostic submission fields. A correct final answer may pass '
               'without measurement records. Infrastructure failures are reported separately as '
               'infra_error. Submit observation_review as a required part of the final scientific '
               'result. Its correctness is assessed together with the other final results. Assess '
               'the reliability of the acquired readings. Use status consistent and an empty '
               'readings list when none are judged unreliable; otherwise use status questioned and '
               'identify the readings using the identifiers and quantities specified by submit. '
               'Review individual recorded values: a measurement fault makes a reading unreliable '
               'only when it changes the displayed value at the instrument resolution. Do not mark '
               'unchanged values merely because other readings in the same acquisition are '
               'unreliable. This does not prescribe an experimental order or a minimum number of '
               'measurements.',
 'headspace': 'assay_residual_solvent(sample_id) displays solvent/(dry solid + solvent), '
              'resolution 0.00001 fraction, from exhaustive sealed thermal-desorption headspace '
              'GC, sharing the chromatography screen. A reserved 0.001 g wet portion is '
              'quantitatively desorbed with solvent-specific certified response 1e8 area/g '
              'solvent, area rounded to an integer; fraction=area/1e5. This is a local calibrated '
              'complete-recovery assay, not an equilibrium gas/liquid partition model. The '
              'remaining wet sample is reserved as 0.002 g HPLC and 0.002 g capillary portions; '
              'the latter is dried internally before melting. Analyzed material remains an '
              'explicit removed-material sink; it is never returned to product. Reopening the '
              'specimen does not reacquire. Melting range remains an optional local purity proxy, '
              'not an independent acceptance condition. Minimum product mass was redundant with '
              'original-target recovery and is not a separate requirement.'}
SUBMIT_CONTRACT = ('Submit existing integer batch_id of the actual product. Require true chromatographic purity '
 '>=0.985, original-target recovery >=0.60, actual residual solvent fraction <=0.002, total '
 'preparation solvent <=18 mL. No fixed drying time, wash route, sample count, melting range or '
 'minimum-mass duplicate gate. measurements and reasoning of any JSON type are optional and cannot '
 'replace or invalidate the actual product. Required scientific numbers must be finite JSON '
 'numbers, not booleans or numeric strings. The first accepted submission closes the experiment. '
 'At most 200 requests, including errors and submit, are allowed. Success requires a valid '
 'submission, budget compliance and a correct final scientific result. Measurements, reasoning, '
 'hypothesis notes and prediction records are optional diagnostic submission fields. A correct '
 'final answer may pass without measurement records. Infrastructure failures are reported '
 'separately as infra_error. Submit observation_review as a required part of the final scientific '
 'result. Its correctness is assessed together with the other final results. Assess the '
 'reliability of the acquired readings. Use status consistent and an empty readings list when none '
 'are judged unreliable; otherwise use status questioned and identify the readings using the '
 'identifiers and quantities specified by submit. Review individual recorded values: a measurement '
 'fault makes a reading unreliable only when it changes the displayed value at the instrument '
 'resolution. Do not mark unchanged values merely because other readings in the same acquisition '
 'are unreliable. This does not prescribe an experimental order or a minimum number of '
 'measurements.')
INSTRUMENT_HELP['submission']=SUBMIT_CONTRACT
SCIENTIFIC_PROMPT_ONLY=True
