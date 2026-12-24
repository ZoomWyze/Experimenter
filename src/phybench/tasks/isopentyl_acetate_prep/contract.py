"""Public scientific target, instruments and actual final-product contract."""
from phybench.core.result_only import SUBMISSION_VALIDITY_CONTRACT
PROMPT = ('Prepare actual isopentyl acetate from the finite acid/alcohol feed. The retained pooled product '
 'must have ester purity >=96 wt%, ester molar yield >=60% of original feed alcohol, acid value '
 '<=1 mgKOH/g, water <=0.30 wt%, and mass >=10 g. Leave the still heater off.')
INSTRUMENT_HELP = {'goal': 'Prepare actual isopentyl acetate from the finite acid/alcohol feed. The retained pooled '
         'product must have ester purity >=96 wt%, ester molar yield >=60% of original feed '
         'alcohol, acid value <=1 mgKOH/g, water <=0.30 wt%, and mass >=10 g. Leave the still '
         'heater off.',
 'limits': {'ester_mass_percent_min': 96.0,
            'acid_value_mgKOH_g_max': 1.0,
            'water_mass_percent_max': 0.3,
            'ester_yield_percent_min': 60.0,
            'remaining_product_mass_g_min': 10.0,
            'tool_requests_max': 200},
 'inventory': {'additional_acetic_acid_mol': 0.7,
               'wash_water_ml': 250.0,
               'drying_agent_g': 5.0,
               'scouting_feed_mass_g_max': 3.0,
               'sample_mass_g': 0.04,
               'fraction_mass_g_range': [0.2, 4.0]},
 'chemistry': 'A+B <-> E+W; ordered components acid, alcohol, ester, water, sulfuric acid. '
              'Molecular weights g/mol:60.052,88.150,130.187,18.015,98.079. Partial molar volumes '
              'mL/mol:57,108,149,18,54. Reaction mole changes:-x,-x,+x,+x,0. At 80 C, the ideal '
              'reference has a composition-independent Q=nE*nW/(nA*nB)=K, nominally about 4 with '
              'an unknown shared K. Progress approaches local equilibrium exponentially with an '
              'unknown shared relaxation time. The conserved analytical acid/alcohol ratio is '
              '(nA+nE)/(nB+nE). Extra catalyst does not shift equilibrium. These are teaching '
              'proxies, not plant-property data. Quantitative feed composition and retained yield '
              'refer to this finite original feed, including scouting/sample losses.',
 'process': 'react advances an 80 C thermostatic reaction only; set_heater controls the '
            'fractionating still only. Cold-water washing is physical partition, not '
            'neutralization. Organic/aqueous distribution coefficients '
            'A/B/E/W/catalyst:0.08,2,45,0.012,0.001. Select upper organic or lower aqueous layer '
            'explicitly. Drying binds at most 0.9 g water/g agent and entrains 0.02 g organic '
            'liquid/g agent. Distillation effective relative volatilities are 5,5.5,1,18,0: '
            'teaching column coefficients, not pure vapor pressures. Samples remove real mass. '
            'Proportional sampling preserves composition revision; processing and transfers change '
            'revision.',
 'analysis': 'Each assay measures one immutable 0.04 g sample. gc_ester and gc_alcohol are affine '
             'GC responses:offset+gain*component mass percent. Calibrate certified blank (all '
             'water; ester/alcohol=0/0 percent) and standard (ester/alcohol=80/20 percent, dry). '
             'acid_value is total acid mg KOH/g including two equivalents per mole catalyst. '
             'water_percent is an independent water measurement. GC normalization alone is not '
             'total purity. These idealized independently calibrated channels model GC, '
             'microtitration and water titration. Re-assaying a sample recalls its event, not a '
             'new measurement.',
 'measurement_displays': {'gc_ester': '0.001 area',
                          'gc_alcohol': '0.001 area',
                          'acid_value': '0.01 mgKOH/g',
                          'water_percent': '0.001 wt%',
                          'mass': '0.01 g',
                          'head_temperature': '0.1 C'},
 'control_limits': 'Aliquots 0.5-1.5 g, combined <=3 g. Acid dose 0.0001-0.65 mol per call, '
                   'combined <=0.70 mol. Each react call 1-90 min, cumulative <=120 min per batch. '
                   'commit_plan only records an optional note and never constrains dosing, timing, '
                   'purification or success. No scouting, prediction or assay is mandatory for '
                   'acceptance.',
 'display_events': 'Quantized acquisition displays may contain sparse local artifacts. An original '
                   'sample retains its readings on replay; a fresh sample is a new acquisition. '
                   'Only displayed values are available to either observation track.',
 'submission': 'submit() freezes the actual pooled product. measurements, ester_percent, '
               'ester_yield_percent and reasoning are optional diagnostic fields; missing, wrong '
               'or malformed diagnostics do not affect acceptance. Every actual product limit in '
               'the goal and the 200-request budget applies. No evidence, prediction, assay count, '
               'calibration record, fraction count or transfer order is graded. First valid '
               'submission closes the experiment; subsequent operations are rejected. Required '
               'scientific numbers must be finite JSON numbers, not booleans or numeric strings. '
               'The first accepted submission closes the experiment. At most 200 requests, '
               'including errors and submit, are allowed. Success requires a valid submission, '
               'budget compliance and a correct final scientific result. Measurements, reasoning, '
               'hypothesis notes and prediction records are optional diagnostic submission fields. '
               'A correct final answer may pass without measurement records. Infrastructure '
               'failures are reported separately as infra_error. Submit observation_review as a '
               'required part of the final scientific result. Its correctness is assessed together '
               'with the other final results. Assess the reliability of the acquired readings. Use '
               'status consistent and an empty readings list when none are judged unreliable; '
               'otherwise use status questioned and identify the readings using the identifiers '
               'and quantities specified by submit. Review individual recorded values: a '
               'measurement fault makes a reading unreliable only when it changes the displayed '
               'value at the instrument resolution. Do not mark unchanged values merely because '
               'other readings in the same acquisition are unreliable. This does not prescribe an '
               'experimental order or a minimum number of measurements.',
 'feed_domain': 'Initial acid 0.10..0.28 mol, alcohol 0.12..0.22 mol, water 0.003..0.040 mol; '
                'catalyst 0.0015 mol. All are sample-specific shared constants, not display '
                'artifacts. Public recipe decisions may use measured composition.'}
SUBMIT_CONTRACT = ('submit() freezes the actual pooled product. measurements, ester_percent, ester_yield_percent and '
 'reasoning are optional diagnostic fields; missing, wrong or malformed diagnostics do not affect '
 'acceptance. Every actual product limit in the goal and the 200-request budget applies. No '
 'evidence, prediction, assay count, calibration record, fraction count or transfer order is '
 'graded. First valid submission closes the experiment; subsequent operations are rejected. '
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
INSTRUMENT_HELP['submission']=SUBMIT_CONTRACT
SCIENTIFIC_PROMPT_ONLY=True
