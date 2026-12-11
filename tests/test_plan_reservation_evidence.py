import unittest
from dataclasses import replace, asdict
from plan_reservation_evidence import Evidence, Review, review

FULL=Evidence(reservation_sha256="a"*64,original_response_sha256="b"*64,
 audit_reference_sha256="c"*64,original_response_independent=True,
 original_request_id_matches_audit=True,audit_reference_matches_event=True,
 principal_matches=True,operation_matches=True,stack_matches=True,time_matches=True,
 audit_status=404,original_status=404,audit_complete_verified=True,
 principal_events=1,near_attempt_jobs=0,active_jobs=0,successful_apply=0,
 reservation_unchanged=True)

class TestPlanReservationEvidence(unittest.TestCase):
    def check(self,e,status):
        r=review(e)
        self.assertEqual(r.decision,status)
        self.assertFalse(r.retry_authorized)
        self.assertFalse(r.release_authorized)
        self.assertFalse(r.apply_authorized)
        return r
    def test_complete_is_only_review(self):
        self.check(FULL,"DENIAL_EVIDENCE_REVIEW_REQUIRED")
    def test_reference_is_not_original(self):
        r=self.check(replace(FULL,original_response_sha256=None,
          original_response_independent=False,original_request_id_matches_audit=False,
          original_status=None),"REVIEW_REQUIRED_HOLD")
        self.assertIn("original_response_sha256",r.missing)
    def test_duplicate_source(self):
        self.check(replace(FULL,original_response_sha256=FULL.audit_reference_sha256),"REVIEW_REQUIRED_HOLD")
    def test_all_missing_flags(self):
        for k in ("original_response_independent","original_request_id_matches_audit",
                  "audit_reference_matches_event","principal_matches","operation_matches",
                  "stack_matches","time_matches","audit_complete_verified"):
            with self.subTest(k=k):
                self.check(replace(FULL,**{k:False}),"REVIEW_REQUIRED_HOLD")
    def test_unknown_counts(self):
        for k in ("principal_events","near_attempt_jobs","active_jobs","successful_apply"):
            with self.subTest(k=k):
                self.check(replace(FULL,**{k:None}),"REVIEW_REQUIRED_HOLD")
    def test_conflicts(self):
        for k in ("near_attempt_jobs","active_jobs","successful_apply"):
            with self.subTest(k=k):
                self.check(replace(FULL,**{k:1}),"JOB_CONFLICT_HOLD")
    def test_ambiguous_events(self):
        self.check(replace(FULL,principal_events=2),"AMBIGUOUS_AUDIT_HOLD")
    def test_no_event(self):
        self.check(replace(FULL,principal_events=0),"REVIEW_REQUIRED_HOLD")
    def test_timeout_or_success(self):
        for n in (200,202,403,500,504):
            self.check(replace(FULL,original_status=n),"NON_DENIAL_OR_UNCERTAIN_HOLD")
    def test_integrity(self):
        self.check(replace(FULL,reservation_unchanged=False),"RESERVATION_INTEGRITY_HOLD")
    def test_wrong_types(self):
        for kwargs in ({"active_jobs":False},{"principal_events":-1},{"audit_status":"404"},
                       {"original_response_sha256":"invalid"},{"principal_matches":1}):
            self.check(replace(FULL,**kwargs),"INVALID_EVIDENCE_HOLD")
        self.check(asdict(FULL),"INVALID_EVIDENCE_HOLD")
    def test_authority_not_constructor_field(self):
        with self.assertRaises(TypeError):
            Review("test",retry_authorized=True)

if __name__=="__main__": unittest.main()
