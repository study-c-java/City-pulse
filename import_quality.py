"""Explain import decisions; stream full evidence separately from map data."""
import json
import math
import re
import threading
import uuid
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from collections import Counter
from storage_maintenance import LIMITS, storage_guard

REPORT_LOCK=threading.RLock()
CATEGORIES={'missing_fields','duplicate','out_of_order','unmatched'}


class QualityImportError(ValueError):
    def __init__(self,message,report):
        super().__init__(message)
        self.report=report


class SourceRow(dict):
    pass


class DeferredStopTime:
    """Small original-field reference, retained until a whole trip is accepted."""
    __slots__=('table','row_number','outcome','route_id','values')
    fields=('trip_id','stop_id','stop_sequence','arrival_time','departure_time')
    def __init__(self,row):
        self.table=row.table;self.row_number=row.row_number;self.outcome=None;self.route_id=row.route_id
        self.values=tuple(row.get(key) for key in self.fields)
    def get(self,key,default=None):return self.values[self.fields.index(key)] if key in self.fields else default
    def __contains__(self,key):return key in self.fields
    def __getitem__(self,key):return self.values[self.fields.index(key)]


def counter():return {'raw':0,'valid':0,'discarded':0,'ignored':0,'missing_fields':0,'duplicate':0,'out_of_order':0,'unmatched':0}


def health_counts(value):
    attempted=value.get('raw',0)-value.get('ignored',0)
    accepted=value.get('valid',0);missing=value.get('missing_fields',0)
    return {**value,'attempted':attempted,'accepted':accepted,'stale':0,'source_error':0,'discard_rate':value.get('discarded',0)/attempted if attempted else None,
            **{key:value.get(key,0) for key in CATEGORIES},
            'success_rate':accepted/attempted if attempted else None,
            'matched_rate':None,'stale_rate':None,
            'duplicate_rate':value.get('duplicate',0)/attempted if attempted else None,
            'out_of_order_rate':value.get('out_of_order',0)/attempted if attempted else None,
            'missing_fields_rate':missing/attempted if attempted else None}


