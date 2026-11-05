"""Classify the official SITP feed without discarding real services."""
import csv
import io
import zipfile


def describe_network(network, data_dir):
    region = network.get('region') or {}
    if region.get('country_code') != 'CO' or str(region.get('directory_city') or region.get('city', '')).casefold() not in ('bogota', 'bogotá', '波哥大'):
        return network
    source = network.get('source') or {}
    if source.get('kind') != 'gtfs':
        return network
    routes = {}
    path = data_dir / 'source-cache' / 'catalog-mdb-3358.zip'
    try:
        with zipfile.ZipFile(path) as archive:
            with archive.open('routes.txt') as stream:
                routes = {row['route_id']: row for row in csv.DictReader(io.TextIOWrapper(stream, encoding='utf-8-sig'))}
    except (OSError, KeyError, zipfile.BadZipFile):
        pass
    for line in network.get('lines', []):
        if not line.get('agency_id'):
            line['agency_id'] = routes.get(line.get('route_id'), {}).get('agency_id', '')
    if any(line.get('agency_id') == '1' for line in network.get('lines', [])):
        network['source'] = {**source, 'bogota_core_overview': True,
            'coverage_warning': '数据包含 SITP 干线、接驳线和城区公交。默认显示常规干线 1–8 与 TransMiCable 各一个代表方向；可切换干线、城区公交、单线或完整网络。同名服务可能包含反向和区间版本。'}
    return network
