"""Offline fixtures only; no OCI credentials, calls or real approvals."""
from dataclasses import replace
from datetime import timedelta
import unittest

from executor_candidate import review, WINDOW, EXPECTED_SCOPE
from bounded_autonomy import OWNER_GATES
from wif_trust import expected_claims, ISSUER, REPOSITORY, DIAGNOSTIC_SHA, PROBE_SHA
from reservation_assessment import Evidence

STACK = "ocid1.ormstack.oc1.ap-singapore-1.synthetic-fixture"
SHA = "0123456789abcdef0123456789abcdef01234567"
NOW = WINDOW + timedelta(days=2)
def fixture():
    r, s, o, m, b, tf = EXPECTED_SCOPE
    return dict(operation="PLAN_ONLY", region=r, shape=s, ocpu=o, ram_gb=m, boot_gb=b,
                tf_sha256=tf, stack_id=STACK,
                approval=dict(operation="PLAN_ONLY", stack_id=STACK, tf_sha256=tf,
                              region=r, window_start=WINDOW.isoformat(), owner_approved=True,
                              issued_at=(NOW-timedelta(hours=1)).isoformat(),
                              expires_at=(NOW+timedelta(hours=1)).isoformat(),
                              **{k:True for k in OWNER_GATES}),
                claims={**expected_claims(SHA), "iss":ISSUER, "repository":REPOSITORY,
                        "repository_visibility":"private", "job_workflow_sha":SHA},
                limits={"cpu":(0,2), "ram":(0,12), "storage":(0,200)},
                recovery=Evidence("RESERVED", True, True, False, True, True, True, False, 0))
class CandidateTests(unittest.TestCase):
    def evaluate(self, x=None, **kw):
        args=dict(reviewed_stack=STACK, reviewed_sha=SHA, now=NOW)
        args.update(kw)
        result=review(fixture() if x is None else x, **args)
        self.assertFalse(result.live_authority)
        self.assertEqual(result.submits,0)
        self.assertEqual(result.execution,"DISABLED_OFFLINE_ONLY")
        self.assertEqual(result.authorization,"UNVERIFIED_OCI_CREATEJOB_404")
        return result

    def test_valid_fixture_never_authorizes(self):
        x=self.evaluate()
        self.assertEqual(x.admission,"FIXTURE_ADMISSION_MATCH")
        self.assertEqual(x.identity,"METADATA_MATCH_SIGNATURE_UNVERIFIED")
        self.assertEqual(x.quota,"QUOTA_MODEL_MATCH_BILLING_UNVERIFIED")
        self.assertEqual(x.recovery,"UNKNOWN_HOLD")

    def test_other_operations(self):
        for op in ("APPLY","PLAN","DESTROY","IMPORT_TF_STATE","CANCEL"):
            with self.subTest(op=op):
                self.assertEqual(self.evaluate({**fixture(),"operation":op}).admission,
                                 "BLOCKED_OPERATION_OR_STACK")

    def test_wrong_stack(self):
        self.assertEqual(self.evaluate({**fixture(),"stack_id":STACK+"x"}).admission,
                         "BLOCKED_OPERATION_OR_STACK")

    def test_exact_envelope(self):
        self.assertEqual(self.evaluate({**fixture(),"extra":True}).admission,"BLOCKED_ENVELOPE")
        self.assertEqual(self.evaluate({}).admission,"BLOCKED_ENVELOPE")

    def test_scope(self):
        for k,v in (("region","other"),("shape","other"),("ocpu",4),("ocpu",2.0),
                    ("ram_gb",24),("boot_gb",100),("tf_sha256","wrong")):
            with self.subTest(k=k,v=v):
                self.assertEqual(self.evaluate({**fixture(),k:v}).admission,"BLOCKED_SCOPE")

    def test_expired_window(self):
        self.assertEqual(self.evaluate(now=WINDOW+timedelta(days=14)).admission,"BLOCKED_WINDOW")

    def test_future_window(self):
        self.assertEqual(self.evaluate(now=WINDOW-timedelta(seconds=1)).admission,"BLOCKED_WINDOW")

    def test_naive_clock(self):
        self.assertEqual(self.evaluate(now=NOW.replace(tzinfo=None)).admission,"BLOCKED_ENVELOPE")

    def test_each_owner_gate_required(self):
        for k in ("owner_approved",)+OWNER_GATES:
            with self.subTest(k=k):
                x=fixture();x["approval"][k]=False
                self.assertEqual(self.evaluate(x).admission,"BLOCKED_APPROVAL")

    def test_approval_expired(self):
        x=fixture();x["approval"]["expires_at"]=NOW.isoformat()
        self.assertEqual(self.evaluate(x).admission,"BLOCKED_APPROVAL")

    def test_approval_bound_to_stack(self):
        x=fixture();x["approval"]["stack_id"]=STACK+"x"
        self.assertEqual(self.evaluate(x).admission,"BLOCKED_APPROVAL")

    def test_malformed_approval(self):
        self.assertEqual(self.evaluate({**fixture(),"approval":None}).admission,"BLOCKED_APPROVAL")

    def test_wrong_claims(self):
        for k in fixture()["claims"]:
            with self.subTest(k=k):
                x=fixture();x["claims"][k]="wrong"
                self.assertEqual(self.evaluate(x).identity,"BLOCKED_METADATA")

    def test_diagnostic_sha_denied(self):
        for sha in (DIAGNOSTIC_SHA,PROBE_SHA,"main","a"*40):
            self.assertEqual(self.evaluate(reviewed_sha=sha).identity,"BLOCKED_METADATA")

    def test_missing_limits(self):
        self.assertEqual(self.evaluate({**fixture(),"limits":{}}).quota,"BLOCKED_LIMITS")

    def test_quota_bound(self):
        for k,v in (("cpu",(1,2)),("ram",(1,12)),("storage",(151,50)),
                    ("cpu",(True,2)),("ram",(0,float("nan")))):
            with self.subTest(k=k,v=v):
                x=fixture();x["limits"][k]=v
                self.assertEqual(self.evaluate(x).quota,"BLOCKED_LIMITS")

    def test_recovery_absence_never_release(self):
        self.assertEqual(self.evaluate({**fixture(),"recovery":None}).recovery,"UNKNOWN_HOLD")

    def test_verified_audit_only_review(self):
        x=fixture();x["recovery"]=replace(x["recovery"],audit_coverage_verified=True)
        self.assertEqual(self.evaluate(x).recovery,"PRECALL_FAILURE_REVIEW_REQUIRED")

    def test_remote_write_uncertainty(self):
        x=fixture();x["recovery"]=replace(x["recovery"],matching_write_count=1)
        self.assertEqual(self.evaluate(x).recovery,"REMOTE_WRITE_REVIEW_REQUIRED")

    def test_diagnostic_not_production(self):
        x=fixture();x["recovery"]=replace(x["recovery"],receipt_status="VERIFIED_ACTIVE_DIAGNOSTIC_ONLY",observed_active=True)
        self.assertEqual(self.evaluate(x).recovery,"DIAGNOSTIC_ONLY")

    def test_receipt_is_sanitized(self):
        r=self.evaluate().receipt()
        self.assertEqual(r,self.evaluate().receipt())
        self.assertEqual(r["classification"],"OFFLINE_REVIEW_ONLY")
        self.assertNotIn(STACK,str(r));self.assertNotIn(SHA,str(r))
        self.assertEqual(len(r["review_digest"]),64)

    def test_wrong_input_type(self):
        self.assertEqual(self.evaluate([]).admission,"BLOCKED_ENVELOPE")
