"""Readable Oulu overview for the wider Waltti regional GTFS feed."""

SOURCE_ID = 'catalog-mdb-869'
URBAN_BOUNDS = [25.34, 64.91, 25.65, 65.13]


def describe_source(source):
    if source.get('id') != SOURCE_ID:
        return source
    return {**source, 'coverage_warning':
            'Waltti–Oulu 同时包含市区及周边地区公交。默认地图聚焦 Oulu 市区，每条主要线路只显示一个代表方向；可切换骨干线、完整方向或全部区域线路。'}


def describe_network(network):
    source = network.get('source') or {}
    region = network.get('region') or {}
    city = str(region.get('directory_city') or region.get('city') or '').split(' · ')[0].casefold()
    if source.get('id') != SOURCE_ID or region.get('country_code') != 'FI' or city != 'oulu':
        return network
    network['source'] = {**describe_source(source), 'oulu_urban_overview': True,
                         'map_city_display_bounds': URBAN_BOUNDS}
    return network
