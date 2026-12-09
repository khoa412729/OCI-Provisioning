import io
import unittest
import zipfile
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace as NS
from unittest.mock import Mock, patch
import engine as e

NOW = datetime(2026,12,9,0,0,tzinfo=timezone.utc)
START = NOW - timedelta(hours=1)
STACK = 'ocid1.ormstack.oc1.ap-singapore-1.example'
PLAN_LOG = '# oci_core_instance.generated_oci_core_instance will be created\nPlan: 1 to add, 0 to change, 0 to destroy.'

def row(status='AVAILABLE', count=1, cpu=2, ram=12, shape=e.SHAPE):
    return NS(instance_shape=shape,instance_shape_config=NS(ocpus=cpu,memory_in_gbs=ram),availability_status=status,available_count=count)

def job(op='PLAN',state='SUCCEEDED',age=0):
    return NS(id='job1',operation=op,lifecycle_state=state,time_created=NOW-timedelta(hours=age))

def approval():
    a = dict(stack_id=STACK,tf_sha256=e.APPROVED_TF,region=e.REGION,window_start=START.isoformat(),issued_at=START.isoformat(),expires_at=(NOW+timedelta(hours=1)).isoformat(),boot_gb=50)
    for k in ('credentials_verified','iam_verified','always_free_verified','no_upgrade_verified','monthly_usage_verified','boot_and_image_verified','network_security_verified','single_writer_verified','github_budget_verified','activation_approved','production_dry_run_verified','structured_plan_verified'):
        a[k] = True
    return a

class CapacityTests(unittest.TestCase):
    def test_available(self): self.assertTrue(e.capacity([row()]))
    def test_no_capacity(self): self.assertFalse(e.capacity([row('OUT_OF_HOST_CAPACITY',None)]))
    def test_available_null(self): self.assertTrue(e.capacity([row(count=None)]))
    def test_mixed_domains(self): self.assertTrue(e.capacity([row('OUT_OF_HOST_CAPACITY',0),row()]))
    def test_wrong_cpu(self):
        with self.assertRaises(e.Blocked): e.capacity([row(cpu=1)])
    def test_wrong_ram(self):
        with self.assertRaises(e.Blocked): e.capacity([row(ram=6)])
    def test_wrong_shape(self):
        with self.assertRaises(e.Blocked): e.capacity([row(shape='other')])
    def test_unknown(self):
        with self.assertRaises(e.Blocked): e.capacity([row('UNKNOWN_ENUM_VALUE')])
    def test_empty(self):
        with self.assertRaises(e.Blocked): e.capacity([])
    def test_conflict(self):
        with self.assertRaises(e.Blocked): e.capacity([row(count=0)])
    def test_conflict_out(self):
        with self.assertRaises(e.Blocked): e.capacity([row('OUT_OF_HOST_CAPACITY',1)])
    def test_negative_count(self):
        with self.assertRaises(e.Blocked): e.capacity([row(count=-1)])

