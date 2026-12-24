"""Closed lid mesh with actual through-holes for the probe and stirrer."""
import numpy as np
from phybench.labkit.geometry import MeshData, _vertex_normals


def perforated_lid(radius, thickness, holes, step=.0007):
    axis=np.arange(-radius,radius+step,step)
    occupied=set()
    for i,x in enumerate(axis[:-1]):
        for j,y in enumerate(axis[:-1]):
            corners=[(x,y),(x+step,y),(x+step,y+step),(x,y+step)]
            if all(a*a+b*b<=radius*radius for a,b in corners) and all(
                all((a-hx)**2+(b-hy)**2>=hr*hr for a,b in corners) for hx,hy,hr in holes):
                occupied.add((i,j))
    points=[];faces=[]
    def face(vertices):
        first=len(points);points.extend(vertices);faces.append(tuple(range(first,first+len(vertices))))
    for i,j in sorted(occupied):
        x,y=axis[i],axis[j]
        q=[(x,y),(x+step,y),(x+step,y+step),(x,y+step)]
        face([(a,b,0) for a,b in reversed(q)])
        face([(a,b,thickness) for a,b in q])
        for k,neighbor in enumerate([(i,j-1),(i+1,j),(i,j+1),(i-1,j)]):
            if neighbor not in occupied:
                a,b=q[k],q[(k+1)%4]
                face([(*a,0),(*b,0),(*b,thickness),(*a,thickness)])
    points=np.asarray(points);counts=np.array([4]*len(faces));indices=np.array(faces).ravel()
    return MeshData(points,counts,indices,_vertex_normals(points,counts,indices))
