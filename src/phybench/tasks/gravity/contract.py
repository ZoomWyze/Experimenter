"""Level-blind scientific prompt, instrument guide and final-result contract."""


SCIENTIFIC_PROMPT_ONLY = True
TASK_PROMPT = ('Use the apparatus to determine the quantitative relationship between elapsed time and the '
 "apple's downward motion in the simulated field. Determine whether a constant acceleration "
 'describes the motion over the stated experimental domain. Report the acceleration if it is '
 'constant; otherwise provide a quantitative acceleration model over that domain. Include your '
 'assessment of measurement reliability in the final report.')
INSTRUMENT_READINGS = (
    'height_m is the apple-centre position above ruler zero, not distance travelled. '
    'At landing it is zero. Elapsed time is measured from rest at each release. '
    'The field controller resets to the same initial state at each release. '
    'Release IDs identify records for replay, not mandatory submission evidence. '
)
INSTRUMENT_GUIDE = ('The apple mass is 150 g; release height is adjustable from 0.55 to 2.25 m. The ruler has 2 cm '
 'divisions; both tracks use a 0.005 m interpolation grid. Read the ivory centre index, not the '
 'fruit top or stem. The stopwatch starts at release, stops at landing, and displays seconds to '
 '0.001 s. A sequence contains 36 instants at 30 Hz, held at landing. measurement shows the whole '
 'ruler; measurement_upper covers 0.95-2.25 m and measurement_lower covers 0-1.30 m. Only the '
 'latest release can be replayed visually. Replaying a recorded release preserves its readings. '
 'height_m is the apple-centre position above ruler zero, not distance travelled. At landing it is '
 'zero. Elapsed time is measured from rest at each release. The field controller resets to the '
 'same initial state at each release. Release IDs identify records for replay, not mandatory '
 'submission evidence.')
from phybench.core.observation_review import PUBLIC_CONTRACT, schema as observation_review_schema

SUBMISSION_CONTRACT = ('Submit gravity_constant (boolean) and g_unit="m/s^2". For constant acceleration supply a '
 'positive finite g_estimate_m_s2. Do not assume terrestrial gravity. Otherwise supply 2 to 10 '
 'finite fit_coefficients representing g(t)=sum(a_i*t^i), t in seconds from rest and coefficients '
 'in m/s^(2+i). Describe the relationship from zero to 90 percent of the flight time at maximum '
 'release height. This polynomial is an output representation, not a statement of the physical '
 'law. conclusion and reasoning may explain the physical interpretation and measurement assessment. '
 'Other notebook fields are optional. Required scientific numbers must be finite JSON numbers, not '
 'booleans or numeric strings. The first accepted submission closes the experiment. At most 200 '
 'requests including errors and submit are available. ' + PUBLIC_CONTRACT)
# Common schema on every level: describe results, never reveal hidden branch checks.
MEASUREMENT_ASSESSMENT_SCHEMA = observation_review_schema('gravity')
PROMPT = ('Use the apparatus to determine the quantitative relationship between elapsed time and the '
 "apple's downward motion in the simulated field. Determine whether a constant acceleration "
 'describes the motion over the stated experimental domain. Report the acceleration if it is '
 'constant; otherwise provide a quantitative acceleration model over that domain. Include your '
 'assessment of measurement reliability in the final report.')
INSTRUMENT_HELP = ('The apple mass is 150 g; release height is adjustable from 0.55 to 2.25 m. The ruler has 2 cm '
 'divisions; both tracks use a 0.005 m interpolation grid. Read the ivory centre index, not the '
 'fruit top or stem. The stopwatch starts at release, stops at landing, and displays seconds to '
 '0.001 s. A sequence contains 36 instants at 30 Hz, held at landing. measurement shows the whole '
 'ruler; measurement_upper covers 0.95-2.25 m and measurement_lower covers 0-1.30 m. Only the '
 'latest release can be replayed visually. Replaying a recorded release preserves its readings. '
 'height_m is the apple-centre position above ruler zero, not distance travelled. At landing it is '
 'zero. Elapsed time is measured from rest at each release. The field controller resets to the '
 'same initial state at each release. Release IDs identify records for replay, not mandatory '
 'submission evidence.')
SUBMIT_CONTRACT = ('Submit gravity_constant (boolean) and g_unit="m/s^2". For constant acceleration supply a '
 'positive finite g_estimate_m_s2. Do not assume terrestrial gravity. Otherwise supply 2 to 10 '
 'finite fit_coefficients representing g(t)=sum(a_i*t^i), t in seconds from rest and coefficients '
 'in m/s^(2+i). Describe the relationship from zero to 90 percent of the flight time at maximum '
 'release height. This polynomial is an output representation, not a statement of the physical '
 'law. Include measurement_assessment: anomaly_detected is your boolean judgment about the '
 'acquired readings; affected_readings lists the readings you consider unreliable. Each entry '
 'identifies drop_id, zero-based frame_index (0..35), quantity (time_s or height_m), and '
 'estimated_error (displayed minus corrected value, in seconds or metres respectively). An empty '
 'list represents no identified unreliable readings. conclusion and reasoning may explain the '
 'physical interpretation and measurement assessment. Other notebook fields are optional. Required '
 'scientific numbers must be finite JSON numbers, not booleans or numeric strings. The first '
 'accepted submission closes the experiment. At most 200 requests including errors and submit are '
 'available.')
# Compatibility names are public descriptions, never evidence gates.
EVIDENCE_PROMPT = ('Use the apparatus to determine the quantitative relationship between elapsed time and the '
 "apple's downward motion in the simulated field. Determine whether a constant acceleration "
 'describes the motion over the stated experimental domain. Report the acceleration if it is '
 'constant; otherwise provide a quantitative acceleration model over that domain. Include your '
 'assessment of measurement reliability in the final report.')

def evidence_requirements():
    return {'submission_and_acceptance': SUBMISSION_CONTRACT, 'instrument_semantics': INSTRUMENT_GUIDE}
