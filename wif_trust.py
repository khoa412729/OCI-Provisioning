"""Offline-only candidate Trust builder; no OCI or GitHub requests.

Metadata checks do not verify JWT signatures or establish live authorization.
Always emits an INACTIVE candidate; never submits or activates a Trust.
"""
import json
import re
import sys

ISSUER = "https://token.actions.githubusercontent.com"
JWKS = ISSUER + "/.well-known/jwks"
REPOSITORY = "khoa412729/OCI-Executor"
REPOSITORY_ID = "1490752590"
AUDIENCE = "oci-ai-runtime"
WORKFLOW = REPOSITORY + "/.github/workflows/oci-executor.yml"
PROBE_SHA = "e36dcf147f6db39634e53d2fc4cdcf6da448beee"
DIAGNOSTIC_SHA = "364eb464e385f6e32c1dc35ed217a7d1cbb1f55e"
SCHEMA = "urn:ietf:params:scim:schemas:oracle:idcs:IdentityPropagationTrust"


def expected_claims(reviewed_sha):
    if (not isinstance(reviewed_sha, str)
            or not re.fullmatch(r"[0-9a-f]{40}", reviewed_sha)
            or len(set(reviewed_sha)) == 1
            or reviewed_sha in (PROBE_SHA, DIAGNOSTIC_SHA)):
        raise ValueError("A reviewed production reusable workflow SHA is required")
    return {
        "aud": AUDIENCE,
        "repository_id": REPOSITORY_ID,
        "ref": "refs/heads/main",
        "event_name": "schedule",
        "job_workflow_ref": WORKFLOW + "@" + reviewed_sha,
    }


def check_metadata(claims, reviewed_sha):
    required = {
        **expected_claims(reviewed_sha),
        "iss": ISSUER,
        "repository": REPOSITORY,
        "repository_visibility": "private",
        "job_workflow_sha": reviewed_sha,
    }
    if not isinstance(claims, dict):
        raise ValueError("Expected allowlisted claim metadata")
    for name, value in required.items():
        if claims.get(name) != value:
            raise ValueError("Claim mismatch: " + name)
    return True


def inactive_candidate(claims, reviewed_sha, runtime_client_id):
    check_metadata(claims, reviewed_sha)
    if (not isinstance(runtime_client_id, str)
            or not re.fullmatch(r"[A-Za-z0-9_-]{16,128}", runtime_client_id)
            or "placeholder" in runtime_client_id.lower()
            or runtime_client_id.lower().startswith("replace")):
        raise ValueError("Actual runtime OAuth client ID required")
    return {
        "schemas": [SCHEMA],
        "name": "oci-executor-runtime-trust",
        "active": False,
        "type": "JWT",
        "subjectType": "Resource",
        "issuer": ISSUER,
        "publicKeyEndpoint": JWKS,
        "allowImpersonation": True,
        "impersonatingResource": "githubactions",
        "oauthClients": [runtime_client_id],
        "claimValidations": [
            {"name": key, "value": value}
            for key, value in expected_claims(reviewed_sha).items()
        ],
        "claimPropagations": [
            "ext_repository_id", "ext_job_workflow_ref", "ext_event_name"
        ],
    }


def main():
    # Keep client ID and observed metadata in owner-local JSON; no secrets.
    # Input is a local file; stdout is an inactive candidate, never a receipt.
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python wif_trust.py owner-local-input.json")
    try:
        with open(sys.argv[1], encoding="utf-8") as f:
            data = json.load(f)
        candidate = inactive_candidate(data["claims"], data["reviewed_sha"],
                                       data["runtime_client_id"])
    except (OSError, ValueError, KeyError, TypeError):
        raise SystemExit("BLOCKED: invalid or incomplete owner-local evidence") from None
    print(json.dumps(candidate, indent=2))


if __name__ == "__main__":
    main()
