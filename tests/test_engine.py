import unittest
from engine import evaluate,analysis,route
def m(v,u=0):return {"value":v,"uncertainty":u,"verified":True,"evidence":"Tape check"}
class Rules(unittest.TestCase):
    def test_unknown_without_evidence(self):
        self.assertEqual(evaluate({"entrance":{"value":1000,"verified":True}})[0]["status"],"unknown")
    def test_uncertainty_boundary(self):
        self.assertEqual(evaluate({"entrance":m(900,10)})[0]["status"],"unknown")
    def test_fail_and_pass(self):
        self.assertEqual(evaluate({"entrance":m(800,5)})[0]["status"],"fail")
        self.assertEqual(evaluate({"entrance":m(1000,5)})[0]["status"],"pass")
    def test_route(self):
        a=analysis({"entrance":m(1020),"ramp":m(13),"corridor":m(1000),"toilet":m(1300),"threshold":m(28)})
        self.assertFalse(a["route"]["reachable"])
        self.assertTrue(route(a["findings"],["threshold","corridor"])["reachable"])
        self.assertFalse(route(a["findings"],["threshold","corridor"],"toilet")["reachable"])
        self.assertTrue(route(a["findings"],["threshold","corridor","toilet"],"toilet")["reachable"])
    def test_unknown_not_pass(self):self.assertEqual(analysis({})["coverage"],0)
if __name__=="__main__":unittest.main()
