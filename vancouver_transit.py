"""Prioritize Metro Vancouver's multimodal feed over individual ferry operators."""
from pathlib import Path
import time

SOURCE_IDS = {'catalog-mdb-696', 'atlas-f-c28-nstranslinkca'}


def is_vancouver(code, city):
    return code == 'CA' and str(city).split(' · ')[0].strip().casefold() in ('vancouver', '温哥华')


def describe_source(source):
    if source.get('id') == 'catalog-mdb-2389':
        return {**source, 'name': 'Hullo · 温哥华—纳奈莫跨海渡轮（补充来源）',
                'match_basis': '独立跨海渡轮运营机构', 'featured': False,
                'coverage_warning': '仅含 Vancouver—Nanaimo 跨海渡轮，不含 SkyTrain、市内公交或 SeaBus；温哥华综合交通请使用 TransLink。'}
    if source.get('id') == 'catalog-mdb-2031':
        return {**source, 'name': 'Aquabus · False Creek 小型渡轮（补充来源）',
                'match_basis': '独立市内渡轮运营机构', 'featured': False,
                'coverage_warning': '仅含 False Creek 小型渡轮，不是温哥华综合公交网络；可作为 TransLink 以外的补充。'}
    if source.get('id') not in SOURCE_IDS:
        return source
    return {**source, 'name': 'TransLink · 大温哥华综合交通（SkyTrain / 公交 / SeaBus / WCE）',
            'featured': is_vancouver(source.get('country_code'), source.get('city')),
            'match_basis': '大温哥华本地综合交通机构',
            'coverage': 'Metro Vancouver：SkyTrain、普通公交、RapidBus、SeaBus、West Coast Express；包含温哥华及周边城市',
            'coverage_warning': '默认显示轨道、SeaBus、RapidBus 与 99 路的代表方向；全部普通公交、停站分支和静态时刻表保留，可按交通类型或单线查看。独立跨海渡轮不包含在此来源中。'}


def describe_network(network):
    source = network.get('source') or {}
    region = network.get('region') or {}
    if region.get('country_code') != 'CA':
        return network
    if source.get('id') in SOURCE_IDS:
        network['source'] = {**describe_source(source), 'vancouver_overview': True,
                             'fit_complete_urban_network': False,
                             'map_city_display_bounds': [-123.225, 49.198, -123.023, 49.31],
                             'map_fit_scale': 1, 'map_fit_padding': 0.1}
    elif source.get('id') in ('catalog-mdb-2389', 'catalog-mdb-2031'):
        network['source'] = describe_source(source)
    return network


def cached_payload(source, directory):
    path = Path(directory) / 'source-cache/translink-vancouver.zip'
    if source.get('id') in SOURCE_IDS and path.is_file() and time.time()-path.stat().st_mtime < 86400:
        return path, {}
    return None
