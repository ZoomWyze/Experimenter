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
  'name': 'set_reporter',
  'description': 'Set reporter dose for subsequent samples.',
  'parameters': {'type': 'object',
                 'properties': {'dose': {'type': 'number', 'minimum': 0.5, 'maximum': 4},
                                'decision_summary': {'type': 'string',
                                                     'minLength': 1,
                                                     'maxLength': 600,
                                                     'description': 'A concise public lab-notebook note: '
                                                                    'evidence used, immediate purpose, and '
                                                                    'expected information. Do not reveal '
                                                                    'private chain-of-thought.'}},
                 'required': ['dose', 'decision_summary'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'precondition_target',
  'description': 'Set substrate-free target preincubation.',
  'parameters': {'type': 'object',
                 'properties': {'seconds': {'type': 'number', 'minimum': 0, 'maximum': 120},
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
  'name': 'prepare_sample',
  'description': 'Prepare a fresh substrate or intermediate solution.',
  'parameters': {'type': 'object',
                 'properties': {'mode': {'type': 'string', 'enum': ['reaction', 'challenge']},
                                'concentration_mM': {'type': 'number', 'minimum': 0.05, 'maximum': 1},
                                'decision_summary': {'type': 'string',
                                                     'minLength': 1,
                                                     'maxLength': 600,
                                                     'description': 'A concise public lab-notebook note: '
                                                                    'evidence used, immediate purpose, and '
                                                                    'expected information. Do not reveal '
                                                                    'private chain-of-thought.'}},
                 'required': ['mode', 'concentration_mM', 'decision_summary'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'start_assay',
  'description': 'Inject target into a fresh prepared sample.',
  'parameters': {'type': 'object',
                 'properties': {'target_dose': {'type': 'number', 'minimum': 0.5, 'maximum': 2},
                                'decision_summary': {'type': 'string',
                                                     'minLength': 1,
                                                     'maxLength': 600,
                                                     'description': 'A concise public lab-notebook note: '
                                                                    'evidence used, immediate purpose, and '
                                                                    'expected information. Do not reveal '
                                                                    'private chain-of-thought.'}},
                 'required': ['target_dose', 'decision_summary'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'acquire',
  'description': 'Acquire one trace per sample; optional 4..12 calibrated sample times.',
  'parameters': {'type': 'object',
                 'properties': {'duration_s': {'type': 'number',
                                               'minimum': 20,
                                               'maximum': 180,
                                               'multipleOf': 0.4},
                                'sample_times_s': {'type': 'array',
                                                   'items': {'type': 'number'},
                                                   'minItems': 4,
                                                   'maxItems': 12},
                                'decision_summary': {'type': 'string',
                                                     'minLength': 1,
                                                     'maxLength': 600,
                                                     'description': 'A concise public lab-notebook note: '
                                                                    'evidence used, immediate purpose, and '
                                                                    'expected information. Do not reveal '
                                                                    'private chain-of-thought.'}},
                 'required': ['duration_s', 'decision_summary'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'replace_reporter',
  'description': 'Replace reporter once without a diagnosis prerequisite.',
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
  'name': 'start_validation',
  'description': 'Optionally lock subsequent maintenance.',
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
  'description': 'Replay current RGB without resampling.',
  'parameters': {'type': 'object',
                 'properties': {'view': {'type': 'string',
                                         'enum': ['overview', 'reaction_trace', 'readings', 'sample_rack']},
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
                 'properties': {'reporter_state': {'type': 'string',
                                                   'enum': ['healthy', 'reduced_capacity', 'other'],
                                                   'description': 'Use the listed known-reference diagnosis '
                                                                  'when it describes the original apparatus; '
                                                                  'otherwise report other. No alternative '
                                                                  'mechanism is specified. The complete '
                                                                  'original quantitative relationship is '
                                                                  'required in every case, together with the '
                                                                  'actual product or repair goal and '
                                                                  'observation_review.'},
                                'activation': {'type': 'string', 'enum': ['rapid', 'slow']},
                                'vmax': {'type': 'number'},
                                'activation_s': {'type': 'number'},
                                'reporter_rate_coefficients': {'anyOf': [{'type': 'array',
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
                 'required': ['reporter_state',
                              'activation',
                              'vmax',
                              'activation_s',
                              'reporter_rate_coefficients',
                              'decision_summary',
                              'observation_review'],
                 'additionalProperties': False}})

STUDIO = StudioTask(task_id=TASK.id, title=TASK.title,
    subtitle='Diagnose initial kinetics and restore actual operation',
    task_prompt='Diagnose the original coupled assay, quantify target activation and reporter kinetics, and restore an actually healthy reporter while preserving the target sample.', tools=TOOLS,
    difficulties=tuple({"id": level, "title": level} for level in TASK.metadata["difficulties"]),
    default_difficulty="L1")
