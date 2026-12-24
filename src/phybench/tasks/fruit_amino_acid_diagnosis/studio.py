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
  'name': 'take_aliquot',
  'description': 'Transfer a measured independent liquid aliquot into a new labeled vial.',
  'parameters': {'type': 'object',
                 'properties': {'sample_id': {'type': 'integer', 'minimum': 0},
                                'volume_ml': {'type': 'number', 'minimum': 0.1, 'maximum': 1.0},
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
  'name': 'dilute_sample',
  'description': 'Add solvent to a liquid without changing analyte or pigment amounts.',
  'parameters': {'type': 'object',
                 'properties': {'sample_id': {'type': 'integer', 'minimum': 0},
                                'solvent_ml': {'type': 'number', 'minimum': 0.1, 'maximum': 20},
                                'decision_summary': {'type': 'string',
                                                     'minLength': 1,
                                                     'maxLength': 600,
                                                     'description': 'A concise public lab-notebook note: '
                                                                    'evidence used, immediate purpose, and '
                                                                    'expected information. Do not reveal '
                                                                    'private chain-of-thought.'}},
                 'required': ['sample_id', 'solvent_ml', 'decision_summary'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'start_validation',
  'description': 'Optionally label later operations as validation; this note does not restrict operations or '
                 'affect success.',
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
  'name': 'take_sample',
  'description': 'Transfer a weighed fruit aliquot, certified standard or solvent blank.',
  'parameters': {'type': 'object',
                 'properties': {'source': {'type': 'string',
                                           'enum': ['fruit', 'certified_standard', 'solvent_blank']},
                                'mass_g': {'type': 'number', 'minimum': 0.5, 'maximum': 1.5},
                                'decision_summary': {'type': 'string',
                                                     'minLength': 1,
                                                     'maxLength': 600,
                                                     'description': 'A concise public lab-notebook note: '
                                                                    'evidence used, immediate purpose, and '
                                                                    'expected information. Do not reveal '
                                                                    'private chain-of-thought.'}},
                 'required': ['source', 'decision_summary'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'extract_sample',
  'description': 'Extract one fruit aliquot by shaking or ultrasound and keep the residue.',
  'parameters': {'type': 'object',
                 'properties': {'sample_id': {'type': 'integer', 'minimum': 0},
                                'method': {'type': 'string', 'enum': ['shake', 'ultrasound']},
                                'decision_summary': {'type': 'string',
                                                     'minLength': 1,
                                                     'maxLength': 600,
                                                     'description': 'A concise public lab-notebook note: '
                                                                    'evidence used, immediate purpose, and '
                                                                    'expected information. Do not reveal '
                                                                    'private chain-of-thought.'}},
                 'required': ['sample_id', 'method', 'decision_summary'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'condition_column',
  'description': 'Condition one unused solid-phase cartridge.',
  'parameters': {'type': 'object',
                 'properties': {'ph': {'type': 'number', 'minimum': 2, 'maximum': 5},
                                'column_type': {'type': 'string',
                                                'enum': ['anion_exchange', 'high_capacity']},
                                'decision_summary': {'type': 'string',
                                                     'minLength': 1,
                                                     'maxLength': 600,
                                                     'description': 'A concise public lab-notebook note: '
                                                                    'evidence used, immediate purpose, and '
                                                                    'expected information. Do not reveal '
                                                                    'private chain-of-thought.'}},
                 'required': ['ph', 'column_type', 'decision_summary'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'load_column',
  'description': 'Load one extract onto a conditioned cartridge and collect its flow-through.',
  'parameters': {'type': 'object',
                 'properties': {'column_id': {'type': 'integer', 'minimum': 0},
                                'sample_id': {'type': 'integer', 'minimum': 0},
                                'decision_summary': {'type': 'string',
                                                     'minLength': 1,
                                                     'maxLength': 600,
                                                     'description': 'A concise public lab-notebook note: '
                                                                    'evidence used, immediate purpose, and '
                                                                    'expected information. Do not reveal '
                                                                    'private chain-of-thought.'}},
                 'required': ['column_id', 'sample_id', 'decision_summary'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'elute_column',
  'description': 'Elute one retained fraction and collect it in a new labeled vial.',
  'parameters': {'type': 'object',
                 'properties': {'column_id': {'type': 'integer', 'minimum': 0},
                                'strength': {'type': 'string', 'enum': ['strong', 'very_strong']},
                                'volume_ml': {'type': 'number', 'minimum': 1, 'maximum': 8},
                                'decision_summary': {'type': 'string',
                                                     'minLength': 1,
                                                     'maxLength': 600,
                                                     'description': 'A concise public lab-notebook note: '
                                                                    'evidence used, immediate purpose, and '
                                                                    'expected information. Do not reveal '
                                                                    'private chain-of-thought.'}},
                 'required': ['column_id', 'strength', 'decision_summary'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'transfer_standard',
  'description': 'Transfer one certified spike into a sample at its current preparation stage.',
  'parameters': {'type': 'object',
                 'properties': {'sample_id': {'type': 'integer', 'minimum': 0},
                                'standard_id': {'type': 'integer', 'minimum': 0},
                                'decision_summary': {'type': 'string',
                                                     'minLength': 1,
                                                     'maxLength': 600,
                                                     'description': 'A concise public lab-notebook note: '
                                                                    'evidence used, immediate purpose, and '
                                                                    'expected information. Do not reveal '
                                                                    'private chain-of-thought.'}},
                 'required': ['sample_id', 'standard_id', 'decision_summary'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'measure_peak',
  'description': 'Measure one separated amino-acid peak from a labeled sample.',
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
  'name': 'measure_color',
  'description': 'Measure residual fruit pigment in one sample at a selected wavelength.',
  'parameters': {'type': 'object',
                 'properties': {'sample_id': {'type': 'integer', 'minimum': 0},
                                'wavelength_nm': {'type': 'integer', 'enum': [450, 520, 650]},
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
  'description': 'Capture a view of the apparatus without changing it.',
  'parameters': {'type': 'object',
                 'properties': {'view': {'type': 'string',
                                         'enum': ['overview',
                                                  'extractor',
                                                  'column',
                                                  'sample_rack',
                                                  'analyzer']},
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
                 'properties': {'diagnosis': {'type': 'string',
                                              'enum': ['baseline',
                                                       'extraction_loss',
                                                       'unwanted_retention',
                                                       'matrix_suppression',
                                                       'other'],
                                              'description': 'Use the listed known-reference diagnosis when '
                                                             'it describes the original apparatus; otherwise '
                                                             'report other. No alternative mechanism is '
                                                             'specified. The complete original quantitative '
                                                             'relationship is required in every case, '
                                                             'together with the actual product or repair '
                                                             'goal and observation_review.'},
                                'recovered_umol': {'type': 'number'},
                                'final_sample_id': {'type': 'integer', 'minimum': 0},
                                'native_umol_per_g': {'type': 'number'},
                                'extraction_fraction': {'type': 'number'},
                                'retention_fraction': {'type': 'number'},
                                'matrix_response_coefficients': {'anyOf': [{'type': 'array',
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
                 'required': ['diagnosis',
                              'recovered_umol',
                              'final_sample_id',
                              'native_umol_per_g',
                              'extraction_fraction',
                              'retention_fraction',
                              'matrix_response_coefficients',
                              'decision_summary',
                              'observation_review'],
                 'additionalProperties': False}})

STUDIO = StudioTask(task_id=TASK.id, title=TASK.title,
    subtitle='Trace recovery through extraction, cleanup and assay',
    task_prompt='Diagnose the original fruit free-amino-acid preparation, quantify native content, stage losses and matrix response, and deliver a sample with adequate actual native recovery and response.', tools=TOOLS,
    difficulties=tuple({"id": level, "title": level} for level in TASK.metadata["difficulties"]),
    default_difficulty="L1")
