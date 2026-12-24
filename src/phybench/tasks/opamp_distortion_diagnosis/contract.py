from phybench.core.function_answers import FUNCTION_ANSWER_CONTRACT
"""Uniform scientific objective, manual and finite-domain result contract."""
from phybench.core.result_only import SUBMISSION_VALIDITY_CONTRACT
PROMPT = ('Determine quantitative original small-signal gain and phase relationships of the amplifier, and '
 'restore the actual apparatus to its specified working condition.')
SCIENTIFIC_PROMPT = ('Determine quantitative original small-signal gain and phase relationships of the amplifier, and '
 'restore the actual apparatus to its specified working condition.')
INSTRUMENT_HELP = ('A non-inverting amplifier with independently measured input. Generator100..50000 Hz, commanded '
 'sine peak0.01..1.2 V. Scope divisions0.001 V, phase0.1 deg, slope0.001 V/us; rail readback0.01 '
 'V. Use calibrated cursors for quantitative data. acquire_step supplies a calibrated bipolar +/-2 '
 'V overdrive at the pre-feedback service node with1 ms dwell; its cursors report maximum slew and '
 'clipping levels. Power off before replacing a module; one replacement is available. Normal '
 'hardware: gain10.78..11.22, unity-gain frequency0.8..1.2 MHz, slew0.4..0.6 V/us, rails+12/-12 V. '
 'Model queries concern the original apparatus, frequency100..45000 Hz, in the unsaturated '
 'small-signal limit. Report gain magnitude and signed output phase relative to input. Repair is '
 'checked from actual final hardware independently of the reported original relationship.')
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

SCIENTIFIC_PROMPT_ONLY=True


# Autonomous-discovery public contract; native fitting constants above are developer-only.
TASK_PROMPT = ('Determine quantitative original small-signal gain and phase relationships of the amplifier, and '
 'restore the actual apparatus to its specified working condition.')


# Public response-model description.
DISCOVERY_CONTRACT = ('Determine quantitative original small-signal gain and phase relationships of the amplifier, and restore the actual apparatus to its specified working condition.', 'A non-inverting amplifier with independently measured input. Generator100..50000 Hz, commanded sine peak0.01..1.2 V. Scope divisions0.001 V, phase0.1 deg, slope0.001 V/us; rail readback0.01 V. Use calibrated cursors for quantitative data. acquire_step supplies a calibrated bipolar +/-2 V overdrive at the pre-feedback service node with1 ms dwell; its cursors report maximum slew and clipping levels. Power off before replacing a module; one replacement is available. Normal hardware: gain10.78..11.22, unity-gain frequency0.8..1.2 MHz, slew0.4..0.6 V/us, rails+12/-12 V. Model queries concern the original apparatus, frequency100..45000 Hz, in the unsaturated small-signal limit. Report gain magnitude and signed output phase relative to input. Repair is checked from actual final hardware independently of the reported original relationship.', 'frequency_hz', {'gain': 'scalar voltage gain', 'phase_deg': 'scalar signed phase degrees', 'positive_rail_v': 'scalar V', 'negative_rail_v': 'scalar V', 'slew_rate_v_per_us': 'scalar V/us', 'clipping_limits_v': 'two-element array [lower,upper], V', 'fault_module': 'scalar code: 0 normal, 1 opamp, 2 feedback, 3 supply'})
