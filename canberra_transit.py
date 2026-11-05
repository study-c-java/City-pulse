"""Publisher-specific labels and validity for Canberra's light rail feeds."""
import base64
import re

DEVELOPER_URL='https://www.transport.act.gov.au/contact-us/information-for-developers'
NEW_URL='https://transport.api.act.gov.au/gtfs/data/gtfs/v2/google_transit.zip'

def is_legacy(source):
    return source.get('id')=='catalog-mdb-935' and source.get('country_code')=='AU'

def describe_source(source):
    sid=source.get('id','')
    if is_legacy(source):
        return {**source,'name':'堪培拉轻轨1号线 · Gungahlin Place ↔ Alinga Street（旧版快照）',
                'coverage':'Gungahlin Place 至市中心 Alinga Street；14个轻轨站，含 Dickson、EPIC and Racecourse、Sandford Street；保留区间服务',
                'types':['轻轨1号线及区间服务','14个站点与站台名称','实际轨道几何','GTFS 静态时刻表（旧版）'],
                'coverage_warning':'官方已停用旧 CMO GTFS 发布方式；可查看线路与站名，不能当作最新运营时刻。新数据请使用 MyWay+ 官方来源。'+(' 本包发布者标注有效截止 '+source['feed_valid_until']+'。' if source.get('feed_valid_until') else ''),
                'featured':True,'transit_system':'canberra_light_rail','focus_urban_network':False,
                'match_basis':'堪培拉运营机构的轻轨专用快照','publisher_url':DEVELOPER_URL}
    if sid=='catalog-mdb-1423':
        return {**source,'name':'堪培拉轻轨 · 旧实时接口（官方已停用）',
                'coverage_warning':'官方已停用旧 CMO GTFS-R；请使用 MyWay+ 实时来源。实时更新不能单独导入为线路图。'}
    modern=sid in ('catalog-mdb-2675','catalog-mdb-2676','catalog-mdb-2677','catalog-mdb-2678','atlas-f-r3dp-wwwactionactgovau')
    if modern:
        labels={'gtfs':'公交与轻轨静态时刻表','catalog-mdb-2676':'实时到站更新',
                'catalog-mdb-2677':'服务告警','catalog-mdb-2678':'实时车辆位置'}
        result={**source,'name':'Transport Canberra · MyWay+ '+labels.get(sid,labels['gtfs']),
                'coverage':'堪培拉公交与轻轨；轻轨运营走廊为 Gungahlin Place ↔ Alinga Street，下载后按实际线路类型区分',
                'coverage_warning':'官方现行 API，需要开发者门户批准的 Client ID 和 Client Secret；公交和轻轨属于同一交通网络，规划延伸线不作为已运营线路。',
                'auth_required':True,'auth_mode':'basic_auth','api_key_parameter':'Authorization',
                'auth_prompt':'请输入 Transport Canberra 开发者门户批准的 client_id:client_secret，或完整 Basic 授权头。凭据仅用于当前请求，不保存。',
                'publisher_url':DEVELOPER_URL,'featured':source.get('kind')=='gtfs'}
        if source.get('kind')=='gtfs':result.update(url=NEW_URL,download_urls=[NEW_URL])
        return result
    if source.get('city') in ('堪培拉','Canberra','Australian Capital Territory'):
        urls=[source.get('url') or '',*(source.get('download_urls') or [])]
        if any('transport.nsw.gov.au' in url for url in urls) or sid.startswith('atlas-f-r6-'):
            return {**source,'name':('NSW 交通 · 跨地区网络' if source.get('kind')=='gtfs' else source.get('name')),
                    'match_basis':'州域 / 跨地区目录范围相交',
                    'coverage_warning':'该源覆盖新南威尔士州及跨地区服务，不是堪培拉轻轨专用数据。堪培拉轻轨请优先选择 CMO 或 MyWay+。'}
    return source

def matches_city(source,code,city):
    if code!='AU' or city not in ('堪培拉','Canberra','Australian Capital Territory'):return True
    # These precise Sydney network feeds were geocoded as ACT in the catalog.
    sid=source.get('id','')
    return sid not in {'catalog-mdb-3341','catalog-mdb-3342','catalog-mdb-3343','catalog-mdb-3344','catalog-mdb-2702','catalog-mdb-2703','atlas-f-nsw~lightrail~rt:realtime_vehicle_positions'}

def authorization(value):
    value=value.strip()
    if value.lower().startswith('basic '):
        try:decoded=base64.b64decode(value[6:],validate=True).decode('utf-8')
        except (ValueError,UnicodeError):raise ValueError('Basic 授权头无效')
        if ':' not in decoded or not all(decoded.split(':',1)):raise ValueError('Basic 授权头必须包含 Client ID 和 Client Secret')
        return 'Basic '+value[6:]
    if ':' not in value or not all(value.split(':',1)):raise ValueError('请填写 client_id:client_secret 或完整 Basic 授权头')
    return 'Basic '+base64.b64encode(value.encode('utf-8')).decode('ascii')

def route_style(source,route):
    if not is_legacy(source) or route.get('route_id') not in ('ACTO001','X1','X2','X3'):return {}
    return {'display_name':'堪培拉轻轨1号线'+(' · '+route['route_id']+'区间服务' if route['route_id']!='ACTO001' else ''),
            'display_route_id':'canberra-light-rail-1'}

def annotate_network(source,rows,network,audit):
    if not is_legacy(source):return network
    info=list(rows('feed_info.txt'))
    for row in info:audit.keep(row)
    expires=next((r.get('feed_end_date') for r in info if re.fullmatch(r'\d{8}',r.get('feed_end_date',''))),None)
    begins=next((r.get('feed_start_date') for r in info if re.fullmatch(r'\d{8}',r.get('feed_start_date',''))),None)
    if begins:
        begins=begins[:4]+'-'+begins[4:6]+'-'+begins[6:]
        network['timetable']['feed_valid_from']=begins
        network['routing_info']['feed_valid_from']=begins
        network['routing_info']['service_start']=max(network['routing_info'].get('service_start') or begins,begins)
    if expires:
        expires=expires[:4]+'-'+expires[4:6]+'-'+expires[6:]
        network['timetable']['feed_valid_until']=expires
        network['source']['feed_valid_until']=expires
        network['routing_info']['feed_valid_until']=expires
        network['routing_info']['service_end']=min(network['routing_info'].get('service_end') or expires,expires)
        network['routing_info']['message']='旧版快照：发布者有效截止 '+expires+'；只支持该日期及之前的历史时刻查询。最新时刻请使用 MyWay+。'
        network['source']['coverage_warning']+=' 本包 feed_info 标注有效截止 '+expires+'，不使用较远的 calendar 日期冒充最新时刻。'
    return network
