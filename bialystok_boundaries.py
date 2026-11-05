"""Bialystok's 29 osiedla, distinct from cadastral precincts and counties."""
import json
import time
import urllib.parse

DISTRICTS = {
    4050251: 'Piasta I', 4050252: 'Piasta II', 4067737: 'Bojary',
    4067757: 'Sienkiewicza', 4091285: 'Bema', 4091286: 'Białostoczek',
    4091287: 'Centrum', 4091288: 'Przydworcowe', 4109456: 'Mickiewicza',
    4109457: 'Piaski', 4109491: 'Kawaleryjskie', 4109492: 'Nowe Miasto',
    4109493: 'Zielone Wzgórza', 4109534: 'Leśna Dolina', 4109535: 'Starosielce',
    4109536: 'Słoneczny Stok', 4109617: 'Młodych', 4109618: 'Wysoki Stoczek',
    4109663: 'Antoniuk', 4109664: 'Bacieczki', 4109665: 'Dziesięciny I',
    4109666: 'Dziesięciny II', 4109667: 'Zawady', 4109795: 'Jaroszówka',
    4109796: 'Skorupy', 4109797: 'Wygoda', 4762593: 'Dojlidy Górne',
    4762594: 'Dojlidy', 12320011: 'Bagnówka',
}
PARENT = 1429268
QUERY = '[out:json][timeout:20];rel(id:' + ','.join(map(str, sorted({PARENT, *DISTRICTS}))) + ');out body geom;'


def bialystok_outline(fetch, directory, city, aliases, bounds, relation_feature,
                      feature_bounds, city_children, coverage, include_children=True):
    if not {'bialystok', 'białystok', '比亚韦斯托克', '比亞韋斯托克'}.intersection(
            str(value).strip().casefold() for value in (city, *aliases)):
        return None
    def convert(raw):
        elements = {e['id']: e for e in raw.get('elements', []) if e.get('type') == 'relation'}
        if raw.get('remark') or set(elements) != {PARENT, *DISTRICTS}:
            raise ValueError('Białystok 市界及29个社区分区返回不完整')
        features = {}
        for identifier, element in elements.items():
            tags = element.get('tags', {})
            name = 'Białystok' if identifier == PARENT else DISTRICTS[identifier]
            level = '6' if identifier == PARENT else '9'
            if tags.get('boundary') != 'administrative' or tags.get('admin_level') != level or tags.get('name') != name:
                raise ValueError('Białystok 社区名称或层级已变化')
            if identifier == PARENT and (tags.get('teryt:terc') != '2061' or tags.get('wikidata') != 'Q761'):
                raise ValueError('Białystok 市界身份不符')
            feature = relation_feature(element)
            if not feature:
                raise ValueError('Białystok 社区面几何不完整')
            feature['properties'].update(name=name, local_name=name, outline=identifier == PARENT,
                administrative=True, region_type='city' if identifier == PARENT else 'osiedle',
                source_url=f'https://www.openstreetmap.org/relation/{identifier}')
            features[identifier] = feature
        outer = features.pop(PARENT)
        w, s, e, n = feature_bounds(outer)
        if not (22.9 < w < e < 23.4 and 52.9 < s < n < 53.4):
            raise ValueError('Białystok 市界坐标不符')
        if bounds and not (w <= bounds[2] and e >= bounds[0] and s <= bounds[3] and n >= bounds[1]):
            raise ValueError('Białystok 市界与所选地区不符')
        children = city_children(list(features.values()), outer)
        ratio = coverage(children, outer)
        if len(children) != 29 or ratio < .98:
            raise ValueError('Białystok 29个社区未完整覆盖市界')
        credit = {'attribution': '© OpenStreetMap contributors · ODbL',
                  'source_url': 'https://www.openstreetmap.org/relation/1429268',
                  'license_url': 'https://www.openstreetmap.org/copyright'}
        return {'status': 'ready', 'schema': 6, 'name': 'Białystok', 'country_code': 'PL',
            'source': 'bialystok_osm_osiedla', 'scope': 'districts' if include_children else 'city',
            'stage': 'districts' if include_children else 'city', 'partial': False,
            'administrative': True, 'region_kind': '社区分区（Osiedla）', 'boundary_kind': 'osiedla',
            'district_count': 29 if include_children else 0, 'coverage': ratio,
            'coordinate_system': 'wgs84', 'fetched_at': raw['retrieved_at'],
            'data_year': None, 'source_version': raw.get('osm3s', {}).get('timestamp_osm_base'),
            **credit, 'sources': [credit], 'geometry_source_url': raw.get('geometry_source_url'),
            'geojson': {'type': 'FeatureCollection', 'coordinate_system': 'wgs84',
                        'features': [outer, *(children if include_children else [])]},
            'scope_note': 'Białystok市内29个社区分区（osiedla），保留波兰语名称；边界来自OSM，不是地籍分区或周围县界。',
            'message': '已加载Białystok市内29个社区分区的真实边界与名称。'}
    path = directory / 'bialystok-osiedla-osm.json'
    cached = None
    try:
        raw = json.loads(path.read_text(encoding='utf-8'))
        cached = convert(raw)
        if time.time() - raw.get('retrieved_at', 0) < 30 * 86400:
            return cached
    except (OSError, ValueError, KeyError, TypeError):
        pass
    deadline = time.monotonic() + 40
    for base in ('https://maps.mail.ru/osm/tools/overpass/api/interpreter', 'https://overpass-api.de/api/interpreter'):
        remaining = deadline - time.monotonic()
        if remaining < 2:
            break
        try:
            url = base + '?' + urllib.parse.urlencode({'data': QUERY})
            payload, _ = fetch(url, timeout=min(23, remaining), max_bytes=8_000_000)
            raw = json.loads(payload)
            raw.update(retrieved_at=time.time(), geometry_source_url=url)
            result = convert(raw)
            temporary = path.with_name(path.name + '.' + str(time.time_ns()) + '.tmp')
            temporary.write_text(json.dumps(raw, ensure_ascii=False), encoding='utf-8')
            temporary.replace(path)
            return result
        except (OSError, ValueError, KeyError, TypeError):
            continue
    if cached:
        return {**cached, 'refresh_warning': '在线更新暂不可用，继续使用完整29社区边界缓存。'}
    raise ValueError('Białystok 社区边界暂不可用，请稍后重试。')
