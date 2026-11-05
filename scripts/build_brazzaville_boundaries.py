"""Fetch Brazzaville's nine named arrondissements from OSM Nominatim.

Run only when rebuilding the checked-in map asset. The application reads the
GeoJSON locally and makes no Nominatim request when showing this city.
"""

import json
import sys
import time
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding='utf-8')
from boundary_http import read_url
from city_boundaries import city_subdivision_coverage, feature_bounds

NAMES = (
    'Makélékélé', 'Bacongo', 'Poto-Poto', 'Moungali', 'Ouenzé',
    'Talangaï', 'Mfilou', 'Madibou', 'Djiri',
)
RAW = ROOT / 'data/brazzaville-nominatim-arrondissements.json'
CITY_RAW = ROOT / 'data/brazzaville-nominatim-commune.json'
OUTPUT = ROOT / 'web/brazzaville-arrondissements.geojson'
IDS = (16356192, 16357002, 16357198, 16359029, 16362075,
       16363022, 16365154, 16370379, 16370647)
CITY_ID = 16370691


def fetch_candidates():
    rows = []
    for name in NAMES:
        query = urllib.parse.urlencode({
            'q': f'{name}, Brazzaville, Republic of the Congo',
            'countrycodes': 'cg', 'format': 'jsonv2', 'polygon_geojson': 1,
            'limit': 5, 'addressdetails': 1,
        })
        payload, _ = read_url('https://nominatim.openstreetmap.org/search?' + query,
                              timeout=20, max_bytes=8_000_000)
        results = json.loads(payload.decode('utf-8'))
        rows.append({'requested_name': name, 'results': results})
        print(name, [(row.get('name'), row.get('osm_type'), row.get('osm_id'),
                      row.get('geojson', {}).get('type')) for row in results])
        time.sleep(1.2)
    RAW.write_text(json.dumps(rows, ensure_ascii=False, separators=(',', ':')),
                   encoding='utf-8')


def fetch_city():
    query = urllib.parse.urlencode({'osm_ids': f'R{CITY_ID}',
                                     'format': 'jsonv2', 'polygon_geojson': 1})
    payload, _ = read_url('https://nominatim.openstreetmap.org/lookup?' + query,
                          timeout=25, max_bytes=8_000_000)
    rows = json.loads(payload.decode('utf-8'))
    if len(rows) != 1 or rows[0].get('osm_id') != CITY_ID:
        raise ValueError('Brazzaville commune relation was not returned')
    CITY_RAW.write_text(json.dumps(rows[0], ensure_ascii=False, separators=(',', ':')),
                        encoding='utf-8')


def build():
    candidates = json.loads(RAW.read_text(encoding='utf-8'))
    city = json.loads(CITY_RAW.read_text(encoding='utf-8'))
    if city.get('osm_type') != 'relation' or city.get('osm_id') != CITY_ID:
        raise ValueError('Wrong Brazzaville municipality relation')
    outer = {'type': 'Feature', 'id': f'osm-relation-{CITY_ID}',
             'properties': {'name': 'Brazzaville', 'local_name': 'Brazzaville',
                            'outline': True, 'osm_id': CITY_ID},
             'geometry': city['geojson']}
    districts = []
    for row, name, osm_id in zip(candidates, NAMES, IDS, strict=True):
        if row['requested_name'] != name:
            raise ValueError(f'Unexpected candidate order: {name}')
        matches = [item for item in row['results'] if item.get('osm_type') == 'relation'
                   and item.get('osm_id') == osm_id and
                   item.get('geojson', {}).get('type') in ('Polygon', 'MultiPolygon')]
        if len(matches) != 1:
            raise ValueError(f'Missing polygon for {name} ({osm_id})')
        districts.append({'type': 'Feature', 'id': f'osm-relation-{osm_id}',
                          'properties': {'name': name, 'local_name': name,
                                         'admin_level': 'arrondissement',
                                         'osm_id': osm_id},
                          'geometry': matches[0]['geojson']})
    coverage = city_subdivision_coverage(districts, outer)
    if coverage < .8:
        raise ValueError(f'Arrondissements cover only {coverage:.1%} of commune')
    boxes = [feature_bounds(feature) for feature in districts]
    print('commune bounds:', feature_bounds(outer))
    print('district coverage:', round(coverage, 3))
    print('district bounds:', list(zip(NAMES, boxes)))
    result = {'type': 'FeatureCollection', 'features': [outer, *districts],
              'city_display_bounds': [15.13, -4.39, 15.34, -4.09],
              'keep_city_outline': True}
    OUTPUT.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')),
                      encoding='utf-8')


if __name__ == '__main__':
    if '--fetch' in sys.argv:
        fetch_candidates()
    if not CITY_RAW.exists() or '--fetch' in sys.argv:
        fetch_city()
    build()
