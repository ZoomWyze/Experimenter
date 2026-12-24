"""SI electrical visual assembly helpers; no scientific state or scoring."""
import numpy as np
from pxr import Sdf, UsdGeom
from . import geometry as geo
from .usd import place

def rounded_route(points, bend=.012, samples=10):
    points=np.asarray(points,dtype=float)
    if len(points)<2 or not np.isfinite(points).all():
        raise ValueError('Cable needs finite endpoints')
    result=[points[0]]
    for previous,corner,following in zip(points,points[1:],points[2:]):
        a,b=previous-corner,following-corner
        la,lb=np.linalg.norm(a),np.linalg.norm(b)
        if min(la,lb)<1e-8: raise ValueError('Repeated cable waypoint')
        distance=min(bend,la*.25,lb*.25)
        entry,exit=corner+a/la*distance,corner+b/lb*distance
        result.append(entry)
        for t in np.linspace(0,1,samples)[1:]:
            result.append((1-t)**2*entry+2*t*(1-t)*corner+t*t*exit)
    result.append(points[-1])
    return np.asarray(result)

def cable(bench,name,points,material,radius=.0017,*,centerline=None):
    path=rounded_route(points) if centerline is None else np.asarray(centerline,dtype=float)
    mesh=bench._mesh(name,geo.tube(path,radius,segments=12),material)
    prim=mesh.GetPrim()
    for key,value in [('route',points),('endpoints',[points[0],points[-1]])]:
        prim.CreateAttribute('electrical:'+key,Sdf.ValueTypeNames.Double3Array).Set([tuple(map(float,p)) for p in value])
    prim.CreateAttribute('electrical:radius',Sdf.ValueTypeNames.Double).Set(radius)
    prim.CreateAttribute('electrical:centerline',Sdf.ValueTypeNames.Double3Array).Set(
        [tuple(map(float,p)) for p in path])
    # Keep each boot on the straight part of the lead. Very short tails and
    # horizontal runs use the existing socket sleeve instead.
    for end, line in enumerate((path, path[::-1])):
        delta = line[1] - line[0]
        length = np.linalg.norm(delta)
        if length < 6*radius or delta[2] < .35*length:
            continue
        axis = delta/length
        for part, a, b, r in (("Ferrule", .1, 2.5, 1.95), ("Flex", 2.5, 5.7, 1.45)):
            segment = [line[0] + axis * t * radius for t in (a, b)]
            bench._mesh(f"{name}/{part}{end}", geo.tube(segment, radius*r, segments=16), material)
    return mesh

def socket(bench,name,point,material,radius=.004,*,support_z=None,support_material=None):
    # Axial open socket, not a capped metal dot.
    profile=[(radius,-.006),(radius,0),(radius*.55,0),(radius*.55,-.006)]
    mesh=bench._mesh(name,place(geo.lathe(profile,segments=24,closed_profile=True),*point),material)
    prim=mesh.GetPrim()
    prim.CreateAttribute('electrical:terminal',Sdf.ValueTypeNames.Double3).Set(tuple(point))
    if support_z is not None:
        height=point[2]-.006-support_z
        if height < -1e-7:
            raise ValueError('Socket support is above its sleeve bottom')
        if height>1e-7:
            bench._mesh(name+'Support',place(geo.lathe(
                [(0,0),(radius*1.3,0),(radius*1.3,height),(0,height)],segments=24),
                point[0],point[1],support_z),support_material or material)
        prim.CreateAttribute('electrical:supportZ',Sdf.ValueTypeNames.Double).Set(support_z)
    return mesh


def sample_path(path, step=.001):
    """Densify a polyline without changing its shape or endpoints."""
    path=np.asarray(path,dtype=float)
    pieces=[path[:1]]
    for a,b in zip(path,path[1:]):
        count=max(1,int(np.ceil(np.linalg.norm(b-a)/step)))
        pieces.append(np.linspace(a,b,count+1)[1:])
    return np.concatenate(pieces)


def instrument_details(bench,name,center,size):
    x,y,z=center;w,d,h=size
    mat=bench.m
    for side in (-1,1):
        for back in (-1,1):
            bottom=z-h/2
            if bottom>.0401:
                height=bottom-.04
                bench._mesh(name+f'/Foot{int(side>0)}_{int(back>0)}',place(geo.rounded_box((.025,.025,height),min(.003,height/4)),x+side*(w/2-.025),y+back*(d/2-.018),.04+height/2),mat['black'])
    for i in range(5):
        bench._mesh(name+f'/Vent{i}',place(geo.rounded_box((.002,d*.5,h*.035),.0005),x+w/2+.0005,y,z+h*.18-i*h*.07),mat['black'])
    # Controls occupy the side face so they cannot obscure the measurement panel.
    for i in range(2):
        bench._mesh(name+f'/SideControl{i}',place(geo.lathe([(0,0),(.007,0),(.007,.004),(0,.004)],segments=24),x+w/2,y-d*.2+i*d*.4,z-h*.25,rotations=(('y',90),)),mat['black'])
