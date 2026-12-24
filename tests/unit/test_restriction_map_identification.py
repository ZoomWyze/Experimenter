"""Scientific and evidence regressions for restriction-map identification."""
import copy,tempfile,unittest
from pathlib import Path
from phybench.tasks.restriction_map_identification.model import Fragment,circular_digest,redigest,partial_redigest,spectrum,canonical,RestrictionModel,resolved_spectrum
from phybench.tasks.restriction_map_identification.inverse import reconstruct
from phybench.tasks.restriction_map_identification.robot_free import create_lab,reference_solve,evaluate_episode
class RestrictionScienceTests(unittest.TestCase):
    def test_unresolved_peaks_merge_and_conserve_signal(self):
        import math
        fs=[Fragment(1000,(),(),10),Fragment(1010,(),(),30),Fragment(2000,(),(),20)]
        peaks=resolved_spectrum(fs,lambda x:85-18*math.log10(x/100))
        self.assertEqual(len(peaks),2)
        self.assertAlmostEqual(sum(m for g,m in peaks),60)
        self.assertAlmostEqual(peaks[0][0],math.exp((10*math.log(1000)+30*math.log(1010))/40))
    def test_recovery_retains_all_unresolved_species(self):
        with tempfile.TemporaryDirectory() as d:
            l=create_lab(seed=0,output_dir=Path(d));l.state_hypothesis('Recover an unresolved mixed band.')
            fs=[Fragment(1000,(400,),(),10),Fragment(1010,(),(500,),30)]
            l.lanes['0']=dict(fragments=fs.copy(),source='0',ran=True)
            center=sum(l._model.distance(f.length)*f.mass_ng for f in fs)/40
            self.assertTrue(l.select_band('0',center)['success'])
            response=l.recover_band();self.assertTrue(response['success'])
            self.assertEqual(len(l.tubes[response['observation']['tube']]['parent']),2)
            self.assertEqual(l.lanes['0']['fragments'],[])
    def test_complete_digest_ambiguity_and_parent_resolution(self):
        maps=[((0,2),(1,4,9)),((0,2),(3,6,11))]
        for e in ['A','B','AB']:self.assertEqual(spectrum(circular_digest(12,*maps[0],e)),spectrum(circular_digest(12,*maps[1],e)))
        results=[spectrum(redigest([f for f in circular_digest(12,*m,'A') if f.length==2],'B')) for m in maps]
        self.assertNotEqual(results[0],results[1]);self.assertNotEqual(canonical(12,*maps[0]),canonical(12,*maps[1]))
    def test_partial_digest_conserves_mass_and_retains_species(self):
        f=circular_digest(12,(0,2),(1,4,9),'A');p=partial_redigest(f,'B')
        self.assertAlmostEqual(sum(x.mass_ng for x in p),500);self.assertGreater(len(p),len(f))
    def test_random_structures_are_ambiguous_but_not_a_renamed_catalogue(self):
        keys=set()
        for seed in range(20):
            m=RestrictionModel(seed,'L1');sizes=[[round(f.length/m.scale_bp) for f in m.digest(e)] for e in ['A','B','AB']];c=reconstruct(96,*sizes)
            self.assertGreater(len(c),1);self.assertIn(canonical(96,m.a,m.b),c);keys.add(canonical(96,m.a,m.b))
        self.assertGreater(len(keys),15)
    def test_sample_cannot_be_loaded_twice(self):
        with tempfile.TemporaryDirectory() as d:
            l=create_lab(seed=0,output_dir=Path(d));l.state_hypothesis('Test sample accounting');t=l.take_aliquot()['observation']['tube'];l.add_enzyme(t,'A');l.incubate(t);self.assertTrue(l.load_lane(t)['success']);self.assertFalse(l.load_lane(t)['success'])
    def test_missing_parent_evidence_and_wrong_map_fail(self):
        with tempfile.TemporaryDirectory() as d:
            l=create_lab(seed=0,output_dir=Path(d));a=reference_solve(l);self.assertTrue(evaluate_episode(l,a)['passed'])
            b=copy.deepcopy(a);b['sites_b_bp'][0]+=1000;self.assertFalse(evaluate_episode(l,b)['passed'])
            b=copy.deepcopy(a);b['measurements']=[];self.assertFalse(evaluate_episode(l,b)['passed'])
if __name__=='__main__':unittest.main()
