"""Direct public district sources for frequently selected world cities."""
from __future__ import annotations

import hashlib
import json
import math
import os
import ssl
import subprocess
import time
import urllib.error
import urllib.parse
from pathlib import Path


JAPAN_CITIES = {
    '大阪': ('27', '大阪市'), '京都': ('26', '京都市'), '横滨': ('14', '横浜市'),
    '名古屋': ('23', '名古屋市'), '福冈': ('40', '福岡市'), '札幌': ('01', '札幌市'),
    '仙台': ('04', '仙台市'), '神户': ('28', '神戸市'),
    '北九州': ('40', '北九州市'), '熊本': ('43', '熊本市'), '静冈': ('22', '静岡市'),
}
CITY_ALIASES = {
    '大阪': ['Osaka', '大阪市'], '京都': ['Kyoto', '京都市'], '横滨': ['Yokohama', '横浜', '横浜市'],
    '名古屋': ['Nagoya', '名古屋市'], '福冈': ['Fukuoka', '福岡', '福岡市'],
    '札幌': ['Sapporo', '札幌市'], '仙台': ['Sendai', '仙台市'], '神户': ['Kobe', '神戸', '神戸市'],
    '北九州': ['Kitakyushu', 'Kitakyūshū', '北九州市'],
    '熊本': ['Kumamoto', '熊本市'], '静冈': ['Shizuoka', '静岡', '静岡市'],
    '伦敦': ['London', 'Greater London'], '巴黎': ['Paris'],
    '纽约': ['New York', 'New York City', 'NYC'],
    '华盛顿': ['Washington', 'Washington DC', 'Washington, D.C.', 'Washington D.C.', 'District of Columbia'],
    '悉尼': ['Sydney', 'Greater Sydney'], '墨尔本': ['Melbourne', 'Greater Melbourne'],
    '布里斯班': ['Brisbane', 'Greater Brisbane'], '珀斯': ['Perth', 'Greater Perth'],
    '阿德莱德': ['Adelaide', 'Greater Adelaide'], '堪培拉': ['Canberra', 'Australian Capital Territory'],
    '维也纳': ['Vienna', 'Wien'], '马德里': ['Madrid'], '罗马': ['Rome', 'Roma'],
    '柏林': ['Berlin'],
    '阿姆斯特丹': ['Amsterdam'], '布宜诺斯艾利斯': ['Buenos Aires', 'Ciudad Autónoma de Buenos Aires'],
}
AU_CITIES = {'悉尼': 'Greater Sydney', '墨尔本': 'Greater Melbourne', '布里斯班': 'Greater Brisbane',
             '珀斯': 'Greater Perth', '阿德莱德': 'Greater Adelaide', '堪培拉': 'Australian Capital Territory'}
CITY_COUNTRIES = {**{name: 'JP' for name in JAPAN_CITIES}, **{name: 'AU' for name in AU_CITIES},
                  '伦敦': 'GB', '巴黎': 'FR', '纽约': 'US', '华盛顿': 'US',
                  '维也纳': 'AT', '马德里': 'ES', '罗马': 'IT', '柏林': 'DE',
                  '阿姆斯特丹': 'NL', '布宜诺斯艾利斯': 'AR'}
ONS_LAYER = 'https://services1.arcgis.com/ESMARspQHYMw9BZ9/arcgis/rest/services/Local_Authority_Districts_DEC_2025_Boundaries_UK_BGC/FeatureServer/0'
DC_LAYER = 'https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_APPS/PropertyQuest/MapServer/35'
PUBLIC_REGION_KINDS = {'nii':'市辖区（区）', 'ons':'市辖区及 City of London', 'paris':'市辖区（Arrondissements）',
                       'vienna':'市辖区（Bezirke）', 'berlin':'市辖区（Bezirke）', 'madrid':'市辖区（Distritos）',
                       'roma':'市辖区（Municipi）', 'nyc':'市辖区（Boroughs）', 'amsterdam':'市辖区及城市地区',
                       'buenosaires':'市辖区（Comunas）', 'dcgis':'市议会选区（Ward，非区县）'}

