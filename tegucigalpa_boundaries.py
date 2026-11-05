"""Published Tegucigalpa/Comayagüela barrio and colonia boundaries."""
import json


def is_tegucigalpa(code,city):
    return code=='HN' and str(city).split(' · ')[0].casefold() in ('tegucigalpa','特古西加尔巴','德古西加巴','distrito central')


def tegucigalpa_outline(web,code,city,bounds=None,include_children=True):
    if not is_tegucigalpa(code,city):return None
    path=web/'tegucigalpa-barrios.geojson'
    data=json.loads(path.read_text(encoding='utf-8'))
    children=[f for f in data['features'] if not f['properties'].get('outline')]
    if len(children)!=716 or len({f['properties']['barrio_id'] for f in children})!=716:
        raise ValueError('Tegucigalpa 街区数据不完整')
    if not include_children:data={**data,'features':[f for f in data['features'] if f['properties'].get('outline')]}
    sources=[{'attribution':'Proyecto Mesoamérica · RMGIR · Honduras / Barrios y colonias / Tegucigalpa',
              'source_url':'https://rmgir.proyectomesoamerica.org/server/rest/services/RMGIR/Honduras_Datos_B%C3%A1sicos_WGS84/MapServer/47'},
             {'attribution':'© OpenStreetMap contributors · ODbL · Distrito Central 市界',
              'source_url':'https://www.openstreetmap.org/relation/11734396'}]
    return {'status':'ready','schema':13,'name':'Tegucigalpa','country_code':'HN','source':'tegucigalpa_rmgir_barrios_v4',
        'scope':'districts' if include_children else 'city','stage':'districts' if include_children else 'city','partial':False,
        'district_count':716 if include_children else 0,'region_kind':'街区与居住片区（barrios / colonias）','geojson':data,
        'sources':sources,**sources[0],
        'scope_note':'显示 RMGIR Tegucigalpa 图层收录的 716 个街区与居住片区，含 Comayagüela 城区；不是 716 个正式区县，也不覆盖 Distrito Central 全部乡村。默认显示按原始 Sector 字段合并的 30 个分区概览，放大至 2.5 倍后显示 716 个街区细节；概览以分区内面积较大的具名街区标注，便于识别，不是正式分区名称。',
        'message':'Tegucigalpa 已收录的 716 个街区与居住片区边界及名称已加载。','fetched_at':path.stat().st_mtime}
