"""Refresh the verified Sucre bus relation snapshot from the OSM public API.

The city has no usable rail route in the current Overpass result. This script
downloads only bus relations identified in a small Sucre city-centre map query;
the application imports the resulting local snapshot without contacting OSM.
"""

import concurrent.futures
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parent
TARGET = ROOT / 'data' / 'sucre-bus-osm.json'
RELATIONS = (
    9634367, 18369100, 18370665, 18371993, 18372385, 18372464,
    18387275, 18387276, 18471867, 18476006, 18476007, 18476008,
    18480848, 18480871, 18482677, 18483843, 18484759, 18496407,
    18502089, 18508083, 18508084, 18508331, 18508332, 18508468,
    18508512, 18511245, 18511409, 18511924, 18512527, 18514560,
    18514664, 18514681, 18514694, 18514722, 18518210, 18518225,
)


def download(identifier):
    url = f'https://api.openstreetmap.org/api/0.6/relation/{identifier}/full.json'
    result = subprocess.run(
        ['curl.exe', '-fsSL', '--retry', '2', '--max-time', '30',
         '-A', 'TransitDataLab/1.0 (Sucre bus source refresh)', url],
        capture_output=True, check=True,
    )
    data = json.loads(result.stdout)
    relation = next((row for row in data.get('elements', [])
                     if row.get('type') == 'relation' and row.get('id') == identifier), None)
    if not relation or relation.get('tags', {}).get('route') != 'bus':
        raise ValueError(f'{identifier}: no bus route relation')
    return data


def main():
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        payloads = list(pool.map(download, RELATIONS))
    objects = {(row['type'], row['id']): row
               for payload in payloads for row in payload['elements']}
    relations = []
    nodes = {}
    for identifier in RELATIONS:
        relation = dict(objects[('relation', identifier)])
        members = []
        for member in relation['members']:
            member = dict(member)
            if member['type'] == 'node':
                node = objects.get(('node', member['ref']))
                if node:
                    member.update(lat=node['lat'], lon=node['lon'], tags=node.get('tags', {}))
                    nodes[node['id']] = node
            elif member['type'] == 'way':
                way = objects.get(('way', member['ref']))
                if way:
                    points = [objects.get(('node', ref)) for ref in way['nodes']]
                    if all(points):
                        member['geometry'] = [{'lat': point['lat'], 'lon': point['lon']}
                                              for point in points]
            members.append(member)
        relation['members'] = members
        relations.append(relation)
    snapshot = {
        'source': 'OpenStreetMap contributors',
        'license': 'ODbL',
        'retrieved_at': datetime.now(timezone.utc).isoformat(),
        'relation_count': len(relations),
        'elements': [*relations, *nodes.values()],
    }
    TARGET.write_text(json.dumps(snapshot, ensure_ascii=False, separators=(',', ':')),
                      encoding='utf-8')
    print(f'{TARGET}: {len(relations)} bus route relations, {len(nodes)} stop nodes')


if __name__ == '__main__':
    main()
