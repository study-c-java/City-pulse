"""A metro overview for Sofia's multimodal GTFS, retaining every service."""


def describe_source(source):
    if source.get('id')!='catalog-mdb-2848' or source.get('country_code')!='BG':return source
    return {**source,'name':'Sofia Traffic · 综合交通网络',
            'default_transport_mode':'subway',
            'coverage_warning':'包含公交、地铁、有轨电车和无轨电车。默认显示地铁；可切换交通类型、单条线路或全部交通。同线方向及支线归组，缺少可用轨迹的地铁方向仅显示真实站点。'}


def describe_network(network):
    source=network.get('source') or {}
    if source.get('id')!='catalog-mdb-2848' or source.get('country_code')!='BG':return network
    network['source']=describe_source(source)
    for line in network.get('lines',[]):
        line['color_group_id']='sofia-route-'+line['route_id']
        if str(line.get('route_type'))=='1':line.setdefault('geometry_paths',[])
    return network
