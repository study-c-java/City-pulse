"""Build the Vaasa major-district map from reviewed OSM relations.

Requires shapely for this offline geometry preprocessing step. The web app
itself still uses only the Python standard library.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IDS = {
    'Keskusta': 11930886,
    'Vöyrinkaupunki': 11930928,
    'Vaskiluoto': 11931015,
    'Palosaari': 11931113,
    'Gerby': 11931679,
    'Kotiranta': 11931725,
    'Huutoniemi': 11931778,
    'Ristinummi': 11931939,
    'Höstvesi': 11932028,
    'Suvilahti': 11931139,
    'Sundom': 11931249,
    'Vähäkyrö': 2249140,
}


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    sys.path.insert(0, str(ROOT))
    from city_boundaries import city_subdivision_coverage, feature_bounds
    from shapely.geometry import shape, mapping
    from shapely.geometry import MultiPolygon
    from shapely.validation import make_valid

    candidates = json.loads((ROOT / 'data/vaasa-nominatim-full.json').read_text(encoding='utf-8'))
    candidates = {item['osm_id']: item for item in candidates}
    current = json.loads((ROOT / 'data/boundaries/outline-2c8d3d07b556643aed0df3fc.json').read_text(encoding='utf-8'))
    outer = current['geojson']['features'][0]
    assert outer['properties']['outline'] and outer['properties']['name'] == 'Vaasa'
    land = make_valid(shape(outer['geometry']))
    features = [outer]
    for name, osm_id in IDS.items():
        candidate = candidates.get(osm_id)
        if not candidate or candidate['category'] != 'boundary' or candidate['type'] != 'administrative':
            raise ValueError(f'Missing reviewed administrative relation: {name} ({osm_id})')
        source_geometry = candidate['geojson']
        if source_geometry['type'] not in ('Polygon', 'MultiPolygon'):
            raise ValueError(f'Non-polygon geometry for {name}')
        clipped = make_valid(shape(source_geometry)).intersection(land)
        if clipped.is_empty or clipped.area <= 0:
            raise ValueError(f'No land geometry for {name}')
        polygons = [clipped] if clipped.geom_type == 'Polygon' else [part for part in clipped.geoms if part.geom_type == 'Polygon']
        geometry = mapping(polygons[0] if len(polygons) == 1 else MultiPolygon(polygons))
        features.append({'type': 'Feature', 'id': f'osm-relation-{osm_id}',
                         'properties': {'name': name, 'local_name': name,
                                        'admin_level': 'major_district', 'outline': False,
                                        'osm_id': osm_id},
                         'geometry': geometry})
    coverage = city_subdivision_coverage(features[1:], outer)
    if coverage < 0.7:
        raise ValueError(f'Unexpectedly low Vaasa district coverage: {coverage:.1%}')
    print(f'Vaasa districts: {len(features)-1}; approximate city coverage: {coverage:.1%}')
    for feature in features[1:]:
        print(feature['properties']['name'], feature_bounds(feature))
    output = {'type': 'FeatureCollection',
              'features': features,
              'city_display_bounds': [21.28, 62.975, 21.84, 63.185],
              'keep_city_outline': True}
    (ROOT / 'web/vaasa-districts.geojson').write_text(
        json.dumps(output, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')


if __name__ == '__main__':
    main()
