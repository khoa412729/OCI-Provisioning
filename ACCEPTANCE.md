# Acceptance — v0.1.0

Status: **PASS_LIVE_READ_ONLY_READINESS_LIMITED_SCOPE** (read-only readiness verified; provisioning not authorized). The original ZIP and log were read in the initial build runtime; no credentials were requested or used. Local regression suite was rerun on 2026-12-09 before publication.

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
