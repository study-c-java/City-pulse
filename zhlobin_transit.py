"""Confirmed local buses; incomplete railway relations are not offered."""
import re
from regional_map_overrides import detailed_region
from minsk_transit import read_network

CONFIG={
    'bus':('当地公交（OSM已收录部分）','bus',[3766193,3767155,8274850,8275026,9402108,9402109]),
}


def sources(code,city):
    if code!='BY' or not detailed_region(code,city):return []
    return [{'id':'osm-zhlobin-'+key,'name':'OpenStreetMap · '+label,
             'kind':'osm','provider':'OpenStreetMap 社区','country_code':'BY','country':'白俄罗斯','city':city,
             'license':'ODbL','auth_required':False,'url':None,'rt':None,
             'registries':['OpenStreetMap'],'match_basis':'公开地图内已确认的线路关系标识',
             'types':['真实线路几何','站点名称（不含时刻表）'],
             'updated':'OSM公开API；24小时缓存','coverage':'日洛宾地区及所选线路实际覆盖地区',
             'coverage_warning':('仅包含已确认的7、11、23路公交双向关系，不代表完整公交网络。' if key=='bus' else '途经日洛宾地区的铁路，完整线路延伸至地区之外；默认保留地区范围。')+'社区数据，不含时刻表和实时到站；不是地铁。',
             'bbox':detailed_region(code,city)['bounds'],'route_modes':[mode],
             'identity_api':'zhlobin-'+key,'cross_region':key=='rail',
             'featured':True,'default_route_groups':key=='bus'}
            for key,(label,mode,roots) in CONFIG.items()]


def import_raw(source,directory,fetch,force=False):
    key=source['identity_api'].removeprefix('zhlobin-')
    return read_network(source,directory,fetch,force,network_config=CONFIG[key])


def annotate(network,raw):
    tags={str(r['id']):r.get('tags',{}) for r in raw.get('elements',[]) if r['type']=='relation'}
    for line in network['lines']:
        row=tags.get(line['id'],{});ref=row.get('ref')
        if not ref:
            match=re.match(r'(?:Аўтобус|Автобус)\s*№(\d+)\s*:',row.get('name',''))
            if match:ref=match.group(1);line['display_short_name']=ref
        line['route_id']='zhlobin-'+row.get('route','route')+'-'+ref if ref else line['id']
        line['color_group_id']=line['route_id']
        if ref:line['physical_line_id']=line['route_id']
    network['source_import_failures']=raw.get('import_failures',[])
    if network['source_import_failures']:network['source']['coverage_warning']+=f" {len(network['source_import_failures'])}个关系暂不可用，详情见质量报告。"
    if raw.get('cache_warning'):network['source']['coverage_warning']+=' '+raw['cache_warning']
    return network
