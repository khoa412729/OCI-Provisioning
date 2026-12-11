# OCI-Executor v0.2 integration replay

This supplement models the offline candidate contract only. It adds a pure immutable state transition function with explicit synthetic fixture namespace, request and review fingerprint binding, success/denial/timeout/unknown outcomes, duplicate no-op and conflict hold. Neither a fixture state nor a report is authority or an actual job. The model cannot submit, authenticate, activate, change IAM, modify reservations, or call Oracle. It has no network, callable execution adapter, database or scheduler.

Tests deliberately use a synthetic stack and fixture identifier, reuse the v0.2 test envelope and existing admission/identity/quota/recovery functions. A passing fixture with UNKNOWN_HOLD is a simulation of the event contract, not a decision to proceed past the real recovery hold. Duplicate detection applies within the supplied immutable fixture state; persistent exclusive reservation, concurrency, crash recovery and actual trusted receipt authentication are not proven. A conflicting terminal receipt remains held. No production adapter is registered.

Run: python -m unittest discover -s tests -p test_executor_replay.py -v . Existing CI can run the complete suite. Do not merge main or install in isolated OCI-Executor based on this result. IAM 404 and supported Trust recovery remain unresolved; no new permission needed for this scope.
