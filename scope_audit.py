"""Read-only evidence probes. Never authorizes apply or prints identifiers/keys."""
import io
import ipaddress
import math
import re
import zipfile
from datetime import datetime, timezone, timedelta
from engine import APPROVED_TF, tf_hash, require, REGION, audit

def literal(text, key):
    # Evidence extraction from hash-pinned reviewed source only, not a general HCL parser.
    matches=re.findall(r'(?m)^\s*'+re.escape(key)+r'\s*=\s*"([^"\r\n]+)"\s*(?:#.*)?$',text)
    require(len(matches)==1,'SOURCE_LITERAL_REVIEW_REQUIRED')
    return matches[0]

def source(c, stack):
    response=c.rm.get_stack_tf_config(stack)
    blob=response.data if isinstance(response.data,bytes) else response.data.content
    require(tf_hash(blob)==APPROVED_TF,'STACK_HASH_MISMATCH')
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        return z.read('main.tf').decode('utf-8',errors='strict')

def ingress_class(rule):
    if getattr(rule,'direction','INGRESS') != 'INGRESS':
        return 'EGRESS'
    if rule.protocol!='6' or getattr(rule,'source_type',None)!='CIDR_BLOCK':
        return 'OTHER_REVIEW'
    try:
        net=ipaddress.ip_network(rule.source,strict=True)
    except (ValueError,TypeError):
        return 'OTHER_REVIEW'
    ports=getattr(getattr(rule,'tcp_options',None),'destination_port_range',None)
    if not ports or ports.min!=22 or ports.max!=22:
        return 'OTHER_REVIEW'
    return 'SSH_HOST' if net.prefixlen==net.max_prefixlen else 'SSH_BROAD'

def rule_facts(rule):
    # No raw CIDR, OCID, public IP or security-list identifier.
    protocol=getattr(rule,'protocol',None)
    protocol=protocol if protocol in ('all','1','6','17','58') else 'OTHER'
    prefix=None
    if getattr(rule,'source_type',None)=='CIDR_BLOCK':
        try:
            n=ipaddress.ip_network(rule.source,strict=True)
            prefix={'version':n.version,'length':n.prefixlen}
        except (ValueError,TypeError): pass
    opts=getattr(rule,'tcp_options',None) if protocol=='6' else getattr(rule,'udp_options',None) if protocol=='17' else None
    ports=getattr(opts,'destination_port_range',None)
    icmp=getattr(rule,'icmp_options',None)
    return {'classification':ingress_class(rule),'protocol':protocol,'cidr_prefix':prefix,
            'destination_ports':[ports.min,ports.max] if ports else None,
            'icmp_type':getattr(icmp,'type',None),'icmp_code':getattr(icmp,'code',None),
            'stateless':getattr(rule,'is_stateless',None)}

def source_scalar(text,key):
    # Only simple single-line literals are classified. Unknown/ambiguous stays unknown.
    vals=re.findall(r'(?m)^\s*'+re.escape(key)+r'\s*=\s*("?)(true|false|[0-9]+)\1\s*(?:#.*)?$',text)
    if len(vals)!=1: return None
    quote,val=vals[0]
    return {'literal':val,'quoted':bool(quote)}

def network(c, text):
    subnet_id=literal(text,'subnet_id')
    require(subnet_id.startswith('ocid1.subnet.'),'SUBNET_SCOPE_REVIEW_REQUIRED')
    net=c.oci.core.VirtualNetworkClient(c.config,retry_strategy=c.oci.retry.NoneRetryStrategy(),timeout=(10,45))
    sub=net.get_subnet(subnet_id).data
    vcn=net.get_vcn(sub.vcn_id).data
    route=net.get_route_table(sub.route_table_id).data
    require(sub.lifecycle_state=='AVAILABLE' and vcn.lifecycle_state=='AVAILABLE','NETWORK_UNAVAILABLE')
    classes=[]; facts=[]
    for sid in sub.security_list_ids:
        sl=net.get_security_list(sid).data
        classes.extend(ingress_class(r) for r in sl.ingress_security_rules)
        facts.extend(rule_facts(r) for r in sl.ingress_security_rules)
    # Never assume an absent/multiline/computed NSG expression means no NSGs.
    nsg_lines=re.findall(r'(?m)^\s*nsg_ids\s*=.*$',text)
    nsg_state='ABSENT_IN_PINNED_SOURCE' if not nsg_lines else 'REVIEW_REQUIRED'
    igws=c.all(net.list_internet_gateways,compartment_id=vcn.compartment_id,vcn_id=vcn.id)
    audit('NETWORK_EVIDENCE',security_list_count=len(sub.security_list_ids),
          ingress_classes={k:classes.count(k) for k in sorted(set(classes))},
          nsg_source=nsg_state,public_ip_prohibited=sub.prohibit_public_ip_on_vnic,
          route_count=len(route.route_rules),internet_gateway_count=len(igws),
          enabled_gateway_count=sum(g.is_enabled is True for g in igws),
          ingress_rules=facts,
          default_ipv4_route_to_enabled_gateway=any(r.destination=='0.0.0.0/0' and r.network_entity_id in {g.id for g in igws if g.is_enabled is True} for r in route.route_rules),
          network_verified=False)
    return {'facts_read':True,'owner_ssh_source_and_effective_rules_review_required':True}

