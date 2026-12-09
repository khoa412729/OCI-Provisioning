"""Maximum bounded autonomy: read-only gate evidence, separate PLAN-only capability.
No credential changes, no direct LaunchInstance, no automatic Apply approval.
"""
from datetime import datetime, timezone, timedelta
import json
import os
import sys
from engine import (OCI, APPROVED_TF, REGION, TERMINAL, OCPU, RAM, BOOT,
                    Blocked, audit, require, utc, within_window, decision)
import scope_audit
import plan_audit

OWNER_GATES=('credentials_verified','iam_verified','always_free_verified','no_upgrade_verified',
             'monthly_usage_verified','boot_and_image_verified','network_security_verified',
             'single_writer_verified','github_budget_verified')

def network_scope_ok(f):
    if not isinstance(f,dict): return False
    if f.get('public_ip_prohibited') is not False or f.get('default_ipv4_route_to_enabled_gateway') is not True:
        return False
    if f.get('nsg_source')!='ABSENT_IN_PINNED_SOURCE': return False
    rules=f.get('ingress_rules')
    if not isinstance(rules,list): return False
    ssh=0
    for rule in rules:
        prefix=rule.get('cidr_prefix') or {}
        if (rule.get('protocol')=='6' and rule.get('classification')=='SSH_HOST' and
            rule.get('destination_ports')==[22,22] and prefix=={'version':4,'length':32}
            and rule.get('stateless') is False):
            ssh+=1
        elif (rule.get('protocol')=='1' and rule.get('icmp_type')==3 and rule.get('stateless') is False
              and prefix.get('version')==4 and
              ((rule.get('icmp_code')==4 and prefix.get('length')==0) or
               (rule.get('icmp_code') is None and prefix.get('length')==16))):
            continue
        else:
            return False
    return ssh==1

def inventory_empty(c):
    compartments=c.all(c.identity.list_compartments,c.root,compartment_id_in_subtree=True,
                       access_level='ANY',lifecycle_state='ACTIVE')
    ids=[c.root]+[x.id for x in compartments]
    storage=c.oci.core.BlockstorageClient(c.config,retry_strategy=c.oci.retry.NoneRetryStrategy(),timeout=(10,45))
    counts={'instances':0,'boot':0,'block':0}
    for cid in ids:
        counts['instances']+=sum(x.lifecycle_state!='TERMINATED' for x in c.all(c.compute.list_instances,cid))
        counts['boot']+=sum(x.lifecycle_state!='TERMINATED' for x in c.all(storage.list_boot_volumes,availability_domain=c.ad,compartment_id=cid))
        counts['block']+=sum(x.lifecycle_state!='TERMINATED' for x in c.all(storage.list_volumes,compartment_id=cid,availability_domain=c.ad))
    audit('AUTONOMY_INVENTORY',**counts)
    require(not any(counts.values()),'AUTONOMY_NONEMPTY_INVENTORY')

def live_preflight(c,stack):
    c.verify_home()
    c.verify_stack(stack)
    c.quota()
    inventory_empty(c)
    cfg=scope_audit.source(c,stack)
    net=scope_audit.network(c,cfg)
    require(network_scope_ok(net),'AUTONOMY_NETWORK_SCOPE')
    im=scope_audit.image(c,cfg)
    require(im.get('image_available') is True,'AUTONOMY_IMAGE_UNAVAILABLE')
    for query in ('USAGE','COST'):
        usage=scope_audit.usage(c,query)
        require(usage.get('query_returned') is True and usage.get('nonzero_rows')==0,
                'AUTONOMY_USAGE_REVIEW_REQUIRED')
    audit('AUTONOMY_LIVE_PREFLIGHT_PASS',apply_authorized=False,
          owner_evidence_required=True,reporting_latency_unresolved=True)
    return {'machine_preflight_pass':True,'owner_evidence_required':True,'apply_authorized':False}

def check_plan_approval(a,now,stack,start):
    require(isinstance(a,dict) and a.get('operation')=='PLAN_ONLY','PLAN_APPROVAL_SCOPE')
    require(a.get('stack_id')==stack and a.get('tf_sha256')==APPROVED_TF and a.get('region')==REGION,
            'PLAN_APPROVAL_SCOPE')
    require(a.get('window_start')==start.isoformat(),'PLAN_APPROVAL_WINDOW')
    require(a.get('owner_approved') is True,'PLAN_OWNER_APPROVAL')
    for key in OWNER_GATES:
        require(a.get(key) is True,'PLAN_APPROVAL_'+key.upper())
    issued,expires=utc(a['issued_at']),utc(a['expires_at'])
    require(issued<=now<expires<=issued+timedelta(hours=24),'PLAN_APPROVAL_STALE')
    return issued

def snapshot(jobs):
    return sorted((j.id,j.operation,j.lifecycle_state,j.time_created) for j in jobs)

def plan_only(now,env,factory=OCI,clock=lambda:datetime.now(timezone.utc)):
    require(env.get('OCI_PLAN_ENABLED')=='true' and env.get('OCI_APPLY_ENABLED')=='false',
            'PLAN_ONLY_INTERLOCK')
    start=utc(env['OCI_WINDOW_START'])
    require(within_window(start,now),'WINDOW_CLOSED')
    stack=env['OCI_STACK_ID']
    require(stack.startswith('ocid1.ormstack.oc1.ap-singapore-1.'),'STACK_ID_SCOPE')
    a=json.loads(env['OCI_PLAN_APPROVAL_JSON'])
    issued=check_plan_approval(a,now,stack,start)
    c=factory()
    live_preflight(c,stack)
    jobs=c.jobs(stack); instances=c.instances()
    require(not any(i.lifecycle_state!='TERMINATED' for i in instances),'INSTANCE_EXISTS')
    require(not any(j.lifecycle_state not in TERMINAL for j in jobs),'ACTIVE_JOB')
    require(not any(j.operation=='APPLY' and j.lifecycle_state=='SUCCEEDED' for j in jobs),'PRIOR_APPLY')
    # One job per approval, including failed jobs. Never silently retry a failed or ambiguous submit.
    require(not any(j.time_created>=issued for j in jobs),'PLAN_APPROVAL_ALREADY_USED')
    op,pred=decision(jobs,instances,c.log,now)
    if op=='APPLY':
        return 'EXISTING_FRESH_PLAN_NO_SUBMIT'
    require(op=='PLAN','PLAN_ONLY_UNEXPECTED_HISTORY')
    c.verify_stack(stack)
    current=c.jobs(stack)
    require(snapshot(jobs)==snapshot(current),'CONCURRENT_CHANGE')
    require(not any(i.lifecycle_state!='TERMINATED' for i in c.instances()),'CONCURRENT_INSTANCE')
    final=clock()
    check_plan_approval(a,final,stack,start)
    require(within_window(start,final),'WINDOW_CLOSED')
    # Hard-coded operation: this entry point cannot submit APPLY.
    c.submit(stack,'PLAN',pred,start)
    return 'PLAN_ONLY_SUBMITTED'

def main():
    try:
        audit(plan_only(datetime.now(timezone.utc),os.environ))
        return 0
    except Blocked as e:
        audit('PLAN_ONLY_BLOCKED',reason=str(e)); return 1
    except Exception as e:
        audit('PLAN_ONLY_ERROR',error_type=type(e).__name__,status=getattr(e,'status',None)); return 1

if __name__=='__main__': sys.exit(main())
