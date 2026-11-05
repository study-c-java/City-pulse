"""Bydgoszcz's official council neighbourhood map, with its real coverage."""
import copy
import json
import time

BASE = 'https://www.bydgoszcz.pl/apps/osiedla-mapa/'
NAMES = {'Bocianowo-Śródmieście-Stare Miasto', 'Miedzyń-Prądy',
    'Bydgoszcz Wschód-Siernieczek', 'Wyżyny', 'Górzyskowo', 'Bartodzieje',
    'Czyżkówko', 'Leśne', 'Glinki-Rupienica', 'Stary Fordon', 'Łęgnowo-Wieś',
    'Łęgnowo', 'Brdyujście', 'Szwederowo', 'Tatrzańskie', 'Smukała-Opławiec-Janowo',
    'Nowy Fordon', 'Terenów Nadwiślańskich', 'Bielawy', 'Wilczak-Jary', 'Osowa Góra',
    'Kapuściska', 'Błonie', 'Jachcice', 'Wzgórze Wolności', 'Okole', 'Piaski',
    'Zimne Wody-Czersko Polskie', 'Flisy'}


def bydgoszcz_outline(fetch, directory, city, aliases, feature_bounds, city_children, coverage):
    if not {'bydgoszcz', '比得哥什', '比德哥什'}.intersection(str(x).strip().casefold() for x in (city, *aliases)):
        return None
    def read(layer):
        path = directory / ('bydgoszcz-' + layer + '.json')
        cached = None
        try:
            cached = json.loads(path.read_text(encoding='utf-8'))
            if cached.get('features') and time.time() - path.stat().st_mtime < 30 * 86400:
                return cached
        except (OSError, ValueError):
            pass
        try:
            payload, _ = fetch(BASE + 'data/' + layer + '.js', timeout=25, max_bytes=8_000_000)
            text = payload.decode('utf-8-sig')
            data = json.loads(text[text.index('{'):].strip().rstrip(';'))
            if not data.get('features'):
                raise ValueError('官方社区数据为空')
            temporary = path.with_name(path.name + '.' + str(time.time_ns()) + '.tmp')
            temporary.write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
            temporary.replace(path)
            return data
        except (OSError, ValueError):
            if cached and cached.get('features'):
                return cached
            raise
    raw = read('graniceradosiedli_2')
    city_raw = read('granicamiasta_3')
    if len(raw['features']) != 29 or {f['properties'].get('nazwa') for f in raw['features']} != NAMES:
        raise ValueError('Bydgoszcz 官方29社区名单已变化或返回不完整')
    if len(city_raw['features']) != 1:
        raise ValueError('Bydgoszcz 官方市界不完整')
    outer = copy.deepcopy(city_raw['features'][0])
    outer.update(id='bydgoszcz-official-city')
    outer['properties'].update(name='Bydgoszcz', outline=True)
    w, s, e, n = feature_bounds(outer)
    if not (17.7 < w < e < 18.4 and 52.9 < s < n < 53.4):
        raise ValueError('Bydgoszcz 市界坐标不符')
    children = copy.deepcopy(raw['features'])
    for feature in children:
        name = feature['properties']['nazwa']
        feature.update(id='bydgoszcz-osiedle-' + str(feature['properties']['fid']))
        feature['properties'].update(name='Tereny Nadwiślańskie' if name == 'Terenów Nadwiślańskich' else name,
                                     local_name=name, outline=False, region_type='osiedle')
    children = city_children(children, outer)
    ratio = coverage(children, outer)
    if len(children) != 29 or ratio < .8:
        raise ValueError('Bydgoszcz 官方社区与市界位置不符')
    credit = {'attribution': 'Miasto Bydgoszcz · 官方社区议会边界地图', 'source_url': BASE}
    return {'status': 'ready', 'schema': 6, 'name': 'Bydgoszcz', 'country_code': 'PL',
        'source': 'bydgoszcz_official', 'scope': 'districts', 'stage': 'districts',
        'district_count': 29, 'partial': False, 'administrative': True,
        'region_kind': '社区议会分区（Osiedla）', 'boundary_kind': 'osiedla',
        'coordinate_system': 'wgs84', 'coverage': ratio, 'coverage_policy': 'official_source_defined',
        **credit, 'sources': [credit], 'fetched_at': time.time(),
        'data_year': None, 'outer_source_date': outer['properties'].get('date_created'),
        'geometry_source_url': BASE + 'data/graniceradosiedli_2.js',
        'outer_geometry_source_url': BASE + 'data/granicamiasta_3.js',
        'geojson': {'type': 'FeatureCollection', 'coordinate_system': 'wgs84',
                    'keep_city_outline': True, 'features': [outer, *children]},
        'scope_note': '已加载官方29个社区议会分区。官方社区面未覆盖全部市域，保留同源市界显示其余范围，不人为填充分区；市界数据日期为2024-03-20，社区图层未注明年份。',
        'message': '已加载Bydgoszcz官方29个社区议会分区及名称。'}
