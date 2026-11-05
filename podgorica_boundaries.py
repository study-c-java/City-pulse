"""Podgorica settlement boundaries clipped to the current capital municipality."""
import json


def is_podgorica(code,city):
    return code=='ME' and str(city).split(' · ')[0].casefold() in ('podgorica','波德戈里察','波德里查','подгорица')


def podgorica_outline(web,code,city,bounds=None,include_children=True):
    if not is_podgorica(code,city):return None
    path=web/'podgorica-settlements.geojson'
    data=json.loads(path.read_text(encoding='utf-8'))
    children=[f for f in data['features'] if not f['properties'].get('outline')]
    if len(children)!=98 or len({f['properties']['settlement_code'] for f in children})!=98:
        raise ValueError('Podgorica 居民地区边界不完整')
    if not include_children:data={**data,'features':[f for f in data['features'] if f['properties'].get('outline')]}
    sources=[{'attribution':'eMapa · naselja 居民地区边界','source_url':'https://emapa.me/'},
             {'attribution':'© OpenStreetMap contributors · ODbL · Podgorica 市级外边界','source_url':'https://www.openstreetmap.org/relation/2319360'}]
    return {'status':'ready','schema':10,'name':'Podgorica','country_code':'ME','source':'podgorica_settlements_clipped_v1',
        'scope':'districts' if include_children else 'city','stage':'districts' if include_children else 'city','partial':False,
        'district_count':98 if include_children else 0,'region_kind':'居民地区（naselja，非社区行政区）','geojson':data,
        'sources':sources,**sources[0],
        'scope_note':'显示当前 Podgorica 市级范围内的 98 个居民地区（naselja）及裁切片区；不是 mjesne zajednice 社区划分。原始居民地数据采用历史市级归属，已按当前 OSM 市界裁切，排除 Tuzi、Zeta 市外区域。',
        'message':'Podgorica 市级轮廓及 98 个居民地区边界已加载。',
        'fetched_at':path.stat().st_mtime}
