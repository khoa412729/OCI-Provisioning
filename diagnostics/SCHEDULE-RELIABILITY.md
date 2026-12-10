# Public repository schedule maintenance

Owner confirmed OCI-Provisioning intentionally public. OCI-Executor remains outside this change. No credential or IAM change.

Baseline a09d8a49a660d7cc27792286e3274082705524b3: GitHub CI 48606421218, 192 tests PASS. Repository metadata public, main default, not archived/disabled. Schedule history returned exactly two scheduled runs, latest 48469217372 at 2026-12-10 04:04:48 UTC. Its monitor and artifact steps succeeded. No newer schedule in retrieved history. Root cause unverified; prior private-runner budget exhaustion not assumed to explain current public schedule.

Maintenance changes: move existing cron from 7,37 to 17,47 minutes UTC (same two ticks per hour), remove push trigger to avoid an extra OCI call during maintenance, require exact repository name and ID, main ref, allowed event, existing monitor/apply interlocks. Retain original activation window, circuit breaker, concurrency and monitor environment. Do not change secrets, enable flags, IAM, cost budget, history or production locks. Remove capacity response request identifier from new public logs and artifacts. Other existing logs and repository history require separate review; this is not a complete secret-exposure audit. No new schedule or dispatch. A cron update can re-register the schedule but does not guarantee delivery. No live capacity result asserted.

Reference: https://docs.github.com/en/actions/how-tos/troubleshoot-workflows
Reference: https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments

Acceptance: new CI pass, then observe real scheduled monitor runs (not push or manual runs), inspect safe output and artifact, record gaps. A successful CI alone cannot certify scheduling. Historical failure and window unchanged. Diagnostic Trust recovery, production WIF, PLAN 404, Apply remain on hold. No privileged changes.
