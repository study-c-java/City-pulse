"""Charlottetown municipal wards from the provincial electoral GIS layer."""
import json


def charlottetown_outline(web, code, city, include_children=True):
    name = str(city).split(' · ', 1)[0].strip().casefold()
    if code != 'CA' or name not in ('charlottetown', '夏洛特敦'):
        return None
    path = web / 'charlottetown-wards.geojson'
    data = json.loads(path.read_text(encoding='utf-8'))
    if not include_children:
        data['features'] = [feature for feature in data['features'] if feature['properties'].get('outline')]
    count = 10 if include_children else 0
    scope = 'districts' if include_children else 'city'
    return {'status': 'ready', 'schema': 14, 'name': 'Charlottetown', 'country_code': 'CA',
            'source': 'charlottetown_pei_municipal_wards', 'scope': scope, 'stage': scope,
            'partial': False, 'district_count': count, 'region_kind': '市政选区', 'geojson': data,
            'attribution': 'Government of Prince Edward Island · Municipal Electoral Wards and Polls',
            'source_url': data['source_url'],
            'scope_note': '按省政府 GIS 中的市政选区编号合并投票区边界，标注官方选区名称。',
            'message': 'Charlottetown 城市轮廓及 10 个市政选区已加载。' if count else 'Charlottetown 城市轮廓已加载。',
            'fetched_at': path.stat().st_mtime}
