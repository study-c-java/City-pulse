"""Official Helsinki municipality and peruspiiri boundaries for the city map."""

import json
from pathlib import Path


ALIASES = {'helsinki', 'helsingfors', '赫尔辛基'}


def helsinki_outline(web_dir, code, city, bounds=None, include_children=True):
    if code != 'FI' or str(city).strip().casefold() not in ALIASES:
        return None
    path = Path(web_dir) / 'helsinki-districts.geojson'
    data = json.loads(path.read_text(encoding='utf-8'))
    features = data['features']
    outer = [item for item in features if item.get('properties', {}).get('outline')]
    districts = [item for item in features if not item.get('properties', {}).get('outline')]
    if len(outer) != 1 or len(districts) != 34 or len({item['properties']['code'] for item in districts}) != 34:
        raise ValueError('Helsinki municipality or 34 basic districts are incomplete')
    credit = {'attribution': 'City of Helsinki Service Map · CC BY 4.0',
              'source_url': 'https://api.hel.fi/servicemap/v2/administrative_division/'}
    return {
        'status': 'ready', 'schema': 8, 'name': 'Helsinki', 'country_code': 'FI',
        'source': 'helsinki_official_peruspiiri',
        'scope': 'districts' if include_children else 'city',
        'stage': 'districts' if include_children else 'city', 'partial': False,
        'district_count': len(districts) if include_children else 0,
        'region_kind': '市内基础行政分区（peruspiiri）',
        'boundary_kind': 'Helsinki basic districts',
        'geojson': {'type': 'FeatureCollection',
                    'features': features if include_children else outer,
                    'city_display_bounds': [24.78, 60.12, 25.26, 60.30]},
        'attribution': credit['attribution'], 'source_url': credit['source_url'],
        'sources': [credit], 'license': 'CC BY 4.0',
        'scope_note': '显示赫尔辛基市官方 34 个 peruspiiri（基础行政分区），不包含邻近城市。',
        'message': ('赫尔辛基市轮廓及 34 个基础行政分区边界已加载。'
                    if include_children else '赫尔辛基市轮廓已加载。'),
        'fetched_at': path.stat().st_mtime,
    }
