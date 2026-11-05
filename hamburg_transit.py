"""Hamburg HVV GTFS source and a readable city map default."""

import json
import zipfile
from pathlib import Path


SOURCE_ID = 'catalog-mdb-3362'
OCTOBER_URL = ('https://daten.transparenz.hamburg.de/'
               'Dataport.HmbTG.ZS.Webservice.GetRessource100/GetRessource100.svc/'
               '1b19df89-2221-4632-ae93-5fb414b2289f/'
               'Upload__hvv_Rohdaten_GTFS_Fpl_20261002.ZIP')
SOURCE_PAGE = 'https://suche.transparenz.hamburg.de/dataset/hvv-fahrplandaten-gtfs-oktober-2026-bis-dezember-2026'


def is_city(code, city):
    return code == 'DE' and city in ('汉堡', 'Hamburg')


def is_hvv_source(source):
    if source.get('id') == SOURCE_ID:
        return True
    # Transitland Atlas also indexes HVV's official GTFS releases under its
    # own IDs. They contain the same regional network, including many buses.
    return (str(source.get('id', '')).startswith('atlas-')
            and source.get('kind') == 'gtfs'
            and str(source.get('name', '')).strip().casefold() == 'hvv'
            and 'daten.transparenz.hamburg.de/' in str(source.get('url', '')))


def describe_source(source):
    if source.get('id') != SOURCE_ID or not is_city(source.get('country_code'), source.get('city')):
        return source
    backups = [url for url in source.get('download_urls', []) if url != OCTOBER_URL]
    return {**source, 'name': 'HVV · 汉堡官方 GTFS（2026 年 10 月）',
            'provider': 'Hamburger Verkehrsverbund GmbH (hvv)',
            'coverage': '汉堡交通联盟区域；实际线路和站点以下载的数据包为准',
            'updated': '官方资源发布于 2026-10-08；下载时读取实际 Feed',
            'url': OCTOBER_URL, 'download_urls': [OCTOBER_URL, *backups],
            'source_page': SOURCE_PAGE, 'featured': True,
            'match_basis': '城市专用数据源',
            'coverage_warning': '优先下载 HVV 2026 年 10 月官方 GTFS；官方地址不可用时尝试目录中的旧版备份，并在地图上标明。'}


def cache_payload(data_dir, payload, headers, url):
    target = Path(data_dir) / 'hamburg-hvv-gtfs.zip'
    temporary = target.with_suffix('.tmp')
    temporary.write_bytes(payload)
    temporary.replace(target)
    metadata = target.with_suffix('.json')
    metadata.write_text(json.dumps({'url': url, 'last_modified': headers.get('Last-Modified', '')}), encoding='utf-8')


def cached_payload(data_dir):
    target = Path(data_dir) / 'hamburg-hvv-gtfs.zip'
    if not target.exists() or not zipfile.is_zipfile(target):
        return None
    try:
        metadata = json.loads(target.with_suffix('.json').read_text(encoding='utf-8'))
        return target.read_bytes(), {'Last-Modified': metadata.get('last_modified', ''),
                                     'X-Source-URL': metadata.get('url', '')}
    except (OSError, ValueError, TypeError):
        return None


def describe_network(network):
    source = network.get('source') or {}
    region = network.get('region') or {}
    if not is_hvv_source(source) or not is_city(region.get('country_code'), region.get('city')):
        return network
    network['source'] = {**source, 'hamburg_overview': True, 'background_city_only': True,
                         'coverage': '汉堡及周边 HVV 交通联盟区域；线路按 GTFS 的实际站点和轨迹绘制',
                         'coverage_warning': '地图默认显示汉堡 U-Bahn；可切换 S-Bahn 或全部交通。联盟线路会延伸到汉堡市界外。'}
    return network
