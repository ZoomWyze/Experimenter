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
  'name': 'calculate',
  'description': 'Scientific calculator using only supplied numbers. calculate(steps), 1..24 named '
                 'expressions evaluated in order, no saved state. Each step has name and expression. '
                 'Expressions support numbers, rectangular lists, prior step names, + - * / ** @, '
                 'indexing/slices, pi, and '
                 'abs,sqrt,exp,log,log10,sin,cos,tan,sum,mean,min,max,clip,dot,transpose,stack,concat,solve,lstsq. '
                 'min/max/sum reduce an array; stack/concat take one list of arrays. solve(A,b) solves a '
                 'square linear system; lstsq(A,b) solves only the supplied linear system. No imports, '
                 'attributes, loops, specimen access, automatic nonlinear fitting or measurements. Finite '
                 'arrays only: at most 4096 elements and 128 per axis.',
  'parameters': {'type': 'object',
                 'properties': {'steps': {'type': 'array',
                                          'minItems': 1,
                                          'maxItems': 24,
                                          'items': {'type': 'object',
                                                    'properties': {'name': {'type': 'string'},
                                                                   'expression': {'type': 'string'}},
                                                    'required': ['name', 'expression'],
                                                    'additionalProperties': False}},
                                'decision_summary': {'description': 'Optional diagnostic; any content is '
                                                                    'ignored by scientific acceptance.'}},
                 'required': ['steps'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'install_coupon',
  'description': 'Discard used membrane and install an identical fresh coupon with zero pressure history.',
  'parameters': {'type': 'object',
                 'properties': {'decision_summary': {'description': 'Optional diagnostic; any content is '
                                                                    'ignored by scientific acceptance.'}},
                 'required': [],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'load_feed',
  'description': 'Discard remaining feed and install a certified 600mL standard bottle.',
  'parameters': {'type': 'object',
                 'properties': {'concentration': {'type': 'number'},
                                'decision_summary': {'description': 'Optional diagnostic; any content is '
                                                                    'ignored by scientific acceptance.'}},
                 'required': ['concentration'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'set_pressure',
  'description': 'Set hydraulic pressure without resetting membrane history.',
  'parameters': {'type': 'object',
                 'properties': {'pressure': {'type': 'number'},
                                'decision_summary': {'description': 'Optional diagnostic; any content is '
                                                                    'ignored by scientific acceptance.'}},
                 'required': ['pressure'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'set_crossflow',
  'description': 'Set feed crossflow velocity without resetting membrane history.',
  'parameters': {'type': 'object',
                 'properties': {'crossflow': {'type': 'number'},
                                'decision_summary': {'description': 'Optional diagnostic; any content is '
                                                                    'ignored by scientific acceptance.'}},
                 'required': ['crossflow'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'acquire',
  'description': 'Advance a timed collection and record integrated water and salt measurements.',
  'parameters': {'type': 'object',
                 'properties': {'duration': {'type': 'number'},
                                'decision_summary': {'description': 'Optional diagnostic; any content is '
                                                                    'ignored by scientific acceptance.'}},
                 'required': ['duration'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'observe',
  'description': 'Capture current apparatus without advancing physical time.',
  'parameters': {'type': 'object',
                 'properties': {'view': {'type': 'string',
                                         'enum': ['overview',
                                                  'pressure_flow',
                                                  'chemistry_balance',
                                                  'response_plot',
                                                  'membrane_cell']},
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
                                                                              'properties': {'collection_mass_g': {'type': 'string',
                                                                                                                   'maxLength': 12000,
                                                                                                                   'description': 'scalar '
                                                                                                                                  'g'},
                                                                                             'permeate_conductivity_ms_cm': {'type': 'string',
                                                                                                                             'maxLength': 12000,
                                                                                                                             'description': 'scalar '
                                                                                                                                            'mS/cm'}},
                                                                              'required': ['collection_mass_g',
                                                                                           'permeate_conductivity_ms_cm'],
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
    task_prompt='Determine quantitative collected-water and permeate-conductivity relationships for the membrane under the available operating histories.', tools=TOOLS,
    difficulties=tuple({"id": level, "title": level} for level in TASK.metadata["difficulties"]),
    default_difficulty="L1")
