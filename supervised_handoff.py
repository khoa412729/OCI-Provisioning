"""Supervised console handoff: read-only acceptance of a new PLAN.
This module has no submit path. Never uses the owner credential.
Automatic Apply remains disabled, regardless of verification result.
"""
import argparse
import json
import sys
from datetime import datetime, timezone, timedelta
from engine import Blocked, require, audit, APPROVED_TF, TERMINAL, utc, within_window
from local_plan import LocalPlanOCI, read_profile, WINDOW_START
from bounded_autonomy import live_preflight, snapshot
import plan_audit

# Only a new PLAN after the migration preflight can qualify; source pin and scope also checked.
AFTER = datetime.fromisoformat('2026-12-10T04:11:49.341288+00:00')

# Only for supervised read-only review; engine.py autonomous 2h gate unchanged.
MAX_REVIEW_AGE = timedelta(hours=24)
REVIEW_VALIDITY = timedelta(minutes=5)

def select_candidate(jobs,now):
    require(len({j.id for j in jobs})==len(jobs),'DUPLICATE_JOB_ID')
    require(not any(j.time_created>now for j in jobs),'FUTURE_JOB')
    require(not any(j.operation=='APPLY' and j.lifecycle_state=='SUCCEEDED' for j in jobs),'PRIOR_APPLY')
    new=[j for j in jobs if j.time_created>AFTER]
    require(len(new)<=1,'MULTIPLE_NEW_JOBS_REVIEW')
    if not new:
        return 'WAITING_FOR_OWNER_CONSOLE_PLAN',None
    job=new[0]
    require(job.operation=='PLAN','UNEXPECTED_NEW_JOB')
    if job.lifecycle_state not in TERMINAL:
        return 'WAITING_FOR_PLAN_COMPLETION',None
    require(job.lifecycle_state=='SUCCEEDED','NEW_PLAN_NOT_SUCCESSFUL')
    require(timedelta(0)<=now-job.time_created<=MAX_REVIEW_AGE,'NEW_PLAN_STALE')
    require(not any(j.lifecycle_state not in TERMINAL for j in jobs),'ACTIVE_JOB')
    return 'CANDIDATE',job

def inspect(c, now, clock=lambda:datetime.now(timezone.utc)):
    require(within_window(utc(WINDOW_START),now),'WINDOW_CLOSED')
    c.verify_home()
    c.verify_stack(c.stack)
    jobs=c.jobs(c.stack)
    require(not any(i.lifecycle_state!='TERMINATED' for i in c.instances()),'INSTANCE_EXISTS')
    state,job=select_candidate(jobs,now)
    if job is None:
        return {'status':state,'job_count':len(jobs),'apply_authorized':False}
    live_preflight(c,c.stack)
    c.verify_plan(c.stack,job.id)
    facts=plan_audit.inspect(c,c.stack,job.id)
    require(facts.get('exact_single_instance_scope') is True and facts.get('boot_explicitly_verified') is True,'STRUCTURED_PLAN_UNVERIFIED')
    # inspect already caps size; exact 50 GB is pinned in source and verified in structured plan below.
    config=plan_audit.source(c,c.stack)
    response=c.rm.get_job_tf_plan(job.id,tf_plan_format='JSON').data
    if isinstance(response,dict):doc=response
    else:
        raw=response if isinstance(response,(str,bytes)) else response.content
        require(len(raw)<=8000000,'PLAN_JSON_TOO_LARGE')
        doc=json.loads(raw)
    sizes=plan_audit.safe_plan_facts(doc,c.target_compartment(),c.ad,plan_audit.literal(config,'subnet_id'),plan_audit.literal(config,'source_id'))
    require(sizes['boot_gb']==50 and sizes['vpu_per_gb']==10,'EXACT_BOOT_REQUIRED')
    c.verify_stack(c.stack)
    require(snapshot(jobs)==snapshot(c.jobs(c.stack)),'CONCURRENT_JOB_CHANGE')
    require(not any(i.lifecycle_state!='TERMINATED' for i in c.instances()),'CONCURRENT_INSTANCE')
    final=clock()
    require(within_window(utc(WINDOW_START),final),'WINDOW_CLOSED')
    require(timedelta(0)<=final-job.time_created<=MAX_REVIEW_AGE,'NEW_PLAN_STALE')
    require(final>=now,'CLOCK_REGRESSION')
    # Revalidation is a time-limited review, not a reservation or authorization.
    valid_until=min(final+REVIEW_VALIDITY,job.time_created+MAX_REVIEW_AGE,
                    utc(WINDOW_START)+timedelta(days=14))
    require(valid_until>final,'REVIEW_EXPIRED')
    return {'status':'PASS_STRUCTURED_PLAN_ONLY','job_count':len(jobs),'source_hash':APPROVED_TF,
            'boot_gb':50,'vpu_per_gb':10,'plan_created':job.time_created.isoformat(),
            'plan_age_minutes':round((final-job.time_created).total_seconds()/60,2),
            'reviewed_at':final.isoformat(),'review_valid_until':valid_until.isoformat(),
            'review_mode':'SUPERVISED_REVALIDATION_ONLY','capacity_verified':False,
            'owner_billing_review_required':True,'separate_apply_approval_required':True,
            'apply_authorized':False}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--profile',required=True)
    args=parser.parse_args()
    try:
        client=LocalPlanOCI(read_profile(args.profile),execute=False)
        audit('SUPERVISED_HANDOFF',**inspect(client,datetime.now(timezone.utc)))
        return 0
    except Blocked as e:
        audit('SUPERVISED_HANDOFF_BLOCKED',reason=str(e),apply_authorized=False)
        return 1
    except Exception as e:
        audit('SUPERVISED_HANDOFF_ERROR',error_type=type(e).__name__,http_status=getattr(e,'status',None),apply_authorized=False)
        return 1
if __name__=='__main__':sys.exit(main())
