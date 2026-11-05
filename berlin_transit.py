"""Readable map defaults for the Berlin-Brandenburg VBB feed."""


def describe_network(network):
    source = network.get('source') or {}
    region = network.get('region') or {}
    if (source.get('id') != 'catalog-mdb-782' or region.get('country_code') != 'DE'
            or region.get('city') not in ('柏林', 'Berlin')):
        return network
    network['source'] = {
        **source,
        'berlin_overview': True,
        'background_city_only': True,
        'coverage_warning': 'VBB 数据包覆盖柏林及勃兰登堡。默认仅显示 U-Bahn 各线路的一个主要方向；可切换 S-Bahn、有轨电车、单条线路或完整数据包。',
    }
    return network
