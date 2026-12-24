"""Static relaxed leads: smooth terminal bends, hanging tails and tabletop slack.

Authored resting geometry, not a dynamics solver. Positions are bench-local m.
"""
import numpy as np

WIRE_RADIUS = .0017
TABLE_Z = .04 + WIRE_RADIUS + .0001
NODES = {
    'sp':(-.14,-.17,.17), 'sn':(-.26,-.17,.17),
    'swp':(.20,-.147,.072), 'swn':(.28,-.147,.072),
    'ap':(.125,.112,.20), 'an':(.215,.112,.20),
    'rp':(.002,-.05,.09), 'rn':(-.082,-.05,.09),
    'vp':(-.215,.12,.20), 'vn':(-.125,.12,.20),
}
for name,x in [('low',.40),('high',.50)]:
    NODES['shp_'+name]=(x-.022,.12,.126)
    NODES['shn_'+name]=(x+.022,.12,.126)

# Endpoint escape directions/distances and tabletop slack guides. Long leads
# lie on the table; only the short tails at raised terminals are unsupported.
ROUTES = [
    ('Supply','sp','swp','red',((.75,-.66),.070,(0,-1),.025,[(.06,-.235),(.15,-.235)])),
    ('Switch','swn','ap','red',((0,-1),.025,(-.55,1),.060,[(.36,-.21),(.325,.04),(.31,.27),(.09,.32)])),
    ('AmmeterReturn','an','rp','black',((1,0),.045,(1,0),.030,[(.325,.005),(.24,-.035),(.18,-.09)])),
    ('Return','rn','sn','black',((-1,0),.030,(-1,0),.055,[(-.30,-.035),(-.42,-.07),(-.42,-.22)])),
    ('ReferencePositive','vp','rp','red',((-1,0),.065,(0,1),.040,[(-.37,.245),(-.04,.27),(.045,.16),(.025,.12)])),
    ('ReferenceNegative','vn','rn','black',((1,0),.065,(0,-1),.040,[(.045,.06),(.035,-.14),(-.04,-.215)])),
    ('ShuntSelect_low','ap','shp_low','red',((0,1),.060,(-.20,1),.050,[(.17,.33),(.32,.32)])),
    ('ShuntSelect_high','ap','shp_high','red',((.55,1),.060,(-.20,1),.050,[(.23,.385),(.43,.36)])),
    ('ShuntReturn_low','an','shn_low','black',((0,1),.060,(.20,1),.050,[(.28,.29),(.39,.28)])),
    ('ShuntReturn_high','an','shn_high','black',((.55,1),.060,(.20,1),.050,[(.35,.35),(.51,.33)])),
]


def cubic(a,b,c,d):
    a,b,c,d = (np.asarray(p,dtype=float) for p in (a,b,c,d))
    count=max(16,int(np.ceil((np.linalg.norm(b-a)+np.linalg.norm(c-b)+np.linalg.norm(d-c))/.001)))
    t=np.linspace(0,1,count+1)[:,None]
    return (1-t)**3*a+3*(1-t)**2*t*b+3*(1-t)*t*t*c+t**3*d


def tail(node,direction,distance):
    """Bend over the case edge, descend, meet the table tangentially."""
    p=np.asarray(NODES[node],dtype=float)
    d=np.array([*direction,0.],dtype=float);d/=np.linalg.norm(d)
    if node.startswith('sw'):
        foot=p+d*.065;foot[2]=TABLE_Z
        return cubic(p,p+d*.025,foot-d*.025,foot),d
    edge=p+d*distance;edge[2]-=.010
    foot=edge+d*.065;foot[2]=TABLE_Z
    tangent=d*.018-np.array([0,0,.035])
    top=cubic(p,p+np.array([0,0,.022]),edge-tangent,edge)
    fall=cubic(edge,edge+tangent,foot-d*.035,foot)
    return np.vstack([top,fall[1:]]),d


def resting_path(start,end,route):
    sd,sl,ed,el,guides=route
    first,sd=tail(start,sd,sl);last,ed=tail(end,ed,el)
    points=np.array([first[-1],*[(x,y,TABLE_Z) for x,y in guides],last[-1]])
    tangents=[sd*.035]
    for prev,p,nxt in zip(points,points[1:],points[2:]):
        v=nxt-prev;v/=np.linalg.norm(v)
        tangents.append(v*min(np.linalg.norm(p-prev),np.linalg.norm(nxt-p))*.32)
    tangents.append(-ed*.035)
    pieces=[first]
    for i in range(len(points)-1):
        pieces.append(cubic(points[i],points[i]+tangents[i],points[i+1]-tangents[i+1],points[i+1])[1:])
    pieces.append(last[-2::-1])
    return np.vstack(pieces)


def wire_paths():
    paths={}
    for name,start,end,color,route in ROUTES:
        path=resting_path(start,end,route)
        # A resting cable bends gently over an earlier cable at crossings.
        # The short bridge is supported by the lower insulation, not a high
        # arbitrary lift of the whole lead. Restrict this to tabletop slack.
        arc=np.r_[0,np.cumsum(np.linalg.norm(np.diff(path,axis=0),axis=1))]
        clearance=2*WIRE_RADIUS+.0006
        for other,(_,lower) in paths.items():
            if {name,other}=={'ShuntSelect_low','ShuntSelect_high'}:
                continue  # Mutually exclusive range leads.
            delta=path[:,None,:2]-lower[None,:,:2]
            distances=np.linalg.norm(delta,axis=2)
            nearest=distances.argmin(axis=1)
            xy=distances[np.arange(len(path)),nearest]
            below=lower[nearest,2]
            crossing=(xy<clearance)&(path[:,2]<TABLE_Z+.015)&(below<TABLE_Z+.015)&(abs(path[:,2]-below)<clearance)
            ids=np.flatnonzero(crossing)
            for group in np.split(ids,np.flatnonzero(np.diff(ids)>1)+1):
                if not len(group):
                    continue
                center=group[xy[group].argmin()]
                height=max(below[group])+clearance-path[center,2]
                if height>0:
                    path[:,2]+=height*np.exp(-((arc-arc[center])/.014)**2)
        paths[name]=(color,path)
    return paths
