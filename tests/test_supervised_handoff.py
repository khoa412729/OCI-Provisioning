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
        with self.assertRaisesRegex(Blocked,'NEW_PLAN_STALE'):select_candidate([job()],NOW+timedelta(hours=3))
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
