"""Borough boundaries published by the City of Québec."""
import json


def quebec_city_outline(web, code, city, include_children=True):
    name = str(city).split(' · ', 1)[0].strip().casefold()
    if code != 'CA' or name not in ('quebec city', 'québec city', 'quebec', 'québec', '魁北克市', '魁北克'):
        return None
    path = web / 'quebec-city-boroughs.geojson'
    data = json.loads(path.read_text(encoding='utf-8'))
    if not include_children:
        data['features'] = [feature for feature in data['features'] if feature['properties'].get('outline')]
    count = len(data['features']) - 1
    scope = 'districts' if count else 'city'
    message = f'Québec 城市轮廓及 {count} 个市辖区已加载。' if count else 'Québec 城市轮廓已加载。'
    return {'status': 'ready', 'schema': 14, 'name': 'Quebec City', 'country_code': 'CA',
            'source': 'quebec_city_official_boroughs', 'scope': scope, 'stage': scope,
            'partial': False, 'district_count': count, 'region_kind': '市辖区', 'geojson': data,
            'attribution': 'Ville de Québec · Arrondissements · CC BY 4.0',
            'source_url': data['source_url'],
            'scope_note': '采用魁北克市政府发布的市辖区（arrondissements）边界及法语名称，市界由各区边界合并生成。',
            'message': message, 'fetched_at': path.stat().st_mtime}
