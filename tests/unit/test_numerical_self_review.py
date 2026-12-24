"""Agent advisory review never sees experiment internals or executes proposed calls."""
import json
import unittest
from types import SimpleNamespace

from tools.evaluation.numerical_self_review import POLICY,public_history,review_proposal,public_prediction_checks

class FakeAgent:
    model='test-model'
    tool_requests=0
    task=SimpleNamespace(tools=({'name':'submit','parameters':{'properties':{'result':{'type':'number'}}}},))
    def __init__(self,review=None):
        self.history=[{'role':'user','content':'Public task'},
            {'type':'reasoning','encrypted_content':'PRIVATE_PROVIDER_REASONING'},
            {'type':'function_call','name':'read','call_id':'1','arguments':'{}'},
            {'type':'function_call_output','call_id':'1','output':'{"readings":[1,2]}'}]
        self.events=[];self.invocations=0;self.payload=None
        def create(inputs,**kwargs):
            self.payload=(inputs,kwargs)
            text=review if review is not None else json.dumps(dict(issues=[],suggested_actions=[],ready_from_public_information=True))
            return {'id':'review','output':[{'type':'message','content':[{'type':'output_text','text':text}]}]}
        self.client=SimpleNamespace(create=create,supports_request_audit=False)
    @property
    def lab(self):raise AssertionError('Private lab must never be inspected')
    def _instructions(self):return 'Public task, contract and neutral analysis policy'
    def emit(self,kind,payload):self.events.append((kind,payload))
    def _emit_model_response(self,response,output,**kwargs):self.emit('model_response',dict(response_id=response.get('id'),**kwargs))
    def _check_benchmark_identity(self):pass
    def _request_model(self,**kwargs):
        self.invocations+=1
        return {'id':'decision','output':[{'type':'function_call','name':'submit','arguments':'{"result":3}'}]}

class NumericalSelfReviewTests(unittest.TestCase):
    proposal={'id':'proposal','output':[{'type':'function_call','name':'submit','arguments':'{"result":3}'}]}
    def review(self,agent):
        return review_proposal(agent,self.proposal,tools=agent.task.tools,tool_choice='auto',round_index=1,phase='decision')
    def test_zero_sampling_answer_is_not_blocked_or_changed(self):
        agent=FakeAgent();out=self.review(agent)
        self.assertEqual(out['output'][0]['arguments'],'{"result":3}')
        self.assertEqual(agent.tool_requests,0)
        self.assertEqual(agent.invocations,1)
        self.assertEqual(agent._public_review_count,1)
    def test_reviewer_gets_public_data_only_and_no_tools(self):
        agent=FakeAgent();self.review(agent)
        text=json.dumps(agent.payload)
        self.assertNotIn('PRIVATE_PROVIDER_REASONING',text)
        self.assertEqual(agent.payload[1]['tools'],[])
        self.assertEqual(agent.payload[1]['tool_choice'],'none')
        self.assertIn('readings',text)
    def test_real_transport_audit_accepts_review_and_followup_inputs(self):
        from phybench.agent.openai_responses import request_audit
        agent=FakeAgent();self.review(agent)
        for inputs in (agent.payload[0],agent.history[-1:]):
            body=json.dumps({'input':inputs}).encode()
            audit=request_audit(body,inputs,inputs,'responses')
            self.assertEqual(audit['image_count'],0)
        self.assertIn('Proposed submission',agent.history[-1]['content'][0]['text'])
    def test_invalid_review_does_not_duplicate_original_response(self):
        agent=FakeAgent('not JSON');out=self.review(agent)
        self.assertEqual(out['id'],'decision')
        self.assertEqual(sum(k=='model_response' and v.get('response_id')=='proposal' for k,v in agent.events),1)
    def test_transport_failure_is_advisory_and_does_not_replay_proposal(self):
        agent=FakeAgent()
        def unavailable(*args,**kwargs):raise TimeoutError('timeout')
        agent.client.create=unavailable
        self.assertEqual(self.review(agent)['id'],'decision')
        self.assertEqual(agent.invocations,1)
        self.assertEqual(agent.tool_requests,0)
        self.assertTrue(any(k=='numerical_self_review_unavailable' for k,v in agent.events))
    def test_programming_errors_are_not_silently_hidden(self):
        agent=FakeAgent()
        def broken(*args,**kwargs):raise AttributeError('programming error')
        agent.client.create=broken
        with self.assertRaises(AttributeError):self.review(agent)
    def test_computed_comparisons_use_public_rows_without_lab_or_grading(self):
        history=[{'type':'function_call_output','output':json.dumps({'success':True,'observation':{
            'model_inputs':'x','model_outputs':{'y':'mV'}}})},
            {'type':'function_call_output','output':json.dumps({'success':True,'observation':{
            'readings':[{'instrument':'x','value':2},{'instrument':'y','value':7}]}})}]
        calls=[{'arguments':json.dumps({'response_model':{'outputs':{'y':'2*x'}}})}]
        check=public_prediction_checks(history,calls)
        self.assertEqual(check['comparisons'][0]['predicted_minus_displayed'],-3)
        self.assertNotIn('passed',check)
        self.assertNotIn('tolerance',json.dumps(check))
    def test_computed_comparisons_do_not_guess_field_aliases(self):
        history=[{'type':'function_call_output','output':json.dumps({'success':True,'observation':{
            'model_inputs':'x','model_outputs':{'y':'mV'},'settings':{'x_alias':2},
            'readings':[{'instrument':'y','value':7}]}})}]
        self.assertEqual(public_prediction_checks(history,[{'arguments':{'response_model':{'outputs':{'y':'x'}}}}])['comparisons'],[])
    def test_computed_comparisons_never_merge_different_events(self):
        history=[{'type':'function_call_output','output':json.dumps({'success':True,'observation':{
            'model_inputs':'x','model_outputs':{'y':'mV'},'readings':[
                {'instrument':'x','value':2,'event_id':'a'},
                {'instrument':'y','value':7,'event_id':'b'}]}})}]
        calls=[{'arguments':{'response_model':{'outputs':{'y':'2*x'}}}}]
        self.assertEqual(public_prediction_checks(history,calls)['comparisons'],[])
    def test_review_cap_is_not_a_scientific_retrial(self):
        agent=FakeAgent();agent._public_review_count=POLICY['max_reviews']
        self.assertIs(self.review(agent),self.proposal)
        self.assertIsNone(agent.payload)
    def test_default_decision_phase_triggers_review(self):
        agent=FakeAgent()
        review_proposal(agent,self.proposal,tools=agent.task.tools,tool_choice='auto',round_index=1,phase=None)
        self.assertEqual(agent._public_review_count,1)
    def test_no_review_for_other_tool_or_final_summary(self):
        agent=FakeAgent()
        p={'output':[{'type':'function_call','name':'help','arguments':'{}'}]}
        self.assertIs(review_proposal(agent,p,tools=agent.task.tools,tool_choice='auto',round_index=1,phase='decision'),p)
        self.assertIs(review_proposal(agent,self.proposal,tools=[],tool_choice='none',round_index=1,phase='final_summary'),self.proposal)
        self.assertIsNone(agent.payload)

if __name__=='__main__':unittest.main()
