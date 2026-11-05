"""Elbląg cadastral sections from Poland's public PRG boundary service."""
import json
import time
import urllib.parse
from pathlib import Path

BASE = 'https://wody.gios.gov.pl/arcgis/rest/services/Geoportal/GIOS_prg/MapServer'
CITY_CODE = '286101_1'
SECTION_CODES = {f'{CITY_CODE}.{number:04d}' for number in range(1, 35)}
# Named city parts from Elbląg's public municipal WFS "Części miasta" layer.
# These are label locations, not boundaries for the numbered cadastral sections.
CITY_PART_LABELS = (
    ('Leszków', 19.459840, 54.238982),
    ('Jelenia Dolina', 19.468474, 54.248199),
    ('Rubno Wielkie', 19.385138, 54.208709),
    ('Rakowo', 19.411518, 54.176587),
    ('Bielany', 19.432421, 54.192464),
    ('Dąbrowa', 19.473507, 54.186192),
    ('Dębice', 19.449996, 54.169252),
    ('Próchnik', 19.453295, 54.243199),
    ('Zajazd', 19.438075, 54.204597),
    ('Zawodzie', 19.382340, 54.162387),
    ('Stagnity', 19.498138, 54.173811),
    ('Drewnik', 19.427237, 54.197622),
    ('Krasny Las', 19.452492, 54.225006),
)
CITY_PARTS_SOURCE = ('https://portalmapowy.elblag.eu/geoserver/ows?service=WFS'
                     '&version=2.0.0&request=GetFeature'
                     '&typeNames=esip:sip_mapa_v_195_miejscowosc')


def elblag_outline(fetch, directory, city, feature_bounds, city_children, coverage,
                   include_children=True):
    aliases = {'elblag', 'elbląg', '埃尔布隆格', '埃尔布隆格市'}
    if str(city).strip().casefold() not in aliases:
        return None
    directory = Path(directory)

    def convert(city_raw, sections_raw, stamp):
        city_features = city_raw.get('features', [])
        all_sections = sections_raw.get('features', [])
        sections = [f for f in all_sections
                    if f.get('properties', {}).get('jpt_kod_je') in SECTION_CODES]
        codes = {f.get('properties', {}).get('jpt_kod_je') for f in sections}
        if len(city_features) != 1 or codes != SECTION_CODES:
            raise ValueError('PRG 未返回完整的 Elbląg 市界或34个地籍区')
        outer = city_features[0]
        outer = {'type': 'Feature', 'id': 'elblag-prg-city',
                 'properties': {'name': 'Elbląg', 'local_name': 'Elbląg', 'outline': True},
                 'geometry': outer.get('geometry')}
        bounds = feature_bounds(outer)
        if not (19.3 < bounds[0] < 19.5 < bounds[2] < 19.6
                and 54.1 < bounds[1] < 54.2 < bounds[3] < 54.3):
            raise ValueError('PRG 市界坐标或位置不符')
        children = []
        for feature in sections:
            properties = feature.get('properties', {})
            code = properties.get('jpt_kod_je')
            number = int(code.rsplit('.', 1)[1])
            name = f'地籍区 {number}'
            children.append({'type': 'Feature', 'id': 'elblag-obręb-' + str(number),
                             'properties': {'name': name, 'local_name': str(number),
                                            'cadastral_code': code, 'outline': False,
                                            'region_type': 'cadastral_section',
                                            'hide_label': True},
                             'geometry': feature.get('geometry')})
        children.sort(key=lambda f: int(f['properties']['local_name']))
        children = city_children(children, outer)
        ratio = coverage(children, outer)
        if len(children) != 34 or ratio < .95:
            raise ValueError('PRG 地籍区未完整覆盖 Elbląg 市界')
        source = {'attribution': 'Główny Urząd Geodezji i Kartografii · PRG · Obręby ewidencyjne',
                  'source_url': BASE}
        names_source = {'attribution': 'Miasto Elbląg · Części miasta',
                        'source_url': CITY_PARTS_SOURCE}
        return {'status': 'ready', 'schema': 7, 'name': 'Elbląg', 'country_code': 'PL',
                'source': 'elblag_prg_cadastral',
                'scope': 'districts' if include_children else 'city',
                'stage': 'districts' if include_children else 'city',
                'district_count': 34 if include_children else 0,
                'partial': False, 'administrative': False,
                'region_kind': '地籍分区（Obręby ewidencyjne，非行政区）',
                'boundary_kind': 'cadastral_sections', 'coordinate_system': 'wgs84',
                'coverage': ratio, **source, 'sources': [source, names_source], 'fetched_at': stamp,
                'data_year': None,
                'geometry_source_url': BASE + '/4/query',
                'outer_geometry_source_url': BASE + '/3/query',
                'scope_note': 'Elbląg 没有法定区县或行政 Osiedla。细线是34个仅以编号登记的地籍分区，数字不作为地名显示；文字是市政府“Części miasta”图层中可核实的地名点，不表示对应地籍区的名称或边界。',
                'geojson': {'type': 'FeatureCollection', 'coordinate_system': 'wgs84',
                            'keep_city_outline': True,
                            'label_points': ([{'name': name, 'lon': lon, 'lat': lat}
                                              for name, lon, lat in CITY_PART_LABELS]
                                             if include_children else []),
                            'features': [outer, *(children if include_children else [])]},
                'message': '已加载 Elbląg 市界、34个无地名的地籍分区边界与13处真实城市地名。'
                           if include_children else 'Elbląg 市界已加载。'}

    city_path = directory / 'elblag-prg-city.json'
    sections_path = directory / 'elblag-prg-obreby.json'
    cached = None
    try:
        city_raw = json.loads(city_path.read_text(encoding='utf-8'))
        sections_raw = json.loads(sections_path.read_text(encoding='utf-8'))
        stamp = min(city_path.stat().st_mtime, sections_path.stat().st_mtime)
        cached = convert(city_raw, sections_raw, stamp)
        if time.time() - stamp < 30 * 86400:
            return cached
    except (OSError, ValueError, KeyError, TypeError):
        pass

    try:
        requests = [
            ('3', "jpt_kod_je='286101_1'", city_path),
            ('4', "jpt_kod_je LIKE '286101_1.%'", sections_path),
        ]
        payloads = []
        for layer, where, path in requests:
            params = urllib.parse.urlencode({'f': 'geojson', 'where': where,
                'outFields': 'jpt_kod_je,jpt_nazwa_', 'returnGeometry': 'true', 'outSR': '4326'})
            payload, _ = fetch(f'{BASE}/{layer}/query?{params}', timeout=25,
                               max_bytes=8_000_000)
            data = json.loads(payload)
            if data.get('error'):
                raise ValueError(data['error'].get('message', 'PRG 请求失败'))
            payloads.append((data, path))
        result = convert(payloads[0][0], payloads[1][0], time.time())
        for data, path in payloads:
            temporary = path.with_name(path.name + '.' + str(time.time_ns()) + '.tmp')
            try:
                temporary.write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
                temporary.replace(path)
            finally:
                temporary.unlink(missing_ok=True)
        return result
    except (OSError, ValueError, KeyError, TypeError) as error:
        if cached:
            return {**cached, 'refresh_warning': str(error)[:250], 'last_checked_at': time.time()}
        raise ValueError('Elbląg PRG 地籍边界暂不可用：' + str(error)) from error
