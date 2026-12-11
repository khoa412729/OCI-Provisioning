"""Pure synthetic integration replay for the offline Executor candidate.

No adapter callable, SDK, network, secrets, durable writes or actual execution.
Events and request IDs are fixtures, not trusted live receipts. No return value
grants authority to submit a job, repeat a request, or clear a real reservation.
"""
from dataclasses import dataclass, replace, field
import hashlib
import json
import re

from executor_candidate import review
from reservation_assessment import Evidence

LABEL = "SYNTHETIC_INTEGRATION_ONLY"
OUTCOMES = frozenset(("SUCCESS", "DENIED", "TIMEOUT", "UNKNOWN"))
TERMINAL = frozenset(("RECONCILED_FIXTURE", "DENIED_HOLD", "UNCERTAIN_HOLD", "CONFLICT_HOLD"))

def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                     allow_nan=False).encode()).hexdigest()

@dataclass(frozen=True)
class Replay:
    fixture_id: str
    request_digest: str
    review_digest: str
    state: str = "FIXTURE_RESERVED"
    event_digest: str = ""
    fixture_events: int = 0
    approval_digest: str = ""
    live_authority: bool = field(default=False, init=False)
    actual_submits: int = field(default=0, init=False)

    def receipt(self):
        return {"classification": LABEL, "fixture_id": self.fixture_id,
                "request_digest": self.request_digest, "review_digest": self.review_digest,
                "approval_digest": self.approval_digest,
                "state": self.state, "event_digest": self.event_digest,
                "fixture_events": self.fixture_events, "live_authority": False,
                "actual_submits": 0}

def start(fixture_id, request, *, reviewed_stack, reviewed_sha, now):
    # Only explicitly synthetic identifiers and input; do not pass live envelopes.
    if not isinstance(fixture_id, str) or not re.fullmatch(r"fixture-[a-z0-9-]{1,48}", fixture_id):
        return None, "BLOCKED_FIXTURE_ID"
    if (not isinstance(request, dict) or
            not isinstance(reviewed_stack, str) or
            not reviewed_stack.endswith(".synthetic-fixture") or
            type(request.get("recovery")) is not Evidence):
        return None, "BLOCKED_FIXTURE_SCOPE"
    checked = review(request, reviewed_stack=reviewed_stack, reviewed_sha=reviewed_sha, now=now)
    if (checked.admission != "FIXTURE_ADMISSION_MATCH" or
        checked.identity != "METADATA_MATCH_SIGNATURE_UNVERIFIED" or
        checked.quota != "QUOTA_MODEL_MATCH_BILLING_UNVERIFIED"):
        return None, "BLOCKED_REVIEW"
    # Production remains unverified even if these checks pass. Model only the
    # existing UNKNOWN_HOLD fixture; never turn a recovery receipt into approval.
    if checked.recovery != "UNKNOWN_HOLD":
        return None, "BLOCKED_RECOVERY_MODEL"
    # Bind a fixture to the exact modeled inputs; no raw request is returned.
    try:
        from dataclasses import asdict
        envelope = dict(request)
        envelope["recovery"] = asdict(request["recovery"])
        request_digest = fingerprint(envelope)
    except (TypeError, ValueError, KeyError):
        return None, "BLOCKED_FIXTURE_FORMAT"
    # A normalized approval issuance binds all variants of the same fixture approval.
    from engine import utc
    issued = utc(request["approval"]["issued_at"]).isoformat()
    approval_digest = fingerprint({"stack": reviewed_stack, "operation": "PLAN_ONLY", "issued": issued})
    return Replay(fixture_id, request_digest, checked.receipt()["review_digest"],
                  approval_digest=approval_digest), "FIXTURE_RESERVED"

def transition(state, event):
    if type(state) is not Replay:
        return None, "BLOCKED_STATE"
    # Do not accept arbitrary or production receipt shapes.
    if (not isinstance(event, dict) or set(event) !=
            {"classification", "fixture_id", "request_digest", "review_digest", "outcome"} or
            event["classification"] != LABEL or
            event["fixture_id"] != state.fixture_id or
            event["request_digest"] != state.request_digest or
            event["review_digest"] != state.review_digest or
            not isinstance(event["outcome"], str) or event["outcome"] not in OUTCOMES):
        return replace(state, state="CONFLICT_HOLD"), "RECEIPT_CONFLICT"
    digest = fingerprint(event)
    if state.state in TERMINAL:
        if state.event_digest and state.event_digest == digest:
            return state, "DUPLICATE_FIXTURE_NOOP"
        return replace(state, state="CONFLICT_HOLD"), "TERMINAL_CONFLICT"
    if state.state != "FIXTURE_RESERVED":
        return replace(state, state="CONFLICT_HOLD"), "UNEXPECTED_STATE"
    next_state = {"SUCCESS":"RECONCILED_FIXTURE", "DENIED":"DENIED_HOLD",
                  "TIMEOUT":"UNCERTAIN_HOLD", "UNKNOWN":"UNCERTAIN_HOLD"}[event["outcome"]]
    return replace(state, state=next_state, event_digest=digest, fixture_events=1), next_state
