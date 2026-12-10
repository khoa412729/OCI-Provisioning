import unittest
from unittest.mock import Mock,patch
from types import SimpleNamespace as N
from engine import Blocked,check_approval
from test_engine import approval,NOW,STACK,START
from test_plan_audit import example
from plan_audit import inspect
class BootTests(unittest.TestCase):
    def test_exact(self): check_approval(approval(),NOW,STACK,START)
    def test_wrong_sizes(self):
        for x in (0,1,49,51,50.0,True,'50'):
            with self.subTest(x=x),self.assertRaisesRegex(Blocked,'BOOT_SIZE'):
                check_approval(dict(approval(),boot_gb=x),NOW,STACK,START)
    def facts(self,size,vpu='10'):
        doc=example()
        src=doc['resource_changes'][0]['change']['after']['source_details'][0]
        src.update(boot_volume_size_in_gbs=size,boot_volume_vpus_per_gb=vpu)
        c=Mock();c.target_compartment.return_value='root';c.ad='ad'
        c.rm.get_job_tf_plan.return_value=N(data=doc)
        with patch('plan_audit.source',return_value='subnet_id = "sub"\nsource_id = "image"'),patch('plan_audit.audit'):
            return inspect(c,'stack','plan')
    def test_plan_exact(self): self.assertTrue(self.facts('50')['boot_explicitly_verified'])
    def test_plan_small(self):
        with self.assertRaisesRegex(Blocked,'PLAN_JSON_BOOT_SIZE'): self.facts('49')
    def test_unknown(self): self.assertFalse(self.facts(None)['boot_explicitly_verified'])
    def test_wrong_vpu(self):
        with self.assertRaisesRegex(Blocked,'PLAN_JSON_VPU'): self.facts('50','20')
