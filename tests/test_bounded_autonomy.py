import unittest
import json
from datetime import datetime,timedelta,timezone
from types import SimpleNamespace as N
from unittest.mock import Mock,patch
from engine import Blocked,APPROVED_TF,REGION
from bounded_autonomy import network_scope_ok,check_plan_approval,plan_only,OWNER_GATES

NOW=datetime(2026,12,9,4,tzinfo=timezone.utc)
START=NOW-timedelta(hours=2)
STACK='ocid1.ormstack.oc1.ap-singapore-1.test'
LOG='# oci_core_instance.generated_oci_core_instance will be created\nPlan: 1 to add, 0 to change, 0 to destroy.'
def network():
    return {'public_ip_prohibited':False,'default_ipv4_route_to_enabled_gateway':True,'nsg_source':'ABSENT_IN_PINNED_SOURCE',
            'ingress_rules':[{'protocol':'6','classification':'SSH_HOST','destination_ports':[22,22],
                              'cidr_prefix':{'version':4,'length':32},'stateless':False}]}
def approval():
    a=dict(operation='PLAN_ONLY',stack_id=STACK,tf_sha256=APPROVED_TF,region=REGION,window_start=START.isoformat(),
           issued_at=(NOW-timedelta(minutes=10)).isoformat(),expires_at=(NOW+timedelta(hours=1)).isoformat(),owner_approved=True)
    a.update({k:True for k in OWNER_GATES});return a
class AutonomyTests(unittest.TestCase):
    def setUp(self):
        self.c=Mock();self.c.jobs.return_value=[];self.c.instances.return_value=[];self.c.log.return_value=LOG
        self.factory=Mock(return_value=self.c)
        self.env=dict(OCI_PLAN_ENABLED='true',OCI_APPLY_ENABLED='false',OCI_WINDOW_START=START.isoformat(),
                      OCI_STACK_ID=STACK,OCI_PLAN_APPROVAL_JSON=json.dumps(approval()))
    def run_plan(self):
        with patch('bounded_autonomy.live_preflight'):
            return plan_only(NOW,self.env,self.factory,lambda:NOW)
    def test_network_ok(self): self.assertTrue(network_scope_ok(network()))
    def test_network_broad(self):
        d=network();d['ingress_rules'][0]['cidr_prefix']['length']=0
        self.assertFalse(network_scope_ok(d))
    def test_network_other_port(self):
        d=network();d['ingress_rules'][0]['destination_ports']=[80,80]
        self.assertFalse(network_scope_ok(d))
    def test_unknown_nsg(self):
        d=network();d['nsg_source']='REVIEW_REQUIRED'
        self.assertFalse(network_scope_ok(d))
    def test_plan_interlock(self):
        self.env['OCI_APPLY_ENABLED']='true'
        with self.assertRaises(Blocked): self.run_plan()
        self.factory.assert_not_called()
    def test_plan_only_submit(self):
        self.assertEqual(self.run_plan(),'PLAN_ONLY_SUBMITTED')
        self.c.submit.assert_called_once_with(STACK,'PLAN',None,START)
    def test_no_apply_on_fresh_plan(self):
        self.c.jobs.return_value=[N(id='old',operation='PLAN',lifecycle_state='SUCCEEDED',time_created=NOW-timedelta(minutes=30))]
        self.assertEqual(self.run_plan(),'EXISTING_FRESH_PLAN_NO_SUBMIT')
        self.c.submit.assert_not_called()
    def test_approval_used(self):
        self.c.jobs.return_value=[N(id='new',operation='PLAN',lifecycle_state='SUCCEEDED',time_created=NOW-timedelta(minutes=1))]
        with self.assertRaisesRegex(Blocked,'PLAN_APPROVAL_ALREADY_USED'): self.run_plan()
        self.c.submit.assert_not_called()
    def test_missing_owner_gate(self):
        a=approval();a['iam_verified']=False;self.env['OCI_PLAN_APPROVAL_JSON']=json.dumps(a)
        with self.assertRaises(Blocked): self.run_plan()
        self.factory.assert_not_called()
    def test_ambiguous_submit_no_retry(self):
        self.c.submit.side_effect=TimeoutError()
        with self.assertRaises(TimeoutError): self.run_plan()
        self.assertEqual(self.c.submit.call_count,1)
    def test_concurrent_jobs(self):
        self.c.jobs.side_effect=[[],[N(id='new',operation='PLAN',lifecycle_state='ACCEPTED',time_created=NOW)]]
        with self.assertRaisesRegex(Blocked,'CONCURRENT_CHANGE'): self.run_plan()
        self.c.submit.assert_not_called()
