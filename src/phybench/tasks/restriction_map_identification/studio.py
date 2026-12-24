"""Current public scientific goal and instrument schemas; private grading stays in evaluator."""
from phybench.studio.contracts import StudioTask
from .spec import TASK

TOOLS = ({'type': 'function',
  'name': 'help',
  'description': 'Return the public task, controls, ranges, units, and tool contract.',
  'parameters': {'type': 'object',
                 'properties': {'decision_summary': {'description': 'Optional diagnostic; any content is '
                                                                    'ignored by scientific acceptance.'}},
                 'required': [],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'state_hypothesis',
  'description': 'Optional notebook tool. Its records and predictions never determine scientific correctness '
                 'or success.',
  'parameters': {'type': 'object',
                 'properties': {'statement': {'type': 'string'},
                                'prediction': {'type': 'string'},
                                'decision_summary': {'description': 'Optional diagnostic; any content is '
                                                                    'ignored by scientific acceptance.'}},
                 'required': ['statement'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'take_aliquot',
  'description': 'take aliquot. See help for physical conditions.',
  'parameters': {'type': 'object',
                 'properties': {'decision_summary': {'description': 'Optional diagnostic; any content is '
                                                                    'ignored by scientific acceptance.'}},
                 'required': [],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'add_enzyme',
  'description': 'add enzyme. See help for physical conditions.',
  'parameters': {'type': 'object',
                 'properties': {'tube': {'type': 'string'},
                                'enzyme': {'type': 'string'},
                                'decision_summary': {'description': 'Optional diagnostic; any content is '
                                                                    'ignored by scientific acceptance.'}},
                 'required': ['tube', 'enzyme'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'incubate',
  'description': 'incubate. See help for physical conditions.',
  'parameters': {'type': 'object',
                 'properties': {'tube': {'type': 'string'},
                                'minutes': {'type': 'number'},
                                'decision_summary': {'description': 'Optional diagnostic; any content is '
                                                                    'ignored by scientific acceptance.'}},
                 'required': ['tube'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'load_lane',
  'description': 'Load a digested tube, or tube="ladder" for the supplied standard. Returns the lane ID for '
                 'run_gel and image_lane.',
  'parameters': {'type': 'object',
                 'properties': {'tube': {'type': 'string'},
                                'decision_summary': {'description': 'Optional diagnostic; any content is '
                                                                    'ignored by scientific acceptance.'}},
                 'required': ['tube'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'run_gel',
  'description': 'run gel. See help for physical conditions.',
  'parameters': {'type': 'object',
                 'properties': {'lane': {'type': 'string'},
                                'decision_summary': {'description': 'Optional diagnostic; any content is '
                                                                    'ignored by scientific acceptance.'}},
                 'required': ['lane'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'image_lane',
  'description': 'image lane. See help for physical conditions.',
  'parameters': {'type': 'object',
                 'properties': {'lane': {'type': 'string'},
                                'decision_summary': {'description': 'Optional diagnostic; any content is '
                                                                    'ignored by scientific acceptance.'}},
                 'required': ['lane'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'select_band',
  'description': 'select band. See help for physical conditions.',
  'parameters': {'type': 'object',
                 'properties': {'lane': {'type': 'string'},
                                'distance_mm': {'type': 'number'},
                                'decision_summary': {'description': 'Optional diagnostic; any content is '
                                                                    'ignored by scientific acceptance.'}},
                 'required': ['lane', 'distance_mm'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'recover_band',
  'description': 'recover band. See help for physical conditions.',
  'parameters': {'type': 'object',
                 'properties': {'decision_summary': {'description': 'Optional diagnostic; any content is '
                                                                    'ignored by scientific acceptance.'}},
                 'required': [],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'partial_digest',
  'description': 'partial digest. See help for physical conditions.',
  'parameters': {'type': 'object',
                 'properties': {'tube': {'type': 'string'},
                                'decision_summary': {'description': 'Optional diagnostic; any content is '
                                                                    'ignored by scientific acceptance.'}},
                 'required': ['tube'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'commit_prediction',
  'description': 'Optional notebook tool. Its records and predictions never determine scientific correctness '
                 'or success.',
  'parameters': {'type': 'object',
                 'properties': {'tube': {'type': 'string'},
                                'fragment_lengths_bp': {'type': 'array', 'items': {'type': 'number'}},
                                'decision_summary': {'description': 'Optional diagnostic; any content is '
                                                                    'ignored by scientific acceptance.'}},
                 'required': ['tube', 'fragment_lengths_bp'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'submit',
  'description': 'Submit the final scientific result for the current experiment.',
  'parameters': {'type': 'object',
                 'properties': {'total_length_bp': {'type': 'number'},
                                'sites_a_bp': {'type': 'array', 'items': {'type': 'number'}},
                                'sites_b_bp': {'type': 'array', 'items': {'type': 'number'}},
                                'measurements': {'description': 'Optional diagnostic; any content is ignored '
                                                                'by scientific acceptance.'},
                                'reasoning': {'description': 'Optional diagnostic; any content is ignored by '
                                                             'scientific acceptance.'},
                                'decision_summary': {'description': 'Optional diagnostic; any content is '
                                                                    'ignored by scientific acceptance.'},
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
                 'required': ['total_length_bp', 'sites_a_bp', 'sites_b_bp', 'observation_review'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'observe',
  'description': 'Reopen an existing instrument display.',
  'parameters': {'type': 'object',
                 'properties': {'view': {'type': 'string',
                                         'enum': ['overview',
                                                  'reaction_rack',
                                                  'gel',
                                                  'recovery_station',
                                                  'band_table',
                                                  'instruments']},
                                'tag': {'type': 'string'},
                                'decision_summary': {'description': 'Optional diagnostic; any content is '
                                                                    'ignored by scientific acceptance.'}},
                 'required': ['view'],
                 'additionalProperties': False}})

STUDIO = StudioTask(task_id=TASK.id, title=TASK.title,
    subtitle='Identify the final quantitative scientific result',
    task_prompt='Determine total DNA length and the circular enzyme-site map, including the composition of unresolved parent-fragment bands.', tools=TOOLS,
    difficulties=tuple({"id": level, "title": level} for level in TASK.metadata["difficulties"]),
    default_difficulty="L1")
