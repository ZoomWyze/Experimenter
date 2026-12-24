"""Native phybench_v2 implementation for `isotope_flux_identification`."""

from __future__ import annotations

from typing import Any
import numpy as np
from functools import lru_cache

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
from phybench_v2.core.state import LabKernel
from phybench_v2.core.streams import build_streams
from phybench_v2.materials.transactions import MaterialLedger
from phybench_v2.tasks import require_allowed
from phybench_v2.tasks._native import NativeLab

_CHANNELS = {'GAP_full': ('GAP', (0, 1, 2)), 'GAP_C23': ('GAP', (1, 2)), 'GAP_C1': ('GAP', (0,)), 'R5P_full': ('R5P', (0, 1, 2, 3, 4)), 'F6P_full': ('F6P', tuple(range(6)))}

def marginal(a, positions):
    positions = tuple(positions)
    s = a.sum(axis=tuple((i for i in range(a.ndim) if i not in positions)))
    natural = sorted(positions)
    return s.transpose(tuple((natural.index(i) for i in positions)))

def input_distribution(pattern):
    p = np.array(1.0)
    for bit in pattern:
        q = 0.99 if bit == '1' else 0.0107
        p = np.multiply.outer(p, [1 - q, q])
    return p

def solve_pools(pattern, f, r, dilution=0.0, tolerance=2e-12):
    if pattern not in TRACERS or not 0 < f < 1 or (not 0 <= r <= 5) or (not 0 <= dilution < 0.7):
        raise ValueError('unsupported tracer or flux domain')
    feed = (1 - dilution) * input_distribution(pattern) + dilution * input_distribution('000000')
    g = feed.copy()
    h = feed.copy()
    q = (marginal(feed, (2, 1, 0)) + marginal(feed, (3, 4, 5))) / 2
    ald = 1 - f / 3
    for iteration in range(4000):
        x12 = marginal(g, (1, 2))
        r1 = marginal(g, (1,))
        e4 = marginal(g, (2, 3, 4, 5))
        tal = np.multiply.outer(np.multiply.outer(x12, r1), q)
        tkt = np.multiply.outer(x12, e4)
        nh = ((1 - f + r) * g + f / 3 * (tal + tkt)) / (r + ald)
        ng = (feed + r * h) / (1 + r)
        nq = ald / 2 * (marginal(h, (2, 1, 0)) + marginal(h, (3, 4, 5))) + f / 3 * marginal(g, (3, 4, 5))
        residual = max(float(np.max(abs(ng - g))), float(np.max(abs(nh - h))), float(np.max(abs(nq - q))))
        g, h, q = (ng, nh, nq)
        if residual < tolerance:
            break
    else:
        raise RuntimeError('isotope balance failed to converge')
    pools = {'G6P': g, 'F6P': h, 'GAP': q, 'R5P': marginal(g, (1, 2, 3, 4, 5))}
    if any((abs(float(a.sum()) - 1) > 1e-08 or float(a.min()) < -1e-12 for a in pools.values())):
        raise RuntimeError('isotopomer conservation failed')
    return (pools, {'iterations': iteration + 1, 'residual': residual})

def mass_distribution(pool, positions):
    a = marginal(pool, positions)
    result = np.zeros(len(positions) + 1)
    for index in np.ndindex(a.shape):
        result[sum(index)] += a[index]
    return result

def _prediction_pools(pattern, f, r, dilution):
    return solve_pools(pattern, f, r, dilution)[0]

def predict(pattern, channel, f, r, dilution=0.0, inactive_pentose=0.0):
    if not 0 <= inactive_pentose < 0.7:
        raise ValueError('inactive pentose fraction outside model domain')
    pools = _prediction_pools(pattern, f, r, dilution)
    name, positions = _CHANNELS[channel]
    pool = pools[name]
    if name == 'R5P':
        pool = (1 - inactive_pentose) * pool + inactive_pentose * marginal(input_distribution('000000'), (1, 2, 3, 4, 5))
    return mass_distribution(pool, positions)

