"""Complete, identity-scoped district boundaries for Warsaw."""
import json
import math
import time
import urllib.parse
from pathlib import Path


# Warsaw's dzielnice are OSM level 9, below the city/powiat at level 6.
# Pin both relation identities and TERYT codes, excluding neighbourhoods.
WARSAW_DISTRICTS = {
    2531595: ('1465028', 'Bemowo'),
    2556629: ('1465038', 'Białołęka'),
    2531981: ('1465048', 'Bielany'),
    2536106: ('1465058', 'Mokotów'),
    2534033: ('1465068', 'Ochota'),
    2544288: ('1465078', 'Praga-Południe'),
    2553341: ('1465088', 'Praga-Północ'),
    2579781: ('1465098', 'Rembertów'),
    2534036: ('1465108', 'Śródmieście'),
    2556630: ('1465118', 'Targówek'),
    2534034: ('1465128', 'Ursus'),
    2536107: ('1465138', 'Ursynów'),
    2579782: ('1465148', 'Wawer'),
    2579783: ('1465158', 'Wesoła'),
    2536108: ('1465168', 'Wilanów'),
    2534035: ('1465178', 'Włochy'),
    2531982: ('1465188', 'Wola'),
    2531983: ('1465198', 'Żoliborz'),
}
WARSAW_QUERY = ('[out:json][timeout:16];area(3600336075)->.city;'
                '(rel(336075);rel(area.city)["boundary"="administrative"]'
                '["admin_level"="9"];);out body geom;')


