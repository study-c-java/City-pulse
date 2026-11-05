"""Build a local settlement boundary snapshot clipped to the saved OSM city extent.
Requires Shapely only when rebuilding, not when running the application.
"""
import sys,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'.boundary-build-deps'))
from shapely.geometry import shape,mapping
from shapely import make_valid
raw=json.loads((ROOT/'data/montenegro-settlements-emapa.geojson').read_text(encoding='utf-8'))
outline=json.loads((ROOT/'data/podgorica-municipality-nominatim.json').read_text(encoding='utf-8'))
record=next(f for f in outline if f['osm_id']==2319360)
city_feature={'type':'Feature','properties':{'name':'Podgorica','outline':True},'geometry':record['geojson']}
city=make_valid(shape(city_feature['geometry']))
features=[city_feature];retained=[]
for f in raw['features']:
    p=f['properties']
    if str(p.get('parent_id'))!='20176':continue
    geom=make_valid(shape(f['geometry'])).intersection(city)
    if geom.is_empty or geom.area<0.000001:continue
    if geom.geom_type=='GeometryCollection':
        from shapely.ops import unary_union
        geom=unary_union([g for g in geom.geoms if g.geom_type in ('Polygon','MultiPolygon')])
    if geom.geom_type not in ('Polygon','MultiPolygon') or not geom.is_valid:raise ValueError(p)
    features.append({'type':'Feature','geometry':mapping(geom),'properties':{'name':p['name'],'settlement_code':p['official_id'],'boundary_kind':'naselje','clipped_to_city':True}})
    retained.append(geom)
assert len(features)>20
assert not any(f['properties'].get('name') in ('Tuzi','Golubovci') for f in features[1:])
from shapely.ops import unary_union
coverage=unary_union(retained).area/city.area
print('SETTLEMENTS',len(retained),'COVERAGE',round(coverage,4),'INVALID',sum(not g.is_valid for g in retained))
(ROOT/'web/podgorica-settlements.geojson').write_text(json.dumps({'type':'FeatureCollection','features':features},ensure_ascii=False),encoding='utf-8')
