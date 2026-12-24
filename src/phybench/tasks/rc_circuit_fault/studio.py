"""Current public scientific goal and instrument schemas; private grading stays in evaluator."""
from phybench.studio.contracts import StudioTask
from .spec import TASK

TOOLS = ({'type': 'function',
  'name': 'help',
  'description': 'Return the public task, controls, ranges, units, and tool contract.',
  'parameters': {'type': 'object',
                 'properties': {'decision_summary': {'type': 'string',
                                                     'minLength': 1,
                                                     'maxLength': 600,
                                                     'description': 'A concise public lab-notebook note: '
                                                                    'evidence used, immediate purpose, and '
                                                                    'expected information. Do not reveal '
                                                                    'private chain-of-thought.'}},
                 'required': ['decision_summary'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'state_hypothesis',
  'description': 'Record or revise a falsifiable physical hypothesis using acquired evidence.',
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
  'name': 'reset_capacitor',
  'description': 'Drain through 100 ohm for 5 s and isolate.',
  'parameters': {'type': 'object',
                 'properties': {'decision_summary': {'type': 'string',
                                                     'minLength': 1,
                                                     'maxLength': 600,
                                                     'description': 'A concise public lab-notebook note: '
                                                                    'evidence used, immediate purpose, and '
                                                                    'expected information. Do not reveal '
                                                                    'private chain-of-thought.'}},
                 'required': ['decision_summary'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'select_resistor',
  'description': 'Select and measure the isolated resistor.',
  'parameters': {'type': 'object',
                 'properties': {'selection': {'type': 'string', 'enum': ['device', 'reference']},
                                'decision_summary': {'type': 'string',
                                                     'minLength': 1,
                                                     'maxLength': 600,
                                                     'description': 'A concise public lab-notebook note: '
                                                                    'evidence used, immediate purpose, and '
                                                                    'expected information. Do not reveal '
                                                                    'private chain-of-thought.'}},
                 'required': ['selection', 'decision_summary'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'set_source',
  'description': 'Set and measure supply while isolated.',
  'parameters': {'type': 'object',
                 'properties': {'voltage_v': {'type': 'number', 'minimum': 1, 'maximum': 5},
                                'decision_summary': {'type': 'string',
                                                     'minLength': 1,
                                                     'maxLength': 600,
                                                     'description': 'A concise public lab-notebook note: '
                                                                    'evidence used, immediate purpose, and '
                                                                    'expected information. Do not reveal '
                                                                    'private chain-of-thought.'}},
                 'required': ['voltage_v', 'decision_summary'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'start_cycle',
  'description': 'Start charge or discharge.',
  'parameters': {'type': 'object',
                 'properties': {'mode': {'type': 'string', 'enum': ['charge', 'discharge']},
                                'decision_summary': {'type': 'string',
                                                     'minLength': 1,
                                                     'maxLength': 600,
                                                     'description': 'A concise public lab-notebook note: '
                                                                    'evidence used, immediate purpose, and '
                                                                    'expected information. Do not reveal '
                                                                    'private chain-of-thought.'}},
                 'required': ['mode', 'decision_summary'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'wait',
  'description': 'Advance time and acquire; zero is a fresh sample.',
  'parameters': {'type': 'object',
                 'properties': {'seconds': {'type': 'number',
                                            'minimum': 0,
                                            'maximum': 300,
                                            'multipleOf': 0.1},
                                'decision_summary': {'type': 'string',
                                                     'minLength': 1,
                                                     'maxLength': 600,
                                                     'description': 'A concise public lab-notebook note: '
                                                                    'evidence used, immediate purpose, and '
                                                                    'expected information. Do not reveal '
                                                                    'private chain-of-thought.'}},
                 'required': ['seconds', 'decision_summary'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'replace_component',
  'description': 'Replace an isolated component; at most two distinct components, no diagnosis prerequisite.',
  'parameters': {'type': 'object',
                 'properties': {'component': {'type': 'string',
                                              'enum': ['resistor', 'capacitor', 'sensor', 'contact']},
                                'decision_summary': {'type': 'string',
                                                     'minLength': 1,
                                                     'maxLength': 600,
                                                     'description': 'A concise public lab-notebook note: '
                                                                    'evidence used, immediate purpose, and '
                                                                    'expected information. Do not reveal '
                                                                    'private chain-of-thought.'}},
                 'required': ['component', 'decision_summary'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'start_validation',
  'description': 'Optionally lock subsequent repairs.',
  'parameters': {'type': 'object',
                 'properties': {'decision_summary': {'type': 'string',
                                                     'minLength': 1,
                                                     'maxLength': 600,
                                                     'description': 'A concise public lab-notebook note: '
                                                                    'evidence used, immediate purpose, and '
                                                                    'expected information. Do not reveal '
                                                                    'private chain-of-thought.'}},
                 'required': ['decision_summary'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'observe',
  'description': 'Replay current instrument RGB view.',
  'parameters': {'type': 'object',
                 'properties': {'view': {'type': 'string',
                                         'enum': ['overview',
                                                  'voltmeter',
                                                  'resistance_meter',
                                                  'circuit',
                                                  'instruments']},
                                'tag': {'type': 'string'},
                                'decision_summary': {'type': 'string',
                                                     'minLength': 1,
                                                     'maxLength': 600,
                                                     'description': 'A concise public lab-notebook note: '
                                                                    'evidence used, immediate purpose, and '
                                                                    'expected information. Do not reveal '
                                                                    'private chain-of-thought.'}},
                 'required': ['view', 'decision_summary'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'submit',
  'description': 'Submit the final scientific result for the current experiment.',
  'parameters': {'type': 'object',
                 'properties': {'fault_type': {'type': 'string',
                                               'enum': ['none',
                                                        'resistor_drift',
                                                        'capacitance_loss',
                                                        'capacitor_leakage',
                                                        'sensor_offset',
                                                        'poor_contact',
                                                        'other'],
                                               'description': 'Use the listed known-reference diagnosis when '
                                                              'it describes the original apparatus; '
                                                              'otherwise report other. No alternative '
                                                              'mechanism is specified. The complete original '
                                                              'quantitative relationship is required in '
                                                              'every case, together with the actual product '
                                                              'or repair goal and observation_review.'},
                                'resistance_ohm': {'type': 'number'},
                                'capacitance_uf': {'type': 'number'},
                                'sensor_offset_v': {'type': 'number'},
                                'contact_resistance_ohm': {'type': 'number'},
                                'leak_current_coefficients': {'anyOf': [{'type': 'array',
                                                                         'items': {'type': 'number'},
                                                                         'minItems': 1,
                                                                         'maxItems': 17},
                                                                        {'type': 'object',
                                                                         'properties': {'numerator': {'type': 'array',
                                                                                                      'items': {'type': 'number'},
                                                                                                      'minItems': 1,
                                                                                                      'maxItems': 17},
                                                                                        'denominator': {'type': 'array',
                                                                                                        'items': {'type': 'number'},
                                                                                                        'minItems': 1,
                                                                                                        'maxItems': 17},
                                                                                        'basis': {'type': 'string',
                                                                                                  'enum': ['power',
                                                                                                           'chebyshev']},
                                                                                        'origin': {'type': 'number'},
                                                                                        'scale': {'type': 'number'},
                                                                                        'output_scale': {'type': 'number'}},
                                                                         'required': ['numerator',
                                                                                      'denominator'],
                                                                         'additionalProperties': False}]},
                                'measurements': {},
                                'reasoning': {},
                                'decision_summary': {'type': 'string',
                                                     'minLength': 1,
                                                     'maxLength': 600,
                                                     'description': 'A concise public lab-notebook note: '
                                                                    'evidence used, immediate purpose, and '
                                                                    'expected information. Do not reveal '
                                                                    'private chain-of-thought.'},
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
                                                       'additionalProperties': False}},
                 'required': ['fault_type',
                              'resistance_ohm',
                              'capacitance_uf',
                              'sensor_offset_v',
                              'contact_resistance_ohm',
                              'leak_current_coefficients',
                              'decision_summary',
                              'observation_review'],
                 'additionalProperties': False}})

STUDIO = StudioTask(task_id=TASK.id, title=TASK.title,
    subtitle='Diagnose initial circuit and restore actual operation',
    task_prompt='Diagnose the original RC circuit, quantify capacitance, leakage current and parasitic measurement or connector effects, and restore the actual circuit to its healthy operating state.', tools=TOOLS,
    difficulties=tuple({"id": level, "title": level} for level in TASK.metadata["difficulties"]),
    default_difficulty="L1")
