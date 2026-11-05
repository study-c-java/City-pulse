"""Import actual Arlon services without querying Overpass or national maps."""
from antwerp_transit import download_city_trams

BOUNDS = [5.677, 49.621, 5.911, 49.728]
TEC_URL = 'https://opendata-discovery-gtfs-static.api.production.belgianmobility.io/api/gtfs/feed/tec/static'


def is_arlon(code, city):
    return code == 'BE' and str(city).split(' · ')[0].strip().casefold() in {'arlon', 'aarlen', '阿尔隆', '阿爾隆'}


def is_tec_city(source):
    return is_arlon(source.get('country_code'), source.get('city')) and source.get('id') in ('catalog-mdb-1212', 'catalog-mdb-1868')


def describe_source(source):
    if not is_arlon(source.get('country_code'), source.get('city')):
        return source
    if is_tec_city(source):
        return {**source, 'name': 'TEC · Arlon 当地公交（官方城市子集）',
                'provider': 'TEC / OTW', 'featured': True, 'default_route_groups': True,
                'default_map_view': 'all', 'show_urban_group': True,
                'url': TEC_URL, 'download_urls': [TEC_URL], 'auth_required': False,
                'coverage': '实际停靠 Arlon 市及所属村镇的 TEC 班次，保留其完整线路及跨市终点',
                'coverage_warning': '来自 TEC 官方 GTFS；默认展示停靠 Arlon 市域的全部公交线路，可切换市中心 A–E 线或单条线路。包含跨市终点，保留真实轨迹与静态时刻表；不代表 SNCB 铁路或卢森堡跨境交通全网。'}
    if source.get('id') in ('catalog-mdb-686', 'catalog-mdb-1859'):
        return {**source, 'name': 'SNCB/NMBS · Arlon 相关铁路服务',
                'featured': False, 'default_transport_mode': 'train',
                'coverage_warning': '只保留实际停靠 Arlon 的铁路服务。地图展示代表方向；相关时刻表留在服务端。无真实轨迹时仅显示站点，不补造车站直线。'}
    return source


def sources(code, city):
    if not is_arlon(code, city):
        return []
    return [describe_source({'id': 'catalog-mdb-1212', 'catalog_id': 'mdb-1212',
        'country_code': 'BE', 'city': city, 'kind': 'gtfs', 'bbox': BOUNDS[:],
        'types': ['官方 GTFS 城市公交子集', '真实轨迹与站点', '静态时刻表'],
        'updated': '从当前官方 GTFS 提取；运行日历在导入时读取',
        'license': 'https://data.belgianmobility.io/en/data.html?agency=tec',
        'registries': ['TEC 官方开放数据'], 'rt': None})]


def allowed_source(source, code, city):
    if not is_arlon(code, city):
        return True
    # Eurostar's continental bbox overlaps Arlon, but the feed has no stop here.
    return 'eurostar' not in (str(source.get('name', '')) + ' ' + str(source.get('provider', ''))).casefold()


def download_tec(source, directory, force=False):
    return download_city_trams(source, directory, force, city_config={
        'prefix': 'arlon', 'full_name': 'arlon-tec-full.zip',
        'subset_name': 'arlon-tec-city.zip', 'url': TEC_URL,
        'bounds': BOUNDS, 'route_types': ['3'], 'label': 'Arlon'})


def describe_network(network, *, strict=True):
    region = network.get('region') or {}
    if not is_arlon(region.get('country_code'), region.get('directory_city') or region.get('city')):
        return network
    source = network.get('source') or {}
    if not allowed_source(source, 'BE', 'Arlon'):
        message = 'Eurostar 数据没有 Arlon 站点，请选择 TEC 当地公交或 SNCB 相关铁路。原地图已保留。'
        if strict:
            raise ValueError(message)
        return {**network, 'lines': [], 'source': {**source, 'coverage_warning': message}}
    lines = network.get('lines', [])
    w, s, e, n = BOUNDS
    local = [line for line in lines if any(w <= station.get('lon', -180) <= e and
             s <= station.get('lat', -90) <= n for station in line.get('stations', [])
             if not station.get('is_shape_point'))]
    if not local:
        message = '该数据源没有停靠 Arlon 的有效站点；请选择 TEC 当地公交或 SNCB 相关铁路。原地图已保留。'
        if strict:
            raise ValueError(message)
        return {**network, 'lines': [], 'source': {**source, 'coverage_warning': message}}
    network['source'] = {**describe_source({**source, 'city': 'Arlon'}), 'background_city_only': True}
    region['selected_city_bounds'] = BOUNDS[:]
    for line in local:
        line.setdefault('geometry_paths', [])
        line['color_group_id'] = 'arlon-route-' + line['route_id']
        line['city_urban'] = line.get('short_name') in ('A', 'B', 'C', 'D', 'E') and 'ligne urbaine' in str(line.get('route_name', '')).casefold()
    network['lines'] = local
    network['arlon_scope_version'] = 1
    return network


def public_view(network):
    if network.get('arlon_scope_version') != 1:
        return network
    groups = {}
    for line in network['lines']:
        key = (line['route_id'], line.get('direction_id') or '')
        if key not in groups or len(line['stations']) > len(groups[key]['stations']):
            groups[key] = line
    return {**network, 'lines': list(groups.values()), 'map_view': {
        'kind': 'representative_city_services', 'available_patterns': len(network['lines']),
        'displayed_patterns': len(groups),
        'message': '地图展示停靠 Arlon 的线路代表方向，完整相关方向与时刻表保留在服务端。'}}