# Pin municipality datasets and their original publishers. National ADM2
# files often stop at the municipality itself and contain no internal wards.
MUNICIPAL_SOURCES = {
    ('GB', 'Manchester'): {
        'aliases': ['曼彻斯特', 'City of Manchester'],
        'count': 32, 'kind': '市议会选区（Ward，非行政区县）', 'year': '2026',
        'publisher': 'Office for National Statistics · OS / ONS',
        'source_url': 'https://services1.arcgis.com/ESMARspQHYMw9BZ9/arcgis/rest/services/WD_MAY_2026_UK_BGC/FeatureServer/0',
        'scope_note': '仅显示 Manchester 市内 32 个市议会选区；周边大曼彻斯特行政区不属于该市内部。',
        'sources': [{'layer': 'https://services1.arcgis.com/ESMARspQHYMw9BZ9/arcgis/rest/services/WD_MAY_2026_UK_BGC/FeatureServer/0',
                     'url': 'https://services1.arcgis.com/ESMARspQHYMw9BZ9/arcgis/rest/services/WD_MAY_2026_UK_BGC/FeatureServer/0/query?'
                            + urllib.parse.urlencode({'f': 'geojson', 'where': "LAD26CD='E08000003'",
                                                      'outFields': 'WD26CD,WD26NM,LAD26CD', 'outSR': 4326,
                                                      'returnGeometry': 'true', 'geometryPrecision': 6,
                                                      'maxAllowableOffset': .00015, 'resultRecordCount': 100}),
                     'name': 'WD26NM', 'id': 'WD26CD', 'filter': {'LAD26CD': 'E08000003'}}],
    },
    ('DE', 'Cologne'): {
        'aliases': ['Köln', 'Koeln', '科隆'],
        'count': 9, 'kind': '市辖区（Stadtbezirke）',
        'publisher': 'Stadt Köln · Offene Daten Köln',
        'source_url': 'https://www.offenedaten-koeln.de/dataset/stadtbezirke-k%C3%B6ln',
        'scope_note': '仅显示科隆市内 9 个 Stadtbezirke；周边 Kreis 不属于市内区划。',
        'sources': [{'layer': 'https://services.arcgis.com/ObdAEOfl1Z5LP2D0/arcgis/rest/services/K%C3%B6ln/FeatureServer/6',
                     'name': 'NAME', 'id': 'NAME', 'mirror': True}],
    },
    ('DE', '法兰克福'): {
        'aliases': ['Frankfurt', 'Frankfurt am Main'],
        'count': 16, 'kind': '市内行政区（Ortsbezirke）',
        'publisher': 'Stadt Frankfurt am Main · Bürgeramt, Statistik und Wahlen',
        'source_url': 'https://geodatenkatalog.frankfurt.de/geonetwork/srv/ger/catalog.search#/metadata/e6b55634-0e2e-4257-87fa-6bf617bee383',
        'scope_note': '使用法兰克福市官方 WFS 的 16 个 Ortsbezirke 边界及名称；不将周边县市当作市内区划。',
        'sources': [{'url': 'https://geowebdienste.frankfurt.de/WFS_Stadtgebietsgliederung?'
                     + urllib.parse.urlencode({'service': 'WFS', 'version': '2.0.0',
                                               'request': 'GetFeature',
                                               'typeNames': 'Stadtgebietsgliederung:Ortsbezirke',
                                               'srsName': 'EPSG:4326',
                                               'outputFormat': 'GEOJSON', 'count': 20}),
                     'name': 'OBZ_NAME', 'id': 'OBZ_ID'}],
    },
    ('LT', 'Vilnius'): {
        'aliases':['Vilna','维尔纽斯','維爾紐斯','Vilniaus miestas'],
        'count':21,'kind':'市内行政区（Seniūnijos）',
        'publisher':'Vilniaus miesto savivaldybė · ID Vilnius · Open Data',
        'source_url':'https://zemelapiai.vplanas.lt/arcgis/rest/services/Open_Data/Vilniaus_miesto_ribos/MapServer/1',
        'scope_note':'市政府公开的 21 个 Seniūnijos 行政区；源未注明法定区划年份。',
        'expected_regions':{name:name for name in (
            'Verkiai','Žirmūnai','Šnipiškės','Fabijoniškės','Šeškinė','Žvėrynas','Pašilaičiai',
            'Justiniškės','Viršuliškės','Karoliniškės','Lazdynai','Pilaitė','Antakalnis',
            'Naujoji Vilnia','Rasos','Senamiestis','Naujamiestis','Vilkpėdė','Naujininkai','Paneriai','Grigiškės')},
        'sources':[
            {'layer':'https://zemelapiai.vplanas.lt/arcgis/rest/services/Open_Data/Vilniaus_miesto_ribos/MapServer/1',
             'name':'SENIUNIJA','id':'SENIUNIJA'},
            {'layer':'https://services1.arcgis.com/vVI5TNykiYD9EhM5/ArcGIS/rest/services/Vilniaus_seni%C5%ABnijos/FeatureServer/0',
             'name':'SENIUNIJA','id':'SENIUNIJA','mirror':True},
        ],
    },
    ('US', '洛杉矶'): {
        'aliases':['Los Angeles', 'City of Los Angeles'], 'count':15, 'kind':'市议会选区（非区县）', 'year':'2021',
        'publisher':'City of Los Angeles · Los Angeles Housing · Open Data',
        'source_url':'https://data.lacity.org/Housing-and-Real-Estate/LA-Council-Districts-Dec-2021/pxeu-7j74',
        'scope_note':'2021 年重划后的市议会选区；非行政区县，仅覆盖洛杉矶市，不代表整个洛杉矶县。',
        'expected_regions':{str(n):f'Council District {n}' for n in range(1,16)},
        'sources':[{'url':'https://data.lacity.org/resource/pxeu-7j74.geojson?$limit=500',
                    'id':'name', 'name':'name', 'name_prefix':'Council District '}],
    },
    ('US', '旧金山'): {
        'aliases':['San Francisco', 'City and County of San Francisco'], 'count':11,
        'kind':'市监事会选区（非区县）', 'year':'2022',
        'publisher':'City and County of San Francisco · Department of Elections · DataSF',
        'source_url':'https://data.sf.gov/Geographic-Locations-and-Boundaries/Supervisor-Districts-2022-/f2zs-jevy',
        'scope_note':'2022 年划定的 11 个选区，已去除周边水域；非行政区县。',
        'expected_regions':{str(n):f'SUPERVISORIAL DISTRICT {n}' for n in range(1,12)},
        'sources':[{'url':'https://data.sf.gov/resource/f2zs-jevy.geojson?$limit=500',
                    'id':'sup_dist', 'name':'sup_dist_name'}],
    },
    ('US', '芝加哥'): {
        'aliases':['Chicago', 'City of Chicago'], 'count':50, 'kind':'市议会选区（Ward，非区县）', 'year':'2023',
        'publisher':'City of Chicago · Open Data',
        'source_url':'https://data.cityofchicago.org/Facilities-Geographic-Boundaries/Boundaries-Wards-2023-/p293-wvbd',
        'scope_note':'2023 年起的市议会选区版本，非行政区县；源用于地图展示。',
        'expected_regions':{str(n):f'Ward {n}' for n in range(1,51)},
        'sources':[{'url':'https://data.cityofchicago.org/resource/p293-wvbd.geojson?$limit=500',
                    'id':'ward_id', 'name':'ward', 'name_prefix':'Ward '}],
    },
    ('IT', '米兰'): {
        'aliases': ['Milan', 'Milano'], 'count': 9, 'kind': '市辖区（Municipi）', 'year':'2023',
        'publisher': 'Comune di Milano · Direzione Servizi Civici e Municipi · CC BY 4.0',
        'source_url': 'https://gisportal.comune.milano.it/portal/home/item.html?id=476050069fbb473b9c0951ca4dfe4de2',
        'license_url': 'https://creativecommons.org/licenses/by/4.0/',
        'expected_regions': {str(n):f'Municipio {n}' for n in range(1,10)},
        'sources': [{'layer':'https://gisportal.comune.milano.it/federated/rest/services/Divisione_territoriale/Municipi/MapServer/0',
                     'name':'municipio', 'id':'municipio', 'name_prefix':'Municipio '}],
    },
    ('ES', '巴塞罗那'): {
        'aliases': ['Barcelona'], 'count': 10, 'kind': '市辖区（Districtes）',
        'publisher': 'Àrea Metropolitana de Barcelona · Cartografia · Ajuntament de Barcelona',
        'source_url': 'https://opendata-ajuntament.barcelona.cat/data/dataset/20170706-districtes-barris',
        'scope_note': '按官方区代码合并同一区域的分离部分，共 10 个市辖区；边界服务未注明区划年份。',
        'expected_regions': {'01':'Ciutat Vella', '02':'Eixample', '03':'Sants-Montjuïc', '04':'Les Corts',
                             '05':'Sarrià-Sant Gervasi', '06':'Gràcia', '07':'Horta-Guinardó', '08':'Nou Barris',
                             '09':'Sant Andreu', '10':'Sant Martí'},
        'sources': [{'layer':'https://ide.amb.cat/geoserveispi/rest/services/limits_administratius/MapServer/6',
                     'name':'NOM', 'id':'DISTRICTE'}],
    },
    ('CA', '蒙特利尔'): {
        'aliases': ['Montreal', 'Montréal', 'City of Montreal'], 'count': 19, 'kind': '市辖区（Arrondissements）',
        'publisher': 'Ville de Montréal · Service des infrastructures du réseau routier · CC BY 4.0',
        'source_url': 'https://donnees.montreal.ca/dataset/limites-administratives-agglomeration',
        'scope_note': '仅显示蒙特利尔的 19 个市辖区，邻近独立城市不作为该市内部区划。',
        'sources': [{'url':'https://donnees.montreal.ca/dataset/9797a946-9da8-41ec-8815-f6b276dec7e9/resource/e18bfd07-edc8-4ce8-8a5a-3b617662a794/download/limites-administratives-agglomeration.geojson',
                     'name':'NOM','id':'CODEMAMH','filter':{'TYPE':'Arrondissement'}}],
    },
    ('CA', '温哥华'): {
        'aliases': ['Vancouver', 'City of Vancouver'], 'count': 22, 'kind': '社区规划区域（非行政区）',
        'publisher': 'City of Vancouver · Local Area Boundary · Open Government Licence - Vancouver',
        'source_url': 'https://opendata.vancouver.ca/explore/dataset/local-area-boundary/',
        'scope_note': '市政府公布的 22 个社区规划区域，保留官方名称；非行政区县。',
        'sources': [{'url':'https://opendata.vancouver.ca/api/explore/v2.1/catalog/datasets/local-area-boundary/exports/geojson',
                     'name':'name','id':'name'}],
    },
    ('DE', '汉堡'): {
        'aliases': ['Hamburg'], 'count': 7, 'kind': '市辖区（Bezirke）',
        'publisher': 'Freie und Hansestadt Hamburg · Landesbetrieb Geoinformation und Vermessung (LGV)',
        'source_url': 'https://suche.transparenz.hamburg.de/dataset/alkis-verwaltungsgrenzen-hamburg27',
        'license_url': 'https://www.govdata.de/dl-de/by-2-0',
        'sources': [{'url': 'https://geodienste.hamburg.de/HH_WFS_Verwaltungsgrenzen?'+urllib.parse.urlencode({
            'service':'WFS','version':'2.0.0','request':'GetFeature','typeNames':'app:bezirke',
            'srsName':'EPSG:4326','outputFormat':'application/geo+json','count':20}),
            'name':'bezirk_name','id':'bezirk'}],
    },
    ('CA', '渥太华'): {
        'aliases': ['Ottawa', 'City of Ottawa'], 'count': 24, 'kind': '市议会选区（Ward，非区县）',
        'publisher': 'City of Ottawa · Open Data', 'year':'2022',
        'source_url': 'https://www.arcgis.com/home/item.html?id=8fc5ccafeb614db28c9367349fac0fab',
        'scope_note': '2022—2026 届市议会选区，保留官方名称；当地选区不称作行政区县。',
        'sources': [{'layer':'https://maps.ottawa.ca/arcgis/rest/services/Planning/MapServer/105','name':'NAME','id':'WARD'}],
    },
    ('CA', '多伦多'): {
        'aliases': ['Toronto', 'City of Toronto'], 'count': 25, 'kind': '市议会选区（Ward，非区县）',
        'publisher': 'City of Toronto · City Wards · Open Data',
        'source_url': 'https://open.toronto.ca/dataset/city-wards/',
        'scope_note': '市政府现行 25 选区数据；保留官方名称，选区不冒充行政区县。',
        'sources': [{'url':'https://ckan0.cf.opendata.inter.prod-toronto.ca/dataset/5e7a8234-f805-43ac-820f-03d7c360b588/resource/737b29e0-8329-4260-b6af-21555ab24f28/download/city-wards-data-4326.geojson',
                     'name':'AREA_NAME','id':'AREA_SHORT_CODE'}],
    },
    ('RO', '布加勒斯特'): {
        'aliases': ['Bucharest', 'București', 'Bucuresti', 'Bucarest'],
        'count': 6, 'kind': '市辖区（Sectoare）',
        'publisher': 'ArcGIS 公开区划镜像 · masterandMediu24',
        'source_url': 'https://www.arcgis.com/home/item.html?id=c3930381d37949309951778669103121',
        'source_version': '2021-12-23',
        'scope_note': '公开镜像中的六个市辖区；数据版本日期为 2021-12-23，源未注明区划年份。',
        'expected_regions': {'179141': 'București Sectorul 1', '179150': 'București Sectorul 2',
                             '179169': 'București Sectorul 3', '179178': 'București Sectorul 4',
                             '179187': 'București Sectorul 5', '179196': 'București Sectorul 6'},
        'sources': [{'layer': 'https://services.arcgis.com/9nrie6KNVyjacEqa/ArcGIS/rest/services/Parcuri_Bucuresti_WFL1/FeatureServer/15',
                     'name': 'name', 'id': 'natcode'}],
    },
    ('BE', '安特卫普'): {
        'aliases': ['Antwerp', 'Antwerpen', 'Anvers'], 'count': 10, 'kind': '市辖区（Districten）',
        'publisher': 'Stad Antwerpen · bron stad Antwerpen',
        'source_url': 'https://www.arcgis.com/home/item.html?id=8a36fae23d574f9ba0c26ba16747da0e',
        'license_url': 'https://www.antwerpen.be/info/gratis-open-data-licentie',
        'scope_note': '市政府市辖区范围，包含 2025 年并入的 Borsbeek 区。',
        'expected_regions': {'2': 'BERENDRECHT ZANDVLIET LILLO', '3': 'ANTWERPEN', '4': 'EKEREN',
                             '5': 'MERKSEM', '6': 'DEURNE', '7': 'BORGERHOUT', '8': 'BERCHEM',
                             '9': 'HOBOKEN', '10': 'WILRIJK', '11': 'BORSBEEK'},
        'sources': [
            {'layer': 'https://geodata.antwerpen.be/arcgis/rest/services/P_Publiek/P_basemap/MapServer/7',
             'name': 'districtnaam', 'id': 'districtcode'},
            {'layer': 'https://geodata.antwerpen.be/arcgissql/rest/services/P_AntwerpenMorgen/AntwerpenMorgen/MapServer/3',
             'name': 'districtnaam', 'id': 'districtcode'},
        ],
    },
    ('BR', '圣保罗'): {
        'aliases': ['São Paulo', 'Sao Paulo'], 'count': 96, 'kind': '行政区（Distritos）',
        'publisher': 'Prefeitura de São Paulo · GeoSampa',
        'source_url': 'https://metadados.geosampa.prefeitura.sp.gov.br/geonetwork/srv/api/records/51f75eab-6d90-451e-9f80-c21c1ac72630',
        'sources': [
            {'url': 'http://wfs.geosampa.prefeitura.sp.gov.br/geoserver/geoportal/wfs?'+urllib.parse.urlencode({
                'service':'WFS','version':'1.0.0','request':'GetFeature','typeName':'geoportal:distrito_municipal',
                'srsName':'EPSG:4326','outputFormat':'application/json'}), 'name':'nm_distrit', 'id':'cd_distrit'},
            {'layer':'https://services8.arcgis.com/wilklVA8Xr0aJyrO/arcgis/rest/services/Geoportal_Distrito_Municipal/FeatureServer/0',
             'name':'nm_distrit','id':'cd_distrit','mirror':True},
        ],
    },
    ('BR', '里约热内卢'): {
        'aliases': ['Rio de Janeiro'], 'count': 33, 'kind': '行政区域（Regiões Administrativas）',
        'publisher':'Prefeitura do Rio de Janeiro · Instituto Pereira Passos',
        'source_url':'https://www.arcgis.com/home/item.html?id=c457e8eef54f44e2acf18c148cf1731c',
        'sources':[
            {'layer':'https://pgeo3.rio.rj.gov.br/arcgis/rest/services/Cartografia/Limites_administrativos/MapServer/3',
             'name':'nomera','id':'codra'},
            {'layer':'https://services1.arcgis.com/OlP4dGNtIcnD3RYf/arcgis/rest/services/IPSRIO2020_RA/FeatureServer/0',
             'name':'nomera','id':'codra','mirror':True,'year':'2020'},
        ],
    },
    ('DE', '慕尼黑'): {
        'aliases':['Munich','München','Munchen'], 'count':25, 'kind':'市辖区（Stadtbezirke）',
        'publisher':'Landeshauptstadt München · GeodatenService',
        'source_url':'https://geoportal.muenchen.de/portal/opendata/',
        'sources':[{'layer':'https://services2.arcgis.com/jUpNdisbWqRpMo35/arcgis/rest/services/bezirke_muenchen/FeatureServer/0',
                    'name':'name','id':'sb_nummer','mirror':True}],
    },
    ('CH', '苏黎世'): {
        'aliases':['Zurich','Zürich'], 'count':12, 'kind':'市辖区（Stadtkreise）',
        'publisher':'Stadt Zürich · GIS-Zentrum · CC0',
        'source_url':'https://data.stadt-zuerich.ch/dataset/geo_stadtkreise',
        'sources':[{'url':'https://www.ogd.stadt-zuerich.ch/wfs/geoportal/Stadtkreise?'+urllib.parse.urlencode({
            'SERVICE':'WFS','VERSION':'1.0.0','REQUEST':'GetFeature','TYPENAME':'adm_stadtkreise_a',
            'SRSNAME':'EPSG:4326','OUTPUTFORMAT':'application/json'}), 'name':'bezeichnung','id':'objid'}],
    },
    ('NO', '奥斯陆'): {
        'aliases':['Oslo'], 'count':17, 'kind':'市辖区及中心、郊野地区', 'year':'2017',
        'publisher':'Oslo kommune · Plan- og bygningsetaten',
        'source_url':'https://www.arcgis.com/home/item.html?id=28097e918f914851ad3c4acda96ea243',
        'message':'已取得 15 个市辖区及 Sentrum、Marka 两个地区的真实边界与名称（2017 年范围）。',
        'sources':[{'layer':'https://services-eu1.arcgis.com/Hky23fkHucfDZYMu/arcgis/rest/services/Oslo_bydeler/FeatureServer/0',
                    'name':'BYDELSNAVN','id':'BYDELNR'}],
    },
    ('DK', '哥本哈根'): {
        'aliases':['Copenhagen','København','Kobenhavn'], 'count':10, 'kind':'市辖区（Bydele）',
        'publisher':'Københavns Kommune · Bydata',
        'source_url':'https://www.kk.dk/om-kommunen/fakta-og-statistik/kort-og-data',
        'sources':[{'url':'https://wfs-kbhkort.kk.dk/k101/ows?'+urllib.parse.urlencode({
            'service':'WFS','version':'1.0.0','request':'GetFeature','typeName':'k101:bydel',
            'srsName':'EPSG:4326','outputFormat':'application/json'}), 'name':'navn','id':'bydel_nr'}],
    },
    ('BO', 'La Paz'): {
        'aliases':['Nuestra Señora de La Paz','Nuestra Señora de La Paz Municipality','拉巴斯'],
        'count':7, 'kind':'城市宏区（Macrodistritos urbanos）',
        'publisher':'Gobierno Autónomo Municipal de La Paz · Sistema de Información Municipal SIT v3 / Hogaria · OpenStreetMap · ODbL',
        'source_url':'https://hogaria.com/geo/municipio/la-paz',
        'scope_note':'仅包含官方列出的 7 个城市宏区；农村宏区 Hampaturi、Zongo 不纳入城市视图。来源几何经核验后仅保留面边界。',
        'expected_regions':{
            'CENTRO':'Centro','COTAHUMA':'Cotahuma','MAX PAREDES':'Max Paredes',
            'PERIFERICA':'Periférica','SAN ANTONIO':'San Antonio','SUR':'Sur','MALLASA':'Mallasa',
        },
        'sources':[{'url':'https://hogaria.com/geo/datos/distritos.geojson',
                    'id':'codigo_distrito','name':'nombre','filter':{'municipio_ine':'020101'},
                    'exclude_ids':['HAMPATURI']}],
    },
    ('BO', 'Sucre'): {
        'aliases':['苏克雷','Ciudad de Sucre'],
        'count':5, 'kind':'城市区（Distritos urbanos）',
        'publisher':'Gobernación de Chuquisaca / Hogaria · ODbL',
        'source_url':'https://hogaria.com/geo/municipio/sucre',
        'scope_note':'显示苏克雷城区的第 1 至第 5 区；市政府另设第 6 至第 8 区，当前边界数据未覆盖。',
        'expected_regions':{str(number):f'Distrito {number}' for number in range(1,6)},
        'sources':[{'url':'https://hogaria.com/geo/datos/distritos.geojson',
                    'id':'codigo_distrito','name':'nombre','filter':{'municipio_ine':'010101'}}],
    },
}


