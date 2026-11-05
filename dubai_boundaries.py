"""Dubai Municipality community polygons from their credited public mirror."""
import hashlib
import json
import time
import urllib.parse
from pathlib import Path

from city_map_policy import city_key
from city_subdivisions import normalized_feature

LAYER = 'https://services8.arcgis.com/QQGMu3AgoCvivmaQ/arcgis/rest/services/Community_Divisions_in_Dubai_Municipality_DEMO/FeatureServer/0'
ITEM = 'https://www.arcgis.com/home/item.html?id=ffe6c167f9174a49a98c3550f9e070e9'
PUBLISHER = 'https://www.dubaipulse.gov.ae/data/dm-location/dm_community-open'
QUERY = LAYER+'/query?'+urllib.parse.urlencode({
    'where':'1=1','outFields':'COMM_NUM,CNAME_E,CNAME_A','returnGeometry':'true',
    'outSR':4326,'f':'geojson','resultRecordCount':2000,
})
EXPECTED_COUNT = 222
CORE_CODES = {112,216,324,346,591}  # Al Ras, Rashidiya, Kifaf, Business Bay, Jabal Ali.
METRO_AREA = [54.85,24.75,55.65,25.45]


def _features(data):
    if data.get('error') or data.get('exceededTransferLimit'):
        raise ValueError('迪拜社区边界查询失败或被截断')
    rows=data.get('features',[])
    if len(rows)!=EXPECTED_COUNT:raise ValueError('迪拜社区边界数量变化或未完整返回，需要核对数据源')
    result=[];codes=set()
    for raw in rows:
        props=raw.get('properties') or {}
        code=props.get('COMM_NUM')
        if not isinstance(code,int) or not 100<=code<1000 or code in codes:
            raise ValueError('迪拜社区代码无效或重复')
        english=props.get('CNAME_E');arabic=props.get('CNAME_A')
        if not english or not arabic:raise ValueError('迪拜社区缺少中英文之外的原始名称字段')
        # The source is already WGS84. Keep shared edges and coastal polygons
        # exactly as supplied, without moving boundaries to match station dots.
        feature=normalized_feature(raw,english.title(),f'dubai-community-{code}',lambda ring:ring)
        feature['properties'].update(local_name=arabic,name_en=english,community_code=code)
        codes.add(code);result.append(feature)
    if not CORE_CODES<=codes:raise ValueError('迪拜中心城区缺失，不能用外围社区代替城市底图')
    return result


def dubai_outline(fetch,directory,city,aliases,bounds=None,include_children=True):
    if not {city_key(name) for name in (city,*aliases)}.intersection(city_key(name) for name in ('迪拜','Dubai','Dubayy','دبي')):
        return None
    path=Path(directory)/('dubai-communities-'+hashlib.sha256(QUERY.encode()).hexdigest()[:24]+'.json')
    cached=None
    try:
        cached=json.loads(path.read_text(encoding='utf-8'))
        if cached.get('url')!=QUERY:cached=None
        elif time.time()-cached.get('retrieved_at',0)<30*86400:
            _features(cached['data'])
    except (OSError,ValueError,KeyError,TypeError):cached=None
    if not cached or time.time()-cached.get('retrieved_at',0)>=30*86400:
        try:
            payload,_=fetch(QUERY,timeout=25,max_bytes=8_000_000)
            data=json.loads(payload);_features(data)
            value={'url':QUERY,'retrieved_at':time.time(),'data':data}
            path.parent.mkdir(parents=True,exist_ok=True)
            temporary=path.with_suffix('.tmp-'+str(time.time_ns()))
            temporary.write_text(json.dumps(value,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
            temporary.replace(path);cached=value
        except (OSError,ValueError,KeyError,TypeError):
            if not cached:raise
    features=_features(cached['data'])
    if not include_children:
        # A city-only policy is not used for Dubai's detailed city selection.
        # Do not manufacture a municipal perimeter from the community bbox.
        return None
    return {'status':'ready','schema':5,'country_code':'AE','name':'迪拜','scope':'districts',
        'stage':'districts','partial':False,'source':'dubai_communities','district_count':len(features),
        'region_kind':'社区行政区（Communities）','fetched_at':cached['retrieved_at'],
        'geojson':{'type':'FeatureCollection','features':features,'preserve_city_map':True,
                   'city_display_bounds':METRO_AREA,'allow_full_background':True},
        'message':f'已加载迪拜 {len(features)} 个社区边界，包含地铁沿线的中心城区。',
        'scope_note':'默认聚焦迪拜沿海都市区；外围社区保留真实坐标，缩小地图可查看。边界来自市政府开放数据的公开镜像，源未注明区划年份。',
        'attribution':'Dubai Municipality · Community Divisions · Esri 公开镜像',
        'source_url':ITEM,
        'sources':[{'attribution':'Dubai Municipality · Community Divisions · Esri 公开镜像','source_url':ITEM},
                   {'attribution':'Dubai Municipality · dm_community-open 原始数据','source_url':PUBLISHER}]}