def warsaw_outline(fetch, directory, city, aliases, bounds, relation_feature,
                   feature_bounds, city_children, subdivision_coverage, join_rings,
                   include_children=True):
    if not {'华沙', '華沙', 'warsaw', 'warszawa'}.intersection(
            str(value).strip().casefold() for value in (city, *aliases)):
        return None
    path = Path(directory) / 'warsaw-administrative-osm.json'
    cached = None
    try:
        raw = json.loads(path.read_text(encoding='utf-8'))
        cached = _outline(raw, bounds, relation_feature, feature_bounds, city_children,
                          subdivision_coverage, join_rings, include_children)
        if time.time() - raw.get('retrieved_at', 0) < 30 * 86400:
            return cached
    except (OSError, ValueError, KeyError, TypeError):
        pass
    deadline = time.monotonic() + 35
    errors = []
    for endpoint in ('https://maps.mail.ru/osm/tools/overpass/api/interpreter',
                     'https://overpass-api.de/api/interpreter',
                     'https://overpass.private.coffee/api/interpreter'):
        remaining = deadline - time.monotonic()
        if remaining < 2:
            break
        try:
            url = endpoint + '?' + urllib.parse.urlencode({'data': WARSAW_QUERY})
            payload, _ = fetch(url, timeout=min(12, remaining), max_bytes=6_000_000)
            raw = json.loads(payload)
            raw.update(retrieved_at=time.time(), geometry_source_url=url)
            result = _outline(raw, bounds, relation_feature, feature_bounds, city_children,
                              subdivision_coverage, join_rings, include_children)
            path.parent.mkdir(parents=True, exist_ok=True)
            temporary = path.with_suffix('.tmp-' + str(time.time_ns()))
            try:
                temporary.write_text(json.dumps(raw, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
                temporary.replace(path)
            finally:
                temporary.unlink(missing_ok=True)
            return result
        except (OSError, ValueError, KeyError, TypeError) as error:
            errors.append(str(error)[:180])
    if cached:
        return {**cached, 'refresh_warning': '；'.join(errors), 'last_checked_at': time.time()}
    raise ValueError('华沙市辖区暂不可用：' + '；'.join(errors))


def _outline(raw, bounds, relation_feature, feature_bounds, city_children,
             subdivision_coverage, join_rings, include_children):
    if raw.get('remark'):
        raise ValueError(raw['remark'])
    elements = {item['id']: item for item in raw.get('elements', []) if item.get('type') == 'relation'}
    if set(elements) != {336075, *WARSAW_DISTRICTS}:
        raise ValueError('华沙市辖区返回不完整或行政单位已变化')
    features = {}
    for identifier, relation in elements.items():
        tags = relation.get('tags', {})
        code, name = ('1465', 'Warszawa') if identifier == 336075 else WARSAW_DISTRICTS[identifier]
        level = '6' if identifier == 336075 else '9'
        if (tags.get('boundary') != 'administrative' or tags.get('admin_level') != level
                or tags.get('teryt:terc') != code or tags.get('name:pl', tags.get('name')) != name):
            raise ValueError('华沙区划标识、行政层级或名称不符')
        segments = {'outer': [], 'inner': []}
        for member in relation.get('members', []):
            role = member.get('role') or 'outer'
            if member.get('type') != 'way' or role not in segments:
                continue
            points = member.get('geometry', [])
            if len(points) < 2 or any(not point or any(
                    not isinstance(point.get(key), (int, float)) or not math.isfinite(point[key])
                    or abs(point[key]) > limit for key, limit in (('lon', 180), ('lat', 90))) for point in points):
                raise ValueError('华沙区划缺少完整 WGS84 边界线段')
            segments[role].append([[point['lon'], point['lat']] for point in points])
        if not segments['outer'] or any(sum(len(ring) - 1 for ring in join_rings(parts))
                                       != sum(len(part) - 1 for part in parts) for parts in segments.values()):
            raise ValueError('华沙区划边界线段未全部闭合')
        feature = relation_feature(relation)
        if not feature:
            raise ValueError('华沙区划缺少有效多边形')
        feature['properties'].update(name=name, local_name=name, outline=identifier == 336075,
                                     administrative=True, teryt_code=code,
                                     region_type='city' if identifier == 336075 else 'dzielnica',
                                     source_url=f'https://www.openstreetmap.org/relation/{identifier}')
        features[identifier] = feature
    outer = features.pop(336075)
    outer['properties']['name'] = '华沙'
    scope = feature_bounds(outer)
    if bounds and not (scope[0] <= bounds[2] and scope[2] >= bounds[0]
                       and scope[1] <= bounds[3] and scope[3] >= bounds[1]):
        raise ValueError('华沙区划与所选地区范围不符')
    children = city_children(list(features.values()), outer)
    coverage = subdivision_coverage(children, outer)
    if len(children) != 18 or coverage < .95:
        raise ValueError('华沙市辖区未完整覆盖市界')
    credit = {'attribution': '© OpenStreetMap contributors · ODbL',
              'source_url': 'https://www.openstreetmap.org/relation/336075',
              'license_url': 'https://www.openstreetmap.org/copyright'}
    return {'status': 'ready', 'schema': 6, 'name': '华沙', 'country_code': 'PL',
            'source': 'osm', 'scope': 'city', 'stage': 'districts' if include_children else 'city',
            'district_count': 18 if include_children else 0, 'partial': False,
            'administrative': True, 'region_kind': '市辖区（Dzielnice）', 'boundary_kind': 'dzielnice',
            'coordinate_system': 'wgs84', 'coverage': coverage, **credit, 'sources': [credit],
            'geojson': {'type': 'FeatureCollection', 'coordinate_system': 'wgs84',
                        'features': [outer, *(children if include_children else [])]},
            'fetched_at': raw.get('retrieved_at'), 'data_year': None,
            'source_version': raw.get('osm3s', {}).get('timestamp_osm_base'),
            'geometry_source_url': raw.get('geometry_source_url'),
            'outer_geometry_source_url': raw.get('geometry_source_url'),
            'scope_note': '华沙市内 18 个市辖区，保留波兰语区名；市界与内部区划使用同一份 WGS84 地理数据。',
            'message': '已加载华沙 18 个市辖区的真实边界与名称。' if include_children else '华沙城市外轮廓已加载。'}
