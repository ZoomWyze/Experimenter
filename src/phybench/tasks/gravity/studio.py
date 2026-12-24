"""Current public scientific goal and instrument schemas; private grading stays in evaluator."""
from phybench.core.observation_review import schema as observation_review_schema
from phybench.studio.contracts import StudioTask
from .spec import TASK

TOOLS = ({'type': 'function',
  'name': 'help',
  'description': 'Read apparatus operating instructions, submission fields.',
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
  'name': 'observe',
  'description': 'Capture an Isaac RGB image of the bench without changing it. The measurement view shows '
                 'the ruler, the apple and the stopwatch. capture_mode=sequence uses the shared 36-frame, '
                 '30-fps observation grid; single gives one final image. The apple mass is 150 g; release '
                 'height is adjustable from 0.55 to 2.25 m. The ruler has 2 cm divisions; both tracks use a '
                 '0.005 m interpolation grid. Read the ivory centre index, not the fruit top or stem. The '
                 'stopwatch starts at release, stops at landing, and displays seconds to 0.001 s. A sequence '
                 'contains 36 instants at 30 Hz, held at landing. measurement shows the whole ruler; '
                 'measurement_upper covers 0.95-2.25 m and measurement_lower covers 0-1.30 m. Only the '
                 'latest release can be replayed visually. Replaying a recorded release preserves its '
                 'readings. height_m is the apple-centre position above ruler zero, not distance travelled. '
                 'At landing it is zero. Elapsed time is measured from rest at each release. The field '
                 'controller resets to the same initial state at each release. Release IDs identify records '
                 'for replay, not mandatory submission evidence.',
  'parameters': {'type': 'object',
                 'properties': {'view': {'type': 'string',
                                         'enum': ['overview',
                                                  'measurement',
                                                  'measurement_upper',
                                                  'measurement_lower']},
                                'drop_id': {'anyOf': [{'type': 'string', 'minLength': 1},
                                                      {'type': 'integer', 'minimum': -1}],
                                            'description': 'Episode drop ID, or local replay index (-1 means '
                                                           'latest).'},
                                'frame_count': {'type': 'integer', 'enum': [36]},
                                'capture_mode': {'type': 'string',
                                                 'enum': ['single', 'sequence'],
                                                 'default': 'single'},
                                'fps': {'type': 'integer', 'enum': [30], 'default': 30},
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
  'name': 'set_drop_height',
  'description': 'Set the release height: the height of the apple centre above the ruler zero.',
  'parameters': {'type': 'object',
                 'properties': {'height_m': {'type': 'number', 'minimum': 0.55, 'maximum': 2.25},
                                'decision_summary': {'type': 'string',
                                                     'minLength': 1,
                                                     'maxLength': 600,
                                                     'description': 'A concise public lab-notebook note: '
                                                                    'evidence used, immediate purpose, and '
                                                                    'expected information. Do not reveal '
                                                                    'private chain-of-thought.'}},
                 'required': ['height_m', 'decision_summary'],
                 'additionalProperties': False}},
 {'type': 'function',
  'name': 'release_apple',
  'description': 'Release the apple from the set height. Returns no image; call observe to see the drop.',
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
  'name': 'submit',
  'description': 'Submit the final scientific result for the current experiment.',
  'parameters': {'type': 'object',
                 'properties': {'gravity_constant': {'type': 'boolean'},
                                'g_unit': {'type': 'string'},
                                'g_estimate_m_s2': {'type': 'number'},
                                'fit_coefficients': {'type': 'array',
                                                     'items': {'type': 'number'},
                                                     'minItems': 2,
                                                     'maxItems': 10},
                                'conclusion': {'description': 'Optional diagnostic only; does not affect '
                                                              'success.'},
                                'reasoning': {'description': 'Optional diagnostic only; does not affect '
                                                             'success.'},
                                'measurements': {'description': 'Optional diagnostic only; does not affect '
                                                                'success.'},
                                'reading_corrections': {'description': 'Optional diagnostic only; does not '
                                                                       'affect success.'},
                                'comparison_drop_ids': {'description': 'Optional diagnostic only; does not '
                                                                       'affect success.'},
                                'estimation_drop_ids': {'description': 'Optional diagnostic only; does not '
                                                                       'affect success.'},
                                'validation_drop_ids': {'description': 'Optional diagnostic only; does not '
                                                                       'affect success.'},
                                'fit_time_range_s': {'description': 'Optional diagnostic only; does not '
                                                                    'affect success.'},
                                'decision_summary': {'type': 'string',
                                                     'minLength': 1,
                                                     'maxLength': 600,
                                                     'description': 'A concise public lab-notebook note: '
                                                                    'evidence used, immediate purpose, and '
                                                                    'expected information. Do not reveal '
                                                                    'private chain-of-thought.'},
                                'observation_review': observation_review_schema('gravity')},
                 'required': ['gravity_constant', 'g_unit', 'decision_summary', 'observation_review'],
                 'additionalProperties': False}})

STUDIO = StudioTask(task_id=TASK.id, title=TASK.title,
    subtitle='Investigate gravitational acceleration using ruler and stopwatch observations',
    task_prompt="Use the apparatus to determine the quantitative relationship between elapsed time and the apple's downward motion in the simulated field. Determine whether a constant acceleration describes the motion over the stated experimental domain. Report the acceleration if it is constant; otherwise provide a quantitative acceleration model over that domain. Include your assessment of measurement reliability in the final report.", tools=TOOLS,
    difficulties=tuple({"id": level, "title": level} for level in TASK.metadata["difficulties"]),
    default_difficulty="L1")
