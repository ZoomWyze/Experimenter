"""Synthetic evidence tests. No candidate execution or scientific task evaluation."""
import hashlib
import unittest
from dataclasses import asdict

from phybench_v2.core.state import LabKernel, canonical_digest
from tools.repository import run_v2_isolated_4x4 as run


def record(wrong=False):
    task = "circuit"
    kernel = LabKernel(task_id=task, episode_id="fixture")
    trace, records = [], []
    for i, (name, args) in enumerate(run.policy.plan(task)):
        if name == "set_rheostat":
            load = args[0]
        val = {"reading_id":str(i), "voltage_v":1.0, "rheostat_ohm":load}
        receipt = kernel.run_action(name, lambda _:val, is_acquisition=name!="set_rheostat")
        trace.append({"request":{"type":"call","name":name,"args":args,"kwargs":{}},"response":receipt})
        records.append({"action":[name,args],"result":val})
    for j, payload in enumerate([run.ANSWERS[task], run.submission(task,records,wrong),
                                 run.submission(task,records,not wrong)]):
        kernel.submit(payload, lambda p,s: "observation_review" in p)
        trace.append({"request":{"type":"call","name":"submit","args":[payload],"kwargs":{}},
                      "response":run.ACK if j==1 else run.DENIED})
    variant = run.VARIANTS[int(wrong)]
    return dict(task=task, level="L1", seed=7, variant=variant, host_targets=[],
                candidate_sha256=hashlib.sha256(run.candidate(task,variant).encode()).hexdigest(),
                frozen_sha256=canonical_digest(kernel._submitted),
                trace=trace, events=[asdict(event) for event in kernel.events],
                host_grade={"valid":True,"passed":False,"budget_compliant":True,
                            "checks":{"main":False,"observation_review":not wrong,"budget_compliant":True}},
                formal_task_eligible=False, event_chain_valid=kernel.verify_event_chain(),
                transport={"ok":True,"budget_compliant":True,"isolation_ready":True,"error":None,
                           "calls":len(trace),"rejected":2,"execution_mode":"v2-landlock-seccomp",
                           "result":[run.DENIED,run.ACK,run.DENIED]})


class EvidenceTests(unittest.TestCase):
    def test_only_explicit_submission_counts(self):
        for wrong in (False, True):
            row = record(wrong)
            run.verify_row(row)
            row["host_grade"] = None
            with self.assertRaises(ValueError):
                run.verify_row(row)

    def test_no_credit_for_unrelated_failure(self):
        row = record(True)
        row["host_grade"]["checks"]["observation_review"] = True
        with self.assertRaises(ValueError):
            run.verify_row(row)

    def test_frozen_answer_and_events(self):
        for key in ("frozen", "event", "receipt"):
            row = record()
            if key == "frozen":
                row["frozen_sha256"] = canonical_digest(row["trace"][-1]["request"]["args"][0])
            elif key == "event":
                row["events"][0]["payload"]["voltage_v"] = 2.
            else:
                row["trace"][-2]["response"] = {"success":True,"passed":False}
            with self.assertRaises(ValueError):
                run.verify_row(row)

    def test_public_programs_compile(self):
        for task in run.LABS:
            for variant in run.VARIANTS:
                compile(run.candidate(task,variant), "public_candidate", "exec")
