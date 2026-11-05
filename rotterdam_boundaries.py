"""Rotterdam's 2026 CBS land wijk boundaries, served locally."""
import json


def is_rotterdam(code,city):
    return code=='NL' and str(city).split(' · ')[0].casefold() in ('rotterdam','鹿特丹')


def rotterdam_outline(web,code,city,bounds=None,include_children=True):
    if not is_rotterdam(code,city):return None
    path=web/'rotterdam-wijken.geojson'
    data=json.loads(path.read_text(encoding='utf-8'))
    districts=[f for f in data['features'] if not f['properties'].get('outline')]
    if len(districts)!=21 or len({f['properties']['district_code'] for f in districts})!=21:
        raise ValueError('鹿特丹 CBS 分区数据不完整')
    if not include_children:data={**data,'features':[f for f in data['features'] if f['properties'].get('outline')]}
    credit={'attribution':'CBS / PDOK · Wijk- en Buurtkaart 2026 · CC BY 4.0',
            'source_url':'https://api.pdok.nl/cbs/wijken-en-buurten-2026/ogc/v1/collections/wijken/items?gm_code=GM0599&limit=100&f=json'}
    return {'status':'ready','schema':10,'name':'鹿特丹','country_code':'NL','source':'rotterdam_cbs_wijken_2026',
            'scope':'districts' if include_children else 'city','stage':'districts' if include_children else 'city',
            'partial':False,'district_count':21 if include_children else 0,'region_kind':'市内统计分区（wijken）',
            'geojson':data,'sources':[credit],**credit,
            'scope_note':'显示 CBS 2026 年鹿特丹 21 个陆地区 wijk 统计分区，包含港区；水域 Groot water 不作为陆地区县标注。',
            'message':'鹿特丹 21 个陆地区统计分区边界及名称已加载。','fetched_at':path.stat().st_mtime}
