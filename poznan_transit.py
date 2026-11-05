"""Readable default view for Poznań's combined bus and tram GTFS feed."""


def describe_source(source):
    if source.get('id') != 'catalog-mdb-982' or source.get('country_code') != 'PL':
        return source
    return {**source,
            'default_transport_mode': 'tram',
            'tram_representative_overview': True,
            'group_directional_routes': True,
            'coverage_warning': '数据包含公交和有轨电车。默认每条电车线路显示一个班次最多的代表方向；可切换完整电车、公交、全部交通或单条线路。'}


def describe_network(network):
    source = network.get('source') or {}
    if source.get('id') != 'catalog-mdb-982' or source.get('country_code') != 'PL':
        return network
    network['source'] = describe_source(source)
    for line in network.get('lines', []):
        if line.get('route_id') is not None:
            line['color_group_id'] = 'poznan-route-' + str(line['route_id'])
    return network
