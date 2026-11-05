"""Keep national Belgian feeds out of Antwerp's city overview."""
import csv
import io
import json
import time
import urllib.request
import zipfile
BOUNDS = [4.2, 51.1, 4.55, 51.4]
DELIJN_URL = 'https://opendata-discovery-gtfs-static.api.production.belgianmobility.io/api/gtfs/feed/delijn/static'


def is_antwerp(code, city):
    return code == 'BE' and str(city).split(' · ')[0].strip().casefold() in {
        'antwerp', 'antwerpen', 'anvers', '安特卫普', '安特衛普'}


def describe_source(source):
    if not is_antwerp(source.get('country_code'), source.get('city')):
        return source
    if source.get('id') in ('catalog-mdb-684', 'catalog-mdb-1869'):
        return {**source, 'name': 'De Lijn · 安特卫普电车（官方城市子集）', 'featured': True,
                'default_transport_mode': 'tram',
                'group_directional_routes': True,
                'coverage_warning': '从 De Lijn 官方 GTFS 提取停靠安特卫普附近的电车班次，保留完整站序、轨迹与时刻表。该城市子集不含全弗兰德公交。默认显示电车，可选单条线路；缺少真实轨迹时仅显示站点。'}
    if source.get('id') in ('catalog-mdb-686', 'catalog-mdb-1859'):
        return {**source, 'name': 'SNCB/NMBS · 全国铁路（安特卫普相关服务）',
                'featured': False, 'default_transport_mode': 'train',
                'coverage_warning': '全国及跨境铁路，非市内电车。只加载停靠安特卫普及邻近地区的服务；概览按起讫服务显示代表方向，完整相关方向与时刻表留在服务端。缺少真实轨迹时只显示站点，不将车站直线连成铁路线。'}
    return source


def sources(code, city):
    if not is_antwerp(code, city):
        return []
    return [describe_source({'id': 'catalog-mdb-684', 'catalog_id': 'mdb-684',
        'country_code': 'BE', 'city': city, 'provider': 'De Lijn', 'kind': 'gtfs',
        'url': DELIJN_URL, 'download_urls': [DELIJN_URL], 'auth_required': False,
        'bbox': BOUNDS[:], 'coverage': '停靠安特卫普及邻近地区的官方电车班次，完整保留其线路与终点',
        'types': ['官方 GTFS 电车城市子集', '真实轨迹与站点', '静态时刻表'],
        'license': 'https://data.belgianmobility.io/en/data.html?agency=delijn',
        'updated': '从当前官方 GTFS 提取；有效期在导入时读取',
        'registries': ['De Lijn 官方开放数据'], 'rt': None})]


def describe_network(network):
    region = network.get('region') or {}
    if not is_antwerp(region.get('country_code'), region.get('directory_city') or region.get('city')):
        return network
    source = network.get('source') or {}
    if source.get('id') not in ('catalog-mdb-684', 'catalog-mdb-1869', 'catalog-mdb-686', 'catalog-mdb-1859'):
        return network
    network['source'] = {**describe_source({**source, 'city': 'Antwerp'}), 'background_city_only': True}
    region['selected_city_bounds'] = BOUNDS[:]
    if network.get('antwerp_scope_version') == 2:
        return network
    lines = network.get('lines', [])
    w, s, e, n = BOUNDS
    local = [line for line in lines if any(
        w <= stop.get('lon', -180) <= e and s <= stop.get('lat', -90) <= n
        for stop in line.get('stations', []) if not stop.get('is_shape_point'))]
    if not local:
        raise ValueError('该数据源没有停靠安特卫普附近的站点；原地图已保留。')
    for line in local:
        line.setdefault('geometry_paths', [])
        if is_delijn_city(network['source']):
            line['color_group_id'] = 'antwerp-tram-' + str(line.get('short_name') or line['route_id'])
            line['physical_line_id'] = line['color_group_id']
        else:
            line['color_group_id'] = 'antwerp-route-' + line['route_id']
    network.setdefault('antwerp_original_pattern_count', len(lines))
    network['lines'] = local
    network['antwerp_scope_version'] = 2
    return network


def public_view(network):
    if network.get('antwerp_scope_version') != 2:
        return network
    # Timetable variants are not separate physical lines. Keep their data on
    # the server, and draw the longest representative per route and direction.
    groups = {}
    for line in network.get('lines', []):
        key = (line['route_id'], line.get('direction_id') or '')
        score = (bool(line.get('geometry_paths')), len(line.get('stations', [])))
        previous = groups.get(key)
        if previous is None or score > (bool(previous.get('geometry_paths')), len(previous.get('stations', []))):
            groups[key] = line
    return {**network, 'lines': list(groups.values()), 'map_view': {
        'kind': 'representative_city_services', 'displayed_patterns': len(groups),
        'available_patterns': len(network.get('lines', [])),
        'message': '只展示安特卫普相关起讫服务的代表方向；完整相关方向及静态时刻表保留在服务端。'}}


def is_delijn_city(source):
    return is_antwerp(source.get('country_code'), source.get('city')) and source.get('id') in ('catalog-mdb-684', 'catalog-mdb-1869')


