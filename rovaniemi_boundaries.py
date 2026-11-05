"""Rovaniemi municipal outline with named 2026 statistical postal areas."""

import json
from pathlib import Path


def rovaniemi_outline(web_dir, code, city, bounds=None, include_children=True):
    if code != 'FI' or str(city).strip().casefold() not in {'rovaniemi', '罗瓦涅米'}:
        return None
    path = Path(web_dir) / 'rovaniemi-postal-areas.geojson'
    data = json.loads(path.read_text(encoding='utf-8'))
    features = data['features']
    outer = [feature for feature in features if feature.get('properties', {}).get('outline')]
    areas = [feature for feature in features if not feature.get('properties', {}).get('outline')]
    if len(outer) != 1 or len(areas) != 47 or len({f['properties']['code'] for f in areas}) != 47:
        raise ValueError('Rovaniemi postal area geometry is incomplete')
    credit = {
        'attribution': 'Statistics Finland · Paavo 2026 · CC BY 4.0',
        'source_url': 'https://stat.fi/fi/palvelut/tilastodatapalvelut/paikkatietoaineistot/tilastointialueet/tilastolliset-postinumeroalueet',
    }
    note = ('显示统计局 2026 年归属 Rovaniemi 的 47 个有名称邮政区域；'
            '邮政区域是公开可用的市内参考分区，并非市政府的正式 kaupunginosa 或统计小区域。'
            '市域外轮廓来自 geoBoundaries gbOpen。')
    return {
        'status': 'ready', 'schema': 9, 'name': 'Rovaniemi · Lapland', 'country_code': 'FI',
        'source': 'rovaniemi_statfi_postal_2026',
        'scope': 'districts' if include_children else 'city',
        'stage': 'districts' if include_children else 'city', 'partial': False,
        'district_count': len(areas) if include_children else 0,
        'region_kind': '统计邮政区域（非行政区）',
        'boundary_kind': 'Statistics Finland postal areas 2026',
        'geojson': {'type': 'FeatureCollection',
                    'features': features if include_children else outer,
                    'city_display_bounds': data['city_display_bounds'],
                    'keep_city_outline': True},
        'attribution': credit['attribution'], 'source_url': credit['source_url'],
        'sources': [credit, {'attribution': 'geoBoundaries gbOpen · CC BY 4.0',
                             'source_url': 'https://www.geoboundaries.org/api.html'}],
        'license': 'CC BY 4.0', 'scope_note': note,
        'message': ('Rovaniemi 的 47 个邮政区域边界已加载。'
                    if include_children else 'Rovaniemi 市轮廓已加载。'),
        'fetched_at': path.stat().st_mtime,
    }
