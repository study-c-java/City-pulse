"""Prefer Brussels' own STIB network over regional feeds with broad extents."""
import io
import json
import time
import zipfile

OFFICIAL_URL = 'https://opendata-discovery-gtfs-static.api.production.belgianmobility.io/api/gtfs/feed/stibmivb/static'


def is_brussels(code, city):
    return code == 'BE' and str(city).strip().casefold() in {
        '布鲁塞尔', '布魯塞爾', 'brussels', 'bruxelles', 'brussel', 'bruk­sela', 'bruksela', 'city of brussels'}


def sources(code, city):
    if not is_brussels(code, city):
        return []
    # The catalog's old Opendatasoft endpoint is inactive. This separately
    # maintained entry uses the verified current official endpoint instead.
    return [describe_source({
        'id': 'catalog-mdb-1088', 'catalog_id': 'mdb-1088', 'country_code': 'BE', 'city': city,
        'provider': 'STIB/MIVB', 'kind': 'gtfs', 'catalog': True,
        'catalog_name': 'STIB/MIVB · Belgian Mobility Open Data',
        'registries': ['STIB/MIVB 官方开放数据'],
        'bbox': [4.26531, 50.765858, 4.513476, 50.92666],
        'types': ['GTFS 静态时刻表', '地铁／电车／公交', '真实轨迹与站点', '运行日历'],
        'updated': '官方新接口；Feed 日期与有效期在导入时读取',
        'rt': None, 'auth_mode': 'query_param', 'api_key_parameter': 'key',
    })]


def describe_source(source):
    if source.get('country_code') != 'BE':
        return source
    identity = source.get('id')
    if identity == 'catalog-mdb-1088':
        return {**source, 'name': 'STIB/MIVB · 布鲁塞尔地铁、电车与公交（官方）',
                'url': OFFICIAL_URL,
                'download_urls': [OFFICIAL_URL, 'https://files.mobilitydatabase.org/mdb-1088/latest.zip'],
                'auth_required': False, 'featured': True, 'default_transport_mode': 'subway',
                'coverage': '布鲁塞尔首都大区及 STIB/MIVB 邻近服务区域',
                'match_basis': '布鲁塞尔城市运营机构 STIB/MIVB',
                'license': 'https://data.belgianmobility.io/en/data.html?agency=stibmivb',
                'coverage_warning': '官方 STIB/MIVB 城市网络，默认显示地铁；可切换有轨电车、公交或单条线路。包含静态时刻表与轨迹，不含实时延误，也不代表 SNCB/De Lijn/TEC 全网。'}
    if not is_brussels(source.get('country_code'), source.get('city')):
        return source
    if identity in ('catalog-mdb-1212', 'catalog-mdb-1868'):
        return {**source, 'featured': False, 'name': 'TEC · 瓦隆地区交通（非布鲁塞尔城市网络）',
                'coverage_warning': '瓦隆地区及跨区公交；覆盖框与布鲁塞尔相交不代表覆盖本市地铁。布鲁塞尔城市交通请选择 STIB/MIVB 官方源。'}
    if identity == 'catalog-mdb-1857':
        return {**source, 'featured': False, 'name': 'STIB/MIVB · 第三方整理版（备用）',
                'default_transport_mode': 'subway',
                'coverage_warning': '第三方整理版本，优先选择 STIB/MIVB 官方源。'}
    return source


def describe_network(network):
    network['source'] = describe_source(network.get('source') or {})
    if network['source'].get('id') not in ('catalog-mdb-1088', 'catalog-mdb-1857'):
        return network
    if network['source'].get('country_code') != 'BE':
        return network
    for line in network.get('lines', []):
        line['color_group_id'] = 'stib-route-' + line['route_id']
        line.setdefault('geometry_paths', [])
    return network


def cached_payload(source, directory):
    if source.get('id') != 'catalog-mdb-1088':
        return None
    path = directory / 'source-cache' / 'brussels-stib-official.zip'
    try:
        receipt = json.loads(path.with_suffix('.json').read_text(encoding='utf-8'))
        if receipt.get('url') != OFFICIAL_URL or time.time() - path.stat().st_mtime > 86400:
            return None
        payload = path.read_bytes()
        if zipfile.is_zipfile(io.BytesIO(payload)):
            return payload, {'Last-Modified': receipt.get('last_modified') or '官方下载；未提供更新时间'}
    except (OSError, ValueError):
        pass
    return None


def cache_payload(directory, payload, headers, url):
    if url != OFFICIAL_URL:
        return
    path = directory / 'source-cache' / 'brussels-stib-official.zip'
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name('brussels-stib-' + str(time.time_ns()) + '.tmp')
    temporary.write_bytes(payload)
    temporary.replace(path)
    path.with_suffix('.json').write_text(json.dumps({'url': url, 'last_modified': headers.get('Last-Modified')}), encoding='utf-8')
