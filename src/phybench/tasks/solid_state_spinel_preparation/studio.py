"""Native public interface; no private evaluation precision."""
from phybench.studio.contracts import HELP,HYPOTHESIS,StudioTask,function_schema
from phybench.core.observation_review import schema as review_schema
from .spec import TASK
from .robot_free import VISUAL_VIEWS

from .contract import PROMPT
TOOLS=[HELP,HYPOTHESIS]
TOOLS.append(function_schema('assay_stock','Measure the active oxide mass fraction after loss on ignition of a stock aliquot.',{'stock': {'type': 'string', 'enum': ['mgo', 'alumina']}},('stock',)))
TOOLS.append(function_schema('mix_batch','Weigh precursors into a new batch. Returns its batch_id.',{'mgo_g': {'type': 'number', 'minimum': 0.01, 'maximum': 3}, 'alumina_g': {'type': 'number', 'minimum': 0.01, 'maximum': 3}},('mgo_g', 'alumina_g')))
TOOLS.append(function_schema('calcine','Heat an existing batch, then cool it for measurement.',{'batch_id': {'type': 'integer'}, 'temperature_c': {'type': 'number', 'minimum': 1000, 'maximum': 1450}, 'hours': {'type': 'number', 'minimum': 0.25, 'maximum': 6}},('batch_id', 'temperature_c', 'hours')))
TOOLS.append(function_schema('grind','Regrind the existing powder batch without changing its composition.',{'batch_id': {'type': 'integer'}},('batch_id',)))
TOOLS.append(function_schema('scan_xrd','Measure three resolved reference-peak integrals and recovered powder mass.',{'batch_id': {'type': 'integer'}},('batch_id',)))
TOOLS.append(function_schema('measure_surface_area','Measure specific surface area using the gas-adsorption analyzer; recover the sample.',{'batch_id': {'type': 'integer'}},('batch_id',)))
TOOLS.append(function_schema("observe","Read an instrument view without acquiring a new event.",{"view":{"type":"string","enum":list(VISUAL_VIEWS)},"tag":{"type":"string"}},("view",)))
SUBMIT_PROPERTIES={'batch_id': {'type': 'integer'},'response_model':{'type':'object','description':'Manufacturing inputs temperature1_c,hours1,temperature2_c,hours2; output spinel_fraction (g/g).','additionalProperties':True}}
SUBMIT_PROPERTIES.update(observation_review=review_schema('solid_state_spinel_preparation'),measurements={"type":"array","items":{"type":"object","additionalProperties":True}},reasoning={"type":"string"})
TOOLS.append(function_schema("submit","Submit the final scientific result.",SUBMIT_PROPERTIES,('batch_id','response_model', 'observation_review')))
STUDIO=StudioTask(task_id='solid_state_spinel_preparation',title=TASK.title,subtitle='Solid-State Spinel Preparation and Phase Verification',task_prompt=PROMPT,tools=tuple(TOOLS),difficulties=tuple({"id":level,"title":level} for level in ("L1","L2","L3","L4")),default_difficulty="L1")
