"""St. John's municipal wards from the city's official GIS service."""
import json


def st_johns_outline(web, code, city, include_children=True):
    city_str = str(city).strip()
    name = city_str.split(' · ', 1)[0].strip().casefold()
    is_st_johns = (
        name in ("st. john's", "st john's", "st. johns", "st johns", "saint john's", "saint johns", "圣约翰斯")
        or (name in ("st. john", "saint john") and 'newfoundland' in city_str.casefold())
    )
    if code != 'CA' or not is_st_johns:
        return None
    path = web / 'st-johns-wards.geojson'
    data = json.loads(path.read_text(encoding='utf-8'))
    if not include_children:
        data['features'] = [feature for feature in data['features'] if feature['properties'].get('outline')]
    count = len(data['features']) - 1 if include_children else 0
    scope = 'districts' if count else 'city'
    message = f"St. John's 城市轮廓及 {count} 个市政选区已加载。" if count else "St. John's 城市轮廓已加载。"
    return {
        'status': 'ready',
        'schema': 14,
        'name': "St. John's",
        'country_code': 'CA',
        'source': 'st_johns_official_wards',
        'scope': scope,
        'stage': scope,
        'partial': False,
        'district_count': count,
        'region_kind': '市政选区',
        'geojson': data,
        'attribution': "City of St. John's · Ward Boundaries · MapCentre",
        'source_url': data['source_url'],
        'scope_note': '采用圣约翰斯市政府官方 MapCentre 发布的市政选区（Wards）边界，标注选区名称及外轮廓。',
        'message': message,
        'fetched_at': path.stat().st_mtime
    }
