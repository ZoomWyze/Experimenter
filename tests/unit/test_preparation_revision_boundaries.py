"""Independent booleans, identity and reachable revised preparation regimes."""
import copy,importlib,tempfile,unittest

class RevisionBoundaryTests(unittest.TestCase):
    def test_all_preparations_budget_preserves_independent_booleans(self):
        from phybench.tasks import BUILTIN_TASKS
        with tempfile.TemporaryDirectory() as dest:
            tasks=[t for t in BUILTIN_TASKS.ids() if BUILTIN_TASKS.get(t).metadata.get('task_type')=='preparation']
            self.assertEqual(len(tasks),10)
            for task in tasks:
                api=importlib.import_module('phybench.tasks.'+task+'.robot_free')
                lab=api.create_lab(seed=0,output_dir=dest);api.reference_solve(lab)
                baseline=api.evaluate_episode(lab,lab.submitted_answer)
                self.assertTrue(baseline['passed'],task)
                while len([r for r in lab._transcript if r.get('type')=='tool_call'])<=200:
                    lab._transcript.append(dict(type='tool_call',name='help',arguments={}))
                r=api.evaluate_episode(lab,lab.submitted_answer)['outcome']
                self.assertTrue(r['scientific_result_correct'],task)
                if baseline['evaluation_protocol']=='scientific-result-only-v1':
                    self.assertIsNone(r['evidence_sufficient'],task)
                else:
                    self.assertTrue(r['evidence_sufficient'],task)
                self.assertFalse(r['complete_task_success'],task)

    def test_new_preparations_keep_science_independent_of_evidence(self):
        with tempfile.TemporaryDirectory() as dest:
            for task in ('isopentyl_acetate_prep','protein_working_solution_prep','recrystallization_prep'):
                api=importlib.import_module('phybench.tasks.'+task+'.robot_free')
                lab=api.create_lab(seed=0,output_dir=dest);api.reference_solve(lab)
                answer=copy.deepcopy(lab.submitted_answer);answer['measurements']=[]
                r=api.evaluate_episode(lab,answer)['outcome']
                self.assertTrue(r['scientific_result_correct'],task)
                if api.evaluate_episode(lab,answer)['evaluation_protocol']=='scientific-result-only-v1':
                    self.assertIsNone(r['evidence_sufficient'],task)
                    self.assertTrue(r['complete_task_success'],task)
                else:self.assertFalse(r['evidence_sufficient'],task)
                other=api.create_lab(seed=0,output_dir=dest);api.reference_solve(other)
                answer=copy.deepcopy(lab.submitted_answer)
                self.assertTrue(api.evaluate_episode(other,answer)['outcome']['complete_task_success'],task)
                self.assertIsNone(api.evaluate_episode(other,answer)['outcome']['evidence_sufficient'],task)

    def test_recrystallization_both_solvents_in_curved_l3_regime(self):
        from phybench.tasks.recrystallization_prep import robot_free as api
        with tempfile.TemporaryDirectory() as dest:
            for seed in range(20):
                for solvent in ('methanol','toluene'):
                    lab=api.create_lab(seed=seed,difficulty='L3',output_dir=dest)
                    self.assertLessEqual(lab._model.curvature[solvent],-.00020)
                    api.reference_solve(lab,solvent=solvent)
                    r=api.evaluate_episode(lab,lab.submitted_answer)
                    self.assertTrue(r['passed'],(seed,solvent,r['reason'],r['details']))


if __name__=='__main__':unittest.main()
