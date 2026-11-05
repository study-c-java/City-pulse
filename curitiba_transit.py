"""Restore URBS route geometry from the dated public COD/SHP records.

The transformed feed drops COD from shapes and omits trip shape_id. Never
guess a shape identifier: use the original route mapping, then require the
whole ordered stop sequence to follow one unambiguous published path.
"""
from collections import defaultdict
import hashlib
import json
import lzma
import math
import re
import urllib.request


def is_curitiba(source):
    return source.get('id') == 'catalog-mdb-3225' and source.get('country_code') == 'BR'


def describe_source(source):
    if not is_curitiba(source):return source
    return {**source, 'name': 'URBS Curitiba · 公交网络',
            'default_route_groups': True,
            'coverage_warning': '这是公交网络。默认按线路查看，双向和支线归组；全部线路可手动展开。缺少可靠轨迹的服务仅显示真实站点，不用直线补造道路。'}


def describe_network(network):
    if not is_curitiba(network.get('source') or {}):return network
    network['source'] = describe_source(network['source'])
    for line in network.get('lines', []):
        line['color_group_id'] = 'urbs-route-' + line['route_id']
        # Also protect saved networks from the legacy station-to-station fallback.
        line.setdefault('geometry_paths', [])
    missing=sum(not line['geometry_paths'] for line in network.get('lines', []))
    network['source']['coverage_warning']+=f' {missing} 个方向／支线暂缺可确认轨迹。'
    return network


def _distance(a, b):
    return math.hypot((a[0]-b[0])*100500, (a[1]-b[1])*111320)


def _follows(path, stations):
    if _distance(path[0], stations[0]) > 120 or _distance(path[-1], stations[-1]) > 120:
        return False
    previous = 0.0
    for lon, lat in stations:
        best = None
        for index in range(int(previous), len(path)-1):
            a, b = path[index], path[index+1]
            dx, dy = (b[0]-a[0])*100500, (b[1]-a[1])*111320
            px, py = (lon-a[0])*100500, (lat-a[1])*111320
            length = dx*dx+dy*dy
            t = max(0.0, min(1.0, (px*dx+py*dy)/length)) if length else 0.0
            position = index+t
            if position+1e-6 < previous:continue
            distance = math.hypot(px-t*dx, py-t*dy)
            if best is None or distance < best[0]:best = (distance, position)
        if best is None or best[0] > 100:return False
        previous = best[1]
    return True


def restore_geometry(network, rows, data_dir, audit=None):
    if not is_curitiba(network.get('source') or {}):return network
    describe_network(network)
    info = next(iter(rows('feed_info.txt')), {})
    if audit and info:audit.keep(info)
    date = info.get('feed_start_date', '')
    if not re.fullmatch(r'\d{8}', date):return network
    dated = f'{date[:4]}_{date[4:6]}_{date[6:]}'
    url = f'https://dadosabertos.c3sl.ufpr.br/curitibaurbs/{dated}_shapeLinha.json.xz'
    cache = data_dir/'source-cache'/f'curitiba-{dated}-shapeLinha.json'
    try:
        if cache.exists():payload = cache.read_bytes()
        else:
            with urllib.request.urlopen(url, timeout=30) as response:
                compressed = response.read(12_000_001)
            if len(compressed)>12_000_000:raise ValueError('URBS geometry archive exceeds limit')
            decoder = lzma.LZMADecompressor()
            payload = decoder.decompress(compressed, max_length=80_000_001)
            if not decoder.eof or len(payload)>80_000_000:raise ValueError('URBS geometry exceeds limit')
            json.loads(payload)
            cache.parent.mkdir(parents=True, exist_ok=True)
            temp=cache.with_suffix('.tmp');temp.write_bytes(payload);temp.replace(cache)
        records = json.loads(payload)
        if not isinstance(records, list):raise ValueError('URBS geometry is not a record list')
        paths = defaultdict(list); broken = set()
        for row in records:
            key = (str(row['COD']).lstrip('0') or '0', str(row['SHP']))
            try:
                point = [float(str(row['LON']).replace(',', '.')), float(str(row['LAT']).replace(',', '.'))]
                if not all(math.isfinite(v) for v in point) or not (-49.6<point[0]<-48.8 and -26<point[1]<-25):raise ValueError('outside Curitiba')
                paths[key].append(point)
            except (ValueError, TypeError):broken.add(key)
        by_route=defaultdict(list)
        for (route_id, shape_id), path in paths.items():
            if (route_id,shape_id) in broken or len(path)<2:continue
            if any(_distance(a,b)>1500 for a,b in zip(path,path[1:])):continue
            by_route[route_id].append((shape_id,path))
        for line in network['lines']:
            if line['geometry_paths']:continue
            stations=[(s['lon'],s['lat']) for s in line['stations']]
            matches=[(sid,path) for sid,path in by_route[line['route_id']] if _follows(path,stations)]
            # Exact duplicate paths are harmless; different valid branches remain ambiguous.
            unique={tuple(map(tuple,path)):(sid,path) for sid,path in matches}
            if len(unique)!=1:continue
            sid,path=next(iter(unique.values()))
            line.update(geometry_paths=[path], shape_ids=[sid], geometry_source='urbs_dated_route_shape')
        recovered=sum(bool(line.get('geometry_paths')) for line in network['lines'])
        network['source'].update(geometry_url=url,geometry_date=date)
        network['geometry_recovery']={'matched_patterns':recovered,'total_patterns':len(network['lines']),
                                      'sha256':hashlib.sha256(payload).hexdigest(),'url':url}
        if recovered and '线路几何（URBS 原始轨迹）' not in network['data_capabilities']:
            network['data_capabilities'].append('线路几何（URBS 原始轨迹）')
        if audit:audit.issue('urbs_geometry_recovery', '按原始线路编号及完整站序恢复轨迹；不明确的形状不连线',
                              table='external_urbs_shapes', action='retained', details=network['geometry_recovery'])
    except (OSError, ValueError, KeyError, TypeError, lzma.LZMAError) as exc:
        if audit:audit.issue('urbs_geometry_unavailable','URBS 原始轨迹暂不可用；仅保留真实站点',
                              action='unavailable', details={'url':url,'error':str(exc)})
    return describe_network(network)
