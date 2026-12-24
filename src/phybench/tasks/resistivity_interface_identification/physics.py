"""3-D conservative finite-volume secondary-potential DC field solver.

No local-depth substitution: inclination changes the full conductance operator.
Analytic halfspace primaries remove electrode singularities. Numerical boundary
and mesh errors must pass independent refinement audits before admission.
"""
from functools import lru_cache
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import splu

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

@lru_cache(maxsize=2)
def grid(refine=False,extent=1.):return FieldGrid(refine,extent)

@lru_cache(maxsize=512)
def transfer(rho_upper,rho_lower,depth_m,dip_deg):return grid().transfer(rho_upper,rho_lower,depth_m,dip_deg)

def resistance(center_m,spacing_m,rho_upper,rho_lower,depth_m,dip_deg):
    pos=np.asarray([center_m-1.5*spacing_m,center_m-.5*spacing_m,center_m+.5*spacing_m,center_m+1.5*spacing_m])
    indices=[int(np.argmin(abs(ELECTRODES-x))) for x in pos]
    if any(abs(ELECTRODES[i]-x)>1e-8 for i,x in zip(indices,pos)):raise ValueError('electrodes must lie on the installed two-metre grid')
    a,m,n,b=indices;v=transfer(float(rho_upper),float(rho_lower),float(depth_m),float(dip_deg))
    return float(v[m,a]-v[m,b]-v[n,a]+v[n,b])

class ResistivityModel:
    def __init__(self,seed,difficulty):
        r=np.random.default_rng(np.random.SeedSequence([seed,85201]));upper=float(r.uniform(80,140))
        self.parameters=dict(rho_upper=upper,rho_lower=upper*float(r.uniform(.2,.4)),depth_m=float(r.uniform(3.2,5.4)),dip_deg=0.)
        if difficulty in ('L3', 'L4'):
            # Deep, weak-contrast contact: depth and contrast trade off, and the
            # lateral signal must be distinguished from rounded voltage offsets.
            self.parameters.update(rho_lower=upper*float(r.uniform(.60,.70)),
                                   depth_m=float(r.uniform(6.,6.7)),
                                   dip_deg=float(r.choice([-1,1])*r.uniform(9,14)))
        self.offset_mv=float(r.uniform(-.5,.5));self.anomaly_sign=float(r.choice([-1,1]))
    def response(self,center,spacing,current):return current*resistance(center,spacing,**self.parameters)+self.offset_mv
    def truth(self):return dict(self.parameters,model_class='sloping' if self.parameters['dip_deg'] else 'horizontal',offset_mv=self.offset_mv)
