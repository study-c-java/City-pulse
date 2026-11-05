"""Additional public feed catalogs and city matching (standard library only)."""
from __future__ import annotations

import concurrent.futures
import json
import math
import re
import threading
import time
import unicodedata
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path
from import_quality import ImportAudit, QualityImportError, finite_coordinates
from estonia_sources import corrected_row as correct_estonian_row


def corrected_catalog_row(row):
    """Correct a confirmed upstream metadata error without changing raw feeds."""
    # The national French transport portal identifies this exact GTFS as
    # Lille's ilévia network. Its catalog bbox crosses the Belgian border and
    # the catalog geocoder incorrectly assigned the feed to Menin, Belgium.
    if (row.get('id') == 'tdg-81995'
            and row.get('location.country_code', '').upper() == 'BE'
            and 'ilévia' in (row.get('name') or '').casefold()
            and 'data.gouv.fr' in (row.get('urls.direct_download') or '')):
        row = {**row, 'location.country_code': 'FR',
               'location.municipality': 'Lille',
               'location.subdivision_name': 'Hauts-de-France'}
    # These ZET feeds were incorrectly listed as Belarus with an enormous bbox.
    # The operator's own GTFS page identifies them as public transport in Zagreb.
    # Limit the correction to these IDs AND the actual operator download host.
    host = urllib.parse.urlsplit(row.get('urls.direct_download') or '').hostname or ''
    # OVapi's gtfs-nl publisher is the Netherlands network; the catalog
    # incorrectly geocoded these four resources to Lower Austria.
    if row.get('id') in ('mdb-1077','mdb-1644','mdb-1645','mdb-1646') and host=='gtfs.ovapi.nl':
        row={**row,'location.country_code':'NL','location.municipality':'',
             'location.subdivision_name':'Netherlands'}
        for key in list(row):
            if key.startswith('location.bounding_box.'):row[key]=''
    if (row.get('id') in ('tld-1071', 'tld-4323-tu')
            and (host == 'zet.hr' or host.endswith('.zet.hr'))
            and row.get('location.country_code', '').upper() == 'BY'):
        row = {**row, 'location.country_code': 'HR', 'location.municipality': 'Zagreb',
               'location.subdivision_name': 'City of Zagreb'}
        for key in list(row):
            if key.startswith('location.bounding_box.'):
                row[key] = ''  # A corrupt extent is not a Zagreb boundary.
    # The catalog geocoder assigned CasaTransport's city network to nearby
    # pachalik/caidat names. The feed publisher explicitly serves Casablanca.
    if (row.get('id') in ('mdb-3462', 'mdb-3463')
            and row.get('location.country_code', '').upper() == 'MA'
            and host in ('raw.githubusercontent.com', 'github.com')
            and '/spaghettdev/casatransport-gtfs/' in (row.get('urls.direct_download') or '').lower()):
        row = {**row, 'location.municipality': 'Casablanca',
               'location.subdivision_name': 'Casablanca-Settat'}
    # The French national transport publisher identifies these exact resources
    # as Colibri / CC Terres Touloises. Their catalog geocoder assigned a huge
    # corrupt extent and a Tindouf location in Algeria.
    direct=urllib.parse.urlsplit(row.get('urls.direct_download') or '')
    if (row.get('id') in ('tdg-80463','tdg-81167')
            and row.get('location.country_code','').upper()=='DZ'
            and direct.hostname in ('transport.data.gouv.fr','proxy.transport.data.gouv.fr')
            and (direct.path=='/resources/80463/download'
                 or direct.path=='/resource/fluo-colibri-terres-touloises-gtfs-rt-trip-update')):
        row={**row,'location.country_code':'FR','location.municipality':'Toul',
             'location.subdivision_name':'Grand Est'}
        for key in list(row):
            if key.startswith('location.bounding_box.'):row[key]=''
    stas_resources={
        'tdg-81023':'/api/1/datasets/r/fc66b270-658c-4678-9794-229a1a8a4938',
        'tdg-84143':'/api/1/datasets/r/a414cd50-a9ea-4891-99ce-88e0fedd4411',
    }
    if (row.get('id') in stas_resources and row.get('location.country_code','').upper()=='DZ'
            and direct.hostname=='www.data.gouv.fr' and direct.path==stas_resources[row['id']]
            and row.get('provider')=='Saint-Etienne Métropole'):
        row={**row,'location.country_code':'FR','location.municipality':'Saint-Étienne',
             'location.subdivision_name':'Auvergne-Rhône-Alpes'}
        for key in list(row):
            if key.startswith('location.bounding_box.'):row[key]=''
    # The Kraków catalog calls the same province "Lesser Poland" in two
    # realtime rows and "Lesser Poland Voivodeship" in its static feeds.
    # Keep the original city-choice ID while combining their source counts.
    if (row.get('location.country_code','').upper()=='PL'
            and row.get('location.municipality','').casefold() in ('krakow','kraków')
            and row.get('location.subdivision_name') in ('Lesser Poland','Lesser Poland Voivodeship')):
        row={**row,'location.subdivision_name':'Lesser Poland'}
        if row.get('id') in ('tld-4287-tu','tld-4287-vp') and direct.hostname=='gtfs.ztp.krakow.pl' and direct.path.lower().endswith('.pb'):
            row['data_type']='gtfs_rt'
        if row.get('id') in ('mdb-1908','tld-5701') and row.get('location.bounding_box.minimum_longitude')=='0.0' and row.get('location.bounding_box.minimum_latitude')=='0.0':
            for key in list(row):
                if key.startswith('location.bounding_box.'):row[key]=''
    return correct_estonian_row(row)

