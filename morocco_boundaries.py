"""Identity-pinned city and arrondissement boundaries in Morocco."""
import json
import math
import re
import time
import urllib.parse
from pathlib import Path


CITIES = {
    'casablanca': {'names': ['卡萨布兰卡', 'Casablanca', 'الدار البيضاء'], 'root': 4072985,
        'prefix': '06.141.01.', 'districts': {2801287,2801343,2801372,2801402,2801406,2801410,
        2801415,2801442,2801452,2801453,2801457,2801458,2801460,2801461,2801474,4743250}},
    'rabat': {'names': ['拉巴特', 'Rabat', 'الرباط'], 'root': 2799215,
        'prefix': '04.421.01.', 'districts': {2799203,2799204,2799211,2799212,4743369}},
    'tangier': {'names':['丹吉尔','Tangier','Tanger','طنجة'],'root':2758781,
        'prefix':'01.511.01.','districts':{3544587,3544604,3544606,3544619}},
    'marrakesh': {'names':['马拉喀什','Marrakesh','Marrakech','مراكش'],'root':2799538,
        'prefix':'07.351.01.','districts':{2799527,2799529,2799533,2799534,2799537}},
    'agadir': {'names':['阿加迪尔','Agadir','أكادير'],'root':2529624,'prefix':'09.001.01.','districts':set()},
    'tetouan': {'names':['得土安','Tetouan','Tétouan','تطوان'],'root':2464649,'prefix':'01.571.01.','districts':set()},
    'fes': {'names':['非斯','Fez','Fes','Fès','فاس'],'root':2799557,'prefix':'03.231.01.',
        'districts':set(),'expected_districts':6},
}


