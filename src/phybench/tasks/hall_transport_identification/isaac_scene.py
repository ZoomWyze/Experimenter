"""Display-only Isaac scene; numerical physics remains in the lab."""
from .assets import HallTransportIdentificationBench
class HallTransportIdentificationIsaacScene:
    task_id='hall_transport_identification'
    def __init__(self,context):
        self.root_path=context.root(self.task_id);self.bench=HallTransportIdentificationBench(context.stage,self.root_path).build()
        self.overview_camera=self.bench.camera_view('overview')
    def reset(self):self.bench.set_state({})
    def sync(self,scene_state):self.bench.set_state(dict(scene_state or {}))
    def apply_tool(self,name,arguments,result,scene_state):
        if result.get('success'):self.sync(scene_state)
    def camera_view(self,view):return self.bench.camera_view(view)
    def update_animation(self):return None
def create_scene(context):return HallTransportIdentificationIsaacScene(context)
