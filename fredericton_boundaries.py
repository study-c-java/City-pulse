"""Fredericton municipal wards from the city's open GIS layer."""
import json


def fredericton_outline(web, code, city, include_children=True):
    name = str(city).split(' · ', 1)[0].strip().casefold()
    if code != 'CA' or name not in ('fredericton', 'frédéricton', '弗雷德里克顿'):
        return None
    path = web / 'fredericton-wards.geojson'
    data = json.loads(path.read_text(encoding='utf-8'))
    if not include_children:
        data['features'] = [feature for feature in data['features'] if feature['properties'].get('outline')]
    count = len(data['features']) - 1
    scope = 'districts' if count else 'city'
    message = f'Fredericton 城市轮廓及 {count} 个市政选区已加载。' if count else 'Fredericton 城市轮廓已加载。'
    return {'status': 'ready', 'schema': 14, 'name': 'Fredericton', 'country_code': 'CA',
            'source': 'fredericton_official_wards', 'scope': scope, 'stage': scope,
            'partial': False, 'district_count': count, 'region_kind': '市政选区', 'geojson': data,
            'attribution': 'City of Fredericton · Wards', 'source_url': data['source_url'],
            'scope_note': '采用 Fredericton 市政府发布的市政选区边界，标注选区名称。',
            'message': message, 'fetched_at': path.stat().st_mtime}
