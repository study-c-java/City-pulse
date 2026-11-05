"""Named, identity-scoped OSM subdivisions for the requested Zhlobin district."""
import json
import time
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path

from regional_map_overrides import detailed_region


# Fifteen selsoviets plus the separately mapped city and urban settlement.
# Do not include individual village polygons, neighbouring districts or the
# former Verkhneolbyansky selsoviet, merged into Streshinsky in 2022.
ZHLOBIN_REGIONS = {
    5598358: ('Жлобин', 'city'),
    5598390: ('Стрешин', 'town'),
    6137679: ('Щедринский сельский Совет', 'selsoviet'),
    6140137: ('Краснобережский сельский Совет', 'selsoviet'),
    6149729: ('Коротковичский сельский Совет', 'selsoviet'),
    6152156: ('Лукский сельский Совет', 'selsoviet'),
    6152697: ('Малевичский сельский Совет', 'selsoviet'),
    6154764: ('Солонский сельский Совет', 'selsoviet'),
    6155126: ('Доброгощанский сельский Совет', 'selsoviet'),
    6174599: ('Папоротнянский сельский Совет', 'selsoviet'),
    6175614: ('Новомарковичский сельский Совет', 'selsoviet'),
    6185476: ('Стрешинский сельский Совет', 'selsoviet'),
    6316753: ('Октябрьский сельский Совет', 'selsoviet'),
    6316894: ('Майский сельский Совет', 'selsoviet'),
    6322095: ('Кировский сельский Совет', 'selsoviet'),
    6346386: ('Староруднянский сельский Совет', 'selsoviet'),
    6352455: ('Пиревичский сельский Совет', 'selsoviet'),
}


def zhlobin_outline(fetch, directory, city, aliases, bounds, relation_feature,
                    feature_bounds, city_children, subdivision_coverage, include_children=True):
    identity = detailed_region('BY', city, aliases)
    if not identity:
        return None
    path = Path(directory) / 'zhlobin-administrative-osm.json'
    cached = None
    try:
        raw = json.loads(path.read_text(encoding='utf-8'))
        cached = _outline(raw, identity, bounds, relation_feature, feature_bounds,
                          city_children, subdivision_coverage, include_children)
        if time.time() - raw.get('retrieved_at', 0) < 30 * 86400:
            return cached
    except (OSError, ValueError, KeyError, TypeError):
        pass
    # The parent identity scopes the query; the downloaded feed's extent is
    # never used to select, move or resize geographic boundaries.
    query = ('[out:json][timeout:16];area(3600059167)->.district;'
             '(relation(59167);relation(area.district)["boundary"="administrative"]'
             '["admin_level"="8"];);out body geom;')
    errors = []
    deadline = time.monotonic() + 35
    for endpoint in ('https://overpass.private.coffee/api/interpreter',
                     'https://maps.mail.ru/osm/tools/overpass/api/interpreter',
                     'https://overpass-api.de/api/interpreter'):
        remaining = deadline - time.monotonic()
        if remaining < 2:
            break
        try:
            url = endpoint + '?' + urllib.parse.urlencode({'data': query})
            payload, _ = fetch(url, timeout=min(12, remaining), max_bytes=6_000_000)
            raw = json.loads(payload)
            if raw.get('remark'):
                raise ValueError(raw['remark'])
            raw.update(retrieved_at=time.time(), geometry_source_url=url,
                       outer_geometry_source_url=url)
            result = _outline(raw, identity, bounds, relation_feature, feature_bounds,
                              city_children, subdivision_coverage, include_children)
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
    raise ValueError('日洛宾地区内部区划暂不可用：' + '；'.join(errors))


