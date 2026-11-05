"""Paris railway geometry from the Île-de-France Mobilités public line traces."""

import json
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path


TRACE_URL = ('https://data.iledefrance-mobilites.fr/api/explore/v2.1/catalog/'
             'datasets/traces-des-lignes-de-transport-en-commun-idfm/records')
SOURCE_URL = ('https://data.iledefrance-mobilites.fr/explore/dataset/'
              'traces-des-lignes-de-transport-en-commun-idfm/')
RAIL_ROUTES = {
    'A': 'IDFM:C01742', 'B': 'IDFM:C01743', 'C': 'IDFM:C01727',
    'D': 'IDFM:C01728', 'E': 'IDFM:C01729', 'H': 'IDFM:C01737',
    'J': 'IDFM:C01739', 'K': 'IDFM:C01738', 'L': 'IDFM:C01740',
    'N': 'IDFM:C01736', 'P': 'IDFM:C01730', 'R': 'IDFM:C01731',
    'U': 'IDFM:C01741',
}


def is_paris_transilien(source, region):
    city = (region.get('directory_city') or region.get('city') or '').split(' · ')[0]
    return (source.get('id') == 'catalog-tdg-67595'
            and region.get('country_code') == 'FR'
            and city.casefold() in ('paris', 'parigi', '巴黎'))


def refresh_traces(data_dir: Path):
    """Download official geographic route shapes once for local reuse."""
    def fetch(item):
        name, route_id = item
        params = urllib.parse.urlencode({'where': "route_id='" + route_id + "'", 'limit': 1})
        request = urllib.request.Request(TRACE_URL + '?' + params,
                                         headers={'User-Agent': 'TransitDataLab/1.0'})
        with urllib.request.urlopen(request, timeout=40) as response:
            rows = json.load(response).get('results') or []
        if not rows or rows[0].get('route_id') != route_id:
            raise ValueError(f'{name}: official trace unavailable')
        geometry = (rows[0].get('shape') or {}).get('geometry') or {}
        if geometry.get('type') == 'LineString':
            paths = [geometry.get('coordinates') or []]
        elif geometry.get('type') == 'MultiLineString':
            paths = geometry.get('coordinates') or []
        else:
            raise ValueError(f'{name}: unsupported geometry')
        clean = []
        for path in paths:
            points = [[float(lon), float(lat)] for lon, lat in path
                      if -180 <= float(lon) <= 180 and -90 <= float(lat) <= 90]
            if len(points) > 1:
                clean.append(points)
        if not clean:
            raise ValueError(f'{name}: empty geometry')
        return route_id, clean

    traces = {}
    errors = []
    with ThreadPoolExecutor(max_workers=4) as executor:
        tasks = [executor.submit(fetch, item) for item in RAIL_ROUTES.items()]
        for task in as_completed(tasks):
            try:
                route_id, paths = task.result()
                traces[route_id] = paths
            except Exception as exc:
                errors.append(str(exc))
    if not traces:
        raise ValueError('No official Paris line traces could be downloaded: ' + '; '.join(errors))
    target = Path(data_dir) / 'paris-idfm-traces.json'
    temporary = target.with_suffix('.tmp')
    temporary.write_text(json.dumps({'source_url': SOURCE_URL, 'traces': traces},
                                    ensure_ascii=False), encoding='utf-8')
    temporary.replace(target)
    return len(traces), errors


def describe_network(network, data_dir):
    source = network.get('source') or {}
    region = network.get('region') or {}
    if not is_paris_transilien(source, region):
        return network
    try:
        traces = json.loads((Path(data_dir) / 'paris-idfm-traces.json').read_text(
            encoding='utf-8')).get('traces') or {}
    except (OSError, ValueError):
        traces = {}
    representatives = {}
    for line in network.get('lines') or []:
        line['suppress_stop_chords'] = True
        route_id = line.get('route_id')
        if str(line.get('route_type')) != '2' or route_id not in traces:
            continue
        score = (sum(not stop.get('is_shape_point') for stop in line.get('stations') or [])
                 + int(line.get('trip_count') or 0) / 1000)
        if route_id not in representatives or score > representatives[route_id][0]:
            representatives[route_id] = score, line
    for route_id, (_, line) in representatives.items():
        line['geometry_paths'] = traces[route_id]
        line['suppress_stop_chords'] = False
    source['paris_rail_overview'] = True
    source['background_city_only'] = True
    source['coverage_warning'] = (
        'Transilien 数据包主要是 RER 和郊区铁路，并非巴黎地铁全网。'
        f'已为 {len(representatives)} 条铁路补充 IDFM 官方线路轨迹；'
        '缺少轨迹的服务只显示站点，不再用站间直线冒充轨道。')
    if representatives:
        source['geometry_attribution'] = 'Île-de-France Mobilités · 公共交通线路轨迹'
        source['geometry_source_url'] = SOURCE_URL
    return network