# Country, local/English aliases, and approximate metropolitan search extent.
CITY_PROFILES = {
    "迪拜":("AE",["Dubai","Dubayy","دبي","دُبَيّ"],[54.85,24.75,55.65,25.45]),
    "北京":("CN",["北京市","Beijing","Peking"],[115.7,39.4,117.3,40.7]),
    "上海":("CN",["上海市","Shanghai"],[120.85,30.65,122.15,31.92]),
    "广州":("CN",["广州市","Guangzhou","Canton"],[112.9,22.5,114.1,23.8]),
    "深圳":("CN",["深圳市","Shenzhen"],[113.7,22.4,114.7,22.95]),
    "成都":("CN",["成都市","Chengdu"],[103.5,30.2,104.5,31.1]),
    "重庆":("CN",["重庆市","Chongqing"],[106.1,29.1,106.95,30.0]),
    "杭州":("CN",["杭州市","Hangzhou"],[119.8,29.95,120.75,30.65]),
    "南京":("CN",["南京市","Nanjing","Nanking"],[118.3,31.5,119.2,32.5]),
    "苏州":("CN",["苏州市","Suzhou"],[120.15,30.8,121.3,31.65]),
    "武汉":("CN",["武汉市","Wuhan"],[113.9,30.15,114.8,30.95]),
    "西安":("CN",["西安市","Xi'an","Xian"],[108.5,33.95,109.5,34.75]),
    "郑州":("CN",["郑州市","Zhengzhou"],[113.3,34.3,114.15,35.0]),
    "天津":("CN",["天津市","Tianjin"],[116.8,38.6,118.1,40.1]),
    "青岛":("CN",["青岛市","Qingdao"],[119.7,35.65,120.9,36.65]),
    "香港":("HK",["香港特别行政区","Hong Kong","Hong Kong SAR"],[113.8,22.1,114.5,22.6]),
    "澳门":("MO",["澳門","澳门特别行政区","Macau","Macao"],[113.5,22.1,113.65,22.24]),
    "台北":("TW",["台北市","臺北","Taipei","Taipei City"],[121.2,24.75,121.85,25.3]),
    "东京":("JP",["東京","東京都","とうきょう","Tokyo","Tokyo-to","Tokyo Metropolis"],[139.35,35.5,140.05,35.9]),
    "大阪":("JP",["大阪市","大阪府","Osaka"],[135.2,34.4,135.8,35.0]),
    "京都":("JP",["京都市","Kyoto"],[135.55,34.8,136.05,35.25]),
    "横滨":("JP",["横浜","横浜市","Yokohama"],[139.35,35.2,139.8,35.65]),
    "名古屋":("JP",["名古屋市","Nagoya"],[136.65,35.0,137.2,35.45]),
    "福冈":("JP",["福岡","福岡市","Fukuoka"],[130.2,33.4,130.65,33.8]),
    "札幌":("JP",["札幌市","Sapporo"],[141.0,42.8,141.75,43.4]),
    "仙台":("JP",["仙台市","Sendai"],[140.65,38.0,141.2,38.55]),
    "神户":("JP",["神戸","神戸市","Kobe"],[134.95,34.5,135.5,34.95]),
    "柏林":("DE",["Berlin"],[13.05,52.3,13.8,52.75]),
    "慕尼黑":("DE",["Munich","München","Munchen"],[11.25,47.95,11.9,48.4]),
    "汉堡":("DE",["Hamburg"],[9.6,53.35,10.4,53.85]),
    "法兰克福":("DE",["Frankfurt","Frankfurt am Main"],[8.35,49.95,8.95,50.35]),
    "阿姆斯特丹":("NL",["Amsterdam"],[4.55,52.1,5.2,52.6]),
    "鹿特丹":("NL",["Rotterdam"],[4.1,51.7,4.9,52.1]),
    "马德里":("ES",["Madrid"],[-4.15,40.1,-3.25,40.85]),
    "巴塞罗那":("ES",["Barcelona"],[1.75,41.1,2.55,41.75]),
    "罗马":("IT",["Rome","Roma"],[12.1,41.6,12.9,42.2]),
    "米兰":("IT",["Milan","Milano"],[8.9,45.2,9.55,45.75]),
    "都灵":("IT",["Turin","Torino"],[7.3,44.8,8.05,45.35]),
    "苏黎世":("CH",["Zürich","Zurich"],[8.25,47.1,8.85,47.6]),
    "日内瓦":("CH",["Geneva","Genève","Geneve"],[5.9,46.05,6.45,46.4]),
    "维也纳":("AT",["Vienna","Wien"],[16.05,48.0,16.65,48.4]),
    "赫尔辛基":("FI",["Helsinki","Helsingfors"],[24.4,59.95,25.4,60.65]),
    "斯德哥尔摩":("SE",["Stockholm"],[17.5,59.0,18.55,59.65]),
    "奥斯陆":("NO",["Oslo"],[10.3,59.6,11.2,60.2]),
    "哥本哈根":("DK",["Copenhagen","København","Kobenhavn"],[12.1,55.4,12.9,56.05]),
    "布鲁塞尔":("BE",["Brussels","Bruxelles","Brussel"],[4.1,50.6,4.65,51.0]),
    "布拉格":("CZ",["Prague","Praha"],[14.15,49.9,14.75,50.3]),
    "华沙":("PL",["Warsaw","Warszawa"],[20.65,51.9,21.4,52.55]),
    "里斯本":("PT",["Lisbon","Lisboa"],[-9.55,38.4,-8.9,39.05]),
    "波尔图":("PT",["Porto","Oporto"],[-8.95,40.95,-8.3,41.45]),
    "都柏林":("IE",["Dublin","Baile Átha Cliath"],[-6.65,53.05,-6.05,53.65]),
    "蒙特利尔":("CA",["Montreal","Montréal"],[-74.15,45.2,-73.1,46.0]),
    "渥太华":("CA",["Ottawa"],[-76.15,45.1,-75.3,45.75]),
    "布里斯班":("AU",["Brisbane"],[152.6,-28.0,153.6,-26.75]),
    "珀斯":("AU",["Perth"],[115.45,-32.55,116.25,-31.45]),
    "阿德莱德":("AU",["Adelaide"],[138.25,-35.35,138.95,-34.5]),
    "堪培拉":("AU",["Canberra","Australian Capital Territory"],[148.85,-35.65,149.5,-35.05]),
    "奥克兰":("NZ",["Auckland"],[174.35,-37.3,175.25,-36.4]),
    "惠灵顿":("NZ",["Wellington"],[174.4,-41.5,175.3,-40.7]),
    "曼谷":("TH",["Bangkok","กรุงเทพมหานคร"],[100.2,13.35,101.0,14.2]),
    "吉隆坡":("MY",["Kuala Lumpur"],[101.35,2.85,102.0,3.4]),
    "雅加达":("ID",["Jakarta"],[106.4,-6.65,107.3,-5.95]),
    "德里":("IN",["Delhi","New Delhi","新德里"],[76.8,28.3,77.6,28.95]),
    "孟买":("IN",["Mumbai","Bombay"],[72.6,18.7,73.2,19.5]),
    "圣保罗":("BR",["São Paulo","Sao Paulo"],[-46.95,-24.0,-46.3,-23.2]),
    "里约热内卢":("BR",["Rio de Janeiro"],[-43.8,-23.15,-43.0,-22.6]),
    "墨西哥城":("MX",["Mexico City","Ciudad de México"],[-99.45,19.0,-98.85,19.75]),
    "布宜诺斯艾利斯":("AR",["Buenos Aires"],[-58.8,-35.0,-58.05,-34.25]),
    "卡萨布兰卡":("MA",["Casablanca","الدار البيضاء"],[-7.9,33.3,-7.3,33.8]),
    "拉巴特":("MA",["Rabat","الرباط"],[-7.03,33.84,-6.66,34.18]),
    "丹吉尔":("MA",["Tangier","Tanger","طنجة"],[-5.99,35.63,-5.66,35.9]),
    "非斯":("MA",["Fez","Fes","Fès","فاس"],[-5.15,33.88,-4.83,34.2]),
    "马拉喀什":("MA",["Marrakesh","Marrakech","مراكش"],[-8.18,31.43,-7.79,31.82]),
    "阿加迪尔":("MA",["Agadir","أكادير"],[-9.82,30.25,-9.37,30.64]),
    "得土安":("MA",["Tetouan","Tétouan","تطوان"],[-5.54,35.44,-5.15,35.7]),
}
COUNTRIES={
    "JP":("日本","Japan"),"CN":("中国","China"),"US":("美国","United States","USA"),
    "GB":("英国","United Kingdom","UK"),"FR":("法国","France"),
    "CA":("加拿大","Canada"),"AU":("澳大利亚","Australia"),
    "NZ":("新西兰","New Zealand"),"FI":("芬兰","Finland"),"SE":("瑞典","Sweden"),
    "NO":("挪威","Norway"),"DK":("丹麦","Denmark"),"BE":("比利时","Belgium"),
    "AT":("奥地利","Austria"),"CZ":("捷克","Czech Republic","Czechia"),"PL":("波兰","Poland"),
    "PT":("葡萄牙","Portugal"),"IE":("爱尔兰","Ireland"),"BR":("巴西","Brazil"),
    "MX":("墨西哥","Mexico"),"AR":("阿根廷","Argentina"),"CL":("智利","Chile"),
    "CO":("哥伦比亚","Colombia"),"PE":("秘鲁","Peru"),"ZA":("南非","South Africa"),
    "GR":("希腊","Greece"),"HU":("匈牙利","Hungary"),"RO":("罗马尼亚","Romania"),
    "TR":("土耳其","Turkey","Türkiye"),"RU":("俄罗斯","Russia"),"UA":("乌克兰","Ukraine"),
    "IL":("以色列","Israel"),"VN":("越南","Vietnam"),"MO":("澳门","澳門","Macau","Macao"),
    "DE":("德国","Germany","Deutschland"),"ES":("西班牙","Spain","España"),
    "IT":("意大利","Italy","Italia"),"NL":("荷兰","Netherlands"),"CH":("瑞士","Switzerland"),
    "TW":("台湾","Taiwan"),"HK":("香港","Hong Kong"),"KR":("韩国","South Korea","Korea"),
    "SG":("新加坡","Singapore"),"TH":("泰国","Thailand"),"MY":("马来西亚","Malaysia"),
    "MA":("摩洛哥","Morocco","Maroc"),
    "MC":("摩纳哥","Monaco"),
    "ID":("印度尼西亚","Indonesia"),"IN":("印度","India"),"PH":("菲律宾","Philippines"),
}
OPENMETRO_CITIES={
    "北京":"cn-beijing","上海":"cn-shanghai","广州":"cn-guangzhou","深圳":"cn-shenzhen",
    "成都":"cn-chengdu","重庆":"cn-chongqing","杭州":"cn-hangzhou","南京":"cn-nanjing",
    "苏州":"cn-suzhou","武汉":"cn-wuhan","西安":"cn-xian","郑州":"cn-zhengzhou",
    "香港":"cn-hongkong","澳门":"cn-macau",
}
NATIONAL_FEEDS={"f-u-nl":("NL","OVapi · 荷兰全国公共交通","荷兰全国公共交通；包含城市及跨城线路，实际范围以 Feed 站点为准")}
# HSL's three-character geohash also covers Tallinn across the Gulf of Finland.
# Its current CDN uses .com; the known publisher identity is Finnish.
FEED_COUNTRY_HINTS={'f-ud9-helsinginseudunliikenne':'FI','f-naq~pigma':'FR'}
_LOCK=threading.RLock()
_GEO_LOCK=threading.Lock()
_LAST_GEO=0.0
_SYNC_LOCK=threading.Lock()
_SYNC_CHECK=0.0


