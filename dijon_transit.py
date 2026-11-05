"""Dijon city-network selection and a readable Divia default view."""

DIVIA_SOURCE_ID = 'catalog-tdg-80742'
MOBIGO_SOURCE_IDS = {'catalog-tdg-83931', *(f'catalog-tdg-{number}' for number in range(84072, 84079))}


def is_dijon(code, city):
    return code == 'FR' and (city or '').split(' · ')[0].casefold() in ('dijon', '第戎')


def describe_source(source):
    if source.get('id') == DIVIA_SOURCE_ID:
        return {**source, 'name': 'DiviaMobilités · Dijon 市内公交与有轨电车',
                'featured': True,
                'coverage_warning': 'DiviaMobilités 覆盖 Dijon Métropole 的市内公交与有轨电车。地图默认每条电车线只显示一个代表方向；可选择完整电车、公交或单条线路。'}
    if source.get('id') in MOBIGO_SOURCE_IDS:
        return {**source, 'coverage_warning':
                'Mobigo 是覆盖 Bourgogne–Franche–Comté 多地的城际公交，不适合作为 Dijon 市区线路图；建议使用 DiviaMobilités。'}
    return source


def describe_network(network):
    source = network.get('source') or {}
    region = network.get('region') or {}
    if source.get('id') != DIVIA_SOURCE_ID or not is_dijon(region.get('country_code'), region.get('directory_city') or region.get('city')):
        return network
    network['source'] = {**describe_source(source), 'default_transport_mode': 'tram',
                         'tram_representative_overview': True,
                         'group_directional_routes': True}
    return network
