"""The City of Skopje's published city and ten municipality polygons."""
import json
import time
import urllib.parse
from pathlib import Path

BASE='https://gisportal.skopje.gov.mk/arcgis/rest/services/solarp/adminunits/MapServer'
CODES={'0094','0108','0027','0035','0043','0051','0116','0060','0078','0086'}


def skopje_outline(fetch,directory,city,feature_bounds,city_children,coverage,include_children=True):
    if str(city).strip().casefold() not in {'skopje','skopie','city of skopje','скопје','斯科普里'}:return None
    directory=Path(directory)
    def convert(raw,stamp):
        children=raw[2].get('features',[]);outers=raw[3].get('features',[])
        if len(children)!=10 or len(outers)!=1:raise ValueError('斯科普里官方图层数量不符')
        if {f.get('properties',{}).get('municipality_code') for f in children}!=CODES:raise ValueError('斯科普里自治市标识已变化')
        features=[]
        for feature in children:
            props=feature['properties'];name=props.get('ntes_l4_name_mk')
            if not name or feature['geometry']['type'] not in ('Polygon','MultiPolygon'):raise ValueError('自治市名称或边界缺失')
            features.append({'type':'Feature','id':'skopje-municipality-'+props['municipality_code'],
                             'properties':{'name':name,'local_name':name,'name_en':props.get('ntes_l4_name_en'),
                                           'municipality_code':props['municipality_code'],'admin_level':'municipality'},
                             'geometry':feature['geometry']})
        # The merged city layer inherits a municipality's attribute row. Its
        # geometry is the city; don't label the whole city as that municipality.
        outer={'type':'Feature','id':'skopje-city-official','properties':{'name':'Skopje','local_name':'Град Скопје','outline':True},'geometry':outers[0]['geometry']}
        box=feature_bounds(outer)
        if not (21<box[0]<21.43<box[2]<21.8 and 41.7<box[1]<42<box[3]<42.3):raise ValueError('官方几何位置或坐标系不符')
        if len(city_children(features,outer))!=10 or coverage(features,outer)<.95:raise ValueError('自治市未覆盖完整市界')
        return {'status':'ready','schema':6,'source':'skopje_official','name':city,'country_code':'MK',
                'scope':'districts' if include_children else 'city','stage':'districts' if include_children else 'city',
                'partial':False,'district_count':10 if include_children else 0,'administrative':True,
                'region_kind':'自治市（општини）','coordinate_system':'wgs84','fetched_at':stamp,
                'attribution':'City of Skopje · 官方 GIS · 自治市及市界',
                'source_url':BASE,'geometry_source_url':BASE+'/2','outer_geometry_source_url':BASE+'/3',
                'scope_note':'斯科普里市所辖10个自治市；官方边界服务未注明区划年份。',
                'geojson':{'type':'FeatureCollection','coordinate_system':'wgs84','features':[outer,*(features if include_children else [])]},
                'message':'已加载斯科普里市及10个自治市的真实边界与名称。' if include_children else '斯科普里市界已加载。'}
    raw={};cached=None
    try:
        paths={i:directory/f'skopje-official-layer-{i}.json' for i in (2,3)}
        raw={i:json.loads(p.read_text(encoding='utf-8')) for i,p in paths.items()}
        stamp=min(p.stat().st_mtime for p in paths.values());cached=convert(raw,stamp)
        if time.time()-stamp<30*86400:return cached
    except (OSError,ValueError,KeyError,TypeError):pass
    try:
        raw={}
        for i in (2,3):
            url=f'{BASE}/{i}/query?'+urllib.parse.urlencode({'where':'1=1','outFields':'*','outSR':'4326','f':'geojson','returnGeometry':'true'})
            payload,_=fetch(url,timeout=25,max_bytes=15_000_000);raw[i]=json.loads(payload)
        result=convert(raw,time.time())
        for i,n in raw.items():
            path=directory/f'skopje-official-layer-{i}.json';temp=path.with_suffix('.tmp-'+str(time.time_ns()))
            try:temp.write_text(json.dumps(n,ensure_ascii=False),encoding='utf-8');temp.replace(path)
            finally:temp.unlink(missing_ok=True)
        return result
    except (OSError,ValueError,KeyError,TypeError) as error:
        if cached:return {**cached,'refresh_warning':str(error),'last_checked_at':time.time()}
        raise ValueError('斯科普里官方区划暂不可用：'+str(error)) from error
