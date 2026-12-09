import unittest
from engine import Blocked
from plan_audit import safe_plan_facts,numeric

def example():
    return {'resource_changes':[{'address':'oci_core_instance.generated_oci_core_instance',
        'mode':'managed','type':'oci_core_instance','change':{'actions':['create'],'before':None,'after':{
        'display_name':'ai-runtime-01','shape':'VM.Standard.A1.Flex','compartment_id':'root',
        'availability_domain':'ad','shape_config':[{'ocpus':2,'memory_in_gbs':12}],
        'create_vnic_details':[{'subnet_id':'sub','assign_public_ip':True,'nsg_ids':[]}],
        'source_details':[{'source_id':'image','source_type':'image','boot_volume_size_in_gbs':'50','boot_volume_vpus_per_gb':'10'}]}}}]}

class PlanAuditTests(unittest.TestCase):
    def test_exact(self):
        f=safe_plan_facts(example(),'root','ad','sub','image')
        self.assertEqual((f['ocpu'],f['ram_gb'],f['boot_gb'],f['vpu_per_gb']),(2,12,50,10))
        self.assertTrue(f['image_match'])
    def test_additional_resource(self):
        d=example();d['resource_changes']*=2
        with self.assertRaises(Blocked): safe_plan_facts(d,'root','ad','sub','image')
    def test_replace(self):
        d=example();d['resource_changes'][0]['change']['actions']=['delete','create']
        with self.assertRaises(Blocked): safe_plan_facts(d,'root','ad','sub','image')
    def test_unknown_defaults(self):
        d=example();d['resource_changes'][0]['change']['after']['source_details'][0].pop('boot_volume_size_in_gbs')
        self.assertIsNone(safe_plan_facts(d,'root','ad','sub','image')['boot_gb'])
    def test_numeric(self):
        self.assertIsNone(numeric(True))
        self.assertIsNone(numeric(float('nan')))
        self.assertEqual(numeric('50'),50)
