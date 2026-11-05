"""Verified Sucre bus routes from a local OpenStreetMap relation snapshot."""

import json
import re
from pathlib import Path


SOURCE_ID = 'osm-sucre-bus'
SNAPSHOT = 'sucre-bus-osm.json'
PALETTE = ('#2360a5', '#b83f45', '#2a8b65', '#9a58a4', '#ba7625',
           '#168ca3', '#849632', '#9a496c', '#6046ae', '#3f8060')


def sources(code, city):
    if code != 'BO' or city.strip().casefold() not in ('sucre', '苏克雷', '蘇克雷'):
        return []
    return [{
        'id': SOURCE_ID,
        'name': 'OpenStreetMap · 苏克雷公交线路',
        'kind': 'osm',
        'provider': 'OpenStreetMap 社区',
        'country_code': 'BO',
        'country': '玻利维亚',
        'city': city,
        'license': 'ODbL',
        'auth_required': False,
        'url': 'https://www.openstreetmap.org/copyright',
        'rt': None,
        'registries': ['OpenStreetMap'],
        'match_basis': '已核实的 BO:CH:Sucre 公交线路关系',
        'types': ['公交真实线路几何', '已收录站点名称（不含时刻表）'],
        'updated': '2026-10-22 OSM 快照',
        'coverage': '苏克雷城区已映射的公交线路及其双向支线',
        'coverage_warning': '包含 36 条公交方向关系的快照，不代表全部现行线路；多数关系只标注端点站。无 GTFS 时刻表或实时到站。',
        'route_modes': ['bus'],
        'featured': True,
        'default_route_groups': True,
    }]


def read_snapshot(directory):
    path = Path(directory) / SNAPSHOT
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError) as exc:
        raise ValueError('苏克雷公交快照不可用，请重新生成本地线路数据。') from exc
    relations = [row for row in data.get('elements', []) if row.get('type') == 'relation']
    if len(relations) < 30 or any(row.get('tags', {}).get('route') != 'bus'
                                  for row in relations):
        raise ValueError('苏克雷公交快照缺少已核实的线路关系。')
    return {'elements': data['elements']}


def annotate(network, raw):
    tags = {str(row['id']): row.get('tags', {}) for row in raw['elements']
            if row.get('type') == 'relation'}
    def route_ref(row):
        if row.get('ref'):
            return row['ref']
        match = re.match(r'(?:bus|línea|linea)\s+([0-9]+(?:\s+[A-Za-z]+)?)\b',
                         row.get('name', ''), re.IGNORECASE)
        return match.group(1) if match else row.get('name', '')

    refs = sorted({route_ref(row) for row in tags.values()})
    colors = {ref: PALETTE[index % len(PALETTE)] for index, ref in enumerate(refs)}
    for line in network['lines']:
        row = tags.get(line['id'], {})
        ref = route_ref(row)
        if ref:
            line['display_short_name'] = ref
            line['route_id'] = 'sucre-bus-' + ref
            line['color_group_id'] = line['route_id']
            line['physical_line_id'] = line['route_id']
            line['color'] = colors[ref]
    return network
