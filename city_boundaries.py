"""Cached, asynchronous administrative backgrounds; no transit data is modified."""
from __future__ import annotations

import concurrent.futures
import hashlib
import json
import math
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path
from china_boundaries import china_outline
from bulgaria_boundaries import bulgarian_city_outline
from france_boundaries import french_city_outline
from belarus_boundaries import zhlobin_outline
from minsk_boundaries import minsk_outline
from bermuda_boundaries import hamilton_outline
from skopje_boundaries import skopje_outline
from sarajevo_boundaries import sarajevo_outline
from reykjavik_map import outline as reykjavik_capital_outline
from poland_boundaries import warsaw_outline
from bialystok_boundaries import bialystok_outline
from bydgoszcz_boundaries import bydgoszcz_outline
from elblag_boundaries import elblag_outline
from morocco_boundaries import morocco_outline
from manila_boundaries import manila_outline
from helsinki_boundaries import helsinki_outline
from mikkeli_boundaries import mikkeli_outline
from rovaniemi_boundaries import rovaniemi_outline
from vaasa_boundaries import vaasa_outline
from brazzaville_boundaries import brazzaville_outline
from bogota_boundaries import bogota_outline
from rotterdam_boundaries import rotterdam_outline, is_rotterdam
from podgorica_boundaries import podgorica_outline, is_podgorica
from tegucigalpa_boundaries import tegucigalpa_outline, is_tegucigalpa
from calgary_boundaries import calgary_outline, is_calgary
from charlottetown_boundaries import charlottetown_outline
from fredericton_boundaries import fredericton_outline
from quebec_city_boundaries import quebec_city_outline
from st_johns_boundaries import st_johns_outline
from portugal_boundaries import portugal_outline
from albania_boundaries import vlore_outline
from city_subdivisions import public_city_outline, cached_json, PUBLIC_REGION_KINDS
from global_boundaries import global_districts, global_city_outer, boundary_name_key, known_invalid_boundary, region_kind as boundary_region_kind
from city_map_policy import city_map_policy, city_boundary_names, city_key
from boundary_http import read_url


def inside(point, ring):
    x, y = point
    result = False
    for a, b in zip(ring, ring[1:] + ring[:1]):
        if (a[1] > y) != (b[1] > y) and x < (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]) + a[0]:
            result = not result
    return result


def simplify(ring):
    """Douglas–Peucker in metres, retaining closed rings and their shape."""
    if len(ring) < 8:
        return ring
    cos = math.cos(math.radians(ring[0][1]))
    points = [(p[0] * 111320 * cos, p[1] * 111320) for p in ring]
    keep = {0, len(ring) - 1}
    stack = [(0, len(ring) - 1)]
    while stack:
        start, end = stack.pop()
        ax, ay = points[start]
        bx, by = points[end]
        dx, dy = bx - ax, by - ay
        denom = dx * dx + dy * dy
        distance, index = 0, None
        for i in range(start + 1, end):
            px, py = points[i]
            t = max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / denom)) if denom else 0
            value = (px - ax - t * dx) ** 2 + (py - ay - t * dy) ** 2
            if value > distance:
                distance, index = value, i
        if distance > 35 ** 2 and index is not None:
            keep.add(index)
            stack.extend(((start, index), (index, end)))
    result = [ring[i] for i in sorted(keep)]
    return result if len(result) >= 4 else ring


def join_rings(segments):
    """Join OSM member ways by endpoints; never close missing boundary pieces."""
    segments = [segment for segment in segments if len(segment) > 1]
    ends = {}
    for i, segment in enumerate(segments):
        for point in (segment[0], segment[-1]):
            ends.setdefault(tuple(point), []).append(i)
    unused = set(range(len(segments)))
    rings = []
    while unused:
        index = unused.pop()
        ring = list(segments[index])
        while ring[0] != ring[-1]:
            match = next((i for i in ends.get(tuple(ring[-1]), []) if i in unused), None)
            if match is None:
                break
            unused.remove(match)
            segment = segments[match]
            if segment[0] != ring[-1]:
                segment = segment[::-1]
            ring.extend(segment[1:])
        if len(ring) >= 4 and ring[0] == ring[-1]:
            rings.append(ring)
    return rings


def relation_feature(relation):
    tags = relation.get('tags', {})
    name = tags.get('name:zh-Hans') or tags.get('name:zh') or tags.get('name') or tags.get('name:en')
    if not name:
        return None
    roles = {'outer': [], 'inner': []}
    for member in relation.get('members', []):
        role = member.get('role') or 'outer'
        if member.get('type') != 'way' or role not in roles:
            continue
        coordinates = [[p['lon'], p['lat']] for p in member.get('geometry', []) if p and 'lon' in p and 'lat' in p]
        roles[role].append(coordinates)
    outers = join_rings(roles['outer'])
    holes = join_rings(roles['inner'])
    polygons = [[simplify(ring)] for ring in outers]
    for hole in holes:
        for original, polygon in zip(outers, polygons):
            if inside(hole[0], original):
                polygon.append(simplify(hole))
                break
    if not polygons:
        return None
    return {'type': 'Feature', 'id': f"osm-relation-{relation['id']}",
            'properties': {'name': name, 'local_name': tags.get('name', name), 'admin_level': tags.get('admin_level')},
            'geometry': {'type': 'MultiPolygon', 'coordinates': polygons}}


def way_feature(way):
    tags = way.get('tags', {})
    name = tags.get('name:zh-Hans') or tags.get('name:zh') or tags.get('name') or tags.get('name:en')
    ring = [[p['lon'], p['lat']] for p in way.get('geometry', []) if p and 'lon' in p and 'lat' in p]
    if not name or len(ring) < 4 or ring[0] != ring[-1]:
        return None
    return {'type': 'Feature', 'id': f"osm-way-{way['id']}",
            'properties': {'name': name, 'local_name': tags.get('name', name), 'admin_level': tags.get('admin_level')},
            'geometry': {'type': 'Polygon', 'coordinates': [simplify(ring)]}}


def context_bounds(bounds):
    if not bounds:
        return None
    west, south, east, north = bounds
    dx, dy = max(.02, (east - west) * .15), max(.02, (north - south) * .15)
    return [max(-180, west - dx), max(-90, south - dy), min(180, east + dx), min(90, north + dy)]


def feature_bounds(feature):
    geometry = feature.get('geometry', {})
    polygons = [geometry.get('coordinates', [])] if geometry.get('type') == 'Polygon' else geometry.get('coordinates', [])
    west = south = math.inf
    east = north = -math.inf
    for polygon in polygons:
        for ring in polygon:
            for x, y, *_ in ring:
                west, south, east, north = min(west, x), min(south, y), max(east, x), max(north, y)
    return [west, south, east, north]


def station_coverage(features, points):
    """Check real stops, including polygon holes, rather than overlapping bboxes."""
    if not points:
        return None
    prepared = []
    for feature in features:
        geometry = feature.get('geometry', {})
        polygons = [geometry.get('coordinates', [])] if geometry.get('type') == 'Polygon' else geometry.get('coordinates', []) if geometry.get('type') == 'MultiPolygon' else []
        prepared.append((feature_bounds(feature), polygons))
    covered = 0
    for point in points:
        for box, polygons in prepared:
            if not (box[0] <= point[0] <= box[2] and box[1] <= point[1] <= box[3]):
                continue
            if any(poly and inside(point, poly[0]) and not any(inside(point, hole) for hole in poly[1:]) for poly in polygons):
                covered += 1
                break
    return covered / len(points)


def matched_background(result, points):
    if not result or not points:
        return result
    coverage = station_coverage(result.get('geojson', {}).get('features', []), points)
    return result if coverage else None


