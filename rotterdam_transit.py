"""RET city feed instead of the nationwide feed and slow Overpass queries."""
from amsterdam_transit import source as gvb_source, download_operator

def is_city(code,city):
    return code=='NL' and str(city or '').split(' · ')[0].casefold() in ('rotterdam','鹿特丹')

def source():
    return {**gvb_source(),'id':'rotterdam-ret-gtfs','name':'RET · 鹿特丹地铁、电车与公交',
        'provider':'OVapi / RET','city':'鹿特丹','coverage':'RET 鹿特丹及周边完整运营网络，含市外终点',
        'match_basis':'RET 当地运营机构','default_transport_mode':'subway',
        'coverage_warning':'从 OVapi 全国 GTFS 提取 RET 完整班次。默认显示地铁，可切换电车、公交或单线；无需查询 Overpass。'}

def download(data_dir,force=False):
    return download_operator(data_dir,'RET',force)
