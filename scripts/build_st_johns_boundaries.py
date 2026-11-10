import urllib.request
import json
from pathlib import Path

url = 'https://map.stjohns.ca/mapsrv/rest/services/WardMap/MapServer/0/query?where=1%3D1&outFields=*&outSR=4326&f=geojson'
req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
raw = urllib.request.urlopen(req, timeout=20).read().decode('utf-8')
data = json.loads(raw)

def round_coords(c):
    if isinstance(c[0], (int, float)):
        return [round(c[0], 6), round(c[1], 6)]
    return [round_coords(sub) for sub in c]

outline_geom = None
wards_dict = {}

for f in data['features']:
    props = f.get('properties', {})
    w = props.get('WARD')
    geom = f.get('geometry')
    if not geom:
        continue
    g_type = geom.get('type')
    coords = round_coords(geom.get('coordinates'))
    clean_geom = {'type': g_type, 'coordinates': coords}
    
    if w == 0 and outline_geom is None:
        outline_geom = clean_geom
    elif w in (1, 2, 3, 4, 5) and w not in wards_dict:
        wards_dict[w] = {
            'councillor': props.get('COUNCILLOR'),
            'geom': clean_geom
        }

features = [
    {
        'type': 'Feature',
        'properties': {'name': "St. John's", 'outline': True},
        'geometry': outline_geom
    }
]

# Extract bounds
all_coords = []
def extract_all(c):
    if isinstance(c[0], (int, float)):
        all_coords.append(c)
    else:
        for sub in c:
            extract_all(sub)

extract_all(outline_geom['coordinates'])
min_lon = min(c[0] for c in all_coords)
max_lon = max(c[0] for c in all_coords)
min_lat = min(c[1] for c in all_coords)
max_lat = max(c[1] for c in all_coords)

for w in sorted(wards_dict.keys()):
    info = wards_dict[w]
    councillor = info['councillor']
    features.append({
        'type': 'Feature',
        'properties': {
            'name': f'Ward {w}',
            'ward_num': w,
            'official_name': f'Ward {w}',
            'name_zh': f'第{w}选区',
            'name_en': f'Ward {w}',
            'councillor': councillor
        },
        'geometry': info['geom']
    })

result = {
    'type': 'FeatureCollection',
    'keep_city_outline': True,
    'city_display_bounds': [min_lon, min_lat, max_lon, max_lat],
    'source_url': 'https://map.stjohns.ca/mapsrv/rest/services/WardMap/MapServer/0',
    'features': features
}

out_path = Path('web/st-johns-wards.geojson')
out_path.write_text(json.dumps(result, ensure_ascii=False), encoding='utf-8')
print('Generated', out_path, 'successfully!')
print('File size:', out_path.stat().st_size)
print('District count:', len(features) - 1)
print('Display bounds:', result['city_display_bounds'])
