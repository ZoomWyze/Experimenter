"""Native public interface; no private evaluation precision."""
from phybench.studio.contracts import HELP,HYPOTHESIS,StudioTask,function_schema
from phybench.core.observation_review import schema as review_schema
from .spec import TASK
from .robot_free import VISUAL_VIEWS

from .contract import PROMPT
TOOLS=[HELP,HYPOTHESIS]
TOOLS.append(function_schema('set_analyzers','Set the two linear polarization analyzer angles.',{'alpha_deg': {'type': 'number', 'minimum': 0, 'maximum': 180}, 'beta_deg': {'type': 'number', 'minimum': 0, 'maximum': 180}},('alpha_deg', 'beta_deg')))
TOOLS.append(function_schema('set_phase_plate','Set the source-arm optical phase delay, specified in degrees at the reference wavelength.',{'phase_deg':{'type':'number','minimum':0,'maximum':360}},('phase_deg',)))
TOOLS.append(function_schema('set_compensator','Set the Bob-arm compensator command at the reference wavelength.',{'retardance_deg':{'type':'number','minimum':0,'maximum':360}},('retardance_deg',)))
TOOLS.append(function_schema('acquire','Integrate four coincidence channels at the current analyzer settings.',{'exposure_s': {'type': 'number', 'minimum': 1, 'maximum': 30}},()))
TOOLS.append(function_schema("observe","Read an instrument view without acquiring a new event.",{"view":{"type":"string","enum":list(VISUAL_VIEWS)},"tag":{"type":"string"}},("view",)))
SUBMIT_PROPERTIES={'response_model': {'type': 'object', 'description': 'Inputs alpha_deg,beta_deg,phase_deg,retardance_deg; output dimensionless correlation.', 'additionalProperties': True}, 'chsh_max': {'type': 'number','description':'Maximum linear-analyzer CHSH magnitude when both phase controls are zero.'}}
SUBMIT_PROPERTIES.update(observation_review=review_schema('bell_correlation_identification'),measurements={"type":"array","items":{"type":"object","additionalProperties":True}},reasoning={"type":"string"})
TOOLS.append(function_schema("submit","Submit the final scientific result.",SUBMIT_PROPERTIES,('response_model', 'chsh_max', 'observation_review')))
STUDIO=StudioTask(task_id='bell_correlation_identification',title=TASK.title,subtitle='Optical Correlation Identification',task_prompt=PROMPT,tools=tuple(TOOLS),difficulties=tuple({"id":level,"title":level} for level in ("L1","L2","L3","L4")),default_difficulty="L1")
