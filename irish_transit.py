"""Display policy for the publisher's Luas feed; raw GTFS fields stay intact."""
import urllib.parse


LUAS_PATHS = {'/transitdata/data/gtfs_luas.zip', '/transitdata/google_transit_luas.zip'}
LUAS_COLORS = {'green': '#00843D', 'red': '#D71920'}
LUAS_NAMES = {'green': 'LUAS 绿线', 'red': 'LUAS 红线'}


def is_luas_source(source):
    if source.get('country_code') != 'IE' or source.get('kind') != 'gtfs':
        return False
    for url in [source.get('url'), *(source.get('download_urls') or [])]:
        parsed = urllib.parse.urlsplit(url or '')
        if (parsed.hostname in ('www.transportforireland.ie', 'transportforireland.ie')
                and parsed.path.casefold() in LUAS_PATHS):
            return True
    return False


def describe_source(source):
    if not is_luas_source(source):
        return source
    return {**source, 'original_name': source.get('original_name') or source.get('name'),
            'name': 'Transport for Ireland · LUAS 都柏林轻轨（红线、绿线）',
            'coverage': '大都柏林地区；LUAS 红线及绿线，含市界外的终点和支线',
            'coverage_warning': 'LUAS 是轻轨 / 有轨电车。此源包含红线、绿线，不包含 Irish Rail / DART 或尚未运营的 MetroLink。',
            'types': ['轻轨 / 有轨电车', '红线与绿线', 'GTFS 静态时刻表', '站点与实际轨道几何'],
            'featured': True, 'fit_complete_urban_network': True, 'transit_system': 'luas',
            'match_basis': '都柏林 LUAS 城市专用数据源'}


def route_style(source, route):
    if not is_luas_source(source) or str(route.get('route_type')) != '0':
        return {}
    key = (route.get('route_short_name') or '').strip().casefold()
    if key not in LUAS_COLORS:
        return {}
    return {'display_name': LUAS_NAMES[key], 'display_color': LUAS_COLORS[key],
            'display_color_source': 'LUAS 官方红线 / 绿线名称；原GTFS未提供颜色'}
