"""Prefer Marseille's RTM city network over its separate ferry-only feed."""

RTM_SOURCE_ID = 'catalog-tdg-39589'
FRIOUL_SOURCE_ID = 'catalog-tdg-39599'


def is_marseille(code, city):
    return code == 'FR' and (city or '').split(' · ')[0].casefold() in ('marseille', '马赛')


def describe_source(source):
    if source.get('id') == RTM_SOURCE_ID:
        return {**source, 'name': 'RTM · Marseille 地铁、电车与公交（含轮渡）',
                'featured': True,
                'reference_url': 'https://transport.data.gouv.fr/resources/39589',
                'coverage_warning': 'Marseille 的 RTM 综合 GTFS，覆盖地铁、电车、公交及部分轮渡。'}
    if source.get('id') == FRIOUL_SOURCE_ID:
        return {**source, 'name': 'Frioul If Express · 海上轮渡（仅 1 条线）',
                'featured': False,
                'reference_url': 'https://transport.data.gouv.fr/resources/39599',
                'coverage_warning': '此来源仅包含 Marseille 的 Frioul If Express 轮渡，不含地铁、电车和公交。'}
    return source


def describe_network(network):
    source = network.get('source') or {}
    region = network.get('region') or {}
    if not is_marseille(region.get('country_code'), region.get('directory_city') or region.get('city')):
        return network
    network['source'] = describe_source(source)
    if source.get('id') == RTM_SOURCE_ID:
        network['source']['marseille_rail_overview'] = True
    return network
