"""Display service corridors separately from SEQ's complete multimodal feed."""
import hashlib

def is_seq(source):
    return source.get('id')=='catalog-mdb-3048' and source.get('country_code')=='AU'

def describe_source(source):
    if not is_seq(source):return source
    return {**source,'name':'Translink SEQ · 综合交通网络（含校车）',
            'coverage_warning':'包含公交、铁路、轮渡、电车及校车。布里斯班默认仅显示铁路；可切换全部交通。铁路按起讫服务归组，方向与区间记录不代表独立铁路线路。',
            'default_transport_mode':'train' if source.get('city') in ('布里斯班','Brisbane','Brisbane City') else None}

def describe_network(network):
    source=describe_source(network.get('source') or {})
    if not is_seq(source):return network
    network={**network,'source':source}
    lines=[]
    for line in network.get('lines',[]):
        if str(line.get('route_type'))=='2':
            name=line.get('route_name') or line.get('name') or line['id']
            endpoints=sorted(part.strip().casefold() for part in name.split(' - '))
            key='seq-service-'+hashlib.sha256('|'.join(endpoints).encode()).hexdigest()[:16]
            line={**line,'color_group_id':key,'display_short_name':name}
        lines.append(line)
    network['lines']=lines
    return network
