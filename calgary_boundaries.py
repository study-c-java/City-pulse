"""Calgary's official 14 municipal electoral wards, bundled for reliable display."""
import json

SOURCE = 'calgary_official_wards_v4'


def is_calgary(code, city):
    return code == 'CA' and str(city).split(' · ')[0].strip().casefold() in ('calgary', '卡尔加里', '卡加利')


def calgary_outline(web, code, city, bounds=None, include_children=True):
    if not is_calgary(code, city):
        return None
    path = web / 'calgary-wards.geojson'
    data = json.loads(path.read_text(encoding='utf-8'))
    wards = [f for f in data['features'] if not f['properties'].get('outline')]
    if {f['properties']['ward_num'] for f in wards} != set(range(1, 15)) or len(wards) != 14:
        raise ValueError('Calgary 官方市政选区边界不完整。')
    if not include_children:
        data = {**data, 'features': [f for f in data['features'] if f['properties'].get('outline')]}
    count = 14 if include_children else 0
    return {'status': 'ready', 'schema': 14, 'name': 'Calgary', 'country_code': 'CA',
            'source': SOURCE, 'scope': 'districts' if count else 'city',
            'stage': 'districts' if count else 'city', 'partial': False,
            'district_count': count, 'region_kind': '市政选区', 'geojson': data,
            'attribution': 'City of Calgary · Ward Boundaries / Community District Boundaries · Open Calgary Terms of Use',
            'source_url': 'https://data.calgary.ca/Government/Ward-Boundaries/tz8z-hyaz',
            'scope_note': '采用 Calgary 官方公布的 14 个市政选区。地图仅标注代表社区名，来自官方 Community District Boundaries，按空间归属选择面积较大的已建成住宅社区，便于识别，并非正式选区名称。',
            'message': f'Calgary 城市轮廓及 {count} 个官方市政选区边界已加载。' if count else 'Calgary 城市轮廓已加载。',
            'fetched_at': path.stat().st_mtime}
