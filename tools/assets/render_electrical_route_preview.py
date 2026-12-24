"""Plot actual exported conductor paths for geometry review (not RTX appearance)."""
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
from pxr import Usd,UsdGeom
ROOT=Path(__file__).resolve().parents[2]

def load(task):
    return Usd.Stage.Open(str(ROOT/'assets'/task/'layouts'/f'{task}_scene_layout.usda'))

def path(prim):
    return np.asarray(prim.GetAttribute('electrical:centerline').Get())

def box(ax,s,name,color,alpha=.18):
    p=s.GetPrimAtPath('/World/Experiment/Bench/'+name)
    pts=np.asarray(UsdGeom.Mesh(p).GetPointsAttr().Get());a,b=pts.min(0),pts.max(0)
    vertices=np.array([(x,y,z) for x,y,z in [(a[0],a[1],a[2]),(b[0],a[1],a[2]),
       (b[0],b[1],a[2]),(a[0],b[1],a[2]),(a[0],a[1],b[2]),(b[0],a[1],b[2]),
       (b[0],b[1],b[2]),(a[0],b[1],b[2])]])
    indices=[[0,1,2,3],[4,5,6,7],[0,1,5,4],[1,2,6,5],[2,3,7,6],[3,0,4,7]]
    ax.add_collection3d(Poly3DCollection([vertices[i] for i in indices],facecolors=color,
                         edgecolors=color,alpha=alpha,linewidths=.5))

def setup(ax,title):
    ax.set_title(title,fontsize=13,pad=12);ax.set_xlabel('x (m)');ax.set_ylabel('y (m)')
    ax.set_facecolor('#f5f7fa')

fig=plt.figure(figsize=(19,6.6),facecolor='#f5f7fa')
s=load('hysteresis_memory_identification');ax=fig.add_subplot(131,projection='3d')
for name in ('Magnet/Base','Magnet/Core','Magnet/Cradle0','Magnet/Cradle1','Supply/Body','Fluxmeter/Body'):
    box(ax,s,name,'#63768b',.12)
for prim in s.Traverse():
    if not prim.GetAttribute('electrical:centerline'): continue
    data=path(prim);name=prim.GetName();color='#b34222' if 'Drive' in name else '#236c9f'
    ax.plot(*data.T,color=color,lw=1.1 if 'Winding' in str(prim.GetPath()) else 1.6)
setup(ax,'Hysteresis: continuous drive / sense windings')
ax.set_zlabel('z (m)');ax.set_box_aspect((1.15,.35,.28));ax.view_init(38,-62)

s=load('hall_transport_identification');ax=fig.add_subplot(132,projection='3d')
for name in ('instruments/Case','transport_plot/Case','Breakout/Body','Magnet/Base'):
    box(ax,s,name,'#63768b',.1)
colors=plt.get_cmap('tab10')
for prim in s.Traverse():
    if not prim.GetAttribute('electrical:centerline') or prim.GetAttribute('electrical:internal').Get():continue
    data=path(prim);name=prim.GetName()
    if name.startswith('Lead'):
        channels=('IPlus','IMinus','VxPlus','VxMinus','VyPlus','VyMinus')
        color=colors(channels.index(name[4:]));label=name[4:]
    else:color='#555555';label=None
    ax.plot(*data.T,color=color,lw=1,label=label)
setup(ax,'Hall: six channels + trace data link')
ax.set_zlabel('z (m)');ax.set_box_aspect((1.9,.9,.8));ax.view_init(33,-66)
ax.legend(fontsize=7,loc='upper left')

s=load('rc_circuit_fault');ax=fig.add_subplot(133)
for name in ('Board/Base','Board/DeviceResistor','Board/ReferenceResistor','Board/Capacitor',
             'VoltageMeter/Case','Ohmmeter/Case','Source/Case','Controls/Case'):
    prim=s.GetPrimAtPath('/World/Experiment/Bench/'+name)
    pts=np.asarray(UsdGeom.Mesh(prim).GetPointsAttr().Get());a,b=pts.min(0),pts.max(0)
    ax.add_patch(Rectangle(a[:2],*(b-a)[:2],facecolor='#c9d3df',edgecolor='#8191a4',alpha=.6))
from phybench.tasks.rc_circuit_fault.assets import wire_visibility
visibility=wire_visibility(dict(selection='device',mode='charge'))
for j,prim in enumerate(s.Traverse()):
    if not prim.GetAttribute('electrical:centerline'): continue
    name=prim.GetName()
    if not visibility.get(name,True):continue
    data=path(prim);ax.plot(data[:,0],data[:,1],lw=1.6,label=name)
    ax.scatter(data[[0,-1],0],data[[0,-1],1],s=12)
setup(ax,'RC: device / charge (active leads only)')
ax.set_aspect('equal');ax.set_xlim(-.49,.56);ax.set_ylim(-.46,.31)
ax.legend(fontsize=8,loc='upper right');ax.grid(alpha=.16)
fig.suptitle('Electrical geometry review — exported USD paths',fontsize=19,x=.04,ha='left')
fig.text(.04,.035,'Conductor paths and housing bounds only. Not an RTX render or a circuit simulation.',fontsize=11,color='#526274')
fig.subplots_adjust(left=.03,right=.99,top=.84,bottom=.16,wspace=.14)
out=ROOT/'runs/electrical-layout-20261110/connection-preview.png'
fig.savefig(out,dpi=160,facecolor=fig.get_facecolor());print(out)
