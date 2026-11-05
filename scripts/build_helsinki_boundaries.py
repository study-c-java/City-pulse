"""Snapshot Helsinki's municipality and 34 basic districts from its service map API."""

import json
import urllib.parse
import urllib.request
from pathlib import Path


BASE = 'https://api.hel.fi/servicemap/v2/administrative_division/'
OUTPUT = Path(__file__).resolve().parents[1] / 'web' / 'helsinki-districts.geojson'


def fetch(**params):
    url = BASE + '?' + urllib.parse.urlencode(params)
    request = urllib.request.Request(url, headers={'User-Agent': 'TransitRegionMap/1.0'})
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def feature(item, outline=False):
    geometry = item.get('boundary') or {}
    if geometry.get('type') not in ('Polygon', 'MultiPolygon'):
        raise ValueError(f"Missing polygon for Helsinki division {item.get('origin_id')}")
    name = item['name']['fi']
    return {'type': 'Feature', 'id': f"helsinki-{'city' if outline else 'district'}-{item['origin_id']}",
            'properties': {'name': name, 'local_name': name,
                           'swedish_name': item['name'].get('sv', ''),
                           'admin_level': 'municipality' if outline else 'basic_district',
                           'outline': outline, 'code': item['origin_id']},
            'geometry': geometry}


def main():
    city = fetch(type='muni', origin_id='91', geometry='true')
    districts = fetch(type='district', municipality='helsinki', geometry='true', page_size=100)
    if city.get('count') != 1 or districts.get('count') != 34 or len(districts.get('results', [])) != 34:
        raise ValueError('Helsinki municipality or basic district count changed')
    outer = feature(city['results'][0], True)
    children = [feature(item) for item in districts['results']]
    if len({item['properties']['code'] for item in children}) != 34:
        raise ValueError('Duplicate Helsinki basic district code')
    data = {'type': 'FeatureCollection', 'features': [outer, *children]}
    OUTPUT.write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    print(f'Wrote {len(data["features"])} Helsinki boundaries to {OUTPUT}')


if __name__ == '__main__':
    main()
