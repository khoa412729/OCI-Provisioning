# Administration boundary and supported recovery — 2026-12-10

Status: BLOCKED_SUPPORTED_RECOVERY / PLAN_AND_APPLY_LOCKED. This checkpoint changes governance and documentation only, not runtime or OCI state.

## Separation of responsibility
- Development and assurance: OCI-Provisioning, source review, offline CI, read-only evidence and diagnostics. No privileged credentials in the development repository.
- Administration: owner-controlled OCI official administration and support process. Existing diagnostic trust is preserved; no alternate execution path for the blocked action, no automatic reset, no additional admin application or IAM grant. Resolve the tool restriction and incomplete recovery evidence before any further mutation.
- Execution: isolated OCI-Executor, only after separately reviewed federation, real least-privilege authorization, cost and quota gates, fresh PLAN, and explicit Apply approval. No owner session used for unattended operation. Existing isolated claims-only workflow remains non-production.
- Capacity monitoring: retain existing read-only monitor and original activation window. Last live supervised capacity report 2026-12-10 16:14:54 UTC, OUT_OF_HOST_CAPACITY. Scheduled delivery reliability remains unverified. No new schedule or reset.

## Current evidence and gates
1. Exact diagnostic Trust was created inactive (HTTP 201 and readback 12/12). Later owner approved diagnostic activation, but local SDK validation failed before the PATCH call. The local source defect was corrected. Prior tool safety blocks are unresolved. Last verified remote state inactive; archived reservation preserved. Audit across two compartments saw 17 events, only prior creation POST 201; completeness not established. Recovery assessment UNKNOWN_HOLD. No retry authorization inferred from file absence.
2. Seek supported recovery guidance from OpenAI Support regarding the tool errors. Report accurate reproduction and scope, not a request to disable safety. Separately ask Oracle about audit completeness and least-privilege CreateJob authorization through free-tier support. Do not expose raw tokens, secrets, IDs, local config, or screenshots containing such data. Share request IDs only privately with Oracle when required. No paid support upgrade.
3. Until recovery is explicitly resolved with adequate evidence, keep activation and token exchange on hold. Diagnostic success is not production identity or authorization. Production requires reviewed immutable scheduled reusable workflow and independent real positive/negative tests.
4. Historical PLAN-only 404 remains unresolved; do not relax conditions or treat federation as a fix. The root-stack policy and private-repo environment credential examples in older owner setup are historical and superseded by the compartment migration and isolated executor. No production activation via those examples.
5. Before any later Apply, independently verify all existing quota, cost, billing, network, identity, exact Terraform scope, capacity and idempotency gates. Do not modify or bypass any guard.

## Support messages — drafts only, not submitted

OpenAI Support:
On 10 December 2026, approximately 23:00–23:40 ICT, ChatGPT with Remote Desktop Commander returned “This tool call was blocked by OpenAI's safety checks” during an owner-authorized OCI administration recovery. A later read-only diagnostic was also blocked. Other GitHub and remote diagnostics had succeeded earlier. The affected OCI test trust remains inactive; no production provisioning or privilege expansion is requested. Please help identify the supported way to diagnose this restriction and whether the read-only diagnostic can be reviewed. I am not requesting a bypass or disabling safety checks. Sanitized timestamps and the conversation link can be supplied privately if required.

Oracle Free Tier Support Chat / Cloud Customer Connect:
We have a Default identity domain with a single inactive diagnostic Identity Propagation Trust and a non-admin confidential client, intended for GitHub OIDC JWT-to-RPST testing. Please clarify the supported audit evidence for confirming absence of a Trust PATCH, including ingestion delays and scope. Separately, our prior Resource Manager CreateJob PLAN-only request returned HTTP 404 despite scoped reads working. We want to preserve least privilege, not broaden IAM; see diagnostics/PLAN-404.md for the sanitized question and exact condition names. No paid upgrade requested.

## References
- https://help.openai.com/en/articles/6614161-how-can-i-contact-support
- https://docs.oracle.com/en-us/iaas/Content/GSG/support/getting-help.htm
- https://docs.oracle.com/en-us/iaas/Content/GSG/Tasks/contactingsupport.htm
- https://docs.oracle.com/en-us/iaas/Content/Identity/api-getstarted/token_exchange_grant_type_workload_id-federation.htm
- https://docs.oracle.com/en-us/iaas/Content/Identity/policyreference/resourcemanagerpolicyreference.htm

No support message sent, no activation, no credential changes, no OCI write, no new workflow, no PLAN or Apply. No current capacity claim.
