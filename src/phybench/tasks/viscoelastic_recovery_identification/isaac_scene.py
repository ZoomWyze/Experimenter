"""RTX scene uses the scientific display state, never a second physics solver."""
from .assets import ViscoelasticRecoveryIdentificationBench
class Scene:
    task_id='viscoelastic_recovery_identification'
    def __init__(self,context):
        self.context=context;self.root_path=context.root(self.task_id);self.bench=ViscoelasticRecoveryIdentificationBench(context.stage,self.root_path).build();self.overview_camera=tuple(self.bench.camera_view('overview'))
    def reset(self):self.bench.set_state({})
    def sync(self,state):self.bench.set_state(dict(state or {}))
    def apply_tool(self,name,arguments,result,scene_state):
        if result.get('success'):self.sync(scene_state)
    def camera_view(self,view):return self.bench.camera_view(view)
    def update_animation(self):return None
def create_scene(context):return Scene(context)
