"""Native phybench_v2 implementation for `reactor_mixing_diagnosis`."""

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
from phybench_v2.tasks import require_allowed
from phybench_v2.tasks._native import NativeLab

VOLUMES=np.array([.4,.4,.2]);NOMINAL=np.array([1.,.5,.2,0.]);MODULES=('reagent','mixer','circulation')

def advance(parameters,state,*,flow=.4,feed=.6,speed=1.,duration=4.,sample_times=None):
    k,exchange,pocket=parameters[:3];alpha=parameters[3] if len(parameters)>3 else 0.
    times=np.array([0.,duration/2,duration]) if sample_times is None else np.asarray(sample_times,dtype=float)
    if not duration:
        states=np.repeat(np.asarray(state)[None,:,:],len(times),axis=0)
        return times,states,(states[:,0,:]+states[:,1,:])/2
    def rhs(t,y):
        c=y.reshape(3,4);dc=np.zeros((3,4))
        dc[0]+=flow/2*(np.array([2*feed,0,0,0])-c[0]);dc[1]+=flow/2*(np.array([0,2*feed,0,0])-c[1])
        flux=exchange*speed*(c[1]-c[0]);dc[0]+=flux;dc[1]-=flux
        total=max(0,float(c[1].sum()+c[2].sum()));effective=pocket/(1+alpha*total)
        flux=effective*(c[2]-c[1]);dc[1]+=flux;dc[2]-=flux
        reaction=k*np.maximum(c[:,0],0)*np.maximum(c[:,1],0)*VOLUMES
        dc[:,0]-=reaction;dc[:,1]-=reaction;dc[:,2]+=reaction
        return (dc/VOLUMES[:,None]).ravel()
    sol=solve_ivp(rhs,(0,duration),np.asarray(state).ravel(),t_eval=times,rtol=2e-8,atol=1e-10,method='LSODA')
    if not sol.success:raise ValueError('reactor integration failed')
    states=sol.y.T.reshape(len(times),3,4)
    return sol.t,states,(states[:,0,:]+states[:,1,:])/2

TASK_ID = "reactor_mixing_diagnosis"
FLOW_PORT = Port("flow", "L/min", 0.05, 1.5)
FEED_PORT = Port("feed", "mol/L", 0.0, 2.0)


class ReactorMixingV2Lab(NativeLab):
    """Three-cell conservative reactor mixing diagnosis (reuses canonical ODE solver)."""

    def __init__(self, *, seed: int, difficulty: str = "L1", episode_id: str | None = None) -> None:
        require_allowed(TASK_ID)
        self.seed = int(seed)
        self.streams = build_streams(self.seed, TASK_ID, difficulty)
        self.difficulty = self.streams.difficulty
        self._init_identity(episode_id)
        k = self.streams.base_rng.uniform(0.8, 1.2)
        m = self.streams.base_rng.uniform(0.4, 0.6)
        h = self.streams.base_rng.uniform(0.16, 0.24)
        base_fault = str(self.streams.base_rng.choice(["none", "reagent", "mixer", "circulation"]))
        if self.difficulty in ("L3", "L4"):
            self._fault = "concentration_dependent_circulation"
            alpha = self.streams.mechanism_rng.uniform(0.8, 1.8)
        else:
            self._fault = base_fault
            alpha = 0.0
            if base_fault == "reagent":
                k *= 0.45
            elif base_fault == "mixer":
                m *= 0.35
            elif base_fault == "circulation":
                h *= 0.35
        self._params = [k, m, h, alpha]
        self._anom_sign = self.streams.anomaly_rng.choice([-1.0, 1.0])
        self._anom_mag = self.streams.anomaly_rng.uniform(0.05, 0.12)
        self.kernel = LabKernel(
            episode_id=self.episode_id,
            task_id=TASK_ID,
            initial_state={"state": [[0.0] * 4 for _ in range(3)], "measure_count": 0},
        )
        self.tracker = DeliveryTracker()
        self._anomaly_targets: set[tuple[str, str]] = set()
        self._reading_ids: set[str] = set()

    def physics_truth(self) -> dict[str, Any]:
        return {"fault": self._fault, "parameters": list(self._params)}

    def run_stage(self, flow: float = 0.4, feed: float = 0.6, duration: float = 4.0) -> dict[str, Any]:
        def _op(state: dict[str, Any]) -> dict[str, Any]:
            fl = FLOW_PORT.validate(flow)
            fd = FEED_PORT.validate(feed)
            import numpy as np

            _, states, obs = advance(self._params, np.array(state["state"], dtype=float), flow=fl, feed=fd, duration=float(duration))
            state["state"] = states[-1].tolist()
            val = float(obs[-1, 0])
            ordinal = state["measure_count"]
            state["measure_count"] = ordinal + 1
            offset = (
                self._anom_sign * self._anom_mag
                if self.difficulty in ("L2", "L4") and sparse_fault_schedule(self.seed, TASK_ID, ordinal)
                else 0.0
            )
            d = quantize_and_check_visibility(val, offset, step=0.0001, low=0.0, high=5.0)
            acq = self.kernel.acquisition_index
            eid = self._event_id(acq)
            rid = f"{eid}:conc_a"
            self.tracker.register_event(DisplayEvent(self.episode_id, eid, acq, (DisplayChannel(rid, "conc_a", d.shown_value, "mol/L", view="analyzer"),)))
            self.tracker.mark_numeric_delivered(eid)
            self._reading_ids.add(rid)
            if offset != 0.0 and d.visible_change:
                self._anomaly_targets.add((rid, "conc_a"))
            return {"event_id": eid, "reading_id": rid, "conc_a": round(d.shown_value, 4)}

        return self._acquisition("run_stage", _op, float(duration))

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
        ok = sub.get("fault") == self._fault
        return build_result_only_outcome(primary_checks={"fault": ok}, observation_review_result=review, budget_compliant=self.kernel.budget_compliant)
