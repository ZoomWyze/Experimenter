"""Public adapters and report consumers preserve independent boolean meaning."""
import importlib,json,shutil,subprocess,tempfile,unittest
from pathlib import Path
from phybench.robot_free.dashboard import build_dashboard
from phybench.tasks import BUILTIN_TASKS
from phybench.robot_free.plugins import get_robot_free_plugin
from phybench.studio.catalog import TASKS,system_instructions_for
from tools.evaluation.run_numerical_model import numeric_task


class DiagnosisConsumerTests(unittest.TestCase):
    def test_scientific_prompt_and_submit_contract_match_both_tracks(self):
        for name in BUILTIN_TASKS.ids():
            task=BUILTIN_TASKS.get(name)
            if task.metadata.get('task_type')!='diagnosis':continue
            with self.subTest(task=name),tempfile.TemporaryDirectory() as d:
                lab=get_robot_free_plugin(name).create_lab(seed=43,output_dir=d)
                numerical=numeric_task(name,lab);visual=TASKS[name]
                self.assertEqual(numerical.task_prompt,visual.task_prompt)
                self.assertEqual(visual.task_prompt,TASKS[name].task_prompt)
                self.assertNotIn('Public evidence contract:',visual.task_prompt)
                self.assertEqual(system_instructions_for(numerical),system_instructions_for(visual))
                self.assertNotIn('weighted',system_instructions_for(numerical))
                submit=lambda t:next(x for x in t.tools if x['name']=='submit')['parameters']
                self.assertEqual(submit(numerical),submit(visual))

    def test_dashboard_reads_boolean_and_historical_weighted_results(self):
        cases=[{'task':'diagnosis','evaluation_protocol':'scientific-outcome-v1','passed':False,
                'outcome':{'scientific_result_correct':True,'evidence_sufficient':False,'checks':[],
                           'evidence_checks':[{'id':'new_flow','passed':False,'detail':'New flow observation missing'}]}},
               {'task':'legacy','passed':False,'score':.9,'score_components':{'evidence_design':.9},
                'hard_gates':[{'id':'legacy_gate','passed':False,'name':'Required old gate'}]}]
        for case in cases:
            with tempfile.TemporaryDirectory() as d:
                p=Path(d);(p/'result.json').write_text(json.dumps(case),encoding='utf-8')
                (p/'full_result.json').write_text('{"transcript":[]}',encoding='utf-8')
                page=build_dashboard(p).read_text(encoding='utf-8')
                self.assertIn('FAIL',page)
                if case['task']=='diagnosis':
                    self.assertIn('Scientific result correct: True; evidence sufficient: False',page)
                    self.assertIn('New flow observation missing',page)
                    self.assertNotIn('overall score',page)
                else:
                    self.assertIn('Required old gate',page)
                    self.assertIn('overall score',page)

    @unittest.skipUnless(shutil.which('node'),'Node.js required for static renderer execution')
    def test_studio_renderer_separates_evidence_and_preserves_legacy(self):
        source=Path('src/phybench/studio/static/index.html').read_text(encoding='utf-8')
        chunk=source[source.index('    const scoreLabels ='):source.index('    async function openEvaluation()')]
        script='''const assert=require('node:assert/strict');
const nodes={};const el=id=>nodes[id]||(nodes[id]={});
const esc=v=>String(v);const pretty=v=>JSON.stringify(v);const state={};
'''+chunk+'''
for(const [science,evidence] of [[true,false],[false,true]]){
renderEvaluation({evaluation_protocol:'scientific-outcome-v1',passed:false,
score_components:{conclusion:1},score_weights:{conclusion:1},
outcome:{scientific_result_correct:science,evidence_sufficient:evidence,checks:[],
evidence_checks:[{id:'new_flow',passed:evidence,detail:'fresh flow'}]}});
const page=nodes.evaluationBody.innerHTML;
assert(page.includes('new_flow'));assert(page.includes('科学结果正确'));assert(page.includes('证据充分'));
assert(!page.includes('加权评分构成'));assert(!page.includes('70 分'));
}
renderEvaluation({passed:false,score:.9,score_components:{conclusion:.9},score_weights:{conclusion:1},
hard_gates:[{id:'legacy_gate',passed:false,kind:'outcome',name:'Old required gate'}]});
assert(nodes.evaluationBody.innerHTML.includes('Old required gate'));
assert(nodes.evaluationBody.innerHTML.includes('加权评分构成'));
console.log('boolean and historical renderer cases passed');
'''
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'render-check.cjs';path.write_text(script,encoding='utf-8')
            result=subprocess.run(['node',str(path)],capture_output=True,text=True,encoding='utf-8')
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