def matching_city(code, city, aliases=()):
    keys = {str(value).strip().casefold() for value in (city, *aliases)}
    for name, country in CITY_COUNTRIES.items():
        if code == country and keys.intersection(value.casefold() for value in (name, *CITY_ALIASES[name])):
            return name
    return None


def cached_json(fetch, directory, url):
    path = Path(directory) / ('district-source-' + hashlib.sha256(url.encode()).hexdigest()[:24] + '.json')
    cached = None
    if path.exists():
        try: cached = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, ValueError): pass
    if cached and time.time() - path.stat().st_mtime < 30 * 86400:
        return cached
    try:
        try:
            payload, _ = fetch(url, timeout=25, max_bytes=12_000_000)
        except urllib.error.URLError as error:
            # Berlin's WFS chain may be trusted by Windows but absent from
            # Python's certificate store. Schannel still validates the chain;
            # never disable TLS verification or change the system trust store.
            native=Path(os.environ.get('SystemRoot','C:/Windows'))/'System32'/'curl.exe'
            if (os.name!='nt' or urllib.parse.urlparse(url).hostname!='gdi.berlin.de'
                    or not isinstance(error.reason,ssl.SSLCertVerificationError) or not native.is_file()):raise
            try:
                response=subprocess.run([str(native),'--fail','--silent','--show-error','--location',
                                         '--proto','=https','--proto-redir','=https','--max-time','25',
                                         '--max-filesize','12000000','--',url],capture_output=True,timeout=30,
                                        creationflags=subprocess.CREATE_NO_WINDOW)
            except (OSError,subprocess.TimeoutExpired) as native_error:
                raise ValueError('柏林区划服务下载超时或不可用') from native_error
            if response.returncode or len(response.stdout)>12_000_000:
                raise ValueError('柏林区划服务证书验证或下载失败')
            payload=response.stdout
        result = json.loads(payload)
        if result.get('error') or result.get('type') not in ('FeatureCollection', 'Topology'):
            raise ValueError('区划数据源未返回有效的地图边界')
        if result.get('exceededTransferLimit'):
            raise ValueError('区划数据源返回不完整，等待重新获取')
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix('.tmp-'+str(time.time_ns()))
        try:
            temporary.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
            temporary.replace(path)
        finally:
            try: temporary.unlink(missing_ok=True)
            except OSError: pass
        return result
    except (OSError, ValueError):
        if cached: return cached
        raise


