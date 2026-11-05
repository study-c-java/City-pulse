"""Lille's local ilévia feed and a city-focused rail overview."""

SOURCE_ID = 'catalog-tdg-81995'
REGIONAL_RAIL_ID = 'catalog-tdg-83620'


def is_lille(code, city):
    return code == 'FR' and (city or '').split(' · ')[0].casefold() in ('lille', '里尔')


def describe_source(source):
    if source.get('id') == SOURCE_ID:
        return {**source, 'name': 'ilévia · Lille 市内地铁、有轨电车与公交',
                'featured': True,
                'coverage_warning': 'ilévia 数据覆盖 Lille 都会区。默认仅显示主要城市轨道线路的代表方向；可切换完整地铁、电车、公交或单条线路。'}
    if source.get('id') == REGIONAL_RAIL_ID:
        return {**source, 'coverage_warning':
                '这是覆盖整个 Hauts-de-France 大区的区域列车数据，不适合作为 Lille 市内线路图；建议使用 ilévia。'}
    return source


def describe_network(network):
    source = network.get('source') or {}
    region = network.get('region') or {}
    if source.get('id') != SOURCE_ID or not is_lille(region.get('country_code'), region.get('directory_city') or region.get('city')):
        return network
    network['source'] = {**describe_source(source), 'lille_rail_overview': True}
    return network
