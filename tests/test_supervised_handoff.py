import unittest
from datetime import datetime,timezone,timedelta
from types import SimpleNamespace as N
from unittest.mock import Mock,patch
from engine import Blocked
from supervised_handoff import AFTER,select_candidate,inspect
NOW=AFTER+timedelta(minutes=10)
def job(id='new',op='PLAN',state='SUCCEEDED',t=None):
    return N(id=id,operation=op,lifecycle_state=state,time_created=t or NOW-timedelta(minutes=1))
class HandoffTests(unittest.TestCase):
    def test_old_plan_waits(self):
        self.assertEqual(select_candidate([job(t=AFTER-timedelta(hours=4))],NOW)[0],'WAITING_FOR_OWNER_CONSOLE_PLAN')
    def test_running_waits(self):
        self.assertEqual(select_candidate([job(state='IN_PROGRESS')],NOW)[0],'WAITING_FOR_PLAN_COMPLETION')
    def test_failed(self):
        with self.assertRaisesRegex(Blocked,'NEW_PLAN_NOT_SUCCESSFUL'):select_candidate([job(state='FAILED')],NOW)
    def test_new_apply_blocked(self):
        with self.assertRaisesRegex(Blocked,'UNEXPECTED_NEW_JOB'):select_candidate([job(op='APPLY',state='FAILED')],NOW)
    def test_duplicate_new_jobs(self):
        with self.assertRaisesRegex(Blocked,'MULTIPLE_NEW_JOBS_REVIEW'):select_candidate([job(),job(id='other')],NOW)
    def test_future_job(self):
        with self.assertRaisesRegex(Blocked,'FUTURE_JOB'):select_candidate([job(t=NOW+timedelta(seconds=1))],NOW)
    def test_stale(self):
        with self.assertRaisesRegex(Blocked,'NEW_PLAN_STALE'):select_candidate([job()],NOW+timedelta(hours=25))
    def test_no_submit_on_wait(self):
        c=Mock();c.jobs.return_value=[];c.instances.return_value=[]
        f=inspect(c,NOW)
        self.assertFalse(f['apply_authorized'])
        self.assertEqual(f['status'],'WAITING_FOR_OWNER_CONSOLE_PLAN')
        c.submit.assert_not_called()
    def test_unverified_plan_blocked(self):
        c=Mock();c.jobs.return_value=[job()];c.instances.return_value=[]
        with patch('supervised_handoff.live_preflight'),patch('supervised_handoff.plan_audit.inspect',return_value={'exact_single_instance_scope':True,'boot_explicitly_verified':False}):
            with self.assertRaisesRegex(Blocked,'STRUCTURED_PLAN_UNVERIFIED'):inspect(c,NOW)
        c.submit.assert_not_called()

    def test_four_hour_plan_can_be_reviewed(self):
        self.assertEqual(select_candidate([job()],NOW+timedelta(hours=4))[0],'CANDIDATE')
    def test_24h_boundary(self):
        j=job()
        self.assertEqual(select_candidate([j],j.time_created+timedelta(hours=24))[0],'CANDIDATE')
        with self.assertRaisesRegex(Blocked,'NEW_PLAN_STALE'):
            select_candidate([j],j.time_created+timedelta(hours=24,seconds=1))
    def test_revalidation_success_is_not_apply_approval(self):
        c=Mock();j=job();c.jobs.return_value=[j];c.instances.return_value=[]
        c.rm.get_job_tf_plan.return_value.data={'resource_changes':[]}
        now=NOW+timedelta(hours=4)
        with patch('supervised_handoff.live_preflight') as pre,patch('supervised_handoff.plan_audit.inspect',return_value={'exact_single_instance_scope':True,'boot_explicitly_verified':True}),patch('supervised_handoff.plan_audit.source',return_value=''),patch('supervised_handoff.plan_audit.literal',return_value='scope'),patch('supervised_handoff.plan_audit.safe_plan_facts',return_value={'boot_gb':50,'vpu_per_gb':10}):
            result=inspect(c,now,clock=lambda:now)
        self.assertEqual(result['status'],'PASS_STRUCTURED_PLAN_ONLY')
        self.assertFalse(result['apply_authorized'])
        self.assertFalse(result['capacity_verified'])
        self.assertEqual(result['review_valid_until'],(now+timedelta(minutes=5)).isoformat())
        pre.assert_called_once()
        c.verify_plan.assert_called_once_with(c.stack,j.id)
        c.submit.assert_not_called()
    def test_live_preflight_failure_blocks(self):
        c=Mock();c.jobs.return_value=[job()];c.instances.return_value=[]
        with patch('supervised_handoff.live_preflight',side_effect=Blocked('INVENTORY_CHANGED')):
            with self.assertRaisesRegex(Blocked,'INVENTORY_CHANGED'):inspect(c,NOW+timedelta(hours=4))
        c.submit.assert_not_called()
    def test_concurrent_change_blocks(self):
        c=Mock();j=job();c.jobs.side_effect=[[j],[j,job(id='other')]];c.instances.return_value=[]
        c.rm.get_job_tf_plan.return_value.data={}
        with patch('supervised_handoff.live_preflight'),patch('supervised_handoff.plan_audit.inspect',return_value={'exact_single_instance_scope':True,'boot_explicitly_verified':True}),patch('supervised_handoff.plan_audit.source',return_value=''),patch('supervised_handoff.plan_audit.literal',return_value='scope'),patch('supervised_handoff.plan_audit.safe_plan_facts',return_value={'boot_gb':50,'vpu_per_gb':10}):
            with self.assertRaisesRegex(Blocked,'CONCURRENT_JOB_CHANGE'):inspect(c,NOW+timedelta(hours=4))
        c.submit.assert_not_called()