TASK_ID = "isotope_flux_identification"
TRACERS = ("100000", "010000", "110000", "000001", "000111", "111111")
CHANNELS = ("GAP_full", "GAP_C23", "GAP_C1", "R5P_full", "F6P_full")


class IsotopeFluxV2Lab(NativeLab):
    """13C metabolic flux identification (reuses canonical isotopomer balance solver)."""

    def __init__(self, *, seed: int, difficulty: str = "L1", episode_id: str | None = None) -> None:
        require_allowed(TASK_ID)
        self.seed = int(seed)
        self.streams = build_streams(self.seed, TASK_ID, difficulty)
        self.difficulty = self.streams.difficulty
        self._init_identity(episode_id)
        self._f = self.streams.base_rng.uniform(0.2, 0.65)
        self._r = self.streams.mechanism_rng.uniform(0.8, 2.2) if self.difficulty in ("L3", "L4") else 0.0
        self._dilution = self.streams.base_rng.uniform(0.03, 0.15)
        self._inactive = self.streams.base_rng.uniform(0.05, 0.20)
        self._anom_sign = self.streams.anomaly_rng.choice([-1.0, 1.0])
        self._anom_mag = self.streams.anomaly_rng.uniform(400.0, 800.0)
        self.ledger = MaterialLedger(episode_id=self.episode_id)
        self.feed = self.ledger.create_lot(kind="stock", volume_ml=60.0, capacity_ml=100.0, components_mol={"tracer": 0.01})
        self.kernel = LabKernel(episode_id=self.episode_id, task_id=TASK_ID, initial_state={"inject_count": 0})
        self.tracker = DeliveryTracker()
        self._anomaly_targets: set[tuple[str, str]] = set()
        self._reading_ids: set[str] = set()

    def physics_truth(self) -> dict[str, Any]:
        return {"f": self._f, "r": self._r, "dilution": self._dilution, "inactive_pentose": self._inactive}

    def inject(self, tracer: str = "100000", channel: str = "GAP_full") -> dict[str, Any]:
        def _op(state: dict[str, Any]) -> dict[str, Any]:
            if tracer not in TRACERS:
                raise ValueError(f"tracer must be one of {TRACERS}")
            if channel not in CHANNELS:
                raise ValueError(f"channel must be one of {CHANNELS}")

            mid = predict(tracer, channel, self._f, self._r, self._dilution, self._inactive)
            raw = float(mid[1] if len(mid) > 1 else mid[0]) * 10000.0
            ordinal = state["inject_count"]
            state["inject_count"] = ordinal + 1
            offset = (
                self._anom_sign * self._anom_mag
                if self.difficulty in ("L2", "L4") and sparse_fault_schedule(self.seed, TASK_ID, ordinal)
                else 0.0
            )
            d = quantize_and_check_visibility(raw, offset, step=1.0, low=0.0, high=15000.0)
            acq = self.kernel.acquisition_index
            eid = self._event_id(acq)
            rid = f"{eid}:m_plus_1"
            self.tracker.register_event(DisplayEvent(self.episode_id, eid, acq, (DisplayChannel(rid, "m_plus_1", d.shown_value, "ppm", view="ms"),)))
            self.tracker.mark_numeric_delivered(eid)
            self._reading_ids.add(rid)
            if offset != 0.0 and d.visible_change:
                self._anomaly_targets.add((rid, "m_plus_1"))
            return {"event_id": eid, "reading_id": rid, "m_plus_1": round(d.shown_value, 0)}

        return self._acquisition("inject", _op, 1.0, materials=True)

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
        ok = isinstance(sub.get("f"), (int, float)) and abs(float(sub["f"]) - self._f) <= 0.05
        return build_result_only_outcome(primary_checks={"f": ok}, observation_review_result=review, budget_compliant=self.kernel.budget_compliant)
