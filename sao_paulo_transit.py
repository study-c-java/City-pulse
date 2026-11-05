"""Separate SPTrans's rail overview from its large bus network."""


def describe_source(source):
    if source.get('id')!='catalog-mdb-8' or source.get('country_code')!='BR':return source
    return {**source, 'name':'SPTrans São Paulo · 综合交通网络',
            'default_transport_mode':'urban_rail',
            'coverage_warning':'数据包包含公交、地铁和市郊铁路。默认仅显示源数据中的地铁与铁路；可切换单条公交或全部交通。方向和支线按原线路编号归组，线路及运营状态以发布数据为准。'}


def describe_network(network):
    source=network.get('source') or {}
    if source.get('id')!='catalog-mdb-8' or source.get('country_code')!='BR':return network
    network['source']=describe_source(source)
    for line in network.get('lines',[]):
        line['color_group_id']='sptrans-route-'+line['route_id']
    return network
