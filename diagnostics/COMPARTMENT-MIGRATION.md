# Compartment migration preparation — 2026-12-10

Live read-only inspection on Zenny using existing PLAN identity: ai-runtime compartment exists directly under root; current stack remains root, pinned source/variables verified, one instance declaration, one hardcoded tenancy/compartment OCID line, VCN/subnet root, image available, three terminal jobs and no successful Apply. Both root and ai-runtime current A1 regional quota used 0, available 16 OCPU/96 GB, AD quotas 41 OCPU/277 GB available, storage 30720 GB available. These are not free billing entitlements. Quota-policy inventory not successfully read by scoped identity.

## Candidate quota policy (owner-reviewed, not yet installed)
Name ai-runtime-cost-boundary, compartment root. Oracle documented AD-scope compute-core and compute-memory quota names, not the regional limit API names. Candidate statements:
```
zero compute-core quotas in compartment ai-runtime
set compute-core quota standard-a1-core-count to 2 in compartment ai-runtime where request.region = 'ap-singapore-1'
zero compute-memory quotas in compartment ai-runtime
set compute-memory quota standard-a1-memory-count to 12 in compartment ai-runtime where request.region = 'ap-singapore-1'
zero block-storage quotas in compartment ai-runtime
set block-storage quota total-storage-gb to 50 in compartment ai-runtime where request.region = 'ap-singapore-1'
```
Use existing Console quota editor. Do not apply tenancy-wide quota. Exact policy acceptance and effective AD and regional limit interaction require live verification; not a guarantee of single instance or zero costs, other service families remain subject to separate IAM. Existing root resources unaffected by intended scope.

## Migration gates
1. Create quota policy manually, verify actual quota and policy precedence. No broader IAM.
2. Before moving stack, review hardcoded root reference precisely, prepare destination-specific source and variables locally with sanitized hash/diff, keep tenancy_ocid root. Assess existing root subnet permissions; no network move without separate review. Update existing controller scope and tests before repin. Back up configuration and state securely; never publish raw IDs/keys. Do not rely on historical PLAN after change.
3. Owner-approved stack move (More actions > Move resource) and approved exact source/variables update; verify state and single stack. No new stack or instance by default.
4. New scoped workload identity and actual authorization validation remain separate. OCI-Executor was not accessible to connector (404 consistent with isolation, existence independently unverified).
5. Fresh actual PLAN and billing/availability gates, then specific Apply approval. No root write workaround.
References: https://docs.oracle.com/en-us/iaas/Content/Quotas/Concepts/resourcequotas_topic-Compute_Quotas.htm ; https://docs.oracle.com/en-us/iaas/Content/Quotas/Concepts/resourcequotas_topic-Block_Volume_Quotas.htm ; https://docs.oracle.com/en-us/iaas/Content/Quotas/Concepts/sample_quotas.htm ; https://docs.oracle.com/en-us/iaas/Content/ResourceManager/Tasks/change-compartment-stack.htm

No OCI mutation, no credential changes, no job submission, no Apply. Owner session expired. This checkpoint is preparation only.

## Live migration acceptance — 2026-12-10
Owner manually saved quota policy, then corrected regional A1 limits; API readback 03:57:32 UTC PASS 5/5: AD and regional OCPU 2, AD and regional RAM 12 GB, total-storage-gb 50, used 0 for all. Root unaffected by earlier observed quota change. Owner session reauthenticated manually. At 04:10:46 UTC original stack state verified EMPTY, three terminal jobs, no successful Apply; original ZIP, variables and state backed up locally in existing protected parent. Candidate source changes exactly one compartment literal, candidate variables change only compartment_ocid; root tenancy and root networking preserved. Original SHA-256 3ceebb317ee66feabb8694d25b148a446cb040eae77184429272e6ed478f2991; candidate d937e9d2569f6d3ff60e91867d4dc72e11f402f97fda6fe83a48b110e4472040.
Owner explicitly approved migration ("go"). Exact preflight rechecked source, empty state, terminal jobs, target inventory and all five quota caps. Existing stack move HTTP 204, config update HTTP 200, final readback destination and variables match and source hash equals candidate; local one-shot receipt VERIFIED. No new stack, instance, PLAN or Apply submitted; no credential or IAM change. Historical source pin and historical PLAN are obsolete for deployment; automatic Apply remains locked. Controller repin, scoped network authorization, workload federation and fresh PLAN must be reviewed before activation. Do not reuse owner token for unattended execution.
