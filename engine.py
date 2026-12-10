"""Capacity-aware OCI Resource Manager controller. No live apply by default."""
import argparse
import hashlib
import io
import json
import math
import os
import re
import sys
import zipfile
from datetime import datetime, timedelta, timezone

REGION = 'ap-singapore-1'
SHAPE = 'VM.Standard.A1.Flex'
NAME = 'ai-runtime-01'
OCPU, RAM, BOOT = 2, 12, 50
APPROVED_TF = 'd937e9d2569f6d3ff60e91867d4dc72e11f402f97fda6fe83a48b110e4472040'
TERMINAL = {'SUCCEEDED', 'FAILED', 'CANCELED'}

class Blocked(Exception):
    pass

def require(condition, code):
    if not condition:
        raise Blocked(code)

def utc(s):
    dt = datetime.fromisoformat(s.replace('Z', '+00:00'))
    require(dt.tzinfo is not None, 'TIMEZONE_REQUIRED')
    return dt.astimezone(timezone.utc)

def within_window(start, now):
    return start <= now < start + timedelta(days=14)

def audit(event, **fields):
    record = {'time': datetime.now(timezone.utc).isoformat(), 'event': event, **fields}
    line = json.dumps(record, sort_keys=True)
    print(line, flush=True)
    with open('audit.jsonl', 'a', encoding='utf-8') as f:
        f.write(line + '\n')

def capacity(rows):
    # One requested shape, optionally one row per fault domain. Unknowns block.
    require(bool(rows), 'EMPTY_CAPACITY_REPORT')
    available = False
    for r in rows:
        c = r.instance_shape_config
        require(r.instance_shape == SHAPE and c is not None and
                c.ocpus == OCPU and c.memory_in_gbs == RAM, 'CAPACITY_SCOPE_MISMATCH')
        status, count = r.availability_status, r.available_count
        require(status in {'AVAILABLE', 'OUT_OF_HOST_CAPACITY'}, 'CAPACITY_UNKNOWN')
        require(count is None or (type(count) is int and count >= 0), 'CAPACITY_COUNT_INVALID')
        require(not (status == 'AVAILABLE' and count == 0), 'CAPACITY_CONFLICT')
        require(not (status == 'OUT_OF_HOST_CAPACITY' and count not in (None, 0)), 'CAPACITY_CONFLICT')
        available |= status == 'AVAILABLE' and (count is None or count >= 1)
    return available

def tf_hash(blob):
    # No extraction or execution of remote archive. Only reviewed main.tf accepted.
    require(len(blob) <= 2_000_000, 'CONFIG_TOO_LARGE')
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        require(z.namelist() == ['main.tf'], 'CONFIG_FILES_CHANGED')
        require(z.getinfo('main.tf').file_size <= 100_000, 'CONFIG_TOO_LARGE')
        return hashlib.sha256(z.read('main.tf')).hexdigest()

def plan_is_safe(log):
    summaries = re.findall(r'Plan: (\d+) to add, (\d+) to change, (\d+) to destroy\.', log)
    resources = re.findall(r'# (\S+) will be created', log)
    return summaries == [('1','0','0')] and resources == ['oci_core_instance.generated_oci_core_instance'] and 'Error:' not in log

def capacity_failure(log):
    # A known capacity failure only. Other error blocks and ambiguous results stop.
    errors = re.findall(r'Error:([^\n]*)', log)
    return len(errors) == 1 and bool(re.search(r'out of (?:host )?capacity', errors[0], re.I))

def check_approval(a, now, stack_id, start):
    require(isinstance(a, dict), 'APPROVAL_MISSING')
    require(a.get('stack_id') == stack_id and a.get('tf_sha256') == APPROVED_TF, 'APPROVAL_SCOPE')
    require(a.get('region') == REGION and a.get('window_start') == start.isoformat(), 'APPROVAL_WINDOW')
    for k in ('credentials_verified','iam_verified','always_free_verified','no_upgrade_verified',
              'monthly_usage_verified','boot_and_image_verified','network_security_verified',
              'single_writer_verified','github_budget_verified','activation_approved','production_dry_run_verified','structured_plan_verified'):
        require(a.get(k) is True, 'APPROVAL_' + k.upper())
    issued, expires = utc(a['issued_at']), utc(a['expires_at'])
    require(issued <= now < expires <= issued + timedelta(hours=24), 'APPROVAL_STALE')
    require(type(a.get('boot_gb')) is int and 0 < a['boot_gb'] <= BOOT, 'BOOT_SIZE')

