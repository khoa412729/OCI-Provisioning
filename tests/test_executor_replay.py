"""Offline fixture integration. No external adapter or live receipt."""
from dataclasses import replace
import unittest
from test_executor_candidate import fixture, STACK, SHA, NOW
from executor_replay import LABEL, start, transition, fingerprint

class ReplayTests(unittest.TestCase):
    def begin(self, req=None, **kwargs):
        params = dict(reviewed_stack=STACK, reviewed_sha=SHA, now=NOW)
        params.update(kwargs)
        return start("fixture-one", fixture() if req is None else req, **params)

    def event(self, state, outcome="SUCCESS"):
        return dict(classification=LABEL, fixture_id=state.fixture_id,
                    request_digest=state.request_digest, review_digest=state.review_digest,
                    outcome=outcome)

    def assert_no_authority(self, state):
        self.assertFalse(state.live_authority)
        self.assertEqual(state.actual_submits,0)
        self.assertFalse(state.receipt()["live_authority"])
        self.assertEqual(state.receipt()["actual_submits"],0)

    def test_success_fixture(self):
        s, status=self.begin()
        self.assertEqual(status,"FIXTURE_RESERVED")
        e=self.event(s)
        t, status=transition(s,e)
        self.assertEqual(status,"RECONCILED_FIXTURE")
        self.assertEqual(t.event_digest,fingerprint(e))
        self.assertEqual(t.fixture_events,1)
        self.assert_no_authority(t)

    def test_repeat_receipt(self):
        s,_=self.begin();e=self.event(s)
        t,_=transition(s,e);u,status=transition(t,e)
        self.assertEqual(status,"DUPLICATE_FIXTURE_NOOP")
        self.assertEqual(t,u);self.assert_no_authority(u)

    def test_uncertain_never_retry(self):
        for outcome in ("TIMEOUT","UNKNOWN"):
            with self.subTest(outcome=outcome):
                s,_=self.begin();t,status=transition(s,self.event(s,outcome))
                self.assertEqual(status,"UNCERTAIN_HOLD")
                u,status=transition(t,self.event(t,"SUCCESS"))
                self.assertEqual(status,"TERMINAL_CONFLICT")
                self.assertEqual(u.state,"CONFLICT_HOLD")
                self.assertEqual(u.fixture_events,1);self.assert_no_authority(u)

    def test_denied_no_retry(self):
        s,_=self.begin();t,status=transition(s,self.event(s,"DENIED"))
        self.assertEqual(status,"DENIED_HOLD")
        u,status=transition(t,self.event(t,"SUCCESS"))
        self.assertEqual(status,"TERMINAL_CONFLICT")
        self.assert_no_authority(u)

    def test_receipt_binding(self):
        for k in ("classification","fixture_id","request_digest","review_digest","outcome"):
            with self.subTest(field=k):
                s,_=self.begin();e=self.event(s);e[k]="wrong"
                t,status=transition(s,e)
                self.assertEqual(status,"RECEIPT_CONFLICT")
                self.assertEqual(t.state,"CONFLICT_HOLD")
                self.assertEqual(t.fixture_events,0);self.assert_no_authority(t)

    def test_receipt_extra_fields(self):
        s,_=self.begin()
        t,status=transition(s,{**self.event(s),"token":"synthetic"})
        self.assertEqual(status,"RECEIPT_CONFLICT")
        self.assert_no_authority(t)

    def test_conflict_cannot_be_cleared(self):
        s,_=self.begin()
        t,_=transition(s,{"outcome":"SUCCESS"})
        u,status=transition(t,self.event(s))
        self.assertEqual(status,"TERMINAL_CONFLICT")
        self.assertEqual(u.state,"CONFLICT_HOLD");self.assert_no_authority(u)

    def test_bad_review_blocks(self):
        for k,v in (("operation","APPLY"),("ocpu",4),("claims",{}),("limits",{})):
            with self.subTest(field=k):
                s,status=self.begin({**fixture(),k:v})
                self.assertIsNone(s);self.assertEqual(status,"BLOCKED_REVIEW")

    def test_scope_and_id(self):
        s,status=self.begin(reviewed_stack="ocid1.ormstack.oc1.ap-singapore-1.not-fixture")
        self.assertIsNone(s);self.assertEqual(status,"BLOCKED_FIXTURE_SCOPE")
        s,status=start("production",fixture(),reviewed_stack=STACK,reviewed_sha=SHA,now=NOW)
        self.assertIsNone(s);self.assertEqual(status,"BLOCKED_FIXTURE_ID")

    def test_recovery_does_not_grant_authority(self):
        x=fixture();x["recovery"]=replace(x["recovery"],audit_coverage_verified=True)
        s,status=self.begin(x)
        self.assertIsNone(s);self.assertEqual(status,"BLOCKED_RECOVERY_MODEL")

    def test_digest_binds_exact_request(self):
        a,_=self.begin();x=fixture();x["limits"]["storage"]=(0,199)
        b,_=self.begin(x)
        self.assertNotEqual(a.request_digest,b.request_digest)
        t,status=transition(b,self.event(a))
        self.assertEqual(status,"RECEIPT_CONFLICT");self.assert_no_authority(t)

    def test_receipt_no_raw_request(self):
        s,_=self.begin();t,_=transition(s,self.event(s))
        self.assertNotIn(STACK,str(t.receipt()))
        self.assertNotIn(SHA,str(t.receipt()))
        self.assert_no_authority(t)

    def test_missing_state(self):
        self.assertEqual(transition(None,{}),(None,"BLOCKED_STATE"))
