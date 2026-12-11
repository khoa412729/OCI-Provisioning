# Candidate paired Usage/Cost guard — review only

Oracle identifies B90926 as Monitoring Retrieval: https://docs.oracle.com/en-us/iaas/operations-insights/doc/operations-insights.html . Always Free includes 1 billion retrieval datapoints/month: https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm and https://www.oracle.com/cloud/cloud-native/monitoring/ .

Only exact Telemetry/B90926 in Million Datapoints is recognized as nonzero usage, with exact matching cost-reported quantity, SGD, zero gross row amounts and a conservative local cap of 1 million datapoints per calendar month (0.1% of the documented entitlement). Unknown nonzero SKU, mismatched or unavailable values, negative values, charges, pagination failures and cap exceedance stop the review. Reporting lag, owner billing evidence, free account status, capacity, identity, existing reservations, PLAN freshness and Apply gates remain independent. An empty reporting period is not proof of no costs.

Review branch only. Main and scheduler pin are unchanged. No credential, IAM, WIF, schedule, PLAN or Apply changes. No automatic activation. Synthetic tests do not attest live billing.
