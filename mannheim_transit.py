"""Readable defaults for Mannheim within the regional RNV GTFS feed."""

CITY_BOUNDS = [8.40, 49.39, 8.63, 49.62]


def is_rnv_mannheim(source, region):
    return (source.get('id') == 'catalog-mdb-777'
            and region.get('country_code') == 'DE'
            and (region.get('directory_city') or region.get('city') or '').split(' · ')[0]
            in ('Mannheim', '曼海姆'))


def describe_source(source):
    if source.get('id') != 'catalog-mdb-777':
        return source
    return {**source, 'coverage_warning':
            'RNV 数据覆盖 Mannheim、Ludwigshafen、Heidelberg 等地区。默认只显示 Mannheim 市内主要有轨电车线路的一个代表方向；可切换单线或完整数据包。'}


def describe_network(network):
    source = network.get('source') or {}
    region = network.get('region') or {}
    if not is_rnv_mannheim(source, region):
        return network
    network['source'] = {**describe_source(source), 'mannheim_overview': True}
    region['selected_city_bounds'] = CITY_BOUNDS[:]
    return network
