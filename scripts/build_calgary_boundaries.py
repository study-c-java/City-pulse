"""Build Calgary wards and their dissolved city outline from Open Calgary."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / '.boundary-build-deps'))
from shapely.geometry import shape, mapping
from shapely.ops import unary_union
from shapely import make_valid

raw = json.loads((ROOT / 'data/calgary-official-wards.geojson').read_text(encoding='utf-8'))
assert len(raw['features']) == 14
communities = json.loads((ROOT / 'data/calgary-official-communities.geojson').read_text(encoding='utf-8'))
ward_shapes = {int(f['properties']['ward_num']): shape(f['geometry']) for f in raw['features']}
by_ward = {number: [] for number in ward_shapes}
for community in communities['features']:
    p = community['properties']
    if p.get('class') != 'Residential':
        continue
    geom = make_valid(shape(community['geometry']))
    overlaps = {number: geom.intersection(ward).area for number, ward in ward_shapes.items() if geom.intersects(ward)}
    if not overlaps:
        continue
    number = max(overlaps, key=overlaps.get)
    if overlaps[number] < geom.area * .5:
        continue
    by_ward[number].append((p, overlaps[number]))
features = []
ids = set()
for row in raw['features']:
    number = int(row['properties']['ward_num'])
    assert number not in ids
    ids.add(number)
    polygon = shape(row['geometry'])
    assert polygon.is_valid and not polygon.is_empty
    assert -115 < polygon.bounds[0] < polygon.bounds[2] < -113
    assert 50 < polygon.bounds[1] < polygon.bounds[3] < 52
    candidates = by_ward[number]
    assert candidates
    established = [item for item in candidates if item[0].get('srg') == 'ESTABLISHED'] or candidates
    representative = max(established, key=lambda item: item[1])[0]['name'].title()
    features.append({'type': 'Feature', 'id': f'calgary-ward-{number}',
                     'properties': {'name': f'Ward {number}', 'ward_num': number,
                                    'label_name': representative,
                                    'representative_community': representative,
                                    'community_names': sorted(item[0]['name'].title() for item in candidates),
                                    'local_name': f'代表社区：{representative}（社区名，并非正式选区名称）'},
                     'geometry': row['geometry']})
assert ids == set(range(1, 15))
union = unary_union([shape(f['geometry']) for f in features])
assert union.is_valid
assert abs(sum(shape(f['geometry']).area for f in features)-union.area) < union.area*0.000001
features.sort(key=lambda f: f['properties']['ward_num'])
outline = {'type': 'Feature', 'id': 'calgary-wards-city-outline',
           'properties': {'name': 'Calgary', 'outline': True}, 'geometry': mapping(union)}
result = {'type': 'FeatureCollection', 'features': [outline, *features],
          'keep_city_outline': True, 'city_display_bounds': list(union.bounds)}
(ROOT / 'web/calgary-wards.geojson').write_text(json.dumps(result, ensure_ascii=False), encoding='utf-8')
print('PASS: 14 official wards, valid geometries, no overlapping area, dissolved city outline')
