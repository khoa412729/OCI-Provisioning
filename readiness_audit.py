"""Read-only readiness evidence. Never creates jobs or resources."""
from engine import OCI, audit, require, Blocked
from datetime import datetime, timezone
import sys

def main():
    c=OCI()
    failures=[]
    def check(name, fn):
        try:
            result=fn()
            audit('AUDIT_CHECK', check=name, status='PASS', details=result)
            return True
        except Exception as e:
            failures.append(name)
            audit('AUDIT_CHECK',check=name,status='BLOCKED',error_type=type(e).__name__,http_status=getattr(e,'status',None),reason=str(e) if isinstance(e,Blocked) else None)
            return False
    check('home_region', c.verify_home)
    check('service_quota', c.quota)
    def read(method,*args,**kwargs):
        audit('READ_START',operation=method.__name__)
        result=c.all(method,*args,**kwargs)
        audit('READ_OK',operation=method.__name__,count=len(result))
        return result
    def inventory():
        compartments=read(c.identity.list_compartments,c.root,compartment_id_in_subtree=True,access_level='ANY',lifecycle_state='ACTIVE')
        ids=[c.root]+[x.id for x in compartments]
        storage=c.oci.core.BlockstorageClient(c.config,retry_strategy=c.oci.retry.NoneRetryStrategy(),timeout=(10,45))
        counts={'compartments':len(ids),'instances':0,'boot_volumes':0,'block_volumes':0}
        for cid in ids:
            counts['instances']+=sum(x.lifecycle_state!='TERMINATED' for x in read(c.compute.list_instances,cid))
            counts['boot_volumes']+=sum(x.lifecycle_state!='TERMINATED' for x in read(storage.list_boot_volumes,availability_domain=c.ad,compartment_id=cid))
            counts['block_volumes']+=sum(x.lifecycle_state!='TERMINATED' for x in read(storage.list_volumes,compartment_id=cid,availability_domain=c.ad))
        audit('INVENTORY_COUNTS',**counts)
        require(not any(counts[k] for k in ('instances','boot_volumes','block_volumes')),'NONEMPTY_INVENTORY_REVIEW_REQUIRED')
        return counts
    check('inventory', inventory)
    def stack_plan():
        stacks=read(c.rm.list_stacks,compartment_id=c.root,display_name='ai-runtime-01-stack',sort_by='DISPLAYNAME')
        active=[s for s in stacks if s.lifecycle_state=='ACTIVE']
        require(len(active)==1,'STACK_NOT_UNIQUE')
        stack=active[0].id
        audit('READ_START',operation='verify_stack')
        current=c.rm.get_stack(stack).data
        audit('STACK_VARIABLE_COUNT',count=len(current.variables or {}))
        c.verify_stack(stack)
        audit('READ_OK',operation='verify_stack')
        audit('READ_START',operation='list_jobs')
        jobs=c.jobs(stack)
        audit('READ_OK',operation='list_jobs')
        audit('JOB_COUNTS',total=len(jobs),failed=sum(j.lifecycle_state=='FAILED' for j in jobs),active=sum(j.lifecycle_state not in ('SUCCEEDED','FAILED','CANCELED') for j in jobs))
        require(not any(j.lifecycle_state not in ('SUCCEEDED','FAILED','CANCELED') for j in jobs),'ACTIVE_JOB')
        require(not any(j.operation=='APPLY' and j.lifecycle_state=='SUCCEEDED' for j in jobs),'PRIOR_SUCCESSFUL_APPLY')
        plans=[j for j in jobs if j.operation=='PLAN' and j.lifecycle_state=='SUCCEEDED']
        require(bool(plans),'NO_SUCCESSFUL_PLAN')
        plan=max(plans,key=lambda j:j.time_created)
        audit('READ_START',operation='verify_plan')
        c.verify_plan(stack,plan.id)
        audit('READ_OK',operation='verify_plan')
        return {'plan_verified':True,'plan_age_hours':round((datetime.now(timezone.utc)-plan.time_created).total_seconds()/3600,2),'fresh_plan_required_before_apply':True}
    check('stack_and_existing_plan',stack_plan)
    audit('READINESS_SUMMARY',blocked=failures,apply_authorized=False,billing_verified=False,network_verified=False,provisioning_iam_verified=False)
    return int(bool(failures))
if __name__=='__main__':
    sys.exit(main())
