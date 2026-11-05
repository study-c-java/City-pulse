"""DataV administrative geometry, normalized to WGS84 for the transit maps."""
import json
import math
import re
import time
from pathlib import Path


SOURCE = 'https://geo.datav.aliyun.com/areas_v3/bound/'
SOURCE_PAGE = 'https://help.aliyun.com/zh/datav/datav-6-0/user-guide/datav-geoatlas-widget/'
# These are source identifiers, not hand-drawn geography. Other city codes are
# resolved from the provider's province/city hierarchy below.
CITY_CODES = {'北京':110000,'天津':120000,'上海':310000,'重庆':500000,
              '广州':440100,'深圳':440300,'成都':510100,'杭州':330100,
              '南京':320100,'苏州':320500,'武汉':420100,'西安':610100,
              '郑州':410100,'青岛':370200,'香港':810000,'澳门':820000}


def gcj_offset(lon, lat):
    """Standard GCJ-02 displacement used by DataV's coordinate conversion tools."""
    if not (72.004 <= lon <= 137.8347 and .8293 <= lat <= 55.8271):return 0, 0
    x, y = lon-105, lat-35
    dl = 300+x+2*y+.1*x*x+.1*x*y+.1*math.sqrt(abs(x))
    dp = -100+2*x+3*y+.2*y*y+.1*x*y+.2*math.sqrt(abs(x))
    common = (20*math.sin(6*x*math.pi)+20*math.sin(2*x*math.pi))*2/3
    dl += common+(20*math.sin(x*math.pi)+40*math.sin(x/3*math.pi))*2/3
    dl += (150*math.sin(x/12*math.pi)+300*math.sin(x/30*math.pi))*2/3
    dp += common+(20*math.sin(y*math.pi)+40*math.sin(y/3*math.pi))*2/3
    dp += (160*math.sin(y/12*math.pi)+320*math.sin(y*math.pi/30))*2/3
    rad = math.radians(lat)
    magic = 1-.006693421622965943*math.sin(rad)**2
    root = math.sqrt(magic)
    return dl*180/(6378245/root*math.cos(rad)*math.pi), dp*180/(6378245*(1-.006693421622965943)/(magic*root)*math.pi)


def to_wgs84(point):
    lon, lat = map(float, point[:2])
    x, y = lon, lat
    for _ in range(3):
        dx, dy = gcj_offset(x,y)
        x, y = lon-dx, lat-dy
    return [round(x,7),round(y,7)]


def name_key(value):
    return re.sub(r'(?:特别行政区|市|地区)$','',str(value).strip()).casefold()


def raw_boundary(fetch, directory, code, full=False):
    suffix = '_full' if full else ''
    path = Path(directory)/f'china-source-{code}{suffix}.json'
    cached = None
    if path.exists():
        try:cached=json.loads(path.read_text(encoding='utf-8'))
        except (OSError,ValueError):pass
    if cached and cached.get('features') and time.time()-path.stat().st_mtime<30*86400:return cached
    try:
        payload,_=fetch(f'{SOURCE}{code}{suffix}.json',timeout=20,max_bytes=12_000_000)
        data=json.loads(payload)
        if data.get('type')!='FeatureCollection' or not data.get('features'):raise ValueError('行政区数据源未返回面边界')
        path.parent.mkdir(parents=True,exist_ok=True)
        temporary=path.with_suffix('.tmp');temporary.write_text(json.dumps(data,ensure_ascii=False),encoding='utf-8');temporary.replace(path)
        return data
    except (OSError,ValueError):
        if cached and cached.get('features'):return cached
        raise