def french_network_background(fetch, directory, bounds, points):
    """Acquire genuine communes at the feed's coordinates, including border feeds."""
    # This regional provider is queried geographically, independent of the
    # catalog's country label. A cross-border feed may be listed under CH.
    if not bounds or bounds[2] < -5.5 or bounds[0] > 9.7 or bounds[3] < 41 or bounds[1] > 51.2:
        return None
    candidates = points or [[(bounds[0] + bounds[2]) / 2, (bounds[1] + bounds[3]) / 2]]
    # Spread a bounded number of requests across actual stops, not empty bbox corners.
    ordered = sorted(candidates)
    samples = [ordered[len(ordered) * i // 5] for i in range(5)]
    departments = set()
    deadline = time.monotonic() + 35
    def bounded_fetch(url, **kwargs):
        kwargs['timeout'] = min(kwargs.get('timeout', 25), 8, max(1, deadline - time.monotonic()))
        return fetch(url, **kwargs)
    for lon, lat in dict.fromkeys(map(tuple, samples)):
        if time.monotonic() >= deadline or len(departments) >= 2:
            break
        params = urllib.parse.urlencode({'lon': lon, 'lat': lat, 'fields': 'nom,code,codeDepartement', 'format': 'geojson', 'geometry': 'contour'})
        try:
            data = cached_json(bounded_fetch, directory, 'https://geo.api.gouv.fr/communes?' + params)
            departments.update(f['properties']['codeDepartement'] for f in data.get('features', []) if f.get('properties', {}).get('codeDepartement'))
            # One department is enough for compact city networks. The full
            # department lookup covers neighbouring communes in the same feed.
            if departments and bounds[2] - bounds[0] < .5 and bounds[3] - bounds[1] < .5:
                break
        except (OSError, ValueError, KeyError, TypeError):
            continue
    features = []
    scope = context_bounds(bounds)
    for department in sorted(departments)[:2]:
        if time.monotonic() >= deadline:
            break
        url = 'https://geo.api.gouv.fr/departements/' + urllib.parse.quote(department, safe='') + '/communes?fields=nom,code&format=geojson&geometry=contour'
        try:
            data = cached_json(bounded_fetch, directory, url)
            selected = scoped_result({'geojson': data}, scope)
            for feature in (selected or {}).get('geojson', {}).get('features', []):
                geometry = feature.get('geometry', {})
                if geometry.get('type') not in ('Polygon', 'MultiPolygon'):
                    continue
                polygons = [geometry['coordinates']] if geometry['type'] == 'Polygon' else geometry['coordinates']
                if not all(len(ring) >= 4 and ring[0] == ring[-1] and all(-180 <= p[0] <= 180 and -90 <= p[1] <= 90 for p in ring) for poly in polygons for ring in poly):
                    continue
                props = feature.get('properties', {})
                features.append({'type': 'Feature', 'id': 'fr-commune-' + str(props.get('code')), 'properties': {'name': props.get('nom'), 'admin_level': '8'},
                                 'geometry': {'type': 'MultiPolygon', 'coordinates': [[simplify(ring) for ring in poly] for poly in polygons]}})
        except (OSError, ValueError, KeyError, TypeError):
            continue
    if not features or (points and not station_coverage(features, points)):
        return None
    coverage = station_coverage(features, points) if points else boundary_coverage(features, bounds)
    return {'type': 'FeatureCollection', 'features': features, 'display_bounds': scope, 'partial': coverage < .9,
            'provider': 'fr-geo-api', 'attribution': '法国行政区 API · communes', 'source_url': 'https://geo.api.gouv.fr/decoupage-administratif/communes'}


def contains_bounds(outer, inner):
    return bool(outer and inner and outer[0] <= inner[0] + 1e-7 and outer[1] <= inner[1] + 1e-7
                and outer[2] >= inner[2] - 1e-7 and outer[3] >= inner[3] - 1e-7)


def scoped_result(result, bounds):
    if not result or not result.get('geojson', {}).get('features'):
        return None
    if not bounds:
        return result
    features = []
    for feature in result['geojson']['features']:
        box = feature_bounds(feature)
        if box[0] <= bounds[2] and box[2] >= bounds[0] and box[1] <= bounds[3] and box[3] >= bounds[1]:
            features.append(feature)
    if not features:
        return None
    return {**result, 'geojson': {**result['geojson'], 'features': features, 'display_bounds': bounds}}


def overpass_features(selector, levels, scope, excluded_id=None, deadline=None, directory=None):
    pattern = '|'.join(map(str, levels))
    area_prefix, relation_selector = selector.rsplit(';', 1) if ';' in selector else ('', selector)
    way_selector = relation_selector.replace('relation(', 'way(', 1)
    filters = f'["boundary"="administrative"]["admin_level"~"^({pattern})$"]'
    # Area-scoped queries can need over 32 MiB merely to resolve their area.
    # This is the remote server's work budget; the response remains bounded
    # to 24 MB and the client still enforces its original deadline.
    query = f'[out:json][timeout:16][maxsize:67108864];{area_prefix + ";" if area_prefix else ""}({relation_selector}{filters};{way_selector}{filters};);out body geom;'
    # Cache successful scoped queries, including all returned child levels.
    # A map preview and its imported network can reuse the same real geometry.
    cache_path = None
    cached = None
    if directory:
        # Preserve successful geography caches when only the work budget changes.
        cache_query=query.replace('[maxsize:67108864]','[maxsize:24000000]')
        key = hashlib.sha256(json.dumps(['overpass-v1', cache_query, scope, excluded_id], ensure_ascii=False).encode()).hexdigest()[:24]
        cache_path = Path(directory) / f'overpass-districts-{key}.json'
        try:
            saved = json.loads(cache_path.read_text(encoding='utf-8'))
            if saved.get('type') == 'FeatureCollection' and saved.get('features'):
                cached = saved
                if time.time() - saved.get('fetched_at', 0) < 30 * 86400:
                    return saved['features'], []
        except (OSError, ValueError, TypeError, AttributeError):
            pass
    errors = []
    # Small, bounded boundary queries also fit in a GET. Some networks reject
    # POST requests to public Overpass hosts while their GET endpoint works.
    for endpoint in ('https://overpass.private.coffee/api/interpreter',
                     'https://maps.mail.ru/osm/tools/overpass/api/interpreter',
                     'https://overpass-api.de/api/interpreter'):
        remaining=deadline-time.monotonic() if deadline else 18
        if remaining<2:
            errors.append('行政区查询达到时间上限，可重试补齐。');break
        try:
            raw, _ = read_url(endpoint+'?'+urllib.parse.urlencode({'data': query}),
                              timeout=min(18,remaining), max_bytes=24_000_000)
            payload = json.loads(raw)
            if payload.get('remark'):
                raise ValueError(payload['remark'])
            features = []
            west, south, east, north = scope
            for relation in payload.get('elements', []):
                if relation.get('type') not in ('relation', 'way') or relation.get('type') == 'relation' and relation.get('id') == excluded_id:
                    continue
                feature = relation_feature(relation) if relation['type'] == 'relation' else way_feature(relation)
                if feature:
                    box = feature_bounds(feature)
                    if box[0] <= east and box[2] >= west and box[1] <= north and box[3] >= south:
                        features.append(feature)
            # An unavailable/stale OSM area can produce an empty response on
            # one replica. Ask another replica before giving up on districts.
            if not features:
                errors.append('该区划服务暂未返回内部边界。')
                continue
            if cache_path:
                temporary = cache_path.with_suffix('.tmp-'+str(time.time_ns()))
                try:
                    cache_path.parent.mkdir(parents=True, exist_ok=True)
                    temporary.write_text(json.dumps({'type':'FeatureCollection','features':features,
                        'fetched_at':time.time(),'endpoint':endpoint}, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
                    temporary.replace(cache_path)
                except OSError:
                    pass  # A cache write failure does not erase valid geometry.
                finally:
                    try: temporary.unlink(missing_ok=True)
                    except OSError: pass
            return features, errors
        except (OSError, ValueError) as error:
            errors.append(str(error))
    if cached:
        return cached['features'], [*errors, '区划服务暂不可用，保留之前取得的真实内部边界。']
    return [], errors


def census_background(fetch, bounds):
    """An independent municipal boundary source for US regional bus feeds."""
    source_url = 'https://tigerweb.geo.census.gov/arcgis/rest/services/TIGERweb/Places_CouSub_ConCity_SubMCD/MapServer/4'
    features = []
    partial = False
    for page in range(3):
        params = urllib.parse.urlencode({'f': 'geojson', 'where': '1=1', 'geometry': ','.join(map(str, bounds)),
                                        'geometryType': 'esriGeometryEnvelope', 'inSR': 4326, 'outSR': 4326,
                                        'spatialRel': 'esriSpatialRelIntersects', 'outFields': 'GEOID,BASENAME,NAME',
                                        'returnGeometry': 'true', 'geometryPrecision': 6, 'maxAllowableOffset': .00025,
                                        'orderByFields': 'GEOID', 'resultOffset': page * 100, 'resultRecordCount': 100})
        payload, _ = fetch(source_url + '/query?' + params, timeout=12, max_bytes=12_000_000)
        result = json.loads(payload)
        if result.get('error'):
            raise ValueError(result['error'].get('message', '官方行政区背景暂不可用'))
        if result.get('type') != 'FeatureCollection':
            raise ValueError('官方行政区背景未返回 GeoJSON')
        for feature in result.get('features', []):
            properties = feature.get('properties', {})
            geometry = feature.get('geometry', {})
            name = properties.get('BASENAME') or properties.get('NAME')
            if not name or geometry.get('type') not in ('Polygon', 'MultiPolygon'):
                continue
            box = feature_bounds(feature)
            if not all(math.isfinite(v) for v in box):
                continue
            features.append({'type': 'Feature', 'id': 'census-place-' + str(properties.get('GEOID') or feature.get('id')),
                             'properties': {'name': name, 'local_name': properties.get('NAME') or name, 'admin_level': '8'},
                             'geometry': geometry})
        partial = bool(result.get('exceededTransferLimit') or len(result.get('features', [])) == 100)
        if not partial:
            break
    if not features:
        raise ValueError('线路所在地区暂无官方市镇边界')
    return {'type': 'FeatureCollection', 'features': features, 'display_bounds': bounds,
            'provider': 'census', 'partial': partial, 'attribution': 'U.S. Census Bureau · TIGERweb（2026）', 'source_url': source_url}


def ons_background(fetch, bounds):
    """UK districts selected by the feed's extent, rather than its search city."""
    source = 'https://services1.arcgis.com/ESMARspQHYMw9BZ9/arcgis/rest/services/Local_Authority_Districts_DEC_2025_Boundaries_UK_BGC/FeatureServer/0'
    params = urllib.parse.urlencode({'f': 'geojson', 'where': '1=1', 'geometry': ','.join(map(str, bounds)),
                                    'geometryType': 'esriGeometryEnvelope', 'inSR': 4326, 'outSR': 4326,
                                    'spatialRel': 'esriSpatialRelIntersects', 'outFields': 'LAD25CD,LAD25NM',
                                    'returnGeometry': 'true', 'geometryPrecision': 5, 'maxAllowableOffset': .0005,
                                    'resultRecordCount': 500})
    payload, _ = fetch(source + '/query?' + params, timeout=30, max_bytes=12_000_000)
    result = json.loads(payload)
    if result.get('error') or result.get('type') != 'FeatureCollection':
        raise ValueError('英国官方行政区背景暂不可用')
    features = []
    for feature in result.get('features', []):
        props = feature.get('properties', {})
        if not props.get('LAD25NM') or feature.get('geometry', {}).get('type') not in ('Polygon', 'MultiPolygon'):
            continue
        if not all(math.isfinite(v) for v in feature_bounds(feature)):
            continue
        features.append({**feature, 'id': 'ons-district-' + props['LAD25CD'],
                         'properties': {'name': props['LAD25NM'], 'local_name': props['LAD25NM'], 'admin_level': 'district'}})
    if not features:
        raise ValueError('线路范围内未找到英国行政区背景')
    return {'type': 'FeatureCollection', 'features': features, 'display_bounds': bounds,
            'provider': 'ons', 'partial': bool(result.get('exceededTransferLimit')),
            'attribution': 'Office for National Statistics · OS / ONS（2025）',
            'source_url': 'https://www.data.gov.uk/dataset/e2f256dc-9313-487b-8190-46b0da8c2798/local-authority-districts-december-2025-boundaries-uk-bgc'}


def boundary_coverage(features, bounds):
    """Detect a cached city fragment masquerading as a whole feed background."""
    if not features or not bounds:
        return 0
    polygons = []
    for feature in features:
        geometry = feature.get('geometry', {})
        items = [geometry['coordinates']] if geometry.get('type') == 'Polygon' else geometry.get('coordinates', [])
        polygons.extend((feature_bounds({'geometry': {'type': 'Polygon', 'coordinates': poly}}), poly) for poly in items if poly)
    west, south, east, north = bounds
    covered = 0
    for i in range(9):
        for j in range(9):
            point = [west + (east - west) * (i + .5) / 9, south + (north - south) * (j + .5) / 9]
            covered += any(box[0] <= point[0] <= box[2] and box[1] <= point[1] <= box[3]
                           and inside(point, poly[0]) and not any(inside(point, hole) for hole in poly[1:])
                           for box, poly in polygons)
    return covered / 81


def city_children(features, outer):
    """Keep real subdivisions within this city, excluding neighbouring regions."""
    box = feature_bounds(outer)
    west, south, east, north = box
    dx, dy = max(.001, (east-west)*.02), max(.001, (north-south)*.02)
    geometry = outer['geometry']
    city_polygons = [geometry['coordinates']] if geometry['type']=='Polygon' else geometry['coordinates']
    def in_city(point):
        return any(inside(point, poly[0]) and not any(inside(point, hole) for hole in poly[1:]) for poly in city_polygons)
    selected, seen = [], set()
    for feature in features:
        bounds = feature_bounds(feature)
        if not all(math.isfinite(value) for value in bounds):continue
        if not (west-dx <= bounds[0] < bounds[2] <= east+dx and south-dy <= bounds[1] < bounds[3] <= north+dy):continue
        # A city/county duplicate is a parent outline, not an internal district.
        if all(abs(a-b)<.0001 for a,b in zip(bounds,box)):continue
        geom=feature['geometry']
        polygons=[geom['coordinates']] if geom['type']=='Polygon' else geom['coordinates']
        belongs=False
        for polygon in polygons:
            pbox=feature_bounds({'geometry':{'type':'Polygon','coordinates':[polygon[0]]}})
            samples=sorted(((i,j) for i in range(1,8) for j in range(1,8)),key=lambda p:(p[0]-4)**2+(p[1]-4)**2)
            for i,j in samples:
                point=[pbox[0]+(pbox[2]-pbox[0])*i/8,pbox[1]+(pbox[3]-pbox[1])*j/8]
                if inside(point,polygon[0]) and not any(inside(point,hole) for hole in polygon[1:]):
                    belongs=in_city(point);break
            if belongs:break
        if not belongs:continue
        identity=hashlib.sha256(json.dumps(geom,sort_keys=True).encode()).hexdigest()
        if identity in seen:continue
        seen.add(identity);selected.append(feature)
    return selected


def city_subdivision_coverage(features, outer):
    """Compare district coverage against the city polygon, not its rectangle."""
    def polygons(feature):
        geometry=feature['geometry']
        return [geometry['coordinates']] if geometry['type']=='Polygon' else geometry['coordinates']
    def contains(point,items):
        return any(inside(point,poly[0]) and not any(inside(point,hole) for hole in poly[1:]) for poly in items)
    west,south,east,north=feature_bounds(outer)
    city=polygons(outer)
    districts=[(feature_bounds(feature),polygons(feature)) for feature in features]
    total=covered=0
    for i in range(11):
        for j in range(11):
            point=[west+(east-west)*(i+.5)/11,south+(north-south)*(j+.5)/11]
            if not contains(point,city):continue
            total+=1
            covered+=any(box[0]<=point[0]<=box[2] and box[1]<=point[1]<=box[3] and contains(point,items) for box,items in districts)
    return covered/total if total>=3 else 0


def outline_view(result,code):
    """Keep readable region types when serving older metadata in valid caches."""
    kind=result.get('region_kind')
    source=result.get('source')
    if result.get('district_count') and source in PUBLIC_REGION_KINDS and not kind:
        return {**result,'region_kind':PUBLIC_REGION_KINDS[source]}
    if kind and not any('\u4e00'<=char<='\u9fff' for char in kind):
        credits=' '.join(source.get('attribution','') for source in result.get('sources',[]))
        if 'geoBoundaries' in credits:
            return {**result,'boundary_kind':result.get('boundary_kind') or kind,'region_kind':boundary_region_kind(code,result.get('boundary_kind') or kind)}
    return result


def outline_policy_view(result,code,policy):
    if not result:return result
    if any(known_invalid_boundary(f) for f in result.get('geojson',{}).get('features',[])):
        return None
    result={**outline_view(result,code),**policy}
    if code=='BO' and city_key(result.get('name',''))==city_key('La Paz') and result.get('geojson'):
        # Keep the map focused on the seven urban macrodistricts. Rural
        # macrodistricts are intentionally omitted from this city view.
        urban_bounds=[-68.245,-16.615,-68.015,-16.415]
        result={**result,'geojson':{**result['geojson'],'city_display_bounds':urban_bounds},
                'scope_note':'显示拉巴斯 7 个城市宏区；不含农村宏区 Hampaturi 与 Zongo。'}
    if code=='DE' and city_key(result.get('name','')) in {city_key('汉堡'),city_key('Hamburg')} and result.get('geojson'):
        # Neuwerk and its neighboring islands belong to Hamburg-Mitte, but
        # fitting them together with the mainland makes the city unreadable.
        # Change only the initial viewport; keep the official polygons intact.
        result={**result,'geojson':{**result['geojson'],
                                  'city_display_bounds':[9.6,53.35,10.4,53.85]},
                'scope_note':'默认聚焦汉堡主城区；Neuwerk 等北海岛屿仍保留在完整边界数据中。'}
    if policy['map_detail']=='districts' and result.get('district_count'):
        children=[f for f in result.get('geojson',{}).get('features',[]) if not f.get('properties',{}).get('outline')]
        names={str(f.get('properties',{}).get('name') or f.get('properties',{}).get('N03_004') or '').strip().casefold() for f in children}
        if len(children)<2 or len(names-{''})<2:
            result={**result,'partial':True,'district_count':len(children),
                    'message':'当前仅取得单个区域，尚不能确认完整的城市内部分区；可重试补齐。',
                    'detail':'单个市界或同名碎片不能视为完整内部区划。'}
    if policy['map_detail']=='city' and result.get('geojson',{}).get('features'):
        features=[f for f in result['geojson']['features'] if f.get('properties',{}).get('outline') or f.get('properties',{}).get('background_land')]
        if not features and len(result['geojson']['features'])==1 and not result.get('district_count'):
            feature=result['geojson']['features'][0]
            features=[{**feature,'properties':{**feature.get('properties',{}),'outline':True}}]
        if not features:return None
        result={**result,'geojson':{**result['geojson'],'features':features},'district_count':0,'scope':'city','stage':'city',
                'partial':False,'message':'城市外轮廓已加载。'}
    return result


def administrative_outline(result):
    """Local names for real wards do not make them statistical substitutes."""
    kind=str(result.get('region_kind','区县等行政区')).casefold()
    return not any(marker in kind for marker in (
        '非行政区','非区县','未标明','electoral','constituenc','statistic','census','planning','unknown'))


def retain_detailed_outline(candidate, cached):
    """A failed refresh must not erase previously acquired district geometry."""
    if not cached or not cached.get('district_count'):
        return candidate
    preserve_admin=(not cached.get('partial') and administrative_outline(cached)
                    and not administrative_outline(candidate))
    if not candidate.get('partial') and not preserve_admin:return candidate
    if candidate.get('district_count') and administrative_outline(candidate) and not administrative_outline(cached):
        return candidate
    old_features=cached.get('geojson',{}).get('features',[])
    old_children=[f for f in old_features if not f.get('properties',{}).get('outline')]
    new_features=candidate.get('geojson',{}).get('features',[])
    new_children=[f for f in new_features if not f.get('properties',{}).get('outline')]
    if not old_children:return candidate
    if len(old_children)>1 and len({str(f.get('properties',{}).get('name','')).strip().casefold() for f in old_children})<2:
        return candidate
    keep=preserve_admin or not new_children or not cached.get('partial')
    outer=next((f for f in new_features if f.get('properties',{}).get('outline')),None)
    if not keep and outer:
        keep=city_subdivision_coverage(old_children,outer)>city_subdivision_coverage(new_children,outer)+.02
    if not keep:return candidate
    return {**cached,'status':'ready','last_checked_at':time.time(),
            'message':'本次更新未取得更完整的内部区划，已保留原有详细地图。',
            'refresh_warning':candidate.get('detail') or candidate.get('message')}


class CityBackgrounds:
    def __init__(self, data_dir, web_dir, fetch, resolve, aliases):
        self.directory = Path(data_dir) / 'boundaries'
        self.web = Path(web_dir)
        self.fetch, self.resolve, self.aliases = fetch, resolve, aliases
        self.lock = threading.Lock()
        self.geo_lock = threading.Lock()
        self.last_geo = 0
        self.states = {}
        self.places = {}
        self.pool = concurrent.futures.ThreadPoolExecutor(max_workers=2, thread_name_prefix='city-background')
        self.outline_states = {}
        self.outline_pool = concurrent.futures.ThreadPoolExecutor(max_workers=2, thread_name_prefix='city-outline')

    def outline(self, code, city, subdivision='', bounds=None, retry=False, detail=None):
        policy=city_map_policy(code,city,self.aliases(city),bounds)
        if detail in ('city','districts'):
            policy={**policy,'map_detail':detail,'map_detail_label':'详细行政区划' if detail=='districts' else '城市外轮廓'}
        local = 'beijing_districts.geojson' if code == 'CN' and city == '北京' else 'tokyo23-wards.geojson' if code == 'JP' and city == '东京' else None
        if local:
            result=self.get(code,city)
            return {**result,**policy,'name':'东京23区' if city=='东京' else city,'country_code':code,'scope':'districts',
                    'district_count':len(result['geojson']['features']),'schema':5,'stage':'districts','partial':False}
        bundled=(charlottetown_outline(self.web,code,city,include_children=detail!='city')
                 or fredericton_outline(self.web,code,city,include_children=detail!='city')
                 or quebec_city_outline(self.web,code,city,include_children=detail!='city')
                 or st_johns_outline(self.web,code,city,include_children=detail!='city'))
        if bundled:
            policy={**policy,'map_detail':bundled['scope'],
                    'map_detail_label':'详细行政区划' if bundled['district_count'] else '城市外轮廓'}
            return outline_policy_view(bundled,code,policy)
        legacy_key=hashlib.sha256(json.dumps(['outline-v5',code,city,subdivision,bounds],ensure_ascii=False).encode()).hexdigest()[:24]
        key=hashlib.sha256(json.dumps(['outline-v6',policy['map_detail'],code,city,subdivision,bounds],ensure_ascii=False).encode()).hexdigest()[:24]
        path=self.directory/f'outline-{key}.json'
        with self.lock:
            state=self.outline_states.get(key)
            if state and state['status']=='loading':return outline_policy_view(state,code,policy)
            raw_cached=self._read(path) or self._read(self.directory/f'outline-{legacy_key}.json')
            if is_calgary(code,city) and raw_cached and raw_cached.get('source')!='calgary_official_wards_v4':
                raw_cached=None
            if is_tegucigalpa(code,city) and raw_cached and raw_cached.get('source')!='tegucigalpa_rmgir_barrios_v4':
                raw_cached=None
            if is_podgorica(code,city) and raw_cached and raw_cached.get('source')!='podgorica_settlements_clipped_v1':
                raw_cached=None
            if is_rotterdam(code,city) and raw_cached and raw_cached.get('source')!='rotterdam_cbs_wijken_2026':
                raw_cached=None
            if code=='FI' and city_key(city) in {city_key('Helsinki'),city_key('Helsingfors'),city_key('赫尔辛基')} and raw_cached and raw_cached.get('source')=='helsinki_official_peruspiiri' and raw_cached.get('schema',0)<8:
                raw_cached=None
            if code=='FI' and city_key(city) in {city_key('Vaasa'),city_key('Vasa')} and raw_cached and raw_cached.get('source')!='vaasa_osm_major_districts':
                raw_cached=None
            if code=='FI' and city_key(city) in {city_key('Vaasa'),city_key('Vasa')} and raw_cached and raw_cached.get('schema',0)<9:
                raw_cached=None
            if code=='CG' and city_key(city)==city_key('Brazzaville') and raw_cached and raw_cached.get('source')!='brazzaville_osm_arrondissements':
                raw_cached=None
            if code=='CO' and city_key(city) in {city_key('Bogota'),city_key('Bogotá'),city_key('波哥大')} and raw_cached and raw_cached.get('source')!='bogota_official_localidades':
                raw_cached=None
            if code=='DE' and city_key(city) in {city_key('法兰克福'),city_key('Frankfurt'),city_key('Frankfurt am Main')} and raw_cached and raw_cached.get('source')!='municipal':
                raw_cached=None
            if code=='DE' and city_key(city) in {city_key('Cologne'),city_key('Köln'),city_key('Koeln'),city_key('科隆')} and raw_cached and raw_cached.get('source')!='municipal':
                raw_cached=None
            if code=='BO' and city_key(city) in {city_key('La Paz'),city_key('Sucre')} and raw_cached and raw_cached.get('source')!='municipal':
                raw_cached=None
            if code=='GB' and city_key(city) in {city_key('Manchester'),city_key('曼彻斯特')} and raw_cached and raw_cached.get('source')!='municipal':
                raw_cached=None
            if code=='PL' and city_key(city) in {city_key('Elbląg'),city_key('Elblag')} and raw_cached and raw_cached.get('source')=='elblag_prg_cadastral' and raw_cached.get('schema',0)<7:
                raw_cached=None
            # The former Dubai OSM tier contained only rural communities, with
            # no districts around the metro. It is not a fallback city map.
            if code=='AE' and city_key(city) in {city_key('迪拜'),city_key('Dubai'),city_key('Dubayy'),city_key('دبي')}:
                if raw_cached and raw_cached.get('source')!='dubai_communities':raw_cached=None
            cached=outline_policy_view(raw_cached,code,policy)
            old_nonadmin=cached and not administrative_outline(cached) and not (raw_cached or {}).get('map_policy_version')
            if cached and not old_nonadmin and cached.get('geojson',{}).get('features') and (policy['map_detail']=='city' or cached.get('district_count',0)>0) and time.time()-cached.get('fetched_at',0)<(60 if cached.get('partial') else 30*86400) and not retry:
                return cached
            if state and not retry and time.time()-state.get('checked_at',0)<60:return outline_policy_view(state,code,policy)
            result={**(cached or {}),**policy,'status':'loading','message':'正在获取城市及区县行政区轮廓…' if policy['map_detail']=='districts' else '正在获取城市外轮廓…'}
            self.outline_states[key]=result
            self.outline_pool.submit(self._load_outline,key,path,code,city,subdivision,bounds,cached,policy)
            return outline_policy_view(result,code,policy)

    def _load_outline(self,key,path,code,city,subdivision,bounds,cached,policy=None,timeout=110):
        policy=policy or city_map_policy(code,city,self.aliases(city),bounds)
        cached=outline_policy_view(cached,code,policy)
        result=None
        deadline=time.monotonic()+timeout
        try:
            try:
                result=self._direct_outline(code,city,bounds,policy['map_detail']=='districts')
            except (OSError,ValueError,KeyError,TypeError):result=None
            if result:
                result=outline_policy_view(retain_detailed_outline(result,cached) if policy['map_detail']=='districts' else result,code,policy)
            if result:
                self._write(path,result)
                with self.lock:self.outline_states[key]={**result,'checked_at':time.time()}
                return
            names=city_boundary_names(code,city,self.aliases(city),bounds)
            aliases=[value for value in names if value.isascii() and any(c.isalpha() for c in value)]
            # Prefer city names over short operator abbreviations such as WMATA.
            aliases.sort(key=lambda value:(' ' not in value, len(value)))
            lookup=policy.get('map_lookup_name') or (aliases[0] if aliases else city)
            feature,osm_credit=None,None
            candidates=[]
            # Retry the missing child layer using the already resolved, valid
            # city polygon. Geocoding that same city again wastes the query
            # budget and fails when the geocoder is temporarily unreachable.
            if not feature and cached and time.time()-cached.get('fetched_at',0)<30*86400:
                saved=next((item for item in cached.get('geojson',{}).get('features',[])
                            if item.get('properties',{}).get('outline')),None)
                if saved and saved.get('geometry',{}).get('type') in ('Polygon','MultiPolygon'):
                    box=feature_bounds(saved)
                    if all(math.isfinite(value) for value in box) and (not bounds or
                            box[0]<=bounds[2] and box[2]>=bounds[0] and box[1]<=bounds[3] and box[3]>=bounds[1]):
                        feature=saved
                        osm_credit={field:cached.get(field,'') for field in ('attribution','source_url')}
                        saved_id=str(saved.get('id',''))
                        if saved_id.startswith('osm-relation-'):
                            candidates.append((0,saved,{'osm_type':'relation','osm_id':int(saved_id.removeprefix('osm-relation-')),
                                                       'extratags':{}}))
            # Keep a previously resolved city identity ahead of a coarser
            # national fallback dataset, even when its child layer needs retry.
            if not feature:
                try:
                    feature,osm_credit=global_city_outer(self.fetch,self.directory,code,city,names,bounds,simplify,feature_bounds,deadline,cached_only=True)
                except (OSError,ValueError,TypeError,KeyError):feature,osm_credit=None,None
            if not feature:
                name_keys={boundary_name_key(value) for value in names}
                # A compact catalog spelling can differ from the geocoder's
                # spaced city name. Retry one known alias, in the same country.
                lookups=list(dict.fromkeys([lookup,*aliases]))[:2]
                for query_name in lookups:
                    if deadline-time.monotonic()<20:break
                    query=', '.join(dict.fromkeys(value for value in (query_name,subdivision) if value))
                    params=urllib.parse.urlencode({'q':query,'countrycodes':code.lower(),'format':'jsonv2','limit':5,
                                                   'polygon_geojson':1,'polygon_threshold':.0003,'accept-language':'zh,en','extratags':1,
                                                   'namedetails':1,'layer':'address'})
                    with self.geo_lock:
                        time.sleep(max(0,1.1-(time.monotonic()-self.last_geo)))
                        self.last_geo=time.monotonic()
                        try:
                            payload,_=self.fetch('https://nominatim.openstreetmap.org/search?'+params,timeout=18,max_bytes=8_000_000)
                            rows=json.loads(payload)
                            if not isinstance(rows,list):rows=[]
                        except (OSError,ValueError):rows=[]
                    for row in rows:
                        geometry=row.get('geojson',{})
                        if geometry.get('type') not in ('Polygon','MultiPolygon') or row.get('class',row.get('category')) not in ('boundary','place'):
                            continue
                        row_names=[row.get('name'),row.get('display_name','').split(',')[0],
                                   *(value for field,value in (row.get('namedetails') or {}).items() if field=='name' or field.startswith(('name:','official_name','alt_name','short_name')))]
                        if not name_keys.intersection(boundary_name_key(value) for value in row_names if value):continue
                        candidate={'type':'Feature','id':f"osm-{row.get('osm_type')}-{row.get('osm_id')}",
                                   'properties':{'name':city,'local_name':row.get('name',city),'outline':True},'geometry':geometry}
                        box=feature_bounds(candidate)
                        if not all(math.isfinite(value) for value in box):continue
                        if bounds and not (box[0]<=bounds[2] and box[2]>=bounds[0] and box[1]<=bounds[3] and box[3]>=bounds[1]):continue
                        distance=abs((box[0]+box[2]-bounds[0]-bounds[2])/2)+abs((box[1]+box[3]-bounds[1]-bounds[3])/2) if bounds else 0
                        candidates.append((distance,candidate,row))
                    if candidates:break
                osm_credit={'attribution':'© OpenStreetMap contributors · ODbL','source_url':'https://www.openstreetmap.org/copyright'}
            if not feature and not candidates:
                feature,osm_credit=global_city_outer(self.fetch,self.directory,code,city,names,bounds,simplify,feature_bounds,deadline)
                if not feature:raise ValueError('未找到所选城市的真实行政区轮廓；请稍后重试或选择其他城市。')
                place={'extratags':{}}
            elif candidates:_,feature,place=min(candidates,key=lambda item:item[0])
            else:place={'extratags':{}}
            result={'status':'loading',**policy,'name':city+(' · '+subdivision if subdivision and boundary_name_key(subdivision)!=boundary_name_key(city) else ''),'country_code':code,
                    'geojson':{'type':'FeatureCollection','features':[feature]},'scope':'city','fetched_at':time.time(),
                    'source':'asig' if str(feature.get('id','')).startswith('ASIG_ADM3_') else 'geoboundaries' if str(feature.get('id','')).startswith('geoboundaries-') else 'osm',**osm_credit,'sources':[osm_credit],'schema':5,'stage':'city','partial':True,'district_count':0,
                    'message':'城市外轮廓已显示，正在补充区、县等行政区边界与名称…'}
            if policy['map_detail']=='city':
                result=outline_policy_view({**result,'status':'ready'},code,policy)
                self._write(path,result)
                with self.lock:self.outline_states[key]={**result,'checked_at':time.time()}
                return
            # Publish the outer boundary immediately; directory search and map
            # interaction remain available while the district query runs.
            preview=retain_detailed_outline(result,cached)
            with self.lock:self.outline_states[key]={**preview,**policy,'status':'loading','message':result['message']}
            districts,provider,detail=self._outline_districts(code,place,feature,deadline)
            result={**result,'sources':list(result['sources'])}
            if provider:
                credit={key:provider[key] for key in ('attribution','source_url')}
                if credit not in result['sources']:result['sources'].append(credit)
                result['attribution']=' / '.join(item['attribution'] for item in result['sources'])
                if provider.get('region_kind'):result['region_kind']=provider['region_kind']
                for field in ('boundary_kind','boundary_level','data_year'):
                    if provider.get(field):result[field]=provider[field]
            kind=result.get('region_kind') or '区县等行政区'
            result.update(status='ready',region_kind=kind,scope='districts' if districts else 'city',stage='districts' if districts else 'city',
                          district_count=len(districts),partial=not bool(districts) or bool(detail),fetched_at=time.time(),
                          geojson={'type':'FeatureCollection','features':[feature,*districts]},
                          message=(f'城市轮廓及 {len(districts)} 个{kind}边界已加载。'+('（部分内部边界，可重试补齐）' if detail else '')) if districts else '仅取得城市外轮廓，暂无可用的区县内部边界；可重试补齐。',detail=detail)
            result={**retain_detailed_outline(result,cached),**policy}
            self._write(path,result)
        except Exception as error:
            fallback=cached if cached and cached.get('geojson',{}).get('features') else result
            if fallback and fallback.get('geojson',{}).get('features'):
                complete=bool(fallback.get('district_count',0)>1 and not fallback.get('partial'))
                result={**fallback,'status':'ready','partial':not complete,
                        'message':'本次更新失败，已保留原有详细地图。' if complete else '内部边界更新暂不可用，保留已取得轮廓，可重试补齐。',
                        'refresh_warning':str(error)[:250],'last_checked_at':time.time()}
                if not complete:result['detail']=str(error)[:250]
            else:result={'status':'unavailable','message':str(error)[:250]}
        with self.lock:self.outline_states[key]={**result,'checked_at':time.time()}

    def _direct_outline(self,code,city,bounds=None,include_children=True):
        aliases=city_boundary_names(code,city,self.aliases(city),bounds)
        result=(charlottetown_outline(self.web,code,city,include_children)
                or fredericton_outline(self.web,code,city,include_children)
                or quebec_city_outline(self.web,code,city,include_children)
                or st_johns_outline(self.web,code,city,include_children))
        if result:return result
        result=calgary_outline(self.web,code,city,bounds,include_children)
        if result:return result
        result=tegucigalpa_outline(self.web,code,city,bounds,include_children)
        if result:return result
        result=podgorica_outline(self.web,code,city,bounds,include_children)
        if result:return result
        result=rotterdam_outline(self.web,code,city,bounds,include_children)
        if result:return result
        if code=='CG':
            result=brazzaville_outline(self.web,code,city,bounds,include_children)
            if result:return result
        if code=='CO':
            result=bogota_outline(self.web,code,city,bounds,include_children)
            if result:return result
        if code=='FI':
            result=helsinki_outline(self.web,code,city,bounds,include_children)
            if result:return result
            result=mikkeli_outline(self.web,code,city,bounds,include_children)
            if result:return result
            result=rovaniemi_outline(self.web,code,city,bounds,include_children)
            if result:return result
            result=vaasa_outline(self.web,code,city,bounds,include_children)
            if result:return result
        if code=='PH':
            result=manila_outline(self.web,code,city,bounds,include_children)
            if result:return result
        if code=='PL':
            result=elblag_outline(self.fetch,self.directory,city,feature_bounds,city_children,
                                  city_subdivision_coverage,include_children)
            if result:return result
            result=bydgoszcz_outline(self.fetch,self.directory,city,aliases,feature_bounds,city_children,city_subdivision_coverage)
            if result:return result
            result=bialystok_outline(self.fetch,self.directory,city,aliases,bounds,relation_feature,
                                    feature_bounds,city_children,city_subdivision_coverage,include_children)
            if result:return result
        if code=='IS':
            result=reykjavik_capital_outline(self.fetch,self.directory,city)
            if result:return result
        if code=='MK':
            result=skopje_outline(self.fetch,self.directory,city,feature_bounds,city_children,city_subdivision_coverage,include_children)
            if result:return result
        if code=='BA':
            result=sarajevo_outline(self.fetch,self.directory,city,feature_bounds,city_children,city_subdivision_coverage,include_children)
            if result:return result
        if code=='BM':
            result=hamilton_outline(self.fetch,self.directory,city,relation_feature,feature_bounds,join_rings)
            if result:return result
        if code=='AE':
            from dubai_boundaries import dubai_outline
            result=dubai_outline(self.fetch,self.directory,city,aliases,bounds,include_children)
            if result:return result
        if code=='AL':
            result=vlore_outline(self.fetch,self.directory,city,aliases,bounds,simplify,feature_bounds,
                                 relation_feature,join_rings,city_subdivision_coverage,include_children)
            if result:return result
        if code=='PT':
            result=portugal_outline(self.fetch,self.directory,city,aliases,bounds,simplify,
                                    feature_bounds,city_children,city_subdivision_coverage,include_children)
            if result:return result
        if code=='MA':
            result=morocco_outline(self.fetch,self.directory,city,aliases,bounds,relation_feature,
                                  feature_bounds,city_children,city_subdivision_coverage,join_rings,include_children)
            if result:return result
        if code=='PL':
            result=warsaw_outline(self.fetch,self.directory,city,aliases,bounds,relation_feature,
                                  feature_bounds,city_children,city_subdivision_coverage,join_rings,include_children)
            if result:return result
        if code=='BY':
            result=minsk_outline(self.fetch,self.directory,city,aliases,bounds,relation_feature,
                                 feature_bounds,city_children,city_subdivision_coverage,include_children)
            if result:return result
            result=zhlobin_outline(self.fetch,self.directory,city,aliases,bounds,relation_feature,
                                   feature_bounds,city_children,city_subdivision_coverage,include_children)
            if result:return result
        if code in ('CN','HK','MO'):
            result=china_outline(self.fetch,self.directory,city,aliases,bounds,feature_bounds,include_children)
            result['country_code']=code
            return result
        if code=='BG':
            result=bulgarian_city_outline(self.fetch,self.directory,city,aliases,bounds,
                                          simplify,feature_bounds,city_children,city_subdivision_coverage,include_children)
            if result:return result
        if code=='FR':
            # Preserve existing dedicated administrative sources such as
            # Paris, then use the national commune/IRIS services for other
            # cities instead of depending on repeated Overpass requests.
            try:result=public_city_outline(self.fetch,self.directory,code,city,aliases,bounds,simplify,feature_bounds,city_children)
            except (OSError,ValueError,KeyError,TypeError):result=None
            if result:return result
            return french_city_outline(self.fetch,self.directory,city,aliases,bounds,
                                       simplify,feature_bounds,city_children,city_subdivision_coverage,include_children)
        result=public_city_outline(self.fetch,self.directory,code,city,aliases,bounds,simplify,feature_bounds,city_children)
        if result and result.get('source')=='abs':
            outer=next(f for f in result['geojson']['features'] if f['properties'].get('outline'))
            children=[f for f in result['geojson']['features'] if not f['properties'].get('outline')]
            if city_subdivision_coverage(children,outer)<.9:
                result['partial']=True
                result['message']+='部分都市边缘未被当前内部区域覆盖。'
        return result

    def _outline_districts(self,code,place,outer,deadline=None):
        """Query children of the resolved city, never the transit feed's bbox."""
        scope=feature_bounds(outer)
        is_relation=place.get('osm_type')=='relation' and place.get('osm_id') is not None
        # A city can have distant enclaves. An OSM area query is already scoped
        # by identity; the bbox limit applies only to unbounded rectangle queries.
        if not is_relation and (scope[2]-scope[0]>4 or scope[3]-scope[1]>4):
            return [],None,'地区范围过大，暂不加载内部边界，请选择更具体城市。'
        best=[],None,0
        deadline=deadline or time.monotonic()+100
        errors=[]
        try:
            # Leave time for OSM even when a country's nationwide backup files
            # are slow or have no municipal subdivisions.
            backup_deadline=min(deadline-55,time.monotonic()+30)
            districts,provider,detail=global_districts(self.fetch,self.directory,code,outer,simplify,feature_bounds,city_children,city_subdivision_coverage,backup_deadline)
            if districts:
                score=city_subdivision_coverage(districts,outer)
                # Electoral or statistical areas cannot satisfy the request
                # for administrative districts. Still try the OSM admin tier.
                if not detail and provider.get('region_kind')=='区县等行政区':return districts,provider,''
                best=districts,provider,score
            elif detail:errors.append(detail)
        except (OSError,ValueError,TypeError,KeyError) as error:errors.append(str(error)[:200])
        # UK local authority boundaries provide the borough/district tier.
        if code=='GB':
            try:
                provider=ons_background(self.fetch,scope)
                districts=city_children(provider['features'],outer)
                if len(districts)>1:
                    coverage=city_subdivision_coverage(districts,outer)
                    if len(districts)<=200 and not provider.get('partial') and coverage>=.9:return districts,provider,''
                    if not best[0] or coverage>best[2]:best=districts[:200],provider,coverage
            except (OSError,ValueError):pass
        try:parent=int((place.get('extratags') or {}).get('admin_level'))
        except (TypeError,ValueError):parent=0
        preferred={'CN':[6,7,8,9,10,11],'GB':[8,9,10,6,7,11],'JP':[7,8,9,10,11],'US':[7,8,6,9,10,11],
                   'FR':[9,8,10,11],'DE':[9,10,8,11],'AU':[6,8,9,10,11],'CA':[8,9,10,11],'KR':[6,7,8,9,10,11]}.get(code,[8,9,10,7,6,11])
        # Municipal subdivisions use different levels between countries. Do not
        # stop at the preferred levels (or at 11) and silently miss level 12.
        levels=[level for level in dict.fromkeys([*preferred,*range(max(3,parent+1),13)]) if level>parent]
        if not levels:
            return (best[0],best[1],'内部边界仅有部分结果。') if best[0] else ([],None,'该行政区暂无更细的区县层级。')
        excluded=int(place['osm_id']) if place.get('osm_type')=='relation' else None
        selector=f'area({3600000000+excluded})->.city;relation(area.city)' if excluded else f'relation({scope[1]},{scope[0]},{scope[3]},{scope[2]})'
        # Fetch all child tiers once; choose one coherent tier after filtering.
        # Splitting levels into separate requests used up the fallback budget.
        for group in (levels,):
            if not group:continue
            if deadline-time.monotonic()<2:break
            features,failures=overpass_features(selector,group,scope,excluded,deadline,self.directory)
            # Missing or failed Overpass areas may still have valid boundary
            # relations in a bbox query. Filter those by the real city polygon.
            if is_relation and not features and deadline-time.monotonic()>2:
                additional,other_failures=overpass_features(f'relation({scope[1]},{scope[0]},{scope[3]},{scope[2]})',group,scope,excluded,deadline,self.directory) if scope[2]-scope[0]<=4 and scope[3]-scope[1]<=4 else ([],[])
                features.extend(additional);failures.extend(other_failures)
            errors.extend(failures)
            features=city_children(features,outer)
            # Use one coherent administrative tier, retaining both districts
            # and counties at that tier without piling neighbourhoods over it.
            for level in group:
                districts=[feature for feature in features if feature['properties'].get('admin_level')==str(level)]
                if 2<=len(districts)<=200:
                    coverage=city_subdivision_coverage(districts,outer)
                    if coverage>=.9:return districts,None,''
                    if not best[0] or coverage>best[2]:best=districts,None,coverage
        if best[0]:return best[0],best[1],'区县边界尚未完整覆盖所选城市，仅显示已取得的内部边界。'
        return [],None,errors[-1][:250] if errors else '该城市在当前数据源中未收录可用的区县边界。'

    def get(self, code, city, retry=False, bounds=None, outline_context=None, station_points=None):
        if not code or not city or len(city) > 150:
            raise ValueError('请提供有效国家代码和城市名称')
        if bounds is not None:
            if len(bounds) != 4 or not all(math.isfinite(v) for v in bounds) or not (-180 <= bounds[0] < bounds[2] <= 180 and -90 <= bounds[1] < bounds[3] <= 90):
                raise ValueError('线路背景范围无效')
            if bounds[2] - bounds[0] > 4 or bounds[3] - bounds[1] > 4:
                bounds = None
        local = 'beijing_districts.geojson' if code == 'CN' and city == '北京' else 'tokyo23-wards.geojson' if code == 'JP' and city == '东京' else None
        if local:
            geojson = json.loads((self.web / local).read_text(encoding='utf-8'))
            if not station_points or (station_coverage(geojson['features'],station_points) or 0)>=.9:
                return {'status': 'ready', 'geojson': geojson, 'source': 'local', 'message': f'{city}行政区背景 · {len(geojson["features"])} 个地区',
                        'attribution': 'NII Geoshape / 国土数值信息（2023）' if code == 'JP' else '项目内置北京行政区边界',
                        'source_url': 'https://geoshape.ex.nii.ac.jp/city/' if code == 'JP' else ''}
        scope = context_bounds(bounds)
        policy=city_map_policy(code,city,self.aliases(city),outline_context.get('bounds') if outline_context else None,
                               outline_context.get('profile',False) if outline_context else False)
        if outline_context and outline_context.get('map_detail'):
            policy={**policy,'map_detail':outline_context['map_detail']}
        detailed=None
        city_coverage=None
        def contextual(result):
            result={**result,**policy}
            if detailed and detailed.get('geojson',{}).get('features'):
                # A route's extent scopes only extra surrounding regions; the
                # selected city's original map stays visible after importing.
                original=detailed['geojson']['features']
                extra=result.get('geojson',{}).get('features',[])
                features=list(original);identities={f.get('id') or hashlib.sha256(json.dumps(f['geometry'],sort_keys=True).encode()).hexdigest() for f in features}
                for feature in extra:
                    identity=feature.get('id') or hashlib.sha256(json.dumps(feature['geometry'],sort_keys=True).encode()).hexdigest()
                    if identity not in identities:features.append(feature);identities.add(identity)
                result['geojson']={**result.get('geojson',{}),'type':'FeatureCollection',
                                   'features':features,'preserve_city_map':True}
                regions=[f for f in original if not f.get('properties',{}).get('outline')] or original
                boxes=[feature_bounds(feature) for feature in regions]
                result['geojson']['city_display_bounds']=detailed['geojson'].get('city_display_bounds') or [min(b[0] for b in boxes),min(b[1] for b in boxes),
                                                          max(b[2] for b in boxes),max(b[3] for b in boxes)]
                if detailed['geojson'].get('allow_full_background'):result['geojson']['allow_full_background']=True
            if result.get('scope_note') and result['scope_note'] not in result.get('message',''):
                result['message']=result.get('message','')+' '+result['scope_note']
            if not station_points or city_coverage is None:
                return result
            result={**result,**policy,'city_outline_coverage':round(city_coverage,4)}
            if not city_coverage:
                result['message']=f'此数据源的线路不在 {city} 市轮廓内，按线路实际覆盖地区加载背景。'+result.get('message','')
            elif city_coverage<.9:
                result['message']=f'线路延伸至 {city} 市外，按实际覆盖范围补充背景。'+result.get('message','')
            return result
        if outline_context:
            # Use the same city identity and persistent cache as the search
            # preview. Imported and resident-city maps must not fall back to a
            # second, less detailed city-only lookup after a page reload.
            outline=self.outline(code,outline_context['name'],outline_context.get('subdivision',''),outline_context.get('bounds'),retry,policy['map_detail'])
            detailed=outline if outline.get('geojson',{}).get('features') else None
            covered=station_coverage(outline.get('geojson',{}).get('features',[]),station_points)
            city_coverage=covered if outline.get('geojson',{}).get('features') else None
            if detailed and (policy['map_detail']=='city' or not bounds or (covered>=.9 if covered is not None else boundary_coverage(outline['geojson']['features'],bounds)>=.7)):
                return contextual({**detailed,'message':outline.get('message','正在补充城市区县地图…')})
        identity=f'{code}:{city}'+(':'+outline_context['id'] if outline_context else '')
        city_key = hashlib.sha256(identity.encode()).hexdigest()[:24]
        stop_signature=hashlib.sha256(json.dumps(station_points or [],separators=(',',':')).encode()).hexdigest()[:12]
        key = hashlib.sha256(f'coverage-v8:{policy["map_detail"]}:{identity}:{bounds}:{stop_signature}'.encode()).hexdigest()[:24]
        with self.lock:
            shared_path = self.directory / f'shared-{city_key}.json'
            shared = self._read(shared_path)
            if policy['map_detail']=='city':shared=outline_policy_view(shared,code,policy)
            fallback = matched_background(scoped_result(shared, scope),station_points) or detailed
            if not fallback:
                # Retain genuine backgrounds acquired before city sharing existed.
                old_key = hashlib.sha256(f'coverage-v2:{code}:{city}:{bounds}'.encode()).hexdigest()[:24]
                fallback = scoped_result(self._read(self.directory / f'{old_key}.json'), scope)
                fallback = fallback or scoped_result(self._read(self.directory / f'{city_key}.json'), scope)
                fallback = matched_background(fallback,station_points)
            if policy['map_detail']=='city':fallback=outline_policy_view(fallback,code,policy)
            state = self.states.get(key)
            if state and state['status'] == 'loading':
                return contextual({**state, **(fallback or {}), 'status': 'loading', 'message': state['message']})
            if fallback and shared and shared.get('schema') == 8 and shared.get('map_detail')==policy['map_detail'] and not retry and time.time() - shared.get('fetched_at', 0) < 30 * 86400 and any(contains_bounds(box, scope) for box in shared.get('coverage', [])):
                return contextual({**fallback, 'status': 'ready', 'message': '已加载线路覆盖地区的共享行政区背景。'})
            path = self.directory / f'{key}.json'
            cached = matched_background(self._read(path),station_points)
            if cached and cached.get('schema') == 8 and cached.get('geojson', {}).get('features') and time.time() - cached.get('fetched_at', 0) < (600 if cached.get('partial') else 30 * 86400) and not retry:
                return contextual(cached)
            if state and not retry and time.time() - state.get('checked_at', 0) < 600:
                return contextual({**state, **fallback, 'message': '周边背景暂未补齐，继续显示已匹配的行政区地图。'} if fallback else state)
            loading = {**(cached or fallback or {}), 'status': 'loading', 'message': '正在补充线路所在地区的行政区背景…'}
            self.states[key] = loading
            self.pool.submit(self._load, key, code, city, path, cached or fallback, bounds, shared_path,station_points,policy)
            return contextual(loading)

    @staticmethod
    def _read(path):
        try:
            result = json.loads(path.read_text(encoding='utf-8'))
            if isinstance(result,dict) and any(known_invalid_boundary(f) for f in result.get('geojson',{}).get('features',[])):
                return None
            return result if isinstance(result, dict) else None
        except (OSError, ValueError):
            return None

    @staticmethod
    def _write(path, result):
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix('.tmp')
        temporary.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
        temporary.replace(path)

    def _load(self, key, code, city, path, cached, bounds, shared_path,station_points=None,policy=None):
        policy=policy or city_map_policy(code,city,self.aliases(city))
        try:
            geojson, outline_only = self._download(code, city, bounds,station_points,policy['map_detail'])
            result = {'status': 'ready',**policy, 'geojson': geojson, 'fetched_at': time.time(), 'partial': (outline_only and policy['map_detail']=='districts') or geojson.get('partial', False),
                      'source': geojson.get('provider', 'osm'), 'schema': 8,
                      'message': ('城市外轮廓已加载。' if policy['map_detail']=='city' else '仅取得城市外边界，暂无可用内部行政区边界。') if outline_only else f'线路覆盖范围行政区背景 · {sum(not f["properties"].get("outline") for f in geojson["features"])} 个地区',
                      'attribution': geojson.get('attribution', '© OpenStreetMap contributors · ODbL'), 'source_url': geojson.get('source_url', 'https://www.openstreetmap.org/copyright')}
            coverage=station_coverage(geojson['features'],station_points)
            if coverage is not None:
                result['station_coverage']=round(coverage,4)
                result['message']+=f' · 线路坐标覆盖率 {coverage:.1%}'
            if result['partial'] and not outline_only:
                result['message'] += '（部分背景，尚未覆盖全部线路区域，可重试补齐）'
            self._write(path, result)
            with self.lock:
                shared = self._read(shared_path) or {}
                merged = {}
                previous_features = shared.get('geojson', {}).get('features', []) if shared.get('source') == result['source'] else []
                for feature in previous_features + geojson['features']:
                    identity = feature.get('id') or hashlib.sha256(json.dumps(feature['geometry'], sort_keys=True).encode()).hexdigest()
                    merged[identity] = feature
                coverage = shared.get('coverage', []) if shared.get('source') == result['source'] else []
                if not result['partial'] and geojson.get('display_bounds'):
                    coverage = (coverage + [geojson['display_bounds']])[-32:]
                self._write(shared_path, {**result, 'coverage': coverage, 'geojson': {'type': 'FeatureCollection', 'features': list(merged.values())}})
        except Exception as error:
            shared=self._read(shared_path)
            if policy['map_detail']=='city':shared=outline_policy_view(shared,code,policy)
            cached = matched_background(scoped_result(shared, context_bounds(bounds)),station_points) or cached
            if cached and cached.get('geojson', {}).get('features'):
                result = {**cached, 'status': 'ready', 'message': '周边背景更新暂不可用，继续显示已缓存的行政区边界。'}
            else:
                result = {'status': 'unavailable', 'message': '行政区背景暂不可用；线路仍可查看。', 'detail': str(error)[:250]}
        with self.lock:
            self.states[key] = {**result, 'checked_at': time.time()}

    def _download(self, code, city, network_bounds=None,station_points=None,detail='districts'):
        try:
            direct=self._direct_outline(code,city,network_bounds,detail=='districts')
            if direct and detail=='city':direct=outline_policy_view(direct,code,{'map_detail':'city'})
            if direct:
                scoped=matched_background(scoped_result(direct,context_bounds(network_bounds)) if network_bounds else direct,station_points)
                covered=station_coverage((scoped or {}).get('geojson',{}).get('features',[]),station_points)
                if scoped and (detail=='city' or not network_bounds or (covered>=.9 if covered is not None else boundary_coverage(scoped['geojson']['features'],network_bounds)>=.7)):
                    return {**scoped['geojson'],'provider':direct['source'],'partial':direct['partial'],
                            'attribution':direct['attribution'],'source_url':direct['source_url'],
                            'display_bounds':context_bounds(network_bounds)},False
        except (OSError,ValueError,KeyError,TypeError):pass
        if network_bounds and detail=='districts':
            french=french_network_background(self.fetch,self.directory,network_bounds,station_points)
            if french:
                return french,False
        if code == 'GB' and network_bounds and detail=='districts':
            try:
                return ons_background(self.fetch, context_bounds(network_bounds)), False
            except (OSError, ValueError):
                pass
        if code == 'US' and network_bounds and detail=='districts':
            try:
                return census_background(self.fetch, context_bounds(network_bounds)), False
            except (OSError, ValueError):
                pass
        # A structured search and country filter avoids another country's namesake city.
        aliases = sorted(self.aliases(city), key=lambda value: (len(value), value))
        lookup = next((value for value in aliases if value.isascii() and any(c.isalpha() for c in value)), city)
        params = urllib.parse.urlencode({'city': lookup, 'countrycodes': code.lower(), 'format': 'jsonv2', 'limit': 1,
                                        'polygon_geojson': 1, 'polygon_threshold': .0003, 'accept-language': 'zh,en'})
        place = None
        try:
            with self.geo_lock:
                place_key = hashlib.sha256(f'{code}:{city}'.encode()).hexdigest()[:24]
                place_cache = self.places.get(place_key) or self._read(self.directory / f'place-{place_key}.json')
                if place_cache and time.time() - place_cache.get('fetched_at', 0) < 30 * 86400:
                    place = place_cache.get('place')
                else:
                    time.sleep(max(0, 1.1 - (time.monotonic() - self.last_geo)))
                    self.last_geo = time.monotonic()
                    payload, _ = self.fetch('https://nominatim.openstreetmap.org/search?' + params, timeout=9, max_bytes=4_000_000)
                    rows = json.loads(payload)
                    place = rows[0] if rows else None
                    if place:
                        place_cache = {'fetched_at': time.time(), 'place': place}
                        self.places[place_key] = place_cache
                        self._write(self.directory / f'place-{place_key}.json', place_cache)
        except (OSError, ValueError):
            pass
        outer = None
        if place and place.get('geojson', {}).get('type') in ('Polygon', 'MultiPolygon'):
            outer = {'type': 'Feature', 'properties': {'name': city,'outline':True}, 'geometry': place['geojson']}
        if detail=='city':
            matched=matched_background(scoped_result({'geojson':{'features':[outer]}} if outer else None,context_bounds(network_bounds)),station_points)
            if not matched:raise ValueError('当前线路不在所选城市外轮廓内，未叠加不匹配的城市地图。')
            return {**matched['geojson'],'display_bounds':context_bounds(network_bounds)},True
        if place and place.get('boundingbox'):
            south, north, west, east = map(float, place['boundingbox'])
        else:
            bounds = self.resolve(code, city).get('bounds')
            if not bounds:
                raise ValueError('未找到城市行政范围')
            west, south, east, north = bounds
        scope = context_bounds(network_bounds)
        if scope:
            west, south, east, north = scope
        if east - west > 4 or north - south > 4:
            raise ValueError('行政范围过大，请使用具体城市名称')
        levels = {'CN': [6, 7, 8], 'GB': [8, 9, 6], 'JP': [7, 8], 'US': [8, 7, 9, 6], 'FR': [9, 8],
                  'DE': [9, 10], 'AU': [6, 8, 9], 'CA': [8, 9], 'KR': [6, 7, 8]}.get(code, [8, 9, 10, 7, 6])
        if not network_bounds and place and place.get('osm_type') == 'relation':
            selector = f"area({3600000000 + int(place['osm_id'])})->.city;relation(area.city)"
        else:
            selector = f'relation({south},{west},{north},{east})'
        excluded = place.get('osm_id') if place and not network_bounds else None
        scope = [west, south, east, north]
        features, errors = overpass_features(selector, levels[:1], scope, excluded, directory=self.directory)
        if not features or boundary_coverage(features, scope) < .7:
            additional, failures = overpass_features(selector, levels[1:], scope, excluded, directory=self.directory)
            features.extend(additional)
            errors.extend(failures)
        # Choose one administrative tier; don't overlay every nested neighbourhood.
        selected = []
        best_coverage = -1
        for level in levels:
            tier = [f for f in features if f['properties']['admin_level'] == str(level)]
            if 1 <= len(tier) <= 200 and (coverage := boundary_coverage(tier, scope)) > best_coverage + .1:
                selected = tier
                best_coverage = coverage
        if not selected and not outer:
            raise ValueError(errors[-1] if errors else '未找到可用行政区边界')
        if outer:
            outer['properties']['outline'] = True
            outer = matched_background(scoped_result({'geojson': {'features': [outer]}}, [west, south, east, north]),station_points)
            outer = outer['geojson']['features'][0] if outer else None
        if not selected and not outer:
            raise ValueError(errors[-1] if errors else '线路所在地区暂无可用行政区背景')
        covered=station_coverage(selected or ([outer] if outer else []),station_points)
        return {'type': 'FeatureCollection', 'display_bounds': [west, south, east, north],
                'partial': covered < .9 if covered is not None else bool(selected) and best_coverage < .7,
                'features': selected or ([outer] if outer else [])}, not bool(selected)
