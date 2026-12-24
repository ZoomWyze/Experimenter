"""Bounded finite-difference reference optimizer; never a public tool."""

def fit_bounded(residual,initial,low,high):
    import numpy as np
    x=np.clip(np.array(initial,dtype=float),low,high); damping=1e-3
    for iteration in range(100):
        r=np.asarray(residual(x));cost=float(r@r)
        jac=np.column_stack([(np.asarray(residual(np.clip(x+np.eye(len(x))[k]*1e-5,low,high)))-r)/max(1e-12,np.clip(x[k]+1e-5,low[k],high[k])-x[k]) for k in range(len(x))])
        step=np.linalg.solve(jac.T@jac+damping*np.eye(len(x)), -jac.T@r)
        candidate=np.clip(x+step,low,high);rr=np.asarray(residual(candidate));new=float(rr@rr)
        if new<cost:
            x=candidate;damping=max(damping/3,1e-10)
            if np.linalg.norm(step)<1e-8:break
        else:damping=min(damping*10,1e12)
    return x,float(np.sum(np.asarray(residual(x))**2))
