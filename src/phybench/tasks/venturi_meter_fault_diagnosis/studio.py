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
  'name': 'set_flow',
  'description': 'Set the flow control without advancing time.',
  'parameters': {'type': 'object',
                 'properties': {'l_min': {'type': 'number', 'minimum': 0, 'maximum': 2},
                                'decision_summary': {'type': 'string',
                                                     'minLength': 1,
                                                     'maxLength': 600,
                                                     'description': 'A concise public lab-notebook note: '
                                                                    'evidence used, immediate purpose, and '
                                                                    'expected information. Do not reveal '
                                                                    'private chain-of-thought.'}},
                 'required': ['l_min', 'decision_summary'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'wait',
  'description': 'Advance the pressure channel without acquiring a new display.',
  'parameters': {'type': 'object',
                 'properties': {'seconds': {'type': 'number',
                                            'minimum': 0,
                                            'maximum': 120,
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
  'name': 'acquire',
  'description': 'Acquire independent working, reference and timer displays.',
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
  'name': 'collect',
  'description': 'Collect water for an independent volume/time flow measurement.',
  'parameters': {'type': 'object',
                 'properties': {'seconds': {'type': 'number',
                                            'minimum': 10,
                                            'maximum': 60,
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
  'name': 'record_diagnosis',
  'description': 'Optional diagnosis notebook, without evidence validation or commitment.',
  'parameters': {'type': 'object',
                 'properties': {'fault': {'type': 'string',
                                          'enum': ['normal', 'zero_offset', 'slow_line', 'other']},
                                'evidence_reading_ids': {'type': 'array', 'items': {'type': 'string'}},
                                'decision_summary': {'type': 'string',
                                                     'minLength': 1,
                                                     'maxLength': 600,
                                                     'description': 'A concise public lab-notebook note: '
                                                                    'evidence used, immediate purpose, and '
                                                                    'expected information. Do not reveal '
                                                                    'private chain-of-thought.'}},
                 'required': ['fault', 'decision_summary'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'zero_meter',
  'description': 'Subtract correction_pa from the zero at zero flow; no diagnosis prerequisite.',
  'parameters': {'type': 'object',
                 'properties': {'correction_pa': {'type': 'number', 'minimum': -400, 'maximum': 400},
                                'decision_summary': {'type': 'string',
                                                     'minLength': 1,
                                                     'maxLength': 600,
                                                     'description': 'A concise public lab-notebook note: '
                                                                    'evidence used, immediate purpose, and '
                                                                    'expected information. Do not reveal '
                                                                    'private chain-of-thought.'}},
                 'required': ['correction_pa', 'decision_summary'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'replace_line',
  'description': 'Replace the pressure line at zero flow, without a diagnosis prerequisite.',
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
  'name': 'lock_repair',
  'description': 'Optionally lock subsequent interventions.',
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
  'description': 'Capture an instrument view without advancing time.',
  'parameters': {'type': 'object',
                 'properties': {'view': {'type': 'string',
                                         'enum': ['overview',
                                                  'instruments',
                                                  'working_gauge',
                                                  'reference_gauge',
                                                  'collection_cylinder',
                                                  'timer',
                                                  'valve']},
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
                 'properties': {'fault': {'type': 'string',
                                          'enum': ['normal', 'zero_offset', 'slow_line', 'other'],
                                          'description': 'Use the listed known-reference diagnosis when it '
                                                         'describes the original apparatus; otherwise report '
                                                         'other. No alternative mechanism is specified. The '
                                                         'complete original quantitative relationship is '
                                                         'required in every case, together with the actual '
                                                         'product or repair goal and observation_review.'},
                                'a_pa_per_l_min': {'type': 'number'},
                                'b_pa_per_l_min_squared': {'type': 'number'},
                                'initial_tau_s': {'type': 'number'},
                                'channel_coefficients': {'anyOf': [{'type': 'array',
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
                                                                    'required': ['numerator', 'denominator'],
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
                 'required': ['fault',
                              'a_pa_per_l_min',
                              'b_pa_per_l_min_squared',
                              'initial_tau_s',
                              'channel_coefficients',
                              'decision_summary',
                              'observation_review'],
                 'additionalProperties': False}})

STUDIO = StudioTask(task_id=TASK.id, title=TASK.title,
    subtitle='Independent flow calibration and pressure-channel verification',
    task_prompt='Diagnose and restore a Venturi pressure measurement channel using independent pressure and flow instruments. Report the original fault, flow-pressure calibration, equilibrium transfer curve and response time. Restore the actual healthy channel.', tools=TOOLS,
    difficulties=tuple({"id": level, "title": level} for level in TASK.metadata["difficulties"]),
    default_difficulty="L1")
