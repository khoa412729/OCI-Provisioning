# Supervised console handoff (active fallback; no automatic Apply)
 
Decision 2026-12-09: after a single scoped CreateJob request was rejected by OCI IAM, stop trying to provision through that identity. Preserve it for read-only verification; do not alter its permissions, retry the rejected request, or use owner automation as a substitute. The previous attempt receipt is preserved. Automatic capacity monitoring remains separate. The owner can use the normal Oracle Console under existing owner authority to initiate one new PLAN, with explicit review and no Apply. This is a human-controlled deployment path, not proof of unattended execution.

## Owner action, one time
- In Oracle Console, Developer Services > Resource Manager > Stacks > ai-runtime-01-stack, review the existing stack (do not edit it).
- Choose Plan; review that the request is PLAN, not Apply or Destroy; provider upgrade disabled if offered; default/free job only, no premium. Use no other stack, no new resources or account upgrade. Do not proceed if paid option or uncertain scope.
- Create the PLAN job only. Wait for the normal job to finish in console, then notify the assistant. This is a separate owner action, not a retry of the consumed API approval.
- Assistant runs supervised_handoff.py --profile <local-profile> with the existing non-admin credential. It inspects only a single new successful PLAN created after the 07:33 UTC rejected request, with current source and variables, logs, JSON, exact 2/12/50/10 scope, network, quota and inventory checks. Supervised review only: maximum PLAN age 24 hours; every review repeats full live preflight, exact source/variables/log/structured JSON and concurrent-state checks. Review evidence is valid for at most five minutes and never authorizes Apply. Autonomous engine's two-hour gate is unchanged. A new review is required if the evidence expires or any job or infrastructure changes. Capacity and billing remain separate gates.
- PASS_STRUCTURED_PLAN_ONLY does not authorize Apply. Owner billing evidence and specific separate Apply approval still needed. If all pass, owner may review a single Apply from that exact saved PLAN in Console; no automatic Apply workflow or write credential activated. No testing via direct instance launch, new stack or direct Apply.
- A failed/stale/ambiguous job remains blocked; do not auto-retry. Unattended Apply stays deferred until proven narrow IAM and isolation.

This fallback does not solve OCI IAM authorization, guarantee zero future cost or enable automatic provisioning. It removes dependence on the broken automated PLAN submission for supervised deployment.

Oracle Console allows selection of the latest generated plan job (https://docs.oracle.com/en-us/iaas/Content/ResourceManager/Tasks/create-job-apply.htm); the 24-hour and five-minute limits are local conservative review policies, not Oracle limits or guarantees of unchanged remote state. Never use Automatically approve. No new automatic execution rights.
