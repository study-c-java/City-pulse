"""Additional publicly downloadable rail schedules serving Seoul."""

def sources(code, city):
    if code!='KR' or str(city or '').split(' · ')[0].casefold() not in ('首尔','首爾','seoul','서울'):
        return []
    return [{'id':'korail-seoul-gtfs','name':'Korail · 首尔出发的韩国铁路（GTFS）',
        'provider':'Mikołaj Kuranowski · Korail 时刻表转换',
        'country_code':'KR','city':'首尔','country':'韩国',
        'coverage':'含首尔站的韩国铁路网络；延伸至全国，不是首尔城市交通全网',
        'updated':'发布方持续更新；导入时读取实际运行日历',
        'kind':'gtfs','url':'https://mkuran.pl/gtfs/korail.zip',
        'license':'CC BY 4.0 · Mikołaj Kuranowski · https://mkuran.pl/gtfs/',
        'types':['铁路线路与站点','GTFS 静态时刻表'], 'auth_required':False,'rt':None,
        'registries':['MKuran GTFS'],'match_basis':'已核验首尔站坐标',
        'coverage_warning':'社区根据 Korail 时刻表转换的城际铁路数据，包含 KTX 等服务；不是首尔地铁、公交全网。铁路缺少精确轨迹时按相邻车站连线。署名：Mikołaj Kuranowski（CC BY 4.0）。'}]
