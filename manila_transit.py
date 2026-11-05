"""Choose a readable default view for Manila's mixed GTFS feed."""

SOURCE_ID = 'catalog-mdb-1106'


def is_manila(code, city):
    return code == 'PH' and (city or '').split(' · ')[0].casefold() in ('manila', '马尼拉')


def describe_source(source):
    if source.get('id') != SOURCE_ID:
        return source
    return {**source, 'coverage_warning':
            '此数据包同时包含大量公交和轨道线路。地图默认只显示带轨迹的 LRT 1、LRT 2、MRT-3 各一个代表方向；可切换 PNR MC、公交或完整数据。'}


def describe_network(network):
    source = network.get('source') or {}
    region = network.get('region') or {}
    if source.get('id') != SOURCE_ID or not is_manila(region.get('country_code'), region.get('directory_city') or region.get('city')):
        return network
    network['source'] = {**describe_source(source), 'manila_rail_overview': True}
    return network
