"""Real OSM member-way paths, keeping disconnected pieces separate."""
from import_quality import finite_coordinates


TRACK_ROLES = ('','forward','backward')


def member_paths(relation):
    paths=[]
    for member in relation.get('members',[]):
        if member.get('type')!='way' or (member.get('role') or '').lower() not in TRACK_ROLES:continue
        geometry=member.get('geometry',[])
        if len(geometry)<2 or any(not point or not finite_coordinates(point.get('lat'),point.get('lon')) for point in geometry):continue
        path=[[float(point['lon']),float(point['lat'])] for point in geometry]
        if member.get('role')=='backward':path.reverse()
        paths.append(path)
    return paths
