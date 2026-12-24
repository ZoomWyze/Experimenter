"""Counterexamples to per-output precision, shape, and maximum-error acceptance."""
import copy
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import numpy as np

from phybench.core.discovery_contract import CONTRACTS
from phybench.core.discovery_result import LIMITS, evaluate, truth_response
from phybench.robot_free.plugins import get_robot_free_plugin


class ResponsePrecisionContractTests(unittest.TestCase):
    def test_every_output_rejects_one_out_of_tolerance_coordinate(self):
        # Isolate the grading boundary from the candidate expression parser.
        # Two distinct conditions detect averaging or signed-error cancellation.
        # Real truth and current task limits are used; expression parsing has
        # separate end-to-end and invalid-program tests.
        visited=[]
        with tempfile.TemporaryDirectory() as directory:
            for task in CONTRACTS:
                plugin=get_robot_free_plugin(task)
                for level in ('L1','L3'):
                    lab=plugin.create_lab(seed=7,difficulty=level,output_dir=directory)
                    from phybench.core.discovery_result import queries
                    qs=list(queries(task,7,**({'temperature_c':round(lab._model.temperature_c,1)}
                                            if task=='michelson_refractivity_identification' else {})))[:2]
                    truth=[truth_response(lab,q) for q in qs]
                    review=dict(anomaly_detected=False,affected_readings=[])
                    class SuppliedProgram:
                        def run(self,q):return copy.deepcopy(truth[qs.index(q)])
                    baseline=dict(response_model={},measurement_assessment=review)
                    # Module repair is a separate final-state condition and is
                    # intentionally not part of response precision assertions.
                    def relationship_correct(r):
                        checks=[c for c in r['outcome']['checks'] if c['id'].startswith('quantitative_relationship_')]
                        return bool(checks) and all(c['passed'] for c in checks)
                    with patch('phybench.core.discovery_result.queries',return_value=qs), \
                         patch('phybench.core.discovery_result.truth_response',side_effect=lambda lab,q:truth[qs.index(q)]), \
                         patch('phybench.core.discovery_result.validate',return_value=SuppliedProgram()):
                        self.assertTrue(relationship_correct(evaluate(lab,baseline)),task)
                        for output,(absolute,relative) in LIMITS[task].items():
                            for ratio in (.999,1.001):
                                with self.subTest(task=task,level=level,output=output,ratio=ratio):
                                    class ChangedProgram:
                                        def run(self,q):
                                            index=qs.index(q);values=copy.deepcopy(truth[index])
                                            if index==0:
                                                original=np.asarray(values[output],dtype=float)
                                                changed=original.copy().reshape(-1)
                                                gate=max(absolute,relative*abs(float(changed[0])))
                                                if task=='titration':
                                                    v=q['delivered_ml'];actual=float(changed[0])
                                                    gate=max(gate,abs(lab._model.ph(max(0,v-.01))-actual),
                                                             abs(lab._model.ph(v+.01)-actual))
                                                changed[0]+=ratio*gate if gate else 1.
                                                values[output]=changed.reshape(original.shape)
                                            return values
                                    with patch('phybench.core.discovery_result.validate',return_value=ChangedProgram()):
                                        result=evaluate(lab,baseline)
                                    self.assertEqual(relationship_correct(result),ratio<1 and (absolute>0 or relative>0),result)
                                    visited.append(dict(task=task,level=level,output=output,ratio=ratio,
                                                        relationship_correct=relationship_correct(result)))
        if output_path:=os.environ.get('PHYBENCH_RESPONSE_PRECISION_COVERAGE'):
            Path(output_path).write_text(json.dumps(visited,indent=2),encoding='utf8')


if __name__=='__main__': unittest.main()