def image(c,text):
    image_id=literal(text,'source_id')
    require(image_id.startswith('ocid1.image.'),'IMAGE_SCOPE_REVIEW_REQUIRED')
    im=c.compute.get_image(image_id).data
    audit('IMAGE_EVIDENCE',available=im.lifecycle_state=='AVAILABLE',
          operating_system=im.operating_system,operating_system_version=im.operating_system_version,
          image_gb=im.size_in_mbs/1024 if im.size_in_mbs is not None else None,
          boot_size_explicit=bool(re.search(r'(?m)^\s*boot_volume_size_in_gbs\s*=',text)),
          vpu_explicit=bool(re.search(r'(?m)^\s*boot_volume_vpus_per_gb\s*=',text)),
          public_ip_true=bool(re.search(r'(?m)^\s*assign_public_ip\s*=\s*true\s*$',text)),
          agent_config_present=bool(re.search(r'(?m)^\s*agent_config\s*\{',text)),
          source_public_ip=source_scalar(text,'assign_public_ip'),
          source_boot_gb=source_scalar(text,'boot_volume_size_in_gbs'),
          source_vpu=source_scalar(text,'boot_volume_vpus_per_gb'),
          source_run_command_disabled=source_scalar(text,'is_management_disabled'),
          boot_image_verified=False)
    return {'facts_read':True,'always_free_image_and_boot_review_required':True}

def usage(c, query):
    now=datetime.now(timezone.utc)
    start=now.replace(day=1,hour=0,minute=0,second=0,microsecond=0)
    end=now.replace(hour=0,minute=0,second=0,microsecond=0)
    require(end>start,'MONTH_DATA_NOT_YET_AVAILABLE')
    client=c.oci.usage_api.UsageapiClient(c.config,retry_strategy=c.oci.retry.NoneRetryStrategy(),timeout=(10,45))
    groups=['service','skuPartNumber','unit'] if query=='USAGE' else ['currency']
    d=c.oci.usage_api.models.RequestSummarizedUsagesDetails(tenant_id=c.root,time_usage_started=start,
        time_usage_ended=end,granularity='DAILY',query_type=query,group_by=groups,is_aggregate_by_time=True)
    rows=[]; page=None; seen=set()
    while True:
        resp=client.request_summarized_usages(d,**({'page':page} if page else {}))
        rows.extend(resp.data.items)
        page=resp.headers.get('opc-next-page')
        if not page: break
        require(page not in seen and len(seen)<100,'USAGE_PAGINATION_INCOMPLETE')
        seen.add(page)
    field='computed_quantity' if query=='USAGE' else 'computed_amount'
    values=[getattr(r,field,None) for r in rows]
    require(all(type(v) in (int,float) and math.isfinite(v) for v in values),'USAGE_VALUE_UNKNOWN')
    audit('USAGE_EVIDENCE',query=query,start=start.isoformat(),end_exclusive=end.isoformat(),
          rows=len(rows),nonzero_rows=sum(v!=0 for v in values),billing_verified=False,
          reporting_latency_and_trial_status_review_required=True)
    return {'query_returned':True,'rows':len(rows),'nonzero_rows':sum(v!=0 for v in values)}
,text)
    if len(vals)!=1: return None
    quote,val=vals[0]
    return {'literal':val,'quoted':bool(quote)}

