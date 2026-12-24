"""Optional agent-side review using only the public conversation and proposed answer.

No lab object, evaluator, truth, private configuration or reference solution is
passed to the reviewing request. Its advice cannot accept/reject a submission.
"""
from __future__ import annotations

import copy
import json
import math

def public_prediction_checks(history, submissions):
    """Raw arithmetic comparisons only when public field names match exactly.

    No inferred units/aliases, hidden conditions, thresholds or correctness verdict.
    This is a check on the agent's own acquired data, not a new measurement.
    """
    from phybench.core.response_expression import Program
    contract=None;observations=[]
    for item in public_history(history):
        if item.get('type')!='function_call_output':continue
        reply=item.get('output')
        if isinstance(reply,str):
            try:reply=json.loads(reply)
            except (ValueError,TypeError):continue
        if not isinstance(reply,dict) or not reply.get('success'):continue
        obs=reply.get('observation',{})
        if not isinstance(obs,dict):continue
        if isinstance(obs.get('model_inputs'),str) and isinstance(obs.get('model_outputs'),dict):contract=obs
        if isinstance(obs.get('readings'),list):observations.append(obs)
    if contract is None:return {'status':'no_exact_public_contract','comparisons':[]}
    names=tuple(x.strip() for x in contract['model_inputs'].split(','))
    if not names or any(not x.isidentifier() for x in names):return {'status':'non_scalar_contract','comparisons':[]}
    comparisons=[]
    for call in submissions:
        args=call.get('arguments',{})
        if isinstance(args,str):
            try:args=json.loads(args)
            except (ValueError,TypeError):continue
        if not isinstance(args,dict) or not isinstance(args.get('response_model'),dict):continue
        try:program=Program(args['response_model'],names)
        except (ValueError,TypeError):continue
        for obs in observations:
            event_ids={str(row['event_id']) for row in obs['readings']
                       if isinstance(row,dict) and row.get('event_id') is not None}
            if len(event_ids)>1:continue
            values={k:v for k,v in obs.items() if type(v) in (int,float)}
            for row in obs['readings']:
                if isinstance(row,dict) and isinstance(row.get('instrument'),str) and type(row.get('value')) in (int,float):
                    values[row['instrument']]=row['value']
            if not all(k in values for k in names):continue
            inputs={k:values[k] for k in names}
            try:
                predicted=program.run(inputs)
                for key in contract['model_outputs']:
                    if key not in values or key not in predicted:continue
                    value=float(predicted[key])
                    if not math.isfinite(value):continue
                    comparisons.append(dict(inputs=inputs,output=key,observed=values[key],predicted=value,
                                            predicted_minus_displayed=value-values[key]))
            except (ValueError,TypeError,ArithmeticError,IndexError):
                comparisons.append(dict(inputs=inputs,calculation_error=True))
    # Bounded report includes both large discrepancies and ordinary conditions;
    # no private scale or acceptance boundary enters this ranking.
    return {'status':'raw_public_arithmetic_only','comparison_count':len(comparisons),
            'comparisons':comparisons[:8]+sorted(comparisons[8:],key=lambda r:abs(r.get('predicted_minus_displayed',0)),reverse=True)[:16],
            'interpretation':'Raw differences are not grading results. Account for display resolution and possible individual faults.'}

REVIEW_INSTRUCTIONS = """You are reviewing a proposed final laboratory result using only the
public task, tool contracts and acquired observations supplied in this request.
Give a concise scientific check, not private chain-of-thought. Identify any explicit
contradiction with acquired observations, calculation mistake, ignored declared input,
or missing required result field. A scientific relationship should address the stated
observable domain; a local list of readings may or may not suffice for that goal.
Separate possible model inadequacy from an unreliable individual reading. State what
the supplied evidence does and does not establish. Suggest a useful next action only
when warranted by an identified gap. Do not invent measurements, specimen parameters,
grading tolerances, hidden laws or evaluator results. Correct answers do not require
any minimum sampling count or specific experimental procedure. If nothing concrete is
wrong, say so. Your review is advisory: the experimental agent makes the final choice.
Return only JSON with fields issues (array of strings), suggested_actions (array of
strings), and ready_from_public_information (boolean)."""

POLICY = {
    'version': 'public-candidate-self-review-v1',
    'max_reviews': 2,
    'review_source': 'public instructions, published schemas, actual public tool outputs, proposed final call',
    'reviewer': 'same configured model and response-token cap; no tools or private experiment access',
    'trigger': 'proposed submit before execution; not conditioned on seed or difficulty',
    'acceptance_effect': 'none; first valid submission still freezes normally',
    'extra_compute': 'at most two advisory model requests plus two subsequent decision requests',
    'review_transport_failure': 'record unavailable advice and continue to the next decision; do not replay the proposal',
}