def _outline(raw, identity, bounds, relation_feature, feature_bounds,
             city_children, subdivision_coverage, include_children):
    elements = {r['id']: r for r in raw.get('elements', []) if r.get('type') == 'relation'}
    expected = {identity['osm_id'], *ZHLOBIN_REGIONS}
    if set(elements) != expected:
        raise ValueError('日洛宾地区区划返回不完整或行政单位已变化，保留原有地图')
    features = {}
    for identifier, relation in elements.items():
        tags = relation.get('tags', {})
        level = '6' if identifier == identity['osm_id'] else '8'
        if tags.get('addr:country') != 'BY' or tags.get('admin_level') != level:
            raise ValueError('日洛宾地区区划国家或层级不符')
        if identifier in ZHLOBIN_REGIONS and tags.get('name:ru') != ZHLOBIN_REGIONS[identifier][0]:
            raise ValueError('日洛宾地区行政单位名称已变化，需重新核对')
        ways = [m for m in relation.get('members', []) if m.get('type') == 'way' and m.get('role', 'outer') in ('', 'outer', 'inner')]
        if not ways or any(len(m.get('geometry', [])) < 2 for m in ways):
            raise ValueError('日洛宾地区行政边界缺少完整线段')
        feature = relation_feature(relation)
        if not feature:
            raise ValueError('日洛宾地区行政边界未闭合')
        full_name = tags.get('name:be') or tags['name']
        kind = 'district' if identifier == identity['osm_id'] else ZHLOBIN_REGIONS[identifier][1]
        name = full_name.removesuffix(' сельскі Савет') if kind == 'selsoviet' else full_name
        feature['properties'].update(name=name, local_name=full_name, name_ru=tags.get('name:ru'),
                                     region_type=kind, administrative=True,
                                     source_url=f'https://www.openstreetmap.org/relation/{identifier}')
        features[identifier] = feature
    outer = features.pop(identity['osm_id'])
    outer['properties'].update(name='Zhlobin District', outline=True)
    scope = feature_bounds(outer)
    if bounds and not (scope[0] <= bounds[2] and scope[2] >= bounds[0]
                       and scope[1] <= bounds[3] and scope[3] >= bounds[1]):
        raise ValueError('日洛宾地区区划与所选地区范围不符')
    children = city_children(list(features.values()), outer)
    coverage = subdivision_coverage(children, outer)
    if len(children) != 17 or coverage < .95:
        raise ValueError('日洛宾地区内部边界未完整覆盖，保留原有地图')
    source_url = 'https://www.openstreetmap.org/relation/59167'
    fetched_at = raw.get('retrieved_at', 0)
    version = raw.get('osm3s', {}).get('timestamp_osm_base')
    checked = datetime.fromtimestamp(fetched_at, timezone.utc).strftime('%Y-%m-%d')
    credit = {'attribution': '© OpenStreetMap contributors · ODbL',
              'source_url': source_url, 'license_url': 'https://www.openstreetmap.org/copyright'}
    return {'status': 'ready', 'schema': 6, 'name': 'Zhlobin District · Homyel Region',
            'country_code': 'BY', 'scope': 'city', 'stage': 'districts' if include_children else 'city',
            'source': 'osm', **credit, 'sources': [credit],
            'geojson': {'type': 'FeatureCollection', 'features': [outer, *(children if include_children else [])],
                        'coordinate_system': 'wgs84'},
            'coordinate_system': 'wgs84', 'partial': False, 'administrative': True,
            'district_count': 17 if include_children else 0, 'coverage': coverage,
            'region_kind': '乡级行政单位、市与镇', 'boundary_kind': 'selsoviets_and_settlements',
            'fetched_at': fetched_at, 'data_year': None, 'source_version': version,
            'geometry_source_url': raw.get('geometry_source_url'),
            'outer_geometry_source_url': raw.get('outer_geometry_source_url'),
            'scope_note': '15 个乡级行政单位及日洛宾市、Стрэшын 镇；保留当地名称。来源未注明区划年份。',
            'message': f'已加载 15 个乡级行政单位及 2 个市镇边界与名称（{checked} 获取）。' if include_children else '日洛宾地区外轮廓已加载。'}
