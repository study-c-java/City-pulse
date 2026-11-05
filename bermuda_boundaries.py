"""Bermuda's City of Hamilton, distinct from Hamilton Parish."""
import json
import time
from pathlib import Path


def describe_network(network):
    if network.get('region',{}).get('country_code')!='BM':return network
    network['source']={**network.get('source',{}),'fit_complete_urban_network':True,
                       'coverage_warning':'覆盖百慕大交通网络，具体线路及班次以所选来源为准；Hamilton 为交通枢纽及市界参考。默认显示完整网络，保留校车、方向和支线。'}
    return network


def hamilton_outline(fetch,directory,city,relation_feature,feature_bounds,join_rings):
    if str(city).strip().casefold() not in {'hamilton','city of hamilton','hamilton1','哈密尔顿','漢密爾頓'}:return None
    path=Path(directory)/'hamilton-city-osm.json'
    url='https://api.openstreetmap.org/api/0.6/relation/2833628/full.json'
    def convert(raw):
        elements=raw['elements']
        nodes={e['id']:{'lon':e['lon'],'lat':e['lat']} for e in elements if e['type']=='node'}
        ways={e['id']:e for e in elements if e['type']=='way'}
        relation=next(e for e in elements if e['type']=='relation' and e['id']==2833628)
        tags=relation.get('tags',{})
        if (tags.get('name')!='City of Hamilton' or tags.get('wikidata')!='Q30985'
                or tags.get('admin_level')!='6' or tags.get('border_type')!='municipality'):
            raise ValueError('Hamilton 市界身份已变化')
        relation={**relation,'members':[dict(m) for m in relation['members']]}
        for member in relation['members']:
            if member['type']=='way':member['geometry']=[nodes[i] for i in ways[member['ref']]['nodes']]
        feature=relation_feature(relation)
        if not feature:raise ValueError('Hamilton 市界几何不完整')
        west,south,east,north=feature_bounds(feature)
        if not (-64.81<west<east<-64.76 and 32.28<south<north<32.31):raise ValueError('Hamilton 市界不在百慕大市区')
        feature['properties'].update(name='Hamilton',local_name='City of Hamilton',outline=True)
        context=[]
        coast_path=Path(directory)/'bermuda-coast-osm.json'
        if coast_path.exists():
            coast=json.loads(coast_path.read_text(encoding='utf-8'))
            rings=join_rings([way['geometry'] for way in coast['ways']])
            for index,ring in enumerate(rings):
                if not all(-65<lon<-64.5 and 32.2<lat<32.5 for lon,lat in ring):continue
                context.append({'type':'Feature','id':f'bermuda-land-{index}',
                                'properties':{'background_land':True,'name':''},
                                'geometry':{'type':'Polygon','coordinates':[ring]}})
        geojson={'type':'FeatureCollection','features':[*context,feature],'coordinate_system':'wgs84'}
        if context:
            boxes=[feature_bounds(f) for f in context]
            geojson.update(city_display_bounds=[min(b[0] for b in boxes),min(b[1] for b in boxes),max(b[2] for b in boxes),max(b[3] for b in boxes)],allow_full_background=True)
        return {'status':'ready','name':city,'country_code':'BM','source':'osm',
                'scope':'city','stage':'city','schema':6,'partial':False,'district_count':0,
                'administrative':True,'coordinate_system':'wgs84',
                'attribution':'© OpenStreetMap contributors · ODbL',
                'source_url':'https://www.openstreetmap.org/relation/2833628',
                'geometry_source_url':url,'fetched_at':raw['retrieved_at'],
                'geojson':geojson,
                'scope_note':'浅蓝色为海面、米色为岛屿陆地，黑线为 Hamilton 市界；海岸线来自 OSM。' if context else '',
                'message':'已加载百慕大 City of Hamilton 的真实市界；当前显示城市外轮廓。'}
    cached=None
    try:
        raw=json.loads(path.read_text(encoding='utf-8'));cached=convert(raw)
        if time.time()-raw.get('retrieved_at',0)<30*86400:return cached
    except (OSError,ValueError,KeyError,TypeError,StopIteration):pass
    try:
        payload,_=fetch(url,timeout=25,max_bytes=2_000_000)
        raw=json.loads(payload);raw['retrieved_at']=time.time();result=convert(raw)
        temp=path.with_suffix('.tmp-'+str(time.time_ns()))
        try:
            temp.write_text(json.dumps(raw,ensure_ascii=False),encoding='utf-8');temp.replace(path)
        finally:temp.unlink(missing_ok=True)
        return result
    except (OSError,ValueError,KeyError,TypeError,StopIteration) as error:
        if cached:return {**cached,'refresh_warning':str(error)}
        raise ValueError('Hamilton 市界暂不可用：'+str(error)) from error
