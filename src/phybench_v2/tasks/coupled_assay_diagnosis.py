"""Native phybench_v2 implementation for `coupled_assay_diagnosis`."""

from __future__ import annotations

from typing import Any
import numpy as np
from scipy.integrate import solve_ivp
from scipy.optimize import brentq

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

def progress(parameters,*,concentration=.6,reporter_dose=1.,preincubation=0.,target_dose=1.,mode='reaction',duration=120.,sample_times=None):
    vmax,tau,capacity=parameters[:3];inhibition=parameters[3] if len(parameters)>3 else 0.
    times=np.array([0.,.25,.5,1.])*duration if sample_times is None else np.asarray(sample_times,dtype=float)
    if len(times)<2 or times[0]!=0 or times[-1]!=duration or np.any(np.diff(times)<=0):
        raise ValueError('sample times must increase from zero to duration')
    active=1-.8*np.exp(-preincubation/tau)
    if mode=='challenge':
        def remaining(t):
            if not t:return concentration
            def elapsed(x):return (.05*np.log(concentration/x)+concentration-x+inhibition*(concentration**2-x*x)/2)/(capacity*reporter_dose)
            if elapsed(1e-14)<t:return 0.
            return brentq(lambda x:elapsed(x)-t,1e-14,concentration,xtol=1e-13)
        i=np.array([remaining(t) for t in times]);a=1-(1-active)*np.exp(-times/tau)
        return times,np.array([a,np.zeros(len(times)),i,concentration-i])
    def rhs(t,y):
        a,s,i,product=y;s=max(s,0);i=max(i,0)
        v=a*vmax*target_dose*s/(.2+s)
        w=capacity*reporter_dose*i/(.05+i+inhibition*i*i)
        return [(1-a)/tau,-v,v-w,w]
    result=solve_ivp(rhs,(0,duration),[active,concentration,0.,0.],t_eval=times,rtol=2e-8,atol=1e-10,method='LSODA')
    if not result.success:raise ValueError('reaction integration failed')
    return result.t,result.y

TASK_ID = "coupled_assay_diagnosis"
CONC_PORT = Port("concentration", "mmol/L", 0.05, 2.0)


class CoupledAssayV2Lab(NativeLab):
    """Coupled S -> I -> P enzyme assay diagnosis (reuses canonical ODE solver)."""

    def __init__(self, *, seed: int, difficulty: str = "L1", episode_id: str | None = None) -> None:
        require_allowed(TASK_ID)
        self.seed = int(seed)
        self.streams = build_streams(self.seed, TASK_ID, difficulty)
        self.difficulty = self.streams.difficulty
        self._init_identity(episode_id)
        vmax = self.streams.base_rng.uniform(0.01, 0.02)
        activation = str(self.streams.base_rng.choice(["rapid", "slow"]))
        tau = self.streams.base_rng.uniform(8.0, 14.0) if activation == "rapid" else self.streams.base_rng.uniform(40.0, 70.0)
        if self.difficulty in ("L3", "L4"):
            self._reporter_state = "substrate_inhibition"
            cap = self.streams.base_rng.uniform(0.018, 0.028)
            q = self.streams.mechanism_rng.uniform(1.5, 3.0)
        else:
            self._reporter_state = str(self.streams.base_rng.choice(["healthy", "reduced_capacity"]))
            cap = self.streams.base_rng.uniform(0.018, 0.028) if self._reporter_state == "healthy" else self.streams.base_rng.uniform(0.005, 0.009)
            q = 0.0
        self._params = [vmax, tau, cap, q]
        self._anom_sign = self.streams.anomaly_rng.choice([-1.0, 1.0])
        self._anom_mag = self.streams.anomaly_rng.uniform(0.04, 0.08)
        self.ledger = MaterialLedger(episode_id=self.episode_id)
        self.substrate = self.ledger.create_lot(kind="stock", volume_ml=100.0, capacity_ml=100.0, components_mol={"s": 0.1})
        self.kernel = LabKernel(episode_id=self.episode_id, task_id=TASK_ID, initial_state={"run_count": 0})
        self.tracker = DeliveryTracker()
        self._anomaly_targets: set[tuple[str, str]] = set()
        self._reading_ids: set[str] = set()

    def physics_truth(self) -> dict[str, Any]:
        return {"reporter_state": self._reporter_state, "parameters": list(self._params)}

    def run_assay(self, concentration: float = 0.6, mode: str = "reaction", duration: float = 120.0) -> dict[str, Any]:
        def _op(state: dict[str, Any]) -> dict[str, Any]:
            c = CONC_PORT.validate(concentration)
            import numpy as np

            _, y = progress(self._params, concentration=c, mode=str(mode), duration=float(duration))
            val = float(y[3, -1])
            ordinal = state["run_count"]
            state["run_count"] = ordinal + 1
            offset = (
                self._anom_sign * self._anom_mag
                if self.difficulty in ("L2", "L4") and sparse_fault_schedule(self.seed, TASK_ID, ordinal)
                else 0.0
            )
            d = quantize_and_check_visibility(val, offset, step=0.0001, low=0.0, high=5.0)
            acq = self.kernel.acquisition_index
            eid = self._event_id(acq)
            rid = f"{eid}:product"
            self.tracker.register_event(DisplayEvent(self.episode_id, eid, acq, (DisplayChannel(rid, "product", d.shown_value, "AU", view="plate_reader"),)))
            self.tracker.mark_numeric_delivered(eid)
            self._reading_ids.add(rid)
            if offset != 0.0 and d.visible_change:
                self._anomaly_targets.add((rid, "product"))
            return {"event_id": eid, "reading_id": rid, "product": round(d.shown_value, 4)}

        return self._acquisition("run_assay", _op, 1.0, materials=True)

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
        ok = sub.get("reporter_state") == self._reporter_state
        return build_result_only_outcome(primary_checks={"reporter_state": ok}, observation_review_result=review, budget_compliant=self.kernel.budget_compliant)