def verify_scope_variables(values, root, target):
    require(isinstance(target,str) and target != root,'TARGET_COMPARTMENT_SCOPE')
    expected={'compartment_ocid':target,'tenancy_ocid':root,'region':REGION}
    require(isinstance(values,dict) and values==expected,'STACK_VARIABLES_CHANGED')

def check_limits(values):
    # Service quota is not billing usage; independent owner billing evidence required.
    for key, need, cap in [('cpu',OCPU,OCPU),('ram',RAM,RAM),('storage',BOOT,200)]:
        used, available = values[key]
        require(all(type(x) in (int,float) and math.isfinite(x) and x >= 0 for x in (used,available)), 'LIMIT_UNKNOWN')
        require(available >= need and used + need <= cap, 'LIMIT_EXCEEDED_' + key.upper())

def token(stack_id, start, predecessor, operation):
    return hashlib.sha256(f'{stack_id}|{start.isoformat()}|{predecessor}|{operation}'.encode()).hexdigest()

def decision(jobs, instances, read_log, now):
    if any(j.operation == 'APPLY' and j.lifecycle_state == 'SUCCEEDED' for j in jobs):
        active = [i for i in instances if i.lifecycle_state != 'TERMINATED']
        if len(active) == 1 and active[0].lifecycle_state == 'RUNNING' and active[0].display_name == NAME and active[0].shape == SHAPE and active[0].shape_config is not None and active[0].shape_config.ocpus == OCPU and active[0].shape_config.memory_in_gbs == RAM:
            return 'STOP_APPLIED_VERIFIED', None
        return 'STOP_APPLY_NEEDS_VERIFICATION', None
    if any(i.lifecycle_state not in {'TERMINATED'} for i in instances):
        return 'STOP_INSTANCE_EXISTS', None
    if any(j.lifecycle_state not in TERMINAL for j in jobs):
        return 'WAIT_JOB', None
    if not jobs:
        return 'PLAN', None
    if len({j.id for j in jobs}) != len(jobs) or any(j.time_created > now for j in jobs):
        return 'STOP_UNEXPECTED_JOB', None
    latest = max(jobs, key=lambda j: j.time_created)
    if sum(j.time_created == latest.time_created for j in jobs) != 1:
        return 'STOP_UNEXPECTED_JOB', None
    # A destructive/foreign job is never automatically followed by a new plan.
    if latest.operation == 'PLAN' and latest.lifecycle_state == 'SUCCEEDED':
        if not plan_is_safe(read_log(latest.id)):
            return 'STOP_UNSAFE_PLAN', latest
        if now - latest.time_created > timedelta(hours=2):
            return 'PLAN', latest
        return 'APPLY', latest
    if latest.operation == 'APPLY' and latest.lifecycle_state == 'FAILED' and capacity_failure(read_log(latest.id)):
        return 'PLAN', latest
    return 'STOP_UNEXPECTED_JOB', latest

