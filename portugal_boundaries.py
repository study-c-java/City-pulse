"""Portugal CAOP 2025 municipality and freguesia boundaries, in WGS84."""
import concurrent.futures
import hashlib
import json
import math
import time
import urllib.parse
from pathlib import Path

from city_map_policy import city_key
from city_subdivisions import normalized_feature

BASE = 'https://services.arcgis.com/CCZiGSEQbAxxFVh3/arcgis/rest/services/'
MUNICIPALITIES = BASE + 'CamadaCAOP2025Concelhos/FeatureServer/0'
PARISHES = BASE + 'CamadaCAOP2025Freguesias/FeatureServer/8'
SOURCE = 'https://www.arcgis.com/home/item.html?id=f02058101f0d4a1987ff15674b90b757'
DISTRICT_SOURCE = 'https://www.arcgis.com/home/item.html?id=cc53165a600449278a17ee2761c27c1f'
CATALOG_PARAMS = {'where':'1=1','outFields':'DICO,Municipio,Distrito_Ilha',
                  'returnGeometry':'false','f':'json','resultRecordCount':2000}


def _query_url(layer, params):
    return layer + '/query?' + urllib.parse.urlencode(params)


def _read(fetch, directory, url):
    path = Path(directory) / ('caop-source-' + hashlib.sha256(url.encode()).hexdigest()[:24] + '.json')
    cached = None
    try:
        cached = json.loads(path.read_text(encoding='utf-8'))
        if cached.get('url') == url and time.time()-cached.get('retrieved_at',0) < 30*86400:
            return cached
    except (OSError, ValueError):pass
    try:
        payload,_ = fetch(url, timeout=25, max_bytes=16_000_000)
        data = json.loads(payload)
        if data.get('error') or data.get('exceededTransferLimit'):
            raise ValueError('CAOP 查询失败或行政区未完整返回')
        result = {'url':url,'retrieved_at':time.time(),'data':data}
        path.parent.mkdir(parents=True,exist_ok=True)
        temporary=path.with_suffix('.tmp-'+str(time.time_ns()))
        try:
            temporary.write_text(json.dumps(result,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
            temporary.replace(path)
        finally:temporary.unlink(missing_ok=True)
        return result
    except (OSError, ValueError):
        if cached and cached.get('url')==url:return cached
        raise


def _feature(raw, name, identity, simplify):
    geometry=raw.get('geometry') or {}
    if geometry.get('type') not in ('Polygon','MultiPolygon'):
        raise ValueError('CAOP 行政区没有真实多边形')
    polygons=[geometry['coordinates']] if geometry['type']=='Polygon' else geometry['coordinates']
    if not polygons:raise ValueError('CAOP 行政区为空')
    for polygon in polygons:
        if not polygon:raise ValueError('CAOP 行政区缺少外环')
        for ring in polygon:
            if len(ring)<4 or ring[0][:2]!=ring[-1][:2] or any(
                    len(p)<2 or not all(isinstance(v,(int,float)) and math.isfinite(v) for v in p[:2])
                    or abs(p[0])>180 or abs(p[1])>90 for p in ring):
                raise ValueError('CAOP 边界未闭合或不是 WGS84 坐标')
    return normalized_feature(raw,name,identity,simplify)


def portugal_outline(fetch,directory,city,aliases,bounds,simplify,feature_bounds,
                     city_children,coverage,include_children=True):
    catalog=_read(fetch,directory,_query_url(MUNICIPALITIES,CATALOG_PARAMS))['data']
    if catalog.get('exceededTransferLimit') or len(catalog.get('features',[]))<100:
        raise ValueError('CAOP 城市目录不完整')
    names={city_key(name) for name in (city,*aliases)}
    choices=[f['attributes'] for f in catalog['features']
             if city_key(f.get('attributes',{}).get('Municipio','')) in names]
    if len(choices)!=1:return None
    identity=choices[0];code=str(identity['DICO']);local=identity['Municipio']
    if not(code.isdigit() and len(code)==4):raise ValueError('CAOP 城市代码无效')
    params={'where':"DICO = '"+code+"'",'outFields':'*','outSR':4326,'f':'geojson','resultRecordCount':2000}
    outer_url=_query_url(MUNICIPALITIES,params)
    child_url=_query_url(PARISHES,params)
    count_url=_query_url(PARISHES,{'where':params['where'],'returnCountOnly':'true','f':'json'})
    urls=[outer_url,*([child_url,count_url] if include_children else [])]
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        bundles=list(pool.map(lambda url:_read(fetch,directory,url),urls))
    rows=bundles[0]['data'].get('features',[])
    if len(rows)!=1 or str(rows[0].get('properties',{}).get('DICO'))!=code:
        raise ValueError('CAOP 市界身份不符')
    outer=_feature(rows[0],city,'caop-2025-municipality-'+code,simplify)
    outer['properties'].update(outline=True,local_name=local,municipality_code=code,
                               administrative=True,region_type='municipio',data_year='2025')
    box=feature_bounds(outer)
    if bounds and not(box[0]<=bounds[2] and box[2]>=bounds[0] and box[1]<=bounds[3] and box[3]>=bounds[1]):
        raise ValueError('CAOP 市界与所选城市范围不相交')
    children=[];ratio=None
    if include_children:
        rows=bundles[1]['data'].get('features',[]);expected=bundles[2]['data'].get('count')
        if not isinstance(expected,int) or expected<1 or len(rows)!=expected:
            raise ValueError('CAOP 下级行政区未完整返回')
        seen=set()
        for raw in rows:
            properties=raw.get('properties',{});identifier=str(properties.get('DICOFRE',''))
            name=str(properties.get('Freguesia','')).strip()
            if (str(properties.get('DICO'))!=code or not identifier.startswith(code)
                    or not identifier.isdigit() or len(identifier)!=6 or identifier in seen or not name):
                raise ValueError('CAOP 下级行政区代码、所属城市或名称不符')
            seen.add(identifier)
            feature=_feature(raw,name,'caop-2025-freguesia-'+identifier,simplify)
            feature['properties'].update(outline=False,municipality_code=code,region_code=identifier,
                                         administrative=True,region_type='freguesia',data_year='2025')
            children.append(feature)
        # Porto's official municipality lists seven freguesias. Match their
        # administrative identifiers as well as the returned count.
        if code=='1312' and seen!={'131202','131203','131210','131211','131216','131217','131218'}:
            raise ValueError('波尔图 CAOP 下级行政区与市政府公布范围不符')
        selected=city_children(children,outer);ratio=coverage(children,outer)
        if len(selected)!=len(children) or ratio<.95:
            raise ValueError('CAOP 内部行政区未完整覆盖市界')
    credit={'attribution':'Direção-Geral do Território · CAOP 2025 · Esri Portugal 公共镜像 · CC BY 4.0',
            'source_url':SOURCE,'license_url':'https://creativecommons.org/licenses/by/4.0/'}
    return {'status':'ready','schema':6,'source':'caop','name':city,'country_code':'PT',
            'scope':'districts' if children else 'city','stage':'districts' if children else 'city',
            'partial':False,'district_count':len(children),'coverage':ratio,
            'region_kind':'市内行政区（Freguesias）','boundary_kind':'freguesias',
            'administrative':True,'coordinate_system':'WGS84','data_year':'2025',
            'source_version':'CAOP2025','fetched_at':min(b['retrieved_at'] for b in bundles),
            'geometry_source_url':outer_url,'geometry_source_urls':urls,
            'district_source_url':DISTRICT_SOURCE,'sources':[credit],**credit,
            'geojson':{'type':'FeatureCollection','coordinate_system':'WGS84','features':[outer,*children]},
            'message':f'已加载真实城市轮廓及 {len(children)} 个市内行政区边界与名称（CAOP 2025）。'
                       if children else '已加载真实城市外轮廓（CAOP 2025）。'}