def topology_features(data):
    """Decode quantized/delta arcs, including reversed references and holes."""
    transform = data.get('transform')
    arcs = []
    for raw in data['arcs']:
        x = y = 0
        points = []
        for a, b, *_ in raw:
            if transform:
                x += a; y += b
                points.append([x * transform['scale'][0] + transform['translate'][0],
                               y * transform['scale'][1] + transform['translate'][1]])
            else:
                points.append([a, b])
        arcs.append(points)
    def ring(indices):
        points = []
        for index in indices:
            arc = arcs[index] if index >= 0 else list(reversed(arcs[~index]))
            if points and points[-1] != arc[0]: raise ValueError('区划拓扑边界未连接')
            points.extend(arc[1:] if points else arc)
        return points
    for obj in data['objects'].values():
        for geometry in obj.get('geometries', [obj]):
            kind = geometry.get('type')
            if kind not in ('Polygon', 'MultiPolygon'): continue
            polygons = [geometry['arcs']] if kind == 'Polygon' else geometry['arcs']
            coordinates = []
            for polygon in polygons:
                rings = [ring(indices) for indices in polygon]
                # Quantized TopoJSON may collapse a tiny island/hole to a line.
                # It has no area to draw; keep the district's valid polygons.
                if not rings or len({tuple(p) for p in rings[0]}) < 3: continue
                coordinates.append([r for r in rings if len({tuple(p) for p in r}) >= 3])
            if not coordinates: continue
            yield {'type': 'Feature', 'id': geometry.get('id'), 'properties': geometry.get('properties') or {},
                   'geometry': {'type': kind, 'coordinates': coordinates[0] if kind == 'Polygon' else coordinates}}


