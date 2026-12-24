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
  'name': 'assay_residual_solvent',
  'description': 'Measure immutable specimen residual-solvent mass fraction with the headspace detector.',
  'parameters': {'type': 'object',
                 'properties': {'sample_id': {'type': 'integer', 'minimum': 0},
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
  'name': 'prepare_probe',
  'description': 'Prepare a pure-target saturated-solubility reservoir.',
  'parameters': {'type': 'object',
                 'properties': {'solvent': {'type': 'string', 'enum': ['methanol', 'toluene']},
                                'decision_summary': {'type': 'string',
                                                     'minLength': 1,
                                                     'maxLength': 600,
                                                     'description': 'A concise public lab-notebook note: '
                                                                    'evidence used, immediate purpose, and '
                                                                    'expected information. Do not reveal '
                                                                    'private chain-of-thought.'}},
                 'required': ['solvent', 'decision_summary'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'set_probe_temperature',
  'description': 'Equilibrate a probe at a selected temperature.',
  'parameters': {'type': 'object',
                 'properties': {'probe_id': {'type': 'integer', 'minimum': 0},
                                'temperature_c': {'type': 'number', 'minimum': 20, 'maximum': 60},
                                'decision_summary': {'type': 'string',
                                                     'minLength': 1,
                                                     'maxLength': 600,
                                                     'description': 'A concise public lab-notebook note: '
                                                                    'evidence used, immediate purpose, and '
                                                                    'expected information. Do not reveal '
                                                                    'private chain-of-thought.'}},
                 'required': ['probe_id', 'temperature_c', 'decision_summary'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'take_saturated_sample',
  'description': 'Take a fresh 1 mL saturated aliquot at the current probe temperature.',
  'parameters': {'type': 'object',
                 'properties': {'probe_id': {'type': 'integer', 'minimum': 0},
                                'decision_summary': {'type': 'string',
                                                     'minLength': 1,
                                                     'maxLength': 600,
                                                     'description': 'A concise public lab-notebook note: '
                                                                    'evidence used, immediate purpose, and '
                                                                    'expected information. Do not reveal '
                                                                    'private chain-of-thought.'}},
                 'required': ['probe_id', 'decision_summary'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'evaporate_sample',
  'description': 'Evaporate one saturated aliquot to dryness.',
  'parameters': {'type': 'object',
                 'properties': {'residue_id': {'type': 'integer', 'minimum': 0},
                                'decision_summary': {'type': 'string',
                                                     'minLength': 1,
                                                     'maxLength': 600,
                                                     'description': 'A concise public lab-notebook note: '
                                                                    'evidence used, immediate purpose, and '
                                                                    'expected information. Do not reveal '
                                                                    'private chain-of-thought.'}},
                 'required': ['residue_id', 'decision_summary'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'weigh_sample',
  'description': 'Weigh one dry solubility residue.',
  'parameters': {'type': 'object',
                 'properties': {'residue_id': {'type': 'integer', 'minimum': 0},
                                'decision_summary': {'type': 'string',
                                                     'minLength': 1,
                                                     'maxLength': 600,
                                                     'description': 'A concise public lab-notebook note: '
                                                                    'evidence used, immediate purpose, and '
                                                                    'expected information. Do not reveal '
                                                                    'private chain-of-thought.'}},
                 'required': ['residue_id', 'decision_summary'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'load_batch',
  'description': 'Weigh feed into a new batch vessel assigned a solvent.',
  'parameters': {'type': 'object',
                 'properties': {'feed_mass_g': {'type': 'number', 'minimum': 0.05, 'maximum': 2},
                                'solvent': {'type': 'string', 'enum': ['methanol', 'toluene']},
                                'decision_summary': {'type': 'string',
                                                     'minLength': 1,
                                                     'maxLength': 600,
                                                     'description': 'A concise public lab-notebook note: '
                                                                    'evidence used, immediate purpose, and '
                                                                    'expected information. Do not reveal '
                                                                    'private chain-of-thought.'}},
                 'required': ['feed_mass_g', 'solvent', 'decision_summary'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'add_solvent',
  'description': 'Add solvent to a batch before hot filtration.',
  'parameters': {'type': 'object',
                 'properties': {'batch_id': {'type': 'integer', 'minimum': 0},
                                'volume_ml': {'type': 'number', 'minimum': 0.01, 'maximum': 50},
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
  'name': 'heat_batch',
  'description': 'Heat a feed/solvent mixture and inspect dissolution.',
  'parameters': {'type': 'object',
                 'properties': {'batch_id': {'type': 'integer', 'minimum': 0},
                                'temperature_c': {'type': 'number', 'minimum': 20, 'maximum': 60},
                                'decision_summary': {'type': 'string',
                                                     'minLength': 1,
                                                     'maxLength': 600,
                                                     'description': 'A concise public lab-notebook note: '
                                                                    'evidence used, immediate purpose, and '
                                                                    'expected information. Do not reveal '
                                                                    'private chain-of-thought.'}},
                 'required': ['batch_id', 'temperature_c', 'decision_summary'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'hot_filter',
  'description': 'Filter hot solution; target must be completely dissolved.',
  'parameters': {'type': 'object',
                 'properties': {'batch_id': {'type': 'integer', 'minimum': 0},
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
  'name': 'cool_batch',
  'description': 'Cool hot-filtered solution to crystallize the target.',
  'parameters': {'type': 'object',
                 'properties': {'batch_id': {'type': 'integer', 'minimum': 0},
                                'temperature_c': {'type': 'number', 'minimum': 20, 'maximum': 60},
                                'decision_summary': {'type': 'string',
                                                     'minLength': 1,
                                                     'maxLength': 600,
                                                     'description': 'A concise public lab-notebook note: '
                                                                    'evidence used, immediate purpose, and '
                                                                    'expected information. Do not reveal '
                                                                    'private chain-of-thought.'}},
                 'required': ['batch_id', 'temperature_c', 'decision_summary'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'collect_crystals',
  'description': 'Collect cooled crystals by suction filtration.',
  'parameters': {'type': 'object',
                 'properties': {'batch_id': {'type': 'integer', 'minimum': 0},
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
  'name': 'wash_crystals',
  'description': 'Apply one cold wash to collected crystals.',
  'parameters': {'type': 'object',
                 'properties': {'batch_id': {'type': 'integer', 'minimum': 0},
                                'volume_ml': {'type': 'number', 'minimum': 0.01, 'maximum': 5},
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
  'name': 'dry_crystals',
  'description': 'Dry collected crystals for the selected duration; measure residual solvent to assess '
                 'quality.',
  'parameters': {'type': 'object',
                 'properties': {'batch_id': {'type': 'integer', 'minimum': 0},
                                'minutes': {'type': 'number', 'minimum': 1, 'maximum': 60},
                                'decision_summary': {'type': 'string',
                                                     'minLength': 1,
                                                     'maxLength': 600,
                                                     'description': 'A concise public lab-notebook note: '
                                                                    'evidence used, immediate purpose, and '
                                                                    'expected information. Do not reveal '
                                                                    'private chain-of-thought.'}},
                 'required': ['batch_id', 'minutes', 'decision_summary'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'weigh_product',
  'description': 'Weigh wet or dry collected product, including residual solvent.',
  'parameters': {'type': 'object',
                 'properties': {'batch_id': {'type': 'integer', 'minimum': 0},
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
  'name': 'take_product_sample',
  'description': 'Remove a fresh 0.005 g total wet or dry product sample, including failing material.',
  'parameters': {'type': 'object',
                 'properties': {'batch_id': {'type': 'integer', 'minimum': 0},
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
  'name': 'measure_melting_range',
  'description': 'Measure onset and clear temperatures of a product sample.',
  'parameters': {'type': 'object',
                 'properties': {'sample_id': {'type': 'integer', 'minimum': 0},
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
  'name': 'assay_purity',
  'description': 'Assay a product sample on a calibrated chromatography detector.',
  'parameters': {'type': 'object',
                 'properties': {'sample_id': {'type': 'integer', 'minimum': 0},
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
  'name': 'observe',
  'description': 'Capture the apparatus without changing its state.',
  'parameters': {'type': 'object',
                 'properties': {'view': {'type': 'string',
                                         'enum': ['overview',
                                                  'balance',
                                                  'thermometer',
                                                  'melting_point',
                                                  'chromatography']},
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
                 'properties': {'measurements': {},
                                'reasoning': {},
                                'batch_id': {'type': 'integer', 'minimum': 0},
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
                 'required': ['batch_id', 'decision_summary', 'observation_review'],
                 'additionalProperties': False}})

STUDIO = StudioTask(task_id=TASK.id, title=TASK.title,
    subtitle='Prepare an actual sample and independently verify the retained product.',
    task_prompt='Prepare a crystalline target product from the finite 2 g impure feed: chromatographic target purity >=0.985, target recovery >=0.60 of original target, residual preparation solvent mass fraction <=0.002, and total preparation solvent <=18 mL.', tools=TOOLS,
    difficulties=tuple({"id": level, "title": level} for level in TASK.metadata["difficulties"]),
    default_difficulty="L1")
