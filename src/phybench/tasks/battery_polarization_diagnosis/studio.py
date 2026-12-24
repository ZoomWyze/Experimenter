"""Native public interface; no private evaluation precision."""
from phybench.studio.contracts import HELP,HYPOTHESIS,StudioTask,function_schema
from phybench.core.observation_review import schema as review_schema
from .spec import TASK
from .robot_free import VISUAL_VIEWS

from .contract import PROMPT
TOOLS=[HELP,HYPOTHESIS]
TOOLS.append(function_schema('measure_ocv','Measure voltage with the rested battery disconnected from the load.',{},()))
TOOLS.append(function_schema('pulse','Run a conditioning, open-circuit and test-load sequence; record test-segment voltage.',{'current_a': {'type': 'number', 'minimum': 0.2, 'maximum': 1.5}, 'duration_s': {'type': 'number', 'minimum': 1, 'maximum': 60},'conditioning_a':{'type':'number','minimum':0,'maximum':1.5},'conditioning_s':{'type':'number','minimum':0,'maximum':60},'rest_s':{'type':'number','minimum':0,'maximum':60}},('current_a', 'duration_s')))
TOOLS.append(function_schema('replace_module','Use the sole spare to replace the named subsystem; this does not reverse cell aging.',{'module': {'type': 'string', 'enum': ['connector', 'cell']}},('module',)))
TOOLS.append(function_schema("observe","Read an instrument view without acquiring a new event.",{"view":{"type":"string","enum":list(VISUAL_VIEWS)},"tag":{"type":"string"}},("view",)))
SUBMIT_PROPERTIES={'fault': {'type': 'string', 'enum': ['connector', 'cell']}, 'response_model': {'type': 'object', 'description': 'Original assembly: inputs current_a,time_s,conditioning_a,conditioning_s,rest_s; output voltage_v in V.', 'additionalProperties': True}}
SUBMIT_PROPERTIES.update(observation_review=review_schema('battery_polarization_diagnosis'),measurements={"type":"array","items":{"type":"object","additionalProperties":True}},reasoning={"type":"string"})
TOOLS.append(function_schema("submit","Submit the final scientific result.",SUBMIT_PROPERTIES,('fault', 'response_model', 'observation_review')))
STUDIO=StudioTask(task_id='battery_polarization_diagnosis',title=TASK.title,subtitle='Battery Polarization Aging and Contact Fault Diagnosis',task_prompt=PROMPT,tools=tuple(TOOLS),difficulties=tuple({"id":level,"title":level} for level in ("L1","L2","L3","L4")),default_difficulty="L1")
