"""Internal integration harness. A successful prototype is never a release decision."""
from __future__ import annotations

from phybench_v2.core.candidate_runner import run_isolated_candidate
from .buffer_prep import BufferPrepV2Lab
from .circuit import CircuitV2Lab
from .hysteresis_memory_identification import HysteresisV2Lab
from .rc_circuit_fault import RCCircuitFaultV2Lab


from .rc_diagnosis_v2 import RCDiagnosisV2Lab

ACTIONS = {
    RCDiagnosisV2Lab: ("help", "read_isolated_ohmmeter", "select_branch", "set_source", "reset_capacitor",
                      "wait_and_measure", "replace_component", "start_validation"),
    CircuitV2Lab: ("set_rheostat", "close_switch", "open_switch"),
    BufferPrepV2Lab: ("prepare_beaker", "add_titrant", "add_water", "measure_capacity", "settle"),
    RCCircuitFaultV2Lab: ("reset_capacitor", "wait_and_measure"),
    HysteresisV2Lab: ("ramp_field", "hold_field"),
}


def run_prototype(lab, candidate_source, *, timeout_s=15.0, audit_trace=None):
    """Expose only actions plus submit(payload). Keep evaluator output on the host."""
    if type(lab) not in ACTIONS or lab.kernel.tool_step:
        raise ValueError("requires a fresh native prototype")
    tools = {name: getattr(lab, name) for name in ACTIONS[type(lab)]}
    outcomes = []

    def submit(payload):
        if lab.kernel.submitted:
            return {"success": False}
        grade = lab.submit_and_grade(payload)
        if not grade["valid"]:
            return {"success": False}
        outcomes.append(grade)
        return {"success": True, "result": {"submitted": True}}

    def public_setup():
        if lab.kernel.submitted:
            return {"success": False}
        return {"success": True, "result": lab.public_setup()}

    if type(lab) is BufferPrepV2Lab:
        tools["public_setup"] = public_setup
    tools["submit"] = submit
    options = {"audit_trace": audit_trace} if audit_trace is not None else {}
    transport = run_isolated_candidate(candidate_source, tools=tools, timeout_s=timeout_s, **options)
    # Never interpret the worker's self-reported return as a submission or grade.
    return {"transport": transport, "host_grade": outcomes[0] if outcomes else None,
            "formal_task_eligible": False, "event_chain_valid": lab.kernel.verify_event_chain()}


def run_shared(session, candidate_source, *, timeout_s=15., audit_trace=None):
    """Run numeric P0 candidates in the existing Linux isolation boundary."""
    if session.kernel.tool_step or session.visual_only:
        raise ValueError("requires a fresh numeric session")
    transport = run_isolated_candidate(candidate_source, tools=session.candidate_tools(),
                                       timeout_s=timeout_s, audit_trace=audit_trace)
    return {"transport": transport, "host_grade": session.host_grade,
            "formal_task_eligible": False, "event_chain_valid": session.kernel.verify_event_chain()}
