"""Read-only paired usage/cost evidence. No authorization or submit path."""
from collections import defaultdict
from decimal import Decimal
from datetime import datetime, timezone
from engine import require, audit

SKU = ('Telemetry', 'B90926')
# Oracle: 1000 million retrieval datapoints/month are free. Local conservative
# operational ceiling: 1 million; this is not a guarantee against reporting lag.
CAP = Decimal('1')
UNIT = 'Million Datapoints'

def number(v):
    require(type(v) in (int, float), 'BILLING_VALUE_UNKNOWN')
    n = Decimal(str(v))
    require(n.is_finite() and n >= 0, 'BILLING_VALUE_INVALID')
    return n

def key(r):
    return (getattr(r, 'service', None), getattr(r, 'sku_part_number', None))

def assess(usage, costs):
    uq, cq = defaultdict(Decimal), defaultdict(Decimal)
    for r in usage:
        n = number(getattr(r, 'computed_quantity', None))
        if n:
            require(key(r) == SKU and getattr(r, 'unit', None) == UNIT,
                    'UNREVIEWED_NONZERO_USAGE')
            uq[key(r)] += n
    for r in costs:
        amount = number(getattr(r, 'computed_amount', None))
        require(amount == 0, 'NONZERO_COST')
        n = number(getattr(r, 'computed_quantity', None))
        if n:
            require(key(r) == SKU and getattr(r, 'currency', None) == 'SGD',
                    'UNREVIEWED_COST_QUANTITY')
            cq[key(r)] += n
    require(dict(uq) == dict(cq), 'USAGE_COST_QUANTITY_MISMATCH')
    total = uq.get(SKU, Decimal(0))
    require(total <= CAP, 'TELEMETRY_LOCAL_LIMIT')
    return {'reported_zero_cost': True, 'telemetry_million_datapoints': str(total),
            'local_cap_million_datapoints': str(CAP), 'billing_verified': False,
            'owner_evidence_required': True, 'reporting_latency_unresolved': True,
            'apply_authorized': False}

def rows(client, models, root, start, end, query, groups):
    req = models.RequestSummarizedUsagesDetails(
        tenant_id=root, time_usage_started=start, time_usage_ended=end,
        granularity='DAILY', query_type=query, group_by=groups,
        is_aggregate_by_time=True)
    out, seen, page = [], set(), None
    while True:
        resp = client.request_summarized_usages(req, **({'page':page} if page else {}))
        require(resp.status == 200 and isinstance(resp.data.items, list), 'BILLING_RESPONSE_INVALID')
        out.extend(resp.data.items)
        page = resp.headers.get('opc-next-page')
        if not page:
            return out
        require(page not in seen and len(seen) < 100, 'USAGE_PAGINATION_INCOMPLETE')
        seen.add(page)

def review(c, now=None):
    now = now or datetime.now(timezone.utc)
    start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    end = now.replace(hour=0, minute=0, second=0, microsecond=0)
    require(end > start, 'MONTH_DATA_NOT_YET_AVAILABLE')
    client = c.oci.usage_api.UsageapiClient(c.config, retry_strategy=c.oci.retry.NoneRetryStrategy(), timeout=(10,45))
    models = c.oci.usage_api.models
    usage = rows(client, models, c.root, start, end, 'USAGE', ['service','skuPartNumber','unit'])
    costs = rows(client, models, c.root, start, end, 'COST', ['service','skuPartNumber','currency'])
    result = assess(usage, costs)
    audit('PAIRED_USAGE_COST_EVIDENCE', start=start.isoformat(), end_exclusive=end.isoformat(),
          usage_rows=len(usage), cost_rows=len(costs), **result)
    return result
