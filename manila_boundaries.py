"""Manila's city outline and sixteen named city districts."""

import json
from pathlib import Path


DISTRICTS = {
    'Binondo', 'Ermita', 'Intramuros', 'Malate', 'Paco', 'Pandacan',
    'Port Area', 'Quiapo', 'Sampaloc', 'San Andres Bukid', 'San Miguel',
    'San Nicolas', 'Santa Ana', 'Santa Cruz', 'Santa Mesa', 'Tondo',
}


def manila_outline(web_dir, code, city, bounds=None, include_children=True):
    if code != 'PH' or str(city).strip().casefold() not in ('manila', '马尼拉'):
        return None
    path = Path(web_dir) / 'manila-districts.geojson'
    data = json.loads(path.read_text(encoding='utf-8'))
    features = data['features']
    outer = [feature for feature in features if feature.get('properties', {}).get('outline')]
    children = [feature for feature in features if not feature.get('properties', {}).get('outline')]
    if len(outer) != 1 or {feature['properties']['name'] for feature in children} != DISTRICTS:
        raise ValueError('Manila 市界或十六个市内分区边界不完整')
    if {feature.get('id') for feature in features} != {
            'osm-relation-103703', 'osm-relation-103704', 'osm-relation-103706',
            'osm-relation-103707', 'osm-relation-1570467', 'osm-relation-104054',
            'osm-relation-104055', 'osm-relation-104058', 'osm-relation-104060',
            'osm-relation-104061', 'osm-relation-104062', 'osm-relation-104063',
            'osm-relation-104064', 'osm-relation-131573', 'osm-relation-141867',
            'osm-relation-186436', 'osm-relation-186448'}:
        raise ValueError('Manila 行政区关系身份未通过校验')
    credit = {'attribution': '© OpenStreetMap contributors · ODbL',
              'source_url': 'https://www.openstreetmap.org/relation/103703'}
    note = ('显示 Manila 市内 16 个传统行政分区；海湾水域属于市界，但不划入这些陆地区域。'
            '马尼拉教育局列有 16 个行政分区，菲律宾统计局的 14 个 submunicipalities 属于不同统计口径；'
            '本图边界采用 OpenStreetMap 社区数据。')
    return {
        'status': 'ready', 'schema': 7, 'name': 'Manila', 'country_code': 'PH',
        'source': 'manila_osm_districts', 'scope': 'districts' if include_children else 'city',
        'stage': 'districts' if include_children else 'city', 'partial': False,
        'district_count': len(children) if include_children else 0,
        'region_kind': '市内行政分区（Districts）', 'boundary_kind': 'Manila city districts',
        'geojson': {'type': 'FeatureCollection',
                    'features': features if include_children else outer,
                    'city_display_bounds': [120.94, 14.55, 121.035, 14.65]},
        'attribution': credit['attribution'], 'source_url': credit['source_url'],
        'sources': [credit], 'license': 'ODbL', 'scope_note': note,
        'message': ('Manila 市轮廓及 16 个市内行政分区边界已加载。'
                    if include_children else 'Manila 市轮廓已加载。'),
        'fetched_at': path.stat().st_mtime,
    }
