"""Fit the review camera to apparatus, excluding room walls and the worktop."""
from pxr import Gf,Usd,UsdGeom


def apparatus_bounds(stage):
    benches=[p for p in stage.Traverse() if p.GetName()=='Bench' and p.IsA(UsdGeom.Xform)]
    if not benches:
        experiments=stage.GetPrimAtPath('/World/Experiments')
        benches=list(experiments.GetChildren()) if experiments else []
    if len(benches)!=1:return None
    cache=UsdGeom.BBoxCache(Usd.TimeCode.Default(),['default','render'])
    combined=Gf.Range3d()
    excluded={'Environment','Table','BenchTop','Worktop','Ground','Floor','Looks','Sky','Softbox','Lights','Review'}
    for child in benches[0].GetChildren():
        if child.GetName() in excluded or child.IsA(UsdGeom.Camera):continue
        box=cache.ComputeWorldBound(child).ComputeAlignedRange()
        if not box.IsEmpty():combined.UnionWith(box)
    return None if combined.IsEmpty() else combined


def frame_review_camera(stage):
    combined=apparatus_bounds(stage)
    if combined is None:return False
    size=combined.GetSize();center=combined.GetMidpoint()
    span=max(size[0],size[1],size[2]*1.6,.3)
    eye=center+Gf.Vec3d(.65*span,-1.85*span,1.05*span)
    camera=UsdGeom.Camera.Define(stage,'/World/Review/Overview')
    camera.CreateFocalLengthAttr(24.);camera.CreateHorizontalApertureAttr(20.955)
    camera.CreateVerticalApertureAttr(13.096875);camera.CreateClippingRangeAttr(Gf.Vec2f(.005,2000))
    camera.ClearXformOpOrder()
    camera.MakeMatrixXform().Set(Gf.Matrix4d().SetLookAt(eye,center,Gf.Vec3d(0,0,1)).GetInverse())
    return True
