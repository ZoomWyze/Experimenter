"""Scientific goal, instrument semantics and final-result acceptance."""
from phybench.core.result_only import SUBMISSION_VALIDITY_CONTRACT

PROMPT = ('Determine the static release threshold and the quantitative motion relationship of the block on '
 'the incline.')

TASK_PROMPT = ('Determine the static release threshold and the quantitative motion relationship of the block on '
 'the incline.')

INSTRUMENT_HELP = "Calibrated masses 50,100,200,400 g; calibrated commanded inclination 0..45 deg. Independent digital angle readout 0.001 deg, analogue dial 0.5 deg/div. Motion starts from rest at release. The 1.00 m track records ten paired time/position samples at 0.000001 s and 0.0001 m divisions; acquisition ends at the requested duration or track end. duration_s=0.5..1.5; sample_hz=20..200 retains ten displayed samples. Set mass and angle, release, settle, then acquire the motion window before reconfiguration. hold_position permits a separate static moving/not-moving observation. Reopening preserves the latest event; save its identifiers and readings. g=9.81 m/s^2. Known mechanics: x'=v, m*v'=m*g*sin(theta)-F_friction and normal force=m*g*cos(theta). For the quantitative motion model use mass_g in the calibrated set, angle_deg=35..45 and time_s=0..0.5 after release. Return displacement from release and instantaneous acceleration, and the static release threshold for that mass. These times remain on the track."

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

HELP = "Calibrated masses 50,100,200,400 g; calibrated commanded inclination 0..45 deg. Independent digital angle readout 0.001 deg, analogue dial 0.5 deg/div. Motion starts from rest at release. The 1.00 m track records ten paired time/position samples at 0.000001 s and 0.0001 m divisions; acquisition ends at the requested duration or track end. duration_s=0.5..1.5; sample_hz=20..200 retains ten displayed samples. Set mass and angle, release, settle, then acquire the motion window before reconfiguration. hold_position permits a separate static moving/not-moving observation. Reopening preserves the latest event; save its identifiers and readings. g=9.81 m/s^2. Known mechanics: x'=v, m*v'=m*g*sin(theta)-F_friction and normal force=m*g*cos(theta). For the quantitative motion model use mass_g in the calibrated set, angle_deg=35..45 and time_s=0..0.5 after release. Return displacement from release and instantaneous acceleration, and the static release threshold for that mass. These times remain on the track."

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

PREDICTION_CONTRACT = ('Calibrated masses 50,100,200,400 g; calibrated commanded inclination 0..45 deg. Independent '
 'digital angle readout 0.001 deg, analogue dial 0.5 deg/div. Motion starts from rest at release. '
 'The 1.00 m track records ten paired time/position samples at 0.000001 s and 0.0001 m divisions; '
 'acquisition ends at the requested duration or track end. duration_s=0.5..1.5; sample_hz=20..200 '
 'retains ten displayed samples. Set mass and angle, release, settle, then acquire the motion '
 'window before reconfiguration. hold_position permits a separate static moving/not-moving '
 'observation. Reopening preserves the latest event; save its identifiers and readings. g=9.81 '
 'm/s^2. For the quantitative motion model use mass_g in the calibrated set, angle_deg=35..45 and '
 'time_s=0..0.5 after release. Return displacement from release and instantaneous acceleration, '
 'and the static release threshold for that mass. These times remain on the track.')

READING_TOLERANCES = dict(angle=0.0005001, static=0.0, motion=5.001e-05, time=5.001e-07)

SUMMARY_ANGLE_TOLERANCE_DEG = 0.25

SUMMARY_ACCELERATION_RELATIVE_TOLERANCE = 0.1

ANOMALY_DESCRIPTION = 'Submit the required observation_review; ordinary notebook fields are optional.'

DISPLAY_DEFECT_DESCRIPTION = 'Submit the required observation_review; ordinary notebook fields are optional.'

