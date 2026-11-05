"""Readable Bordeaux default for the regional TBM GTFS feed."""

SOURCE_ID = 'catalog-tdg-83024'


def describe_source(source):
    if source.get('id') != SOURCE_ID:
        return source
    return {**source, 'coverage_warning':
            'TBM 数据包含整个都会区的公交、有轨电车及轮渡。波尔多默认以每条有轨电车线路的一个代表方向显示城市概览；可切换完整电车、公交、单条线路或全部交通。'}


def describe_network(network):
    source = network.get('source') or {}
    region = network.get('region') or {}
    if (source.get('id') != SOURCE_ID or region.get('country_code') != 'FR'
            or (region.get('directory_city') or region.get('city') or '').split(' · ')[0]
            not in ('Bordeaux', '波尔多')):
        return network
    network['source'] = {**describe_source(source),
                         'default_transport_mode': 'tram',
                         'tram_representative_overview': True,
                         'group_directional_routes': True}
    return network