def refresh_catalog_if_due(data_dir,fetch):
    global _SYNC_CHECK
    if time.time()-_SYNC_CHECK<3600:return
    _SYNC_CHECK=time.time()
    path=data_dir/"transitland_catalog.json"
    if path.exists() and time.time()-path.stat().st_mtime<86400:return
    def work():
        if not _SYNC_LOCK.acquire(blocking=False):return
        try:
            from sync_catalogs import sync_catalog
            sync_catalog(data_dir,fetch)
        except (OSError,ValueError):pass
        finally:_SYNC_LOCK.release()
    threading.Thread(target=work,name="transitland-catalog-refresh",daemon=True).start()


def normalized(value):
    return " ".join("".join(c for c in unicodedata.normalize("NFKD",str(value)).casefold() if not unicodedata.combining(c)).split())


def bbox_overlap(a,b):
    return bool(a and b and a[0]<=b[2] and a[2]>=b[0] and a[1]<=b[3] and a[3]>=b[1])


def resolve_place(code,city,aliases,bounds,data_dir,fetch):
    profile=CITY_PROFILES.get(city)
    if bounds and (not profile or profile[0]==code or code=="CN" and profile[0] in ("HK","MO")):
        return {"bounds":list(bounds),"terms":list(aliases),"boundary":"城市搜索范围（近似），数据源覆盖范围以实际站点为准"}
    cache=data_dir/"geocoding_cache.json"
    with _GEO_LOCK:
        try: saved=json.loads(cache.read_text(encoding="utf-8"))
        except (OSError,ValueError): saved={}
        key=f"{code}:{city}";existing=saved.get(key)
        if existing and time.time()-existing.get("cached_at",0)<(30*86400 if existing.get("bounds") else 3600):return existing
        global _LAST_GEO
        pause=1.05-(time.monotonic()-_LAST_GEO)
        if pause>0:time.sleep(pause)
        query=urllib.parse.urlencode({"city":city,"countrycodes":code.lower(),"format":"jsonv2","limit":1,"namedetails":1,"addressdetails":1,"accept-language":"en"})
        result={"bounds":None,"terms":list(aliases),"boundary":"未获得城市边界，使用名称匹配","cached_at":time.time()}
        try:
            _LAST_GEO=time.monotonic()
            payload,_=fetch("https://nominatim.openstreetmap.org/search?"+query,timeout=7,max_bytes=300_000)
            items=json.loads(payload)
            if items and items[0].get("address",{}).get("country_code","").upper()==code:
                item=items[0];south,north,west,east=map(float,item["boundingbox"])
                result.update(bounds=[west,south,east,north],terms=list(set(aliases)|set((item.get("namedetails") or {}).values())|{item.get("name",city)}),boundary="OpenStreetMap / Nominatim 行政范围")
        except (OSError,ValueError,KeyError,TypeError):pass
        saved[key]=result
        temp=cache.with_suffix(".tmp");temp.write_text(json.dumps(saved,ensure_ascii=False),encoding="utf-8");temp.replace(cache)
        return result


