"""Shared schemas for opt-in user array arithmetic; no task-specific inference."""
from phybench.studio.contracts import function_schema

PROGRAM={"type":"object","additionalProperties":True,"description":"User constants, ordered arithmetic steps and real outputs. See help."}
ARRAY={"type":"array","items":{"type":"number"}}


def arithmetic_tools():
    samples={"type":"array","maxItems":16,"items":{"type":"object","properties":{
        "frame_id":{"type":"string"},"rectangle":{"type":"array","items":{"type":"integer"},"minItems":4,"maxItems":4},
        "rows":{"type":"integer","minimum":1,"maximum":64},"columns":{"type":"integer","minimum":1,"maximum":64}},
        "required":["frame_id","rectangle","rows","columns"],"additionalProperties":False}}
    return [function_schema("calculate","Evaluate only your supplied bounded arithmetic and selected delivered-image pixels.",
                            {"program":PROGRAM,"image_samples":samples},("program",)),
            function_schema("frame_catalog","List the pixel dimensions and identifiers of this session's delivered frames.",{},()),
            function_schema("preview_model","Evaluate your supplied model at your own supplied public inputs; no apparatus comparison.",
                            {"response_model":PROGRAM,"inputs":{"type":"object","additionalProperties":True}},("response_model","inputs"))]


def observe_tool(views):
    return function_schema("observe","Reopen the current instrument display without a new acquisition.",
                           {"view":{"type":"string","enum":list(views)},"tag":{"type":"string"}},("view",))
