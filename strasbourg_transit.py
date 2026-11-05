"""Readable default layers for Strasbourg's CTS feed."""

SOURCE_ID = 'catalog-tdg-79220'


def is_strasbourg(code, city):
    return code == 'FR' and (city or '').split(' · ')[0].casefold() in ('strasbourg', '斯特拉斯堡')


def describe_source(source):
    if source.get('id') != SOURCE_ID:
        return source
    return {**source, 'featured': True,
            'coverage_warning': 'CTS 涵盖 Strasbourg 都会区公交及电车。地图默认显示电车 A–F 各一个代表方向；可切换 G/H 快速公交、单线或完整网络。此 GTFS 缺少 shapes 轨迹，线段按相邻站点连接。'}


def describe_network(network):
    source = network.get('source') or {}
    region = network.get('region') or {}
    if source.get('id') != SOURCE_ID or not is_strasbourg(region.get('country_code'), region.get('directory_city') or region.get('city')):
        return network
    network['source'] = {**describe_source(source), 'strasbourg_tram_overview': True}
    return network