class Guards(unittest.TestCase):
    def test_window_boundary(self):
        self.assertTrue(e.within_window(START,START)); self.assertFalse(e.within_window(START,START+timedelta(days=14)))
    def test_window_future(self): self.assertFalse(e.within_window(START,NOW-timedelta(days=1)))
    def test_timezone(self):
        with self.assertRaises(e.Blocked): e.utc('2026-12-09T00:00:00')
    def test_approval(self): e.check_approval(approval(),NOW,STACK,START)
    def test_each_required_approval(self):
        for k,v in approval().items():
            if v is True:
                a=approval(); a[k]=False
                with self.subTest(k=k),self.assertRaises(e.Blocked): e.check_approval(a,NOW,STACK,START)
    def test_approval_expired(self):
        a=approval(); a['expires_at']=NOW.isoformat()
        with self.assertRaises(e.Blocked): e.check_approval(a,NOW,STACK,START)
    def test_approval_long(self):
        a=approval(); a['expires_at']=(NOW+timedelta(days=2)).isoformat()
        with self.assertRaises(e.Blocked): e.check_approval(a,NOW,STACK,START)
    def test_approval_wrong_hash(self):
        a=approval(); a['tf_sha256']='bad'
        with self.assertRaises(e.Blocked): e.check_approval(a,NOW,STACK,START)
    def test_old_storage_pin_rejected(self):
        a=approval(); a['tf_sha256']='c9fcfd034cd9d3f497c989a687dc75b49b61833d3bb917edbf92e0419048c932'
        self.assertNotEqual(e.APPROVED_TF,a['tf_sha256'])
        with self.assertRaises(e.Blocked): e.check_approval(a,NOW,STACK,START)
    def test_old_plan_hash_rejected(self):
        c=object.__new__(e.OCI); c.root='root'; c.rm=Mock()
        c.rm.get_job.return_value.data=NS(stack_id=STACK,operation='PLAN',lifecycle_state='SUCCEEDED',variables={'compartment_ocid':'root','tenancy_ocid':'root','region':e.REGION})
        c.hash_response=Mock(return_value='c9fcfd034cd9d3f497c989a687dc75b49b61833d3bb917edbf92e0419048c932')
        with self.assertRaisesRegex(e.Blocked,'PLAN_HASH_MISMATCH'): c.verify_plan(STACK,'historical')
    def test_approval_wrong_stack(self):
        with self.assertRaises(e.Blocked): e.check_approval(approval(),NOW,'wrong',START)
    def test_approval_boot(self):
        a=approval(); a['boot_gb']=51
        with self.assertRaises(e.Blocked): e.check_approval(a,NOW,STACK,START)
    def test_quota_ok(self): e.check_limits({'cpu':(0,2),'ram':(0,12),'storage':(150,50)})
    def test_quota_used(self):
        with self.assertRaises(e.Blocked): e.check_limits({'cpu':(1,99),'ram':(0,12),'storage':(0,200)})
    def test_quota_storage(self):
        with self.assertRaises(e.Blocked): e.check_limits({'cpu':(0,2),'ram':(0,12),'storage':(151,200)})
    def test_quota_null(self):
        with self.assertRaises(e.Blocked): e.check_limits({'cpu':(None,2),'ram':(0,12),'storage':(0,200)})
    def test_quota_nan(self):
        with self.assertRaises(e.Blocked): e.check_limits({'cpu':(float('nan'),2),'ram':(0,12),'storage':(0,200)})
    def test_quota_avail(self):
        with self.assertRaises(e.Blocked): e.check_limits({'cpu':(0,2),'ram':(0,11),'storage':(0,200)})
    def test_plan_ok(self): self.assertTrue(e.plan_is_safe(PLAN_LOG))
    def test_plan_destroy(self): self.assertFalse(e.plan_is_safe(PLAN_LOG.replace('0 to destroy','1 to destroy')))
    def test_plan_other_resource(self): self.assertFalse(e.plan_is_safe(PLAN_LOG.replace('oci_core_instance','oci_core_volume')))
    def test_plan_duplicate(self): self.assertFalse(e.plan_is_safe(PLAN_LOG+'\n'+PLAN_LOG))
    def test_plan_error(self): self.assertFalse(e.plan_is_safe(PLAN_LOG+'\nError: unknown'))
    def test_capacity_failure(self): self.assertTrue(e.capacity_failure('Error: Out of host capacity.'))
    def test_capacity_failure_other(self): self.assertFalse(e.capacity_failure('Error: Out of host capacity\nError: auth'))
    def test_capacity_failure_unknown(self): self.assertFalse(e.capacity_failure('Error: forbidden'))
    def test_token_stable(self): self.assertEqual(e.token(STACK,START,'x','PLAN'),e.token(STACK,START,'x','PLAN'))
    def test_token_distinct(self): self.assertNotEqual(e.token(STACK,START,'x','PLAN'),e.token(STACK,START,'x','APPLY'))
    def test_hash_zip(self):
        z=io.BytesIO()
        with zipfile.ZipFile(z,'w') as f: f.writestr('main.tf','hello')
        self.assertEqual(e.tf_hash(z.getvalue()),e.hashlib.sha256(b'hello').hexdigest())
    def test_hash_extra(self):
        z=io.BytesIO()
        with zipfile.ZipFile(z,'w') as f: f.writestr('main.tf','hello');f.writestr('extra.tf','bad')
        with self.assertRaises(e.Blocked): e.tf_hash(z.getvalue())
    def test_hash_traversal(self):
        z=io.BytesIO()
        with zipfile.ZipFile(z,'w') as f: f.writestr('../main.tf','hello')
        with self.assertRaises(e.Blocked): e.tf_hash(z.getvalue())