def url_key(url):
    if not url:return ""
    parsed=urllib.parse.urlsplit(url)
    return urllib.parse.urlunsplit(("",parsed.netloc.lower(),parsed.path.rstrip("/"),parsed.query,""))


def merge_sources(sources):
    answer=[];urls={}
    for source in sources:
        source=dict(source)
        source.setdefault("registries",[source.get("catalog_name") or "公共目录"])
        keys=[(source["kind"],url_key(u)) for u in [source.get("url"),*(source.get("download_urls") or [])] if u]
        previous=next((urls[k] for k in keys if k in urls),None)
        if previous is not None:
            previous["registries"]=list(dict.fromkeys(previous["registries"]+source["registries"]))
            previous["download_urls"]=list(dict.fromkeys([*(previous.get("download_urls") or [previous.get("url")]),*(source.get("download_urls") or [source.get("url")])]))
            previous.setdefault("aliases",[]).append(source["id"])
            for k in keys:urls[k]=previous
            continue
        if any(s["id"]==source["id"] for s in answer):continue
        answer.append(source)
        for k in keys:urls[k]=source
    return answer


def geohash_bounds(value):
    alphabet="0123456789bcdefghjkmnpqrstuvwxyz";lon=[-180.,180.];lat=[-90.,90.];longitude=True
    if not 2<=len(value)<=12 or any(c not in alphabet for c in value):return None
    for char in value:
        number=alphabet.index(char)
        for bit in (16,8,4,2,1):
            interval=lon if longitude else lat;mid=sum(interval)/2
            interval[0 if number&bit else 1]=mid;longitude=not longitude
    return [lon[0],lat[0],lon[1],lat[1]]


