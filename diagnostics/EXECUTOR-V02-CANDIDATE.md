# OCI-Executor v0.2 — isolated offline candidate

Baseline: 07607f11b03d37ad26a4fb625569a3eb50cde73d. Keep main pinned for the existing capacity scheduler. This is development in OCI-Provisioning, not installation in OCI-Executor.

- Admission: exact original window, current Terraform source pin, reviewed stack, Singapore A1 2 OCPU/12 GB/50 GB, existing PLAN-only approval validation.
- Identity: reuse wif_trust.check_metadata; metadata never establishes signature validity, actual exchange, or a production identity.
- Authorization: explicit UNVERIFIED_OCI_CREATEJOB_404, regardless of synthetic fixture result. No IAM policy changes or suggested weaker permission.
- Quota: reuse engine.check_limits; cannot establish billing or Always Free eligibility.
- Recovery: reuse reservation_assessment; a matching diagnostic receipt cannot authorize production. No reservation mutation, retry, activation or job submission.
- Execution: deliberately disabled, no SDK client or network calls. Receipt is a sanitized deterministic review fingerprint, not an execution or durable dedup receipt.

Run from repository root: python -m unittest discover -s tests -p test_executor_candidate.py -v . Existing offline CI may also run on a development branch. No new workflow or scheduler. No secret, credential, live receipt, client ID, or actual stack ID added. Keep the administration boundary and original cost/approval/idempotency gates. Do not merge or deploy merely because tests pass.

Outstanding: supported Trust recovery, live production WIF, least-privilege CreateJob authorization, current independent cost and quota evidence, fresh PLAN and explicit Apply approval. Candidate does not resolve IAM 404 or tool restrictions; no OCI mutation or permission expansion is required or authorized by its output.
