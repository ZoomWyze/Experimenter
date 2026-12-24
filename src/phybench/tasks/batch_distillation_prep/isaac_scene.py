"""Task-owned replay of the conserved analytical still state."""
from .assets import BatchDistillationPrepBench

class BatchDistillationPrepIsaacScene:
    task_id = 'batch_distillation_prep'
    def __init__(self, context):
        from phybench.tasks.titration.isaac_scene import configure_renderer
        configure_renderer()
        self.context = context
        self.root_path = context.root(self.task_id)
        self.bench = BatchDistillationPrepBench(context.stage, self.root_path).build()
        self.overview_camera = tuple(self.bench.camera_view('overview'))
    def reset(self):
        self.bench.set_state({})
    def sync(self, scene_state):
        self.bench.set_state(scene_state or {})
    def apply_tool(self, name, arguments, result, scene_state):
        if result.get('success'):
            self.sync(scene_state)
    def camera_view(self, view):
        return self.bench.camera_view(view)
    def update_animation(self):
        pass

def create_scene(context):
    return BatchDistillationPrepIsaacScene(context)