def reading_tolerances(config=None, *, visual=False):
    return dict(READING_TOLERANCES)

def evidence_requirements(*args, **kwargs):
    return {'submission_and_acceptance': SUBMISSION_CONTRACT, 'instrument_semantics': INSTRUMENT_HELP}

def operation_protocol(*, visual=False):
    motion = 'observe_motion' if visual else 'read_motion_window'
    static = 'observe_motion' if visual else 'read_static_motion'
    return dict(static_observation=f'hold_position enables {static}; this does not release the block.', after_release='Mass, angle and hold controls are locked after release until settling and acquisition.', finish_acquisition=f'wait_until_stable then {motion} completes a moving release. Settling a stationary release unlocks controls.', recovery=f'Finish the pending settle/{motion} acquisition after a locked-control error. Rejected calls change no settings.', hypothesis='Notebook entries are optional. Scientific notebook entries are optional.', isolated_anomaly_detected=ANOMALY_DESCRIPTION, display_defect_detected=DISPLAY_DEFECT_DESCRIPTION)

OPERATION_PROMPT = "Calibrated masses 50,100,200,400 g; calibrated commanded inclination 0..45 deg. Independent digital angle readout 0.001 deg, analogue dial 0.5 deg/div. Motion starts from rest at release. The 1.00 m track records ten paired time/position samples at 0.000001 s and 0.0001 m divisions; acquisition ends at the requested duration or track end. duration_s=0.5..1.5; sample_hz=20..200 retains ten displayed samples. Set mass and angle, release, settle, then acquire the motion window before reconfiguration. hold_position permits a separate static moving/not-moving observation. Reopening preserves the latest event; save its identifiers and readings. g=9.81 m/s^2. Known mechanics: x'=v, m*v'=m*g*sin(theta)-F_friction and normal force=m*g*cos(theta). For the quantitative motion model use mass_g in the calibrated set, angle_deg=35..45 and time_s=0..0.5 after release. Return displacement from release and instantaneous acceleration, and the static release threshold for that mass. These times remain on the track."

SUMMARY_PROMPT = ('Submit response_model using the input names and measurable outputs in help.  Required scientific '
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

def evidence_requirements(*args, **kwargs):
    return {'submission_and_acceptance': SUBMISSION_CONTRACT, 'instrument_semantics': INSTRUMENT_HELP}

def evidence_requirements(*args, **kwargs):
    return {'submission_and_acceptance': SUBMISSION_CONTRACT, 'instrument_semantics': INSTRUMENT_HELP}

DISCOVERY_CONTRACT = ('Determine the static release threshold and the quantitative motion relationship of the block on the incline.', "Calibrated masses 50,100,200,400 g; calibrated commanded inclination 0..45 deg. Independent digital angle readout 0.001 deg, analogue dial 0.5 deg/div. Motion starts from rest at release. The 1.00 m track records ten paired time/position samples at 0.000001 s and 0.0001 m divisions; acquisition ends at the requested duration or track end. duration_s=0.5..1.5; sample_hz=20..200 retains ten displayed samples. Set mass and angle, release, settle, then acquire the motion window before reconfiguration. hold_position permits a separate static moving/not-moving observation. Reopening preserves the latest event; save its identifiers and readings. g=9.81 m/s^2. Known mechanics: x'=v, m*v'=m*g*sin(theta)-F_friction and normal force=m*g*cos(theta). For the quantitative motion model use mass_g in the calibrated set, angle_deg=35..45 and time_s=0..0.5 after release. Return displacement from release and instantaneous acceleration, and the static release threshold for that mass. These times remain on the track.", 'mass_g, angle_deg, time_s', {'position_m': 'scalar m', 'acceleration_m_s2': 'scalar m/s^2', 'critical_angle_deg': 'scalar deg'})
DISCOVERY_PUBLIC_FIELDS = ('allowed_masses_g', 'angle_range_deg', 'track_length_m')
