"""Dev2 auxiliary network and shared budget boundaries."""
import unittest
from phybench_v2.core.state import MAX_TOOL_REQUESTS
from phybench_v2.labs import open_task_lab
from phybench_v2.labs.shared_scene import SHARED_LAB_SCENES
from phybench_v2.labs.wiring import WIRE_STATIONS, sockets
from phybench_v2.registry import lab_id_for_task, load_formal_50_ids


class PatchTests(unittest.TestCase):
    def test_budget(self):
        self.assertEqual(MAX_TOOL_REQUESTS, 200)
        for visual in (False, True):
            with open_task_lab("circuit", visual_only=visual) as lab:
                self.assertEqual(lab.kernel.max_requests, MAX_TOOL_REQUESTS)
                for _ in range(199):
                    self.assertFalse(lab.dispatch("bad")["success"])
                result = lab.dispatch("submit", kwargs=dict(
                    emf_v=1.5, internal_resistance_ohm=1., polarization_ohm_per_a=0.,
                    observation_review=dict(status="consistent", readings=[])))
                self.assertTrue(result["success"] and lab.kernel.submitted)
                self.assertEqual(lab.kernel.tool_step, 200)
                self.assertFalse(lab.dispatch("lab_wire_status")["success"])
                self.assertTrue(lab.kernel.verify_event_chain())
            with open_task_lab("circuit", visual_only=visual) as lab:
                for _ in range(200):
                    self.assertFalse(lab.dispatch("lab_wire_connect")["success"])
                self.assertFalse(lab.dispatch("lab_wire_status")["success"])
                self.assertFalse(lab.kernel.budget_compliant)
                self.assertEqual(lab.kernel.tool_step, 201)

    def test_all_stations(self):
        count = 0
        for key, layout in SHARED_LAB_SCENES.items():
            task = next(t for t in load_formal_50_ids() if lab_id_for_task(t) == key)
            with open_task_lab(task) as lab:
                def run(name, ok=True, **kw):
                    digest = lab.kernel.state_digest()
                    response = lab.dispatch("lab_wire_" + name, kwargs=kw)
                    self.assertEqual(response["success"], ok, (key, name, response))
                    if not ok:
                        self.assertEqual(lab.kernel.state_digest(), digest)
                    return response
                names = [s.instrument_id for s in layout.stations
                         if s.instrument_id in WIRE_STATIONS[key]]
                self.assertEqual(set(sockets(key)),
                                 {n + suffix for n in names for suffix in (".+", ".-")})
                excluded = next((s.instrument_id for s in layout.stations
                                 if s.instrument_id not in WIRE_STATIONS[key]), None)
                if excluded is not None:
                    run("connect", False, a=excluded + ".+", b=names[0] + ".-")
                a = names[0]
                run("connect", False, a=a+".+", b="elsewhere.-")
                for b in names[1:]:
                    count += 1
                    run("connect", a=a+".+", b=b+".-")
                    run("connect", False, b=a+".+", a=b+".-")
                    run("connect", a=a+".-", b=b+".+")
                    data = run("drive", station=a, volts=.02)
                    self.assertLess(data["panel_v"][b], 0.)
                    run("disconnect", False, a=a+".-", b=b+".+")
                    run("drive", station=a, volts=0)
                    run("disconnect", b=a+".-", a=b+".+")
                    run("disconnect", b=a+".+", a=b+".-")
                count += 1
                self.assertEqual(run("status")["leads"], [])
                self.assertTrue(lab.kernel.verify_event_chain())
        self.assertEqual(count, sum(len(stations) for stations in WIRE_STATIONS.values()))

    def test_short_and_interlock(self):
        with open_task_lab("circuit") as lab:
            edge = dict(a="dc_supply.+", b="dc_supply.-")
            self.assertTrue(lab.dispatch("lab_wire_connect", kwargs=edge)["success"])
            before = lab.kernel.state_digest()
            r = lab.dispatch("lab_wire_drive", kwargs=dict(station="dc_supply", volts=5.))
            self.assertFalse(r["success"])
            self.assertEqual(lab.kernel.state_digest(), before)
            self.assertTrue(lab.dispatch("lab_dc_close_switch")["success"])
            self.assertFalse(lab.dispatch("lab_wire_disconnect", kwargs=edge)["success"])
            self.assertTrue(lab.dispatch("lab_dc_open_switch")["success"])
            self.assertTrue(lab.dispatch("lab_wire_disconnect", kwargs=edge)["success"])
