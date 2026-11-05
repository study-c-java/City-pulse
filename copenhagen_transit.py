"""Keep the nationwide Rejseplanen feed readable around Copenhagen."""


def is_city(code, city):
    return code == 'DK' and city in ('哥本哈根', 'Copenhagen', 'København')


def describe_source(source):
    if source.get('id') != 'catalog-mdb-1292' or not is_city(source.get('country_code'), source.get('city')):
        return source
    return {**source, 'featured': True,
            'coverage_warning': 'Rejseplanen 丹麦汇总 GTFS，含哥本哈根地铁和 S-tog；已导入过的版本可直接从本机恢复，手动更新时再下载。'}


def describe_network(network):
    source = network.get('source') or {}
    region = network.get('region') or {}
    if source.get('id') != 'catalog-mdb-1292' or not is_city(region.get('country_code'), region.get('city')):
        return network
    network['source'] = {
        **source,
        'copenhagen_overview': True,
        'background_city_only': True,
        'coverage_warning': '这是覆盖丹麦多地的汇总数据包。默认每条哥本哈根地铁及 S-tog 线路显示一个主要方向；可切换完整轨道服务、单条城市线路或全部交通。',
    }
    return network
