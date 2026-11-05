"""City-scale display defaults for Cologne's regional VRS feed."""

CITY_BOUNDS = [6.75, 50.82, 7.19, 51.09]
CITY_TRAM_LINES = {'1', '3', '4', '5', '7', '9', '12', '13', '15', '16', '17', '18'}


def is_vrs_cologne(source, region):
    return (source.get('id') == 'catalog-mdb-778'
            and region.get('country_code') == 'DE'
            and (region.get('directory_city') or region.get('city') or '').split(' · ')[0]
            in ('Cologne', 'Köln', 'Koeln', '科隆'))


def describe_source(source):
    if source.get('id') != 'catalog-mdb-778':
        return source
    return {**source, 'coverage_warning':
            'VRS 覆盖科隆及周边地区。科隆地图默认仅显示市内 Stadtbahn 各线的一个代表方向；可切换完整方向或全部交通。'}


def describe_network(network):
    source = network.get('source') or {}
    region = network.get('region') or {}
    if not is_vrs_cologne(source, region):
        return network
    network['source'] = {**describe_source(source), 'cologne_overview': True,
                         'background_city_only': True}
    region['selected_city_bounds'] = CITY_BOUNDS[:]
    return network
