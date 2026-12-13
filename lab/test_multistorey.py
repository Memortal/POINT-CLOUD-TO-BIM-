import unittest
from multistorey import merge_levels
class MergeTest(unittest.TestCase):
    def test_namespaces_and_unresolved(self):
        model={"nodes":[{"id":"Project","category":"Project","parent":None},{"id":"Site","category":"Site","parent":"Project"},{"id":"Building","category":"Building","parent":"Site"},{"id":"L1","category":"Level","parent":"Building","level":"L1","elevation":0},{"id":"R1","category":"Room","parent":"L1","level":"L1","connected":[]},{"id":"W1","category":"Wall","parent":"L1","level":"L1","rooms":["R1"]},{"id":"O1","category":"Door","parent":"W1","host":"W1","level":"L1","rooms":["R1"]}]}
        g=merge_levels([{"model":model},{"floor":3,"ceiling":6,"error":"missing evidence"},{"model":model}],{})
        d={n["id"]:n for n in g["nodes"]}
        self.assertEqual(d["L01/O1"]["host"],"L01/W1")
        self.assertEqual(d["L03/W1"]["rooms"],["L03/R1"])
        self.assertEqual(d["L02"]["status"],"unresolved")
        self.assertEqual(len(g["unresolved"]),1)
if __name__=="__main__":unittest.main()
