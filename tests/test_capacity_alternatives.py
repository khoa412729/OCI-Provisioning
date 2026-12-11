import unittest
from types import SimpleNamespace as NS
from capacity_alternatives import classify,OPTIONS
from engine import SHAPE

def row(status="AVAILABLE",count=1,shape=SHAPE,cfg=(1,6)):
    return NS(instance_shape=shape,instance_shape_config=NS(ocpus=cfg[0],memory_in_gbs=cfg[1]) if cfg else None,
              availability_status=status,available_count=count)
class TestAlternatives(unittest.TestCase):
    def test_allowlist(self): self.assertEqual(OPTIONS,(("A1_1_6",SHAPE,(1,6)),("E2_MICRO","VM.Standard.E2.1.Micro",None)))
    def test_available(self): self.assertEqual(classify([row()],SHAPE,(1,6)),"AVAILABLE")
    def test_out(self): self.assertEqual(classify([row("OUT_OF_HOST_CAPACITY",0)],SHAPE,(1,6)),"OUT_OF_HOST_CAPACITY")
    def test_mixed(self): self.assertEqual(classify([row("OUT_OF_HOST_CAPACITY",0),row()],SHAPE,(1,6)),"AVAILABLE")
    def test_empty(self): self.assertEqual(classify([],SHAPE,(1,6)),"UNKNOWN")
    def test_wrong_shape(self): self.assertEqual(classify([row(shape="other")],SHAPE,(1,6)),"UNKNOWN")
    def test_wrong_config(self): self.assertEqual(classify([row(cfg=(2,12))],SHAPE,(1,6)),"UNKNOWN")
    def test_unknown(self): self.assertEqual(classify([row("UNKNOWN")],SHAPE,(1,6)),"UNKNOWN")
    def test_conflict(self): self.assertEqual(classify([row(count=0)],SHAPE,(1,6)),"UNKNOWN")
    def test_conflict_out(self): self.assertEqual(classify([row("OUT_OF_HOST_CAPACITY",1)],SHAPE,(1,6)),"UNKNOWN")
    def test_bool_count(self): self.assertEqual(classify([row(count=True)],SHAPE,(1,6)),"UNKNOWN")
    def test_fixed(self): self.assertEqual(classify([row(shape="VM.Standard.E2.1.Micro",cfg=None)],"VM.Standard.E2.1.Micro",None),"AVAILABLE")
    def test_workflow_manual_guard(self):
        from pathlib import Path
        w=(Path(__file__).resolve().parents[1]/".github/workflows/capacity.yml").read_text()
        self.assertIn("default: false",w)
        self.assertIn("github.event_name == 'workflow_dispatch' && inputs.multi_shape == true",w)
        self.assertIn('if [ "$MULTI_SHAPE" = \'true\' ]; then',w)
