"""Vaasa's twelve major districts from reviewed OpenStreetMap relations."""

import json
from pathlib import Path


def vaasa_outline(web_dir, code, city, bounds=None, include_children=True):
    if code != 'FI' or str(city).strip().casefold() not in {'vaasa', 'vasa'}:
        return None
    path = Path(web_dir) / 'vaasa-districts.geojson'
    data = json.loads(path.read_text(encoding='utf-8'))
    features = data['features']
    outer = [feature for feature in features if feature.get('properties', {}).get('outline')]
    districts = [feature for feature in features if not feature.get('properties', {}).get('outline')]
    if len(outer) != 1 or len(districts) != 12 or len({f['properties']['osm_id'] for f in districts}) != 12:
        raise ValueError('Vaasa major-district geometry is incomplete')
    credit = {'attribution': '© OpenStreetMap contributors · ODbL',
              'source_url': 'https://www.openstreetmap.org/copyright'}
    note = ('显示 Vaasa 的 12 个 suuralue 大区边界；默认聚焦主城区，'
            'Vähäkyrö 等较远地区可缩小地图查看。边界来自 OpenStreetMap。')
    return {
        'status': 'ready', 'schema': 9, 'name': 'Vaasa · Ostrobothnia', 'country_code': 'FI',
        'source': 'vaasa_osm_major_districts',
        'scope': 'districts' if include_children else 'city',
        'stage': 'districts' if include_children else 'city', 'partial': False,
        'district_count': 12 if include_children else 0,
        'region_kind': '城市大区（suuralue）',
        'boundary_kind': 'Vaasa major districts',
        'geojson': {'type': 'FeatureCollection',
                    'features': features if include_children else outer,
                    'city_display_bounds': data['city_display_bounds'],
                    'keep_city_outline': True},
        'attribution': credit['attribution'], 'source_url': credit['source_url'],
        'sources': [credit], 'scope_note': note, 'message': 'Vaasa 的 12 个大区边界已加载。',
        'fetched_at': path.stat().st_mtime,
    }
