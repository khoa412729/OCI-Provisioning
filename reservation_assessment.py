"""Read-only reservation reconciliation assessment.

This module cannot mutate receipts, submit requests, authorize retries, or
activate a Trust. Missing/ambiguous evidence is always a hold.
"""
from dataclasses import dataclass
from enum import Enum


class Assessment(str, Enum):
    VERIFIED = "VERIFIED"
    PRECALL_FAILURE_REVIEW_REQUIRED = "PRECALL_FAILURE_REVIEW_REQUIRED"
    REMOTE_WRITE_REVIEW_REQUIRED = "REMOTE_WRITE_REVIEW_REQUIRED"
    UNKNOWN_HOLD = "UNKNOWN_HOLD"


@dataclass(frozen=True)
class Evidence:
    receipt_status: str
    target_matches: bool = False
    expected_active: bool | None = None
    observed_active: bool | None = None
    live_readback_verified: bool = False
    precall_failure_observed: bool = False
    audit_read_succeeded: bool = False
    audit_coverage_verified: bool = False
    matching_write_count: int | None = None


def assess(e: Evidence) -> Assessment:
    if (not e.target_matches or not e.live_readback_verified
            or type(e.expected_active) is not bool
            or type(e.observed_active) is not bool):
        return Assessment.UNKNOWN_HOLD
    if (e.receipt_status == "VERIFIED_ACTIVE_DIAGNOSTIC_ONLY"
            and e.observed_active is e.expected_active):
        return Assessment.VERIFIED
    if e.receipt_status not in {
        "RESERVED", "PATCH_RETURNED", "PATCH_ERROR", "PATCH_UNCERTAIN"
    }:
        return Assessment.UNKNOWN_HOLD
    if (e.observed_active is e.expected_active
            or e.receipt_status == "PATCH_RETURNED"
            or (type(e.matching_write_count) is int and e.matching_write_count > 0)):
        return Assessment.REMOTE_WRITE_REVIEW_REQUIRED
    if (e.receipt_status == "RESERVED"
            and e.precall_failure_observed
            and e.audit_read_succeeded
            and e.audit_coverage_verified
            and type(e.matching_write_count) is int
            and e.matching_write_count == 0):
        return Assessment.PRECALL_FAILURE_REVIEW_REQUIRED
    return Assessment.UNKNOWN_HOLD
