"""OCI-Executor v0.2: offline review candidate, not a deployable executor.

No SDK client, network request, credential, job submission, activation, storage
mutation or permission grant. Existing guards are reused as pure functions.
A metadata or fixture pass is never a live authorization receipt.
"""
from dataclasses import dataclass, asdict, field
from datetime import datetime, timezone
import hashlib
import json

from engine import APPROVED_TF, REGION, SHAPE, OCPU, RAM, BOOT, Blocked, within_window, check_limits
from bounded_autonomy import check_plan_approval
from wif_trust import check_metadata
from reservation_assessment import Evidence, Assessment, assess

WINDOW = datetime(2026, 12, 9, 2, tzinfo=timezone.utc)
EXPECTED_SCOPE = (REGION, SHAPE, OCPU, RAM, BOOT, APPROVED_TF)
FIELDS = frozenset(("operation", "region", "shape", "ocpu", "ram_gb", "boot_gb",
                    "tf_sha256", "stack_id", "approval", "claims", "limits", "recovery"))
# These values are report labels only, never permission or execution decisions.
@dataclass(frozen=True)
class Review:
    admission: str
    identity: str
    authorization: str
    quota: str
    recovery: str
    execution: str = field(default="DISABLED_OFFLINE_ONLY", init=False)
    live_authority: bool = field(default=False, init=False)
    submits: int = field(default=0, init=False)

    def receipt(self):
        data = asdict(self)
        data["classification"] = "OFFLINE_REVIEW_ONLY"
        data["review_digest"] = hashlib.sha256(
            json.dumps(data, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()
        return data

def admission(req, reviewed_stack, now):
    if (not isinstance(req, dict) or set(req) != FIELDS or
            not isinstance(reviewed_stack, str) or
            not reviewed_stack.startswith("ocid1.ormstack.oc1.ap-singapore-1.") or
            not isinstance(now, datetime) or now.tzinfo is None or now.utcoffset() is None):
        return "BLOCKED_ENVELOPE"
    if req["operation"] != "PLAN_ONLY" or req["stack_id"] != reviewed_stack:
        return "BLOCKED_OPERATION_OR_STACK"
    scope = tuple(req[k] for k in ("region", "shape", "ocpu", "ram_gb", "boot_gb", "tf_sha256"))
    if scope != EXPECTED_SCOPE or any(type(req[k]) is not int for k in ("ocpu", "ram_gb", "boot_gb")):
        return "BLOCKED_SCOPE"
    if not within_window(WINDOW, now):
        return "BLOCKED_WINDOW"
    try:
        check_plan_approval(req["approval"], now, reviewed_stack, WINDOW)
    except (Blocked, ValueError, TypeError, KeyError, AttributeError, OverflowError):
        return "BLOCKED_APPROVAL"
    return "FIXTURE_ADMISSION_MATCH"

def identity_review(claims, reviewed_sha):
    try:
        check_metadata(claims, reviewed_sha)
    except (ValueError, TypeError, KeyError, AttributeError):
        return "BLOCKED_METADATA"
    return "METADATA_MATCH_SIGNATURE_UNVERIFIED"

def quota_review(limits):
    try:
        if not isinstance(limits, dict) or set(limits) != {"cpu", "ram", "storage"}:
            return "BLOCKED_LIMITS"
        check_limits(limits)
    except (Blocked, ValueError, TypeError, KeyError, OverflowError):
        return "BLOCKED_LIMITS"
    return "QUOTA_MODEL_MATCH_BILLING_UNVERIFIED"

def recovery_review(evidence):
    if (type(evidence) is not Evidence or
            not isinstance(evidence.receipt_status, str) or
            any(type(getattr(evidence, k)) is not bool for k in
                ("target_matches", "live_readback_verified", "precall_failure_observed",
                 "audit_read_succeeded", "audit_coverage_verified")) or
            any(v is not None and type(v) is not bool for v in
                (evidence.expected_active, evidence.observed_active)) or
            (evidence.matching_write_count is not None and
             (type(evidence.matching_write_count) is not int or evidence.matching_write_count < 0))):
        return Assessment.UNKNOWN_HOLD.value
    try:
        result = assess(evidence)
    except (ValueError, TypeError, AttributeError):
        return Assessment.UNKNOWN_HOLD.value
    # Even verified diagnostic activation is not a production authorization.
    return result.value if result is not Assessment.VERIFIED else "DIAGNOSTIC_ONLY"

def review(req, *, reviewed_stack, reviewed_sha, now):
    if not isinstance(req, dict):
        req = {}
    return Review(
        admission(req, reviewed_stack, now),
        identity_review(req.get("claims"), reviewed_sha),
        "UNVERIFIED_OCI_CREATEJOB_404",
        quota_review(req.get("limits")),
        recovery_review(req.get("recovery")),
    )
