"""Readable Helsinki default for the Helsinki Region Transport feed."""

SOURCE_ID = 'catalog-mdb-865'


def is_helsinki(code, city):
    return code == 'FI' and (city or '').split(' · ')[0].casefold() in ('helsinki', 'helsingfors', '赫尔辛基')


def describe_source(source):
    if source.get('id') != SOURCE_ID:
        return source
    return {**source, 'coverage_warning':
            'HSL 数据覆盖赫尔辛基及周边城市。地图默认显示地铁 M1、M2、轻轨 15 和市区电车 1–10 各一个带轨迹的代表方向；可切换精简视图、市郊铁路或完整网络。'}


def describe_network(network):
    source = network.get('source') or {}
    region = network.get('region') or {}
    if source.get('id') != SOURCE_ID or not is_helsinki(region.get('country_code'), region.get('directory_city') or region.get('city')):
        return network
    network['source'] = {**describe_source(source), 'helsinki_rail_overview': True,
                         'background_city_only': True}
    return network
