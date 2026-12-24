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
  'name': 'connect_standard',
  'description': 'Connect the certified 100 ohm resistor.',
  'parameters': {'type': 'object',
                 'properties': {'decision_summary': {'description': 'Optional diagnostic; any content is '
                                                                    'ignored by scientific acceptance.'}},
                 'required': [],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'load_cell',
  'description': 'Connect the unknown cell.',
  'parameters': {'type': 'object',
                 'properties': {'decision_summary': {'description': 'Optional diagnostic; any content is '
                                                                    'ignored by scientific acceptance.'}},
                 'required': [],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'set_frequency',
  'description': 'Set one frequency.',
  'parameters': {'type': 'object',
                 'properties': {'frequency_hz': {'type': 'number', 'minimum': 0.01, 'maximum': 10000},
                                'decision_summary': {'description': 'Optional diagnostic; any content is '
                                                                    'ignored by scientific acceptance.'}},
                 'required': ['frequency_hz'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'set_amplitude',
  'description': 'Set small-signal excitation.',
  'parameters': {'type': 'object',
                 'properties': {'amplitude_mv': {'type': 'number', 'minimum': 5, 'maximum': 10},
                                'decision_summary': {'description': 'Optional diagnostic; any content is '
                                                                    'ignored by scientific acceptance.'}},
                 'required': ['amplitude_mv'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'acquire',
  'description': 'Settle five cycles and acquire one frequency.',
  'parameters': {'type': 'object',
                 'properties': {'cycles': {'type': 'integer', 'minimum': 3, 'maximum': 10},
                                'decision_summary': {'description': 'Optional diagnostic; any content is '
                                                                    'ignored by scientific acceptance.'}},
                 'required': [],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'observe',
  'description': 'Read an existing instrument display without acquisition.',
  'parameters': {'type': 'object',
                 'properties': {'view': {'type': 'string',
                                         'enum': ['overview',
                                                  'electrode_cell',
                                                  'nyquist_plot',
                                                  'bode_plot',
                                                  'impedance_meter',
                                                  'instruments']},
                                'tag': {'type': 'string'},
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
                                                                              'properties': {'real_ohm': {'type': 'string',
                                                                                                          'maxLength': 12000,
                                                                                                          'description': 'scalar '
                                                                                                                         'ohm'},
                                                                                             'imag_ohm': {'type': 'string',
                                                                                                          'maxLength': 12000,
                                                                                                          'description': 'scalar '
                                                                                                                         'ohm'}},
                                                                              'required': ['real_ohm',
                                                                                           'imag_ohm'],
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
    task_prompt='Determine the quantitative complex impedance relationship of the supplied electrochemical cell over the available frequencies.', tools=TOOLS,
    difficulties=tuple({"id": level, "title": level} for level in TASK.metadata["difficulties"]),
    default_difficulty="L1")
