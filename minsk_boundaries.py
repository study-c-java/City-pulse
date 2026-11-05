"""Identity-scoped Minsk city districts, independent of old global extents."""
import concurrent.futures
import json
import time
from pathlib import Path


CITY_ID = 59195
DISTRICTS = {59199,59202,59208,59209,59246,59249,59250,59252,59257}
CITY_NAMES = {'minsk','мінск','минск','明斯克'}


def minsk_outline(fetch, directory, city, aliases, bounds, relation_feature,
                  feature_bounds, city_children, subdivision_coverage, include_children=True):
    # A Minsk-region/district catalog choice must not resolve to the capital.
    if str(city).strip().casefold() not in CITY_NAMES:return None
    path=Path(directory)/'minsk-administrative-osm.json'
    cached=None
    def convert(raw):
        relations={r['id']:r for r in raw.get('elements',[]) if r.get('type')=='relation'}
        if set(relations)!={CITY_ID,*DISTRICTS}:raise ValueError('明斯克市辖区关系不完整')
        features={}
        for identifier,relation in relations.items():
            level='4' if identifier==CITY_ID else '9'
            if relation.get('tags',{}).get('admin_level')!=level:raise ValueError('明斯克行政区层级已变化')
            feature=relation_feature(relation)
            if not feature:raise ValueError('明斯克行政区几何未闭合')
            feature['properties'].update(osm_id=identifier,geometry_source_url=f'https://api.openstreetmap.org/api/0.6/relation/{identifier}/full.json')
            features[identifier]=feature
        outer=features[CITY_ID]
        box=feature_bounds(outer)
        if not (27<box[0]<27.6<box[2]<28.2 and 53.5<box[1]<53.9<box[3]<54.3):raise ValueError('明斯克市界位置不符')
        outer['properties'].update(outline=True,name='明斯克')
        children=[features[i] for i in sorted(DISTRICTS)]
        if len(city_children(children,outer))!=9:raise ValueError('明斯克市辖区超出所属市界')
        coverage=subdivision_coverage(children,outer)
        if coverage<.9:raise ValueError('明斯克区划未完整覆盖城市')
        credit={'attribution':'© OpenStreetMap contributors · ODbL',
                'source_url':'https://www.openstreetmap.org/relation/59195'}
        return {'status':'ready','name':city,'country_code':'BY','source':'osm',
                **credit,'sources':[credit],'schema':6,'partial':False,
                'scope':'districts' if include_children else 'city',
                'stage':'districts' if include_children else 'city',
                'region_kind':'市辖区','administrative':True,
                'district_count':9 if include_children else 0,'coverage':coverage,
                'fetched_at':raw.get('retrieved_at',0),'boundary_identity_version':1,
                'geojson':{'type':'FeatureCollection','coordinate_system':'wgs84',
                           'features':[outer,*(children if include_children else [])]},
                'coordinate_system':'wgs84',
                'message':'已加载明斯克市界及9个市辖区边界与名称。' if include_children else '明斯克市界已加载。'}
    try:
        raw=json.loads(path.read_text(encoding='utf-8'));cached=convert(raw)
        if time.time()-raw.get('retrieved_at',0)<30*86400:return cached
    except (OSError,ValueError,KeyError,TypeError):pass
    def download(identifier):
        url=f'https://api.openstreetmap.org/api/0.6/relation/{identifier}/full.json'
        payload,_=fetch(url,timeout=25,max_bytes=6_000_000)
        raw=json.loads(payload);elements=raw['elements']
        nodes={e['id']:{'lon':e['lon'],'lat':e['lat']} for e in elements if e['type']=='node'}
        ways={e['id']:e for e in elements if e['type']=='way'}
        relation=next(e for e in elements if e['type']=='relation' and e['id']==identifier)
        for member in relation['members']:
            if member['type']=='way':member['geometry']=[nodes[i] for i in ways[member['ref']]['nodes']]
        return relation
    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            elements=list(pool.map(download,[CITY_ID,*sorted(DISTRICTS)]))
        raw={'elements':elements,'retrieved_at':time.time()}
        result=convert(raw)
        temporary=path.with_suffix('.tmp-'+str(time.time_ns()))
        try:
            temporary.write_text(json.dumps(raw,ensure_ascii=False),encoding='utf-8');temporary.replace(path)
        finally:temporary.unlink(missing_ok=True)
        return result
    except (OSError,ValueError,KeyError,TypeError,StopIteration) as error:
        if cached:return {**cached,'refresh_warning':str(error),'last_checked_at':time.time()}
        raise ValueError('明斯克市辖区暂不可用：'+str(error)) from error
