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