def normalized_feature(feature, name, identity, simplify):
    geom = feature.get('geometry') or {}
    kind = geom.get('type')
    if kind not in ('Polygon', 'MultiPolygon'): raise ValueError('区划数据含无效的面边界')
    polygons = [geom['coordinates']] if kind == 'Polygon' else geom['coordinates']
    result = []
    for polygon in polygons:
        rings = []
        for ring in polygon:
            if len(ring) < 4 or ring[0][:2] != ring[-1][:2]: raise ValueError('区划边界环未闭合')
            if any(len(point) < 2 or not all(isinstance(v, (int, float)) and math.isfinite(v) for v in point[:2])
                   or abs(point[0]) > 180 or abs(point[1]) > 90 for point in ring):
                raise ValueError('区划数据未使用有效的 WGS84 经纬度')
            rings.append(simplify([point[:2] for point in ring]))
        if not rings: raise ValueError('区划边界缺失')
        result.append(rings)
    if not result or not name: raise ValueError('区划数据缺少区域名称或边界')
    return {'type': 'Feature', 'id': identity, 'properties': {'name': name, 'local_name': name, 'outline': False},
            'geometry': {'type': kind, 'coordinates': result[0] if kind == 'Polygon' else result}}


def arcgis_query(layer, where, fields):
    return layer + '/query?' + urllib.parse.urlencode({
        'f': 'geojson', 'where': where, 'outFields': fields, 'outSR': 4326,
        'returnGeometry': 'true', 'geometryPrecision': 6, 'maxAllowableOffset': .00015,
        'resultRecordCount': 500,
    })


