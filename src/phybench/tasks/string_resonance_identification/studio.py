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
  'name': 'set_frequency',
  'description': 'Set the generator frequency.',
  'parameters': {'type': 'object',
                 'properties': {'hz': {'type': 'number', 'minimum': 5, 'maximum': 250},
                                'decision_summary': {'description': 'Optional diagnostic; any content is '
                                                                    'ignored by scientific acceptance.'}},
                 'required': ['hz'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'set_tension',
  'description': 'Set the string tension.',
  'parameters': {'type': 'object',
                 'properties': {'newton': {'type': 'number', 'minimum': 2, 'maximum': 8},
                                'decision_summary': {'description': 'Optional diagnostic; any content is '
                                                                    'ignored by scientific acceptance.'}},
                 'required': ['newton'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'set_length',
  'description': 'Move the fixed node to set effective length.',
  'parameters': {'type': 'object',
                 'properties': {'metre': {'type': 'number', 'minimum': 0.6, 'maximum': 1},
                                'decision_summary': {'description': 'Optional diagnostic; any content is '
                                                                    'ignored by scientific acceptance.'}},
                 'required': ['metre'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'set_drive_amplitude',
  'description': 'Set the small-amplitude drive strength.',
  'parameters': {'type': 'object',
                 'properties': {'mm': {'type': 'number', 'minimum': 0.2, 'maximum': 1},
                                'decision_summary': {'description': 'Optional diagnostic; any content is '
                                                                    'ignored by scientific acceptance.'}},
                 'required': ['mm'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'wait',
  'description': 'Operate the declared instrument.',
  'parameters': {'type': 'object',
                 'properties': {'seconds': {'type': 'number', 'minimum': 2, 'maximum': 60},
                                'decision_summary': {'description': 'Optional diagnostic; any content is '
                                                                    'ignored by scientific acceptance.'}},
                 'required': ['seconds'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'record_acquisition',
  'description': 'Optional notebook tool. Its records and predictions never determine scientific correctness '
                 'or success.',
  'parameters': {'type': 'object',
                 'properties': {'sample_id': {'type': 'integer', 'minimum': 0},
                                'frequency_hz': {'type': 'number'},
                                'tension_n': {'type': 'number'},
                                'length_m': {'type': 'number'},
                                'displacement_0_mm': {'type': 'array',
                                                      'items': {'type': 'number'},
                                                      'minItems': 25,
                                                      'maxItems': 25},
                                'displacement_90_mm': {'type': 'array',
                                                       'items': {'type': 'number'},
                                                       'minItems': 25,
                                                       'maxItems': 25},
                                'decision_summary': {'description': 'Optional diagnostic; any content is '
                                                                    'ignored by scientific acceptance.'}},
                 'required': ['sample_id',
                              'frequency_hz',
                              'tension_n',
                              'length_m',
                              'displacement_0_mm',
                              'displacement_90_mm'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'correct_readings',
  'description': 'Optional notebook tool. Its records and predictions never determine scientific correctness '
                 'or success.',
  'parameters': {'type': 'object',
                 'properties': {'measurements': {'description': 'Optional diagnostic; any content is ignored '
                                                                'by scientific acceptance.'},
                                'decision_summary': {'description': 'Optional diagnostic; any content is '
                                                                    'ignored by scientific acceptance.'}},
                 'required': [],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'observe',
  'description': 'Reopen the current instrument or phase view without reacquisition.',
  'parameters': {'type': 'object',
                 'properties': {'view': {'type': 'string',
                                         'enum': ['overview',
                                                  'instruments',
                                                  'generator',
                                                  'tension_meter',
                                                  'length_scale',
                                                  'string_profile',
                                                  'string_phase_0',
                                                  'string_phase_90',
                                                  'string_phase_0_table',
                                                  'string_phase_90_table']},
                                'tag': {'type': 'string', 'pattern': '^[A-Za-z0-9_.-]{1,63}$'},
                                'decision_summary': {'description': 'Optional diagnostic; any content is '
                                                                    'ignored by scientific acceptance.'}},
                 'required': ['view'],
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
                                                                              'properties': {'phase0_mm': {'type': 'string',
                                                                                                           'maxLength': 12000,
                                                                                                           'description': '25-element '
                                                                                                                          'array '
                                                                                                                          'mm'},
                                                                                             'phase90_mm': {'type': 'string',
                                                                                                            'maxLength': 12000,
                                                                                                            'description': '25-element '
                                                                                                                           'array '
                                                                                                                           'mm'},
                                                                                             'linear_density_kg_m': {'type': 'string',
                                                                                                                     'maxLength': 12000,
                                                                                                                     'description': 'scalar '
                                                                                                                                    'kg/m'}},
                                                                              'required': ['phase0_mm',
                                                                                           'phase90_mm',
                                                                                           'linear_density_kg_m'],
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
                 'additionalProperties': False}})

STUDIO = StudioTask(task_id=TASK.id, title=TASK.title,
    subtitle='Identify the final quantitative scientific result',
    task_prompt='Determine the specimen linear density and the quantitative displacement profiles under the available driven conditions.', tools=TOOLS,
    difficulties=tuple({"id": level, "title": level} for level in TASK.metadata["difficulties"]),
    default_difficulty="L1")
