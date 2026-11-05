"""Readable OC Transpo overview while retaining every GTFS route and pattern."""

SOURCE_IDS = {'catalog-mdb-2154', 'catalog-mdb-738', 'atlas-f-f24-octranspo'}
STO_IDS = {'catalog-mdb-740', 'atlas-f-f244-sto'}


def is_ottawa(city):
    return str(city).split(' · ')[0].casefold().strip() in ('ottawa', '(old) ottawa', '渥太华')


def describe_source(source):
    if source.get('id') in STO_IDS:
        return {**source, 'name': 'STO · 加蒂诺公交（跨河服务渥太华）',
                'featured': False, 'match_basis': '邻近城市跨河交通',
                'coverage': '主要服务 Quebec 省 Gatineau（加蒂诺），部分线路跨渥太华河进入 Ottawa；不是渥太华 OC Transpo 网络',
                'coverage_warning': 'STO 线路主要位于渥太华河北岸的加蒂诺，因此会显示在渥太华市界外，不能移入渥太华行政区内。要查看渥太华本地公交及 O-Train，请选择 OC Transpo。'}
    if source.get('id') not in SOURCE_IDS:
        return source
    return {**source, **({'featured': True, 'match_basis': '渥太华本地运营机构',
                         'name': 'OC Transpo · 渥太华公交与 O-Train'} if is_ottawa(source.get('city')) else {}), 'coverage_warning':
            'OC Transpo 数据包含渥太华轨道、普通公交和郊区线路及各方向分支。'
            '默认显示轨道线与数据包中班次较多的 8 条公交，各取一个有轨迹的代表方向；'
            '可切换单线、全部线路概览或全部方向。全部时刻表数据仍保留。'}


def describe_network(network):
    region = network.get('region') or {}
    source = network.get('source') or {}
    if region.get('country_code') == 'CA' and source.get('id') in STO_IDS:
        network['source'] = {**describe_source(source),
                             'geography_notice': '当前选择的是 STO 加蒂诺公交，主要线路在渥太华河北岸、市界之外；这是跨河来源，不是渥太华本地 OC Transpo 网络。'}
        return network
    if region.get('country_code') != 'CA' or source.get('id') not in SOURCE_IDS:
        return network
    network['source'] = {**describe_source(source), 'ottawa_overview': True,
                         'map_city_display_bounds': [-75.96, 45.25, -75.43, 45.51]}
    return network
