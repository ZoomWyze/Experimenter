"""Software geometry inspection sheet. No RTX/MDL appearance acceptance."""
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
from pxr import Gf, Usd, UsdGeom, UsdShade
ROOT=Path(__file__).resolve().parents[2]

def draw(ax,stage,root,title):
    faces=[]; colors=[]
    light=np.array([-.4,-.6,.8]);light/=np.linalg.norm(light)
    for prim in Usd.PrimRange(stage.GetPrimAtPath(root)):
        xf=UsdGeom.Xformable(prim)
        if not xf: continue
        matrix=xf.ComputeLocalToWorldTransform(Usd.TimeCode.Default())
        if prim.IsA(UsdGeom.Mesh):
            mesh=UsdGeom.Mesh(prim)
            pts=np.array([matrix.Transform(Gf.Vec3d(p)) for p in mesh.GetPointsAttr().Get()])
            counts=mesh.GetFaceVertexCountsAttr().Get();indices=mesh.GetFaceVertexIndicesAttr().Get()
        elif prim.IsA(UsdGeom.Cube):
            half=UsdGeom.Cube(prim).GetSizeAttr().Get()/2
            pts=np.array([matrix.Transform(Gf.Vec3d(x*half,y*half,z*half)) for x,y,z in
                          [(-1,-1,-1),(1,-1,-1),(1,1,-1),(-1,1,-1),(-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1)]])
            counts=[4]*6;indices=[0,3,2,1,4,5,6,7,0,1,5,4,1,2,6,5,2,3,7,6,3,0,4,7]
        else: continue
        rgb=np.array([.5,.57,.64])
        material,_=UsdShade.MaterialBindingAPI(prim).ComputeBoundMaterial()
        if material:
            shader=UsdShade.Material(material).ComputeSurfaceSource()[0]
            if shader:
                value=shader.GetInput('diffuseColor').Get()
                if value is not None: rgb=np.array(value)
        # Preview uses diffuse colors with simple directional shading, no MDL.
        offset=0
        for count in counts:
            face=pts[np.array(indices[offset:offset+count])];offset+=count
            normal=np.cross(face[1]-face[0],face[2]-face[0]);length=np.linalg.norm(normal)
            if length<1e-14: continue
            camera=np.array([np.cos(np.deg2rad(32))*np.cos(np.deg2rad(-65)),
                             np.cos(np.deg2rad(32))*np.sin(np.deg2rad(-65)),np.sin(np.deg2rad(32))])
            if np.dot(normal,camera)<=0: continue
            shade=.38+.62*max(0,float(np.dot(normal/length,light)))
            for j in range(1,len(face)-1):
                faces.append(face[[0,j,j+1]]);colors.append(np.clip(rgb*shade,0,1))
    collection=Poly3DCollection(faces,facecolors=colors,edgecolors='none',zsort='average')
    ax.add_collection3d(collection)
    pts=np.concatenate(faces);lo=pts.min(0);hi=pts.max(0);span=hi-lo
    ax.set_xlim(lo[0]-.05*span[0],hi[0]+.05*span[0]);ax.set_ylim(lo[1]-.05*span[1],hi[1]+.05*span[1]);ax.set_zlim(lo[2]-.05*span[2],hi[2]+.05*span[2])
    ax.set_box_aspect(np.maximum(span,.001));ax.view_init(elev=32,azim=-65)
    ax.set_axis_off();ax.set_facecolor('#eef2f5');ax.set_title(title,fontsize=13,pad=4,color='#233448')

fig=plt.figure(figsize=(17,6),facecolor='#eef2f5')
items=[('refraction','layout','/World/Experiments/refraction/Breadboard/TopPlate','25 mm grid / blind mounting bores'),
       ('protein_working_solution_prep','layout','/World/Experiment/Bench/Tips','96 hollow tips / open rack'),
       ('coupled_mode_identification','demo','/World/Backdrop/BenchCabinet','Panel-built cabinet / doors and handles')]
for i,(task,kind,root,title) in enumerate(items):
    stage=Usd.Stage.Open(str(ROOT/'assets'/task/'layouts'/f'{task}_scene_{kind}.usda'))
    draw(fig.add_subplot(1,3,i+1,projection='3d'),stage,root,title)
fig.suptitle('Asset geometry preview',fontsize=22,x=.05,ha='left',color='#233448')
fig.text(.05,.055,'Software inspection of exported USD geometry. Not an RTX material render.',fontsize=11,color='#5c6b78')
fig.subplots_adjust(left=.02,right=.98,top=.84,bottom=.12,wspace=.02)
out=ROOT/'runs/asset-optimization-20261110/geometry-preview.png'
fig.savefig(out,dpi=130,facecolor=fig.get_facecolor());print(out)
