"""Structured read-only historical Plan inspection; never submits jobs."""
import json
import math
from engine import require, audit, NAME, SHAPE, OCPU, RAM, BOOT, decision
from datetime import datetime, timezone
from scope_audit import source, literal

def one_block(obj,key):
    value=obj.get(key)
    if isinstance(value,list) and len(value)==1 and isinstance(value[0],dict):
        return value[0]
    if isinstance(value,dict):
        return value
    return {}

def numeric(value):
    if type(value) in (int,float) and math.isfinite(value):
        return value
    if isinstance(value,str) and value.isdigit():
        return int(value)
    return None

def safe_plan_facts(doc,root,ad,subnet,image):
    require(isinstance(doc,dict),'PLAN_JSON_INVALID')
    require(doc.get('errored') is not True,'PLAN_JSON_ERRORED')
    changes=doc.get('resource_changes')
    require(isinstance(changes,list) and len(changes)==1,'PLAN_JSON_RESOURCE_COUNT')
    row=changes[0]
    require(row.get('mode')=='managed' and row.get('type')=='oci_core_instance' and
            row.get('address')=='oci_core_instance.generated_oci_core_instance','PLAN_JSON_RESOURCE_SCOPE')
    change=row.get('change',{})
    require(change.get('actions')==['create'] and change.get('before') is None,'PLAN_JSON_ACTION_SCOPE')
    after=change.get('after')
    require(isinstance(after,dict),'PLAN_JSON_VALUES_MISSING')
    cfg=one_block(after,'shape_config')
    vnic=one_block(after,'create_vnic_details')
    src=one_block(after,'source_details')
    facts={'resource_count':1,'create_only':True,
        'name_match':after.get('display_name')==NAME,'shape_match':after.get('shape')==SHAPE,
        'ocpu':numeric(cfg.get('ocpus')),'ram_gb':numeric(cfg.get('memory_in_gbs')),
        'compartment_match':after.get('compartment_id')==root,
        'ad_match':after.get('availability_domain')==ad,
        'subnet_match':vnic.get('subnet_id')==subnet,
        'image_match':src.get('source_id')==image,'image_source':src.get('source_type')=='image',
        'public_ipv4':vnic.get('assign_public_ip') is True or vnic.get('assign_public_ip')=='true',
        'boot_gb':numeric(src.get('boot_volume_size_in_gbs')),
        'vpu_per_gb':numeric(src.get('boot_volume_vpus_per_gb')),
        'nsg_ids_empty':vnic.get('nsg_ids') in (None,[])}
    return facts

def inspect(c,stack,job):
    config=source(c,stack)
    response=c.rm.get_job_tf_plan(job,tf_plan_format='JSON').data
    if isinstance(response,dict):
        doc=response
    else:
        raw=response if isinstance(response,(str,bytes)) else response.content
        require(len(raw)<=8_000_000,'PLAN_JSON_TOO_LARGE')
        doc=json.loads(raw)
    facts=safe_plan_facts(doc,c.target_compartment(),c.ad,literal(config,'subnet_id'),literal(config,'source_id'))
    audit('STRUCTURED_PLAN_FACTS',**facts)
    for key in ('name_match','shape_match','compartment_match','ad_match','subnet_match','image_match','image_source','public_ipv4','nsg_ids_empty'):
        require(facts[key] is True,'PLAN_JSON_SCOPE_'+key.upper())
    require(facts['ocpu']==OCPU and facts['ram_gb']==RAM,'PLAN_JSON_SIZE')
    # Unknown defaults are not treated as verified boot settings.
    boot=facts['boot_gb']; vpu=facts['vpu_per_gb']
    require(boot is None or 0<boot<=BOOT,'PLAN_JSON_BOOT_SIZE')
    require(vpu is None or vpu==10,'PLAN_JSON_VPU')
    return {'exact_single_instance_scope':True,'boot_explicitly_verified':boot is not None and vpu is not None,
            'fresh_plan_required':True}

def read_only_decision(c,stack):
    jobs=c.jobs(stack); instances=c.instances()
    op,pred=decision(jobs,instances,c.log,datetime.now(timezone.utc))
    audit('DRY_RUN_DECISION',proposed=op,job_count=len(jobs),instance_count=len(instances),
          mutation_performed=False,apply_authorized=False)
    return {'proposed':op,'mutation_performed':False,'production_activation_dry_run':False}