def municipal_city_outline(fetch, directory, code, city, aliases, bounds, simplify, feature_bounds):
    keys={str(value).strip().casefold() for value in (city,*aliases)}
    match=next(((name,config) for (country,name),config in MUNICIPAL_SOURCES.items()
                if code==country and keys.intersection(value.casefold() for value in (name,*config['aliases']))),None)
    if not match:return None
    name,config=match
    deadline=time.monotonic()+35
    sources=[{**source,'url':source.get('url') or arcgis_query(source['layer'],'1=1','*')} for source in config['sources']]
    def fresh(source):
        path=Path(directory)/('district-source-'+hashlib.sha256(source['url'].encode()).hexdigest()[:24]+'.json')
        return path.exists() and time.time()-path.stat().st_mtime<30*86400
    sources.sort(key=lambda source:not fresh(source))
    errors=[]
    def bounded_fetch(url,**kwargs):
        remaining=deadline-time.monotonic()
        if remaining<1:raise ValueError('城市区划获取达到时间上限')
        kwargs['timeout']=min(kwargs.get('timeout',25),12,remaining)
        return fetch(url,**kwargs)
    for source in sources:
        try:
            raw=cached_json(bounded_fetch,directory,source['url'])
            grouped={}
            for feature in raw.get('features',[]):
                props=feature.get('properties') or {}
                if any(props.get(field)!=value for field,value in source.get('filter',{}).items()):
                    continue
                identity_value=props.get(source['id'])
                identity=str(identity_value).strip() if identity_value is not None else ''
                if identity in source.get('exclude_ids',[]):
                    continue
                label=' '.join(str(props.get(source['name']) or '').split())
                if source['id']==source['name']:identity=' '.join(identity.split())
                if label:label=source.get('name_prefix','')+label
                if not identity or not label:raise ValueError('城市区划缺少标识或名称')
                geometry=feature.get('geometry') or {}
                if geometry.get('type')=='GeometryCollection':
                    polygonal=[item for item in geometry.get('geometries',[]) if item.get('type') in ('Polygon','MultiPolygon')]
                    if not polygonal:raise ValueError('城市区划缺少面边界')
                    polygons=[]
                    for item in polygonal:
                        polygons.extend([item['coordinates']] if item['type']=='Polygon' else item['coordinates'])
                    geometry={'type':'MultiPolygon','coordinates':polygons}
                    feature={**feature,'geometry':geometry}
                if geometry.get('type') not in ('Polygon','MultiPolygon'):raise ValueError('城市区划不是面边界')
                polygons=[geometry['coordinates']] if geometry['type']=='Polygon' else geometry['coordinates']
                if identity in grouped and grouped[identity]['properties']['name']!=label:
                    raise ValueError('城市区划标识与名称不一致')
                item=grouped.setdefault(identity,{'type':'Feature','properties':{'name':label},
                    'geometry':{'type':'MultiPolygon','coordinates':[]}})
                # Islands or disconnected parts of a district share one ID.
                item['geometry']['coordinates'].extend(polygons)
            if len(grouped)!=config['count']:raise ValueError('城市区划源返回的内部区域不完整')
            expected=config.get('expected_regions')
            if expected and (set(grouped)!=set(expected) or any(
                    grouped[identity]['properties']['name'].casefold()!=label.casefold()
                    for identity,label in expected.items())):
                raise ValueError('城市区划源返回的区域代码或名称与官方市辖区不一致')
            features=[normalized_feature(feature,feature['properties']['name'],f'municipal-{code.lower()}-{name}-{identity}',simplify)
                      for identity,feature in grouped.items()]
            boxes=[feature_bounds(feature) for feature in features]
            extent=[min(box[0] for box in boxes),min(box[1] for box in boxes),max(box[2] for box in boxes),max(box[3] for box in boxes)]
            if bounds and not(extent[0]<=bounds[2] and extent[2]>=bounds[0] and extent[1]<=bounds[3] and extent[3]>=bounds[1]):
                raise ValueError('城市区划与所选地区不相交')
            credit={'attribution':config['publisher']+(' · ArcGIS 公共镜像' if source.get('mirror') else ''),
                    'source_url':config['source_url']}
            year=source.get('year') or config.get('year')
            message=config.get('message') or f'已取得 {len(features)} 个{config["kind"]}的真实边界及名称。'
            if year and not config.get('message'):message+=f'（{year} 年范围）'
            return {'status':'ready','name':city,'country_code':code,'scope':'districts','source':'municipal',
                    'schema':6,'stage':'districts','district_count':len(features),'partial':False,
                    'region_kind':config['kind'],'boundary_kind':config['kind'],'coordinate_system':'WGS84',
                    'data_year':year, 'source_version':config.get('source_version'),
                    'scope_note':config.get('scope_note'), 'license_url':config.get('license_url'),
                    'geometry_source_url':source['url'],'fetched_at':time.time(),'sources':[credit],**credit,
                    'geojson':{'type':'FeatureCollection','coordinate_system':'WGS84','features':features},
                    'message':message}
        except (OSError,ValueError,KeyError,TypeError) as error:errors.append(str(error)[:150])
    raise ValueError('城市区划源暂不可用：'+'；'.join(errors))


