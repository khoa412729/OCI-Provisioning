import unittest
from types import SimpleNamespace as N
from unittest.mock import Mock,patch
from engine import OCI, Blocked, REGION, APPROVED_TF, verify_scope_variables
from supervised_handoff import AFTER,select_candidate
from datetime import timedelta

class MigratedScope(unittest.TestCase):
    def setUp(self):
        self.c=object.__new__(OCI); self.c.root='root'; self.c.ad='ad'
        self.c.identity=Mock();self.c.compute=Mock();self.c.rm=Mock();self.c.limits=Mock()
        self.c.compartments=Mock(return_value=[N(id='dest',name='ai-runtime',compartment_id='root',lifecycle_state='ACTIVE')])
        self.v={'compartment_ocid':'dest','tenancy_ocid':'root','region':REGION}
    def test_target(self):
        self.assertEqual(self.c.target_compartment(),'dest')
    def test_duplicate_target(self):
        self.c.compartments.return_value*=2
        with self.assertRaises(Blocked): self.c.target_compartment()
    def test_root_variables_rejected(self):
        with self.assertRaises(Blocked): verify_scope_variables(dict(self.v,compartment_ocid='root'),'root','dest')
    def test_source_and_stack(self):
        self.c.rm.get_stack.return_value.data=N(display_name='ai-runtime-01-stack',compartment_id='dest',lifecycle_state='ACTIVE',variables=self.v)
        with patch('scope_audit.source',return_value='compartment_id = "dest"'):
            self.c.verify_stack('stack')
        with patch('scope_audit.source',return_value='compartment_id = "root"'):
            with self.assertRaisesRegex(Blocked,'SOURCE_COMPARTMENT_SCOPE'):self.c.verify_stack('stack')
    def test_root_stack_rejected(self):
        self.c.rm.get_stack.return_value.data=N(display_name='ai-runtime-01-stack',compartment_id='root',lifecycle_state='ACTIVE',variables=self.v)
        with self.assertRaisesRegex(Blocked,'STACK_SCOPE'):self.c.verify_stack('stack')
    def test_inventory_all_compartments(self):
        self.c.all=Mock(side_effect=[[],[N(display_name='ai-runtime-01',compartment_id='dest',lifecycle_state='RUNNING')]])
        self.assertEqual(len(self.c.instances()),1)
        self.assertEqual([x.args[1] for x in self.c.all.call_args_list],['root','dest'])
    def test_wrong_instance_scope(self):
        self.c.all=Mock(side_effect=[[N(display_name='ai-runtime-01',compartment_id='root',lifecycle_state='RUNNING')],[]])
        with self.assertRaisesRegex(Blocked,'INSTANCE_COMPARTMENT_SCOPE'):self.c.instances()
    def test_legacy_plan_rejected(self):
        self.c.rm.get_job.return_value.data=N(stack_id='stack',operation='PLAN',lifecycle_state='SUCCEEDED',variables=self.v,compartment_id='dest')
        self.c.hash_response=Mock(return_value='3ceebb317ee66feabb8694d25b148a446cb040eae77184429272e6ed478f2991')
        with self.assertRaisesRegex(Blocked,'PLAN_HASH_MISMATCH'):self.c.verify_plan('stack','old')
    def test_plan_compartment_rejected(self):
        self.c.rm.get_job.return_value.data=N(stack_id='stack',operation='PLAN',lifecycle_state='SUCCEEDED',variables=self.v,compartment_id='root')
        self.c.hash_response=Mock(return_value=APPROVED_TF)
        with self.assertRaisesRegex(Blocked,'PLAN_COMPARTMENT_SCOPE'):self.c.verify_plan('stack','old')
    def test_quota_enforced(self):
        def quota(svc,name,cid,**kwargs):
            cap=2 if 'core' in name else 12 if 'memory' in name else 50
            return N(data=N(used=0,available=cap,effective_quota_value=cap if cid=='dest' else None))
        self.c.limits.get_resource_availability.side_effect=quota
        with patch('engine.audit'):self.c.quota()
        self.assertEqual(self.c.limits.get_resource_availability.call_count,8)
    def test_unbounded_target_quota_rejected(self):
        self.c.limits.get_resource_availability.side_effect=lambda svc,name,cid,**kw:N(data=N(used=0,available=50,effective_quota_value=None))
        with self.assertRaisesRegex(Blocked,'TARGET_QUOTA_MISMATCH'):self.c.quota()
    def test_historical_handoff_excluded(self):
        j=N(id='old',operation='PLAN',lifecycle_state='SUCCEEDED',time_created=AFTER-timedelta(hours=1))
        self.assertEqual(select_candidate([j],AFTER+timedelta(minutes=1))[0],'WAITING_FOR_OWNER_CONSOLE_PLAN')
