"""Display-only Isaac scene; numerical physics remains in the lab."""
from .assets import ResistivityInterfaceIdentificationBench
class ResistivityInterfaceIdentificationIsaacScene:
    task_id='resistivity_interface_identification'
    uses_default_room=False
    def __init__(self,context):
        self.root_path=context.root(self.task_id);self.bench=ResistivityInterfaceIdentificationBench(context.stage,self.root_path).build()
        self.overview_camera=self.bench.camera_view('overview')
    def reset(self):self.bench.set_state({})
    def sync(self,scene_state):self.bench.set_state(dict(scene_state or {}))
    def apply_tool(self,name,arguments,result,scene_state):
        if result.get('success'):self.sync(scene_state)
    def camera_view(self,view):return self.bench.camera_view(view)
    def update_animation(self):return None
def create_scene(context):return ResistivityInterfaceIdentificationIsaacScene(context)
