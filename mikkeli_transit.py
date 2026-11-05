"""Keep Mikkeli's city bus overview distinct from its regional GTFS routes."""

SOURCE_ID = 'catalog-mdb-1130'


def describe_source(source):
    if source.get('id') != SOURCE_ID:
        return source
    return {**source, 'coverage_warning':
            '数据包同时包含 Mikkeli 市内与周边地区公交。默认地图显示市内常规线路各一个代表方向；可切换全部方向、Moppe 或完整区域线路。'}


def describe_network(network):
    source = network.get('source') or {}
    region = network.get('region') or {}
    city = str(region.get('directory_city') or region.get('city') or '').split(' · ')[0].casefold()
    if source.get('id') != SOURCE_ID or region.get('country_code') != 'FI' or city not in ('mikkeli', 'st. michel', 's:t michel'):
        return network
    network['source'] = {**describe_source(source), 'mikkeli_local_overview': True,
                         'background_city_only': True}
    return network
