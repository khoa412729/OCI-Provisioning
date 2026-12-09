"""Local PLAN runner. Dry run is default; never submits APPLY.
Private key stays in the ACL-protected local directory. No GitHub secrets.
Explicit owner approval remains required for execution.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
from datetime import datetime, timezone
import sys

from engine import OCI, REGION, TERMINAL, APPROVED_TF, Blocked, audit, require, decision, utc, within_window
from bounded_autonomy import live_preflight, plan_only, snapshot, check_plan_approval
from scope_audit import source, source_scalar

WINDOW_START = "2026-12-09T02:00:00+00:00"

class LocalPlanOCI(OCI):
    def __init__(self, profile, execute=False):
        import oci
        self.oci=oci
        self.config={k:profile[k] for k in ('user','tenancy','fingerprint','key_file','region')}
        require(self.config['region']==REGION,'REGION_SCOPE')
        oci.config.validate_config(self.config)
        self.root=self.config['tenancy']
        self.ad=profile['ad']
        require(self.ad.endswith(':AP-SINGAPORE-1-AD-1'),'AD_SCOPE')
        self.stack=profile['stack_id']
        self.execute=execute
        options={'retry_strategy':oci.retry.NoneRetryStrategy(),'timeout':(10,45)}
        self.compute=oci.core.ComputeClient(self.config,**options)
        self.rm=oci.resource_manager.ResourceManagerClient(self.config,**options)
        self.limits=oci.limits.LimitsClient(self.config,**options)
        self.identity=oci.identity.IdentityClient(self.config,**options)
    def report(self):
        raise Blocked('LOCAL_CAPACITY_REPORT_DISABLED')
    def submit(self,stack,op,pred,start):
        require(self.execute is True and op=='PLAN' and stack==self.stack,'LOCAL_PLAN_ONLY')
        return super().submit(stack,'PLAN',pred,start)

def read_profile(path):
    path=Path(path)
    require(path.is_file() and not path.is_symlink(),'LOCAL_PROFILE_REQUIRED')
    profile=json.loads(path.read_text(encoding='utf-8'))
    require(set(profile)=={'user','tenancy','fingerprint','key_file','region','ad','stack_id'},'LOCAL_PROFILE_SCHEMA')
    require(profile['region']==REGION and profile['stack_id'].startswith('ocid1.ormstack.oc1.ap-singapore-1.'),'LOCAL_PROFILE_SCOPE')
    key=Path(profile['key_file'])
    require(key.is_file() and not key.is_symlink() and key.resolve().parent==path.resolve().parent,'LOCAL_KEY_SCOPE')
    return profile

def dry_run(c,stack,now):
    require(within_window(utc(WINDOW_START),now),'WINDOW_CLOSED')
    require(stack.startswith('ocid1.ormstack.oc1.ap-singapore-1.'),'STACK_ID_SCOPE')
    live_preflight(c,stack)
    text=source(c,stack)
    require(source_scalar(text,'boot_volume_size_in_gbs')=={'literal':'50','quoted':False},'BOOT_NOT_EXPLICIT')
    require(source_scalar(text,'boot_volume_vpus_per_gb')=={'literal':'10','quoted':False},'VPU_NOT_EXPLICIT')
    jobs=c.jobs(stack); instances=c.instances()
    require(not any(j.lifecycle_state not in TERMINAL for j in jobs),'ACTIVE_JOB')
    require(not any(j.operation=='APPLY' and j.lifecycle_state=='SUCCEEDED' for j in jobs),'PRIOR_APPLY')
    require(not any(i.lifecycle_state!='TERMINATED' for i in instances),'INSTANCE_EXISTS')
    op,pred=decision(jobs,instances,c.log,now)
    require(op in ('PLAN','APPLY'),'UNEXPECTED_HISTORY')
    c.verify_stack(stack)
    require(snapshot(jobs)==snapshot(c.jobs(stack)),'CONCURRENT_CHANGE')
    require(not any(i.lifecycle_state!='TERMINATED' for i in c.instances()),'CONCURRENT_INSTANCE')
    return {'machine_dry_run':'PASS','decision':'PLAN' if op=='PLAN' else 'EXISTING_FRESH_PLAN_NO_SUBMIT',
            'source_hash':APPROVED_TF,'job_count':len(jobs),'boot_gb':50,'vpu_per_gb':10,
            'owner_gates_verified':False,'plan_submitted':False,'apply_authorized':False}

def execute_once(c,profile_path,approval,now):
    # A durable, exclusive receipt blocks duplicate and ambiguous local attempts.
    # Do not delete it automatically, even when submission fails.
    stack=c.stack; start=utc(WINDOW_START)
    check_plan_approval(approval,now,stack,start)
    require(within_window(start,now),'WINDOW_CLOSED')
    receipt=Path(profile_path).parent/('plan-attempt-'+hashlib.sha256((stack+'|'+start.isoformat()).encode()).hexdigest()[:16]+'.json')
    env={'OCI_PLAN_ENABLED':'true','OCI_APPLY_ENABLED':'false','OCI_WINDOW_START':start.isoformat(),
         'OCI_STACK_ID':stack,'OCI_PLAN_APPROVAL_JSON':json.dumps(approval)}
    try:
        f=receipt.open('x',encoding='utf-8')
    except FileExistsError:
        raise Blocked('LOCAL_ATTEMPT_REQUIRES_RECONCILIATION')
    with f:
        json.dump({'state':'ATTEMPT_RESERVED','issued_at':approval['issued_at'],'apply_authorized':False},f)
        f.flush();os.fsync(f.fileno())
    result=plan_only(now,env,factory=lambda:c)
    # Preserve the reservation even if result recording fails.
    with receipt.open('a',encoding='utf-8') as f:
        f.write('\n'+json.dumps({'result':result}))
        f.flush();os.fsync(f.fileno())
    return result

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--profile',required=True)
    p.add_argument('--execute',action='store_true')
    p.add_argument('--approval')
    args=p.parse_args()
    try:
        require(not args.execute or bool(args.approval),'LOCAL_APPROVAL_REQUIRED')
        require(not args.approval or args.execute,'LOCAL_APPROVAL_MODE')
        profile=read_profile(args.profile)
        c=LocalPlanOCI(profile,execute=args.execute)
        now=datetime.now(timezone.utc)
        if not args.execute:
            audit('LOCAL_PLAN_DRY_RUN',**dry_run(c,c.stack,now))
        else:
            a=json.loads(Path(args.approval).read_text(encoding='utf-8'))
            dry_run(c,c.stack,now)
            audit('LOCAL_PLAN_RESULT',result=execute_once(c,args.profile,a,datetime.now(timezone.utc)),apply_authorized=False)
        return 0
    except Blocked as e:
        audit('LOCAL_PLAN_BLOCKED',reason=str(e),apply_authorized=False);return 1
    except Exception as e:
        audit('LOCAL_PLAN_ERROR',error_type=type(e).__name__,status=getattr(e,'status',None),apply_authorized=False);return 1

if __name__=='__main__':sys.exit(main())
