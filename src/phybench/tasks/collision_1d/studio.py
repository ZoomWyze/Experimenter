"""Current public scientific goal and instrument schemas; private grading stays in evaluator."""
from phybench.studio.contracts import StudioTask
from .spec import TASK

TOOLS = ({'type': 'function',
  'name': 'help',
  'description': 'Read the apparatus controls, ranges, units and required output format.',
  'parameters': {'type': 'object',
                 'properties': {'decision_summary': {'description': 'Optional diagnostic; any content is '
                                                                    'ignored by scientific acceptance.'}},
                 'required': [],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'state_hypothesis',
  'description': 'Optional scientific notebook.',
  'parameters': {'type': 'object',
                 'properties': {'statement': {'type': 'string'},
                                'prediction': {'type': 'string'},
                                'decision_summary': {'type': 'string',
                                                     'minLength': 1,
                                                     'maxLength': 600,
                                                     'description': 'A concise public lab-notebook note: '
                                                                    'evidence used, immediate purpose, and '
                                                                    'expected information. Do not reveal '
                                                                    'private chain-of-thought.'}},
                 'required': ['statement', 'decision_summary'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'calibrate_mass',
  'description': 'Capture a calibrated mass-scale Isaac instrument image; infer mass from pixels only.',
  'parameters': {'type': 'object',
                 'properties': {'mass_g': {'type': 'integer', 'enum': [200, 350, 500]},
                                'decision_summary': {'description': 'Optional diagnostic; any content is '
                                                                    'ignored by scientific acceptance.'}},
                 'required': ['mass_g'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'run_coast_calibration',
  'description': 'Capture a bidirectional coast-calibration Isaac instrument image; infer signed velocity '
                 'and drag from pixels.',
  'parameters': {'type': 'object',
                 'properties': {'mass_g': {'type': 'integer', 'enum': [200, 350, 500]},
                                'initial_velocity_m_s': {'type': 'number', 'minimum': -0.8, 'maximum': 0.8},
                                'duration_s': {'type': 'number', 'minimum': 0.5, 'maximum': 5.0},
                                'decision_summary': {'description': 'Optional diagnostic; any content is '
                                                                    'ignored by scientific acceptance.'}},
                 'required': ['mass_g', 'initial_velocity_m_s'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'configure_collision',
  'description': 'Configure one collision condition; the next run returns only a collision Isaac instrument '
                 'image.',
  'parameters': {'type': 'object',
                 'properties': {'mass_a_g': {'type': 'integer', 'enum': [200, 350, 500]},
                                'mass_b_g': {'type': 'integer', 'enum': [200, 350, 500]},
                                'velocity_a_m_s': {'type': 'number', 'minimum': -0.8, 'maximum': 0.8},
                                'velocity_b_m_s': {'type': 'number', 'minimum': -0.8, 'maximum': 0.8},
                                'decision_summary': {'description': 'Optional diagnostic; any content is '
                                                                    'ignored by scientific acceptance.'}},
                 'required': ['mass_a_g', 'mass_b_g', 'velocity_a_m_s', 'velocity_b_m_s'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'run_collision',
  'description': 'Run the configured collision and capture a calibrated photogate Isaac instrument image. '
                 'The receipt maps each visible row_index to event_id, vehicle_id and phase. '
                 'For a photogate reading in observation_review, use observation with event_id and quantity beam_times_s.',
  'parameters': {'type': 'object',
                 'properties': {'decision_summary': {'description': 'Optional diagnostic; any content is '
                                                                    'ignored by scientific acceptance.'}},
                 'required': [],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'submit',
  'description': 'Submit the final quantitative scientific model. Submit observation_review as a required '
                 'part of the final scientific result. Its correctness is assessed together with the other '
                 'final results. Assess the reliability of the acquired readings. Use status consistent and '
                 'an empty readings list when none are judged unreliable; otherwise use status questioned '
                 'and identify the readings using the identifiers and quantities specified by submit. Review '
                 'individual recorded values: a measurement fault makes a reading unreliable only when it '
                 'changes the displayed value at the instrument resolution. Do not mark unchanged values '
                 'merely because other readings in the same acquisition are unreliable. This does not '
                 'prescribe an experimental order or a minimum number of measurements.',
  'parameters': {'type': 'object',
                 'properties': {'response_model': {'type': 'object',
                                                   'properties': {'constants': {'type': 'object',
                                                                                'additionalProperties': True},
                                                                  'steps': {'type': 'array',
                                                                            'maxItems': 64,
                                                                            'items': {'type': 'object',
                                                                                      'properties': {'name': {'type': 'string'},
                                                                                                     'expression': {'type': 'string',
                                                                                                                    'maxLength': 12000}},
                                                                                      'required': ['name',
                                                                                                   'expression'],
                                                                                      'additionalProperties': False}},
                                                                  'outputs': {'type': 'object',
                                                                              'properties': {'velocity_a_after_m_s': {'type': 'string',
                                                                                                                      'maxLength': 12000,
                                                                                                                      'description': 'scalar '
                                                                                                                                     'm/s'},
                                                                                             'velocity_b_after_m_s': {'type': 'string',
                                                                                                                      'maxLength': 12000,
                                                                                                                      'description': 'scalar '
                                                                                                                                     'm/s'},
                                                                                             'restitution': {'type': 'string',
                                                                                                             'maxLength': 12000,
                                                                                                             'description': 'scalar '
                                                                                                                            'dimensionless'}},
                                                                              'required': ['velocity_a_after_m_s',
                                                                                           'velocity_b_after_m_s',
                                                                                           'restitution'],
                                                                              'additionalProperties': False}},
                                                   'required': ['outputs'],
                                                   'additionalProperties': False},
                                'reasoning': {'type': 'string'},
                                'observation_review': {'type': 'object',
                                                       'description': 'Submit observation_review as a '
                                                                      'required part of the final scientific '
                                                                      'result. Its correctness is assessed '
                                                                      'together with the other final '
                                                                      'results. Assess the reliability of '
                                                                      'the acquired readings. Use status '
                                                                      'consistent and an empty readings list '
                                                                      'when none are judged unreliable; '
                                                                      'otherwise use status questioned and '
                                                                      'identify the readings using the '
                                                                      'identifiers and quantities specified '
                                                                      'by submit. Review individual recorded '
                                                                      'values: a measurement fault makes a '
                                                                      'reading unreliable only when it '
                                                                      'changes the displayed value at the '
                                                                      'instrument resolution. Do not mark '
                                                                      'unchanged values merely because other '
                                                                      'readings in the same acquisition are '
                                                                      'unreliable. This does not prescribe '
                                                                      'an experimental order or a minimum '
                                                                      'number of measurements.',
                                                       'properties': {'status': {'type': 'string',
                                                                                 'enum': ['consistent',
                                                                                          'questioned'],
                                                                                 'description': 'Required '
                                                                                                'scientific '
                                                                                                'judgment: '
                                                                                                'consistent '
                                                                                                'for no '
                                                                                                'unreliable '
                                                                                                'readings, '
                                                                                                'otherwise '
                                                                                                'questioned.'},
                                                                      'readings': {'type': 'array',
                                                                                   'items': {'type': 'object',
                                                                                             'properties': {'observation': {'type': 'object',
                                                                                                                            'minProperties': 1,
                                                                                                                            'description': 'Copy '
                                                                                                                                           'the '
                                                                                                                                           'identifiers '
                                                                                                                                           'returned '
                                                                                                                                           'with '
                                                                                                                                           'the '
                                                                                                                                           'reading '
                                                                                                                                           '(reading_id, '
                                                                                                                                           'event_id, '
                                                                                                                                           'emission_id, '
                                                                                                                                           'or '
                                                                                                                                           'sample_id '
                                                                                                                                           'and '
                                                                                                                                           'reading_index).'},
                                                                                                            'quantity': {'type': 'string',
                                                                                                                         'minLength': 1,
                                                                                                                         'description': 'Instrument '
                                                                                                                                        'or '
                                                                                                                                        'measured '
                                                                                                                                        'quantity '
                                                                                                                                        'name.'},
                                                                                                            'explanation': {'type': 'string'}},
                                                                                             'required': ['observation',
                                                                                                          'quantity'],
                                                                                             'additionalProperties': False},
                                                                                   'description': 'Identify '
                                                                                                  'all '
                                                                                                  'unreliable '
                                                                                                  'acquired '
                                                                                                  'readings, '
                                                                                                  'each '
                                                                                                  'once, and '
                                                                                                  'no '
                                                                                                  'reliable '
                                                                                                  'readings; '
                                                                                                  'the '
                                                                                                  'returned '
                                                                                                  'identifiers '
                                                                                                  'and '
                                                                                                  'measured '
                                                                                                  'quantities '
                                                                                                  'must '
                                                                                                  'match '
                                                                                                  'those '
                                                                                                  'readings. '
                                                                                                  'Use an '
                                                                                                  'empty '
                                                                                                  'list when '
                                                                                                  'none were '
                                                                                                  'identified.'}},
                                                       'required': ['status', 'readings'],
                                                       'additionalProperties': False},
                                'decision_summary': {'type': 'string',
                                                     'minLength': 1,
                                                     'maxLength': 600,
                                                     'description': 'A concise public lab-notebook note: '
                                                                    'evidence used, immediate purpose, and '
                                                                    'expected information. Do not reveal '
                                                                    'private chain-of-thought.'}},
                 'required': ['response_model', 'observation_review', 'decision_summary'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'observe',
  'description': 'Capture the current Isaac instrument view',
  'parameters': {'type': 'object',
                 'properties': {'view': {'type': 'string',
                                         'enum': ['overview', 'mass', 'coast', 'photogates']},
                                'decision_summary': {'description': 'Optional diagnostic; any content is '
                                                                    'ignored by scientific acceptance.'}},
                 'required': ['view'],
                 'additionalProperties': False}})

STUDIO = StudioTask(task_id=TASK.id, title=TASK.title,
    subtitle='Identify the final quantitative scientific result',
    task_prompt='Determine restitution and the quantitative velocity relationship across one-dimensional cart collisions.', tools=TOOLS,
    difficulties=tuple({"id": level, "title": level} for level in TASK.metadata["difficulties"]),
    default_difficulty="L1")