def atlas_sources(code,city,place,data_dir,mobility):
    path=data_dir/"transitland_catalog.json"
    try: catalog=json.loads(path.read_text(encoding="utf-8"))
    except (OSError,ValueError):return [],"Transitland 目录尚未同步"
    reference={url_key(url):item for item in mobility for url in [item.get("url"),*(item.get("download_urls") or [])] if url}
    result=[];terms=[normalized(t) for t in place["terms"] if len(str(t))>2]
    for feed in catalog.get("feeds",[]):
        if feed.get("spec") not in ("gtfs","gtfs-rt"):continue
        known_country=FEED_COUNTRY_HINTS.get(feed.get('id','').removesuffix('~rt'))
        if known_country and known_country!=code:continue
        raw_urls=feed.get("urls") or {};static=raw_urls.get("static_current")
        ops=feed.get("_operators") or feed.get("operators") or []
        names=[op.get("short_name") or op.get("name") or "" for op in ops]
        name=feed.get("name") or " / ".join(dict.fromkeys(names)) or feed.get("id","").replace("~"," ")
        haystack=normalized(" ".join([name,feed.get("_registry_file", ""),*[op.get("name","") for op in ops]]))
        location=next((reference[url_key(url)] for url in raw_urls.values() if isinstance(url,str) and url_key(url) in reference),None)
        geo=[]
        for identifier in [feed.get("id", ""),*[op.get("onestop_id","") for op in ops]]:
            prefix=identifier.split("-")
            if len(prefix)>2 and (box:=geohash_bounds(prefix[1])):geo.append((len(prefix[1]),box))
        # Broad geohash cells require a country-specific host; precise cells can
        # identify metro areas. A geohash is a catalog hint, not a service boundary.
        hosts=[urllib.parse.urlsplit(url).hostname or "" for url in raw_urls.values() if isinstance(url,str)]
        domain_code=next((host.rsplit(".",1)[-1].upper() for host in hosts if host.rsplit(".",1)[-1].upper() in set(COUNTRIES)|{"JP","US","GB","CN","FR","AU","CA"}),None)
        if domain_code and domain_code!=code and not (code=="CN" and domain_code in ("HK","MO")):continue
        candidates=[box for precision,box in geo if precision>=3 or domain_code==code]
        national=NATIONAL_FEEDS.get(feed.get("id"))
        national_match=bool(national and national[0]==code)
        text_match=any(term in haystack if any(ord(c)>127 for c in term) else re.search(r"(?<!\w)"+re.escape(term)+r"(?!\w)",haystack) for term in terms)
        geo_match=any(bbox_overlap(box,place.get("bounds")) for box in candidates)
        if not location and not text_match and not geo_match and not national_match:continue
        auth=feed.get("authorization") or {};auth_required=bool(auth.get("type") and auth.get("type")!="none")
        license_data=feed.get("license") or {}
        license_name=license_data.get("spdx_identifier") or license_data.get("url") or "运营机构条款（目录未标注）"
        common={"provider":name,"name":name,"coverage":f"{city}及周边；"+("已有目录覆盖范围匹配" if location else "根据目录名称/位置匹配，实际覆盖以下载后的站点为准"),"bbox":location.get("bbox") if location else (place.get("bounds") if text_match else next((box for box in candidates if bbox_overlap(box,place.get("bounds"))),None)),"updated":"目录同步于 "+datetime.fromtimestamp(catalog.get("retrieved_at",0),timezone.utc).isoformat(timespec="seconds")+"；Feed 更新在下载时查询","license":license_name,"auth_required":auth_required,"auth_mode":auth.get("type"),"api_key_parameter":auth.get("param_name") or "key","country_code":code,"city":city,"catalog_name":"Transitland Atlas","catalog_url":"https://github.com/transitland/transitland-atlas","registries":["Transitland Atlas"],"match_basis":"目录覆盖" if location else "名称" if text_match else "目录位置（近似）"}
        if national_match:common.update(name=national[1],provider="OVapi",coverage=national[2],match_basis="全国数据源",bbox=None)
        if feed.get("spec")=="gtfs" and static:
            result.append({**common,"id":"atlas-"+feed["id"],"kind":"gtfs","url":static,"download_urls":[static],"types":["GTFS 静态时刻表","线路与站点","站间时刻"],"rt":None})
        elif feed.get("spec")=="gtfs-rt":
            for key,title in [("realtime_trip_updates","到站更新"),("realtime_vehicle_positions","车辆位置")]:
                if raw_urls.get(key):result.append({**common,"id":"atlas-"+feed["id"]+":"+key,"name":name+" · "+title,"kind":"gtfs_rt","url":raw_urls[key],"types":["GTFS Realtime",title],"rt":None})
    return result,f"Transitland Atlas 已载入 {len(catalog.get('feeds',[]))} 条 GTFS / 实时目录记录，地区匹配 {len(result)} 条"


