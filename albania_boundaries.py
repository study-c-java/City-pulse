"""Post-reform Albanian municipalities and identity-pinned Vlorë units."""
import json
import math
import time
import urllib.parse
from pathlib import Path

from city_map_policy import city_key
from city_subdivisions import normalized_feature

ASIG_LAYER = 'https://basemap.asig.gov.al/server/rest/services/Hosted/Kufijt%C3%AB_e_Nj%C3%ABsive_Administrative/FeatureServer/24'
ASIG_URL = ASIG_LAYER+'/query?'+urllib.parse.urlencode({
    'where':'1=1','outFields':'*','outSR':4326,'returnGeometry':'true','f':'geojson','resultRecordCount':100})
VLORA_UNITS = {
    1255522:('12307','Qendër Vlorë'),1255525:('12310','Shushicë'),
    1255534:('12312','Vlorë'),1255538:('12306','Orikum'),1255549:('12305','Novoselë'),
}


def _cached(fetch,directory,filename,url,max_bytes=16_000_000):
    path=Path(directory)/filename;cached=None
    try:
        cached=json.loads(path.read_text(encoding='utf-8'))
        if cached.get('url')==url and time.time()-cached.get('retrieved_at',0)<30*86400:
            return cached
    except (OSError,ValueError):pass
    try:
        payload,_=fetch(url,timeout=25,max_bytes=max_bytes)
        data=json.loads(payload)
        if data.get('error') or data.get('remark') or data.get('exceededTransferLimit'):
            raise ValueError('阿尔巴尼亚行政边界未完整返回')
        result={'url':url,'geometry_source_url':url,'data':data,'retrieved_at':time.time()}
        path.parent.mkdir(parents=True,exist_ok=True);temporary=path.with_suffix('.tmp-'+str(time.time_ns()))
        try:
            temporary.write_text(json.dumps(result,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
            temporary.replace(path)
        finally:temporary.unlink(missing_ok=True)
        return result
    except (OSError,ValueError):
        if cached and cached.get('url')==url:return cached
        raise


def asig_city_outer(fetch,directory,city,aliases,bounds,simplify,feature_bounds):
    bundle=_cached(fetch,directory,'asig-municipalities.json',ASIG_URL)
    data=bundle['data'];rows=data.get('features',[])
    if data.get('type')!='FeatureCollection' or len(rows)!=61:
        raise ValueError('ASIG 自治市目录不完整')
    names={city_key(name) for name in (city,*aliases)}
    matches=[]
    for raw in rows:
        props={key.casefold():value for key,value in raw.get('properties',{}).items()}
        if props.get('shteti')!='ALB' or props.get('nivelinaci')!='Rendi3':
            raise ValueError('ASIG 国家或行政层级不符')
        if city_key(props.get('emërtimi_','')) not in names:continue
        identity=str(props.get('inspireid',''))
        if not identity.startswith('ASIG_ADM3_'):raise ValueError('ASIG 自治市标识不符')
        feature=normalized_feature(raw,city,identity,simplify);box=feature_bounds(feature)
        if bounds and not(box[0]<=bounds[2] and box[2]>=bounds[0] and box[1]<=bounds[3] and box[3]>=bounds[1]):continue
        feature['properties'].update(outline=True,administrative=True,local_name=props['emërtimi_'],
                                     municipality_id=identity,boundary_level='Rendi3',data_year='2019')
        matches.append(feature)
    if len(matches)!=1:return None,None
    credit={'attribution':'ASIG · 阿尔巴尼亚自治市边界（2019）',
            'source_url':ASIG_LAYER,'download_url':ASIG_URL,'geometry_source_url':ASIG_URL,
            'extent_year':'2019','data_year':'2019','fetched_at':bundle['retrieved_at'],
            'boundary_level':'Rendi3','extent_level':'Rendi3'}
    return matches[0],credit


def vlore_outline(fetch,directory,city,aliases,bounds,simplify,feature_bounds,relation_feature,
                  join_rings,coverage,include_children=True):
    if not {city_key(name) for name in (city,*aliases)}.intersection({'vlore','vlora','发罗拉','伏罗拉'}):return None
    outer,credit=asig_city_outer(fetch,directory,city,aliases,bounds,simplify,feature_bounds)
    if not outer:raise ValueError('ASIG 未取得发罗拉自治市边界')
    if not include_children:
        return {'status':'ready','schema':6,'source':'asig','name':city,'country_code':'AL',
                'scope':'city','stage':'city','partial':False,'district_count':0,**credit,'sources':[credit],
                'geojson':{'type':'FeatureCollection','coordinate_system':'WGS84','features':[outer]},
                'message':'已加载发罗拉自治市真实外轮廓。'}
    query='[out:json][timeout:20][maxsize:67108864];rel(id:'+','.join(map(str,sorted(VLORA_UNITS)))+');out body geom;'
    errors=[];children=None;bundle=None
    for endpoint in ('https://maps.mail.ru/osm/tools/overpass/api/interpreter','https://overpass.kumi.systems/api/interpreter'):
        url=endpoint+'?'+urllib.parse.urlencode({'data':query})
        try:
            bundle=_cached(fetch,directory,'vlore-administrative-units-osm.json',url,12_000_000)
            elements={r['id']:r for r in bundle['data'].get('elements',[]) if r.get('type')=='relation'}
            if set(elements)!=set(VLORA_UNITS):raise ValueError('发罗拉五个行政单位未完整返回')
            children=[]
            for identifier,(code,name) in VLORA_UNITS.items():
                raw=elements[identifier];tags=raw.get('tags',{})
                if (tags.get('boundary')!='administrative' or tags.get('admin_level')!='8'
                        or tags.get('COM_ID')!=code or city_key(tags.get('name',''))!=city_key(name)
                        or tags.get('addr:district')!='BASHKIA VLORË'):
                    raise ValueError('发罗拉行政单位代码、层级或所属自治市不符')
                segments={'outer':[],'inner':[]}
                for member in raw.get('members',[]):
                    role=member.get('role') or 'outer'
                    if member.get('type')!='way' or role not in segments:continue
                    points=member.get('geometry',[])
                    if len(points)<2 or any(not p or any(not isinstance(p.get(k),(int,float))
                            or not math.isfinite(p[k]) or abs(p[k])>limit
                            for k,limit in (('lon',180),('lat',90))) for p in points):
                        raise ValueError('行政单位边界缺少完整线段')
                    segments[role].append([[p['lon'],p['lat']] for p in points])
                if not segments['outer'] or any(sum(len(r)-1 for r in join_rings(parts))!=sum(len(p)-1 for p in parts)
                                                for parts in segments.values()):
                    raise ValueError('行政单位边界未全部闭合')
                feature=relation_feature(raw)
                if not feature or coverage([outer],feature)<.9:raise ValueError('行政单位不属于所选自治市范围')
                feature['properties'].update(name=name,local_name=tags['name'],outline=False,administrative=True,
                    municipality_id=outer['id'],region_code=code,region_type='njësia administrative',
                    source_url='https://www.openstreetmap.org/relation/'+str(identifier))
                children.append(feature)
            if coverage(children,outer)<.95:raise ValueError('行政单位未完整覆盖自治市范围')
            break
        except (OSError,ValueError,TypeError,KeyError) as error:errors.append(str(error));children=None
    if children is None:raise ValueError('发罗拉内部行政区暂不可用：'+'；'.join(errors))
    osm_credit={'attribution':'© OpenStreetMap contributors · ODbL',
                'source_url':'https://www.openstreetmap.org/copyright'}
    # The official municipality identifies membership. Draw all five units
    # from one OSM snapshot so independently surveyed exterior borders are
    # not drawn over each other. Their real outer edges form the city outline.
    return {'status':'ready','schema':6,'source':'albania-osm','name':city,'country_code':'AL',
            'scope':'districts','stage':'districts','partial':False,'district_count':5,
            'region_kind':'下属行政单位（Njësitë Administrative）','boundary_kind':'administrative_units',
            'administrative':True,'coordinate_system':'WGS84','data_year':None,
            'fetched_at':bundle['retrieved_at'],'source_version':bundle['data'].get('osm3s',{}).get('timestamp_osm_base'),
            'geometry_source_url':bundle.get('geometry_source_url',bundle['url']),'sources':[osm_credit,credit],**osm_credit,
            'reference_boundary':{'municipality_id':outer['id'],'source_url':ASIG_LAYER,'year':'2019'},
            'geojson':{'type':'FeatureCollection','coordinate_system':'WGS84','features':children},
            'message':'已加载发罗拉自治市 5 个下属行政单位的真实边界及名称。'}
