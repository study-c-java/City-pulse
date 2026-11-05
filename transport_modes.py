"""Transport types from source tags, never inferred from city or line names."""
import hashlib
import json
import re
from functools import lru_cache
from pathlib import Path

URBAN_RAIL_MODES = ('subway', 'metro', 'light_rail', 'tram', 'monorail')
MODE_LABELS = {'subway':'地铁', 'metro':'地铁', 'light_rail':'轻轨', 'tram':'有轨电车',
               'monorail':'单轨', 'train':'铁路', 'bus':'公交', 'trolleybus':'无轨电车',
               'ferry':'轮渡', 'rail':'轨道（类型未明确）',
               'cable_tram':'缆索电车', 'aerialway':'缆车', 'funicular':'缆索铁路'}
GTFS_MODES = {'0':'tram', '1':'subway', '2':'train', '3':'bus', '4':'ferry',
              '5':'cable_tram', '6':'aerialway', '7':'funicular', '11':'trolleybus', '12':'monorail',
              '100':'train', '106':'train', '109':'train', '400':'subway',
              '700':'bus', '715':'bus', '800':'trolleybus', '900':'tram',
              '1000':'ferry', '1200':'ferry'}


@lru_cache(maxsize=8)
def _relation_tags(path, stamp):
    value=json.loads(Path(path).read_text(encoding='utf-8'))
    return {str(e['id']):e.get('tags',{}) for e in value.get('data',{}).get('elements',[])
            if e.get('type')=='relation' and e.get('id') is not None}


def cached_osm_tags(data_dir, source_id):
    # Only read the cache that belongs to this exact source; no name guessing.
    if not source_id or any(c not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-' for c in source_id):return {}
    path=Path(data_dir)/f'osm-{source_id}.json'
    try:return _relation_tags(str(path),(path.stat().st_mtime_ns,path.stat().st_size))
    except (OSError,ValueError,TypeError):return {}


def annotate_osm_line(line,tags):
    result={**line,'transport_mode':tags.get('route') or line.get('transport_mode') or 'rail',
            'name_en':tags.get('name:en') or line.get('name_en'),
            'network':tags.get('network') or line.get('network'),
            'operator':tags.get('operator') or line.get('operator')}
    # Reverse directions belong to one route only when operator/network, ref,
    # and actual stop endpoints agree. Preserve every direction and geometry.
    stops=[s for s in line.get('stations',[]) if not s.get('is_shape_point')]
    if (result['transport_mode'] in URBAN_RAIL_MODES and tags.get('ref')
            and re.fullmatch(r'Q[1-9][0-9]*', tags.get('wikidata', ''))
            and (tags.get('network') or tags.get('operator'))):
        # A line entity supplied by the source joins directions and branches,
        # including Cairo's different platform nodes for the same metro line.
        identity=[result['transport_mode'],result['network'],result['operator'],tags['ref'],tags['wikidata']]
        result['physical_line_id']='osm-route-'+hashlib.sha256(json.dumps(identity,ensure_ascii=False).encode()).hexdigest()[:20]
    elif len(stops)>=2 and (tags.get('network') or tags.get('operator')):
        endpoints=sorted((str(stops[0]['id']),str(stops[-1]['id'])))
        identity=[result['transport_mode'],result['network'],result['operator'],tags.get('ref',''),endpoints]
        result['physical_line_id']='osm-route-'+hashlib.sha256(json.dumps(identity,ensure_ascii=False).encode()).hexdigest()[:20]
    result['transport_mode_label']=MODE_LABELS.get(result['transport_mode'],'其他交通')
    return result


def describe_network(network,osm_tags=None):
    if not network.get('lines'):return network
    result={**network}
    lines=[]
    for line in network['lines']:
        if osm_tags is not None:
            line=annotate_osm_line(line,osm_tags.get(str(line['id']),{}))
        elif 'route_type' in line:
            mode=GTFS_MODES.get(str(line['route_type']),'unknown')
            line={**line,'transport_mode':mode,'transport_mode_label':MODE_LABELS.get(mode,'其他交通')}
        lines.append(line)
    result['lines']=lines
    modes={}
    for line in lines:
        mode=line.get('transport_mode')
        if mode:modes.setdefault(mode,set()).add(line.get('physical_line_id') or line.get('route_id') or line['id'])
    if not modes:return result
    summary=[{'mode':mode,'label':MODE_LABELS.get(mode,'其他交通'),'route_count':len(ids)} for mode,ids in sorted(modes.items())]
    result['transport_summary']=summary
    note='、'.join(f"{item['label']} {item['route_count']} 条" for item in summary)
    if set(modes)=={'train'}:
        note+='。此数据源只取得铁路线路，未取得地铁、轻轨或电车线路；不能代表城市地铁网。'
    result['transport_note']=note
    return result
