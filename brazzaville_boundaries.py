"""Brazzaville municipality and its nine named arrondissements."""

import json
from pathlib import Path


NAMES = {
    'Makélékélé', 'Bacongo', 'Poto-Poto', 'Moungali', 'Ouenzé',
    'Talangaï', 'Mfilou', 'Madibou', 'Djiri',
}
IDS = {
    'osm-relation-16370691', 'osm-relation-16356192', 'osm-relation-16357002',
    'osm-relation-16357198', 'osm-relation-16359029', 'osm-relation-16362075',
    'osm-relation-16363022', 'osm-relation-16365154', 'osm-relation-16370379',
    'osm-relation-16370647',
}


def brazzaville_outline(web_dir, code, city, bounds=None, include_children=True):
    if code != 'CG' or str(city).strip().casefold() != 'brazzaville':
        return None
    path = Path(web_dir) / 'brazzaville-arrondissements.geojson'
    data = json.loads(path.read_text(encoding='utf-8'))
    features = data['features']
    outer = [feature for feature in features if feature.get('properties', {}).get('outline')]
    children = [feature for feature in features if not feature.get('properties', {}).get('outline')]
    if (len(outer) != 1 or {feature['properties']['name'] for feature in children} != NAMES
            or {feature.get('id') for feature in features} != IDS):
        raise ValueError('Brazzaville arrondissement boundaries are incomplete')
    credit = {'attribution': '© OpenStreetMap contributors · ODbL',
              'source_url': 'https://www.openstreetmap.org/relation/16370691'}
    note = ('显示 Brazzaville commune 的 9 个 arrondissement 行政区；'
            '城市及分区边界均采用 OpenStreetMap 社区关系数据。')
    return {
        'status': 'ready', 'schema': 7, 'name': 'Brazzaville', 'country_code': 'CG',
        'source': 'brazzaville_osm_arrondissements',
        'scope': 'districts' if include_children else 'city',
        'stage': 'districts' if include_children else 'city', 'partial': False,
        'district_count': 9 if include_children else 0,
        'region_kind': '市内行政区（arrondissements）',
        'boundary_kind': 'Brazzaville arrondissements',
        'geojson': {'type': 'FeatureCollection',
                    'features': features if include_children else outer,
                    'city_display_bounds': data['city_display_bounds'],
                    'keep_city_outline': True},
        'attribution': credit['attribution'], 'source_url': credit['source_url'],
        'sources': [credit], 'license': 'ODbL', 'scope_note': note,
        'message': 'Brazzaville 市界及 9 个行政区边界已加载。',
        'fetched_at': path.stat().st_mtime,
    }
