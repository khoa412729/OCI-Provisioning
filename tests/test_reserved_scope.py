import unittest
from types import SimpleNamespace
from engine import OCI, Blocked, REGION, verify_scope_variables

class ReservedScopeTests(unittest.TestCase):
    def setUp(self):
        self.root='ocid1.tenancy.oc1..test'
        self.target='ocid1.compartment.oc1..test'
        self.good={'compartment_ocid':self.target,'tenancy_ocid':self.root,'region':REGION}
    def test_exact_live_scope(self):
        verify_scope_variables(self.good,self.root,self.target)
    def test_reject_missing_extra_or_changed_scope(self):
        for bad in [None, {}, {'region':REGION}, dict(self.good,region='us-ashburn-1'),dict(self.good,compartment_ocid='other'),dict(self.good,compartment_ocid=self.root),dict(self.good,tenancy_ocid='other'),dict(self.good,ocpus='4')]:
            with self.subTest(bad=bad),self.assertRaises(Blocked):
                verify_scope_variables(bad,self.root,self.target)
    def test_log_response_shapes(self):
        for data in ['Plan: 1 to add, 0 to change, 0 to destroy.',b'hello',SimpleNamespace(content=b'hello')]:
            client=OCI.__new__(OCI)
            client.rm=SimpleNamespace(get_job_logs_content=lambda job:SimpleNamespace(data=data))
            self.assertEqual(client.log('test'),data if isinstance(data,str) else 'hello')
    def test_reject_unknown_log_shape(self):
        client=OCI.__new__(OCI)
        client.rm=SimpleNamespace(get_job_logs_content=lambda job:SimpleNamespace(data=None))
        with self.assertRaises(AttributeError):
            client.log('test')
