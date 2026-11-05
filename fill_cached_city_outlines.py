"""Fill ordinary-city outlines from already downloaded municipal tiers.

No network calls; ambiguous names and non-municipal national tiers are skipped.
"""
import argparse
import csv
import hashlib
import json
import time

from app import DATA, CITY_BACKGROUNDS, CITY_ALIASES, COUNTRIES, region_city_profiles
from region_cities import city_choices, country_choices
from city_map_policy import city_boundary_names
from city_boundaries import feature_bounds, simplify, outline_policy_view
from city_subdivisions import normalized_feature
from global_boundaries import ISO3, boundary_name_key
from audit_city_outlines import cache_path, stored_outline, policy, geometry_errors

# These national tiers contain municipalities. A county or province sharing
# a city's name is not used as a substitute for that city's legal boundary.
MUNICIPAL_TIERS = {'BE':'ADM4', 'BG':'ADM2', 'ES':'ADM3', 'IT':'ADM4', 'PL':'ADM3', 'RO':'ADM2'}


def load_source(code):
    def saved(url):
        path = CITY_BACKGROUNDS.directory / ('global-source-'+hashlib.sha256(url.encode()).hexdigest()[:24]+'.json')
        return json.loads(path.read_text(encoding='utf-8')), path.stat().st_mtime
    catalog, _ = saved(f'https://www.geoboundaries.org/api/current/gbOpen/{ISO3[code]}/ALL/')
    row = next(r for r in catalog if r.get('boundaryISO')==ISO3[code] and r.get('boundaryType')==MUNICIPAL_TIERS[code])
    geometry, fetched_at = saved(row['simplifiedGeometryGeoJSON'])
    by_name = {}
    for feature in geometry.get('features', []):
        if feature.get('geometry', {}).get('type') not in ('Polygon', 'MultiPolygon'): continue
        name = boundary_name_key(feature.get('properties', {}).get('shapeName', ''))
        if name: by_name.setdefault(name, []).append(feature)
    return row, by_name, fetched_at


def fill(city, source):
    _, path = cache_path(city)
    existing = stored_outline(city, path)
    if existing and existing.get('geojson', {}).get('features'): return 'unchanged'
    if not source: return 'needs_source'
    row, by_name, fetched_at = source
    names = {boundary_name_key(name) for name in city_boundary_names(city['country_code'], city['name'], city['aliases'], city['bounds'])}
    candidates = {f.get('properties', {}).get('shapeID'): f for name in names for f in by_name.get(name, [])}
    if city['bounds']:
        w, s, e, n = city['bounds']
        candidates = {key: f for key, f in candidates.items() if (lambda b:b[0]<=e and b[2]>=w and b[1]<=n and b[3]>=s)(feature_bounds(f))}
    if not candidates: return 'needs_source'
    if len(candidates)!=1 or None in candidates: return 'ambiguous'
    feature = next(iter(candidates.values()))
    if geometry_errors(feature): return 'invalid_geometry'
    outer = normalized_feature(feature, city['name'], 'geoboundaries-'+str(feature['properties']['shapeID']), simplify)
    outer['properties'].update(outline=True, local_name=feature['properties']['shapeName'],
                               boundary_level=row['boundaryType'], data_year=row.get('boundaryYearRepresented'))
    credit = {'attribution':'geoBoundaries gbOpen · '+str(row.get('boundarySource') or ISO3[city['country_code']])+
              ' · '+str(row.get('boundaryYearRepresented') or '')+' · CC BY 4.0', 'source_url':'https://www.geoboundaries.org/api.html'}
    result = {'status':'ready', 'name':city['name'], 'country_code':city['country_code'], 'source':'geoboundaries',
              'scope':'city', 'stage':'city', 'schema':6, 'district_count':0, 'partial':False,
              'coordinate_system':'WGS84', 'fetched_at':fetched_at, 'last_checked_at':time.time(),
              'data_year':row.get('boundaryYearRepresented'), 'boundary_level':row['boundaryType'],
              'geometry_source_url':row['simplifiedGeometryGeoJSON'], **credit, 'sources':[credit],
              'geojson':{'type':'FeatureCollection', 'features':[outer]}, 'message':'城市外轮廓已加载。'}
    CITY_BACKGROUNDS._write(path, outline_policy_view(result, city['country_code'], policy(city)))
    return 'written'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--country', action='append', help='ISO country codes; default examines all ordinary cities')
    args = parser.parse_args()
    rows = list(csv.DictReader((DATA/'feeds_v2.csv').open(encoding='utf-8-sig')))
    profiles = region_city_profiles()
    countries = country_choices(rows, profiles, CITY_ALIASES, COUNTRIES)
    outcomes = []
    for country in countries:
        code = country['code']
        if args.country and code not in args.country: continue
        source = None
        if code in MUNICIPAL_TIERS:
            try: source = load_source(code)
            except (OSError, ValueError, StopIteration, KeyError): pass
        for city in city_choices(code, rows, profiles, CITY_ALIASES):
            if city['map_detail']!='city': continue
            outcomes.append({'id':city['id'], 'country_code':code, 'city':city['name'], 'result':fill(city, source)})
        print(json.dumps({'country':code, 'written':sum(r['result']=='written' for r in outcomes if r['country_code']==code)}, ensure_ascii=False), flush=True)
    report = {'generated_at':time.time(), 'network_requests':0, 'city_count':len(outcomes),
              'summary':{key:sum(r['result']==key for r in outcomes) for key in
                         ('written', 'unchanged', 'needs_source', 'ambiguous', 'invalid_geometry')}, 'cities':outcomes}
    path = DATA/'city-boundary-outer-fill.json'
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k!='cities'}, ensure_ascii=False))


if __name__=='__main__': main()
