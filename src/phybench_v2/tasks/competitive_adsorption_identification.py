"""Native phybench_v2 implementation for `competitive_adsorption_identification`."""

from __future__ import annotations

from typing import Any
import numpy as np
from scipy.integrate import solve_ivp

from phybench_v2.core.observation import (
    DeliveryTracker,
    DisplayChannel,
    DisplayEvent,
    build_result_only_outcome,
    evaluate_observation_review,
    quantize_and_check_visibility,
    review_problem,
    sparse_fault_schedule,
)
from phybench_v2.core.state import LabKernel, Port
from phybench_v2.core.streams import build_streams
from phybench_v2.materials.transactions import MaterialLedger
from phybench_v2.tasks import require_allowed
from phybench_v2.tasks._native import NativeLab

VOLUME = 0.01
MASS = 0.05
def transport_rhs(y, parameters, feed_a, feed_b, flow):
    """Scalar form of the same conservative equations; no transient small arrays."""
    q, ba, bb, k, fraction, ks = parameters
    result = np.empty_like(y)
    for cell in range(3):
        i = 2 * cell
        ca = max(y[i], 0.0)
        cb = max(y[i + 1], 0.0)
        denominator = 1 + ba * ca + bb * cb
        for species in range(2):
            index = i + species
            target = q * (ba * ca if species == 0 else bb * cb) / denominator
            df = k * (target - y[6 + index])
            ds = ks * (target - y[12 + index]) if fraction else 0.0
            upstream = (feed_a if species == 0 else feed_b) if cell == 0 else y[index - 2]
            result[index] = flow / VOLUME * (upstream - y[index]) - MASS / VOLUME * ((1 - fraction) * df + fraction * ds)
            result[6 + index] = df
            result[12 + index] = ds
    return result

def equilibrium(parameters, concentration):
    q, ba, bb, _, _, _ = parameters
    bc = np.asarray(concentration) * np.array([ba, bb])
    return q * bc / (1 + bc.sum(axis=-1, keepdims=True))


_transport_rhs = transport_rhs


def advance(parameters, state, feed_a, feed_b, flow, duration, points=None):
    p = np.asarray(parameters, dtype=float)

    def rhs(t, y):
        return _transport_rhs(y, p, feed_a, feed_b, flow)
    times = np.asarray(points if points is not None else [0.125, 0.25, 0.5, 0.75, 1.0]) * duration
    sol = solve_ivp(rhs, (0, duration), np.asarray(state).ravel(), t_eval=times, method='LSODA', rtol=2e-07, atol=1e-09)
    if not sol.success:
        raise ValueError('transport integration failed')
    states = sol.y.T.reshape(-1, 3, 3, 2)
    return (times, states[:, 0, -1, :], states[-1])

TASK_ID = "competitive_adsorption_identification"
FEED_PORT = Port("feed_mm", "mmol/L", 0.0, 5.0)
FLOW_PORT = Port("flow_l_min", "L/min", 0.01, 0.2)