class OCI:
    def __init__(self):
        import oci
        self.oci = oci
        self.config = {k: os.environ['OCI_'+k.upper()] for k in ('user','tenancy','fingerprint','key_content')}
        self.config['region'] = REGION
        oci.config.validate_config(self.config)
        options = {'retry_strategy': oci.retry.NoneRetryStrategy(), 'timeout': (10, 45)}
        self.compute = oci.core.ComputeClient(self.config, **options)
        self.rm = oci.resource_manager.ResourceManagerClient(self.config, **options)
        self.limits = oci.limits.LimitsClient(self.config, **options)
        self.identity = oci.identity.IdentityClient(self.config, **options)
        self.root = self.config['tenancy']
        self.ad = os.environ['OCI_AD']
        require(self.ad.endswith(':AP-SINGAPORE-1-AD-1'), 'AD_SCOPE')
    def report(self):
        m = self.oci.core.models
        r = self.compute.create_compute_capacity_report(m.CreateComputeCapacityReportDetails(
            compartment_id=self.root, availability_domain=self.ad, shape_availabilities=[
                m.CreateCapacityReportShapeAvailabilityDetails(instance_shape=SHAPE,
                    instance_shape_config=m.CapacityReportInstanceShapeConfig(ocpus=OCPU,memory_in_gbs=RAM))]))
        require(r.data.availability_domain == self.ad, 'REPORT_AD_MISMATCH')
        audit('CAPACITY_RESPONSE', request_id=r.headers.get('opc-request-id','unknown'),
              statuses=[x.availability_status for x in r.data.shape_availabilities])
        return capacity(r.data.shape_availabilities)
    def verify_home(self):
        regions = self.identity.list_region_subscriptions(self.root).data
        require([r.region_name for r in regions if r.is_home_region] == [REGION], 'HOME_REGION')
    def all(self, method, *args, **kwargs):
        return self.oci.pagination.list_call_get_all_results(method,*args,**kwargs).data
    def jobs(self, stack):
        return self.all(self.rm.list_jobs, stack_id=stack)
    def compartments(self):
        return self.all(self.identity.list_compartments,self.root,compartment_id_in_subtree=True,
                        access_level='ANY',lifecycle_state='ACTIVE')
    def target_compartment(self):
        rows=[x for x in self.compartments() if x.name=='ai-runtime' and
              x.compartment_id==self.root and x.lifecycle_state=='ACTIVE']
        require(len(rows)==1 and rows[0].id!=self.root,'TARGET_COMPARTMENT_SCOPE')
        return rows[0].id
    def instances(self):
        # Retain tenancy-wide inventory; never accept an instance in a different compartment.
        target=self.target_compartment()
        ids=[self.root]+[x.id for x in self.compartments()]
        require(target in ids and len(ids)==len(set(ids)),'INVENTORY_SCOPE')
        rows=[i for cid in ids for i in self.all(self.compute.list_instances,cid)]
        require(not any(i.lifecycle_state!='TERMINATED' and i.display_name==NAME and
                        i.compartment_id!=target for i in rows),'INSTANCE_COMPARTMENT_SCOPE')
        return rows
    def log(self, job):
        data = self.rm.get_job_logs_content(job).data
        if isinstance(data,str):
            return data
        raw=data if isinstance(data,bytes) else data.content
        return raw.decode('utf-8',errors='strict')
    def verify_stack(self, stack):
        s = self.rm.get_stack(stack).data
        target=self.target_compartment()
        require(s.display_name == 'ai-runtime-01-stack' and s.compartment_id == target and s.lifecycle_state == 'ACTIVE', 'STACK_SCOPE')
        verify_scope_variables(s.variables,self.root,target)
        from scope_audit import source, literal
        require(literal(source(self,stack),'compartment_id')==target,'SOURCE_COMPARTMENT_SCOPE')
    @staticmethod
    def hash_response(r):
        return tf_hash(r.data if isinstance(r.data, bytes) else r.data.content)
    def verify_plan(self, stack, job):
        j = self.rm.get_job(job).data
        require(j.stack_id == stack and j.operation == 'PLAN' and j.lifecycle_state == 'SUCCEEDED', 'PLAN_SCOPE')
        require(self.hash_response(self.rm.get_job_tf_config(job)) == APPROVED_TF, 'PLAN_HASH_MISMATCH')
        target=self.target_compartment()
        verify_scope_variables(j.variables,self.root,target)
        require(j.compartment_id==target,'PLAN_COMPARTMENT_SCOPE')
        require(plan_is_safe(self.log(job)), 'PLAN_NOT_SAFE')
    def quota(self):
        values = {}
        for key, service, limit, scope in [('cpu','compute','standard-a1-core-regional-count','REGION'),('ram','compute','standard-a1-memory-regional-count','REGION'),('storage','block-storage','total-storage-gb','AD')]:
            # Regional A1 limits are numeric; AD limits can be Dynamic.
            kwargs = {'availability_domain': self.ad} if scope == 'AD' else {}
            r = self.limits.get_resource_availability(service,limit,self.root,**kwargs).data
            values[key] = (r.used,r.available)
        check_limits(values)
        target=self.target_compartment()
        for service,limit,cap,scope in [
            ('compute','standard-a1-core-count',OCPU,'AD'),
            ('compute','standard-a1-memory-count',RAM,'AD'),
            ('compute','standard-a1-core-regional-count',OCPU,'REGION'),
            ('compute','standard-a1-memory-regional-count',RAM,'REGION'),
            ('block-storage','total-storage-gb',BOOT,'AD')]:
            kwargs={'availability_domain':self.ad} if scope=='AD' else {}
            r=self.limits.get_resource_availability(service,limit,target,**kwargs).data
            require(r.effective_quota_value==cap and r.used==0 and r.available==cap,
                    'TARGET_QUOTA_MISMATCH')
        audit('SERVICE_LIMITS_PASS',target_quota_checks=5)
    def verify_live_pre_submit(self, stack, op, pred):
        from bounded_autonomy import live_preflight
        import plan_audit
        live_preflight(self,stack)
        if op=='APPLY':
            require(pred is not None,'STRUCTURED_PLAN_MISSING')
            facts=plan_audit.inspect(self,stack,pred.id)
            require(facts.get('exact_single_instance_scope') is True and
                    facts.get('boot_explicitly_verified') is True,'STRUCTURED_PLAN_BOOT_UNVERIFIED')
    def submit(self, stack, op, pred, start):
        m = self.oci.resource_manager.models
        operation = (m.CreatePlanJobOperationDetails(is_provider_upgrade_required=False) if op == 'PLAN' else
                     m.CreateApplyJobOperationDetails(execution_plan_strategy='FROM_PLAN_JOB_ID',
                         execution_plan_job_id=pred.id,is_provider_upgrade_required=False))
        t = token(stack,start,pred.id if pred else 'initial',op)
        response = self.rm.create_job(m.CreateJobDetails(stack_id=stack,display_name='ai-runtime-auto-'+op.lower()+'-'+t[:12],job_operation_details=operation),opc_retry_token=t)
        audit('JOB_SUBMITTED', operation=op, request_id=response.headers.get('opc-request-id','unknown'))

