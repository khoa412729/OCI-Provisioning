# WIF administration recovery — 2026-12-10, ICT

Status: BLOCKED_EXPIRED_OWNER_SESSION_AND_UNPINNED_PRODUCTION_WORKFLOW; PLAN/APPLY LOCKED.

Live GitHub main at start: 36a65e2926e3a90ae290cbc0e8a1af3766b97e02. Development repo and Fundamentals accessible; OCI-Executor returns 404 to connector, consistent with isolation. Zenny online. Local session expiry inspection (only booleans emitted) confirms all three owner profiles OCI_PROVISIONING_OWNER, OCI_PROVISIONING_OWNER_VERIFY, OCI_PROVISIONING_OWNER_MIGRATION expired. No admin credential created/exported. User handoff reports runtime confidential app active and previous manual claims probe PASS; not independently verified in OCI this turn. Probe SHA e36dcf147f6db39634e53d2fc4cdcf6da448beee is never a production pin. Latest observed capacity run 48469217372 (04:04 UTC, prior evidence OUT_OF_HOST_CAPACITY); no later capacity run in latest ten Actions runs at this check. No current slot or schedule reliability claim.

## Administration path
Oracle documents an IDA OAuth app for trust CRUD, a separate non-admin runtime OAuth client for exchange, and general Identity Domains request signing. Oracle's self-managed Kubernetes WIF example also demonstrates owner-signed Trust POST using security_token; this is evidence of a supported alternative, not proof of this tenancy's authorization. Prefer interactive owner session reauthentication, then read-only list trusts and inspect the runtime app (sanitize results, no client secret). Confirm owner-scoped API authorization before proposing any write. If session-signed Trust CRUD is unavailable, stop; any separate temporary administrator app is owner-only and requires explicit review, never an unattended credential. No active trust created in this checkpoint.

## Inactive candidate
wif_trust.py is an offline-only builder. Requires exact reviewed reusable workflow SHA distinct from the earlier probe and owner-observed scheduled metadata. Five server-side exact claim rules: aud, immutable repository_id, main ref, schedule event, job_workflow_ref pinned to exact SHA. Candidate file name chosen: .github/workflows/oci-executor.yml in isolated repo. Actual job_workflow_ref and job_workflow_sha must be verified from a scheduled reusable workflow; no caller-controlled script, inputs, checkout ref or inherited secrets. The five rule limit prevents independently binding all caller-workflow fields; pinned reusable workflow must ignore caller inputs. Additional local checks private visibility, repository name, issuer and job_workflow_sha are defense-in-depth, not server signature validation. publicKeyEndpoint candidate uses GitHub JWKS; Oracle JWKS handling untested. App client ID belongs only in owner-local candidate, not repo. Output is always inactive, never auto-submitted. No trust credential or token stored.

Proposed propagated attributes: ext_repository_id, ext_job_workflow_ref, ext_event_name. Oracle identifies federated resource principals with identityfederateddomainapp. Candidate IAM must additionally bind the exact domain OCID and propagated attributes, and test actual attribute mapping. Start with read-only scoped permissions; no broad grants. Resource Manager CreateJob requires ORM_JOB_MANAGE plus ORM_STACK_USE; old conditional 404 remains unresolved. Underlying network access to root subnet needs separately scoped operation/resource conditions, with no permission to create/update root network. Do not grant unconditioned manage orm-jobs, root compute, or direct launch. Actual PLAN-only approval and Apply approval remain separate.

## Acceptance sequence
1. Interactive owner authentication; read-only Trust list, domain type, app role/scope and existing policies; verify no unexpected trusts or principals.
2. Review immutable production reusable workflow in isolated repository; capture scheduled claim metadata (not the raw JWT). Do not trust the manual probe.
3. Owner-local inactive candidate, explicit review, create/read back inactive Trust only if allowed and desired. Separately approve activation for non-admin exchange-only validation.
4. Confirm actual RPST issuance using runtime app and proof-of-possession key with TLS validation, short lifetime (20 min default), no token/key logging. Independently verify negative real signed JWTs for wrong audience/repo/ref/event/workflow and other caller. A local mismatch test is not an Oracle rejection receipt.
5. Scoped IAM read-only positive/negative API tests, then separately reviewed PLAN-only job authorization and explicit fresh PLAN approval. Do not use an Apply attempt as a permission test.
6. Billing/free-tier evidence, current capacity, exact structured PLAN, quota, idempotency, and production dry-run/approval before registering automated apply. No changes to existing approval flags, monitor workflow, scope, or credentials in this checkpoint. No VPS created or job submitted.

References:
- https://docs.oracle.com/en-us/iaas/Content/Identity/api-getstarted/token_exchange_grant_type_workload_id-federation.htm
- https://docs.oracle.com/en-us/iaas/Content/Identity/api-getstarted/api-managing-authorization.htm
- https://blogs.oracle.com/cloud-infrastructure/workload-identity-for-self-managed-k8s
- https://blogs.oracle.com/cloud-infrastructure/wif-with-ephemeral-rpst
- https://docs.oracle.com/en-us/iaas/tools/oci-cli/latest/oci_cli_docs/cmdref/identity-domains/identity-propagation-trust/create.html
- https://docs.oracle.com/en-us/iaas/Content/Identity/policyreference/resourcemanagerpolicyreference.htm
- https://docs.github.com/en/actions/reference/security/oidc

## Actual CI evidence
Source 696c53a656891dfd3899dacb0b67e14ecfad0e47: Actions run 48551400176, job 149169095642 completed success. Decoded log at 12:59:49 UTC: Ran 156 tests in 0.053s; OK; all 13 WIF metadata tests passed. Existing module compilation succeeded. This is offline evidence only, not Oracle trust validation. On Zenny, existing CLI help confirmed security-token session authentication flags and Trust list endpoint requirement. Started supervised browser login for short 60-minute OCI_PROVISIONING_OWNER_WIF session, PID 18060; no completed authentication evidenced yet. No OCI write, PLAN, Apply or VPS creation. Owner login required; once authenticated, next step is read-only Trust and runtime app inspection.
