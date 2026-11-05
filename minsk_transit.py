"""Minsk transport relations fetched by identity from the public OSM API."""
import concurrent.futures
import json
import time
from pathlib import Path

NAMES={'minsk','минск','мінск','明斯克'}
CONFIG={'metro':('地铁', 'subway', [7734077,7734078,11845129]),
        'tram':('有轨电车', 'tram', [295202]),
        'trolleybus':('无轨电车', 'trolleybus', [295204])}


def sources(code, city):
    if code!='BY' or city.strip().casefold() not in NAMES:return []
    return [{'id':'osm-minsk-'+key,'name':'OpenStreetMap · 明斯克'+label,
             'kind':'osm','provider':'OpenStreetMap 社区','country_code':'BY','country':'白俄罗斯','city':city,
             'license':'ODbL','auth_required':False,'url':None,'rt':None,
             'registries':['OpenStreetMap'],'match_basis':'明斯克交通网络关系标识',
             'types':['真实线路几何','站点名称（不含时刻表）'],
             'updated':'OSM公开API；24小时缓存','coverage':'明斯克'+label+'网络，以已映射线路为准',
             'coverage_warning':'三个选项来自同一OSM社区，按交通类型拆分；不包含静态时刻表或实时到站，不保证全网已完整收录。',
             'bbox':[27.3,53.7,27.9,54.1],'route_modes':[mode],
             'minsk_api':key,'featured':True,'default_route_groups':key!='metro'}
            for key,(label,mode,roots) in CONFIG.items()]


def read_network(source, directory, fetch, force=False, *, network_config=None):
    key=source.get('minsk_api') or source.get('identity_api')
    label,mode,roots=network_config or CONFIG[key]
    directory=Path(directory);cache=directory/f"osm-{source['id']}.json"
    previous=None
    try:
        previous=json.loads(cache.read_text(encoding='utf-8'))
        if previous.get('source_id')!=source['id'] or previous.get('parser_version')!=1:previous=None
        if previous and not force and time.time()-previous['retrieved_at']<86400:return previous['data']
    except (OSError,ValueError,KeyError,TypeError):pass
    resources=directory/'source-cache'/('zhlobin-osm' if network_config else 'minsk-osm');resources.mkdir(parents=True,exist_ok=True)
    def download(identifier):
        path=resources/f'{identifier}.json'
        try:
            if not force and time.time()-path.stat().st_mtime<86400:return json.loads(path.read_text(encoding='utf-8'))
        except (OSError,ValueError):pass
        url=f'https://api.openstreetmap.org/api/0.6/relation/{identifier}/full.json'
        for attempt in range(2):
            try:
                payload,_=fetch(url,timeout=25,max_bytes=8_000_000)
                result=json.loads(payload)
                if not any(e.get('type')=='relation' and e.get('id')==identifier for e in result.get('elements',[])):raise ValueError('缺少请求关系')
                temp=path.with_suffix('.tmp');temp.write_text(json.dumps(result,ensure_ascii=False),encoding='utf-8');temp.replace(path)
                return result
            except (OSError,ValueError):
                if attempt:raise
    pending=set(roots);visited=set();objects={};routes={};failures=[]
    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            while pending:
                batch=sorted(pending-visited);pending=set()
                if not batch:break
                if len(visited)+len(batch)>350:raise ValueError('明斯克网络关系数量异常')
                futures={i:pool.submit(download,i) for i in batch}
                for identifier,future in futures.items():
                    visited.add(identifier)
                    try:
                        result=future.result()
                        relation=next(e for e in result['elements'] if e.get('type')=='relation' and e['id']==identifier)
                        tags=relation.get('tags',{})
                        for element in result['elements']:objects[(element['type'],element['id'])]=element
                        if tags.get('type')=='route' and tags.get('route')==mode:
                            if any(tags.get(k) in ('proposed','planned','construction','disused','abandoned') for k in ('state','status')):continue
                            routes[identifier]=relation
                        elif tags.get('type') in ('network','route_master'):
                            if identifier in roots:
                                if key=='metro' and tags.get('route_master')!='subway':raise ValueError('地铁关系身份已变化')
                                if key!='metro' and not ('Мінск' in tags.get('name','') or 'Минск' in tags.get('name','')):raise ValueError('交通网络不属于明斯克')
                            pending.update(m['ref'] for m in relation.get('members',[]) if m['type']=='relation')
                        else:raise ValueError('关系类型或交通类型不符')
                    except (OSError,ValueError,KeyError,TypeError,StopIteration) as exc:
                        failures.append({'relation_id':identifier,'error':str(exc)})
        if key=='metro' and failures:raise ValueError('地铁方向不完整，保留上次地图')
        elements=[];used_nodes={}
        for identifier,relation in routes.items():
            relation={**relation,'members':[dict(m) for m in relation['members']]}
            for member in relation['members']:
                if member['type']=='node':
                    node=objects.get(('node',member['ref']))
                    if node:
                        member.update(lat=node['lat'],lon=node['lon'],tags=node.get('tags',{}));used_nodes[node['id']]=node
                elif member['type']=='way':
                    way=objects.get(('way',member['ref']))
                    if way:
                        member['geometry']=[{'lon':objects[('node',i)]['lon'],'lat':objects[('node',i)]['lat']} for i in way['nodes'] if ('node',i) in objects]
                        if len(member['geometry'])!=len(way['nodes']):member['geometry']=[]
            actual=[m for m in relation['members'] if m['type']=='node' and str(m.get('role','')).startswith(('stop','platform')) and 'lon' in m]
            west,south,east,north=source['bbox'] if network_config else (26.8,53.4,28.3,54.3)
            within=[west<m['lon']<east and south<m['lat']<north for m in actual]
            matches=any(within) if source.get('cross_region') else bool(within) and all(within)
            if not actual or not matches:
                failures.append({'relation_id':identifier,'error':'站点缺失或不在所选地区'});continue
            elements.append(relation)
        if not elements:raise ValueError('未取得可绘制的所选地区交通线路')
        if key=='metro' and len(elements)!=6:raise ValueError('地铁双向关系不完整')
        data={'elements':[*elements,*used_nodes.values()],'import_failures':failures}
        record={'source_id':source['id'],'city':source['city'],'parser_version':1,'retrieved_at':time.time(),'data':data}
        temp=cache.with_suffix('.tmp');temp.write_text(json.dumps(record,ensure_ascii=False),encoding='utf-8');temp.replace(cache)
        return data
    except (OSError,ValueError,KeyError,TypeError):
        if previous and not force:return {**previous['data'],'cache_warning':'更新暂不可用，使用上次成功取得的OSM网络。'}
        raise


def annotate(network, raw):
    tags={str(r['id']):r.get('tags',{}) for r in raw.get('elements',[]) if r['type']=='relation'}
    for line in network['lines']:
        row=tags.get(line['id'],{});ref=row.get('ref')
        line.setdefault('route_id',line['id'])
        if ref:
            group='minsk-'+str(row.get('route'))+'-'+ref
            line['route_id']=group;line['color_group_id']=group;line['physical_line_id']=group
    failures=raw.get('import_failures',[])
    network['source']['coverage_warning']+=f' 本次未导入 {len(failures)} 个失效或不符合条件的关系。' if failures else ''
    if raw.get('cache_warning'):network['source']['coverage_warning']+=' '+raw['cache_warning']
    network['source_import_failures']=failures
    return network