class DecisionTests(unittest.TestCase):
    def d(self,jobs=(),instances=(),log=PLAN_LOG): return e.decision(jobs,instances,lambda _:log,NOW)[0]
    def test_empty(self): self.assertEqual(self.d(),'PLAN')
    def test_running(self): self.assertEqual(self.d([job(state='ACCEPTED')]),'WAIT_JOB')
    def test_existing(self): self.assertEqual(self.d(instances=[NS(lifecycle_state='RUNNING')]),'STOP_INSTANCE_EXISTS')
    def test_success(self): self.assertEqual(self.d([job('APPLY')]),'STOP_APPLY_NEEDS_VERIFICATION')
    def test_success_verified(self): self.assertEqual(self.d([job('APPLY')],[NS(lifecycle_state='RUNNING',display_name=e.NAME,shape=e.SHAPE,shape_config=NS(ocpus=2,memory_in_gbs=12))]),'STOP_APPLIED_VERIFIED')
    def test_success_wrong_name(self):
        self.assertEqual(self.d([job('APPLY')],[NS(lifecycle_state='RUNNING',display_name='other',shape=e.SHAPE,shape_config=NS(ocpus=2,memory_in_gbs=12))]),'STOP_APPLY_NEEDS_VERIFICATION')
    def test_plan(self): self.assertEqual(self.d([job()]),'APPLY')
    def test_old_plan(self): self.assertEqual(self.d([job(age=3)]),'PLAN')
    def test_unsafe_plan(self): self.assertEqual(self.d([job()],log='bad'),'STOP_UNSAFE_PLAN')
    def test_failed_capacity(self): self.assertEqual(self.d([job('APPLY','FAILED')],log='Error: Out of host capacity'),'PLAN')
    def test_failed_other(self): self.assertEqual(self.d([job('APPLY','FAILED')],log='Error: unauthorized'),'STOP_UNEXPECTED_JOB')
    def test_future_plan(self): self.assertEqual(self.d([job(age=-1)]),'STOP_UNEXPECTED_JOB')
    def test_duplicate_job(self): self.assertEqual(self.d([job(),job()]),'STOP_UNEXPECTED_JOB')
    def test_ambiguous_latest(self):
        other=job(); other.id='job2'
        self.assertEqual(self.d([job(),other]),'STOP_UNEXPECTED_JOB')
    def test_destroy(self): self.assertEqual(self.d([job('DESTROY')]),'STOP_UNEXPECTED_JOB')
    def test_cancel(self): self.assertEqual(self.d([job('PLAN','CANCELED')]),'STOP_UNEXPECTED_JOB')

