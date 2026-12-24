"""Convert authored apparatus coordinates to SI without scaled USD parents.

Dynamic set_world_pose calls undergo the same conversion as initial geometry.
Instrument panels remain independent and retain their physical dimensions.
"""
import numpy as np


class ScaledContext:
    def __init__(self, context, scale, origin=(0,0,.47), offset=(0,0,0)):
        self.context=context
        self.scale=float(scale)
        self.origin=np.asarray(origin,dtype=float)
        self.offset=np.asarray(offset,dtype=float)
        self.stage=context.stage

    def point(self,p):
        return self.origin+(np.asarray(p)-self.origin)*self.scale+self.offset

    def root(self,task):
        return self.context.root(task)

    def quat_from_z(self,v):
        return self.context.quat_from_z(v)

    def _handle(self,obj):
        owner=self
        class Handle:
            def set_world_pose(self,position,orientation=None):
                return obj.set_world_pose(owner.point(position),orientation)
            def set_local_scale(self,scale):
                return obj.set_local_scale(scale)
        return Handle()

    def box(self,path,position,scale,color,**kwargs):
        return self._handle(self.context.box(path,self.point(position),np.asarray(scale)*self.scale,color,**kwargs))

    def cylinder(self,path,position,radius,height,color,orientation=None,**kwargs):
        return self._handle(self.context.cylinder(path,self.point(position),radius*self.scale,height*self.scale,color,orientation,**kwargs))

    def sphere(self,path,position,radius,color,**kwargs):
        return self._handle(self.context.sphere(path,self.point(position),radius*self.scale,color,**kwargs))
