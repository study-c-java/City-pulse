"""Refresh the 16 Manila district polygons from OpenStreetMap relations."""

import json
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from city_boundaries import relation_feature


DISTRICTS = {
    'Malate': 103704, 'Ermita': 103706, 'Intramuros': 103707,
    'Santa Cruz': 1570467, 'San Andres Bukid': 104054,
    'Santa Ana': 104055, 'Paco': 104058, 'San Miguel': 104060,
    'Quiapo': 104061, 'Pandacan': 104062, 'San Nicolas': 104063,
    'Port Area': 104064, 'Tondo': 131573, 'Binondo': 141867,
    'Santa Mesa': 186436, 'Sampaloc': 186448,
}


def fetch_relation(relation_id):
    url = f'https://www.openstreetmap.org/api/0.6/relation/{relation_id}/full'
    for attempt in range(3):
        try:
            request = urllib.request.Request(url, headers={'User-Agent': 'TransitMap/1.0 (Manila boundary verification)'})
            with urllib.request.urlopen(request, timeout=25) as response:
                root = ET.fromstring(response.read())
            nodes = {node.attrib['id']: {'lat': float(node.attrib['lat']), 'lon': float(node.attrib['lon'])}
                     for node in root.findall('node')}
            ways = {way.attrib['id']: [nodes[nd.attrib['ref']] for nd in way.findall('nd')]
                    for way in root.findall('way')}
            relation = next(row for row in root.findall('relation') if row.attrib['id'] == str(relation_id))
            tags = {tag.attrib['k']: tag.attrib['v'] for tag in relation.findall('tag')}
            members = [{'type': 'way', 'role': member.attrib.get('role', ''),
                        'geometry': ways.get(member.attrib['ref'], [])}
                       for member in relation.findall('member') if member.attrib['type'] == 'way']
            return relation_feature({'id': relation_id, 'tags': tags, 'members': members})
        except (OSError, ValueError, StopIteration, ET.ParseError):
            if attempt == 2:
                raise
            time.sleep(2 * (attempt + 1))


def main():
    outer = fetch_relation(103703)
    if not outer:
        raise ValueError('Manila: missing city polygon')
    outer['properties'].update(name='Manila', local_name='Manila', outline=True)
    features = [outer]
    for name, relation_id in DISTRICTS.items():
        feature = fetch_relation(relation_id)
        if not feature:
            raise ValueError(f'{name}: missing closed polygon')
        feature['properties']['name'] = name
        feature['properties']['local_name'] = name
        feature['properties']['outline'] = False
        features.append(feature)
        print(name, relation_id, flush=True)
    path = Path(__file__).resolve().parents[1] / 'web' / 'manila-districts.geojson'
    path.write_text(json.dumps({'type': 'FeatureCollection', 'features': features},
                               ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    print(path, flush=True)


if __name__ == '__main__':
    main()
