"""Read-only PLAN failure evidence classification. No release or retry path."""
from dataclasses import dataclass, field
import re

HEX = re.compile(r"[0-9a-f]{64}")

@dataclass(frozen=True)
class Evidence:
    reservation_sha256: str
    original_response_sha256: str | None = None
    audit_reference_sha256: str | None = None
    original_response_independent: bool = False
    original_request_id_matches_audit: bool = False
    audit_reference_matches_event: bool = False
    principal_matches: bool = False
    operation_matches: bool = False
    stack_matches: bool = False
    time_matches: bool = False
    audit_status: int | None = None
    original_status: int | None = None
    audit_complete_verified: bool = False
    principal_events: int | None = None
    near_attempt_jobs: int | None = None
    active_jobs: int | None = None
    successful_apply: int | None = None
    reservation_unchanged: bool = False

@dataclass(frozen=True)
class Review:
    decision: str
    missing: tuple[str, ...] = ()
    retry_authorized: bool = field(default=False, init=False)
    release_authorized: bool = field(default=False, init=False)
    apply_authorized: bool = field(default=False, init=False)

def digest(value):
    return isinstance(value, str) and HEX.fullmatch(value) is not None

def review(e):
    if type(e) is not Evidence:
        return Review("INVALID_EVIDENCE_HOLD")
    flags = ("original_response_independent", "original_request_id_matches_audit",
             "audit_reference_matches_event", "principal_matches", "operation_matches",
             "stack_matches", "time_matches", "audit_complete_verified", "reservation_unchanged")
    counts = ("principal_events", "near_attempt_jobs", "active_jobs", "successful_apply")
    if (not digest(e.reservation_sha256) or
        any(v is not None and not digest(v) for v in (e.original_response_sha256,e.audit_reference_sha256)) or
        any(type(getattr(e,k)) is not bool for k in flags) or
        any(v is not None and (type(v) is not int or v<0) for v in (getattr(e,k) for k in counts)) or
        any(v is not None and (type(v) is not int or not 100<=v<=599) for v in (e.original_status,e.audit_status))):
        return Review("INVALID_EVIDENCE_HOLD")
    if not e.reservation_unchanged:
        return Review("RESERVATION_INTEGRITY_HOLD")
    if any(v is not None and v>0 for v in (e.near_attempt_jobs,e.active_jobs,e.successful_apply)):
        return Review("JOB_CONFLICT_HOLD")
    if e.principal_events is not None and e.principal_events>1:
        return Review("AMBIGUOUS_AUDIT_HOLD")
    if any(v is not None and v!=404 for v in (e.original_status,e.audit_status)):
        return Review("NON_DENIAL_OR_UNCERTAIN_HOLD")
    missing = [k for k in flags if not getattr(e,k)]
    missing += [k for k in ("original_response_sha256","audit_reference_sha256") if not getattr(e,k)]
    missing += [k for k in ("original_status","audit_status") if getattr(e,k)!=404]
    missing += [k for k in counts if getattr(e,k)!=(1 if k=="principal_events" else 0)]
    if (e.original_response_sha256 is not None and
        e.original_response_sha256==e.audit_reference_sha256):
        missing.append("independent_source_required")
    if missing:
        return Review("REVIEW_REQUIRED_HOLD",tuple(missing))
    # Even a complete asserted evidence bundle is not an authenticated approval.
    # No execution or reservation mutation is implemented here.
    return Review("DENIAL_EVIDENCE_REVIEW_REQUIRED")
