"""Read-only readiness evidence. Never creates jobs or resources."""
from engine import OCI, audit, require, Blocked, APPROVED_TF, REGION, plan_is_safe
import re
from datetime import datetime, timezone
import sys
import scope_audit
import plan_audit
import bounded_autonomy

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
        stacks=read(c.rm.list_stacks,compartment_id=c.target_compartment(),display_name='ai-runtime-01-stack',sort_by='DISPLAYNAME')
        active=[s for s in stacks if s.lifecycle_state=='ACTIVE']
        require(len(active)==1,'STACK_NOT_UNIQUE')
        stack=active[0].id
        audit('READ_START',operation='verify_stack')
        current=c.rm.get_stack(stack).data
        audit('STACK_VARIABLE_COUNT',count=len(current.variables or {}))
        require(current.display_name=='ai-runtime-01-stack' and current.compartment_id==c.target_compartment() and current.lifecycle_state=='ACTIVE','STACK_SCOPE')
        variables=current.variables or {}
        # Do not log variable values or unrecognized names.
        allowed={'tenancy_ocid':c.root,'tenancy':c.root,'compartment_ocid':c.target_compartment(),'region':REGION}
        known=sorted(k for k in variables if k in allowed)
        unknown=len(variables)-len(known)
        matches=all(variables[k]==allowed[k] for k in known)
        audit('STACK_VARIABLE_REVIEW',known_keys=known,unknown_count=unknown,scope_values_match=matches)
        def stack_hash():
            require(c.hash_response(c.rm.get_stack_tf_config(stack))==APPROVED_TF,'STACK_HASH_MISMATCH')
        check('stack_source_hash',stack_hash)
        def variables_review():
            require(not unknown and matches,'VARIABLE_SCOPE_REVIEW_REQUIRED')
            return {'reserved_scope_variables_only':True}
        check('stack_variable_scope',variables_review)
        check('production_stack_guard',lambda: c.verify_stack(stack))
        audit('READ_OK',operation='get_stack')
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
        detail=c.rm.get_job(plan.id).data
        require(detail.stack_id==stack and detail.operation=='PLAN' and detail.lifecycle_state=='SUCCEEDED','PLAN_SCOPE')
        def plan_variables():
            require(isinstance(detail.variables,dict),'PLAN_VARIABLES_UNAVAILABLE')
            require(detail.variables==variables,'PLAN_VARIABLES_MISMATCH')
        check('historical_plan_variables',plan_variables)
        check('historical_plan_source_hash',lambda: require(c.hash_response(c.rm.get_job_tf_config(plan.id))==APPROVED_TF,'PLAN_HASH_MISMATCH'))
        check('historical_plan_log',lambda: require(plan_is_safe(c.log(plan.id)),'PLAN_NOT_SAFE'))
        check('production_plan_guard',lambda: c.verify_plan(stack,plan.id))
        check('historical_structured_plan',lambda: plan_audit.inspect(c,stack,plan.id))
        check('read_only_decision',lambda: plan_audit.read_only_decision(c,stack))
        audit('READ_OK',operation='get_job')
        return {'plan_detail_read':True,'plan_age_hours':round((datetime.now(timezone.utc)-plan.time_created).total_seconds()/3600,2),'fresh_plan_required_before_apply':True}
    check('stack_and_existing_plan',stack_plan)
    def scope_probe(fn):
        stacks=c.all(c.rm.list_stacks,compartment_id=c.target_compartment(),display_name='ai-runtime-01-stack')
        active=[s for s in stacks if s.lifecycle_state=='ACTIVE']
        require(len(active)==1,'STACK_NOT_UNIQUE')
        c.verify_stack(active[0].id)
        return fn(c,scope_audit.source(c,active[0].id))
    # Recheck live network rule facts after owner-confirmed read-only access.
    check('network_read_evidence',lambda: scope_probe(scope_audit.network))
    check('image_boot_read_evidence',lambda: scope_probe(scope_audit.image))
    check('monthly_usage_read_evidence',lambda: scope_audit.usage(c,'USAGE'))
    check('monthly_cost_read_evidence',lambda: scope_audit.usage(c,'COST'))
    # Reuse the exact machine preflight used before future provisioning submissions.
    def autonomous_preflight():
        stacks=c.all(c.rm.list_stacks,compartment_id=c.target_compartment(),display_name='ai-runtime-01-stack')
        active=[x for x in stacks if x.lifecycle_state=='ACTIVE']
        require(len(active)==1,'STACK_NOT_UNIQUE')
        return bounded_autonomy.live_preflight(c,active[0].id)
    check('autonomy_machine_preflight',autonomous_preflight)
    audit('READINESS_SUMMARY',blocked=failures,apply_authorized=False,billing_verified=False,network_verified=False,provisioning_iam_verified=False)
    return int(bool(failures))
if __name__=='__main__':
    sys.exit(main())

# Revalidate corrected scope scalar parser.

# Remove duplicate tail and verify final source.

# Revalidate monitor GetJobTfPlan after exact IAM repair and owner-approved storage pin update.
# Historical PLAN_HASH_MISMATCH is expected; keep fail-closed until a fresh approved Plan exists.
