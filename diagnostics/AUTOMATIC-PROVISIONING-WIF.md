# Automatic provisioning: proposed workload-identity architecture

Status: DESIGN_CANDIDATE / APPLY_LOCKED — 2026-12-09.
This is an architecture change proposal, not a deployed identity or a verified write path.

## Why change
- Existing root-stack PLAN-only CreateJob rejected with HTTP 404, verified by Audit. Exact denied predicate unavailable. Existing API signer remains read-only for operational purposes; retain receipt and policy. No retry, no widening root IAM, no owner automation.
- GitHub Free private repo lacks environment-secret isolation. Current repository metadata also confirms connected integration has admin and push permission. Do not store a provisioning signing key or privileged client secret there.
- Oracle's 2026-08-26 workload federation release supports external GitHub JWT to short-lived resource principal session token exchange. Free IAM domain lists 30 Identity Propagation Trust objects. This is published product capability, not proof of enablement or zero-cost applicability in this tenancy. Token exchange requires an authenticated non-admin OAuth client (or OCI service/instance principal); it is not secretless by default.
- OCI Functions is not a confirmed free-only persistent runner: official getting-started lists a paid account prerequisite. Do not adopt.

## Preferred target (subject to owner review and live gates)
Use an isolated owner-controlled execution repository excluded from assistant/connector write access, fixed reviewed workflow, short-lived workload federation. Reuse current controller, quota, state, structured plan, idempotency and capacity guards; do not build another provisioning engine. Keep original repo for read-only monitor and development. No new runtime VM just for provisioning. Do not create an administrator client or trust through unattended assistant automation; owner performs control-plane setup using approved console/official workflow, with a separately scoped non-admin exchange client. Protect the exchange secret in the isolated repository; never share or store administrator credentials there. No new secret in the current repo.

Trust must verify issuer signature, audience and token time, require exact immutable execution repository ID, scheduled event, main ref and exact pinned reusable workflow reference including commit SHA (five exact claim validations including audience, subject to live claim schema verification). The reusable workflow accepts no caller-controlled source, script or target inputs, executes reviewed code at its pinned SHA, and does not inherit secrets indiscriminately. Negative checks for wrong repo/ref/event/workflow/audience must fail token exchange; check trust revocation and RPST lifetime (prefer documented default 20 min). Verify OAuth app availability and quotas in existing Free domain before creating anything. No paid upgrade. No activation until actually verified.

## IAM boundary
Candidate: a dedicated compartment containing only the approved stack/target, with server-side quota restrictions; verify whether moving the current stack is supported and how its pinned variables/network dependencies would change. No migration, resource creation, new compartment, or policy change in this checkpoint. Need explicit approval of migration and exact policy diff. Use compartment boundary instead of relying exclusively on the previously rejected target.stack.id predicate; retain documented PLAN/APPLY operation restrictions and CreateJob-only intent where supported. OCI Resource Manager Apply also requires underlying resource permissions; derive exact minimum from reviewed source and official API permissions. No unrestricted manage all-resources, no destroy permission, no root compute management, no direct LaunchInstance fallback. IAM authorization and negative-scope checks must be demonstrated without attempting unapproved/destructive operations. Compartment quota enforcement and existing networking implications must be verified, not inferred from local guards. If Oracle cannot enforce scope, remain blocked. Cost guard must demonstrate no premium jobs, one 2 OCPU/12 GB A1 and 50 GB/10 VPU boot in home region, available Always Free entitlements, no nonfree charge or upgrade. Do not claim quotas alone prove one instance or billing.

## Ordered activation gates
1. Owner review of dedicated compartment migration and owner-isolated runner/federation setup; verify Free domain and service limits, no new paid service. Stop if not supported.
2. Inspect exact destination stack/variables/network; repin approved source only after review. Preserve prior historical acceptance, require a new actual PLAN for changed scope.
3. Validate federation and permissions read-only; validate trust rejection using non-mutating tests. Do not use owner credentials as substitute.
4. Explicitly approve one scoped real PLAN; prove success and exact structured scope. Separate approval for Apply within bounded window. Revalidate actual billing and capacity.
5. Only then register reviewed owner-controlled schedule, run single-writer/idempotent guarded controller, prevent duplicate attempts and stop after one verified RUNNING VPS. No activation from design-only evidence.
6. Revoke trust/client when done or expired; review actual costs and inventory. No automatic renewal or charge.

## Existing evidence
Current baseline f05c68584bfbce5d07e20ded3f3f0fca717adcc1: 131/131 offline tests; successful owner-console PLAN and read-only revalidation. Automatic monitor schedule succeeded run 48304483155, 2026-12-09 12:43:29 UTC OUT_OF_HOST_CAPACITY. No additional scheduled run found at this review. Existing monitor remains unchanged. No changes to OCI, credentials, permissions, schedules, billing or provisioning flags.

## References
- https://docs.oracle.com/en-us/iaas/releasenotes/identity/jwt_to_rpst_token_exchange_for_workload_identity_federation.htm
- https://docs.oracle.com/en-us/iaas/Content/Identity/api-getstarted/token_exchange_grant_type_workload_id-federation.htm
- https://docs.oracle.com/en-us/iaas/Content/Identity/sku/overview.htm
- https://docs.oracle.com/en-us/iaas/Content/Security/Reference/resourcemanager_security.htm
- https://docs.oracle.com/en-us/iaas/Content/Quotas/Concepts/resourcequotas.htm
- https://docs.github.com/en/actions/reference/security/oidc
- https://docs.github.com/en/actions/how-tos/secure-your-work/security-harden-deployments/oidc-with-reusable-workflows
- https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments
