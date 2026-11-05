"""Directed GTFS patterns and timetable routing using the Python standard library."""
import bisect
import hashlib
import heapq
import itertools
import math
from collections import defaultdict
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from gtfs_shapes import read_shapes, attach_shape
from large_gtfs import stored_trips


def seconds(value):
    try:
        h,m,s=map(int,value.split(':'))
        return h*3600+m*60+s if 0<=h<=167 and 0<=m<60 and 0<=s<60 else None
    except (ValueError,AttributeError):return None


def number(value,default=0):
    try:return int(value)
    except (ValueError,TypeError):return default


def build_timetable(rows,stops,routes,audit=None,disk=None):
    """Keep every trip, and one map pattern per directed stop sequence/headsign."""
    agencies=list(rows('agency.txt'))
    if audit:
        for row in agencies:
            audit.keep(row)
            if not row.get('agency_timezone'):audit.issue('missing_agency_timezone','机构缺少时区；日期查询可能不可用',row,severity='ERROR',category='missing_fields')
    zones=set(a.get('agency_timezone') for a in agencies if a.get('agency_timezone'))
    zone=next(iter(zones)) if len(zones)==1 else None
    if zone:
        try:ZoneInfo(zone)
        except ZoneInfoNotFoundError:zone=None
    if audit and not zone:audit.issue('unusable_agency_timezone','时区缺失、冲突或无法读取；日期查询不可用',severity='ERROR',action='unavailable',table='agency.txt')
    raw_trips={};trip_routes={}
    def reject(row,code,message,category='unmatched',details=None):
        if audit:audit.drop(row,code,message,category,details)
    def retain(row):
        if audit:audit.keep(row)
    for row in rows('trips.txt'):
        if row.get('trip_id'):trip_routes.setdefault(row['trip_id'],row.get('route_id',''))
        if not row.get('trip_id') or not row.get('route_id') or not row.get('service_id'):
            reject(row,'missing_trip_fields','行程缺少 trip_id、route_id 或 service_id','missing_fields');continue
        if row['trip_id'] in raw_trips:reject(row,'duplicate_trip_id','重复行程标识；保留第一次有效记录','duplicate');continue
        if row['route_id'] not in routes:reject(row,'unknown_trip_route','行程引用不存在或已丢弃的线路');continue
        if audit and row.get('direction_id','') not in ('','0','1',None):audit.issue('invalid_direction_id','方向标识不是 0/1；仍保留原始站序',row)
        raw_trips[row['trip_id']]=row
    shapes=read_shapes(rows,raw_trips,audit)
    seen_shapes=set()
    events=disk if disk is not None else defaultdict(list);broken={}
    missing=invalid=0
    for row in rows('stop_times.txt'):
        trip_id=row.get('trip_id')
        if audit:row.route_id=trip_routes.get(trip_id,'')
        if trip_id not in raw_trips:
            reject(row,'unknown_stop_time_trip','站点时刻引用不存在或已丢弃的行程');invalid+=1;continue
        def bad_event(code,message,category='unmatched'):
            reject(row,code,message,category);broken.setdefault(trip_id,(code,message,category))
        if getattr(row,'csv_invalid',False):bad_event('invalid_stop_time_columns','站点时刻 CSV 列数错误');invalid+=1;continue
        try:sequence=int(row['stop_sequence'])
        except (KeyError,ValueError,TypeError):bad_event('invalid_stop_sequence','站序缺失或不是整数','missing_fields');invalid+=1;continue
        if sequence<0:bad_event('negative_stop_sequence','站序不能为负数');invalid+=1;continue
        if row.get('stop_id') not in stops:bad_event('unknown_stop_time_stop','站点时刻引用不存在或坐标无效的站点');invalid+=1;continue
        arrival=seconds(row.get('arrival_time'));departure=seconds(row.get('departure_time'))
        if any(row.get(k) and seconds(row[k]) is None for k in ('arrival_time','departure_time')):bad_event('invalid_stop_time','时刻格式无效，不能补造或跨过此记录');invalid+=1;continue
        if any(row.get(k) not in ('','0','1','2','3',None) for k in ('pickup_type','drop_off_type')) or row.get('timepoint') not in ('','0','1',None):bad_event('invalid_stop_time_enum','上下车规则或 timepoint 枚举无效');invalid+=1;continue
        if arrival is None and departure is None:
            missing+=1
            if audit:audit.issue('missing_stop_time','上下车时刻都缺失；保留线路结构，但该站不能用于上下车查询',row,category='missing_fields')
        # A single recorded timestamp is sufficient at a stop. Two absent times
        # remain absent; no segment duration or interpolation is invented.
        arrival=arrival if arrival is not None else departure
        departure=departure if departure is not None else arrival
        if audit:
            row['trip_id']=raw_trips[trip_id]['trip_id']
            row=audit.defer_stop_time(row)
        events[trip_id].append((sequence,[row.get('stop_id'),arrival,departure,number(row.get('pickup_type')),number(row.get('drop_off_type')),number(row.get('timepoint'),1)],row))
    patterns={};trips=disk if disk is not None else [];palette=['#d71920','#168b75','#2067a7','#d09a00','#8b5aa3','#129eaf','#555555']
    for trip_id,trip in raw_trips.items():
        entries=sorted(events.pop(trip_id,[]),key=lambda p:p[0])
        ordered=[item for _,item,_ in entries]
        fault=broken.get(trip_id)
        if len(ordered)<2:fault=fault or ('too_few_trip_stops','行程不足两个有效站点','unmatched')
        if len({seq for seq,_,_ in entries})!=len(entries):fault=fault or ('duplicate_stop_sequence','同一行程内站序重复','duplicate')
        previous=-1;valid=True
        for event in ordered:
            arrival,departure=event[1:3]
            if arrival is None:continue
            if arrival<previous or departure<arrival:valid=False;fault=fault or ('decreasing_trip_time','行程到发时刻倒退，或发车早于到站','out_of_order');break
            previous=departure
        if fault or not valid:
            invalid+=1;code,message,category=fault
            reject(trip,code,message,category)
            for _,_,row in entries:reject(row,'unusable_parent_trip','所属行程不可用；整趟丢弃，避免跳过错误站点后错误连线','unmatched',{'parent_reason':code,'parent_message':message,'trip_id':trip_id})
            continue
        retain(trip)
        for _,_,row in entries:retain(row)
        route=routes[trip['route_id']]
        display_id=route.get('display_route_id') or trip['route_id']
        signature=(display_id,trip.get('direction_id',''),trip.get('trip_headsign',''),tuple(e[0] for e in ordered))
        line_id=display_id+':pattern:'+hashlib.sha256(repr(signature).encode()).hexdigest()[:16]
        base_name=route.get('display_name') or route.get('route_long_name') or route.get('route_short_name') or trip['route_id']
        headsign=trip.get('trip_headsign') or stops[ordered[-1][0]]['name']
        if line_id not in patterns:
            color=(route.get('display_color') or route.get('route_color') or '').lstrip('#')
            if len(color)==6 and all(c in '0123456789abcdefABCDEF' for c in color):color='#'+color
            else:color=palette[int(hashlib.sha256(trip['route_id'].encode()).hexdigest()[:8],16)%len(palette)]
            patterns[line_id]={'id':line_id,'route_id':trip['route_id'],'name':base_name+' · 开往 '+headsign,'route_name':base_name,'short_name':route.get('route_short_name',''),'headsign':headsign,'direction_id':trip.get('direction_id'),'color':color,'is_loop':ordered[0][0]==ordered[-1][0],'directed':True,'stations':[{**stops[e[0]],'position':i,'segment_seconds':None} for i,e in enumerate(ordered)],'trip_count':0}
            patterns[line_id]['color_source']=route.get('display_color_source') or ('GTFS route_color' if route.get('route_color') else '按线路标识分配的稳定展示色')
        attach_shape(patterns[line_id],trip,shapes,seen_shapes,audit)
        if route.get('display_route_id'):
            patterns[line_id]['physical_line_id']=display_id
            variants=patterns[line_id].setdefault('route_ids',[])
            if trip['route_id'] not in variants:variants.append(trip['route_id'])
        patterns[line_id]['trip_count']+=1
        trips.append({'id':trip_id,'route_id':trip['route_id'],'service_id':trip.get('service_id',''),'line_id':line_id,'headsign':headsign,'events':ordered})
    def valid_date(value):
        try:return len(value)==8 and datetime.strptime(value,'%Y%m%d').strftime('%Y%m%d')==value
        except (ValueError,TypeError):return False
    calendars={}
    for row in rows('calendar.txt'):
        if not row.get('service_id') or not valid_date(row.get('start_date')) or not valid_date(row.get('end_date')) or row['start_date']>row['end_date'] or any(row.get(day) not in ('0','1') for day in ('monday','tuesday','wednesday','thursday','friday','saturday','sunday')):
            reject(row,'invalid_calendar','运行日历标识、日期范围或星期字段无效','missing_fields');continue
        if row['service_id'] in calendars:reject(row,'duplicate_service_id','运行日历的服务标识重复','duplicate');continue
        calendars[row['service_id']]=dict(row);retain(row)
    exceptions=defaultdict(dict)
    for row in rows('calendar_dates.txt'):
        if not row.get('service_id') or not valid_date(row.get('date')) or row.get('exception_type') not in ('1','2'):
            reject(row,'invalid_calendar_exception','例外运行日缺少标识、有效日期或 1/2 类型','missing_fields');continue
        if row['service_id'] in exceptions[row['date']]:reject(row,'duplicate_calendar_exception','相同日期的服务例外重复','duplicate');continue
        exceptions[row['date']][row['service_id']]=number(row['exception_type']);retain(row)
    service_ids=set(calendars)|{sid for day in exceptions.values() for sid in day}
    trip_ids=disk.ids() if disk is not None else {trip['id'] for trip in trips}
    trip_map=None if disk is not None else {trip['id']:trip for trip in trips}
    if audit:
        for trip in trips:
            if trip['service_id'] not in service_ids:audit.issue('unknown_trip_service','行程引用不存在或无效的运行日历；仅保留地图结构，无法匹配运行日期',raw_trips[trip['id']],severity='ERROR')
    frequencies=defaultdict(list)
    for row in rows('frequencies.txt'):
        start,end=seconds(row.get('start_time')),seconds(row.get('end_time'));headway=number(row.get('headway_secs'))
        if audit:row.route_id=trip_routes.get(row.get('trip_id'),'')
        if row.get('trip_id') not in trip_ids:reject(row,'unknown_frequency_trip','班次间隔引用不存在或已丢弃的行程');continue
        template=disk.trip(row['trip_id']) if disk is not None else trip_map[row['trip_id']]
        if template['events'][0][2] is None:reject(row,'untimed_frequency_template','班次间隔模板的起始发车时刻缺失，无法计算后续站点的偏移','missing_fields');continue
        if start is None or end is None or end<=start or headway<=0 or row.get('exact_times') not in ('','0','1',None):reject(row,'invalid_frequency','班次间隔的时刻、范围、间隔秒数或类型无效');continue
        frequencies[row['trip_id']].append([start,end,headway,number(row.get('exact_times'))]);retain(row)
    transfers=[]
    for row in rows('transfers.txt'):
        kind=number(row.get('transfer_type'),-1);duration=number(row.get('min_transfer_time'),-1)
        if kind not in range(6) or (kind==2 and duration<0):reject(row,'invalid_transfer_rule','换乘类型或最短换乘秒数无效');continue
        if kind<4 and (row.get('from_stop_id') not in stops or row.get('to_stop_id') not in stops):reject(row,'unknown_transfer_stop','换乘规则引用不存在或已丢弃的站点');continue
        if any(row.get(k) and row[k] not in routes for k in ('from_route_id','to_route_id')) or any(row.get(k) and row[k] not in trip_ids for k in ('from_trip_id','to_trip_id')):reject(row,'unknown_transfer_reference','换乘规则引用不存在或已丢弃的线路、行程');continue
        transfers.append({k:row.get(k) or '' for k in ('from_stop_id','to_stop_id','from_trip_id','to_trip_id','from_route_id','to_route_id')}|{'type':kind,'seconds':max(0,duration)});retain(row)
        if audit and kind in (4,5):audit.issue('linked_trip_not_supported','保留同车接续规则；本项目尚不合并同车行程',row)
    endpoints=[r.get(key) for r in calendars.values() for key in ('start_date','end_date') if r.get(key)]+list(exceptions)
    def formatted(value):
        try:return datetime.strptime(value,'%Y%m%d').date().isoformat()
        except (ValueError,TypeError):return None
    valid_dates=[formatted(v) for v in endpoints if formatted(v)]
    timetable={'schema_version':1,'timezone':zone,'stops':stops,'trips':[] if disk is not None else trips,'calendar':calendars,'exceptions':dict(exceptions),'frequencies':dict(frequencies),'transfers':transfers}
    info={'available':bool(zone and any(trip['service_id'] in service_ids for trip in trips)),'timezone':zone,'trip_count':len(trips),'pattern_count':len(patterns),'missing_time_records':missing,'invalid_records':invalid,'service_start':min(valid_dates) if valid_dates else None,'service_end':max(valid_dates) if valid_dates else None,'query_horizon_hours':24}
    if not zone:info['message']='数据缺少有效的运营机构时区，无法按出发日期、时间查询。'
    elif not calendars and not exceptions:info['message']='数据缺少运行日历，无法确认指定日期是否运营。'
    elif not info['available']:info['message']='行程无法关联有效的运行日历，日期查询不可用。'
    else:info['message']='按静态时刻表查询；不包含实时延误。换乘资料不足时会标注估算。'
    if disk is not None:
        # Include frequency windows in the previous-service-day lookback too.
        for tid,windows in frequencies.items():
            trip=disk.trip(tid); first=trip['events'][0][2]
            last=max(max(e[1] or 0,e[2] or 0) for e in trip['events'])
            disk.max_time=max(disk.max_time,max(end+last-first for begin,end,headway,exact in windows))
        timetable.update(disk.finish())
    return list(patterns.values()),timetable,info