class ImportAudit:
    def __init__(self,data_dir,source,region):
        self.root=Path(data_dir)/'quality';self.root.mkdir(parents=True,exist_ok=True)
        self.id=uuid.uuid4().hex
        self.sample_groups=Counter();self.sample_levels=Counter()
        self.tables={};self.scopes={};self.notices={};self.inventory=[];self.finished=False
        self.source={key:source.get(key) for key in ('id','kind','name','provider')}
        self.region=dict(region);self.sha256=None
        self.started=datetime.now(timezone.utc).isoformat(timespec='seconds')
        self.stream=(self.root/(self.id+'.jsonl.tmp')).open('w',encoding='utf-8')

    def observe(self,table,value,row_number):
        row=SourceRow(value);row.table=table;row.row_number=row_number;row.outcome=None
        row.route_id=str(value.get('route_id') or value.get('line_id') or '')
        self.tables.setdefault(table,counter())['raw']+=1
        return row

    def table(self,name):self.tables.setdefault(name,counter())

    def defer_stop_time(self,row):return DeferredStopTime(row)

    def issue(self,code,message,row=None,*,severity='WARNING',action='retained',category='',details=None,table='',route_id=''):
        table=row.table if row is not None else table
        route_id=row.route_id if row is not None else route_id
        key=(code,table,severity,action,category,route_id)
        if key not in self.notices:
            self.notices[key]={'code':code,'table':table,'severity':severity,'action':action,'category':category,'route_id':route_id,'message':message,'count':0}
        self.notices[key]['count']+=1
        sample_key=(code,table,severity,action,category,route_id)
        if self.sample_groups[sample_key]>=50 or self.sample_levels[severity]>=LIMITS.get(severity,500):return
        self.sample_groups[sample_key]+=1;self.sample_levels[severity]+=1
        record_id=''
        if row is not None:
            record_id=next((str(row.get(k)) for k in ('trip_id','stop_id','route_id','service_id','shape_id','id','ref') if row.get(k) is not None),'')
        fields=('trip_id','stop_id','route_id','service_id','shape_id','shape_pt_sequence','shape_pt_lat','shape_pt_lon','shape_dist_traveled','id','ref','name','stop_name','stop_sequence','stop_lat','stop_lon','lat','lon','arrival_time','departure_time','start_time','end_time','date','travel_time_seconds','from_stop_id','to_stop_id','parent_station','direction_id','agency_timezone')
        evidence={k:str(row[k])[:500] for k in fields if row is not None and k in row}
        for key,value in (details or {}).items():evidence[str(key)[:100]]=str(value)[:500]
        entry={'code':code,'table':table,'severity':severity,'action':action,'category':category,'route_id':route_id,'row_number':row.row_number if row is not None else None,'record_id':record_id,'message':message,'evidence':evidence}
        self.stream.write(json.dumps(entry,ensure_ascii=False)+'\n')

    def _decide(self,row,outcome,category=''):
        if row.outcome is not None:raise ValueError('导入记录被重复计数')
        row.outcome=outcome
        self.tables[row.table][outcome]+=1
        if outcome=='discarded' and category in CATEGORIES:self.tables[row.table][category]+=1
        if row.route_id:
            scope=self.scopes.setdefault(row.route_id,{'name':row.route_id,'tables':{}})
            stats=scope['tables'].setdefault(row.table,counter());stats['raw']+=1;stats[outcome]+=1
            if outcome=='discarded' and category in CATEGORIES:stats[category]+=1

    def keep(self,row):self._decide(row,'valid')

    def drop(self,row,code,message,category='unmatched',details=None):
        self._decide(row,'discarded',category)
        self.issue(code,message,row,severity='ERROR',action='discarded',category=category,details=details)

    def ignore(self,row,code,message):
        self._decide(row,'ignored')
        self.issue(code,message,row,severity='INFO',action='ignored')

    def scope_name(self,route_id,name):
        self.scopes.setdefault(str(route_id),{'name':str(route_id),'tables':{}})['name']=name

    def finish(self,status='success',error=''):
        if self.finished:return self.report
        self.finished=True
        if error:self.issue('import_failed',error,severity='ERROR',action='import_failed')
        self.stream.close();(self.root/(self.id+'.jsonl.tmp')).replace(self.root/(self.id+'.jsonl'))
        for stats in self.tables.values():stats['unprocessed']=max(0,stats['raw']-stats['valid']-stats['discarded']-stats['ignored'])
        totals={key:sum(table.get(key,0) for table in self.tables.values()) for key in (*counter(),'unprocessed')}
        notices=list(self.notices.values())
        self.report={'schema_version':1,'id':self.id,'source':self.source,'region':self.region,'created_at':self.started,'completed_at':datetime.now(timezone.utc).isoformat(timespec='seconds'),'status':status,'error':error,'feed_sha256':self.sha256,'tables':self.tables,'totals':totals,'scopes':self.scopes,'notices':notices,'issue_count':sum(n['count'] for n in notices),'inventory':self.inventory,'validator':{'name':'项目导入规则','version':'1','standard_compliance':False},'definition':'原始数量为本项目实际读取的表记录；原始 = 有效 + 丢弃 + 未使用 + 未完成。有效表示解析器保留，不代表完全符合 GTFS 规范；警告数与丢弃数分别计数。未读取文件单列，线路范围仅包括能归属该线路的记录，不应相加作为全网总数。'}
        self.report['detail_policy']={'version':1,'sampled':True,'retained':sum(self.sample_levels.values()),'per_group_limit':50,'note':'完整计数保留；明细仅保存分类示例，最多 2000 条。'}
        path=self.root/(self.id+'.json');temp=path.with_suffix('.tmp');temp.write_text(json.dumps(self.report,ensure_ascii=False),encoding='utf-8');temp.replace(path)
        return self.report


