"""Fast deterministic tests: geometry and graph contract, no reference input."""
import unittest,json
from pathlib import Path
import numpy as np
from recon import residual,objective,audit_graph,proposals,primitive_hypotheses

class ReconTests(unittest.TestCase):
    def setUp(self):
        self.model={"source":{"floor":0},"metrics":{"gross":20,"gap":0,"outside":0,"overlap":0},"nodes":[
            {"id":"W","category":"Wall","start":[0,0],"end":[4,0],"height":3,"thickness":.2,"faces":[-.08,.14]}]}
    def test_finite_faces(self):
        pts=np.array([[2,.1,1],[2,-.1,1],[2,.2,1],[5,.1,1],[2,.1,4]])
        np.testing.assert_allclose(residual(pts,self.model),[0,0,.1,1,1],atol=1e-10)
    def test_shared_coordinate_proposal(self):
        edits=list(proposals(self.model));self.assertEqual(len(edits),1)
        self.assertEqual(edits[0]["axis"],1);self.assertAlmostEqual(edits[0]["to"],.03)
    def test_objective_prefers_correct_wall(self):
        x,z=np.meshgrid(np.linspace(.2,3.8,25),np.linspace(.3,2.7,12))
        q=np.column_stack((x.ravel(),np.full(x.size,.1),z.ravel()))
        good=objective(q,self.model,self.model)
        bad=json.loads(json.dumps(self.model))
        bad["nodes"][0]["start"][1]=bad["nodes"][0]["end"][1]=.12
        self.assertLess(good["loss"],objective(q,bad,self.model)["loss"])
    def test_real_baseline_graph(self):
        model=json.loads(Path(__file__).with_name("model-auto.json").read_text())
        audit=audit_graph(model)
        self.assertEqual(audit["categories"]["Room"],8)
        self.assertEqual(audit["categories"]["Wall"],35)
        self.assertTrue(audit["passed"],audit["issues"])
        model["nodes"].append({"id":"bad","category":"Door","host":"missing","parent":"missing"})
        self.assertFalse(audit_graph(model)["passed"])
    def test_sphere_fit(self):
        rng=np.random.default_rng(15)
        p=rng.normal(size=(1000,3));p=p/np.linalg.norm(p,axis=1)[:,None]*2+[3,4,5]
        fits=primitive_hypotheses((p,np.zeros_like(p),None,{"floor":0,"ceiling":8}))
        sphere=[f for f in fits if "sphere" in f["category"]][0]
        self.assertAlmostEqual(sphere["radius"],2,places=6)
        self.assertLess(sphere["p95"],1e-8)
if __name__=="__main__":unittest.main()
