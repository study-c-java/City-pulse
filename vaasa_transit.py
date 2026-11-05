"""Readable Vaasa city overview for Waltti's full regional GTFS feed."""

SOURCE_ID = 'catalog-mdb-1131'
CITY_BOUNDS = [21.50, 63.02, 21.84, 63.17]


def describe_source(source):
    if source.get('id') != SOURCE_ID:
        return source
    return {**source, 'coverage_warning':
            'Waltti–Vaasa 数据包包含市区、郊区及周边线路。默认地图显示市区 1–8 路各一个代表方向；可切换完整方向、单线或全部线路。'}


def describe_network(network):
    source = network.get('source') or {}
    region = network.get('region') or {}
    city = str(region.get('directory_city') or region.get('city') or '').split(' · ')[0].casefold()
    if source.get('id') != SOURCE_ID or region.get('country_code') != 'FI' or city not in ('vaasa', 'vasa'):
        return network
    network['source'] = {**describe_source(source), 'vaasa_urban_overview': True,
                         'map_city_display_bounds': CITY_BOUNDS}
    return network
