"""Native phybench_v2 implementation for `resistivity_interface_identification`."""

from __future__ import annotations

from typing import Any
from functools import lru_cache
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import splu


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

ELECTRODES=np.arange(-18.,18.1,2.)

class FieldGrid:
    def __init__(self,refine=False,extent=1.):
        x=np.r_[-160.,-100.,-64.,-44.,-32.,-24.,ELECTRODES,24.,32.,44.,64.,100.,160.]
        y=np.r_[-160.,-100.,-64.,-40.,-26.,-18.,-12.,-8.,-5.,-3.,-1.5,0.,1.5,3.,5.,8.,12.,18.,26.,40.,64.,100.,160.]
        z=np.array([.4,1.2,2.2,3.4,4.8,6.4,8.4,11.,15.,22.,35.,60.,100.])
        if extent>1:
            x=np.r_[-320.,-230.,x,230.,320.];y=np.r_[-320.,-230.,y,230.,320.];z=np.r_[z,150.,230.,320.]
        if refine:
            x=np.sort(np.r_[x,(x[:-1]+x[1:])/2]);y=np.sort(np.r_[y,(y[:-1]+y[1:])/2]);z=np.sort(np.r_[z,(z[:-1]+z[1:])/2])
        self.axes=(x,y,z);self.shape=(len(x),len(y),len(z))
        self.xyz=np.stack([a.ravel() for a in np.meshgrid(x,y,z,indexing='ij')],axis=1)
        ids=np.arange(len(self.xyz)).reshape(self.shape);widths=[]
        for a,axis in enumerate(self.axes):
            edges=np.r_[axis[0]-(axis[1]-axis[0])/2,(axis[:-1]+axis[1:])/2,axis[-1]+(axis[-1]-axis[-2])/2]
            if a==2:edges[0]=0.
            widths.append(np.diff(edges))
        ii=[];jj=[];geometry=[]
        for a in range(3):
            lo=[slice(None)]*3;hi=lo.copy();lo[a]=slice(0,-1);hi[a]=slice(1,None)
            dims=list(self.shape);dims[a]-=1;g=np.ones(dims)
            for b in range(3):
                sh=[1]*3;sh[b]=dims[b]
                g*=(1/np.diff(self.axes[a]) if b==a else widths[b]).reshape(sh)
            ii.append(ids[tuple(lo)].ravel());jj.append(ids[tuple(hi)].ravel());geometry.append(g.ravel())
        self.i=np.concatenate(ii);self.j=np.concatenate(jj);self.geom=np.concatenate(geometry)
        boundary=np.zeros(self.shape)
        for a in range(3):
            for side in (0,-1):
                if a==2 and side==0:continue
                sl=[slice(None)]*3;sl[a]=side;other=[b for b in range(3) if b!=a]
                area=widths[other[0]][:,None]*widths[other[1]][None,:]
                boundary[tuple(sl)]+=area/(widths[a][side]/2)
        self.boundary=boundary.ravel()
        self.primary=np.stack([1/(2*np.pi*np.linalg.norm(self.xyz-[e,0,0],axis=1)) for e in ELECTRODES],axis=1)
        self.receiver=np.array([ids[np.argmin(abs(x-e)),np.argmin(abs(y)),0] for e in ELECTRODES])

    def transfer(self,rho_upper,rho_lower,depth_m,dip_deg):
        x,_,z=self.xyz.T
        depth=depth_m+np.tan(np.deg2rad(dip_deg))*12*np.tanh(x/12)
        f=(1+np.tanh((z-depth)/.8))/2
        sigma=(1-f)/rho_upper+f/rho_lower
        gi,gj=sigma[self.i],sigma[self.j];g=self.geom*2*gi*gj/(gi+gj)
        n=len(sigma);diag=np.bincount(np.r_[self.i,self.j],weights=np.r_[g,g],minlength=n)+self.boundary*sigma
        mat=coo_matrix((np.r_[diag,-g,-g],(np.r_[np.arange(n),self.i,self.j],np.r_[np.arange(n),self.j,self.i])),shape=(n,n)).tocsc()
        delta=g-self.geom/rho_upper;flux=delta[:,None]*rho_upper*(self.primary[self.i]-self.primary[self.j])
        rhs=np.zeros_like(self.primary);np.add.at(rhs,self.i,-flux);np.add.at(rhs,self.j,flux)
        secondary=splu(mat).solve(rhs);result=secondary[self.receiver]
        d=abs(ELECTRODES[:,None]-ELECTRODES[None,:]);np.fill_diagonal(d,np.inf)
        result+=rho_upper/(2*np.pi*d)
        self.last_reciprocity_error=float(np.max(abs(result-result.T)))
        # Private numerical diagnostic, never returned through model-facing tools.
        self.last_raw_transfer=result.copy()
        return (result+result.T)/2

def grid(refine=False,extent=1.):return FieldGrid(refine,extent)

def transfer(rho_upper,rho_lower,depth_m,dip_deg):return grid().transfer(rho_upper,rho_lower,depth_m,dip_deg)

