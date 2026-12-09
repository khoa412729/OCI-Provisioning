import unittest
from unittest.mock import Mock,patch
from types import SimpleNamespace as N
from datetime import datetime,timezone,timedelta
from tempfile import TemporaryDirectory
from pathlib import Path
from engine import Blocked,APPROVED_TF,REGION
from bounded_autonomy import OWNER_GATES
from local_plan import dry_run,LocalPlanOCI,execute_once,WINDOW_START

NOW=datetime(2026,12,9,6,tzinfo=timezone.utc)
STACK='ocid1.ormstack.oc1.ap-singapore-1.test'
SRC='boot_volume_size_in_gbs = 50\nboot_volume_vpus_per_gb = 10\n'
class LocalPlanTests(unittest.TestCase):
    def setUp(self):
        self.c=Mock(); self.c.stack=STACK; self.c.jobs.return_value=[];self.c.instances.return_value=[]
    def run_dry(self,text=SRC):
        with patch('local_plan.live_preflight'),patch('local_plan.source',return_value=text):
            return dry_run(self.c,STACK,NOW)
    def test_dry_run_no_submit(self):
        self.assertEqual(self.run_dry()['decision'],'PLAN')
        self.c.submit.assert_not_called()
    def test_missing_storage(self):
        with self.assertRaisesRegex(Blocked,'BOOT_NOT_EXPLICIT'):self.run_dry('')
        self.c.submit.assert_not_called()
    def test_wrong_vpu(self):
        with self.assertRaisesRegex(Blocked,'VPU_NOT_EXPLICIT'):self.run_dry(SRC.replace('10','20'))
    def test_active_job(self):
        self.c.jobs.return_value=[N(lifecycle_state='IN_PROGRESS',operation='PLAN')]
        with self.assertRaisesRegex(Blocked,'ACTIVE_JOB'):self.run_dry()
    def test_prior_apply(self):
        self.c.jobs.return_value=[N(lifecycle_state='SUCCEEDED',operation='APPLY')]
        with self.assertRaisesRegex(Blocked,'PRIOR_APPLY'):self.run_dry()
    def test_adapter_rejects_apply_and_unapproved_plan(self):
        c=object.__new__(LocalPlanOCI);c.stack=STACK;c.execute=True
        with self.assertRaisesRegex(Blocked,'LOCAL_PLAN_ONLY'):c.submit(STACK,'APPLY',None,None)
        c.execute=False
        with self.assertRaisesRegex(Blocked,'LOCAL_PLAN_ONLY'):c.submit(STACK,'PLAN',None,None)
    def test_reservation_survives_ambiguous_failure(self):
        a=dict(operation='PLAN_ONLY',stack_id=STACK,tf_sha256=APPROVED_TF,region=REGION,window_start=WINDOW_START,
               issued_at=(NOW-timedelta(minutes=1)).isoformat(),expires_at=(NOW+timedelta(minutes=5)).isoformat(),owner_approved=True)
        a.update({k:True for k in OWNER_GATES})
        with TemporaryDirectory() as td,patch('local_plan.plan_only',side_effect=TimeoutError()) as submit:
            path=Path(td)/'profile.json'
            with self.assertRaises(TimeoutError):execute_once(self.c,path,a,NOW)
            with self.assertRaisesRegex(Blocked,'LOCAL_ATTEMPT_REQUIRES_RECONCILIATION'):execute_once(self.c,path,a,NOW)
            self.assertEqual(submit.call_count,1)
