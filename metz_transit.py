"""Readable default layers for Metz's Le Met' GTFS network."""

SOURCE_ID = 'catalog-tdg-80725'
REGIONAL_SOURCE_ID = 'catalog-tdg-80427'


def is_metz(code, city):
    return code == 'FR' and (city or '').split(' · ')[0].casefold() in ('metz', '梅斯')


def describe_source(source):
    if source.get('id') == REGIONAL_SOURCE_ID:
        return {**source, 'featured': False,
                'coverage_warning': '这是覆盖 Moselle 的 Fluo 城际网络，线路延伸至 Metz 市外；查看 Metz 核心线路请选 Le Met’。'}
    if source.get('id') != SOURCE_ID:
        return source
    return {**source, 'featured': True,
            'coverage_warning': 'Le Met’ 包含整个 Metz 都会区的公交服务。地图默认显示 METTIS A/B 与 LIANES L1–L6 八条核心线的代表方向；可切换单线、CITEIS 或完整网络。'}


def describe_network(network):
    source = network.get('source') or {}
    region = network.get('region') or {}
    if source.get('id') != SOURCE_ID or not is_metz(region.get('country_code'), region.get('directory_city') or region.get('city')):
        return network
    network['source'] = {**describe_source(source), 'metz_mettis_overview': True}
    return network
