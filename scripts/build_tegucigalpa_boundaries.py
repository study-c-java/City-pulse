"""Build named barrio polygons from the published RMGIR Tegucigalpa layer."""
import sys,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'.boundary-build-deps'))
from shapely.geometry import shape,mapping
from shapely import make_valid
raw=json.loads((ROOT/'data/tegucigalpa-rmgir-barrios.geojson').read_text(encoding='utf-8'))
outer=json.loads((ROOT/'data/tegucigalpa-distrito-central-nominatim.json').read_text(encoding='utf-8'))
city=next(f for f in outer if f['osm_id']==11734396)
features=[{'type':'Feature','properties':{'name':'Distrito Central','outline':True},'geometry':city['geojson']}]
assert len(raw['features'])==716
ids=set();repaired=0
for feature in raw['features']:
    p=feature['properties'];identifier=p['OBJECTID'];assert identifier not in ids;ids.add(identifier)
    name=str(p.get('Barrio_Col') or '').strip()
    if not name:raise ValueError('Unnamed barrio '+str(identifier))
    geom=shape(feature['geometry'])
    if not geom.is_valid:geom=make_valid(geom);repaired+=1
    if geom.geom_type=='GeometryCollection':
        from shapely.ops import unary_union
        geom=unary_union([g for g in geom.geoms if g.geom_type in ('Polygon','MultiPolygon')])
    assert geom.is_valid and not geom.is_empty and geom.geom_type in ('Polygon','MultiPolygon')
    features.append({'type':'Feature','geometry':mapping(geom),'properties':{'name':name,'barrio_id':identifier,'sector':p.get('Sector'),'local_type':p.get('TipodeBarr'),'city':p.get('Ciudad')}})
from collections import defaultdict
from shapely.ops import unary_union
groups=defaultdict(list)
sector_members=defaultdict(list)
for f in features[1:]:
    f['properties']['min_zoom']=2.5
    f['properties']['label_name']=f['properties']['name'].split('(')[0].strip()
    groups[f['properties']['sector']].append(shape(f['geometry']))
    sector_members[f['properties']['sector']].append(f)
overview=[]
for name,geometries in groups.items():
    geom=unary_union(geometries).simplify(0.000025,preserve_topology=True)
    assert geom.is_valid
    members=sector_members[name]
    usable=[f for f in members if not f['properties']['label_name'].upper().startswith(('BALDIO','PROPIEDAD PRIVADA','HACIENDA'))] or members
    representative=max(usable,key=lambda f:shape(f['geometry']).area)
    real_name=representative['properties']['label_name']
    display=real_name if len(real_name)<=4 else real_name.title()
    overview.append({'type':'Feature','properties':{'name':name,'label_name':display,
        'local_name':name+' · 代表街区：'+representative['properties']['name']+'（非正式分区名称）',
        'representative_barrio_id':representative['properties']['barrio_id'],'representative_barrio_name':representative['properties']['name'],
        'max_zoom':2.5,'overview':True,'barrio_count':len(geometries)},'geometry':mapping(geom)})
output={'type':'FeatureCollection','features':features,'overview_features':overview,'city_display_bounds':[-87.301,14.003,-87.122,14.164],'keep_city_outline':False}
(ROOT/'web/tegucigalpa-barrios.geojson').write_text(json.dumps(output,ensure_ascii=False),encoding='utf-8')
print('BARRIOS',len(ids),'REPAIRED',repaired)
