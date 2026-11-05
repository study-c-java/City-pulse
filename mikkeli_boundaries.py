"""Mikkeli's numbered kaupunginosat from the municipal map service."""

import json
from pathlib import Path


def mikkeli_outline(web_dir, code, city, bounds=None, include_children=True):
    if code != 'FI' or str(city).strip().casefold() not in {'mikkeli', 'st. michel', 's:t michel'}:
        return None
    path = Path(web_dir) / 'mikkeli-districts.geojson'
    data = json.loads(path.read_text(encoding='utf-8'))
    features = data['features']
    outer = [feature for feature in features if feature.get('properties', {}).get('outline')]
    districts = [feature for feature in features if not feature.get('properties', {}).get('outline')]
    if len(outer) != 1 or len(districts) != 39 or len({f['properties']['code'] for f in districts}) != 39:
        raise ValueError('Mikkeli municipal district geometry is incomplete')
    credit = {'attribution': 'Mikkelin kaupunki · Mikkelin karttapalvelu',
              'source_url': 'https://mikkeli.asiointi.fi/IMS/'}
    note = ('显示 Mikkeli 市政府地图中的 39 个编号 kaupunginosa；主要集中在城区，'
            '并未覆盖整个合并后的市域。市政府图层仅给出编号。')
    return {
        'status': 'ready', 'schema': 8, 'name': 'Mikkeli · South Savo', 'country_code': 'FI',
        'source': 'mikkeli_municipal_kaupunginosat',
        'scope': 'districts' if include_children else 'city',
        'stage': 'districts' if include_children else 'city', 'partial': False,
        'district_count': 39 if include_children else 0,
        'region_kind': '城市分区（kaupunginosa）',
        'boundary_kind': 'Mikkeli municipal city districts',
        'geojson': {'type': 'FeatureCollection',
                    'features': features if include_children else outer,
                    'city_display_bounds': data['city_display_bounds'],
                    'keep_city_outline': True},
        'attribution': credit['attribution'], 'source_url': credit['source_url'],
        'sources': [credit], 'scope_note': note, 'message': 'Mikkeli 城市分区边界已加载。',
        'fetched_at': path.stat().st_mtime,
    }
