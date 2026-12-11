"""Manual, read-only alternative capacity checks. Never selects a provisioning shape."""
import os
from datetime import datetime, timezone
from engine import OCI, SHAPE, audit, utc, within_window

OPTIONS = (("A1_1_6", SHAPE, (1,6)), ("E2_MICRO", "VM.Standard.E2.1.Micro", None))

def classify(rows, shape, config):
    if not isinstance(rows, list) or not rows:
        return "UNKNOWN"
    available = False
    for r in rows:
        if getattr(r,"instance_shape",None) != shape:
            return "UNKNOWN"
        c = getattr(r,"instance_shape_config",None)
        if config is not None and (getattr(c,"ocpus",None),getattr(c,"memory_in_gbs",None)) != config:
            return "UNKNOWN"
        status = getattr(r,"availability_status",None)
        count = getattr(r,"available_count",None)
        if status not in ("AVAILABLE","OUT_OF_HOST_CAPACITY") or (count is not None and (type(count) is not int or count<0)):
            return "UNKNOWN"
        if (status=="AVAILABLE" and count==0) or (status=="OUT_OF_HOST_CAPACITY" and count not in (None,0)):
            return "UNKNOWN"
        available |= status=="AVAILABLE"
    return "AVAILABLE" if available else "OUT_OF_HOST_CAPACITY"

def inspect(c, label, shape, config):
    m=c.oci.core.models
    args={"instance_shape":shape}
    if config is not None:
        args["instance_shape_config"]=m.CapacityReportInstanceShapeConfig(ocpus=config[0],memory_in_gbs=config[1])
    try:
        response=c.compute.create_compute_capacity_report(m.CreateComputeCapacityReportDetails(
            compartment_id=c.root,availability_domain=c.ad,
            shape_availabilities=[m.CreateCapacityReportShapeAvailabilityDetails(**args)]))
        status=classify(response.data.shape_availabilities,shape,config) if response.status==200 and response.data.availability_domain==c.ad else "UNKNOWN"
        return {"option":label,"shape":shape,"status":status}
    except Exception as exc:
        # An unsupported alternative or failed read does not certify capacity
        # and must not poison the existing primary monitor's circuit breaker.
        http=getattr(exc,"status",None)
        return {"option":label,"shape":shape,"status":"UNKNOWN","http_status":http if type(http) is int else None}

def main():
    if os.environ.get("GITHUB_EVENT_NAME")!="workflow_dispatch" or os.environ.get("MULTI_SHAPE")!="true":
        return 0
    if not within_window(utc(os.environ["OCI_WINDOW_START"]),datetime.now(timezone.utc)):
        return 0
    c=OCI()
    for label,shape,config in OPTIONS:
        if not within_window(utc(os.environ["OCI_WINDOW_START"]),datetime.now(timezone.utc)):
            break
        audit("ALTERNATIVE_CAPACITY",**inspect(c,label,shape,config))
    return 0

if __name__=="__main__":
    raise SystemExit(main())
