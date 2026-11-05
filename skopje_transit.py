"""Reject foreign geometry accidentally concatenated to JSP's GTFS shapes."""


def describe_source(source):
    if source.get('id') != 'catalog-mdb-3045' or source.get('country_code') != 'MK':
        return source
    return {**source, 'name': 'JSP Skopje · 公交网络',
            'coverage_warning': '这是城市、郊区及夜间公交，非铁路。线路采用 GTFS 轨迹；混入外地轨迹的方向仅显示真实站点，不用直线补造线路。'}


def describe_network(network):
    source = network.get('source') or {}
    if source.get('id') != 'catalog-mdb-3045' or source.get('country_code') != 'MK':
        return network
    network['source'] = describe_source(source)
    for line in network.get('lines', []):
        paths = line.get('geometry_paths')
        if paths is None:
            continue
        removed = sum(not (20.5 <= point[0] <= 22.3 and 41.3 <= point[1] <= 42.7)
                      for path in paths for point in path)
        if removed:
            # A contaminated shape also has local-looking approach segments.
            # Reject the entire shape instead of presenting those as verified.
            line['geometry_paths'] = []
            line['geometry_excluded_points'] = removed
            line['geometry_warning'] = '原始 GTFS shape 混入外地轨迹；该方向仅显示真实站点，暂不绘制无法确认的线路轨迹。'
    affected = sum(bool(line.get('geometry_excluded_points')) for line in network.get('lines', []))
    if affected:
        network['source']['coverage_warning'] += f' 已清理 {affected} 个方向／支线的外地异常轨迹，保留站点与时刻表。'
    return network
