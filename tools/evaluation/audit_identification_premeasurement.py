"""Audit pre-acquisition public inputs without a model call or RTX renderer."""
import argparse,copy,hashlib,importlib,inspect,json,os,re,sys,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path[:0]=[str(ROOT/'src'),str(ROOT)]

def normalize(value):
    if isinstance(value,dict):return {k:normalize(v) for k,v in value.items() if k not in ('duration_ms',)}
    if isinstance(value,list):return [normalize(v) for v in value]
    if isinstance(value,str):return re.sub(r'\b[a-f0-9]{12,32}\b','<episode>',value)
    return value

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    a.output.mkdir(parents=True,exist_ok=True)
    from phybench.tasks import BUILTIN_TASKS
    from phybench.studio.catalog import get_task_config
    from phybench.studio.agent import StudioAgent,build_request_contract,model_visible
    from phybench.agent.openai_responses import OpenAIConfig,ResponsesHTTPClient
    from phybench.robot_free.isolation import public_tools
    from types import SimpleNamespace
    client=ResponsesHTTPClient(OpenAIConfig(base_url='http://audit.invalid/v1',api_key='audit-only',model='audit-model'))
    tasks=[t for t in BUILTIN_TASKS.values() if t.metadata.get('task_type')=='identification' and t.id!='gravity']
    rows=[];findings=[]
    (a.output/'command.json').write_text(json.dumps(dict(argv=sys.argv,cwd=str(Path.cwd()),interpreter=sys.executable,
        tasks=[t.id for t in tasks],seeds=[7,23,61],levels_source='registered metadata',
        boundary='request contract, help and signature-error outputs before any acquisition; image payload reviewed by separate byte-level tests; no RTX pixels'),indent=2)+'\n')
    forbidden=re.compile(r'(?i)(?<![a-z0-9])l[1-4](?![0-9])|benchmark_difficulty|hidden_truth|scenario_id|law_axis|observation_axis')
    for task in tasks:
        api=importlib.import_module(f'phybench.tasks.{task.id}.robot_free');studio=get_task_config(task.id)
        contract=build_request_contract(studio,client)
        text=json.dumps(contract,sort_keys=True)
        if match:=forbidden.search(text):findings.append(dict(task=task.id,surface='request_contract',match=match.group()))
        for seed in (7,23,61):
            for visual in (False,True):
                signatures={}
                for level in task.metadata['difficulties']:
                    with tempfile.TemporaryDirectory() as folder:
                        lab=(api.create_visual_lab if visual else api.create_lab)(seed=seed,difficulty=level,output_dir=folder)
                        names=[tool['name'] for tool in studio.tools] if visual else list(public_tools(lab))
                        agent=object.__new__(StudioAgent);agent.lab=lab
                        agent.emit=lambda *args:None
                        agent.task=studio if visual else SimpleNamespace(tools=[{'name':name} for name in names])
                        outputs={'help':model_visible(lab.help(),Path(folder))}
                        for name in names:
                            if name=='help':continue
                            method=getattr(lab,name)
                            if any(x.kind==inspect.Parameter.VAR_KEYWORD for x in inspect.signature(method).parameters.values()):
                                # Missing required arguments fails binding before body.
                                required=[x for x in inspect.signature(method).parameters.values() if x.default is inspect.Parameter.empty and x.kind not in (inspect.Parameter.VAR_POSITIONAL,inspect.Parameter.VAR_KEYWORD)]
                                if not required:continue
                                arguments={}
                            else:arguments={'_audit_unknown_argument':0}
                            outputs['error:'+name]=model_visible(agent._invoke(name,arguments),Path(folder))
                            signature=inspect.signature(method)
                            required=[(key,value) for key,value in signature.parameters.items()
                                      if value.default is inspect.Parameter.empty
                                      and value.kind not in (inspect.Parameter.VAR_POSITIONAL,inspect.Parameter.VAR_KEYWORD)]
                            # Exercise task-owned domain/state errors as well as
                            # Python binding failures. All required values are
                            # deliberately invalid; no acquisition is requested.
                            if required:
                                bad={key: '__invalid_public_input__' for key,value in required}
                                outputs['domain_error:'+name]=model_visible(agent._invoke(name,bad),Path(folder))
                        public=normalize(outputs)
                        raw=json.dumps(public,sort_keys=True,default=str)
                        if match:=forbidden.search(raw):findings.append(dict(task=task.id,seed=seed,level=level,visual=visual,surface='help_or_error',match=match.group()))
                        signatures[level]=hashlib.sha256(raw.encode()).hexdigest()
                        rows.append(dict(task=task.id,seed=seed,level=level,visual=visual,outputs=public,
                                         sha256=signatures[level],contract_sha256=hashlib.sha256(text.encode()).hexdigest()))
                if len(set(signatures.values()))!=1:findings.append(dict(task=task.id,seed=seed,visual=visual,surface='cross_level_difference',hashes=signatures))
        print(task.id,'audited',flush=True)
    (a.output/'matrix.json').write_text(json.dumps(rows,indent=2,default=str)+'\n',encoding='utf8')
    (a.output/'findings.json').write_text(json.dumps(findings,indent=2)+'\n')
    summary=dict(rows=len(rows),tasks=len(tasks),findings=len(findings))
    (a.output/'exit.json').write_text(json.dumps(summary,indent=2)+'\n');print(summary)
    return int(bool(findings))

if __name__=='__main__':raise SystemExit(main())