def _active_services(table,day):
    key=day.strftime('%Y%m%d');weekday=('monday','tuesday','wednesday','thursday','friday','saturday','sunday')[day.weekday()]
    active={sid for sid,row in table['calendar'].items() if row.get('start_date','99999999')<=key<=row.get('end_date','00000000') and row.get(weekday)=='1'}
    for sid,kind in table['exceptions'].get(key,{}).items():
        if kind==1:active.add(sid)
        elif kind==2:active.discard(sid)
    return active


def _group(stops,stop_id):
    visited=set()
    while stop_id in stops and stops[stop_id].get('parent_station') and stop_id not in visited:
        visited.add(stop_id);stop_id=stops[stop_id]['parent_station']
    return stop_id


def _distance(a,b):
    if not all(isinstance(s.get(k),(float,int)) for s in (a,b) for k in ('lat','lon')):return math.inf
    return math.hypot((a['lat']-b['lat'])*111320,(a['lon']-b['lon'])*111320*math.cos(math.radians((a['lat']+b['lat'])/2)))


def timetable_journey(network,origin,destination,depart_at):
    table=network.get('timetable');info=network.get('routing_info') or {}
    if not table or not info.get('available'):
        return {'status':'unavailable','message':info.get('message') or '该城市保存的是旧版线路数据，请更新城市或重新导入 GTFS，获取完整时刻表。'}
    tz=ZoneInfo(table['timezone'])
    try:
        start=datetime.fromisoformat(depart_at)
        if start.tzinfo is None:
            local=start.replace(tzinfo=tz)
            if local.astimezone(timezone.utc).astimezone(tz).replace(tzinfo=None)!=start:raise ValueError('所选当地时间因夏令时调整不存在')
            if start.replace(tzinfo=tz,fold=0).utcoffset()!=start.replace(tzinfo=tz,fold=1).utcoffset():raise ValueError('所选当地时间处于夏令时重复区间，请选择其他时间')
            start=local
        else:start=start.astimezone(tz)
    except (ValueError,TypeError) as exc:raise ValueError('出发日期、时间无效：'+str(exc))
    start=start.replace(microsecond=0)
    if table.get('feed_valid_until') and start.date().isoformat()>table['feed_valid_until']:
        return {'status':'unavailable','message':'该数据包发布者标注的有效期已于 '+table['feed_valid_until']+' 结束。请导入现行 MyWay+ 时刻表后查询，旧快照仅用于历史日期。'}
    if table.get('feed_valid_from') and start.date().isoformat()<table['feed_valid_from']:
        return {'status':'unavailable','message':'该快照从 '+table['feed_valid_from']+' 起有效，不能用于更早日期的时刻查询。'}
    requested=start.timestamp();limit=requested+24*3600
    stops=table['stops'];origin_id=origin['station_id'];destination_id=destination['station_id']
    if origin_id not in stops or destination_id not in stops:raise ValueError('起点或终点站不属于该城市的数据源')
    groups=defaultdict(set)
    for sid in stops:groups[_group(stops,sid)].add(sid)
    origin_group=groups[_group(stops,origin_id)];dest_group=groups[_group(stops,destination_id)]
    def stamp(value):return datetime.fromtimestamp(value,tz).isoformat(timespec='seconds')
    if origin_group&dest_group:return {'status':'ok','seconds':0,'ride_seconds':0,'wait_seconds':0,'transfer_seconds':0,'transfers':0,'lines':[],'path':[],'legs':[],'departure_at':stamp(requested),'arrival_at':stamp(requested),'timezone':table['timezone'],'estimated':False,'notes':[]}
    # GTFS defines the service-day origin as local noon minus twelve elapsed
    # hours, including DST days. Previous service days retain 24:xx trips.
    trip_last={t['id']:max(max(e[1] or 0,e[2] or 0) for e in t['events']) for t in table['trips']}
    max_time=table.get('max_time') or max(trip_last.values(),default=86400)
    for trip in table['trips']:
        first=trip['events'][0][2]
        if first is not None:
            for begin,end,headway,exact in table['frequencies'].get(trip['id'],[]):max_time=max(max_time,end+trip_last[trip['id']]-first)
    lookback=max(1,math.ceil(max_time/86400))
    instances={};departures=defaultdict(list);frequency_stops=defaultdict(list)
    forward_days=(datetime.fromtimestamp(limit,tz).date()-start.date()).days
    for offset in range(-lookback,forward_days+1):
        day=start.date()+timedelta(days=offset);services=_active_services(table,day)
        if not services:continue
        base=datetime.combine(day,time(12),tz).timestamp()-43200
        day_trips=stored_trips(table,services) if table.get('storage_file') else table['trips']
        for trip in day_trips:
            if trip['service_id'] not in services:continue
            if table.get('storage_file'):
                trip_last[trip['id']]=max(max(e[1] or 0,e[2] or 0) for e in trip['events'])
            windows=table['frequencies'].get(trip['id'],[])
            first=trip['events'][0][2]
            shifts=[(0,False)]
            if windows:
                shifts=[]
                if first is None:continue
                for begin,end,headway,exact in windows:
                    if exact==1:
                        duration=trip_last[trip['id']]-first
                        first_index=max(0,math.ceil((requested-base-duration-begin)/headway))
                        for departure in range(begin+first_index*headway,min(end,math.floor(limit-base)+1),headway):
                            shifts.append((departure-first,False))
                    else:
                        for i,event in enumerate(trip['events']):
                            if event[2] is not None and event[3]==0:frequency_stops[event[0]].append((trip,base,day.isoformat(),i,begin,end,headway,first))
            for shift,estimated in shifts:
                key=(trip['id'],day.isoformat(),shift)
                instance={'key':key,'trip':trip,'base':base+shift,'service_date':day.isoformat(),'estimated':estimated}
                if not any(e[2] is not None and requested<=base+shift+e[2]<=limit for e in trip['events']):continue
                instances[key]=instance
                for i,event in enumerate(trip['events']):
                    if event[2] is not None and event[3]==0 and requested<=base+shift+event[2]<=limit:
                        departures[event[0]].append((base+shift+event[2],key,i))
    for values in departures.values():values.sort(key=lambda item:item[0])
    departure_keys={sid:[item[0] for item in values] for sid,values in departures.items()}
    rules=table.get('transfers',[])
    walk_targets=defaultdict(set);rules_by_pair=defaultdict(list)
    def expand(sid):return groups[_group(stops,sid)] if sid in stops else groups.get(sid,set())
    for rule in rules:
        if rule['type'] in (4,5):continue  # In-seat linked trips are not inferred.
        rules_by_pair[(rule['from_stop_id'],rule['to_stop_id'])].append(rule)
        for a in expand(rule['from_stop_id']):walk_targets[a].update(expand(rule['to_stop_id']))
    def transfer(label,target,trip):
        if label['instance'] is None:return (0,False) if target in origin_group else None
        previous=label['trip'];a=label['stop'];matched=[]
        applicable=itertools.chain.from_iterable(rules_by_pair.get((left,right),[]) for left in {a,_group(stops,a)} for right in {target,_group(stops,target)})
        for rule in applicable:
            filters=[('from_trip_id',previous['id']),('to_trip_id',trip['id']),('from_route_id',previous['route_id']),('to_route_id',trip['route_id'])]
            if any(rule[k] and rule[k]!=v for k,v in filters):continue
            rank=(bool(rule['from_trip_id'])+bool(rule['to_trip_id']),bool(rule['from_route_id'])+bool(rule['to_route_id']),int(rule['from_stop_id']==a)+int(rule['to_stop_id']==target))
            matched.append((rank,rule))
        rule=max(matched,key=lambda pair:pair[0])[1] if matched else None
        if rule and rule['type']==3:return None
        if not rule and _group(stops,a)!=_group(stops,target):return None
        if rule and rule['type']==2:return rule['seconds'],False
        distance=_distance(stops[a],stops[target])
        if not math.isfinite(distance):return None
        # A published minimum is preferred. Otherwise this explicit walking
        # estimate is visible in the result instead of a hidden fixed duration.
        return max(60,math.ceil(distance/1.2)+60),True
    # Incoming vehicles with identical outgoing transfer constraints share a
    # Pareto frontier. This avoids retaining one label per trip at every stop,
    # while preserving trip/route-specific restrictions and transfer counts.
    scoped_trips={r['from_trip_id'] for r in rules if r['from_trip_id'] and r['type'] not in (4,5)}
    scoped_routes={r['from_route_id'] for r in rules if r['from_route_id'] and r['type'] not in (4,5)}
    def label_key(label):
        trip=label['trip']
        context=('origin',) if trip is None else ('vehicle',trip['id'] if trip['id'] in scoped_trips else '',trip['route_id'] if trip['route_id'] in scoped_routes else '')
        return label['stop'],context
    heap=[];best={};serial=itertools.count();scanned={};upper_bound=limit
    def push(label):
        nonlocal upper_bound
        if label['time']>upper_bound:return
        if label['stop'] in dest_group:upper_bound=min(upper_bound,label['time'])
        key=label_key(label);frontier=best.setdefault(key,[])
        if any(old['time']<=label['time'] and old['boards']<=label['boards'] for old in frontier):return
        frontier[:]=[old for old in frontier if not (label['time']<=old['time'] and label['boards']<=old['boards'])]
        frontier.append(label);heapq.heappush(heap,(label['time'],next(serial),label))
    seed={'time':requested,'instance':None,'trip':None,'boards':0,'previous':None,'leg':None}
    for sid in origin_group:push({**seed,'stop':sid})
    winner=None
    while heap:
        _,_,label=heapq.heappop(heap)
        if label['time']>upper_bound:break
        if not any(old is label for old in best[label_key(label)]):continue
        if winner and label['time']>winner['time']:break
        if label['stop'] in dest_group:
            if winner is None or label['boards']<winner['boards']:winner=label
            continue
        targets=groups[_group(stops,label['stop'])]|walk_targets[label['stop']]
        for target in targets:
            scheduled=departures.get(target,[])
            keys=departure_keys.get(target,[])
            candidates=scheduled[bisect.bisect_left(keys,label['time']):bisect.bisect_right(keys,upper_bound)]
            for trip,base,service_day,index,begin,end,headway,first in frequency_stops.get(target,[]):
                walking=transfer(label,target,trip)
                if walking is None:continue
                ready=label['time']+walking[0];offset=trip['events'][index][2]-first
                departure=math.ceil(max(base+begin+offset,ready+headway/2))
                if departure>=base+end+offset or departure>upper_bound:continue
                shifted_base=departure-trip['events'][index][2]
                key=(trip['id'],service_day,shifted_base)
                instances[key]={'key':key,'trip':trip,'base':shifted_base,'service_date':service_day,'estimated':True}
                candidates.append((departure,key,index))
            for departure,key,index in candidates:
                if departure>upper_bound:continue
                if key==label['instance']:continue
                instance=instances[key];trip=instance['trip'];walking=transfer(label,target,trip)
                if walking is None or departure<label['time']+walking[0]:continue
                # Boarding earlier on the same vehicle dominates boarding later.
                previous_scans=scanned.setdefault(key,[])
                if any(position<=index and boards<=label['boards'] for position,boards in previous_scans):continue
                previous_scans[:]=[(position,boards) for position,boards in previous_scans if not (index<=position and label['boards']<=boards)]
                previous_scans.append((index,label['boards']))
                for end_index in range(index+1,len(trip['events'])):
                    event=trip['events'][end_index]
                    if event[1] is None or event[4]!=0:continue
                    arrival=instance['base']+event[1]
                    if arrival<departure or arrival>upper_bound:continue
                    approximate_times=(len(event)>5 and event[5]==0) or (len(trip['events'][index])>5 and trip['events'][index][5]==0)
                    leg={'trip_id':trip['id'],'route_id':trip['route_id'],'line_id':trip['line_id'],'headsign':trip['headsign'],'service_date':instance['service_date'],'from_stop_id':target,'to_stop_id':event[0],'from_index':index,'to_index':end_index,'departure':departure,'arrival':arrival,'wait_seconds':departure-label['time']-walking[0],'transfer_seconds':walking[0],'wait_estimated':instance['estimated'] or approximate_times,'time_estimated':approximate_times,'transfer_estimated':walking[1],'estimated':instance['estimated'] or walking[1] or approximate_times}
                    push({'time':arrival,'stop':event[0],'instance':key,'trip':trip,'boards':label['boards']+1,'previous':label,'leg':leg})
    if not winner:return {'status':'no_service','message':'当前数据中，所选出发时间起 24 小时内没有可用行程。可能已停运、尚未发车，或缺少可衔接的班次。'}
    legs=[];cursor=winner
    while cursor.get('leg'):legs.append(cursor['leg']);cursor=cursor['previous']
    legs.reverse();line_map={line['id']:line for line in network['lines']};path=[];names=[];notes=[]
    for leg in legs:
        line=line_map[leg['line_id']];name=line.get('route_name') or line['name'];names.append(name)
        for index,station in enumerate(line['stations'][leg['from_index']:leg['to_index']+1]):
            path.append({'lineId':line['id'],'stationId':station['id'],'lon':station['lon'],'lat':station['lat'],'transferFromPrev':bool(path and index==0)})
        leg.update(from_name=stops[leg['from_stop_id']]['name'],to_name=stops[leg['to_stop_id']]['name'],line_name=name,departure_at=stamp(leg.pop('departure')),arrival_at=stamp(leg.pop('arrival')))
    ride=sum(datetime.fromisoformat(l['arrival_at']).timestamp()-datetime.fromisoformat(l['departure_at']).timestamp() for l in legs)
    wait=sum(l['wait_seconds'] for l in legs);walk=sum(l['transfer_seconds'] for l in legs)
    if any(l['wait_estimated'] or l['transfer_estimated'] for l in legs):notes.append('部分时刻由数据源标为近似值，或候车按半个班次间隔估算，或换乘按距离估算；详见分段明细。')
    if info.get('missing_time_records'):notes.append('未为缺失时刻补造时间；没有可用上下车时刻的站点不能用于该次上下车。')
    if any(r['type'] in (4,5) for r in rules):notes.append('未合并跨行程的同车接续；这些接续按普通换乘查询。')
    return {'status':'ok','seconds':round(winner['time']-requested),'ride_seconds':round(ride),'wait_seconds':round(wait),'transfer_seconds':round(walk),'transfers':max(0,len(legs)-1),'lines':names,'path':path,'legs':legs,'departure_at':stamp(requested),'arrival_at':stamp(winner['time']),'timezone':table['timezone'],'estimated':any(l['estimated'] for l in legs),'notes':notes,'basis':'静态时刻表（不含实时延误）'}


