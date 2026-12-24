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
  'name': 'fill_water',
  'description': 'Load a fresh ambient water charge; reset probe, heater and time.',
  'parameters': {'type': 'object',
                 'properties': {'mass_g': {'type': 'number', 'minimum': 50, 'maximum': 150},
                                'decision_summary': {'type': 'string',
                                                     'minLength': 1,
                                                     'maxLength': 600,
                                                     'description': 'A concise public lab-notebook note: '
                                                                    'evidence used, immediate purpose, and '
                                                                    'expected information. Do not reveal '
                                                                    'private chain-of-thought.'}},
                 'required': ['mass_g', 'decision_summary'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'reference_bath',
  'description': 'Start a fresh 20 to 40 C reference bath probe step.',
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
  'name': 'set_heater',
  'description': 'Set delivered heater power.',
  'parameters': {'type': 'object',
                 'properties': {'power_w': {'type': 'number', 'minimum': 0, 'maximum': 20},
                                'decision_summary': {'type': 'string',
                                                     'minLength': 1,
                                                     'maxLength': 600,
                                                     'description': 'A concise public lab-notebook note: '
                                                                    'evidence used, immediate purpose, and '
                                                                    'expected information. Do not reveal '
                                                                    'private chain-of-thought.'}},
                 'required': ['power_w', 'decision_summary'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'wait',
  'description': 'Advance time and acquire fresh instruments.',
  'parameters': {'type': 'object',
                 'properties': {'seconds': {'type': 'number', 'minimum': 0, 'maximum': 1800, 'multipleOf': 1},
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
  'description': 'Replace one component before validation.',
  'parameters': {'type': 'object',
                 'properties': {'component': {'type': 'string', 'enum': ['probe', 'insulation']},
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
  'name': 'add_solid',
  'description': 'Add a 50 g solid at 60 C to fresh ambient water.',
  'parameters': {'type': 'object',
                 'properties': {'mass_g': {'type': 'number', 'enum': [50]},
                                'temperature_c': {'type': 'number', 'enum': [60]},
                                'decision_summary': {'type': 'string',
                                                     'minLength': 1,
                                                     'maxLength': 600,
                                                     'description': 'A concise public lab-notebook note: '
                                                                    'evidence used, immediate purpose, and '
                                                                    'expected information. Do not reveal '
                                                                    'private chain-of-thought.'}},
                 'required': ['mass_g', 'temperature_c', 'decision_summary'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'observe',
  'description': 'Reopen a stored instrument view without advancing time.',
  'parameters': {'type': 'object',
                 'properties': {'view': {'type': 'string',
                                         'enum': ['overview',
                                                  'instruments',
                                                  'thermometer',
                                                  'reference_bath',
                                                  'power_meter',
                                                  'calorimeter']},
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
                 'properties': {'cup_heat_capacity_j_k': {'type': 'number'},
                                'probe_time_constant_s': {'type': 'number'},
                                'diagnosis': {'type': 'string',
                                              'enum': ['none', 'probe', 'insulation', 'other'],
                                              'description': 'Use the listed known-reference diagnosis when '
                                                             'it describes the original apparatus; otherwise '
                                                             'report other. No alternative mechanism is '
                                                             'specified. The complete original quantitative '
                                                             'relationship is required in every case, '
                                                             'together with the actual product or repair '
                                                             'goal and observation_review.'},
                                'solid_specific_heat_j_kg_k': {'type': 'number'},
                                'heat_loss_coefficients': {'anyOf': [{'type': 'array',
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
                 'required': ['cup_heat_capacity_j_k',
                              'probe_time_constant_s',
                              'diagnosis',
                              'solid_specific_heat_j_kg_k',
                              'heat_loss_coefficients',
                              'decision_summary',
                              'observation_review'],
                 'additionalProperties': False}})

STUDIO = StudioTask(task_id=TASK.id, title=TASK.title,
    subtitle='Thermal calibration, service and validation',
    task_prompt='Determine the original cup heat capacity, heat-loss relation and thermometer response. Diagnose the original fault, restore an actually healthy system, and determine the solid specific heat.', tools=TOOLS,
    difficulties=tuple({"id": level, "title": level} for level in TASK.metadata["difficulties"]),
    default_difficulty="L1")