def atlas_source(source_id,data_dir,code="",city=""):
    identifier=source_id.removeprefix("atlas-")
    feed_id,separator,kind=identifier.partition(":")
    catalog=json.loads((data_dir/"transitland_catalog.json").read_text(encoding="utf-8"))
    feed=next((item for item in catalog["feeds"] if item.get("id")==feed_id),None)
    if not feed:return None
    known_country=FEED_COUNTRY_HINTS.get(feed_id.removesuffix('~rt'))
    if code and known_country and code!=known_country:return None
    url=(feed.get("urls") or {}).get(kind if separator else "static_current")
    if not url or urllib.parse.urlsplit(url).scheme not in ("http","https"):return None
    auth=feed.get("authorization") or {}
    name=feed.get("name") or " / ".join(dict.fromkeys(op.get("short_name") or op.get("name") or "" for op in feed.get("_operators",[]))) or feed_id
    if feed_id in NATIONAL_FEEDS:name=NATIONAL_FEEDS[feed_id][1]
    return {"id":source_id,"name":name,"provider":name,"kind":"gtfs_rt" if separator else "gtfs","url":url,"download_urls":[url],"auth_required":bool(auth.get("type") and auth["type"]!="none"),"auth_mode":auth.get("type"),"api_key_parameter":auth.get("param_name") or "key","country_code":code,"city":city,"registries":["Transitland Atlas"],"license":(feed.get("license") or {}).get("spdx_identifier") or (feed.get("license") or {}).get("url") or "运营机构条款","updated":"Feed 更新时间在下载时查询"}


def openmetro_source(code,city,data_dir):
    network=OPENMETRO_CITIES.get(city);profile=CITY_PROFILES.get(city)
    if not network or not profile or not (profile[0]==code or code=="CN" and profile[0] in ("HK","MO")):return None
    generated="选择后查询数据生成时间"
    try:generated=json.loads((data_dir/"openmetro"/network/"lines.json").read_text(encoding="utf-8")).get("generated_at",generated)
    except (OSError,ValueError):pass
    return {"id":"openmetro-"+network,"name":city+"地铁 · OpenMetro 网络数据","provider":"OpenMetro（整理运营机构公开数据）","coverage":city+"地铁与轨道交通；保留分支线路，范围以网络记录为准","bbox":profile[2],"updated":generated,"types":["JSON 线路与站点","站间时间（按数据记录）","首末班车信息（按数据记录）"],"license":"MPL-2.0；原始数据来源见 OpenMetro 项目","auth_required":False,"kind":"openmetro","url":"https://cdn.jsdelivr.net/gh/Naptie/openmetro@master/data/"+network+"/","network_id":network,"country_code":code,"city":city,"rt":None,"catalog_name":"OpenMetro","catalog_url":"https://github.com/Naptie/openmetro","registries":["OpenMetro"],"featured":True,"match_basis":"城市专用网络"}


