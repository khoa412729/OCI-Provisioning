"""Optional manual diagnostic; never changes the primary monitor decision."""
import os
from datetime import datetime, timezone
from engine import OCI, SHAPE, REGION, audit, utc, within_window, require

ALTERNATIVES = ((SHAPE, 1, 6), ("VM.Standard.E2.1.Micro", None, None))

def inspect_rows(rows, shape, cpu, ram):
    if not rows:
        return "UNVERIFIED_EMPTY"
    available = False
    for r in rows:
        if r.instance_shape != shape:
            return "UNVERIFIED_SCOPE"
        cfg = r.instance_shape_config
        if cpu is not None:
            if cfg is None or cfg.ocpus != cpu or cfg.memory_in_gbs != ram:
                return "UNVERIFIED_SCOPE"
        elif cfg is not None and (cfg.ocpus not in (None, 1) or cfg.memory_in_gbs not in (None, 1)):
            return "UNVERIFIED_SCOPE"
        status, count = r.availability_status, r.available_count
        if status not in ("AVAILABLE","OUT_OF_HOST_CAPACITY"):
            return "UNVERIFIED_STATUS"
        if count is not None and (type(count) is not int or count < 0):
            return "UNVERIFIED_COUNT"
        if (status=="AVAILABLE" and count==0) or (status=="OUT_OF_HOST_CAPACITY" and count not in (None,0)):
            return "UNVERIFIED_CONFLICT"
        available |= status=="AVAILABLE"
    return "AVAILABLE" if available else "OUT_OF_HOST_CAPACITY"

def check(client, shape, cpu, ram):
    m=client.oci.core.models
    kwargs={"instance_shape":shape}
    if cpu is not None:
        kwargs["instance_shape_config"]=m.CapacityReportInstanceShapeConfig(ocpus=cpu,memory_in_gbs=ram)
    req=m.CreateComputeCapacityReportDetails(compartment_id=client.root,availability_domain=client.ad,
        shape_availabilities=[m.CreateCapacityReportShapeAvailabilityDetails(**kwargs)])
    resp=client.compute.create_compute_capacity_report(req)
    if resp.status!=200 or resp.data.availability_domain!=client.ad:
        return "UNVERIFIED_RESPONSE"
    return inspect_rows(resp.data.shape_availabilities,shape,cpu,ram)

def main():
    # Supplemental failures are explicitly unverified, not primary workflow failures.
    # The original engine.py monitor and circuit breaker still run first, unchanged.
    require(os.environ.get("GITHUB_EVENT_NAME")=="workflow_dispatch" and
            os.environ.get("GITHUB_REPOSITORY")=="khoa412729/OCI-Provisioning" and
            os.environ.get("GITHUB_REF")=="refs/heads/main" and
            os.environ.get("CHECK_ALTERNATIVES")=="true","MANUAL_SCOPE")
    start=utc(os.environ["OCI_WINDOW_START"])
    require(within_window(start,datetime.now(timezone.utc)),"WINDOW_CLOSED")
    client=OCI()
    for shape,cpu,ram in ALTERNATIVES:
        if not within_window(start,datetime.now(timezone.utc)):
            status="UNVERIFIED_WINDOW_CLOSED"
        else:
            try:
                status=check(client,shape,cpu,ram)
            except Exception as exc:
                status="UNVERIFIED_API_ERROR"
                audit("ALTERNATIVE_REPORT_ERROR",shape=shape,error_type=type(exc).__name__,
                      http_status=getattr(exc,"status",None))
        audit("ALTERNATIVE_CAPACITY_RESPONSE",shape=shape,ocpus=cpu,memory_gb=ram,
              region=REGION,status=status,provisioning_authorized=False)
    return 0

if __name__=="__main__":
    raise SystemExit(main())
