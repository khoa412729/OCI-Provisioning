# Manual capacity alternatives

Existing default A1 2/12 monitor remains unchanged, including workflow ID, step name, history guard, scheduler receipt compatibility and original window. Optional manual boolean multi_shape additionally checks exactly A1 1/6 and E2 Micro, using separate read-only reports so unsupported alternatives do not conceal primary capacity. Unknown or malformed alternatives report UNKNOWN, not available. No alternate shape may be provisioned by this feature. API results are snapshots, not capacity reservations or cost attestations.

Oracle API: https://docs.oracle.com/en-us/iaas/tools/python/latest/api/core/models/oci.core.models.CreateCapacityReportShapeAvailabilityDetails.html

Review branch first, test offline, then coordinate scheduler pause, fast-forward and checkpoint update. No credential, IAM, Terraform, quota, reservation, or Apply changes. No additional schedule.
