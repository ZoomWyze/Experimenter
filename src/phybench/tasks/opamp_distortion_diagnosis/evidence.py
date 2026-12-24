"""Public evidence thresholds, shared by the prompt and evaluator."""
LOW_MAX_HZ = 2000
HIGH_MIN_HZ = 15000
SMALL_MAX_V = .05
LARGE_MIN_V = .4
VALIDATION_PAIRS = ((700., .05), (1700., .4))
RECOVERY_TOLERANCE_V = .04
SCOPE_FIELDS = ('input_peak_v', 'output_fundamental_v', 'output_max_v', 'output_min_v', 'slope_v_per_us')
PUBLIC_EVIDENCE = {
    'low_frequency_max_hz': LOW_MAX_HZ,
    'high_frequency_min_hz': HIGH_MIN_HZ,
    'small_command_peak_max_v': SMALL_MAX_V,
    'large_command_peak_min_v': LARGE_MIN_V,
    'required_fields_per_scope_acquisition': list(SCOPE_FIELDS),
    'group_rule': 'Every scope acquisition used for required evidence or validation must retain all five fields from that same acquisition in submit.measurements. One missing or mismatched field makes that entire acquisition ineligible. Correct diagnosis alone cannot replace complete evidence.',
    'before_lock': 'Measure and retain both supply rails. Acquire at least two independent low-frequency small-signal traces at identical frequency and amplitude. Acquire a high-frequency small-signal trace and a large-signal trace at the same high frequency, using the limits above. Retain complete groups for each.',
    'anomaly_rule': 'If a display is discrepant, retain its complete original group and an independent acquire_scope at unchanged frequency and amplitude before locking. Reopening an image or read_instruments is not an independent trigger.',
    'lock_and_repair': 'Lock the initial fault and predicted recovered output fundamental peak at 700 Hz / 0.05 V command before any repair. Normal requires no replacement; otherwise replace only the single module implicated by the diagnosis, with power off. Start validation after repairs with power on.',
    'reserved_validation_pairs_hz_vpeak': [list(p) for p in VALIDATION_PAIRS],
    'validation_rule': 'The frequencies 700 Hz and 1700 Hz are reserved at ALL amplitudes: do not acquire at either frequency before start_validation. After start_validation, independently acquire and retain all five fields at each reserved pair. Settings cannot substitute for measured input values.',
    'prediction_absolute_tolerance_v': RECOVERY_TOLERANCE_V,
    'recovered_fundamental_absolute_tolerance_v': RECOVERY_TOLERANCE_V,
    'outcome_rule': 'Correct original fault and targeted repair, powered-on actual healthy parameters, prediction within 0.04 V. Evidence requires both reserved pairs and a new original high-frequency small/large contrast after the current prediction lock, all fundamentals within 0.04 V of healthy.',
    'record_rule': 'Submit reading_id, instrument, value and unit copied/transcribed from each acquired display. Voltage matching tolerance is 0.0005 V, slope 0.0005 V/us, rails 0.005 V. Every reported row must match an obtained episode display; successful image delivery is required for visual evidence. Optional unused exploration may be omitted only if it is not required evidence, an anomaly or its independent check.',
    'passing_rule': 'Ordinary hypotheses are optional. Scientific/evidence booleans are independent; valid submission, both booleans and at most 200 requests are required. Original fault freezes after repair/validation; prediction revision starts a new validation round and requires all new groups.'
}
