"""Capital-area land/coastline context for Reykjavik's neighbouring bus routes."""
import copy
import json
import math
import time
import urllib.parse

BOUNDS = [-22.08, 63.97, -21.38, 64.33]
LAND = 'https://lukrgatt.reykjavik.is/server/rest/services/OpinGognGrunngogn/Strond_flakar/FeatureServer/0'
MUNICIPAL = 'https://borgarvefsja.reykjavik.is/arcgis/rest/services/Borgarvefsja/Borgarvefsja/MapServer/15'
NAMES = {'1000': 'Kópavogur', '1100': 'Seltjarnarnes', '1300': 'Garðabær',
         '1400': 'Hafnarfjörður', '1604': 'Mosfellsbær'}


def matches(code, city):
    return code == 'IS' and str(city).split(' · ')[0].strip().casefold() in {'reykjavik', 'reykjavík', '雷克雅未克'}


def simplify(ring):
    if len(ring) < 8:
        return ring
    cosine = math.cos(math.radians(ring[0][1]))
    points = [(p[0] * 111320 * cosine, p[1] * 111320) for p in ring]
    keep, pending = {0, len(ring) - 1}, [(0, len(ring) - 1)]
    while pending:
        start, end = pending.pop()
        ax, ay = points[start]
        bx, by = points[end]
        dx, dy = bx - ax, by - ay
        denominator = dx * dx + dy * dy
        worst, index = 9, None
        for i in range(start + 1, end):
            px, py = points[i]
            t = max(0, min(1, ((px-ax)*dx+(py-ay)*dy)/denominator)) if denominator else 0
            distance = (px-ax-t*dx)**2 + (py-ay-t*dy)**2
            if distance > worst:
                worst, index = distance, i
        if index is not None:
            keep.add(index)
            pending.extend(((start, index), (index, end)))
    result = [ring[i] for i in sorted(keep)]
    return result if len(result) >= 4 else ring


def geometry(value):
    result = copy.deepcopy(value)
    if result['type'] == 'Polygon':
        result['coordinates'] = [simplify(ring) for ring in result['coordinates']]
    elif result['type'] == 'MultiPolygon':
        result['coordinates'] = [[simplify(ring) for ring in poly] for poly in result['coordinates']]
    else:
        raise ValueError('首都地区背景不是面几何')
    return result


def outline(fetch, directory, city):
    if not matches('IS', city):
        return None
    def read(name, base, where):
        path = directory / name
        cached = None
        try:
            cached = json.loads(path.read_text(encoding='utf-8'))
            if not cached.get('features') or cached.get('exceededTransferLimit'):
                cached = None
            if cached and time.time() - path.stat().st_mtime < 30 * 86400:
                return cached
        except (OSError, ValueError):
            pass
        url = base + '/query?' + urllib.parse.urlencode({
            'where': where, 'outFields': '*', 'outSR': 4326, 'f': 'geojson', 'returnGeometry': 'true'})
        try:
            payload, _ = fetch(url, timeout=35, max_bytes=26_000_000)
            data = json.loads(payload)
            if not data.get('features') or data.get('exceededTransferLimit'):
                raise ValueError('官方地理服务没有返回完整数据')
            temporary = path.with_name(path.name + '.' + str(time.time_ns()) + '.tmp')
            temporary.write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
            temporary.replace(path)
            return data
        except (OSError, ValueError):
            if cached:
                return cached
            raise
    land = read('reykjavik-land.json', LAND, '1=1')
    municipalities = read('reykjavik-capital-municipalities.json', MUNICIPAL,
                          "SVF IN ('0000','1000','1100','1300','1400','1604')")
    seed = json.loads((directory / 'reykjavik-districts-osm.json').read_text(encoding='utf-8'))
    features = []
    for feature in land['features']:
        if str(feature['properties'].get('TEGUND')) not in ('3', '4', '5'):
            continue
        features.append({'type': 'Feature', 'id': 'capital-land-' + str(feature['properties']['OBJECTID']),
                         'properties': {'background_land': True, 'name': ''}, 'geometry': geometry(feature['geometry'])})
    grouped = {code: [] for code in NAMES}
    for feature in municipalities['features']:
        code = str(feature['properties'].get('SVF'))
        if code in grouped:
            shape = geometry(feature['geometry'])
            grouped[code].extend([shape['coordinates']] if shape['type'] == 'Polygon' else shape['coordinates'])
    if not all(grouped.values()):
        raise ValueError('首都地区邻市边界不完整')
    for code, polygons in grouped.items():
        features.append({'type': 'Feature', 'id': 'capital-municipality-' + code,
                         'properties': {'name': NAMES[code], 'capital_municipality': True},
                         'geometry': {'type': 'MultiPolygon', 'coordinates': polygons}})
    features.extend(seed['geojson']['features'])
    return {**seed, 'source': 'reykjavik_capital_gis', 'fetched_at': time.time(), 'partial': False,
            'district_count': 15, 'region_kind': '雷克雅未克分区及周边自治市',
            'geojson': {'type': 'FeatureCollection', 'coordinate_system': 'wgs84',
                        'city_display_bounds': BOUNDS[:], 'features': features},
            'attribution': 'Reykjavíkurborg · LUKR 官方海岸陆地与自治市背景 / © OpenStreetMap contributors · ODbL',
            'source_url': LAND, 'geometry_source_url': LAND,
            'scope_note': '浅蓝为海水，米色为陆地；保留雷克雅未克10个分区，并补充 Kópavogur 等5个邻市。市界外公交不等于线路在海上；海岸线按官方数据绘制。',
            'message': '已加载首都地区真实海岸陆地、雷克雅未克分区和5个相邻自治市。'}


def describe_network(network):
    region = network.get('region') or {}
    if not matches(region.get('country_code'), region.get('directory_city') or region.get('city')):
        return network
    w, s, e, n = BOUNDS
    for line in network.get('lines', []):
        stops = [point for point in line.get('stations', []) if not point.get('is_shape_point')]
        line['capital_bus'] = bool(stops) and all(w <= p['lon'] <= e and s <= p['lat'] <= n for p in stops)
    network['source'] = {**network.get('source', {}), 'background_city_only': True,
                         'default_route_groups': True, 'default_map_view': 'capital-bus',
                         'coverage_warning': '默认展示首都地区公交，包含 Kópavogur、Hafnarfjörður 等邻市。全国班次仍可切换；市界与海岸线分别显示，浅蓝为海水、米色为陆地。'}
    region['selected_city_bounds'] = BOUNDS[:]
    return network
