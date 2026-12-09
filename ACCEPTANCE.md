# Acceptance — v0.1.0

Status: **PASS_LIVE_READ_ONLY_EVIDENCE_LIMITED_SCOPE / APPLY_LOCKED** (see latest section; security and billing gates not passed). The original ZIP and log were read in the initial build runtime; no credentials were requested or used. Local regression suite was rerun on 2026-12-09 before publication.

| Check | Result |
|---|---|
| Python compilation | PASS (initial local release) |
| Offline unit and mocked orchestration tests | 73/73 PASS (local rerun) |
| Actual user-provided ZIP: main.tf SHA-256 equals pin | PASS (initial local release) |
| Actual user-provided Terraform Plan log: exact resource + 1 add / 0 change / 0 destroy | PASS (initial local release) |
| OCI SDK API interface review against official docs | REVIEWED, not executed |
| GitHub Actions runtime | PASS — run 48201587003, job 147954990998, 73/73 tests and Python compilation |
| OCI credentials and positive capacity-report permission | PASS LIVE |
| Broader IAM denial tests, service quota, billing checks | NOT VERIFIED LIVE |
| Apply/SSH | NOT RUN |
| Provision workflow activation | DISABLED (template outside .github/workflows) |

Known limitations: dependencies pinned at SDK top-level only; adapter tests use mocks. OCI service limits do not establish monthly cost. Root-compartment permissions need separate validation before live provisioning. Apply uses a max-24-hour approval; refreshing it requires a human check. Historical job query and resource checks reduce duplicates but cannot guarantee exclusion of external concurrent writers, hence single-writer attestation. Unknown logs or changed ZIP format halt rather than infer. GitHub scheduled runs may be delayed and cost minutes; expiry prevents OCI calls but does not disable GitHub scheduler. This release cannot be represented as production acceptance or a successful VPS deployment.

## GitHub publication evidence