def parse_openmetro(source,data_dir,fetch,force_refresh=False):
    audit=ImportAudit(data_dir,source,{'country_code':source['country_code'],'city':source['city']})
    try:
        from map_coordinates import normalize_network_coordinates
        result=normalize_network_coordinates(_parse_openmetro(source,data_dir,fetch,force_refresh,audit))
        result['quality_report_id']=audit.finish()['id'];return result
    except (OSError,ValueError,KeyError,TypeError) as exc:
        raise QualityImportError(str(exc),audit.finish('failed',str(exc))) from exc


def _parse_openmetro(source,data_dir,fetch,force_refresh,audit):
    directory=data_dir/"openmetro"/source["network_id"];directory.mkdir(parents=True,exist_ok=True)
    def read(name,required=True):
        path=directory/(name+".json")
        if not force_refresh and path.exists() and time.time()-path.stat().st_mtime<86400:return json.loads(path.read_text(encoding="utf-8"))
        failure=None
        for base in [source["url"],"https://raw.githubusercontent.com/Naptie/openmetro/main/data/"+source["network_id"]+"/"]:
            try:
                payload,_=fetch(base+name+".json",timeout=12,max_bytes=12_000_000)
                value=json.loads(payload)
                if name!="network" and (not isinstance(value,dict) or not isinstance(value.get("records"),list)):raise ValueError("OpenMetro 数据格式无效")
                path.write_text(json.dumps(value,ensure_ascii=False),encoding="utf-8");return value
            except (OSError,ValueError) as exc:failure=exc
        if not force_refresh and path.exists():return json.loads(path.read_text(encoding="utf-8"))
        if not required:return {"records":[]}
        raise ValueError(f"无法下载 {source['city']}地铁数据文件 {name}：{failure}")
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        names=["lines","stations","stops","patterns","segments","timetables"]
        tasks={name:pool.submit(read,name,name in ("lines","stations","stops","patterns")) for name in names}
        bundle={name:future.result() for name,future in tasks.items()}
    for name,value in bundle.items():
        records=[];audit.tables.setdefault(name+'.json',{'raw':0,'valid':0,'discarded':0,'ignored':0,'missing_fields':0,'duplicate':0,'out_of_order':0,'unmatched':0})
        for index,row in enumerate(value['records'],1):
            if not isinstance(row,dict):row={'invalid_record':str(row)}
            records.append(audit.observe(name+'.json',row,index))
        value['records']=records
    audit.inventory=[{'name':name+'.json','read':True} for name in bundle]
    lines={};inactive=set();stations={};stops={}
    for row in bundle['lines']['records']:
        if not row.get('id'):audit.drop(row,'missing_line_id','线路缺少标识','missing_fields');continue
        row.route_id=row['id'];audit.scope_name(row['id'],row.get('name') or row['id'])
        if row.get('status','operating')!='operating':inactive.add(row['id']);audit.ignore(row,'inactive_line','非运营线路不用于当前线路图');continue
        if row['id'] in lines:audit.drop(row,'duplicate_line_id','线路标识重复','duplicate');continue
        lines[row['id']]=row;audit.keep(row)
    for row in bundle['stations']['records']:
        if not row.get('id'):audit.drop(row,'missing_station_id','物理车站缺少标识','missing_fields');continue
        if row['id'] in stations:audit.drop(row,'duplicate_station_id','物理车站标识重复','duplicate');continue
        location=row.get('location') or {}
        if not finite_coordinates(location.get('lat'),location.get('lon')):audit.drop(row,'invalid_station_coordinates','车站坐标缺失或无效','unmatched',details=location);continue
        row['location']={**location,'lat':float(location['lat']),'lon':float(location['lon'])}
        stations[row['id']]=row;audit.keep(row)
    for row in bundle['stops']['records']:
        if not row.get('id') or not row.get('station_id'):audit.drop(row,'missing_stop_reference','站点缺少标识或车站引用','missing_fields');continue
        if row.get('line_id') in inactive:audit.ignore(row,'inactive_line_stop','非运营线路站点不用于当前线路图');continue
        if row.get('line_id') not in lines or row['station_id'] not in stations:audit.drop(row,'unknown_stop_reference','站点引用不存在或已丢弃的线路、车站');continue
        if row['id'] in stops:audit.drop(row,'duplicate_stop_id','站点标识重复','duplicate');continue
        stops[row['id']]=row;audit.keep(row)
    segments={}
    for row in bundle["segments"]["records"]:
        seconds=row.get("travel_time_seconds")
        if not isinstance(seconds,(int,float)) or not math.isfinite(seconds) or not 0<seconds<7200:audit.drop(row,'invalid_segment_time','站间时间缺失、非正数或超出本项目允许范围');continue
        if row.get('from_stop_id') not in stops or row.get('to_stop_id') not in stops:audit.drop(row,'unknown_segment_stop','站间耗时引用不存在或已丢弃的站点');continue
        segments[(row["from_stop_id"],row["to_stop_id"])]=(seconds,row.get("travel_time_source","数据源记录"))
        if row.get("direction","both")=="both":segments[(row["to_stop_id"],row["from_stop_id"])]=(seconds,row.get("travel_time_source","数据源记录"))
        audit.keep(row)
    output=[];seen=set();translations={};known_segments=total_segments=0
    for pattern in sorted(bundle["patterns"]["records"],key=lambda p:not p.get("is_primary",False)):
        line=lines.get(pattern.get("line_id"));ids=pattern.get("stop_ids") or []
        if pattern.get('line_id') in inactive:audit.ignore(pattern,'inactive_line_pattern','非运营线路的分支不绘制');continue
        if not pattern.get('id') or not isinstance(ids,list) or len(ids)<2 or not all(isinstance(s,str) for s in ids):audit.drop(pattern,'invalid_pattern_stops','分支缺少标识或至少两个站点','missing_fields');continue
        signature=(pattern.get("line_id"),min(tuple(ids),tuple(reversed(ids))))
        if not line:audit.drop(pattern,'unknown_pattern_line','线路分支引用不存在或已丢弃的线路');continue
        if signature in seen:audit.ignore(pattern,'merged_reverse_geometry','相同站序的反向图形合并显示；不属于重复错误');continue
        seen.add(signature);ordered=[]
        # Do not join separated stations across a missing coordinate or stop.
        complete=True
        for stop_id in ids:
            station=stations.get((stops.get(stop_id) or {}).get("station_id"),{})
            location=station.get("location") or {}
            if not all(isinstance(location.get(k),(int,float)) and math.isfinite(location[k]) for k in ("lat","lon")):
                complete=False;break
        if not complete:audit.drop(pattern,'unusable_pattern_stop','分支包含未知站点或无效车站坐标；整条排除，避免跨缺失站点连线');continue
        for index,stop_id in enumerate(ids):
            stop=stops.get(stop_id);station=stations.get(stop.get("station_id")) if stop else None
            if not station:continue
            location=station.get("location") or {}
            if not all(isinstance(location.get(k),(int,float)) for k in ("lat","lon")):continue
            next_stop=ids[index+1] if index+1<len(ids) else ids[0] if line.get("loop") and ids[-1]!=ids[0] else None
            seconds,time_source=segments.get((stop_id,next_stop),(None,"缺少站间时间")) if next_stop else (None,"")
            reverse=segments.get((next_stop,stop_id),(None,"缺少反向站间时间"))[0] if next_stop else None
            name=(station.get("names") or {}).get("zh") or station.get("name") or stop_id
            other=(station.get("names") or {}).get("en")
            if other:translations[other]=name
            ordered.append({"id":stop_id,"name":name,"position":len(ordered),"lat":location["lat"],"lon":location["lon"],"parent_station":station["id"],"segment_seconds":seconds,"reverse_segment_seconds":reverse,"segment_time_source":time_source})
            if next_stop:total_segments+=1;known_segments+=seconds is not None
            if next_stop and seconds is None:audit.issue('missing_pattern_segment_time','地图可绘制，但此方向缺少站间时间',pattern,category='missing_fields',details={'from_stop_id':stop_id,'to_stop_id':next_stop})
        if len(ordered)<2:audit.drop(pattern,'too_few_pattern_stops','分支不足两个有效站点');continue
        name=line.get("name") or line["id"]
        if not pattern.get("is_primary",False):name+=" · "+(pattern.get("name") or '支线')
        output.append({"id":pattern["id"],"physical_line_id":line["id"],"name":name,"short_name":line.get("short_name", ""),"color":line.get("color") or "#555555","is_loop":bool(line.get("loop")),"stations":ordered})
        audit.keep(pattern)
    for row in bundle['timetables']['records']:audit.ignore(row,'first_last_train_only','首末班车记录不作为完整发车时刻表计算候车')
    if not output:raise ValueError("OpenMetro 数据中没有可绘制的运营线路")
    lats=[s["lat"] for l in output for s in l["stations"]];lons=[s["lon"] for l in output for s in l["stations"]]
    capabilities=["线路","站点"]
    if known_segments:capabilities.append("站间时间")
    if bundle["timetables"]["records"]:capabilities.append("首末班车信息")
    generated=bundle["lines"].get("generated_at", "未知")
    return {"region":{"country_code":source["country_code"],"city":source["city"],"bounds":[min(lons),min(lats),max(lons),max(lats)],"coordinate_system":"gcj02"},"source":{**source,"last_modified":generated},"lines":output,"translations":translations,"data_capabilities":capabilities,"imported_at":datetime.now(timezone.utc).isoformat(timespec="seconds"),"realtime":{"available":False,"message":f"OpenMetro 线路网络；{known_segments}/{total_segments} 段有数据源记录的站间时间（可能来自运营机构或路径规划器）。首末班车不代表完整发车时刻表；不展示实时到站预测。"}}
