"""Bogotá's twenty official localidades from the municipal GIS service."""

import json
from pathlib import Path


def bogota_outline(web_dir, code, city, bounds=None, include_children=True):
    if code != 'CO' or str(city).strip().casefold() not in {'bogota', 'bogotá', '波哥大'}:
        return None
    path = Path(web_dir) / 'bogota-localidades.geojson'
    data = json.loads(path.read_text(encoding='utf-8'))
    features = data['features']
    outer = [f for f in features if f.get('properties', {}).get('outline')]
    children = [f for f in features if not f.get('properties', {}).get('outline')]
    if (len(outer) != 1 or len(children) != 20
            or len({f['properties']['name'] for f in children}) != 20
            or {str(f['properties']['locality_code']) for f in children} !=
            {str(n) for n in range(1, 21)}):
        raise ValueError('Bogotá official localidades are incomplete')
    source_url = ('https://mapas.ambientebogota.gov.co/server/rest/services/'
                  'Territorializacion/Territorializacion_SDA_2025/FeatureServer/3')
    credit = {'attribution': 'Secretaría Distrital de Ambiente de Bogotá · Localidad',
              'source_url': source_url}
    return {
        'status': 'ready', 'schema': 7, 'name': 'Bogotá', 'country_code': 'CO',
        'source': 'bogota_official_localidades',
        'scope': 'districts' if include_children else 'city',
        'stage': 'districts' if include_children else 'city', 'partial': False,
        'district_count': 20 if include_children else 0,
        'region_kind': '市内行政区（localidades）',
        'boundary_kind': 'Bogotá localidades',
        'geojson': {'type': 'FeatureCollection',
                    'features': features if include_children else outer,
                    'city_display_bounds': data['city_display_bounds'],
                    'keep_city_outline': False},
        'attribution': credit['attribution'], 'source_url': source_url,
        'sources': [credit],
        'scope_note': ('显示波哥大官方 20 个 localidad 边界；默认视野聚焦城区，'
                       '南部 Sumapaz 仍保留在完整数据中，可缩小地图查看。'),
        'message': '波哥大 20 个 localidad 边界已加载。',
        'fetched_at': path.stat().st_mtime,
    }
