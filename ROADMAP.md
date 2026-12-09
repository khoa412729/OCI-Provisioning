# OCI-Provisioning — Guarded Automatic Provisioning Roadmap

Updated 2026-12-09 (ICT). Source baseline: b4297752d963e7bd100752fbc18b9a4fc7ccafe1. Latest checkpoint: BLOCKED_NETWORK_BILLING_LIVE_READ_ONLY (80/80 regression; 11:22 ICT).

## Objective and hard constraints
Provision at most one ai-runtime-01 VM.Standard.A1.Flex, 2 OCPU / 12 GB RAM, Singapore home region AD-1, using existing ai-runtime-01-stack and reviewed network. No account upgrade, paid AI API, additional unapproved OCI resource, broad IAM or credential exposure. No automatic Apply until actual billing, security, IAM, fresh Plan, dry-run and explicit approval gates pass. Fail closed; do not turn evidence flags true on assumption.

## Completed
- Capacity API and monitor workflow run successfully on live OCI; monitor configured every 30 min, expiry 2026-12-23 02:00 UTC. Scheduled delivery itself still needs verification. Last owner-confirmed variables monitor=true, apply=false.
- Live regional quotas 0/16 OCPU and 0/96 GB RAM used/available; storage 0/30720 GB. Not Always Free entitlement or physical capacity. Always Free caps reviewed separately: 1500 OCPU-hours, 9000 GB-hours monthly, 200 GB boot/block combined.
- Live Singapore inventory: root only, 0 instances, 0 boot and block volumes at audit time.
- Stack and historical Plan exact approved SHA-256 and three reserved variables verified; log and production guards PASS. Two prior jobs, one failed, zero active; no successful Apply.
- CI 77/77 PASS at b429775; live read-only audit run 48223328069 PASS, all checked items clear. Billing, network, provisioning IAM remain false. Historical Plan is stale.
- Existing monitor credential ai-provisioner and ai-provisioners group with capacity, quota, and scoped readiness read permissions. Never repurpose into write credential.

## Remaining stages in dependency order
1. Reconcile current Actions schedule runs and budget (11:22 ICT: active workflow, one push success, zero schedule runs, budget still unverified); inspect failures/circuit status without resetting guard. Preserve working monitor. Verify current branch and all recent evidence before further changes.
2. Network/image/boot review (11:22 ICT: image read PASS, network HTTP 404; boot and effective security unverified): read only existing VCN/subnet/security lists/NSGs/routes, image metadata (Always Free eligibility), boot size/VPU, public IPv4 and SSH ingress; inspect Terraform agent/Run Command configuration. Add narrow read-only IAM only if required; obtain owner confirmation for administrative changes. If source changes, review new exact scope/hash and repeat Plan checks. No automatic network changes.
3. Billing/usage (11:22 ICT: both API probes HTTP 404; owner-side read-policy and budget verification pending): verify trial/free account status (400 SGD credits expire Jan 6 2027 per screenshots), monthly usage for all relevant resources, current costs and reporting latency; confirm no upgrade, avoid consuming nonfree credits. Confirm GitHub Actions remaining minutes/budget. Read-only API where supported; if evidence unavailable ask owner targeted questions. Service quota alone cannot satisfy cost gate.
4. Provisioning IAM: design and verify separate identity/environment with least privilege scoped to target stack, job operation PLAN/APPLY and existing compartment/network. Root stack poses scope challenge; verify actual policy capabilities and deny paths without performing unauthorized mutation. If cannot constrain adequately, remain blocked; do not grant admin or unrestricted manage all-resources. Owner must create any new policy/secret through authorized UI. Do not send credentials in chat or Git.
5. Hardening: verify idempotency across failed jobs, ambiguous timeouts, active jobs, duplicate instance/resource, exact scope and retry token; audit failed Apply log classification (sanitize); pin dependency chain where feasible; verify current cost/inventory guards, recheck concurrent state and fail-closed behavior. Add regression coverage and real read-only dry-run.
6. Fresh Plan only after prerequisites and scoped IAM: verify exact stack variables/config hash, one target instance, 0 changes/0 deletes and no extra charges; validate actual job and Terraform plan. Do not run Apply to test permission. Keep Apply disabled if any check fails.
7. Activation gate: record actual evidence, owner approval (max 24h under current design), isolated oci-provision secrets/environment; only then register provisioning workflow and enable Apply with monitor interlock. Do not extend approval/window automatically. If no feasible safe approval, report blocker. Validate outcome against OCI inventory and stop further launches after one success.
8. Verify instance RUNNING, shape/CPU/RAM, billable footprint and SSH separately; no claim of deployment before evidence. Disable expired/satisfied schedules via owner UI if necessary; no broad Actions write token.

## Acceptance standard
Mark each stage PASS only from inspectable actual evidence (run IDs, timestamps, checksums, sanitized audit). Distinguish mock tests, read-only runtime and provisioning runtime. Update ACCEPTANCE.md and HANDOFF.md after meaningful work. Do not equate readiness workflow success with Apply authorization.
