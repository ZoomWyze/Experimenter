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
  'name': 'calculate',
  'description': 'Scientific calculator using only supplied numbers. calculate(steps), 1..24 named '
                 'expressions evaluated in order, no saved state. Each step has name and expression. '
                 'Expressions support numbers, rectangular lists, prior step names, + - * / ** @, '
                 'indexing/slices, pi, and '
                 'abs,sqrt,exp,log,log10,sin,cos,tan,sum,mean,min,max,clip,dot,transpose,stack,concat,solve,lstsq. '
                 'min/max/sum reduce an array; stack/concat take one list of arrays. solve(A,b) solves a '
                 'square linear system; lstsq(A,b) solves only the supplied linear system. No imports, '
                 'attributes, loops, specimen access, automatic nonlinear fitting or measurements. Finite '
                 'arrays only: at most 4096 elements and 128 per axis. The whole calculation costs one tool '
                 'request and creates no evidence.',
  'parameters': {'type': 'object',
                 'properties': {'steps': {'type': 'array',
                                          'minItems': 1,
                                          'maxItems': 24,
                                          'items': {'type': 'object',
                                                    'properties': {'name': {'type': 'string'},
                                                                   'expression': {'type': 'string'}},
                                                    'required': ['name', 'expression'],
                                                    'additionalProperties': False}},
                                'decision_summary': {'type': 'string',
                                                     'minLength': 1,
                                                     'maxLength': 600,
                                                     'description': 'A concise public lab-notebook note: '
                                                                    'evidence used, immediate purpose, and '
                                                                    'expected information. Do not reveal '
                                                                    'private chain-of-thought.'}},
                 'required': ['steps', 'decision_summary'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'calculate_liquid_split',
  'description': 'Compute the disclosed centrifugation liquid/salt partition for YOUR supplied incoming '
                 'volume_ml and salt_mmol. Returns supernatant and pellet liquid inventories only; no batch '
                 'access, protein fit, recipe or measurement. Costs one request and creates no evidence.',
  'parameters': {'type': 'object',
                 'properties': {'volume_ml': {'type': 'number', 'minimum': 0.001, 'maximum': 40},
                                'salt_mmol': {'type': 'number', 'minimum': 0, 'maximum': 300},
                                'decision_summary': {'type': 'string',
                                                     'minLength': 1,
                                                     'maxLength': 600,
                                                     'description': 'A concise public lab-notebook note: '
                                                                    'evidence used, immediate purpose, and '
                                                                    'expected information. Do not reveal '
                                                                    'private chain-of-thought.'}},
                 'required': ['volume_ml', 'salt_mmol', 'decision_summary'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'assay_native_activity',
  'description': 'Measure sealed specimen catalytic activity per mg E in its ORIGINAL salt matrix; read the '
                 'product screen.',
  'parameters': {'type': 'object',
                 'properties': {'sample_id': {'type': 'string'},
                                'decision_summary': {'type': 'string',
                                                     'minLength': 1,
                                                     'maxLength': 600,
                                                     'description': 'A concise public lab-notebook note: '
                                                                    'evidence used, immediate purpose, and '
                                                                    'expected information. Do not reveal '
                                                                    'private chain-of-thought.'}},
                 'required': ['sample_id', 'decision_summary'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'aliquot',
  'description': 'Remove an actual measured aliquot from a finite source and create a new batch.',
  'parameters': {'type': 'object',
                 'properties': {'batch_id': {'type': 'string'},
                                'volume_ml': {'type': 'number'},
                                'decision_summary': {'type': 'string',
                                                     'minLength': 1,
                                                     'maxLength': 600,
                                                     'description': 'A concise public lab-notebook note: '
                                                                    'evidence used, immediate purpose, and '
                                                                    'expected information. Do not reveal '
                                                                    'private chain-of-thought.'}},
                 'required': ['batch_id', 'volume_ml', 'decision_summary'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'set_temperature',
  'description': 'Set one batch temperature without changing its contents.',
  'parameters': {'type': 'object',
                 'properties': {'batch_id': {'type': 'string'},
                                'temperature': {'type': 'number'},
                                'decision_summary': {'type': 'string',
                                                     'minLength': 1,
                                                     'maxLength': 600,
                                                     'description': 'A concise public lab-notebook note: '
                                                                    'evidence used, immediate purpose, and '
                                                                    'expected information. Do not reveal '
                                                                    'private chain-of-thought.'}},
                 'required': ['batch_id', 'temperature', 'decision_summary'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'add_salt',
  'description': 'Weigh and add the specified mass of solid ammonium sulfate.',
  'parameters': {'type': 'object',
                 'properties': {'batch_id': {'type': 'string'},
                                'mass_g': {'type': 'number'},
                                'decision_summary': {'type': 'string',
                                                     'minLength': 1,
                                                     'maxLength': 600,
                                                     'description': 'A concise public lab-notebook note: '
                                                                    'evidence used, immediate purpose, and '
                                                                    'expected information. Do not reveal '
                                                                    'private chain-of-thought.'}},
                 'required': ['batch_id', 'mass_g', 'decision_summary'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'centrifuge',
  'description': 'Equilibrate and separate real supernatant and entrained-mother-liquid pellet; consume '
                 'source batch.',
  'parameters': {'type': 'object',
                 'properties': {'batch_id': {'type': 'string'},
                                'decision_summary': {'type': 'string',
                                                     'minLength': 1,
                                                     'maxLength': 600,
                                                     'description': 'A concise public lab-notebook note: '
                                                                    'evidence used, immediate purpose, and '
                                                                    'expected information. Do not reveal '
                                                                    'private chain-of-thought.'}},
                 'required': ['batch_id', 'decision_summary'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'add_buffer',
  'description': 'Add measured salt-free buffer from finite inventory.',
  'parameters': {'type': 'object',
                 'properties': {'batch_id': {'type': 'string'},
                                'volume_ml': {'type': 'number'},
                                'decision_summary': {'type': 'string',
                                                     'minLength': 1,
                                                     'maxLength': 600,
                                                     'description': 'A concise public lab-notebook note: '
                                                                    'evidence used, immediate purpose, and '
                                                                    'expected information. Do not reveal '
                                                                    'private chain-of-thought.'}},
                 'required': ['batch_id', 'volume_ml', 'decision_summary'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'take_sample',
  'description': 'Remove an independent 0.05mL clear-liquid sample; return its immutable identity.',
  'parameters': {'type': 'object',
                 'properties': {'batch_id': {'type': 'string'},
                                'decision_summary': {'type': 'string',
                                                     'minLength': 1,
                                                     'maxLength': 600,
                                                     'description': 'A concise public lab-notebook note: '
                                                                    'evidence used, immediate purpose, and '
                                                                    'expected information. Do not reveal '
                                                                    'private chain-of-thought.'}},
                 'required': ['batch_id', 'decision_summary'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'assay',
  'description': 'Read the three calibrated channels for an existing sample; re-reading is not a fresh '
                 'sample.',
  'parameters': {'type': 'object',
                 'properties': {'sample_id': {'type': 'string'},
                                'decision_summary': {'type': 'string',
                                                     'minLength': 1,
                                                     'maxLength': 600,
                                                     'description': 'A concise public lab-notebook note: '
                                                                    'evidence used, immediate purpose, and '
                                                                    'expected information. Do not reveal '
                                                                    'private chain-of-thought.'}},
                 'required': ['sample_id', 'decision_summary'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'commit_plan',
  'description': 'Optionally store a plan note; it neither controls processing nor acceptance.',
  'parameters': {'type': 'object',
                 'properties': {'temperature': {'type': 'number'},
                                'lower_saturation': {'type': 'number'},
                                'upper_saturation': {'type': 'number'},
                                'predicted_purity': {'type': 'number'},
                                'predicted_recovery': {'type': 'number'},
                                'decision_summary': {'type': 'string',
                                                     'minLength': 1,
                                                     'maxLength': 600,
                                                     'description': 'A concise public lab-notebook note: '
                                                                    'evidence used, immediate purpose, and '
                                                                    'expected information. Do not reveal '
                                                                    'private chain-of-thought.'}},
                 'required': ['temperature',
                              'lower_saturation',
                              'upper_saturation',
                              'predicted_purity',
                              'predicted_recovery',
                              'decision_summary'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'load_dialysis',
  'description': 'Load one existing sample batch into the dialysis unit.',
  'parameters': {'type': 'object',
                 'properties': {'batch_id': {'type': 'string'},
                                'decision_summary': {'type': 'string',
                                                     'minLength': 1,
                                                     'maxLength': 600,
                                                     'description': 'A concise public lab-notebook note: '
                                                                    'evidence used, immediate purpose, and '
                                                                    'expected information. Do not reveal '
                                                                    'private chain-of-thought.'}},
                 'required': ['batch_id', 'decision_summary'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'replace_bath',
  'description': 'Discard old bath and install a measured finite salt-free bath.',
  'parameters': {'type': 'object',
                 'properties': {'volume_ml': {'type': 'number'},
                                'decision_summary': {'type': 'string',
                                                     'minLength': 1,
                                                     'maxLength': 600,
                                                     'description': 'A concise public lab-notebook note: '
                                                                    'evidence used, immediate purpose, and '
                                                                    'expected information. Do not reveal '
                                                                    'private chain-of-thought.'}},
                 'required': ['volume_ml', 'decision_summary'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'wait_dialysis',
  'description': 'Advance finite-bath salt diffusion by the specified minutes.',
  'parameters': {'type': 'object',
                 'properties': {'duration': {'type': 'number'},
                                'decision_summary': {'type': 'string',
                                                     'minLength': 1,
                                                     'maxLength': 600,
                                                     'description': 'A concise public lab-notebook note: '
                                                                    'evidence used, immediate purpose, and '
                                                                    'expected information. Do not reveal '
                                                                    'private chain-of-thought.'}},
                 'required': ['duration', 'decision_summary'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'recover_dialysis',
  'description': 'Recover the same retained sample from the unit.',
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
  'name': 'designate_product',
  'description': 'Irreversibly choose the one actual product batch to validate.',
  'parameters': {'type': 'object',
                 'properties': {'batch_id': {'type': 'string'},
                                'decision_summary': {'type': 'string',
                                                     'minLength': 1,
                                                     'maxLength': 600,
                                                     'description': 'A concise public lab-notebook note: '
                                                                    'evidence used, immediate purpose, and '
                                                                    'expected information. Do not reveal '
                                                                    'private chain-of-thought.'}},
                 'required': ['batch_id', 'decision_summary'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'measure_product',
  'description': 'Read current remaining product volume and salt saturation after sampling.',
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
  'description': 'Capture current apparatus without advancing physical time.',
  'parameters': {'type': 'object',
                 'properties': {'view': {'type': 'string',
                                         'enum': ['overview',
                                                  'assay',
                                                  'product',
                                                  'fractionation',
                                                  'dialysis']},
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
                 'properties': {'measurements': {},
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
                 'required': ['decision_summary', 'observation_review'],
                 'additionalProperties': False}})

STUDIO = StudioTask(task_id=TASK.id, title=TASK.title,
    subtitle='Prepare an actual active enzyme product.',
    task_prompt='Prepare one actual recovered enzyme product meeting purity, native catalytic activity, original-unit recovery, salt and volume targets.', tools=TOOLS,
    difficulties=tuple({"id": level, "title": level} for level in TASK.metadata["difficulties"]),
    default_difficulty="L1")
