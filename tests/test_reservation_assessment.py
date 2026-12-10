import unittest
from dataclasses import replace
from reservation_assessment import Assessment, Evidence, assess


class ReservationAssessmentTests(unittest.TestCase):
    def setUp(self):
        self.e = Evidence(
            receipt_status="RESERVED", target_matches=True,
            expected_active=True, observed_active=False,
            live_readback_verified=True, precall_failure_observed=True,
            audit_read_succeeded=True, audit_coverage_verified=True,
            matching_write_count=0,
        )

    def test_precall_review_only(self):
        self.assertEqual(assess(self.e), Assessment.PRECALL_FAILURE_REVIEW_REQUIRED)

    def test_incomplete_coverage_holds(self):
        self.assertEqual(assess(replace(self.e, audit_coverage_verified=False)),
                         Assessment.UNKNOWN_HOLD)

    def test_audit_failure_holds(self):
        self.assertEqual(assess(replace(self.e, audit_read_succeeded=False)),
                         Assessment.UNKNOWN_HOLD)

    def test_missing_write_count_holds(self):
        self.assertEqual(assess(replace(self.e, matching_write_count=None)),
                         Assessment.UNKNOWN_HOLD)

    def test_bool_count_holds(self):
        self.assertEqual(assess(replace(self.e, matching_write_count=False)),
                         Assessment.UNKNOWN_HOLD)

    def test_negative_count_holds(self):
        self.assertEqual(assess(replace(self.e, matching_write_count=-1)),
                         Assessment.UNKNOWN_HOLD)

    def test_missing_precall_evidence_holds(self):
        self.assertEqual(assess(replace(self.e, precall_failure_observed=False)),
                         Assessment.UNKNOWN_HOLD)

    def test_wrong_target_holds(self):
        self.assertEqual(assess(replace(self.e, target_matches=False)),
                         Assessment.UNKNOWN_HOLD)

    def test_missing_readback_holds(self):
        self.assertEqual(assess(replace(self.e, live_readback_verified=False)),
                         Assessment.UNKNOWN_HOLD)

    def test_remote_active_requires_review(self):
        self.assertEqual(assess(replace(self.e, observed_active=True)),
                         Assessment.REMOTE_WRITE_REVIEW_REQUIRED)

    def test_write_audit_requires_review(self):
        self.assertEqual(assess(replace(self.e, matching_write_count=1)),
                         Assessment.REMOTE_WRITE_REVIEW_REQUIRED)

    def test_patch_returned_requires_review(self):
        self.assertEqual(assess(replace(self.e, receipt_status="PATCH_RETURNED")),
                         Assessment.REMOTE_WRITE_REVIEW_REQUIRED)

    def test_uncertain_holds(self):
        self.assertEqual(assess(replace(self.e, receipt_status="PATCH_UNCERTAIN")),
                         Assessment.UNKNOWN_HOLD)

    def test_patch_error_holds(self):
        self.assertEqual(assess(replace(self.e, receipt_status="PATCH_ERROR")),
                         Assessment.UNKNOWN_HOLD)

    def test_verified(self):
        self.assertEqual(assess(replace(self.e, receipt_status="VERIFIED_ACTIVE_DIAGNOSTIC_ONLY",
                                        observed_active=True)), Assessment.VERIFIED)

    def test_verified_receipt_conflict_holds(self):
        self.assertEqual(assess(replace(self.e, receipt_status="VERIFIED_ACTIVE_DIAGNOSTIC_ONLY")),
                         Assessment.UNKNOWN_HOLD)

    def test_unknown_status_holds(self):
        self.assertEqual(assess(replace(self.e, receipt_status="INVALID")),
                         Assessment.UNKNOWN_HOLD)

    def test_missing_observed_state_holds(self):
        self.assertEqual(assess(replace(self.e, observed_active=None)),
                         Assessment.UNKNOWN_HOLD)


if __name__ == "__main__":
    unittest.main()