def estimated_journey(network,origin,destination):
    """For networks with recorded segment times, never fabricate missing times."""
    nodes={};graph=defaultdict(list);groups=defaultdict(list)
    for line in network['lines']:
        for station in line['stations']:
            key=(line['id'],station['id']);nodes[key]=(line,station)
            groups[station.get('parent_station') or station['name']].append(key)
        pairs=list(zip(line['stations'],line['stations'][1:]))
        if (line.get('is_loop') or line.get('loop')) and len(line['stations'])>2 and line['stations'][0]['id']!=line['stations'][-1]['id']:pairs.append((line['stations'][-1],line['stations'][0]))
        for a,b in pairs:
            left=(line['id'],a['id']);right=(line['id'],b['id'])
            for x,y,value in [(left,right,a.get('segment_seconds')),(right,left,a.get('reverse_segment_seconds') if network.get('source',{}).get('kind')=='openmetro' else a.get('segment_seconds'))]:
                if isinstance(value,(int,float)) and value>0:graph[x].append((y,value,False))
    for group in groups.values():
        for a in group:
            for b in group:
                if a==b or a[0]==b[0]:continue
                distance=_distance(nodes[a][1],nodes[b][1])
                if distance<=900:graph[a].append((b,max(60,math.ceil(distance/1.2)+60),True))
    source=(origin['line_id'],origin['station_id']);target=(destination['line_id'],destination['station_id'])
    if source not in nodes or target not in nodes:raise ValueError('起点或终点站不存在')
    distances={source:0};previous={};heap=[(0,source)]
    while heap:
        cost,node=heapq.heappop(heap)
        if cost!=distances.get(node):continue
        if node==target:break
        for other,weight,walk in graph[node]:
            if cost+weight<distances.get(other,math.inf):distances[other]=cost+weight;previous[other]=(node,walk,weight);heapq.heappush(heap,(cost+weight,other))
    if target not in distances:return {'status':'unavailable','message':'无法直接到达：当前数据缺少可连通线路或该方向的站间时间。'}
    keys=[target];walk=0;transfers=0
    while keys[0]!=source:
        node,is_walk,weight=previous[keys[0]]
        if is_walk:walk+=weight;transfers+=1
        keys.insert(0,node)
    path=[{'lineId':key[0],'stationId':key[1],'lon':nodes[key][1].get('lon'),'lat':nodes[key][1].get('lat'),'transferFromPrev':key in previous and previous[key][1]} for key in keys]
    names=list(dict.fromkeys(nodes[key][0]['name'] for key in keys))
    return {'status':'ok','seconds':round(distances[target]),'ride_seconds':round(distances[target]-walk),'wait_seconds':None,'transfer_seconds':round(walk),'transfers':transfers,'lines':names,'path':path,'legs':[],'estimated':True,'basis':'站间时间估算','notes':['该数据没有完整运行日历和发车时刻表，无法确认指定时段是否运营；候车时间未知，不计入总耗时。换乘按距离估算。']}


def calculate_journey(network,origin,destination,depart_at):
    kind=network.get('source',{}).get('kind')
    if kind=='gtfs':return timetable_journey(network,origin,destination,depart_at)
    if kind=='osm':return {'status':'unavailable','message':'OSM 线路关系没有时刻表，无法计算可靠的乘车、候车时间。'}
    return estimated_journey(network,origin,destination)