def run(mode, now, env, adapter_factory=OCI):
    start = utc(env['OCI_WINDOW_START'])
    if not within_window(start, now):
        return 'WINDOW_CLOSED'
    if mode == 'monitor':
        return 'AVAILABLE' if adapter_factory().report() else 'RETRY_NEXT_TICK'
    require(mode == 'provision' and env.get('OCI_APPLY_ENABLED') == 'true', 'APPLY_DISABLED')
    stack = env['OCI_STACK_ID']
    require(stack.startswith('ocid1.ormstack.oc1.ap-singapore-1.'), 'STACK_ID_SCOPE')
    a = json.loads(env['OCI_APPROVAL_JSON'])
    check_approval(a, now, stack, start)
    client = adapter_factory()
    client.verify_home()
    client.verify_stack(stack)
    jobs, instances = client.jobs(stack), client.instances()
    op, pred = decision(jobs, instances, client.log, now)
    if op not in ('PLAN','APPLY'):
        return op
    if not client.report():
        return 'RETRY_NEXT_TICK'
    client.quota()
    if op == 'APPLY':
        client.verify_plan(stack,pred.id)
    client.verify_live_pre_submit(stack,op,pred)
    # Reconcile immediately before mutation. Avoid cross-run job overlap.
    client.verify_stack(stack)
    check_approval(a, datetime.now(timezone.utc), stack, start)
    require(within_window(start,datetime.now(timezone.utc)), 'WINDOW_CLOSED')
    new_jobs, new_instances = client.jobs(stack), client.instances()
    def snapshot(rows):
        return sorted((j.id,j.operation,j.lifecycle_state,j.time_created) for j in rows)
    require(snapshot(jobs) == snapshot(new_jobs) and not any(i.lifecycle_state != 'TERMINATED' for i in new_instances),'CONCURRENT_CHANGE')
    # Check again at the final boundary; a Plan can expire during live checks.
    final_now = datetime.now(timezone.utc)
    check_approval(a,final_now,stack,start)
    require(within_window(start,final_now),'WINDOW_CLOSED')
    if op == 'APPLY':
        require(timedelta(0) <= final_now-pred.time_created <= timedelta(hours=2),'PLAN_STALE_AT_SUBMIT')
    client.submit(stack,op,pred,start)
    return op+'_SUBMITTED'

def main():
    p = argparse.ArgumentParser()
    p.add_argument('mode', choices=['monitor','provision','hash-stack'])
    p.add_argument('archive',nargs='?')
    args = p.parse_args()
    if args.mode == 'hash-stack':
        with open(args.archive,'rb') as f: print(tf_hash(f.read()))
        return 0
    try:
        result = run(args.mode,datetime.now(timezone.utc),os.environ)
        audit(result)
        return 1 if result in {'STOP_UNSAFE_PLAN','STOP_UNEXPECTED_JOB','STOP_INSTANCE_EXISTS','STOP_APPLY_NEEDS_VERIFICATION'} else 0
    except Blocked as e:
        audit('BLOCKED', reason=str(e)); return 1
    except Exception as e:
        # No exception body: SDK may include configuration and request data.
        audit('API_OR_CONFIG_ERROR', error_type=type(e).__name__, status=getattr(e,'status',None)); return 1

if __name__ == '__main__':
    sys.exit(main())
