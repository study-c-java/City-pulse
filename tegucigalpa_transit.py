"""Partial Tegucigalpa bus geometry from the OSM primary API, without Overpass."""
import json
from pathlib import Path
from tegucigalpa_boundaries import is_tegucigalpa

SOURCE_ID = 'osm-tegucigalpa-bus-snapshot'
RELATION_ID = 11192358
SOURCE_URL = f'https://www.openstreetmap.org/relation/{RELATION_ID}'


def sources(code, city):
    if not is_tegucigalpa(code, city):
        return []
    return [{
        'id': SOURCE_ID, 'name': 'OpenStreetMap · Tegucigalpa 公交线路（部分）',
        'kind': 'osm', 'provider': 'OpenStreetMap 社区',
        'country': '洪都拉斯', 'country_code': 'HN', 'city': city,
        'license': 'ODbL', 'auth_required': False, 'url': SOURCE_URL, 'rt': None,
        'registries': ['OpenStreetMap 主站 API · 本地快照'],
        'match_basis': '已核实的当地公交线路关系',
        'types': ['公交线路几何', '不含已命名站点、时刻表或实时到站'],
        'updated': 'OSM 关系最后编辑于 2024-05-22；本地几何快照',
        'coverage': 'Tegucigalpa 城区 1 条 OSM 公交关系；不是城市全网',
        'coverage_warning': '仅有 1 条标记为 bus 的线路几何，原始关系未提供线路名称、编号和停站成员，不能据此确认当前运营状态。几何点不是车站；不代表全部公交线路。',
        'route_modes': ['bus'], 'featured': True,
    }]


def read_snapshot(directory):
    raw = json.loads((Path(directory) / 'tegucigalpa-bus-full.json').read_text(encoding='utf-8'))
    nodes = {row['id']: row for row in raw['elements'] if row['type'] == 'node'}
    ways = {row['id']: row for row in raw['elements'] if row['type'] == 'way'}
    relation = next(row for row in raw['elements']
                    if row['type'] == 'relation' and row['id'] == RELATION_ID)
    if relation.get('tags', {}).get('route') != 'bus':
        raise ValueError('Tegucigalpa 快照不是公交线路关系。')
    relation = {**relation, 'members': [dict(member) for member in relation['members']]}
    for member in relation['members']:
        if member['type'] == 'way':
            way = ways[member['ref']]
            member['geometry'] = [{'lat': nodes[node]['lat'], 'lon': nodes[node]['lon']}
                                  for node in way['nodes']]
        elif member['type'] == 'node':
            node = nodes[member['ref']]
            member.update(lat=node['lat'], lon=node['lon'], tags=node.get('tags', {}))
    # Standalone road ways must never become extra bus routes.
    return {'elements': [relation]}


def annotate(network):
    for line in network['lines']:
        line['name'] = f'未命名公交线路（OSM 关系 {RELATION_ID}）'
        line['color'] = '#2360a5'
    return network