def network(c, text):
    subnet_id=literal(text,'subnet_id')
    require(subnet_id.startswith('ocid1.subnet.'),'SUBNET_SCOPE_REVIEW_REQUIRED')
    net=c.oci.core.VirtualNetworkClient(c.config,retry_strategy=c.oci.retry.NoneRetryStrategy(),timeout=(10,45))
    sub=net.get_subnet(subnet_id).data
    vcn=net.get_vcn(sub.vcn_id).data
    route=net.get_route_table(sub.route_table_id).data
    require(sub.lifecycle_state=='AVAILABLE' and vcn.lifecycle_state=='AVAILABLE','NETWORK_UNAVAILABLE')
    classes=[]
    for sid in sub.security_list_ids:
        sl=net.get_security_list(sid).data
        classes.extend(ingress_class(r) for r in sl.ingress_security_rules)
    # Never assume an absent/multiline/computed NSG expression means no NSGs.
    nsg_lines=re.findall(r'(?m)^\s*nsg_ids\s*=.*$',text)
    nsg_state='ABSENT_IN_PINNED_SOURCE' if not nsg_lines else 'REVIEW_REQUIRED'
    igws=c.all(net.list_internet_gateways,compartment_id=vcn.compartment_id,vcn_id=vcn.id)
    audit('NETWORK_EVIDENCE',security_list_count=len(sub.security_list_ids),
          ingress_classes={k:classes.count(k) for k in sorted(set(classes))},
          nsg_source=nsg_state,public_ip_prohibited=sub.prohibit_public_ip_on_vnic,
          route_count=len(route.route_rules),internet_gateway_count=len(igws),
          enabled_gateway_count=sum(g.is_enabled is True for g in igws),
          network_verified=False)
    return {'facts_read':True,'owner_ssh_source_and_effective_rules_review_required':True}

def image(c,text):
    image_id=literal(text,'source_id')
    require(image_id.startswith('ocid1.image.'),'IMAGE_SCOPE_REVIEW_REQUIRED')
    im=c.compute.get_image(image_id).data
    audit('IMAGE_EVIDENCE',available=im.lifecycle_state=='AVAILABLE',
          operating_system=im.operating_system,operating_system_version=im.operating_system_version,
          image_gb=im.size_in_mbs/1024 if im.size_in_mbs is not None else None,
          boot_size_explicit=bool(re.search(r'(?m)^\s*boot_volume_size_in_gbs\s*=',text)),
          vpu_explicit=bool(re.search(r'(?m)^\s*boot_volume_vpus_per_gb\s*=',text)),
          public_ip_true=bool(re.search(r'(?m)^\s*assign_public_ip\s*=\s*true\s*$',text)),
          agent_config_present=bool(re.search(r'(?m)^\s*agent_config\s*\{',text)),
          boot_image_verified=False)
    return {'facts_read':True,'always_free_image_and_boot_review_required':True}

def usage(c, query):
    now=datetime.now(timezone.utc)
    start=now.replace(day=1,hour=0,minute=0,second=0,microsecond=0)
    end=now.replace(hour=0,minute=0,second=0,microsecond=0)
    require(end>start,'MONTH_DATA_NOT_YET_AVAILABLE')
    client=c.oci.usage_api.UsageapiClient(c.config,retry_strategy=c.oci.retry.NoneRetryStrategy(),timeout=(10,45))
    groups=['service','skuPartNumber','unit'] if query=='USAGE' else ['currency']
    d=c.oci.usage_api.models.RequestSummarizedUsagesDetails(tenant_id=c.root,time_usage_started=start,
        time_usage_ended=end,granularity='DAILY',query_type=query,group_by=groups,is_aggregate_by_time=True)
    rows=[]; page=None; seen=set()
    while True:
        resp=client.request_summarized_usages(d,**({'page':page} if page else {}))
        rows.extend(resp.data.items)
        page=resp.headers.get('opc-next-page')
        if not page: break
        require(page not in seen and len(seen)<100,'USAGE_PAGINATION_INCOMPLETE')
        seen.add(page)
    field='computed_quantity' if query=='USAGE' else 'computed_amount'
    values=[getattr(r,field,None) for r in rows]
    require(all(type(v) in (int,float) and math.isfinite(v) for v in values),'USAGE_VALUE_UNKNOWN')
    audit('USAGE_EVIDENCE',query=query,start=start.isoformat(),end_exclusive=end.isoformat(),
          rows=len(rows),nonzero_rows=sum(v!=0 for v in values),billing_verified=False,
          reporting_latency_and_trial_status_review_required=True)
    return {'query_returned':True,'rows':len(rows),'nonzero_rows':sum(v!=0 for v in values)}
