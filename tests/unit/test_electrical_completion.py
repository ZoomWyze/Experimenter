"""Physical continuity and clearances of the three completed wiring assemblies."""
import unittest
from pathlib import Path
from itertools import combinations
import numpy as np
from pxr import Usd, UsdGeom
from phybench.labkit.electrical import sample_path

ROOT=Path(__file__).resolve().parents[2]

def stage(task):
    return Usd.Stage.Open(str(ROOT/'assets'/task/'layouts'/f'{task}_scene_layout.usda'))

def bench(s):
    return next(p for p in s.Traverse() if p.GetName()=='Bench' and p.IsA(UsdGeom.Xform))

def path(prim):
    return np.asarray(prim.GetAttribute('electrical:centerline').Get(),dtype=float)

class CompletedWiring(unittest.TestCase):
    def test_hysteresis_two_continuous_windings_clear_core_and_base(self):
        s=stage('hysteresis_memory_identification');root=str(bench(s).GetPath())
        self.assertFalse(s.GetPrimAtPath(root+'/Winding/Turn0'))
        for name,device in (('Drive','Supply'),('Sense','Fluxmeter')):
            prim=s.GetPrimAtPath(root+'/Winding/'+name);points=path(prim)
            self.assertGreater(len(points),1000)
            self.assertTrue((np.linalg.norm(np.diff(points,axis=0),axis=1)>0).all())
            self.assertGreater(np.linalg.norm(points[0]-points[-1]),.05)
            radius=prim.GetAttribute('electrical:radius').Get()
            radial=np.linalg.norm(points[:,:2]-[0,-.24],axis=1)
            dr=np.maximum.reduce([.055-radial,radial-.09,np.zeros(len(points))])
            dz=np.maximum.reduce([.098-points[:,2],points[:,2]-.133,np.zeros(len(points))])
            self.assertGreater(np.sqrt(dr*dr+dz*dz).min(),radius+.0005)
            self.assertGreater(points[:,2].min()-radius,.08)
            for i,endpoint in enumerate((points[0],points[-1])):
                lead=s.GetPrimAtPath(root+'/Leads/'+name+str(i))
                np.testing.assert_allclose(path(lead)[0],endpoint,atol=1e-8)
                terminal=s.GetPrimAtPath(root+'/'+device+'/Terminal'+str(i))
                np.testing.assert_allclose(path(lead)[-1],terminal.GetAttribute('electrical:terminal').Get())

    def test_hall_all_six_channels_reach_instrument_and_trace_link(self):
        s=stage('hall_transport_identification');root=str(bench(s).GetPath())
        channels=('IPlus','IMinus','VxPlus','VxMinus','VyPlus','VyMinus')
        for j,net in enumerate(channels):
            output=s.GetPrimAtPath(root+'/Harness/Output'+net)
            instrument=s.GetPrimAtPath(root+'/Harness/Instrument'+net)
            for prim in (output,instrument,s.GetPrimAtPath(root+'/Breakout/Socket'+str(j))):
                self.assertEqual(prim.GetAttribute('electrical:net').Get(),net)
            internal=s.GetPrimAtPath(root+'/Breakout/Internal'+net)
            self.assertTrue(internal.GetAttribute('electrical:internal').Get())
            incoming=s.GetPrimAtPath(root+'/Breakout/Socket'+str(j))
            np.testing.assert_allclose(path(s.GetPrimAtPath(root+'/Leads/Wire'+str(j)))[-1],
                                       incoming.GetAttribute('electrical:terminal').Get())
            for end,terminal in ((path(internal)[0],incoming),(path(internal)[-1],output)):
                seat=np.asarray(terminal.GetAttribute('electrical:terminal').Get()).copy()
                seat[2]-=.006
                np.testing.assert_allclose(end,seat,atol=1e-8)
            line=path(s.GetPrimAtPath(root+'/Harness/Lead'+net))
            np.testing.assert_allclose(line[0],output.GetAttribute('electrical:terminal').Get())
            np.testing.assert_allclose(line[-1],instrument.GetAttribute('electrical:terminal').Get())
        self.assertTrue(s.GetPrimAtPath(root+'/DataLink/Cable'))

    def test_rc_all_ten_sockets_are_physically_supported(self):
        s=stage('rc_circuit_fault');root=str(bench(s).GetPath())
        sockets=[p for p in s.Traverse() if p.GetAttribute('electrical:terminal')]
        self.assertEqual(len(sockets),10)
        for prim in sockets:
            point=prim.GetAttribute('electrical:terminal').Get()
            support=prim.GetAttribute('electrical:supportZ').Get()
            self.assertIsNotNone(support)
            if point[2]-.006-support>1e-7:
                post=s.GetPrimAtPath(str(prim.GetPath())+'Support')
                pts=np.asarray(UsdGeom.Mesh(post).GetPointsAttr().Get())
                self.assertAlmostEqual(pts[:,2].min(),support,places=6)
                self.assertAlmostEqual(pts[:,2].max(),point[2]-.006,places=6)
            else:
                self.assertAlmostEqual(point[2]-.006,support,places=6)
        # Both supply terminals sit on its top, rather than floating next to it.
        for name in ('source','ground'):
            socket=s.GetPrimAtPath(root+'/Sockets/'+name)
            self.assertAlmostEqual(socket.GetAttribute('electrical:supportZ').Get(),.11)

    def test_rc_coexisting_cables_have_insulation_clearance(self):
        from phybench.tasks.rc_circuit_fault.assets import wire_visibility
        s=stage('rc_circuit_fault')
        lines={p.GetName():p for p in s.Traverse() if p.GetAttribute('electrical:centerline')}
        states=[wire_visibility(dict(selection=a,mode=b)) for a in ('device','reference')
                for b in ('charge','discharge','isolated')]
        for (name,a),(other,b) in combinations(lines.items(),2):
            if not any(state.get(name,True) and state.get(other,True) for state in states): continue
            pa,pb=sample_path(path(a),.0006),sample_path(path(b),.0006)
            shared=[p for p in (pa[0],pa[-1]) if any(np.linalg.norm(p-q)<1e-8 for q in (pb[0],pb[-1]))]
            minimum=float('inf')
            for start in range(0,len(pa),128):
                section=pa[start:start+128]
                d=np.linalg.norm(section[:,None,:]-pb[None,:,:],axis=2)
                for point in shared:
                    mask=(np.linalg.norm(section-point,axis=1)[:,None]<.018)&(np.linalg.norm(pb-point,axis=1)[None,:]<.018)
                    d[mask]=np.inf
                minimum=min(minimum,d.min())
            # Sampling error <=0.6 mm; 4.2 mm sampled separation guarantees
            # positive insulation gap for two 1.7 mm radius cables.
            self.assertGreaterEqual(minimum,.0042,f'{name}/{other}: {minimum:.6f} m')

if __name__=='__main__':unittest.main()