def public_history(history):
    """Never send provider reasoning blocks to the independent reviewer."""
    rows=[]
    for item in history:
        kind=item.get('type')
        if kind in ('function_call','function_call_output'):
            rows.append(copy.deepcopy(item))
        elif item.get('role') in ('user','assistant') and kind!='reasoning':
            content=item.get('content')
            if isinstance(content,str):
                rows.append({'role':item['role'],'content':content})
            elif isinstance(content,list):
                kept=[copy.deepcopy(p) for p in content if p.get('type') in ('input_text','output_text')]
                if kept:rows.append({'role':item['role'],'content':kept})
    return rows


def review_proposal(agent,response,*,tools,tool_choice,round_index,phase):
    if phase not in (None,'decision') or getattr(agent,'_inside_public_review',False):
        return response
    if getattr(agent,'_public_review_count',0)>=POLICY['max_reviews']:
        return response
    calls=[item for item in response.get('output',[]) if item.get('type')=='function_call']
    submissions=[item for item in calls if item.get('name')=='submit']
    if not submissions:
        return response
    count=getattr(agent,'_public_review_count',0)+1
    agent._public_review_count=count
    agent._emit_model_response(response,response.get('output',[]),round_index=round_index,phase=phase or 'decision')
    arithmetic_check = (
        public_prediction_checks(agent.history, submissions)
        if getattr(agent, 'computed_public_review', False)
        else None
    )
    inputs=[{'role':'user','content':[{'type':'input_text','text':json.dumps({
        'public_task_instructions':agent._instructions(),
        'public_tool_schemas':list(agent.task.tools),
        'public_conversation':public_history(agent.history),
        'proposed_submission':[{'name':c['name'],'arguments':c.get('arguments')} for c in submissions],
        **({'public_arithmetic_check': arithmetic_check} if arithmetic_check is not None else {}),
    },ensure_ascii=False,separators=(',',':'))}]}]
    audit=dict(model=agent.model,phase='numerical_self_review',round=round_index,
               tool_names=[],tool_choice='none',review_number=count,public_input=inputs,
               audit_scope='finalized_request' if getattr(agent.client,'supports_request_audit',False) else 'caller_history_only')
    kwargs=dict(instructions=REVIEW_INSTRUCTIONS,tools=[],tool_choice='none')
    if getattr(agent.client,'supports_request_audit',False):
        kwargs['on_request']=lambda transport:agent.emit('model_request',{**audit,'transport':transport})
    else:
        agent.emit('model_request',audit)
    agent._check_benchmark_identity()
    try:
        review=agent.client.create(inputs,**kwargs)
    except Exception as exc:
        from phybench.studio.retry_policy import transient_error, malformed_response
        if not (transient_error(exc) or malformed_response(exc)):
            raise
        agent.emit('numerical_self_review_unavailable',{'review_number':count,
            'reason':'transport_or_response_format','proposal_executed':False})
        text=''
    else:
        agent._emit_model_response(review,review.get('output',[]),round_index=round_index,phase='numerical_self_review')
        text='\n'.join(part.get('text','') for item in review.get('output',[])
                       if item.get('type')=='message' for part in item.get('content',[])
                       if part.get('type')=='output_text').strip()
    try:
        value=json.loads(text)
        if (not isinstance(value,dict) or set(value)!={'issues','suggested_actions','ready_from_public_information'}
                or not isinstance(value['issues'],list) or not isinstance(value['suggested_actions'],list)
                or not all(isinstance(x,str) for x in value['issues']+value['suggested_actions'])
                or type(value['ready_from_public_information']) is not bool):
            raise ValueError('malformed review')
    except (ValueError,TypeError):
        agent.emit('numerical_self_review_format_error',{'review_number':count})
        value={'issues':[], 'suggested_actions':[], 'ready_from_public_information':False,
               'review_unavailable':True}
    agent.history.append({'role':'user','content':[{'type':'input_text','text':
        'Advisory review of your proposed submission, based only on the public task and observations. '
        'The proposal has not been executed. You may investigate further, revise it, or submit it unchanged. '
        'No minimum sampling or review requirement is added. Remaining function requests: '
        +str(max(0,200-agent.tool_requests))+'. Proposed submission: '
        +json.dumps([{'name':c['name'],'arguments':c.get('arguments')} for c in submissions],ensure_ascii=False)
        +'. Review: '+json.dumps(value,ensure_ascii=False)}]})
    if arithmetic_check is not None:
        agent.history[-1]['content'][0]['text']+=' Public arithmetic check: '+json.dumps(arithmetic_check,ensure_ascii=False)
    agent.emit('numerical_self_review',{'review_number':count,'review':value,'proposal_executed':False})
    agent._inside_public_review=True
    try:
        return agent._request_model(tools=tools,tool_choice=tool_choice,round_index=round_index,phase=phase)
    finally:
        agent._inside_public_review=False