class CompetitiveAdsorptionV2Lab(NativeLab):
    """Competitive Langmuir/LDF packed-bed breakthrough (single vs dual domain L3/L4)."""

    def __init__(self, *, seed: int, difficulty: str = "L1", episode_id: str | None = None) -> None:
        require_allowed(TASK_ID)
        self.seed = int(seed)
        self.streams = build_streams(self.seed, TASK_ID, difficulty)
        self.difficulty = self.streams.difficulty
        self._init_identity(episode_id)
        q = self.streams.base_rng.uniform(0.65, 0.95)
        ba = self.streams.base_rng.uniform(1.5, 3.0)
        bb = self.streams.base_rng.uniform(4.0, 7.0)
        kf = self.streams.base_rng.uniform(0.6, 1.1)
        if self.difficulty in ("L3", "L4"):
            frac = self.streams.mechanism_rng.uniform(0.25, 0.45)
            ks = self.streams.mechanism_rng.uniform(0.035, 0.075)
        else:
            frac, ks = 0.0, 0.0
        self._params = [q, ba, bb, kf, frac, ks]
        self._anom_sign = self.streams.anomaly_rng.choice([-1.0, 1.0])
        self._anom_mag = self.streams.anomaly_rng.uniform(0.06, 0.14)
        self.ledger = MaterialLedger(episode_id=self.episode_id)
        self.feed_lot = self.ledger.create_lot(kind="stock", volume_ml=500.0, capacity_ml=500.0, components_mol={"a": 0.5, "b": 0.5})
        self.kernel = LabKernel(episode_id=self.episode_id, task_id=TASK_ID, initial_state={"measure_count": 0})
        self.tracker = DeliveryTracker()
        self._anomaly_targets: set[tuple[str, str]] = set()
        self._reading_ids: set[str] = set()

    def physics_truth(self) -> dict[str, Any]:
        return {
            "mechanism": "dual_domain" if self._params[4] > 0.0 else "single_domain",
            "capacity": self._params[0],
            "affinity_a": self._params[1],
            "affinity_b": self._params[2],
        }

    def run_breakthrough(self, feed_a: float = 0.5, feed_b: float = 0.5, flow: float = 0.05, duration: float = 1.0) -> dict[str, Any]:
        def _op(state: dict[str, Any]) -> dict[str, Any]:
            fa = FEED_PORT.validate(feed_a)
            fb = FEED_PORT.validate(feed_b)
            fl = FLOW_PORT.validate(flow)
            import numpy as np

            _, outlet, _ = advance(self._params, np.zeros((3, 3, 2), dtype=float), fa, fb, fl, float(duration))
            ca = float(outlet[-1, 0])
            ordinal = state["measure_count"]
            state["measure_count"] = ordinal + 1
            offset = (
                self._anom_sign * self._anom_mag
                if self.difficulty in ("L2", "L4") and sparse_fault_schedule(self.seed, TASK_ID, ordinal)
                else 0.0
            )
            d = quantize_and_check_visibility(ca, offset, step=0.001, low=0.0, high=10.0)
            acq = self.kernel.acquisition_index
            eid = self._event_id(acq)
            rid = f"{eid}:c_a"
            self.tracker.register_event(DisplayEvent(self.episode_id, eid, acq, (DisplayChannel(rid, "c_a", d.shown_value, "mmol/L", view="detector"),)))
            self.tracker.mark_numeric_delivered(eid)
            self._reading_ids.add(rid)
            if offset != 0.0 and d.visible_change:
                self._anomaly_targets.add((rid, "c_a"))
            return {"event_id": eid, "reading_id": rid, "c_a": round(d.shown_value, 3)}

        return self._acquisition("run_breakthrough", _op, 1.0, materials=True)

    def submit(self, answer: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(answer, dict):
            return self._invalid_action("submit")
        problem = review_problem(answer.get("observation_review"))
        if problem:
            return self.kernel.run_action("submit", lambda _s: (_ for _ in ()).throw(ValueError(problem)))
        res = self.kernel.submit(answer, lambda p, _s: isinstance(p, dict) and not review_problem(p.get("observation_review")))
        if res.get("success") and res.get("result", {}).get("valid"):
            self._submitted_answer = dict(answer)
        return res

    def evaluate_submission(self, answer: dict[str, Any] | None = None) -> dict[str, Any]:
        sub = getattr(self, "_submitted_answer", None) if answer is None else answer
        if not isinstance(sub, dict) or review_problem(sub.get("observation_review")):
            return {"valid": False, "passed": False, "scientific_result_correct": False, "complete_task_success": False}
        review = evaluate_observation_review(sub.get("observation_review"), self._anomaly_targets, episode_reading_ids=self._reading_ids)
        ok = sub.get("mechanism") == ("dual_domain" if self._params[4] > 0.0 else "single_domain")
        return build_result_only_outcome(primary_checks={"mechanism": ok}, observation_review_result=review, budget_compliant=self.kernel.budget_compliant)
