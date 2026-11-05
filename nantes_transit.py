"""Readable route layers for Nantes's Naolib GTFS feed."""

SOURCE_ID = 'catalog-tdg-84101'


def is_nantes(code, city):
    return code == 'FR' and (city or '').split(' · ')[0].casefold() in ('nantes', '南特')


def describe_source(source):
    if source.get('id') != SOURCE_ID:
        return source
    return {**source, 'featured': True,
            'coverage_warning': 'Naolib 涵盖 Nantes 都会区的电车、Busway、公交和轮渡。地图默认显示电车 1–3 与 Busway 4/5 的代表方向；可切换 C 系列主干公交、单线或完整网络。'}


def describe_network(network):
    source = network.get('source') or {}
    region = network.get('region') or {}
    if source.get('id') != SOURCE_ID or not is_nantes(region.get('country_code'), region.get('directory_city') or region.get('city')):
        return network
    network['source'] = {**describe_source(source), 'nantes_core_overview': True}
    return network
