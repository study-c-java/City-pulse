"""Keep Amiens urban routes distinct from the wider Somme coach network."""


def is_amiens(country_code, city):
    return country_code == 'FR' and (city or '').split(' · ')[0].casefold() == 'amiens'


def describe_source(source):
    source_id = source.get('id')
    if source_id == 'catalog-tdg-80223':
        return {**source, 'featured': True,
                'name': 'Ametis · 亚眠市内公交（含线路轨迹）',
                'coverage_warning': 'Ametis 的城市公交 GTFS 含线路轨迹；默认显示四条 Nemo 主干线的代表方向。可切换单线或全部线路。'}
    if source_id == 'catalog-tdg-82277':
        return {**source, 'coverage_warning':
                '索姆省城际公交覆盖 Amiens 以外的大范围地区，全部叠加在市区图上会非常密集。查看市内公交请选择 Ametis。'}
    return source


def describe_network(network):
    source = network.get('source') or {}
    region = network.get('region') or {}
    if not is_amiens(region.get('country_code'),
                     region.get('directory_city') or region.get('city')):
        return network
    network['source'] = describe_source(source)
    if source.get('id') == 'catalog-tdg-80223':
        network['source']['amiens_overview'] = True
        network['source']['background_city_only'] = True
    return network