- Source commit: `1037905e1b36868f60ddeabdf0e4862da1eb181a`.
- [Actions run 48201587003](https://github.com/khoa412729/OCI-Provisioning/actions/runs/48201587003): completed successfully; decoded job log confirms `Ran 73 tests in 0.014s`, `OK`; compilation step succeeded.
- Ten source, test, configuration and workflow Git blob SHAs matched the local release exactly. README, acceptance and test-results were adapted for publication.
- Private repository; Apply template remains outside `.github/workflows`; no activation variables or credentials configured by this session. No live OCI test or cost approval.

## Live capacity preflight — 2026-12-09

- Source commit: `8ad5958ea4bb7691dd2d0744e7813105f52abd19`.
- [Live preflight run 48209523314](https://github.com/khoa412729/OCI-Provisioning/actions/runs/48209523314), job 147981886688: completed successfully. OCI SDK 2.193.0 installed; actual capacity response at 02:01:09 UTC: `OUT_OF_HOST_CAPACITY`, decision `RETRY_NEXT_TICK`.
- Request ID: `816B055CAA5A4F9DAFF8AC6F94AF4703/9902F4B9C07BA76E65B6186B53494E9A/1CCF2BC2DE3B1960AB0D5B456281B4A6`.
- Audit artifact ID 16238548728, digest `sha256:a30501941b1e1609f8dd8f46f2e02297b18e93d54eef617509992792521e6dbe`, expires 2026-12-23.
- Regression workflow 48209523395: success.
- Credentials and positive capacity-report authorization verified live; no evidence of broader IAM denial tests, actual monthly usage or billing validation. No Apply or instance launch invoked. Preflight job conditional gate required both activation variables false.
- Status: `PASS_LIVE_CAPACITY_PREFLIGHT_LIMITED_SCOPE`. Recurring monitor remains disabled until owner sets `OCI_MONITOR_ENABLED=true`; keep `OCI_APPLY_ENABLED=false`. Check Actions budget before enabling; 672 scheduled opportunities over 14 days, actual duration and charges depend on account and usage. Scheduled runtime reliability not yet accepted.

## Monitor activation and first runtime — 2026-12-09

- Owner confirmed enabling the monitor. Source commit `85284305376ff23d227481e4a5f7f861cff083f4` adds a push trigger scoped to changes of the monitor workflow on main and requires `OCI_APPLY_ENABLED == 'false'` in addition to monitor enablement.
- [First monitor run 48209924192](https://github.com/khoa412729/OCI-Provisioning/actions/runs/48209924192), job 147983232968: completed successfully on a push event. `HISTORY_PASS` at 02:03:32 UTC, OCI `CAPACITY_RESPONSE` at 02:04:02 UTC: `OUT_OF_HOST_CAPACITY`, decision `RETRY_NEXT_TICK`.
- OCI request ID: `F725994EFCD647B4AA7AE7198E2F0DF8/DAB87FF5485752F112B7186B53494EF8/8127730F90C628F41EC4CEAC56A093C6`.
- Regression CI run 48209924282: success.
- Audit artifact: ID 16240450748, digest `sha256:15f3aa10721e18d3ec630c4d10198c2c4e2d7c513a7a5973842c369c6a1790a3`, expires 2026-12-23T02:04:03Z.
- Cron remains `7,37 * * * *` UTC. Configured window ends 2026-12-23 02:00 UTC. First run was push-triggered, not a scheduled-event run; recurring schedule delivery not yet independently verified. The expiry gate prevents further OCI calls after the window but does not itself disable the GitHub workflow. Actions budget remains owner-controlled.
- No new OCI permissions, no provisioning workflow activation, no Apply, no instance launch. Acceptance: `PASS_LIVE_MONITOR_FIRST_RUN_LIMITED_SCOPE`.

## Owner Console evidence — 2026-12-09

- User-provided screenshots: Singapore root compartment Compute Instances, Block Volumes and Boot Volumes lists empty. Scope is root only, not a tenancy-wide inventory.
- Compute Limits at Wxds:AP-SINGAPORE-1-AD-1: `standard-a1-core-count` and `standard-a1-memory-count` both Active, usage 0, service limit and available shown as Dynamic. Expanded rows explicitly refer to `standard-a1-core-regional-count` and `standard-a1-memory-regional-count`. Regional numeric limits not yet observed. Do not interpret Dynamic as unlimited or zero.
- Billing screenshots: Universal Credits subscription displays SGD 400 and expiry 2027-01-06; UI offers upgrade to a paid account, consistent with trial. Cost Analysis for Dec 1–9 UTC displays no recorded costs and warns of ~24h reporting latency. This is not verified monthly usage or an exhaustive billing guarantee.
- Oracle Always Free documentation reviewed 2026-12-09: 1500 OCPU-hours, 9000 GB-hours, 200 GB combined boot/block storage in home region. See https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm .
- Next gate: obtain regional numeric limits and independently verify live read-only API access; preserve Apply disabled. No additional IAM rights or resources created in this review.

## Regional service limit Console evidence — 2026-12-09

- Singapore root, `standard-a1-core-regional-count`: limit 16, used 0, available 16; `standard-a1-memory-regional-count`: limit 96 GB, used 0, available 96 GB. Both Active. These are trial service quotas, not Always Free entitlements or physical capacity.
- Engine quota scope corrected in commit `8c2de60ccddbd57b031068e06ff1accff5fa8023`: regional CPU/RAM calls omit AD; storage remains AD-scoped. Official SDK: https://docs.oracle.com/en-us/iaas/tools/python/latest/api/limits/client/oci.limits.LimitsClient.html ; block storage scope: https://docs.oracle.com/en-us/iaas/Content/Quotas/Concepts/resourcequotas_topic-Block_Volume_Quotas.htm . Free caps remain 2/12/200, and approval is still mandatory. API verification pending.
- Next minimal IAM step: separate read-only policy `Allow group ai-provisioners to read resource-availability in tenancy` (Oracle service limits documentation). No create, update or delete permissions for compute or Resource Manager. No change to Apply lock. Billing freshness, broader IAM review and network security remain blockers.

## Live read-only quota validation — 2026-12-09

- Owner confirmed adding `Allow group ai-provisioners to read resource-availability in tenancy`. Positive authorization verified via actual GetResourceAvailability calls; not a negative IAM test.
- [Run 48221929765](https://github.com/khoa412729/OCI-Provisioning/actions/runs/48221929765), job 148024009599, commit `8e72226b9e60b651dfb85ef9b4cd31916531cf50`: success. At 03:35 UTC regional A1 CPU used/available 0/16, RAM 0/96; AD storage 0/30720 GB. Engine emitted `SERVICE_LIMITS_PASS` and `QUOTA_GUARD_LIVE_PASS` with billing_verified=false, apply_authorized=false. Actual service quota is not free entitlement or physical capacity.
- Audit artifact ID 16245936542, digest `sha256:3357d50ffb96387fa90fd7a14a7b94f6e1f00218180d38848b6595174a24db7f`.
- Regression after scope fix: run 48220762850, 73/73 and compilation pass. No mutation or CreateJob called by quota workflow. Apply remains disabled. Remaining gates: read-only stack and inventory reconciliation, least privilege provisioning scope, billing freshness, explicit boot/image and network review, final live dry-run and approval.

## Readiness audit — 2026-12-09

- Owner confirmed adding read-only readiness policy. Run 48222323673 initially blocked on inventory HTTP 404 and SDK TypeError; commit 60b419af3fe209f3572b9a9959f7e933860f0bba corrected list_stacks keyword arguments and added per-operation diagnostics. Run 48222561100 confirmed compartments, instances and stack listing, exposed storage signature TypeError and STACK_VARIABLES_CHANGED. Commit a8fe67ce852dca4fa98e7aeded89496b11eb8cc4 corrected storage keyword arguments and added variable count only (no values logged).
- [Run 48222714052](https://github.com/khoa412729/OCI-Provisioning/actions/runs/48222714052), job 148026668430 at 03:41 UTC: home_region PASS; service_quota PASS; inventory PASS (1 compartment, 0 instances, 0 boot volumes, 0 block volumes within checked Singapore scope). Exactly one matching active stack found; GetStack returned 3 variables. Existing guard blocked with STACK_VARIABLES_CHANGED. Stack hash and historical Plan verification not reached. Do not assume actual drift: the original guard expected an empty variable map; baseline for nonempty variables requires review before any pinning. No weakening of guard, no OCI mutation, no Apply. Billing, network and provisioning IAM remain unverified. Status: BLOCKED_STACK_VARIABLE_REVIEW.

## Reserved-variable and historical Plan guard remediation — 2026-12-09

- Diagnostic run 48223118956 confirmed exactly the reserved variables compartment_ocid, tenancy_ocid and region, matching root tenancy and ap-singapore-1; zero unknown keys. Historical Plan variables matched the live stack, and both Terraform source hashes matched the reviewed pin. Log decoding initially failed with AttributeError.
- Engine fix 5b0878b6787d27b46ebceeac7f0bc1453d530ec8 enforces the exact three-variable map in both production stack and Plan guards and handles string/byte log responses. New regression tests in fb981ff4d047537208fa64c04430fa2ad9ca1dc6.
- Verified source baseline b4297752d963e7bd100752fbc18b9a4fc7ccafe1: [CI run 48223328093](https://github.com/khoa412729/OCI-Provisioning/actions/runs/48223328093), 77/77 tests and compilation PASS.
- [Readiness run 48223328069](https://github.com/khoa412729/OCI-Provisioning/actions/runs/48223328069), job 148028728032, completed successfully at 03:46 UTC. Actual API: home region, quota, empty Singapore inventory, stack variable scope, source hash, production stack guard, historical Plan variables/source hash/log and production Plan guard all PASS. Job inventory: 2 jobs, 1 failed, 0 active; no successful Apply. Historical Plan age 14.58 hours; fresh Plan required before any Apply. READINESS_SUMMARY: blocked=[], apply_authorized=false, billing_verified=false, network_verified=false, provisioning_iam_verified=false.
- Audit artifact ID 16245589427, digest `sha256:1a90b11e668325d609ab1cba9280cc3dcd2ac7993856afa1da443c21138776b7`.
- Status: PASS_LIVE_READ_ONLY_READINESS_LIMITED_SCOPE. This is not authorization to Apply. Remaining gates are recorded in ROADMAP.md and HANDOFF.md. No OCI mutations or new IAM grants in the remediation.


## Expanded read-only audit — 2026-12-09 11:22 ICT

Source commit 837b367ea49540a42c1b0a8caf609cf57eeb790d. [CI 48227836447](https://github.com/khoa412729/OCI-Provisioning/actions/runs/48227836447), job 148043890908, decoded log confirms 80/80 tests PASS. [Readiness 48227836401](https://github.com/khoa412729/OCI-Provisioning/actions/runs/48227836401), job 148043890637, executed actual OCI APIs. Home region, quota, inventory (1 compartment, zero instances/boot/block volumes in checked scope), pinned stack and historical Plan production guards PASS. Historical Plan age 15.17h, stale. Image API PASS (Canonical Ubuntu 26.04 Minimal aarch64, AVAILABLE, image size 46.576 GiB). Image size is not boot provisioned size; boot size/VPU not explicit in pinned source, public IP literal probe did not match, agent config present. Do not infer effective public-IP setting or free image eligibility from this evidence.

Network evidence, month-to-date USAGE and COST probes returned ServiceError HTTP 404. Authorization or resource/endpoint availability must be resolved; 404 alone is not proof of missing IAM. No raw identifiers or secrets logged. Artifact 16249355498, digest sha256:8f18782f853eefc4324f90acdfe5be8dc754d5e429a74d4f482d686d6d1e1fd4. READINESS_SUMMARY apply_authorized=false, billing_verified=false, network_verified=false, provisioning_iam_verified=false. No job creation, Apply, launch, policy change or account upgrade. Network and billing probes deliberately cannot authorize provisioning even on HTTP success.

Monitor workflow 446290720 active, one successful push run 48209924192; repository-wide Actions query event=schedule returned zero as of this review. No recorded failed monitor run; schedule delivery and Actions remaining budget not established. Do not reset circuit/window or force repeated runs to compensate. Monitor was last owner-confirmed enabled, Apply disabled; current variables are not accessible from this connection. Branch main protection endpoint reports protected=false; approval/environment isolation and write governance remain to verify before Apply.

Acceptance: BLOCKED_NETWORK_BILLING_LIVE_READ_ONLY; inherited readiness limited-scope checks remain valid at observed timestamp, 80/80 regression tests PASS. No full provisioning acceptance. Owner-side administrative blocker: confirm existing policy and grant only missing read privileges for network (subnets, vcns, route-tables, security-lists, internet-gateways, network-security-groups only if needed; restrict to reviewed resources/root where supported), and read usage-report in tenancy if absent. Confirm Actions included minutes/spend allowance in billing UI. No provisioning permissions requested yet. After owner confirmation rerun a single read-only audit; inspect per-operation failures if needed. See https://docs.oracle.com/en-us/iaas/Content/Identity/Reference/corepolicyreference.htm and https://docs.oracle.com/en-us/iaas/Content/Billing/Concepts/costanalysisoverview.htm . Remaining review includes effective SSH source, route and NSG, boot size/VPU, free image and usage, scoped provisioning IAM, dry-run, fresh Plan and explicit approval.

## Owner policy and budget evidence — 2026-12-09 11:39 ICT
Owner confirmed creating read-only network/usage policy. GitHub screenshots: Free plan, gross and included usage USD 4.50 each, zero recorded net, Actions budget USD 0 with Usage blocked, included usage alerts on; exact remaining compute allowance not shown. OCI-Provisioning gross USD 0.20. No budget increase authorized. GitHub official included compute allowance is USD 12/month for Free (https://docs.github.com/en/billing/reference/product-usage-included). Keep zero paid budget. Rerun 48227836401 attempt 2, job 148051265498: all read-only probes PASS on source 837b367; network, usage and cost 404 resolved. Artifact 16249787169 SHA256 b5a63b72f7b8e2c4fe1527fd9f5563e551c3caa02cba6eaadf3df5041498aff0. Inventory zero instances/volumes; 2 historical jobs, 1 failed, none active; Plan age 15.46h. Network has 1 security list, 1 enabled internet gateway, 1 route, no explicit NSG declaration, public IP not prohibited, SSH_BROAD x1, OTHER_REVIEW x2; security gate remains false. Image probe unchanged. Both USAGE/COST queries Dec 1 through Dec 9 00:00 UTC exclusive returned zero rows, not a guarantee of zero costs or future free eligibility. No OCI mutation. Guard source commit 14f7edda500f77d55cb8edf5110355453b072bf1, CI 48230213719 job 148051870089: 85/85 PASS; duplicate/ambiguous jobs and future or stale Plan blocked; final job snapshot includes operation and creation time; root instance detection no longer restricted to target name. Additional target-name guard and sanitized network detail audit staged in subsequent commit. No provisioning IAM or Apply authorized.


## Detailed live security evidence — 2026-12-09 11:43 ICT
Source 3e7e7b86c06ce85afb71f8a5e6cf0fb1ce061f95; CI 48230554347 job 148052996739: 88/88 tests PASS; two intermediate parser syntax errors at 52a2556 and 6ca7ee8 were corrected. Live read-only run 48230554548 job 148052999423: all audit steps PASS, no blocked probes; artifact 16249897437, digest sha256:7960a39ea2f35600cda190b8b0cab1a05c2229a1c67f0490ae34768491712eac. No Apply, no new OCI resources or credentials. Network: IPv4 default route to enabled internet gateway; stateful TCP/22 from 0.0.0.0/0; stateful ICMP type 3 code 4 from 0.0.0.0/0 and ICMP type 3 from a /16 (actual prefix not logged). No TCP ingress other than SSH observed. Owner must restrict SSH source to a trusted public IP/CIDR, or approve a different secure access design; verify impact on existing resources before changing rules. Do not remove ICMP blindly. Terraform hash-pinned source contains quoted assign_public_ip="true", management disabled flag "false", boot size and VPU unspecified; review actual defaults and image free eligibility. No claim of effective Run Command plugin state. Plan age 15.53h, stale. Both usage/cost queries zero rows up to Dec 9 00:00 UTC exclusive. Account budget cap USD 0 paid established by screenshot; exact remaining allowance and scheduled monitor delivery remain unverified. RM IAM docs support target.stack.id and target.job.operation on orm-jobs; downstream resource permissions and actual denial checks remain unverified (https://docs.oracle.com/en-us/iaas/Content/Identity/Reference/resourcemanagerpolicyreference.htm). Status PASS_LIVE_READ_ONLY_EVIDENCE_LIMITED_SCOPE; BLOCKED_NETWORK_SECURITY_BOOT_BILLING_PROVISIONING_IAM; apply_authorized=false. Next owner action: restrict TCP/22 to trusted public IP /32 in existing security list if appropriate; do not modify route or ICMP automatically. Then reverify and settle boot/image and billing gates before least-privilege provisioning identity.
