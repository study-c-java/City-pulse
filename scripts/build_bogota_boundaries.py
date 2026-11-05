"""Build the Bogotá locality map from the city's public ArcGIS layer."""

import json
import re
import sys
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding='utf-8')

from boundary_http import read_url
from city_boundaries import city_subdivision_coverage, feature_bounds

SOURCE = ('https://mapas.ambientebogota.gov.co/server/rest/services/'
          'Territorializacion/Territorializacion_SDA_2025/FeatureServer/3/query')
RAW = ROOT / 'data/bogota-localidades-official.json'
OUT = ROOT / 'web/bogota-localidades.geojson'
EXISTING = ROOT / 'data/boundaries/outline-93d3e9433e96d76d80afc543.json'


def fetch():
    url = SOURCE + '?' + urllib.parse.urlencode({
        'where': '1=1', 'outFields': '*', 'returnGeometry': 'true',
        'outSR': 4326, 'f': 'geojson',
    })
    payload, _ = read_url(url, timeout=35, max_bytes=30_000_000)
    raw = json.loads(payload.decode('utf-8'))
    if raw.get('type') != 'FeatureCollection' or len(raw.get('features', [])) != 20:
        raise ValueError('Bogotá official locality layer did not return 20 polygons')
    RAW.write_text(json.dumps(raw, ensure_ascii=False, separators=(',', ':')),
                   encoding='utf-8')


def build():
    raw = json.loads(RAW.read_text(encoding='utf-8'))
    outer = json.loads(EXISTING.read_text(encoding='utf-8'))['geojson']['features'][0]
    if not outer.get('properties', {}).get('outline'):
        raise ValueError('Bogotá city outline is missing')
    children = []
    for item in raw['features']:
        props = item['properties']
        name = re.sub(r'^\d+\s*-\s*', '', str(props.get('nombre_loc') or '').strip())
        code = str(props.get('codigo_loc') or props.get('cod_loc') or props.get('COD_LOC') or '').strip()
        geometry = item.get('geometry') or {}
        if not name or geometry.get('type') not in ('Polygon', 'MultiPolygon'):
            raise ValueError(f'Invalid locality polygon: {props}')
        children.append({'type': 'Feature', 'id': 'bogota-localidad-' + (code or name),
                         'properties': {'name': name, 'local_name': name,
                                        'locality_code': code,
                                        'admin_level': 'localidad'},
                         'geometry': geometry})
    names = {item['properties']['name'] for item in children}
    if len(children) != 20 or len(names) != 20:
        raise ValueError('Bogotá locality names are not unique or incomplete')
    coverage = city_subdivision_coverage(children, outer)
    if coverage < .9:
        raise ValueError(f'Official localities cover only {coverage:.1%} of city polygon')
    print('localities:', sorted(names))
    print('city bounds:', feature_bounds(outer))
    print('coverage:', round(coverage, 3))
    OUT.write_text(json.dumps({'type': 'FeatureCollection',
                               'features': [outer, *children],
                               'city_display_bounds': [-74.25, 4.45, -73.98, 4.84],
                               'keep_city_outline': False},
                              ensure_ascii=False, separators=(',', ':')),
                   encoding='utf-8')


if __name__ == '__main__':
    if '--fetch' in sys.argv or not RAW.exists():
        fetch()
    build()
