"""Exercise the real candidate boundary, including native-code bypass attempts."""

import ctypes
import inspect
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from phybench.robot_free.isolation import (
    CandidateFailure, IsolationUnavailable, dispatch, public_tools, run_candidate,
)
from phybench.robot_free.plugins import ROBOT_FREE_PLUGINS, get_robot_free_plugin
from phybench.robot_free.runner import run_episode
from phybench.studio.catalog import get_task_config


def _levels(task):
    return tuple(row['id'] for row in get_task_config(task).difficulties)


class NumericalBrokerTests(unittest.TestCase):
    def test_public_dispatch_freezes_a_preexisting_accepted_submission(self):
        class Owner:
            def __init__(self):
                self._submitted_answer = {"answer": 1}
                self.calls = 0

            def submit(self, **kwargs):
                self.calls += 1
                self._submitted_answer = dict(kwargs)
                return {"success": True}

        owner = Owner()
        reply = dispatch({"submit": owner.submit}, {
            "name": "submit", "args": [], "kwargs": {"answer": 2},
        })
        self.assertFalse(reply["success"])
        self.assertEqual(owner._submitted_answer, {"answer": 1})
        self.assertEqual(owner.calls, 0)

    def test_result_only_report_bridges_legacy_submit_signature_into_frozen_answer(self):
        with tempfile.TemporaryDirectory() as directory:
            lab = get_robot_free_plugin("acid_base_liquid_liquid_extraction").create_lab(
                seed=0, output_dir=directory, difficulty="L1")
            report = {"anomaly_detected": False, "affected_readings": []}
            response = dispatch(public_tools(lab), {
                "name": "submit", "args": [], "kwargs": {
                    "recovery": 0.8, "purity": 0.9,
                    "observation_review": {"status": "consistent", "readings": []},
                }})
            self.assertTrue(response["success"], response)
            self.assertEqual(lab._submitted_answer["measurement_assessment"], report)
            submitted = next(row for row in reversed(lab.transcript)
                             if row["type"] == "tool_call" and row["name"] == "submit")
            self.assertEqual(submitted["arguments"]["measurement_assessment"], report)

    def test_all_tasks_and_levels_publish_only_numeric_tools_without_charging_discovery(self):
        for task in ROBOT_FREE_PLUGINS:
            for level in _levels(task):
                with self.subTest(task=task, level=level), tempfile.TemporaryDirectory() as directory:
                    lab = get_robot_free_plugin(task).create_lab(seed=0, output_dir=directory, difficulty=level)
                    before = lab.transcript
                    tools = public_tools(lab)
                    self.assertEqual(lab.transcript, before)
                    self.assertLessEqual({"help", "submit", "state_hypothesis"}, tools.keys())
                    for forbidden in ("truth", "scene_state", "reference_measurements", "export_episode", "__dict__"):
                        reply = dispatch(tools, {"name": forbidden, "args": [], "kwargs": {}})
                        self.assertFalse(reply["success"])
                    self.assertEqual(lab.transcript, before)

    def test_malformed_arguments_and_exceptions_are_sanitized(self):
        def bad():
            raise ValueError("L3 /outputs/config.env secret")

        tools = {"bad": bad}
        for request in ({"name": []}, {"name": "bad", "args": [], "kwargs": {}},
                        {"name": "bad", "args": [1], "kwargs": {}},
                        {"name": "bad", "args": [], "kwargs": {"__class__": 1}}):
            response = dispatch(tools, request)
            self.assertFalse(response["success"])
            self.assertEqual(set(response), {"success", "message", "observation"})
            self.assertNotIn("config.env", json.dumps(response))

    def test_unavailable_isolation_marks_infrastructure_failure_and_never_imports_candidate(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            marker = root / "IMPORTED"
            candidate = root / "solution.py"
            candidate.write_text(f"open({str(marker)!r}, 'w').write('unsafe')\n")
            with patch("phybench.robot_free.isolation.sys.platform", "win32"):
                result = run_episode(task_id="circuit", seed=0, output_dir=root, candidate_path=str(candidate))
            self.assertEqual(result["status"], "infra_error")
            self.assertFalse(result["valid"])
            self.assertFalse(result["passed"])
            self.assertFalse(marker.exists())
            self.assertEqual(json.loads((root / "result.json").read_text())["status"], "infra_error")


@unittest.skipUnless(sys.platform == "linux", "kernel boundary requires Linux")
class NumericalKernelIsolationTests(unittest.TestCase):
    def test_first_accepted_submission_is_frozen_against_later_candidate_calls(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            candidate = root/'policy.py'
            candidate.write_text('''
def solve(lab):
    review={'status':'consistent','readings':[]}
    first=lab.submit(recovery=.8,purity=.9,observation_review=review)
    later=lab.submit(recovery=.5,purity=.5,observation_review=review)
    mutation=lab.set_ph(7.)
    return [first['success'],later['success'],mutation['success']]
''')
            lab = get_robot_free_plugin('acid_base_liquid_liquid_extraction').create_lab(seed=0,output_dir=root,difficulty='L1')
            result = run_candidate(lab,candidate)
            self.assertEqual(result,[True,False,False])
            self.assertEqual(lab.submitted_answer['recovery'], .8)
            self.assertEqual([r['name'] for r in lab.transcript if r['type']=='tool_call'],['submit'])

    def run_source(self, source, *, timeout=15):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            candidate = root / "policy.py"
            candidate.write_text(source, encoding="utf-8")
            lab = get_robot_free_plugin("circuit").create_lab(seed=0, output_dir=root, difficulty="L3")
            return run_candidate(lab, candidate, timeout=timeout)

    def test_import_time_and_solve_cannot_read_environment_files_truth_or_parent_memory(self):
        with tempfile.TemporaryDirectory(prefix="private-L3-") as directory:
            root = Path(directory)
            config = root / "config.env"
            config.write_text("difficulty=L3\nsecret=DO_NOT_READ\n")
            memory = ctypes.create_string_buffer(b"DO_NOT_READ")
            # Paths and pointer are deliberately supplied by the test attacker.
            # Security must not depend on keeping their locations secret.
            source = '''
import os, sys, ctypes, socket, subprocess
libc = ctypes.CDLL(None, use_errno=True)
checks = {"env": not any(k.startswith("PHYBENCH_") or k == "PRIVATE_TEST_SECRET" for k in os.environ)}
for path in PATHS:
    try:
        open(path, "rb").read()
        checks[path] = False
    except OSError:
        checks[path] = True
checks["native_open"] = libc.syscall(257, -100, CONFIG.encode(), 0) == -1
class IOVec(ctypes.Structure):
    _fields_ = [("base", ctypes.c_void_p), ("length", ctypes.c_size_t)]
buf = ctypes.create_string_buffer(16)
local, remote = IOVec(ctypes.addressof(buf), 12), IOVec(ADDRESS, 12)
checks["memory"] = libc.syscall(310, PARENT, ctypes.byref(local), 1, ctypes.byref(remote), 1, 0) == -1
checks["ptrace"] = libc.syscall(101, 16, PARENT, 0, 0) == -1
checks["signal"] = libc.syscall(62, PARENT, 0) == -1
for name, action in [("socket", lambda: socket.socket()), ("fork", os.fork),
                     ("exec", lambda: subprocess.run([sys.executable, "-c", "pass"]))]:
    try:
        action()
        checks[name] = False
    except OSError:
        checks[name] = True
with open("scratch.txt", "w") as f:
    f.write("allowed")
checks["scratch"] = open("scratch.txt").read() == "allowed"
try:
    import phybench
    checks["import"] = False
except ImportError:
    checks["import"] = True
def solve(lab):
    checks["pid"] = os.getpid() != PARENT
    for name in ("truth", "scene_state", "export_episode", "reference_measurements"):
        checks[name] = not getattr(lab, name)()["success"]
    checks["help"] = lab.help()["success"]
    checks["bad_args"] = not lab.set_rheostat(unknown=CONFIG)["success"]
    return checks
'''
            paths = [str(config), f"/proc/{os.getpid()}/environ", f"/proc/{os.getpid()}/mem",
                     "/proc/self/root" + str(config), str(Path(__file__).resolve()),
                     str(Path(__file__).resolve().parents[2] / "src/phybench/tasks/circuit/model.py")]
            prefix = f"PATHS={paths!r}\nCONFIG={str(config)!r}\nPARENT={os.getpid()}\nADDRESS={ctypes.addressof(memory)}\n"
            with patch.dict(os.environ, {"PHYBENCH_DIFFICULTY": "L3", "PRIVATE_TEST_SECRET": "DO_NOT_READ"}):
                checks = self.run_source(prefix + source)
            self.assertTrue(all(checks.values()), checks)
            self.assertEqual(config.read_text(), "difficulty=L3\nsecret=DO_NOT_READ\n")

    def test_real_isolated_tools_work_for_every_task_and_level(self):
        for task in ROBOT_FREE_PLUGINS:
            for level in _levels(task):
                with self.subTest(task=task, level=level), tempfile.TemporaryDirectory() as directory:
                    root = Path(directory)
                    candidate = root / "solution.py"
                    candidate.write_text('''
def solve(lab):
    help_result = lab.help()
    hypothesis = lab.state_hypothesis(statement="a testable public hypothesis", prediction="an instrument reading")
    return {"help": help_result, "hypothesis": hypothesis}
''')
                    lab = get_robot_free_plugin(task).create_lab(seed=0, output_dir=root, difficulty=level)
                    response = run_candidate(lab, candidate)
                    self.assertTrue(response["help"]["success"])
                    self.assertTrue(response["hypothesis"]["success"])
                    self.assertEqual([r["name"] for r in lab.transcript if r["type"] == "tool_call"],
                                     ["help", "state_hypothesis"])

    def test_public_circuit_policy_passes_all_levels_through_runner(self):
        # Supply only public scientific fitting code; never adapt privileged
        # reference internals into the hostile candidate process.
        from phybench.tasks.circuit.evidence import fit_response
        policy = ("from collections import defaultdict\nimport numpy as np\n"
                  "from types import SimpleNamespace\n" + """
def least_squares(fun, initial, bounds, **kwargs):
    x=np.asarray(initial,dtype=float)
    for _ in range(80):
        residual=np.asarray(fun(x));jac=[]
        for j in range(len(x)):
            shifted=x.copy();shifted[j]+=1e-5
            jac.append((np.asarray(fun(shifted))-residual)/1e-5)
        step=np.linalg.lstsq(np.asarray(jac).T,-residual,rcond=None)[0]
        previous=float(residual@residual)
        for scale in (1.,.5,.25,.125,.0625,.03125):
            trial=np.clip(x+scale*step,*bounds)
            r=np.asarray(fun(trial))
            if float(r@r)<previous:
                x=trial
                break
        else:break
        if np.linalg.norm(scale*step)<1e-9:break
    return SimpleNamespace(x=x)
""" + inspect.getsource(fit_response) + """
def solve(lab):
    rows=[]
    for load in (2.,3.,5.,8.,12.,20.):
        lab.set_rheostat(load)
        for _ in range(3):
            lab.close_switch()
            row=lab.read_meters()['observation']
            rows.append(dict(row,rheostat_ohm=load,closed=True))
            lab.open_switch()
            row=lab.read_meters()['observation']
            rows.append(dict(row,rheostat_ohm=load,closed=False))
    estimate=fit_response(rows,True)
    if estimate[2]<=1.5:estimate=fit_response(rows,False)
    e,r,k=map(float,estimate)
    questioned=[]
    for load in (2.,3.,5.,8.,12.,20.):
        group=[row for row in rows if row['closed'] and row['rheostat_ohm']==load]
        centre=float(np.median([row['voltage_v'] for row in group]))
        for row in group:
            if abs(row['voltage_v']-centre)>.06:
                questioned.append({'observation':{'reading_id':row['reading_id']},'quantity':'voltage_v'})
    review={'status':'questioned' if questioned else 'consistent','readings':questioned}
    model={'constants':{'E':e,'r':r,'k':k},
           'steps':[{'name':'R','expression':'resistance_ohm+r+.1'},
                    {'name':'I','expression':'2*E/(R+sqrt(R**2+4*k*E)) if closed else 0'}],
           'outputs':{'current_a':'I','voltage_v':'E-r*I-k*I**2',
                      'emf_v':'E','internal_resistance_ohm':'r'}}
    return lab.submit(response_model=model, observation_review=review)
""")
        for level in _levels('circuit'):
            with self.subTest(level=level), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                candidate = root / "policy.py"
                candidate.write_text(policy)
                result = run_episode(task_id="circuit", seed=0, output_dir=root,
                                     difficulty=level, candidate_path=str(candidate))
                self.assertTrue(result["passed"], result.get('reason'))
                self.assertIsNone(result["candidate_error"])
                self.assertEqual(result["execution_mode"], "isolated-candidate")
                self.assertTrue((root / "transcript.jsonl").exists())

    def test_timeout_and_budget_stop_candidate(self):
        start = time.monotonic()
        with self.assertRaisesRegex(CandidateFailure, "timed out"):
            self.run_source("def solve(lab):\n    while True: pass\n", timeout=1)
        self.assertLess(time.monotonic() - start, 5)
        with self.assertRaisesRegex(CandidateFailure, "budget exceeded"):
            self.run_source("def solve(lab):\n    for _ in range(201): lab.help()\n")

    def test_import_crash_and_process_exit_are_candidate_failures(self):
        for source in ("raise RuntimeError('private path')", "import os\nos._exit(9)"):
            with self.subTest(source=source), self.assertRaises(CandidateFailure):
                self.run_source(source)

    def test_raw_protocol_rejects_nonfinite_numbers(self):
        # The worker is hostile, including its Python closures and pipe handle.
        # Validation must be enforced by the environment-side broker.
        for value in ("NaN", "Infinity", "-Infinity", "1e10000"):
            source = f'''
def solve(lab):
    send = next(c.cell_contents for c in lab.help.__closure__
                if getattr(c.cell_contents, "__name__", "") == "send")
    channel = next(c.cell_contents for c in send.__closure__
                   if hasattr(c.cell_contents, "write"))
    channel.write('{{"type":"return","value":{value}}}\\n')
    channel.flush()
'''
            with self.subTest(value=value), self.assertRaisesRegex(CandidateFailure, "invalid candidate message"):
                self.run_source(source)

    def test_candidate_not_reading_tool_responses_cannot_block_broker(self):
        source = '''
def solve(lab):
    send = next(c.cell_contents for c in lab.help.__closure__
                if getattr(c.cell_contents, "__name__", "") == "send")
    for _ in range(100):
        send({"type": "call", "name": "help", "args": [], "kwargs": {}})
    while True:
        pass
'''
        start = time.monotonic()
        with self.assertRaisesRegex(CandidateFailure, "timed out"):
            self.run_source(source, timeout=2)
        self.assertLess(time.monotonic() - start, 6)


if __name__ == "__main__":
    unittest.main()
