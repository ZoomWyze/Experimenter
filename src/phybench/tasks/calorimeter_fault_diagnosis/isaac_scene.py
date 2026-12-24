"""Private model records drive the rendered thermal station."""
from .assets import CalorimeterFaultDiagnosisBench


class CalorimeterFaultDiagnosisIsaacScene:
    task_id = 'calorimeter_fault_diagnosis'
    def __init__(self,context):
        self.context = context
        self.root_path = context.root(self.task_id)
        self.bench = CalorimeterFaultDiagnosisBench(context.stage,self.root_path).build()
        self.overview_camera = self.bench.camera_view('overview')
    def reset(self):
        self.bench.set_records({})
    def sync(self,scene_state):
        self.bench.set_records(scene_state or {})
    def apply_tool(self,name,arguments,result,scene_state):
        if result.get('success'):
            self.sync(scene_state)
    def camera_view(self,view):
        return self.bench.camera_view(view)
    def update_animation(self):
        pass


def create_scene(context):
    return CalorimeterFaultDiagnosisIsaacScene(context)
