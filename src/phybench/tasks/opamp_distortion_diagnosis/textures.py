"""Static textures and initial public display artwork for the generator pilot."""
from phybench.tasks.circuit.textures import ensure_textures as ensure_circuit_textures
from phybench.labkit.surface_textures import ensure_shell_textures


def ensure_textures(directory):
    return {**ensure_circuit_textures(directory), **ensure_shell_textures(directory)}


def prepare_layout_textures(directory):
    from pxr import Usd
    from .assets import OpampDistortionDiagnosisBench
    OpampDistortionDiagnosisBench(Usd.Stage.CreateInMemory(), '/World/Experiment',
                                  texture_dir=directory).build()