def australian_outline(fetch, directory, city, name, bounds, simplify, feature_bounds, select_children):
    root = 'https://geo.abs.gov.au/arcgis/rest/services/'
    gccsa = cached_json(fetch, directory, arcgis_query(root + 'ASGS2026/GCCSA/MapServer/0',
                        "GCCSA_NAME_2026='" + AU_CITIES[name] + "'", 'GCCSA_CODE_2026,GCCSA_NAME_2026'))
    if len(gccsa['features']) != 1: raise ValueError('官方都市区目录未匹配所选城市')
    outer = normalized_feature(gccsa['features'][0], city, 'abs-gccsa-' + gccsa['features'][0]['properties']['GCCSA_CODE_2026'], simplify)
    outer['properties']['outline'] = True
    extent = feature_bounds(outer)
    if bounds and not (extent[0] <= bounds[2] and extent[2] >= bounds[0] and extent[1] <= bounds[3] and extent[3] >= bounds[1]):
        raise ValueError('官方都市区与所选同名城市不相交')
    params = urllib.parse.urlencode({'f': 'geojson', 'where': '1=1', 'geometry': ','.join(map(str, extent)),
            'geometryType': 'esriGeometryEnvelope', 'inSR': 4326, 'outSR': 4326,
            'spatialRel': 'esriSpatialRelIntersects', 'outFields': 'LGA_CODE_2025,LGA_NAME_2025',
            'returnGeometry': 'true', 'geometryPrecision': 6, 'maxAllowableOffset': .00015, 'resultRecordCount': 500})
    raw = cached_json(fetch, directory, root + 'ASGS2025/LGA/MapServer/0/query?' + params)
    features = select_children([normalized_feature(f, f['properties']['LGA_NAME_2025'],
                'abs-lga-' + f['properties']['LGA_CODE_2025'], simplify) for f in raw['features']], outer)
    kind = '地方政府辖区'
    year = '2025'
    if len(features) < 2:
        # ACT is unincorporated, so it has no set of municipal councils. Keep
        # real subdivisions, with their statistical status explicit in the UI.
        raw = cached_json(fetch, directory, arcgis_query(root + 'ASGS2026/SA3/MapServer/0',
                "GCCSA_NAME_2026='" + AU_CITIES[name] + "'", 'SA3_CODE_2026,SA3_NAME_2026'))
        features = [normalized_feature(f, f['properties']['SA3_NAME_2026'],
                    'abs-sa3-' + f['properties']['SA3_CODE_2026'], simplify) for f in raw['features'] if f.get('geometry')]
        kind, year = '统计区域（SA3，非行政区）', '2026'
    if len(features) < 2: raise ValueError('所选都市区暂未返回内部区域')
    credit = {'attribution': f'Australian Bureau of Statistics · GCCSA 2026 / {kind} {year} · CC BY 4.0',
              'source_url': 'https://www.abs.gov.au/statistics/standards/australian-statistical-geography-standard-asgs/edition-4-july-2026-june-2031/access-and-downloads/geospatial-web-services'}
    return {'status': 'ready', 'name': city, 'country_code': 'AU', 'scope': 'districts', 'source': 'abs',
            'schema': 5, 'stage': 'districts', 'district_count': len(features), 'partial': False,
            'region_kind': kind, 'extent_kind': '官方都市区（GCCSA）', 'fetched_at': time.time(),
            'coordinate_system': 'WGS84', 'sources': [credit], **credit,
            'geojson': {'type': 'FeatureCollection', 'coordinate_system': 'WGS84', 'features': [outer, *features]},
            'message': f'已加载官方都市区与 {len(features)} 个{kind}的边界及名称。'}


