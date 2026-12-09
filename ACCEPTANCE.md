# Acceptance — v0.1.0

Status: **PASS_OFFLINE_AND_GITHUB_CI_LIMITED_SCOPE** (no live OCI). The original ZIP and log were read in the initial build runtime; no credentials were requested or used. Local regression suite was rerun on 2026-12-09 before publication.

| Check | Result |
|---|---|
| Python compilation | PASS (initial local release) |
| Offline unit and mocked orchestration tests | 73/73 PASS (local rerun) |
| Actual user-provided ZIP: main.tf SHA-256 equals pin | PASS (initial local release) |
| Actual user-provided Terraform Plan log: exact resource + 1 add / 0 change / 0 destroy | PASS (initial local release) |
| OCI SDK API interface review against official docs | REVIEWED, not executed |
| GitHub Actions runtime | PASS — run 48201587003, job 147954990998, 73/73 tests and Python compilation |
| OCI credentials/IAM, capacity API, service quota, billing checks | NOT VERIFIED LIVE |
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