def read_report(data_dir,report_id):
    if not re.fullmatch(r'[0-9a-f]{32}',report_id or ''):raise ValueError('质量报告标识无效')
    try:return json.loads((Path(data_dir)/'quality'/(report_id+'.json')).read_text(encoding='utf-8'))
    except (OSError,ValueError):raise ValueError('未找到质量报告')


def report_stats(report,route_id=''):
    tables=report.get('scopes',{}).get(route_id,{}).get('tables',{}) if route_id else report['tables']
    return {key:sum(table.get(key,0) for table in tables.values()) for key in (*counter(),'unprocessed')}


def report_issues(data_dir,report_id,*,code='',table='',route_id='',severity='',offset=0,limit=50):
    report=read_report(data_dir,report_id)
    limit=max(1,min(100,int(limit)));offset=max(0,int(offset))
    def matches(item):return all(not value or item.get(key)==value for key,value in (('code',code),('table',table),('route_id',route_id),('severity',severity)))
    total=sum(n['count'] for n in report['notices'] if matches(n));items=[];seen=0
    detail=Path(data_dir)/'quality'/(report_id+'.jsonl')
    if not detail.is_file():return {'id':report_id,'items':[],'total':0,'observed_total':total,'sampled':True,'offset':offset,'limit':limit}
    with detail.open(encoding='utf-8') as stream:
        for line in stream:
            item=json.loads(line)
            if not matches(item):continue
            if offset<=seen<offset+limit:items.append(item)
            seen+=1
            # Read the bounded sample file to count real pages, not the full audit total.
    return {'id':report_id,'items':items,'total':seen,'observed_total':total,'sampled':bool(report.get('detail_policy',{}).get('sampled')),'offset':offset,'limit':limit}


def finite_coordinates(lat,lon):
    try:return math.isfinite(float(lat)) and math.isfinite(float(lon)) and -90<=float(lat)<=90 and -180<=float(lon)<=180
    except (TypeError,ValueError):return False


@storage_guard
def attach_canonical_report(data_dir,report_id,payload,feed_sha256):
    """Keep external validation independent from parser discard statistics."""
    with REPORT_LOCK:
        report=read_report(data_dir,report_id)
        if report['source'].get('kind')!='gtfs':raise ValueError('只支持为 GTFS 导入报告附加标准校验结果')
        if not isinstance(payload,dict) or not isinstance(payload.get('notices'),list):raise ValueError('请提供 Canonical GTFS Validator 的 report.json')
        if not feed_sha256 or feed_sha256!=report.get('feed_sha256'):raise ValueError('请填写本次 GTFS 数据包的 SHA-256，绑定对应报告')
        groups=[]
        for notice in payload['notices']:
            if not isinstance(notice,dict) or notice.get('severity') not in ('ERROR','WARNING','INFO') or not isinstance(notice.get('code'),str):raise ValueError('标准报告中的 notice 格式无效')
            samples=notice.get('sampleNotices') or []
            if not isinstance(samples,list) or not all(isinstance(item,dict) for item in samples):raise ValueError('标准报告中的示例格式无效')
            count=notice.get('totalNotices',len(samples))
            if not isinstance(count,int) or isinstance(count,bool) or count<len(samples):raise ValueError('标准报告中的异常数量无效')
            groups.append({'code':notice['code'],'severity':notice['severity'],'count':count,'samples':samples[:50]})
        metadata=payload.get('summary') or payload.get('metadata') or {}
        if not isinstance(metadata,dict):metadata={}
        report['external_validation']={'name':'Canonical GTFS Schedule Validator','attached_at':datetime.now(timezone.utc).isoformat(timespec='seconds'),'binding':'用户确认的数据包 SHA-256；未自动运行校验器，也未独立核验报告来源','feed_sha256':feed_sha256,'notices':groups,'metadata':{key:str(metadata[key])[:200] for key in ('validatorVersion','validatedAt','dateForValidation') if key in metadata}}
        path=Path(data_dir)/'quality'/(report_id+'.json');temp=path.with_suffix('.tmp');temp.write_text(json.dumps(report,ensure_ascii=False),encoding='utf-8');temp.replace(path)
        return report
