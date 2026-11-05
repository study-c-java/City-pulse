"""Sarajevo tram stop patterns from the Sarajevo Canton public transport portal."""

import concurrent.futures
import json
import math
import time
import unicodedata
from pathlib import Path


BASE = 'https://javniprevozks.ba/api/public/lines'
CITY_NAMES = {'sarajevo', 'sarajewo', '萨拉热窝', '薩拉熱窩'}
BOUNDS = [18.24, 43.76, 18.48, 43.91]


def is_city(code, city):
    return code == 'BA' and city.strip().casefold() in CITY_NAMES


def sources(code, city):
    if not is_city(code, city):
        return []
    return [{
        'id': 'sarajevo-ks-tram', 'name': 'Sarajevo Canton · 官方有轨电车线路与站点',
        'provider': 'Javni prevoz KS / Sarajevo Canton', 'kind': 'sarajevo_ks',
        'country_code': 'BA', 'country': '波斯尼亚和黑塞哥维那', 'city': city,
        'license': '来源网站未标注再利用许可', 'auth_required': False,
        'url': BASE + '/list?vehicleTypeIds=4', 'rt': None,
        'registries': ['Javni prevoz KS'], 'match_basis': 'Sarajevo Canton 市内专用来源',
        'types': ['有轨电车线路', '官方站名与坐标', '无时刻表'],
        'updated': '导入时读取公开 API；24 小时缓存',
        'coverage': 'Sarajevo 有轨电车走廊；仅保留官方 API 返回的线路与站点',
        'coverage_warning': '该接口未公开轨道几何或站点顺序；地图按走廊位置连接站点，仅供概览，不代表真实轨道走向，也不提供时刻表。',
        'bbox': BOUNDS[:], 'featured': True,
    }]


def _key(value):
    return ''.join(char for char in unicodedata.normalize('NFKD', str(value).casefold())
                   if not unicodedata.combining(char) and char.isalnum())


def _json(fetch, url):
    payload, _ = fetch(url, timeout=18, max_bytes=2_000_000)
    return json.loads(payload)


def _start_stop(stations, terminus):
    target = _key(terminus)
    matched = [stop for stop in stations if target and (target in _key(stop['name']) or _key(stop['name']) in target)]
    if not matched:
        return None
    return min(matched, key=lambda stop: len(_key(stop['name'])) - len(target))


def _ordered_stops(stations, name):
    """The public station endpoint is alphabetic, so follow the tram corridor."""
    endpoints = [part.strip() for part in name.split(' - ', 1)]
    first = _start_stop(stations, endpoints[0]) if len(endpoints) == 2 else None
    last = _start_stop(stations, endpoints[1]) if len(endpoints) == 2 else None
    direction = -1 if first and last and first['lon'] > last['lon'] else 1
    if first is None and last is None:
        direction = -1  # The main Sarajevo tram corridor runs east to west.
    elif first is None:
        direction = 1 if last['lon'] > sum(s['lon'] for s in stations) / len(stations) else -1
    if len(endpoints) == 2 and 'hrasnica' in _key(endpoints[1]) and direction == -1:
        # The Hrasnica extension turns south after Ilidža. Longitude alone
        # would jump across the branch and put Hrasnica in the middle.
        corridor = [stop for stop in stations if stop['lat'] >= 43.83]
        extension = [stop for stop in stations if stop['lat'] < 43.83]
        return (sorted(corridor, key=lambda stop: -stop['lon']) +
                sorted(extension, key=lambda stop: -stop['lat']))
    return sorted(stations, key=lambda stop: (direction * stop['lon'], direction * stop['lat']))


def import_network(source, directory, fetch, now, force=False):
    cache = Path(directory) / 'source-cache' / 'sarajevo-ks-tram.json'
    try:
        saved = json.loads(cache.read_text(encoding='utf-8'))
        if not force and saved.get('version') == 2 and time.time() - saved['fetched_at'] < 86400:
            network = saved['network']
            network['imported_at'] = now()
            return network
    except (OSError, ValueError, KeyError, TypeError):
        saved = None

    try:
        catalog = _json(fetch, source['url'])
        if not isinstance(catalog, list):
            raise ValueError('官方线路接口没有返回线路列表')

        def get_line(item):
            line_id = int(item['id'])
            directions = _json(fetch, f'{BASE}/line/{line_id}/directions/list')
            if not isinstance(directions, list) or not directions:
                return None
            # Direction names and station lists belong to the same public API.
            direction = next((d for d in directions if _key(d.get('name')) == _key(item.get('name'))), directions[0])
            stops = _json(fetch, f"{BASE}/terminus-line/{int(direction['terminus_line_id'])}/stations-with-distance/list/0/0")
            if not isinstance(stops, list):
                return None
            stations = []
            for stop in stops:
                try:
                    lat, lon = float(stop['latitude']), float(stop['longitude'])
                    if not (BOUNDS[0] <= lon <= BOUNDS[2] and BOUNDS[1] <= lat <= BOUNDS[3]):
                        continue
                    if not math.isfinite(lat) or not math.isfinite(lon):
                        continue
                    stations.append({'id': str(stop['id']), 'name': stop.get('name') or str(stop['id']),
                                     'lat': lat, 'lon': lon})
                except (KeyError, ValueError, TypeError):
                    continue
            if len(stations) < 2:
                return None
            stations = _ordered_stops(stations, direction.get('name') or item.get('name') or '')
            ref = str(item.get('code') or line_id).strip()
            return {'id': f'ks-tram-{line_id}', 'route_id': f'ks-tram-{line_id}',
                    'name': f"{ref} · {item.get('name') or direction.get('name') or '有轨电车'}",
                    'short_name': ref, 'color': '#c62828', 'transport_mode': 'tram',
                    'route_type': '0', 'stations': stations, 'is_loop': False,
                    'geometry_source': 'official_stop_coordinates_approximate_order'}

        with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
            lines = [line for line in pool.map(get_line, catalog) if line]
        if len(lines) < 3 or sum(len(line['stations']) for line in lines) < 20:
            raise ValueError('Sarajevo 官方有轨电车接口返回的有效线路或站点不足，原地图已保留。')
        if len(lines) < len(catalog):
            source = {**source, 'coverage_warning': source['coverage_warning'] +
                      f' 官方目录列出 {len(catalog)} 条线路，其中 {len(lines)} 条返回了可绘制站点。'}
        coords = [station for line in lines for station in line['stations']]
        network = {'region': {'country': source['country'], 'country_code': 'BA', 'city': source['city'],
                              'bounds': [min(s['lon'] for s in coords), min(s['lat'] for s in coords),
                                         max(s['lon'] for s in coords), max(s['lat'] for s in coords)]},
                   'source': source, 'lines': lines, 'translations': {}, 'imported_at': now(),
                   'data_capabilities': ['官方线路名称', '官方站名与坐标', '站点间概览连线'],
                   'realtime': {'available': False, 'message': '此公开接口不提供可用于本地图的时刻表或真实轨道几何。'}}
        cache.parent.mkdir(parents=True, exist_ok=True)
        temp = cache.with_suffix('.tmp')
        temp.write_text(json.dumps({'version': 2, 'fetched_at': time.time(), 'network': network}, ensure_ascii=False), encoding='utf-8')
        temp.replace(cache)
        return network
    except (OSError, ValueError, KeyError, TypeError) as exc:
        if saved and not force:
            network = saved['network']
            network['source']['coverage_warning'] += ' 当前更新失败，使用上次成功导入的缓存。'
            network['imported_at'] = now()
            return network
        raise ValueError(f'Sarajevo 官方有轨电车数据暂时无法导入：{exc}') from exc
