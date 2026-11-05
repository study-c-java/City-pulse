"""Keep GVB's complete services from the OVapi national GTFS."""
import csv
import io
import json
import time
import zipfile
from large_gtfs import download_large_feed

SOURCE_ID='amsterdam-gvb-gtfs'

def is_city(code,city):
    return code=='NL' and str(city or '').split(' · ')[0].casefold() in ('amsterdam','阿姆斯特丹','阿姆斯特爾丹')

def source():
    return {'id':SOURCE_ID,'name':'GVB · 阿姆斯特丹地铁、电车、公交与轮渡',
        'provider':'OVapi / GVB','kind':'gtfs','url':'https://gtfs.ovapi.nl/nl/gtfs-nl.zip',
        'country_code':'NL','city':'阿姆斯特丹','country':'荷兰','auth_required':False,'rt':None,
        'coverage':'GVB 运营网络，包含阿姆斯特丹及邻近终点',
        'updated':'OVapi 每日数据包；导入时读取运行日历',
        'license':'OVapi / NDOV 开放数据 · https://gtfs.ovapi.nl/README',
        'types':['地铁、电车、公交、轮渡','线路与站点','静态时刻表'],
        'registries':['OVapi'],'featured':True,'match_basis':'GVB 当地运营机构',
        'coverage_warning':'从荷兰全国包提取 GVB 完整班次；首次需下载全国包并筛选。默认显示电车概览，可选择地铁或其他单线。',
        'default_transport_mode':'tram'}

def download(data_dir,force=False):
    return download_operator(data_dir,'GVB',force)

def download_operator(data_dir,operator,force=False):
    root=data_dir/'source-cache';root.mkdir(parents=True,exist_ok=True)
    prefix='amsterdam-gvb' if operator=='GVB' else 'rotterdam-ret'
    subset=root/(prefix+'.zip');meta=subset.with_suffix('.json')
    if not force and subset.exists() and meta.exists() and time.time()-subset.stat().st_mtime<86400:
        return subset,json.loads(meta.read_text(encoding='utf-8'))
    full,headers=download_large_feed({'id':'ovapi-national','download_urls':['https://files.mobilitydatabase.org/mdb-1077/latest.zip',source()['url']]},data_dir,force,max_bytes=350_000_000,max_unpacked=5_000_000_000)
    temp=root/(prefix+'-'+str(time.time_ns())+'.tmp')
    try:
        with zipfile.ZipFile(full) as archive,zipfile.ZipFile(temp,'w',zipfile.ZIP_DEFLATED) as output:
            def rows(name):
                return csv.DictReader(io.TextIOWrapper(archive.open(name),encoding='utf-8-sig',newline=''))
            def write(name,values,fields):
                with output.open(name,'w') as member,io.TextIOWrapper(member,encoding='utf-8',newline='') as stream:
                    writer=csv.DictWriter(stream,fieldnames=fields);writer.writeheader();writer.writerows(values)
            agencies=list(rows('agency.txt'))
            ids={r['agency_id'] for r in agencies if r.get('agency_id','').casefold()==operator.casefold() or r.get('agency_name','').casefold()==operator.casefold()}
            routes={r['route_id']:r for r in rows('routes.txt') if r.get('agency_id') in ids}
            trips={r['trip_id']:r for r in rows('trips.txt') if r['route_id'] in routes}
            if not trips:raise ValueError('OVapi 包中没有 '+operator+' 班次，未替换原地图')
            stops=set();shapes={r.get('shape_id') for r in trips.values()};services={r['service_id'] for r in trips.values()}
            reader=rows('stop_times.txt')
            def times():
                for r in reader:
                    if r['trip_id'] in trips:
                        stops.add(r['stop_id']);yield r
            write('stop_times.txt',times(),reader.fieldnames)
            write('routes.txt',routes.values(),list(next(iter(routes.values()))))
            write('trips.txt',trips.values(),list(next(iter(trips.values()))))
            all_stops=list(rows('stops.txt'));stops.update(r.get('parent_station') for r in all_stops if r['stop_id'] in stops)
            write('stops.txt',(r for r in all_stops if r['stop_id'] in stops),list(all_stops[0]))
            write('agency.txt',(r for r in agencies if r['agency_id'] in ids),list(agencies[0]))
            for name,key,allowed in [('calendar.txt','service_id',services),('calendar_dates.txt','service_id',services),('shapes.txt','shape_id',shapes),('frequencies.txt','trip_id',set(trips))]:
                if name in archive.namelist():
                    reader=rows(name);write(name,(r for r in reader if r.get(key) in allowed),reader.fieldnames)
            if 'feed_info.txt' in archive.namelist():output.writestr('feed_info.txt',archive.read('feed_info.txt'))
        temp.replace(subset);meta.write_text(json.dumps(headers),encoding='utf-8');return subset,headers
    finally:temp.unlink(missing_ok=True)
