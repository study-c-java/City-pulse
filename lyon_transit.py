"""A readable default view for Lyon's TCL regional GTFS feed."""

SOURCE_ID = 'catalog-tdg-81943'


def is_lyon(code, city):
    return code == 'FR' and (city or '').split(' · ')[0].casefold() in ('lyon', '里昂')


def describe_source(source):
    if source.get('id') != SOURCE_ID:
        return source
    return {**source, 'coverage_warning':
            'TCL 数据包含都会区公交、地铁、有轨电车等。地图默认显示地铁 A–D 的代表方向；可切换电车、单线或完整网络。地铁及多数电车班次没有 GTFS shapes，连线只表示站点顺序。'}


def describe_network(network):
    source = network.get('source') or {}
    region = network.get('region') or {}
    if source.get('id') != SOURCE_ID or not is_lyon(region.get('country_code'), region.get('directory_city') or region.get('city')):
        return network
    network['source'] = {**describe_source(source), 'lyon_rail_overview': True}
    return network
