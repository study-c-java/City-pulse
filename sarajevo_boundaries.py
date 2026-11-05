"""The four municipalities of the City of Sarajevo from the federal GIS."""

import json
import time
import urllib.parse
from pathlib import Path


LAYER = 'https://gis.fmpu.gov.ba/server/rest/services/BiH_Angermeier/MapServer/19'
MUNICIPALITIES = {
    'STARI GRAD': 'Stari Grad',
    'CENTAR': 'Centar',
    'NOVO SARAJEVO': 'Novo Sarajevo',
    'NOVI GRAD': 'Novi Grad',
}


def sarajevo_outline(fetch, directory, city, feature_bounds, city_children, coverage, include_children=True):
    if str(city).strip().casefold() not in {'sarajevo', 'sarajewo', 'сарајево', '萨拉热窝', '塞拉耶佛'}:
        return None
    path = Path(directory) / 'sarajevo-federal-municipalities.json'

    def convert(raw, stamp):
        if raw.get('type') != 'FeatureCollection':
            raise ValueError('Sarajevo 官方 GIS 未返回面边界')
        selected = {}
        for feature in raw.get('features', []):
            props = feature.get('properties') or {}
            key = str(props.get('Ime') or '').strip().upper()
            if key not in MUNICIPALITIES or props.get('Kanton') != 'Kanton Sarajevo':
                continue
            geometry = feature.get('geometry') or {}
            if geometry.get('type') not in ('Polygon', 'MultiPolygon'):
                raise ValueError('Sarajevo 自治市边界不是面数据')
            box = feature_bounds(feature)
            if not (18.2 < box[0] < box[2] < 18.6 and 43.7 < box[1] < box[3] < 44.1):
                raise ValueError('Sarajevo 自治市坐标超出市区')
            selected[key] = {'type': 'Feature', 'id': 'sarajevo-municipality-' + key.lower().replace(' ', '-'),
                             'properties': {'name': MUNICIPALITIES[key], 'local_name': MUNICIPALITIES[key],
                                            'admin_level': 'municipality'}, 'geometry': geometry}
        if set(selected) != set(MUNICIPALITIES):
            raise ValueError('Sarajevo 官方 GIS 自治市数量或名称不符')
        children = [selected[key] for key in MUNICIPALITIES]
        # The separate city polygon in this service omits parts of Centar and
        # Stari Grad. Use the four constituent municipalities as the city extent.
        polygons = []
        for feature in children:
            geometry = feature['geometry']
            polygons.extend([geometry['coordinates']] if geometry['type'] == 'Polygon' else geometry['coordinates'])
        outer = {'type': 'Feature', 'id': 'sarajevo-city-federal-gis',
                 'properties': {'name': 'Sarajevo', 'outline': True},
                 'geometry': {'type': 'MultiPolygon', 'coordinates': polygons}}
        if len(city_children(children, outer)) != 4 or coverage(children, outer) < .99:
            raise ValueError('Sarajevo 自治市未覆盖城市范围')
        visible = children if include_children else []
        return {'status': 'ready', 'schema': 7, 'source': 'sarajevo_federal_gis',
                'name': 'Sarajevo', 'country_code': 'BA',
                'scope': 'districts' if visible else 'city',
                'stage': 'districts' if visible else 'city', 'partial': False,
                'district_count': len(visible), 'administrative': True,
                'region_kind': '自治市（općine）', 'coordinate_system': 'wgs84',
                'fetched_at': stamp,
                'attribution': 'Federalno ministarstvo prostornog uređenja · GIS · Općina',
                'source_url': LAYER, 'geometry_source_url': LAYER + '/query',
                'scope_note': 'Sarajevo 市所属四个自治市；官方 GIS 图层未标明区划年份。',
                'geojson': {'type': 'FeatureCollection', 'coordinate_system': 'wgs84',
                            'features': [outer, *visible]},
                'message': '已加载 Sarajevo 市及四个自治市的边界与名称。' if visible else 'Sarajevo 市界已加载。'}

    cached = None
    try:
        cached = convert(json.loads(path.read_text(encoding='utf-8')), path.stat().st_mtime)
        if time.time() - path.stat().st_mtime < 30 * 86400:
            return cached
    except (OSError, ValueError, KeyError, TypeError):
        pass
    try:
        params = urllib.parse.urlencode({'where': "Kanton LIKE '%Sarajevo%'", 'outFields': 'Ime,Kanton',
                                         'outSR': '4326', 'f': 'geojson'})
        payload, _ = fetch(LAYER + '/query?' + params, timeout=25, max_bytes=2_000_000)
        raw = json.loads(payload)
        result = convert(raw, time.time())
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix('.tmp')
        try:
            temporary.write_text(json.dumps(raw, ensure_ascii=False), encoding='utf-8')
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)
        return result
    except (OSError, ValueError, KeyError, TypeError) as error:
        if cached:
            return {**cached, 'refresh_warning': str(error), 'last_checked_at': time.time()}
        raise ValueError('Sarajevo 官方自治市边界暂不可用：' + str(error)) from error
