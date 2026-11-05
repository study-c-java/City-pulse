"""Readable Turku city overview for Föli's wider regional GTFS feed."""

SOURCE_ID = 'catalog-mdb-864'
CITY_BOUNDS = [21.75, 60.35, 22.50, 60.55]
CORE_LINES = ['1', '2', '3', '4', '5', '6', '6A', '8', '9', '10', '20', '22', '33', '39', '53']


def describe_source(source):
    if source.get('id') != SOURCE_ID:
        return source
    return {**source, 'coverage_warning':
            'Föli 数据包覆盖 Turku 及周边 Southwest Finland。默认地图聚焦 Turku 市区，显示 15 条高频骨干线路各一个代表方向；可切换完整方向、单条线路或全部区域网络。'}


def describe_network(network):
    source = network.get('source') or {}
    region = network.get('region') or {}
    city = str(region.get('directory_city') or region.get('city') or '').split(' · ')[0].casefold()
    if source.get('id') != SOURCE_ID or region.get('country_code') != 'FI' or city != 'turku':
        return network
    network['source'] = {**describe_source(source), 'turku_urban_overview': True,
                         'map_city_display_bounds': CITY_BOUNDS}
    return network
