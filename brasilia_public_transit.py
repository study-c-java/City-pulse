"""Read the public endpoints used by DF no Ponto's embedded route viewer."""
import concurrent.futures
import hashlib
import http.client
import json
import re
import time
import threading
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path
from import_quality import ImportAudit, QualityImportError, finite_coordinates

BASE='https://mobilibus.com/api/'
PROJECT='3c189'
CONNECTIONS=threading.local()

def public_bytes(path):
    # Reuse TLS connections during a large import instead of reconnecting for
    # every public direction. Respect configured proxies through urllib.
    if urllib.request.getproxies():
        request=urllib.request.Request(BASE+path,headers={'User-Agent':'TransitDataLab/1.0'})
        with urllib.request.urlopen(request,timeout=25) as response:return response.read(12_000_001)
    for attempt in range(2):
        connection=getattr(CONNECTIONS,'connection',None)
        if connection is None:
            connection=http.client.HTTPSConnection('mobilibus.com',timeout=25)
            CONNECTIONS.connection=connection
        try:
            connection.request('GET','/api/'+path,headers={'User-Agent':'TransitDataLab/1.0 (public route viewer)'})
            response=connection.getresponse();raw=response.read(12_000_001)
            if len(raw)>12_000_000:connection.close();CONNECTIONS.connection=None
            if response.status!=200:raise ValueError('公共接口 HTTP '+str(response.status))
            return raw
        except (OSError,http.client.HTTPException):
            connection.close();CONNECTIONS.connection=None
            if attempt:raise

def sources(code,city):
    if code!='BR' or city not in ('Brasilia','Brasília','巴西利亚','巴西利亞'):return []
    common={'provider':'DF no Ponto / Mobilibus 公开线路平台','kind':'mobilibus','country_code':'BR','city':city,
            'country':'巴西','url':'https://dfnoponto.com.br/pesquisa-por-linhas/',
            'catalog_url':'https://dfnoponto.com.br/pesquisa-por-linhas/','registries':['DF no Ponto 公共线路查询'],
            'updated':'导入时读取公开接口；24小时缓存','license':'发布平台未注明数据再分发许可',
            'auth_required':False,'rt':None,'featured':True,'match_basis':'公开项目 Brasília, DF 的固定标识',
            'types':['JSON 线路与真实站点','路线几何','方向 / 区间服务'],
            'coverage_warning':'公开查询平台数据，不是 GTFS；未提供完整运行日历，不能按日期计算候车或保证实时到站。首次公交导入需要分批读取路线，可能耗时数分钟。'}
    return [{**common,'id':'dfnoponto-brasilia-metro','name':'DF no Ponto · 巴西利亚地铁（绿线、橙线）','mode':1,
             'coverage':'Brasília 联邦区地铁；Central 至 Ceilândia、Samambaia，范围以发布平台真实站点为准'},
            {**common,'id':'dfnoponto-brasilia-bus','name':'DF no Ponto · 巴西利亚公交网络','mode':3,
             'coverage':'Brasília 联邦区公开公交线路及方向、区间服务，保留路线编号与站名'}]

def read_json(data_dir,path,force=False):
    root=Path(data_dir)/'source-cache'/'dfnoponto';root.mkdir(parents=True,exist_ok=True)
    file=root/(hashlib.sha256(path.encode()).hexdigest()+'.json')
    if not force and file.exists() and time.time()-file.stat().st_mtime<86400:
        return json.loads(file.read_text(encoding='utf-8'))
    raw=public_bytes(path)
    if len(raw)>12_000_000:raise ValueError('公共线路响应超过12 MB上限')
    value=json.loads(raw)
    temp=file.with_name(file.name+'.'+uuid.uuid4().hex+'.tmp');temp.write_text(json.dumps(value,ensure_ascii=False),encoding='utf-8');temp.replace(file)
    return value

