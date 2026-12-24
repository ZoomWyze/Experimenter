from phybench.core.function_answers import FUNCTION_ANSWER_CONTRACT
"""Finite compartment reactor public goal, controls and final result contract."""
from phybench.core.result_only import SUBMISSION_VALIDITY_CONTRACT
PROMPT = ('Diagnose the original reactor modules, determine quantitative reaction and effluent '
 'relationships, and restore actual healthy operation.')
SCIENTIFIC_PROMPT = ('Diagnose the original reactor modules, determine quantitative reaction and effluent '
 'relationships, and restore actual healthy operation.')
INSTRUMENT_HELP = 'Two 0.4 L flowing cells and a 0.2 L storage pocket. Flow splits equally; cell 1 receives A at twice the feed setting and cell 2 receives B at twice that setting. The known reference is species conservation with inflow, outflow, pairwise exchange and reaction k*A*B consuming A and B and forming P; the fourth solute is inert. Reference intercell flux is m*speed*(C2-C1), pocket flux h*(C3-C2). Effluent averages the two flowing cells. Flow 0.2..0.8 L/min, feed 0..1 mol/L, mixer multiplier 0.5..2. Drain/refill transfers all liquid to waste and starts from water. One optional inert pulse per refill adds 0.05..0.30 mol/L to both flowing cells. acquire advances 0..12 min in 0.02 min settings and displays start/mid/end concentrations of unreacted A and inert solute at 0.0001 mol/L divisions, with 0.01 min time divisions. Zero duration is a fresh reading; reopening preserves the event. At most seven refills. Each reagent, mixer and circulation module can be serviced once; service restores its normal operation. Normal k=0.8..1.2 L/(mol min), m=0.4..0.6 L/min, h=0.16..0.24 L/min. start_validation optionally locks subsequent service. Model each fresh water-filled preparation of the original apparatus at the supplied flow, feed and mixer settings, with an initial tracer pulse of tracer_mol_l=0 or 0.05..0.30. time_min is 0..12 in 0.02 min settings. Return effluent unreacted A and tracer, original reaction coefficient and intercell mixing coefficient, and the faulty module code (0 normal, 1 reagent, 2 mixer, 3 circulation). Actual final modules must be healthy.'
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
PUBLIC = dict(goal=PROMPT,instrument_manual=INSTRUMENT_HELP,submission=SUBMIT_CONTRACT)

SCIENTIFIC_PROMPT_ONLY=True

DISCOVERY_CONTRACT = ('Diagnose the original reactor modules, determine quantitative reaction and effluent relationships, and restore actual healthy operation.', 'Two 0.4 L flowing cells and a 0.2 L storage pocket. Flow splits equally; cell 1 receives A at twice the feed setting and cell 2 receives B at twice that setting. The known reference is species conservation with inflow, outflow, pairwise exchange and reaction k*A*B consuming A and B and forming P; the fourth solute is inert. Reference intercell flux is m*speed*(C2-C1), pocket flux h*(C3-C2). Effluent averages the two flowing cells. Flow 0.2..0.8 L/min, feed 0..1 mol/L, mixer multiplier 0.5..2. Drain/refill transfers all liquid to waste and starts from water. One optional inert pulse per refill adds 0.05..0.30 mol/L to both flowing cells. acquire advances 0..12 min in 0.02 min settings and displays start/mid/end concentrations of unreacted A and inert solute at 0.0001 mol/L divisions, with 0.01 min time divisions. Zero duration is a fresh reading; reopening preserves the event. At most seven refills. Each reagent, mixer and circulation module can be serviced once; service restores its normal operation. Normal k=0.8..1.2 L/(mol min), m=0.4..0.6 L/min, h=0.16..0.24 L/min. start_validation optionally locks subsequent service. Model each fresh water-filled preparation of the original apparatus at the supplied flow, feed and mixer settings, with an initial tracer pulse of tracer_mol_l=0 or 0.05..0.30. time_min is 0..12 in 0.02 min settings. Return effluent unreacted A and tracer, original reaction coefficient and intercell mixing coefficient, and the faulty module code (0 normal, 1 reagent, 2 mixer, 3 circulation). Actual final modules must be healthy.', 'flow_l_min, feed_mol_l, mixer_factor, tracer_mol_l, time_min', {'unreacted_mol_l': 'scalar mol/L', 'tracer_mol_l': 'scalar mol/L', 'reaction_rate': 'scalar L/(mol min)', 'mixing_l_min': 'scalar L/min', 'fault_module': 'scalar code 0 normal, 1 reagent, 2 mixer, 3 circulation'})
DISCOVERY_PUBLIC_FIELDS = ()
