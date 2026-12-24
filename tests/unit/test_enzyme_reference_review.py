"""The developer review identifies only discrepant displayed midpoint readings."""
from types import SimpleNamespace
from unittest.mock import patch

from phybench.tasks.enzyme_inhibition_identification.reference_review import supplement


def test_review_uses_displayed_midpoint_and_fitted_response():
    rows = [
        {'reading_id': 'elapsed', 'instrument': 'elapsed_s', 'point': 1, 'value': 60.0},
        {'reading_id': 'good', 'instrument': 'absorbance', 'point': 0, 'value': 0.4},
        {'reading_id': 'bad', 'instrument': 'absorbance', 'point': 1, 'value': 0.42},
        {'reading_id': 'repeat', 'instrument': 'absorbance', 'point': 1, 'value': 0.4},
    ]
    events = [dict(kind='kinetic', substrate=1.0, inhibitor=0.2, duration=120.0,
                   reading_ids=[row['reading_id'] for row in rows])]
    lab = SimpleNamespace(task_id='enzyme_inhibition_identification', _displayed=rows, events=events)
    model = SimpleNamespace(run=lambda variables: {'absorbance': 0.4})
    selected = []
    with patch('phybench.core.discovery_result.validate', return_value=model):
        supplement(lab, {'response_model': {}}, lambda observation, quantity: selected.append((observation, quantity)))
    assert selected == [({'reading_id': 'bad'}, 'absorbance')]


def test_review_without_fitted_response_is_a_noop():
    selected = []
    supplement(SimpleNamespace(), {}, lambda *item: selected.append(item))
    assert selected == []
