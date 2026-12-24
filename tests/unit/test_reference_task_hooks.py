"""Reference-only tools are supplied by their task when available."""
from types import SimpleNamespace

from phybench.robot_free.current_reference import ReferenceSession


def test_task_reference_calculation_takes_precedence():
    lab = SimpleNamespace(_reference_calculate_response=lambda **kwargs: ('task', kwargs),
                          calculate_response=lambda **kwargs: ('public', kwargs))
    assert ReferenceSession(lab).calculate_response(value=3) == ('task', {'value': 3})


def test_other_tasks_keep_their_existing_calculation():
    lab = SimpleNamespace(calculate_response=lambda **kwargs: ('public', kwargs))
    assert ReferenceSession(lab).calculate_response(value=3) == ('public', {'value': 3})


def test_reference_encoders_work_after_task_discovery_module_is_removed():
    from phybench.robot_free.reference_estimation import estimated

    reactor = estimated('reactor_mixing_diagnosis', {
        'pocket_resistance_coefficients': [1.0, 0.0],
        'reaction_rate': 0.5, 'mixing_l_min': 1.0, 'fault': 'none',
    }, SimpleNamespace())
    assert {'unreacted_mol_l', 'tracer_mol_l'} <= set(reactor['outputs'])

    lab = SimpleNamespace(reference_readings=lambda: [{'instrument': 'thickness_mm', 'value': 2.0}])
    cantilever = estimated('cantilever_elasticity_identification', {
        'young_modulus_gpa': 100.0, 'clamp_stiffness_nm_per_rad': 10.0,
    }, lab)
    assert cantilever['constants']['thickness'] == 2.0
