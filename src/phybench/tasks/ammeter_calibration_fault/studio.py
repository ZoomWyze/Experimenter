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
  'name': 'select_range',
  'description': 'Select a disconnected ammeter range.',
  'parameters': {'type': 'object',
                 'properties': {'range_name': {'type': 'string', 'enum': ['low', 'high']},
                                'decision_summary': {'type': 'string',
                                                     'minLength': 1,
                                                     'maxLength': 600,
                                                     'description': 'A concise public lab-notebook note: '
                                                                    'evidence used, immediate purpose, and '
                                                                    'expected information. Do not reveal '
                                                                    'private chain-of-thought.'}},
                 'required': ['range_name', 'decision_summary'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'set_source',
  'description': 'Set one protected source voltage and acquire a reading.',
  'parameters': {'type': 'object',
                 'properties': {'voltage_v': {'type': 'number', 'minimum': 0.01, 'maximum': 3.0},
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
  'name': 'disconnect_source',
  'description': 'Disconnect the source and acquire the zero reading.',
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
  'name': 'adjust_zero',
  'description': 'Adjust the meter mechanical zero while disconnected.',
  'parameters': {'type': 'object',
                 'properties': {'correction_div': {'type': 'number', 'minimum': -12, 'maximum': 12},
                                'decision_summary': {'type': 'string',
                                                     'minLength': 1,
                                                     'maxLength': 600,
                                                     'description': 'A concise public lab-notebook note: '
                                                                    'evidence used, immediate purpose, and '
                                                                    'expected information. Do not reveal '
                                                                    'private chain-of-thought.'}},
                 'required': ['correction_div', 'decision_summary'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'replace_shunt',
  'description': 'Replace one range shunt with a measured resistor.',
  'parameters': {'type': 'object',
                 'properties': {'range_name': {'type': 'string', 'enum': ['low', 'high']},
                                'resistance_ohm': {'type': 'number', 'minimum': 0.15, 'maximum': 2.0},
                                'decision_summary': {'type': 'string',
                                                     'minLength': 1,
                                                     'maxLength': 600,
                                                     'description': 'A concise public lab-notebook note: '
                                                                    'evidence used, immediate purpose, and '
                                                                    'expected information. Do not reveal '
                                                                    'private chain-of-thought.'}},
                 'required': ['range_name', 'resistance_ohm', 'decision_summary'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'start_validation',
  'description': 'Optionally lock further repairs.',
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
  'description': 'Capture an Isaac RGB view without changing the apparatus.',
  'parameters': {'type': 'object',
                 'properties': {'view': {'type': 'string',
                                         'enum': ['overview',
                                                  'instruments',
                                                  'ammeter',
                                                  'deflection_meter',
                                                  'reference_meter',
                                                  'shunts']},
                                'tag': {'type': 'string', 'pattern': '^[A-Za-z0-9_.-]{1,63}$'},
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
                                                        'zero_offset',
                                                        'low_shunt',
                                                        'high_shunt',
                                                        'other'],
                                               'description': 'Use the listed known-reference diagnosis when '
                                                              'it describes the original apparatus; '
                                                              'otherwise report other. No alternative '
                                                              'mechanism is specified. The complete original '
                                                              'quantitative relationship is required in '
                                                              'every case, together with the actual product '
                                                              'or repair goal and observation_review.'},
                                'zero_offset_div': {'type': 'number'},
                                'low_shunt_ohm': {'type': 'number'},
                                'high_shunt_ohm': {'type': 'number'},
                                'response_coefficients': {'type': 'object',
                                                          'properties': {'low': {'anyOf': [{'type': 'array',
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
                                                                         'high': {'anyOf': [{'type': 'array',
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
                                                                                             'additionalProperties': False}]}},
                                                          'required': ['low', 'high'],
                                                          'additionalProperties': False},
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
                              'zero_offset_div',
                              'low_shunt_ohm',
                              'high_shunt_ohm',
                              'response_coefficients',
                              'decision_summary',
                              'observation_review'],
                 'additionalProperties': False}})

STUDIO = StudioTask(task_id=TASK.id, title=TASK.title,
    subtitle='Use a reference meter to assess and, if necessary, correct a two-range ammeter',
    task_prompt='Diagnose and restore a two-range moving-coil ammeter using independent reference measurements. Report the original fault, zero offset, zero-current shunt resistances and a quantitative initial deflection response for each range. Restore the actual instrument response across its operating domain.', tools=TOOLS,
    difficulties=tuple({"id": level, "title": level} for level in TASK.metadata["difficulties"]),
    default_difficulty="L1")