def download_city_trams(source, directory, force=False, *, city_config=None):
    """Stream a large upstream archive to disk and export only real local trips.

    Never load the 1.7 GB stop_times table into RAM. The public map and normal
    parser only receive the small independently readable GTFS city subset.
    """
    config = city_config or {}
    prefix = config.get('prefix', 'antwerp')
    url = config.get('url', DELIJN_URL)
    bounds = config.get('bounds', BOUNDS)
    route_types = set(config.get('route_types', ['0']))
    city_label = config.get('label', '安特卫普电车')
    root = directory / 'source-cache'
    root.mkdir(parents=True, exist_ok=True)
    full = root / config.get('full_name', 'antwerp-delijn-full.zip')
    subset = root / config.get('subset_name', 'antwerp-delijn-city-trams.zip')
    receipt = subset.with_suffix('.json')
    if not force and subset.exists() and receipt.exists() and time.time() - subset.stat().st_mtime < 86400:
        try:
            metadata = json.loads(receipt.read_text(encoding='utf-8'))
            if metadata.get('url') == url and zipfile.is_zipfile(subset):
                return subset, {'Last-Modified': metadata['last_modified']}
        except (OSError, ValueError, KeyError):
            pass
    if force or not full.exists() or time.time() - full.stat().st_mtime > 86400:
        temp = full.with_name(prefix + '-download-' + str(time.time_ns()) + '.tmp')
        try:
            with urllib.request.urlopen(url, timeout=45) as response, temp.open('wb') as stream:
                size = 0
                while chunk := response.read(1024 * 1024):
                    size += len(chunk)
                    if size > 350_000_000:
                        raise ValueError('官方压缩包超过磁盘下载上限')
                    stream.write(chunk)
            if not zipfile.is_zipfile(temp):
                raise ValueError('官方入口未返回有效 ZIP')
            temp.replace(full)
        finally:
            temp.unlink(missing_ok=True)
    scratch = root / (prefix + '-times-' + str(time.time_ns()) + '.csv')
    temporary = subset.with_name(prefix + '-subset-' + str(time.time_ns()) + '.tmp')
    try:
        with zipfile.ZipFile(full) as archive:
            def rows(name):
                return csv.DictReader(io.TextIOWrapper(archive.open(name), encoding='utf-8-sig', newline=''))
            routes = {row['route_id']: row for row in rows('routes.txt') if row['route_type'] in route_types}
            trips = {row['trip_id']: row for row in rows('trips.txt') if row['route_id'] in routes}
            stops = {row['stop_id']: row for row in rows('stops.txt')}
            w, s, e, n = bounds
            local_stops = {key for key, row in stops.items() if w <= float(row['stop_lon']) <= e and s <= float(row['stop_lat']) <= n}
            local_trips = set()
            reader = rows('stop_times.txt')
            with scratch.open('w', encoding='utf-8', newline='') as stream:
                writer = csv.DictWriter(stream, fieldnames=reader.fieldnames)
                writer.writeheader()
                for row in reader:
                    if row['trip_id'] not in trips:
                        continue
                    writer.writerow(row)
                    if row['stop_id'] in local_stops:
                        local_trips.add(row['trip_id'])
            trips = {key: row for key, row in trips.items() if key in local_trips}
            if not trips:
                raise ValueError('官方 GTFS 中未取得停靠' + city_label + '的班次')
            route_ids = {row['route_id'] for row in trips.values()}
            shape_ids = {row.get('shape_id') for row in trips.values()} - {None, ''}
            used_stops = set()
            with zipfile.ZipFile(temporary, 'w', zipfile.ZIP_DEFLATED) as output:
                def write_table(name, values, fields):
                    with output.open(name, 'w') as member:
                        with io.TextIOWrapper(member, encoding='utf-8', newline='') as text:
                            writer = csv.DictWriter(text, fieldnames=fields)
                            writer.writeheader()
                            writer.writerows(values)
                with scratch.open(encoding='utf-8', newline='') as stream:
                    reader = csv.DictReader(stream)
                    def retained_times():
                        for row in reader:
                            if row['trip_id'] in trips:
                                used_stops.add(row['stop_id'])
                                yield row
                    write_table('stop_times.txt', retained_times(), reader.fieldnames)
                write_table('trips.txt', trips.values(), list(next(iter(trips.values()))))
                write_table('routes.txt', (row for key, row in routes.items() if key in route_ids), list(next(iter(routes.values()))))
                used_stops.update(stops[key].get('parent_station') for key in list(used_stops) if key in stops)
                write_table('stops.txt', (row for key, row in stops.items() if key in used_stops), list(next(iter(stops.values()))))
                if 'shapes.txt' in archive.namelist():
                    reader = rows('shapes.txt')
                    write_table('shapes.txt', (row for row in reader if row['shape_id'] in shape_ids), reader.fieldnames)
                for name in ('agency.txt', 'calendar.txt', 'calendar_dates.txt', 'feed_info.txt'):
                    if name in archive.namelist():
                        output.writestr(name, archive.read(name))
            feed = next(rows('feed_info.txt'), {}) if 'feed_info.txt' in archive.namelist() else {}
        temporary.replace(subset)
        date = feed.get('feed_version') or feed.get('feed_start_date') or '官方未提供'
        receipt.write_text(json.dumps({'url': url, 'last_modified': date,
                                      'routes': len(route_ids), 'trips': len(trips)}, ensure_ascii=False), encoding='utf-8')
        return subset, {'Last-Modified': date}
    finally:
        scratch.unlink(missing_ok=True)
        temporary.unlink(missing_ok=True)