def identifier(value):
    if not isinstance(value,str) or not re.fullmatch(r'[a-z0-9]{1,32}',value):raise ValueError('公共线路标识无效')
    return value

def polyline(value):
    if not isinstance(value,str):return []
    result=[];pos=0;lat=lon=0
    def delta():
        nonlocal pos
        total=shift=0
        while True:
            if pos>=len(value) or shift>30:raise ValueError('路线几何编码无效')
            part=ord(value[pos])-63;pos+=1
            if not 0<=part<=63:raise ValueError('路线几何编码无效')
            total|=(part&31)<<shift;shift+=5
            if part<32:break
        return ~(total>>1) if total&1 else total>>1
    while pos<len(value):
        lat+=delta();lon+=delta()
        if not finite_coordinates(lat/1e5,lon/1e5):raise ValueError('路线几何坐标无效')
        result.append([lon/1e5,lat/1e5])
    return result

def import_network(source,data_dir,force=False,progress=None):
    parsed_file=Path(data_dir)/'source-cache'/(source['id']+'-parsed.json')
    if not force and parsed_file.exists() and time.time()-parsed_file.stat().st_mtime<86400:
        try:
            cached=json.loads(parsed_file.read_text(encoding='utf-8'))
            if cached.get('parser_version')==2 and not cached['network']['source'].get('retryable_failures'):
                result=cached['network'];result['region']['city']=source['city'];result['source']['city']=source['city']
                return result
        except (OSError,ValueError,KeyError,TypeError):pass
    audit=ImportAudit(data_dir,source,{'country_code':'BR','city':source['city']})
    try:
        project=read_json(data_dir,'project-details?v=2&project_hash='+PROJECT,force)
        if project.get('projectId')!=313 or project.get('name')!='Brasília, DF' or not finite_coordinates(project.get('lat'),project.get('lon')):
            raise ValueError('公共项目身份不匹配，原地图已保留')
        inventory=read_json(data_dir,'routes?project_hash='+PROJECT,force)
        if not isinstance(inventory,list):raise ValueError('公共线路目录格式无效')
        selected=[]
        for row_number,value in enumerate(inventory,1):
            row=audit.observe('public_routes',value,row_number)
            row.route_id=str(row.get('routeId') or '')
            if row.get('type')!=source['mode']:audit.ignore(row,'other_transport_mode','此来源只导入所选交通类型');continue
            identifier(row.get('routeId'));selected.append(row)
        def fetch_route(row):
            try:
                table=read_json(data_dir,'timetable?v=2&route_hash='+identifier(row['routeId']),force)
                trips=table.get('timetable',{}).get('trips',[])
                details=[]
                for trip in trips:
                    try:
                        detail=read_json(data_dir,'trip-details?v=2&trip_hash='+identifier(trip.get('tripId')),force)
                        details.append((trip,detail,None))
                    except (OSError,ValueError,KeyError,TypeError) as exc:details.append((trip,None,type(exc).__name__))
                return row,details,None
            except (OSError,ValueError,KeyError,TypeError) as exc:return row,[],type(exc).__name__
        lines=[];failures=[];points=[];direction_failures=0;processed=0;retryable_failures=0
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            for row,details,error in pool.map(fetch_route,selected):
                processed+=1
                if progress and (processed%25==0 or processed==len(selected)):progress(processed,len(selected))
                if error:
                    retryable_failures+=1
                    failures.append(row['routeId']);audit.drop(row,'public_route_unavailable','公共线路请求失败，未导入：'+error);continue
                count=0
                for index,(trip,detail,error) in enumerate(details,1):
                    tr=audit.observe('public_trips',trip,index);tr.route_id=row['routeId']
                    if error or not isinstance(detail,dict):
                        direction_failures+=1;retryable_failures+=1;audit.drop(tr,'public_trip_unavailable','公共方向请求失败，未导入：'+str(error));continue
                    stops=[];broken=False
                    for position,value in enumerate(detail.get('stops') or [],1):
                        stop=audit.observe('public_stops',value,position);stop.route_id=row['routeId']
                        if not stop.get('stopId') or not stop.get('name') or not finite_coordinates(stop.get('lat'),stop.get('lng')):
                            audit.drop(stop,'invalid_public_stop','站点缺少真实名称、标识或有效坐标');broken=True;continue
                        stops.append({'id':stop['stopId'],'name':stop['name'],'lat':float(stop['lat']),'lon':float(stop['lng']),
                                      'position':position-1,'segment_seconds':None})
                        audit.keep(stop)
                    if broken or len(stops)<2:
                        direction_failures+=1;audit.drop(tr,'unusable_public_trip','方向站序不完整，未连接错误或缺失站点');continue
                    try:path=polyline(detail.get('shape'))
                    except ValueError:
                        path=[];audit.issue('invalid_public_shape','轨道/道路几何编码无效，保留真实站点',tr)
                    line={'id':'dfnp:'+row['routeId']+':'+identifier(trip['tripId']),'route_id':row['routeId'],
                          'name':(row.get('shortName') or '')+' · '+(trip.get('headsign') or row.get('longName') or row['routeId']),
                          'short_name':row.get('shortName') or '', 'route_name':row.get('longName') or '',
                          'headsign':trip.get('headsign'),'direction_id':trip.get('directionId'),
                          'route_type':str(source['mode']),'color':row.get('color') or '#1769aa',
                          'stations':stops,'directed':True,'is_loop':stops[0]['id']==stops[-1]['id'],
                          'geometry_paths':[path] if len(path)>1 else []}
                    if len(path)>1:line['geometry_source']='DF no Ponto / Mobilibus public trip-details'
                    else:audit.issue('missing_public_shape','此方向未提供可用几何，只显示真实站点，不补画直线',tr,action='unavailable')
                    lines.append(line);points.extend(stops);count+=1;audit.keep(tr)
                if count:audit.keep(row)
                else:failures.append(row['routeId']);audit.drop(row,'empty_public_route','此线路未取得可用方向和站点')
        if not lines:raise ValueError('公共来源暂未返回可用线路；原地图已保留')
        used={line['route_id'] for line in lines};partial=len(used)<len(selected) or direction_failures>0
        source={**source,'route_count':len(used),'catalog_route_count':len(selected),'partial':partial,
                'retryable_failures':retryable_failures,
                'coverage_warning':source['coverage_warning']+f" 本次已取得 {len(used)}/{len(selected)} 条线路。"+('部分目录记录没有返回可导入方向或站点，或请求失败；可手动更新重查。' if partial else '')}
        result={'region':{'country':'巴西','country_code':'BR','city':source['city'],
                          'bounds':[min(p['lon'] for p in points),min(p['lat'] for p in points),max(p['lon'] for p in points),max(p['lat'] for p in points)]},
                'source':source,'lines':lines,'translations':{},'imported_at':datetime.now(timezone.utc).isoformat(),
                'routing_info':{'available':False,'message':'此公开接口未提供完整 GTFS 运行日历与站点时刻；仅可查看线路、站点和几何。'},
                'data_capabilities':['路线编号','真实站名与坐标','道路 / 轨道几何','方向与区间服务'],
                'realtime':{'available':False,'message':'未接入实时车辆或完整站点时刻，不计算候车及按日期乘车时间。'},
                'quality_report_id':audit.finish()['id']}
        temp=parsed_file.with_name(parsed_file.name+'.'+uuid.uuid4().hex+'.tmp')
        try:
            temp.write_text(json.dumps({'parser_version':2,'network':result},ensure_ascii=False),encoding='utf-8');temp.replace(parsed_file)
        except OSError:temp.unlink(missing_ok=True)
        return result
    except (OSError,ValueError,KeyError,TypeError) as exc:raise QualityImportError(str(exc),audit.finish('failed',str(exc))) from exc
