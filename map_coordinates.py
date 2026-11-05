"""Normalize imported transit geography once; resident Beijing stays independent."""
import math
from china_boundaries import to_wgs84


def normalize_network_coordinates(network):
    region=network.get('region') or {}
    system=str(region.get('coordinate_system') or 'WGS84').upper().replace('-','').replace('_','')
    if system not in ('GCJ02','GCJ2'):
        if not region.get('coordinate_system'):
            return {**network,'region':{**region,'coordinate_system':'WGS84'}}
        return network
    def convert(point):
        if not isinstance(point.get('lon'),(int,float)) or not isinstance(point.get('lat'),(int,float)):
            return point
        lon,lat=to_wgs84([point['lon'],point['lat']])
        return {**point,'lon':lon,'lat':lat}
    lines=[{**line,'stations':[convert(point) for point in line.get('stations',[])]} for line in network.get('lines',[])]
    points=[p for line in lines for p in line['stations'] if isinstance(p.get('lon'),(int,float)) and isinstance(p.get('lat'),(int,float)) and math.isfinite(p['lon']) and math.isfinite(p['lat'])]
    bounds=[min(p['lon'] for p in points),min(p['lat'] for p in points),max(p['lon'] for p in points),max(p['lat'] for p in points)] if points else region.get('bounds')
    result={**network,'lines':lines,'region':{**region,'coordinate_system':'WGS84','source_coordinate_system':'GCJ-02','bounds':bounds}}
    if network.get('timetable',{}).get('stops'):
        result['timetable']={**network['timetable'],'stops':{key:convert(point) for key,point in network['timetable']['stops'].items()}}
    return result