def public_city_outline(fetch, directory, code, city, aliases, bounds, simplify, feature_bounds, select_children):
    municipal=municipal_city_outline(fetch,directory,code,city,aliases,bounds,simplify,feature_bounds)
    if municipal:return municipal
    name = matching_city(code, city, aliases)
    if not name: return None
    if code == 'AU': return australian_outline(fetch, directory, city, name, bounds, simplify, feature_bounds, select_children)
    if code == 'JP':
        prefecture, municipality = JAPAN_CITIES[name]
        url = f'https://geoshape.ex.nii.ac.jp/city/topojson/20230101/{prefecture}/{prefecture}_city.i.topojson'
        raw = cached_json(fetch, directory, url)
        rows = [f for f in topology_features(raw) if f['properties'].get('N03_003') == municipality
                and str(f['properties'].get('N03_004', '')).endswith('区')]
        features = [normalized_feature(f, f['properties']['N03_004'], 'nii-' + f['properties']['N03_007'], simplify) for f in rows]
        credit = {'attribution': 'NII / CODH · 国土数值信息（2023）· CC BY 4.0',
                  'source_url': f'https://geoshape.ex.nii.ac.jp/city/choropleth/{prefecture}_city.html'}
        provider = 'nii'
    elif name == '伦敦':
        raw = cached_json(fetch, directory, arcgis_query(ONS_LAYER, "LAD25CD LIKE 'E09%'", 'LAD25CD,LAD25NM'))
        features = [normalized_feature(f, f['properties']['LAD25NM'], 'ons-district-' + f['properties']['LAD25CD'], simplify) for f in raw['features']]
        credit = {'attribution': 'Office for National Statistics · OS / ONS（2025）',
                  'source_url': 'https://www.data.gov.uk/dataset/e2f256dc-9313-487b-8190-46b0da8c2798/local-authority-districts-december-2025-boundaries-uk-bgc'}
        provider = 'ons'
    elif name == '巴黎':
        raw = cached_json(fetch, directory, 'https://opendata.paris.fr/api/explore/v2.1/catalog/datasets/arrondissements/exports/geojson')
        features = [normalized_feature(f, f['properties']['l_ar'], 'paris-' + str(f['properties']['c_ar']), simplify) for f in raw['features']]
        credit = {'attribution': 'Ville de Paris · Direction de l’Urbanisme · ODbL',
                  'source_url': 'https://opendata.paris.fr/explore/dataset/arrondissements/'}
        provider = 'paris'
    elif name == '维也纳':
        url='https://data.wien.gv.at/daten/geo?'+urllib.parse.urlencode({
            'service':'WFS','request':'GetFeature','version':'1.1.0','typeName':'ogdwien:BEZIRKSGRENZEOGD',
            'srsName':'EPSG:4326','outputFormat':'json'})
        raw=cached_json(fetch,directory,url)
        features=[normalized_feature(f,f['properties']['NAMEK_NUM'],'vienna-'+str(f['properties']['BEZNR']),simplify) for f in raw['features']]
        credit={'attribution':'Stadt Wien · Bezirksgrenzen · CC BY 4.0',
                'source_url':'https://www.data.gv.at/katalog/dataset/2ee6b8bf-6292-413c-bb8b-bd22dbb2ad4b'}
        provider='vienna'
    elif name == '柏林':
        url='https://gdi.berlin.de/services/wfs/alkis_bezirke?'+urllib.parse.urlencode({
            'service':'WFS','version':'2.0.0','request':'GetFeature','typeNames':'alkis_bezirke:bezirksgrenzen',
            'srsName':'EPSG:4326','outputFormat':'application/json'})
        raw=cached_json(fetch,directory,url)
        features=[normalized_feature(f,f['properties']['namgem'],'berlin-'+f['properties']['name'],simplify) for f in raw['features']]
        credit={'attribution':'Geoportal Berlin · ALKIS Bezirke',
                'source_url':'https://gdi.berlin.de/services/wfs/alkis_bezirke?request=GetCapabilities&service=WFS'}
        provider='berlin'
    elif name == '马德里':
        layer='https://sigma.madrid.es/hosted/rest/services/CARTOGRAFIA/LIMITES_ADMINISTRATIVOS/MapServer/3'
        raw=cached_json(fetch,directory,arcgis_query(layer,'1=1','*'))
        features=[normalized_feature(f,f['properties']['NOMBRE'],'madrid-'+f['properties']['COD_DIS_TX'],simplify) for f in raw['features']]
        credit={'attribution':'Ayuntamiento de Madrid · Distritos municipales · CC BY 4.0',
                'source_url':'https://datos.madrid.es/dataset/300497-0-distritos-municipales-madrid'}
        provider='madrid'
    elif name == '罗马':
        url='https://geoportale.comune.roma.it/geoserver/ows?'+urllib.parse.urlencode({
            'service':'WFS','request':'GetFeature','version':'1.0.0','typeName':'GABSIN:MUNICIPI_TOPONOMASTICA',
            'srsName':'EPSG:4326','outputFormat':'application/json'})
        raw=cached_json(fetch,directory,url)
        features=[normalized_feature(f,'Municipio '+f['properties']['NUMERO_ROMANO'],'rome-'+str(f['properties']['ID_MUNICIPIO']),simplify) for f in raw['features']]
        credit={'attribution':'Roma Capitale · GeoRoma · Municipi',
                'source_url':'https://geoportale.comune.roma.it/servizi/'}
        provider='roma'
    elif name == '纽约':
        raw = cached_json(fetch, directory, 'https://data.cityofnewyork.us/resource/gthc-hcne.geojson')
        features = [normalized_feature(f, f['properties']['boroname'], 'nyc-' + str(f['properties']['borocode']), simplify) for f in raw['features']]
        credit = {'attribution': 'NYC Department of City Planning · Borough Boundaries',
                  'source_url': 'https://data.cityofnewyork.us/City-Government/Borough-Boundaries/gthc-hcne'}
        provider = 'nyc'
    elif name == '阿姆斯特丹':
        raw=cached_json(fetch,directory,'https://api.data.amsterdam.nl/v1/gebieden/v1/stadsdelen?_format=geojson')
        rows=[f for f in raw['features'] if not f['properties'].get('eindGeldigheid')
              and f['properties'].get('ligtInGemeenteId')=='0363']
        features=[normalized_feature(f,f['properties']['naam'],'amsterdam-'+f['properties']['identificatie'],simplify) for f in rows]
        credit={'attribution':'Gemeente Amsterdam · Stadsdelen / stadsgebied · Open Data',
                'source_url':'https://api.data.amsterdam.nl/v1/docs/datasets/gebieden%40v1.html'}
        provider='amsterdam'
    elif name == '布宜诺斯艾利斯':
        raw=cached_json(fetch,directory,'https://cdn.buenosaires.gob.ar/datosabiertos/datasets/innovacion-transformacion-digital/comunas/comunas.geojson')
        features=[normalized_feature(f,'Comuna '+str(f['properties']['comuna']),
                                     'buenosaires-comuna-'+str(f['properties']['comuna']),simplify) for f in raw['features']]
        credit={'attribution':'Gobierno de la Ciudad de Buenos Aires · Comunas · Open Data',
                'source_url':'https://data.buenosaires.gob.ar/dataset/comunas'}
        provider='buenosaires'
    else:
        raw = cached_json(fetch, directory, arcgis_query(DC_LAYER, '1=1', 'WARD,NAME'))
        features = [normalized_feature(f, f['properties']['NAME'], 'dc-ward-' + str(f['properties']['WARD']), simplify) for f in raw['features']]
        credit = {'attribution': 'DC Office of Planning / DC GIS · Wards（2022）', 'source_url': DC_LAYER}
        provider = 'dcgis'
    expected = {'伦敦': 33, '巴黎': 20, '纽约': 5, '华盛顿': 8, '维也纳':23, '马德里':21, '罗马':15, '柏林':12,
                '阿姆斯特丹':9, '布宜诺斯艾利斯':15,
                '大阪': 24, '京都': 11, '横滨': 18, '名古屋': 16, '福冈': 7,
                '札幌': 10, '仙台': 5, '神户': 9, '北九州':7, '熊本':5, '静冈':3}[name]
    if len(features) != expected: raise ValueError('常用城市数据源返回的内部区域不完整')
    boxes = [feature_bounds(f) for f in features]
    extent = [min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes)]
    if bounds and not (extent[0] <= bounds[2] and extent[2] >= bounds[0] and extent[1] <= bounds[3] and extent[3] >= bounds[1]):
        raise ValueError('区划数据与所选同名城市不相交')
    return {'status': 'ready', 'name': city, 'country_code': code, 'scope': 'districts', 'source': provider,
            'schema': 5, 'stage': 'districts', 'district_count': len(features), 'partial': False,
            'region_kind': PUBLIC_REGION_KINDS[provider],
            'data_year': {'nii':'2023', 'ons':'2025', 'dcgis':'2022'}.get(provider),
            'fetched_at': time.time(), 'coordinate_system': 'WGS84', 'sources': [credit], **credit,
            'geojson': {'type': 'FeatureCollection', 'coordinate_system': 'WGS84', 'features': features},
            'message': f'已取得 {len(features)} 个{PUBLIC_REGION_KINDS[provider]}的边界与名称。'}