class RunTests(unittest.TestCase):
    def setUp(self):
        self.env={'OCI_WINDOW_START':START.isoformat(),'OCI_STACK_ID':STACK,'OCI_APPLY_ENABLED':'true','OCI_APPROVAL_JSON':e.json.dumps(approval())}
        self.client=Mock(); self.client.report.return_value=True;self.client.jobs.return_value=[job()];self.client.instances.return_value=[];self.client.log.return_value=PLAN_LOG
        self.factory=Mock(return_value=self.client)
    def test_disabled(self):
        self.env['OCI_APPLY_ENABLED']='false'
        with self.assertRaises(e.Blocked): e.run('provision',NOW,self.env,self.factory)
        self.factory.assert_not_called()
    def test_expired(self):
        self.assertEqual(e.run('provision',START+timedelta(days=14),self.env,self.factory),'WINDOW_CLOSED');self.factory.assert_not_called()
    def test_monitor_never_mutates(self):
        self.assertEqual(e.run('monitor',NOW,self.env,self.factory),'AVAILABLE');self.client.submit.assert_not_called(); self.client.verify_stack.assert_not_called()
    def test_monitor_full(self):
        self.client.report.return_value=False;self.assertEqual(e.run('monitor',NOW,self.env,self.factory),'RETRY_NEXT_TICK')
    def test_provision_full(self):
        self.client.report.return_value=False;self.assertEqual(e.run('provision',NOW,self.env,self.factory),'RETRY_NEXT_TICK');self.client.submit.assert_not_called()
    def test_quota_blocks(self):
        self.client.quota.side_effect=e.Blocked('LIMIT');
        with self.assertRaises(e.Blocked): e.run('provision',NOW,self.env,self.factory)
        self.client.submit.assert_not_called()
    def test_stack_blocks(self):
        self.client.verify_stack.side_effect=e.Blocked('HASH');
        with self.assertRaises(e.Blocked): e.run('provision',NOW,self.env,self.factory)
        self.client.submit.assert_not_called()
    def test_plan_blocks(self):
        self.client.verify_plan.side_effect=e.Blocked('HASH');
        with self.assertRaises(e.Blocked): e.run('provision',NOW,self.env,self.factory)
        self.client.submit.assert_not_called()
    def test_apply_success_path(self):
        with patch('engine.datetime', wraps=e.datetime) as clock:
            clock.now.return_value=NOW
            self.assertEqual(e.run('provision',NOW,self.env,self.factory),'APPLY_SUBMITTED')
        self.client.submit.assert_called_once(); self.assertEqual(self.client.submit.call_args.args[1],'APPLY')
    def test_live_preflight_blocks_submit(self):
        self.client.verify_live_pre_submit.side_effect=e.Blocked('LIVE_GATE')
        with self.assertRaisesRegex(e.Blocked,'LIVE_GATE'):
            e.run('provision',NOW,self.env,self.factory)
        self.client.submit.assert_not_called()
    def test_plan_success_path(self):
        self.client.jobs.return_value=[]
        with patch('engine.datetime',wraps=e.datetime) as clock:
            clock.now.return_value=NOW
            self.assertEqual(e.run('provision',NOW,self.env,self.factory),'PLAN_SUBMITTED')
        self.client.submit.assert_called_once(); self.assertEqual(self.client.submit.call_args.args[1],'PLAN')
    def test_concurrent_job_blocks(self):
        self.client.jobs.side_effect=[[job()],[job(state='IN_PROGRESS')]]
        with patch('engine.datetime',wraps=e.datetime) as clock:
            clock.now.return_value=NOW
            with self.assertRaises(e.Blocked): e.run('provision',NOW,self.env,self.factory)
        self.client.submit.assert_not_called()
    def test_plan_ages_out_before_submit(self):
        self.client.jobs.return_value=[job(age=1.99)]
        with patch('engine.datetime',wraps=e.datetime) as clock:
            clock.now.return_value=NOW+timedelta(minutes=1)
            with self.assertRaisesRegex(e.Blocked,'PLAN_STALE_AT_SUBMIT'):
                e.run('provision',NOW,self.env,self.factory)
            self.client.submit.assert_not_called()
    def test_operation_change_blocks(self):
        self.client.jobs.side_effect=[[job()],[job('APPLY')]]
        with patch('engine.datetime',wraps=e.datetime) as clock:
            clock.now.return_value=NOW
            with self.assertRaisesRegex(e.Blocked,'CONCURRENT_CHANGE'):
                e.run('provision',NOW,self.env,self.factory)
            self.client.submit.assert_not_called()
    def test_existing_blocks(self):
        self.client.instances.return_value=[NS(lifecycle_state='PROVISIONING')]
        self.assertEqual(e.run('provision',NOW,self.env,self.factory),'STOP_INSTANCE_EXISTS');self.client.submit.assert_not_called()
    def test_apply_done(self):
        self.client.jobs.return_value=[job('APPLY')]
        self.assertEqual(e.run('provision',NOW,self.env,self.factory),'STOP_APPLY_NEEDS_VERIFICATION');self.client.submit.assert_not_called()

if __name__=='__main__': unittest.main()
