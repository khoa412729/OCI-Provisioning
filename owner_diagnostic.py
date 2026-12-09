"""Owner Cloud Shell diagnostic: GET/list only, no create/update/delete or secret output."""
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

REGION='ap-singapore-1'
PIN='3ceebb317ee66feabb8694d25b148a446cb040eae77184429272e6ed478f2991'
HISTORICAL_PIN='c9fcfd034cd9d3f497c989a687dc75b49b61833d3bb917edbf92e0419048c932'
STACK_PATTERN=re.compile(r'ocid1\.ormstack\.oc1\.ap-singapore-1\.[A-Za-z0-9._-]+')
ALLOWED={('stack','get'),('stack','get-stack-tf-config'),('job','list'),('job','get-job-tf-plan'),('job','get-job-tf-config')}
class DiagnosticBlocked(Exception): pass

def cli(resource,operation,*args):
    if (resource,operation) not in ALLOWED: raise DiagnosticBlocked('OPERATION_NOT_ALLOWED')
    cmd=['oci','resource-manager',resource,operation,'--region',REGION,*args]
    result=subprocess.run(cmd,capture_output=True,text=True,timeout=90,check=False)
    if result.returncode:
        # Never emit raw CLI error body, which can contain identifiers.
        status=re.search(r'"status"\s*:\s*(\d+)',result.stderr)
        raise DiagnosticBlocked('CLI_'+operation.upper().replace('-','_')+'_FAILED_'+(status.group(1) if status else 'UNKNOWN'))
    return result.stdout

def read_zip(path, allowed=(PIN,)):
    if path.stat().st_size>2_000_000: raise DiagnosticBlocked('ZIP_TOO_LARGE')
    with zipfile.ZipFile(path) as z:
        if z.namelist()!=['main.tf'] or z.getinfo('main.tf').file_size>100_000:
            raise DiagnosticBlocked('CONFIG_SCOPE')
        blob=z.read('main.tf')
    if hashlib.sha256(blob).hexdigest() not in allowed: raise DiagnosticBlocked('CONFIG_HASH_MISMATCH')
    return blob.decode('utf-8')

def summary(doc):
    rows=doc.get('resource_changes')
    if not isinstance(rows,list) or len(rows)!=1: raise DiagnosticBlocked('PLAN_RESOURCE_COUNT')
    r=rows[0]; c=r.get('change',{})
    if r.get('address')!='oci_core_instance.generated_oci_core_instance' or r.get('mode')!='managed' or r.get('type')!='oci_core_instance' or c.get('actions')!=['create'] or c.get('before') is not None:
        raise DiagnosticBlocked('PLAN_RESOURCE_SCOPE')
    a=c.get('after') or {}
    def block(k):
        v=a.get(k)
        return v[0] if isinstance(v,list) and len(v)==1 and isinstance(v[0],dict) else v if isinstance(v,dict) else {}
    shape=block('shape_config'); src=block('source_details'); nic=block('create_vnic_details')
    def num(v):
        if type(v) in (int,float) and 0<=v<=10000: return v
        if isinstance(v,str) and v.isdigit() and len(v)<=5: return int(v)
        return None
    return dict(resource_count=1,create_only=True,expected_name=a.get('display_name')=='ai-runtime-01',
                expected_shape=a.get('shape')=='VM.Standard.A1.Flex',ocpu=num(shape.get('ocpus')),
                ram_gb=num(shape.get('memory_in_gbs')),boot_gb=num(src.get('boot_volume_size_in_gbs')),
                vpu_per_gb=num(src.get('boot_volume_vpus_per_gb')),public_ipv4=nic.get('assign_public_ip') in (True,'true'),
                image_source=src.get('source_type')=='image')

def main():
    stack=input('Existing stack OCID (local only): ').strip()
    if not STACK_PATTERN.fullmatch(stack): raise DiagnosticBlocked('STACK_ID_SCOPE')
    details=json.loads(cli('stack','get','--stack-id',stack))['data']
    if details.get('display-name')!='ai-runtime-01-stack' or details.get('lifecycle-state')!='ACTIVE':
        raise DiagnosticBlocked('STACK_SCOPE')
    jobs=json.loads(cli('job','list','--stack-id',stack,'--all'))['data']
    plans=[j for j in jobs if j.get('operation')=='PLAN' and j.get('lifecycle-state')=='SUCCEEDED']
    if not plans: raise DiagnosticBlocked('NO_SUCCESSFUL_PLAN')
    plan=max(plans,key=lambda j:j['time-created'])
    if not re.fullmatch(r'ocid1\.ormjob\.oc1\.ap-singapore-1\.[A-Za-z0-9._-]+',plan['id']):
        raise DiagnosticBlocked('PLAN_ID_SCOPE')
    with tempfile.TemporaryDirectory(prefix='oci-owner-diag-') as td:
        path=Path(td)
        cli('stack','get-stack-tf-config','--stack-id',stack,'--file',str(path/'stack.zip'))
        read_zip(path/'stack.zip')
        cli('job','get-job-tf-config','--job-id',plan['id'],'--file',str(path/'job.zip'))
        job_source=read_zip(path/'job.zip', allowed=(PIN,HISTORICAL_PIN))
        same=hashlib.sha256(job_source.encode('utf-8')).hexdigest()==PIN
        print(json.dumps({'stack_and_job_hash_match':same,'historical_plan':not same,'apply_authorized':False}),flush=True)
        cli('job','get-job-tf-plan','--job-id',plan['id'],'--file',str(path/'plan.json'),'--tf-plan-format','JSON')
        if (path/'plan.json').stat().st_size>8_000_000: raise DiagnosticBlocked('PLAN_TOO_LARGE')
        facts=summary(json.loads((path/'plan.json').read_text()))
        print(json.dumps(dict(facts,apply_authorized=False,mutation_performed=False),sort_keys=True))
if __name__=='__main__':
    try: main()
    except DiagnosticBlocked as e:
        print(json.dumps({'blocked':str(e),'mutation_performed':False,'apply_authorized':False}));sys.exit(1)
    except Exception as e:
        print(json.dumps({'blocked':type(e).__name__,'mutation_performed':False,'apply_authorized':False}));sys.exit(1)
