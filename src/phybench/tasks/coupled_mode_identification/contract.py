"""Scientific goal, instrument semantics and final-result acceptance."""
from phybench.core.result_only import SUBMISSION_VALIDITY_CONTRACT
from phybench.core.measurement_diagnosis import REPORT_TEXT, REPORT_SCHEMA

PROMPT = ('Determine the quantitative driven displacement relationships of the two observable mechanical '
 'coordinates.')

TASK_PROMPT = ('Determine the quantitative driven displacement relationships of the two observable mechanical '
 'coordinates.')

INSTRUMENT_HELP = ('Frequency0.3..3 Hz, force0.0005..0.002 N, drive port0 or1, added mass0..0.15 kg on the first '
 'observed coordinate. Acquire reports in-phase and quadrature displacement for both coordinates, '
 'readout step0.001 mm. The reference clock uses x(t)=Re[X exp(i*2*pi*f*t)]; quadrature is Im[X]. '
 'Return four displacements in the order specified by the output names.')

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

PREDICTION_CONTRACT = ('Frequency0.3..3 Hz, force0.0005..0.002 N, drive port0 or1, added mass0..0.15 kg on the first '
 'observed coordinate. Acquire reports in-phase and quadrature displacement for both coordinates, '
 'readout step0.001 mm. The reference clock uses x(t)=Re[X exp(i*2*pi*f*t)]; quadrature is Im[X]. '
 'Return four displacements in the order specified by the output names.')

SETUP = {'goal': 'Determine the quantitative driven displacement relationships of the two observable '
         'mechanical coordinates.',
 'instruments': 'Frequency0.3..3 Hz, force0.0005..0.002 N, drive port0 or1, added mass0..0.15 kg '
                'on the first observed coordinate. Acquire reports in-phase and quadrature '
                'displacement for both coordinates, readout step0.001 mm. The reference clock uses '
                'x(t)=Re[X exp(i*2*pi*f*t)]; quadrature is Im[X]. Return four displacements in the '
                'order specified by the output names.',
 'model_inputs': 'frequency_hz, drive, force_n, added_mass_kg',
 'model_outputs': {'x1_in_phase': 'scalar mm',
                   'x1_quadrature': 'scalar mm',
                   'x2_in_phase': 'scalar mm',
                   'x2_quadrature': 'scalar mm'},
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

# Keep every setup surface aligned with the public, level-blind report contract.
SETUP['instrument_help'] = INSTRUMENT_HELP
SETUP['submission_contract'] = SUBMISSION_CONTRACT

KEYS = ('k1_n_m', 'k2_n_m', 'k12_n_m', 'k23_n_m', 'k3_n_m')

CHANNELS = ('x1_in_phase', 'x1_quadrature', 'x2_in_phase', 'x2_quadrature')

MODEL = 'Known masses M=diag(0.25+added_mass,0.30,0.18) kg and damping C=0.10*M kg/s. K=[[k1+k12,-k12,0],[-k12,k2+k12+k23,-k23],[0,-k23,k3+k23]] N/m. M*x_second_derivative+C*x_first_derivative+K*x=F. Steady X=(K-w*w*M+i*w*C)^-1 F, w=2*pi*frequency. x(t)=Re[X*exp(i*w*t)]. Only coordinates 1 and 2 are observed, in mm; in_phase=Re[X], quadrature=Im[X]. The sealed attachment exterior does not reveal its connection. Public model families: two_visible_modes (k23=0; disconnected k3 is unidentifiable, report both zero); coupled_attachment (k23>0,k3>0). Public fitting domain: k1=[8,32], k2=[8,36], k12=[1,16], active k23=[1,13], active k3=[3,20] N/m. These domains are not the hidden configuration ranges.'

SCIENTIFIC_PROMPT = ('Determine the quantitative driven displacement relationships of the two observable mechanical '
 'coordinates.')

DISCOVERY_CONTRACT = ('Determine the quantitative driven displacement relationships of the two observable mechanical coordinates.', 'Frequency0.3..3 Hz, force0.0005..0.002 N, drive port0 or1, added mass0..0.15 kg on the first observed coordinate. Acquire reports in-phase and quadrature displacement for both coordinates, readout step0.001 mm. The reference clock uses x(t)=Re[X exp(i*2*pi*f*t)]; quadrature is Im[X]. Return four displacements in the order specified by the output names.', 'frequency_hz, drive, force_n, added_mass_kg', {'x1_in_phase': 'scalar mm', 'x1_quadrature': 'scalar mm', 'x2_in_phase': 'scalar mm', 'x2_quadrature': 'scalar mm'})
DISCOVERY_PUBLIC_FIELDS = ()