def normalized_feature(feature, outline=False):
    geometry=feature.get('geometry') or {}
    if geometry.get('type') not in ('Polygon','MultiPolygon'):raise ValueError('行政区数据含无效面边界')
    polygons=[geometry['coordinates']] if geometry['type']=='Polygon' else geometry['coordinates']
    converted=[]
    for polygon in polygons:
        rings=[]
        for ring in polygon:
            if len(ring)<4:raise ValueError('行政区边界环缺失')
            for point in ring:
                if len(point)<2 or not all(isinstance(value,(int,float)) and math.isfinite(value) for value in point[:2]) or abs(point[0])>180 or abs(point[1])>90:raise ValueError('行政区数据含无效经纬度')
            points=[to_wgs84(point) for point in ring]
            if points[0]!=points[-1]:raise ValueError('行政区边界环未闭合')
            rings.append(points)
        converted.append(rings)
    props=feature.get('properties') or {}
    return {'type':'Feature','id':f"datav-{props.get('adcode')}",'properties':{
        'name':props.get('name',''),'local_name':props.get('name',''),'adcode':props.get('adcode'),
        'level':props.get('level'),'outline':outline},'geometry':{'type':geometry['type'],
        'coordinates':converted[0] if geometry['type']=='Polygon' else converted}}


def resolve_code(fetch,directory,city,aliases,bounds,feature_bounds):
    keys={name_key(name) for name in [city,*aliases]}
    for name,code in CITY_CODES.items():
        if name_key(name) in keys:return code
    national=raw_boundary(fetch,directory,100000,True)
    provinces=national['features']
    for province in provinces:
        if name_key(province['properties'].get('name')) in keys:return int(province['properties']['adcode'])
    # Narrow the hierarchy lookup using catalog bounds, but only accept an exact
    # city name/alias match. Never select an arbitrary neighbouring municipality.
    relevant=[]
    for province in provinces:
        props=province.get('properties') or {}
        box=feature_bounds(province)
        if bounds and not (box[0]<=bounds[2] and box[2]>=bounds[0] and box[1]<=bounds[3] and box[3]>=bounds[1]):continue
        relevant.append(province)
    if not relevant or len(relevant)>4:raise ValueError('未能确定该城市的省级行政区，请使用城市中文名称')
    for province in relevant:
        data=raw_boundary(fetch,directory,int(province['properties']['adcode']),True)
        for feature in data['features']:
            props=feature.get('properties') or {}
            if name_key(props.get('name')) in keys:return int(props['adcode'])
    raise ValueError('中国行政区目录未匹配所选城市')


def china_outline(fetch,directory,city,aliases,bounds,feature_bounds,include_children=True):
    code=resolve_code(fetch,directory,city,aliases,bounds,feature_bounds)
    outer_data=raw_boundary(fetch,directory,code)
    parent=next((feature for feature in outer_data['features'] if int(feature.get('properties',{}).get('adcode',0))==code),None)
    if not parent:raise ValueError('未找到所选城市的行政外边界')
    credit={'attribution':'阿里云 DataV.GeoAtlas · 高德行政区数据','source_url':SOURCE_PAGE}
    if not include_children:
        return {'status':'ready','name':city,'country_code':'CN','scope':'city','source':'datav',
                'schema':5,'stage':'city','district_count':0,'partial':False,'fetched_at':time.time(),
                'coordinate_system':'WGS84','source_coordinate_system':'GCJ-02','sources':[credit],**credit,
                'geojson':{'type':'FeatureCollection','coordinate_system':'WGS84','features':[normalized_feature(parent,True)]},
                'message':'城市外轮廓已加载。'}
    data=raw_boundary(fetch,directory,code,True)
    children=[]
    for feature in data['features']:
        props=feature.get('properties') or {}
        if props.get('parent',{}).get('adcode')!=code or props.get('level') not in ('district','city') or not props.get('name'):continue
        children.append(normalized_feature(feature))
    if not children:raise ValueError('所选行政区暂未提供下级区县边界')
    expected=parent.get('properties',{}).get('childrenNum')
    partial=bool(expected and len(children)<int(expected))
    return {'status':'ready','name':city,'country_code':'CN','scope':'districts','source':'datav',
            'schema':5,'stage':'districts','district_count':len(children),'partial':partial,'fetched_at':time.time(),
            'coordinate_system':'WGS84','source_coordinate_system':'GCJ-02','sources':[credit],**credit,
            'geojson':{'type':'FeatureCollection','coordinate_system':'WGS84','features':[normalized_feature(parent,True),*children]},
            'message':f'已取得城市及 {len(children)} 个区县等行政区的边界与名称。'+('（部分结果，可重试补齐）' if partial else '')}