def morocco_outline(fetch, directory, city, aliases, bounds, relation_feature,
                     feature_bounds, city_children, coverage, join_rings, include_children=True):
    keys={str(name).strip().casefold() for name in (city,*aliases)}
    match=next(((key,item) for key,item in CITIES.items()
                if keys.intersection(name.casefold() for name in item['names'])),None)
    if not match:return None
    key,identity=match
    path=Path(directory)/f'morocco-{key}-administrative-osm.json'
    cached=None
    def convert(raw):
        return _outline(raw,identity,city,bounds,relation_feature,feature_bounds,
                        city_children,coverage,join_rings,include_children)
    try:
        raw=json.loads(path.read_text(encoding='utf-8'));cached=convert(raw)
        if time.time()-raw.get('retrieved_at',0)<30*86400:return cached
    except (OSError,ValueError,TypeError,KeyError):pass
    identifiers=sorted({identity['root'],*identity['districts']})
    query='[out:json][timeout:16];rel(id:'+','.join(map(str,identifiers))+');out body geom;'
    errors=[];deadline=time.monotonic()+40
    for endpoint in ('https://overpass.kumi.systems/api/interpreter',
                     'https://overpass-api.de/api/interpreter',
                     'https://maps.mail.ru/osm/tools/overpass/api/interpreter'):
        remaining=deadline-time.monotonic()
        if remaining<2:break
        try:
            url=endpoint+'?'+urllib.parse.urlencode({'data':query})
            payload,_=fetch(url,timeout=min(15,remaining),max_bytes=6_000_000)
            raw=json.loads(payload);raw.update(retrieved_at=time.time(),geometry_source_url=url)
            result=convert(raw)
            path.parent.mkdir(parents=True,exist_ok=True)
            temporary=path.with_suffix('.tmp-'+str(time.time_ns()))
            try:
                temporary.write_text(json.dumps(raw,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
                temporary.replace(path)
            finally:temporary.unlink(missing_ok=True)
            return result
        except (OSError,ValueError,TypeError,KeyError) as error:errors.append(str(error)[:180])
    if cached:return {**cached,'refresh_warning':'；'.join(errors),'last_checked_at':time.time()}
    raise ValueError('摩洛哥城市行政区数据暂不可用：'+'；'.join(errors))


def _outline(raw,identity,city,bounds,relation_feature,feature_bounds,
             city_children,coverage,join_rings,include_children):
    if raw.get('remark'):raise ValueError(raw['remark'])
    elements={r['id']:r for r in raw.get('elements',[]) if r.get('type')=='relation'}
    if set(elements)!={identity['root'],*identity['districts']}:
        raise ValueError('城市市界或市辖区未完整返回')
    features={};codes=set()
    for identifier,relation in elements.items():
        tags=relation.get('tags',{});is_outer=identifier==identity['root']
        code=str(tags.get('ref:MA:HCP') or '').rstrip('.')
        expected_level='8' if is_outer else '10'
        if (tags.get('boundary')!='administrative' or tags.get('admin_level')!=expected_level
                or not code.startswith(identity['prefix'].rstrip('.') if is_outer else identity['prefix'])
                or code in codes):raise ValueError('城市行政区标识、代码或行政层级不符')
        codes.add(code);segments={'outer':[],'inner':[]}
        for member in relation.get('members',[]):
            role=member.get('role') or 'outer'
            if member.get('type')!='way' or role not in segments:continue
            points=member.get('geometry',[])
            if len(points)<2 or any(not p or any(not isinstance(p.get(k),(int,float))
                    or not math.isfinite(p[k]) or abs(p[k])>limit
                    for k,limit in (('lon',180),('lat',90))) for p in points):
                raise ValueError('行政区线段缺少完整 WGS84 坐标')
            segments[role].append([[p['lon'],p['lat']] for p in points])
        if not segments['outer'] or any(sum(len(r)-1 for r in join_rings(parts))
                !=sum(len(p)-1 for p in parts) for parts in segments.values()):
            raise ValueError('城市行政区的边界未全部闭合')
        feature=relation_feature(relation)
        if not feature:raise ValueError('行政区缺少有效多边形')
        local=tags.get('name:fr') or tags.get('name:en') or tags.get('name')
        if not local:raise ValueError('市辖区缺少名称')
        name=city if is_outer else re.sub(r"^Arrondissement\s+(?:(?:de|du|des)\s+|d['’])?",'',local,flags=re.I)
        feature['properties'].update(name=name,local_name=local,outline=is_outer,
            administrative=True,hcp_code=code,region_type='commune' if is_outer else 'arrondissement',
            source_url=f'https://www.openstreetmap.org/relation/{identifier}',osm_version=relation.get('version'))
        features[identifier]=feature
    outer=features.pop(identity['root']);box=feature_bounds(outer)
    if bounds and not(box[0]<=bounds[2] and box[2]>=bounds[0] and box[1]<=bounds[3] and box[3]>=bounds[1]):
        raise ValueError('市界与所选城市不相交')
    children=city_children(list(features.values()),outer);ratio=coverage(children,outer)
    if len(children)!=len(identity['districts']) or (identity['districts'] and ratio<.95):
        raise ValueError('市辖区未完整覆盖所选城市')
    credit={'attribution':'© OpenStreetMap contributors · ODbL',
            'source_url':f"https://www.openstreetmap.org/relation/{identity['root']}",
            'license_url':'https://www.openstreetmap.org/copyright'}
    partial=include_children and len(children)<identity.get('expected_districts',len(identity['districts']))
    message=(f'已加载 {city} 的真实市界及 {len(children)} 个市辖区边界与名称。'
             if include_children and children else '城市外轮廓已加载。')
    if partial:message+='当前来源未包含完整市辖区边界，先显示真实市界。'
    return {'status':'ready','schema':6,'name':city,'country_code':'MA','source':'osm',
            'scope':'city','stage':'districts' if include_children and children else 'city','partial':bool(partial),
            'district_count':len(children) if include_children else 0,'coverage':ratio,
            'administrative':True,'region_kind':'市辖区（Arrondissements）','boundary_kind':'arrondissements',
            'coordinate_system':'wgs84','data_year':None,'fetched_at':raw.get('retrieved_at'),
            'source_version':raw.get('osm3s',{}).get('timestamp_osm_base'),
            'geometry_source_url':raw.get('geometry_source_url'),**credit,'sources':[credit],
            'geojson':{'type':'FeatureCollection','coordinate_system':'wgs84',
                       'features':[outer,*(children if include_children else [])]},
            'geometry_source_urls':raw.get('geometry_source_urls'),
            'message':message}