def resistance(center_m,spacing_m,rho_upper,rho_lower,depth_m,dip_deg):
    pos=np.asarray([center_m-1.5*spacing_m,center_m-.5*spacing_m,center_m+.5*spacing_m,center_m+1.5*spacing_m])
    indices=[int(np.argmin(abs(ELECTRODES-x))) for x in pos]
    if any(abs(ELECTRODES[i]-x)>1e-8 for i,x in zip(indices,pos)):raise ValueError('electrodes must lie on the installed two-metre grid')
    a,m,n,b=indices;v=transfer(float(rho_upper),float(rho_lower),float(depth_m),float(dip_deg))
    return float(v[m,a]-v[m,b]-v[n,a]+v[n,b])

TASK_ID = "resistivity_interface_identification"
CENTER_PORT = Port("center_m", "m", -12.0, 12.0)
SPACING_PORT = Port("spacing_m", "m", 2.0, 10.0)
CURR_PORT = Port("current_ma", "mA", -20.0, 20.0)


class ResistivityInterfaceV2Lab(NativeLab):
    """3-D finite-volume DC resistivity interface identification (horizontal vs dipping contact)."""

    def __init__(self, *, seed: int, difficulty: str = "L1", episode_id: str | None = None) -> None:
        require_allowed(TASK_ID)
        self.seed = int(seed)
        self.streams = build_streams(self.seed, TASK_ID, difficulty)
        self.difficulty = self.streams.difficulty
        self._init_identity(episode_id)
        upper = self.streams.base_rng.uniform(80.0, 140.0)
        if self.difficulty in ("L3", "L4"):
            lower = upper * self.streams.mechanism_rng.uniform(0.60, 0.70)
            depth = self.streams.mechanism_rng.uniform(6.0, 6.7)
            dip = self.streams.mechanism_rng.choice([-1.0, 1.0]) * self.streams.mechanism_rng.uniform(9.0, 14.0)
        else:
            lower = upper * self.streams.base_rng.uniform(0.20, 0.40)
            depth = self.streams.base_rng.uniform(3.2, 5.4)
            dip = 0.0
        self._params = {
            "rho_upper": upper,
            "rho_lower": lower,
            "depth_m": depth,
            "dip_deg": dip,
        }
        self._offset_mv = self.streams.base_rng.uniform(-0.5, 0.5)
        self._anomaly_sign = self.streams.anomaly_rng.choice([-1.0, 1.0])
        self._anomaly_mag = self.streams.anomaly_rng.uniform(3.0, 6.0)
        self.kernel = LabKernel(
            episode_id=self.episode_id,
            task_id=TASK_ID,
            initial_state={"measure_count": 0},
        )
        self.tracker = DeliveryTracker()
        self._anomaly_targets: set[tuple[str, str]] = set()
        self._reading_ids: set[str] = set()

    def physics_truth(self) -> dict[str, Any]:
        return {
            **self._params,
            "model_class": "sloping" if self._params["dip_deg"] != 0.0 else "horizontal",
            "offset_mv": self._offset_mv,
        }

    def measure(self, center_m: float, spacing_m: float, current_ma: float) -> dict[str, Any]:
        def _op(state: dict[str, Any]) -> dict[str, Any]:
            c = CENTER_PORT.validate(center_m)
            s = SPACING_PORT.validate(spacing_m)
            i = CURR_PORT.validate(current_ma)
            # Reuse the canonical 3-D conservative finite-volume transfer operator.

            r_val = resistance(c, s, **self._params)
            v_true = i * r_val + self._offset_mv
            ordinal = state["measure_count"]
            state["measure_count"] = ordinal + 1
            offset = (
                self._anomaly_sign * self._anomaly_mag
                if self.difficulty in ("L2", "L4") and sparse_fault_schedule(self.seed, TASK_ID, ordinal)
                else 0.0
            )
            dv = quantize_and_check_visibility(v_true, offset, step=0.01, low=-5000.0, high=5000.0)
            acq = self.kernel.acquisition_index
            eid = self._event_id(acq)
            rid = f"{eid}:voltage_mv"
            self.tracker.register_event(
                DisplayEvent(
                    episode_id=self.episode_id,
                    event_id=eid,
                    acquisition_index=acq,
                    channels=(DisplayChannel(rid, "voltage_mv", dv.shown_value, "mV", view="voltmeter"),),
                )
            )
            self.tracker.mark_numeric_delivered(eid)
            self._reading_ids.add(rid)
            if offset != 0.0 and dv.visible_change:
                self._anomaly_targets.add((rid, "voltage_mv"))
            return {
                "event_id": eid,
                "reading_id": rid,
                "center_m": c,
                "spacing_m": s,
                "current_ma": i,
                "voltage_mv": round(dv.shown_value, 2),
            }

        return self._acquisition("measure", _op, 1.0)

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
        review = evaluate_observation_review(
            sub.get("observation_review"),
            self._anomaly_targets,
            episode_reading_ids=self._reading_ids,
        )
        ok = sub.get("model_class") == ("sloping" if self._params["dip_deg"] != 0.0 else "horizontal")
        return build_result_only_outcome(
            primary_checks={"model_class": bool(ok)},
            observation_review_result=review,
            budget_compliant=self.kernel.budget_compliant,
        )
