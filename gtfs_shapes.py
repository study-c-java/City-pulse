"""GTFS track geometry stays separate from the real stops and timetable."""
from collections import defaultdict
import math

from import_quality import finite_coordinates


def read_shapes(rows, trips, audit=None):
    used = {trip.get('shape_id') for trip in trips.values() if trip.get('shape_id')}
    points = defaultdict(list)
    broken = set()
    for row in rows('shapes.txt'):
        shape_id = row.get('shape_id')
        if not shape_id:
            if audit: audit.drop(row, 'missing_shape_id', '轨道几何点缺少 shape_id', 'missing_fields')
            continue
        if shape_id not in used:
            if audit: audit.ignore(row, 'unused_shape', '没有可导入行程引用此轨道几何')
            continue
        try:
            sequence = int(row.get('shape_pt_sequence', ''))
            valid = sequence >= 0 and finite_coordinates(row.get('shape_pt_lat'), row.get('shape_pt_lon'))
        except (ValueError, TypeError):
            valid = False
        if not valid:
            broken.add(shape_id)
            if audit: audit.drop(row, 'invalid_shape_point', '几何点坐标或站序无效；整段几何不跨缺失点连线', 'unmatched')
            continue
        points[shape_id].append((sequence, [float(row['shape_pt_lon']), float(row['shape_pt_lat'])]))
        if audit: audit.keep(row)
    result = {}
    for shape_id, entries in points.items():
        if shape_id in broken or len(entries) < 2 or len({seq for seq, _ in entries}) != len(entries):
            if audit: audit.issue('unusable_shape', '几何缺失、重复站序或不足两个点；保留真实站点与时刻，不绘制此形状',
                                  table='shapes.txt', action='unavailable', details={'shape_id': shape_id})
            continue
        result[shape_id] = [point for _, point in sorted(entries, key=lambda item: item[0])]
    return result


def matches_endpoints(path, stations):
    """Do not attach a shape for the opposite direction or a different branch."""
    def distance(point, station):
        lon, lat = point
        return math.hypot((lat - station['lat']) * 111320,
                          (lon - station['lon']) * 111320 * math.cos(math.radians(lat)))
    d_start = distance(path[0], stations[0])
    d_end = distance(path[-1], stations[-1])
    if d_start <= 500 and d_end <= 500:
        return True
    d_start_rev = distance(path[0], stations[-1])
    d_end_rev = distance(path[-1], stations[0])
    if (d_start <= 500 and d_end <= 1200) or (d_end <= 500 and d_start <= 1200):
        if d_start < d_start_rev and d_end < d_end_rev:
            return True
    return False


def attach_shape(line, trip, shapes, seen, audit=None):
    shape_id = trip.get('shape_id')
    if not shape_id or (line['id'], shape_id) in seen:
        return
    seen.add((line['id'], shape_id))
    path = shapes.get(shape_id)
    if not path or not matches_endpoints(path, line['stations']):
        if audit: audit.issue('unavailable_trip_shape', '行程几何缺失或首末点与站点不符；保留站点和时刻表',
                              trip, action='unavailable', details={'shape_id': shape_id})
        return
    line.setdefault('geometry_paths', []).append(path)
    line.setdefault('shape_ids', []).append(shape_id)
    line['geometry_source'] = 'gtfs_shapes'
