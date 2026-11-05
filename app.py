"""北京地铁数据质量与到站估算演示服务（仅使用 Python 标准库）。"""

from __future__ import annotations

import csv
import concurrent.futures
import html
import hashlib
import io
import json
import math
import os
import re
import socket
import sqlite3
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from datetime import datetime, timedelta, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from zoneinfo import ZoneInfo
from source_catalog import CITY_PROFILES, COUNTRIES, normalized, bbox_overlap, resolve_place, merge_sources, atlas_sources, atlas_source, openmetro_source, parse_openmetro, refresh_catalog_if_due, corrected_catalog_row
from osm_route_geometry import TRACK_ROLES
from transport_modes import URBAN_RAIL_MODES, annotate_osm_line, cached_osm_tags, describe_network
from cairo_sources import (CAIRO_RAIL_BOUNDS, FEEDS as CAIRO_FEEDS, is_cairo,
                           sources_for_city as cairo_sources, source_for_city as cairo_source,
                           describe_source as describe_cairo_source,
                           cache_payload as cache_cairo_payload, cached_payload as cached_cairo_payload)
from bogota_transit import describe_network as describe_bogota_network
from seoul_sources import sources as seoul_sources
from amsterdam_transit import is_city as is_amsterdam, source as amsterdam_source, download as download_amsterdam
from rotterdam_transit import is_city as is_rotterdam_transit, source as rotterdam_source, download as download_rotterdam
from city_store import CityStore
from city_boundaries import CityBackgrounds
from tegucigalpa_boundaries import is_tegucigalpa
from tegucigalpa_transit import sources as tegucigalpa_sources, read_snapshot as read_tegucigalpa_snapshot, annotate as annotate_tegucigalpa_network
from ottawa_transit import describe_source as describe_ottawa_source, describe_network as describe_ottawa_network
from vancouver_transit import describe_source as describe_vancouver_source, describe_network as describe_vancouver_network, cached_payload as cached_vancouver_payload
from boundary_http import read_url as read_boundary_url
from region_cities import CHINA_REGION_GROUPS, city_choices, country_choices, choice_matches
from city_map_policy import capital_city_queries, city_reference_bounds
from osm_stop_names import STOP_ROLES, node_tags, stop_name, enrich_stop_nodes
from journey_engine import build_timetable, calculate_journey
from large_gtfs import DiskTimetable, download_vienna, download_large_feed, is_vienna, describe_vienna, vienna_route_style
from irish_transit import describe_source as describe_irish_source, route_style as irish_route_style
from canberra_transit import describe_source as describe_canberra_source, route_style as canberra_route_style, annotate_network as annotate_canberra_network, authorization as canberra_authorization, matches_city as canberra_source_matches
from brisbane_transit import describe_source as describe_seq_source, describe_network as describe_seq_network
from curitiba_transit import describe_source as describe_curitiba_source, describe_network as describe_curitiba_network, restore_geometry as restore_curitiba_geometry
from sao_paulo_transit import describe_source as describe_sao_paulo_source, describe_network as describe_sao_paulo_network
from sofia_transit import describe_source as describe_sofia_source, describe_network as describe_sofia_network
from poznan_transit import describe_source as describe_poznan_source, describe_network as describe_poznan_network
from copenhagen_transit import describe_network as describe_copenhagen_network, describe_source as describe_copenhagen_source, is_city as is_copenhagen
from berlin_transit import describe_network as describe_berlin_network
from cologne_transit import describe_network as describe_cologne_network, describe_source as describe_cologne_source
from mannheim_transit import describe_network as describe_mannheim_network, describe_source as describe_mannheim_source
from bordeaux_transit import describe_network as describe_bordeaux_network, describe_source as describe_bordeaux_source
from dijon_transit import (describe_network as describe_dijon_network,
                          describe_source as describe_dijon_source,
                          is_dijon, DIVIA_SOURCE_ID, MOBIGO_SOURCE_IDS)
from lille_transit import (describe_network as describe_lille_network,
                          describe_source as describe_lille_source,
                          is_lille, SOURCE_ID as LILLE_SOURCE_ID,
                          REGIONAL_RAIL_ID as LILLE_REGIONAL_RAIL_ID)
from lyon_transit import (describe_network as describe_lyon_network,
                         describe_source as describe_lyon_source, is_lyon)
from marseille_transit import (describe_network as describe_marseille_network,
                               describe_source as describe_marseille_source,
                               is_marseille)
from metz_transit import (describe_network as describe_metz_network,
                          describe_source as describe_metz_source, is_metz,
                          SOURCE_ID as METZ_SOURCE_ID,
                          REGIONAL_SOURCE_ID as METZ_REGIONAL_SOURCE_ID)
from nantes_transit import (describe_network as describe_nantes_network,
                            describe_source as describe_nantes_source, is_nantes)
from strasbourg_transit import (describe_network as describe_strasbourg_network,
                                describe_source as describe_strasbourg_source,
                                is_strasbourg)
from manila_transit import (describe_network as describe_manila_network,
                            describe_source as describe_manila_source, is_manila)
from helsinki_transit import (describe_network as describe_helsinki_network,
                              describe_source as describe_helsinki_source, is_helsinki)
from mikkeli_transit import (describe_network as describe_mikkeli_network,
                             describe_source as describe_mikkeli_source)
from oulu_transit import (describe_network as describe_oulu_network,
                          describe_source as describe_oulu_source)
from turku_transit import (describe_network as describe_turku_network,
                           describe_source as describe_turku_source)
from vaasa_transit import (describe_network as describe_vaasa_network,
                          describe_source as describe_vaasa_source)
from paris_transit import describe_network as describe_paris_network
from amiens_transit import (describe_network as describe_amiens_network,
                            describe_source as describe_amiens_source, is_amiens)
from hamburg_transit import (describe_source as describe_hamburg_source,
                             describe_network as describe_hamburg_network,
                             cached_payload as cached_hamburg_payload,
                             cache_payload as cache_hamburg_payload,
                             is_city as is_hamburg, SOURCE_ID as HAMBURG_SOURCE_ID,
                             OCTOBER_URL as HAMBURG_OCTOBER_URL)
from skopje_transit import describe_source as describe_skopje_source, describe_network as describe_skopje_network
from brussels_transit import describe_source as describe_brussels_source, describe_network as describe_brussels_network, cached_payload as cached_brussels_payload, cache_payload as cache_brussels_payload, sources as brussels_sources
from antwerp_transit import describe_source as describe_antwerp_source, describe_network as describe_antwerp_network, public_view as antwerp_public_view, is_delijn_city, download_city_trams, sources as antwerp_sources, is_antwerp, BOUNDS as ANTWERP_BOUNDS
from arlon_transit import describe_source as describe_arlon_source, describe_network as describe_arlon_network, public_view as arlon_public_view, sources as arlon_sources, is_arlon, BOUNDS as ARLON_BOUNDS, is_tec_city as is_arlon_tec, download_tec as download_arlon_tec, allowed_source as arlon_allowed_source
from reykjavik_map import describe_network as describe_reykjavik_network
from bermuda_boundaries import describe_network as describe_bermuda_network
from brasilia_public_transit import sources as brasilia_public_sources, import_network as import_brasilia_public
from minsk_transit import sources as minsk_sources, read_network as read_minsk_network, annotate as annotate_minsk_network
from zhlobin_transit import sources as zhlobin_sources, import_raw as read_zhlobin_network, annotate as annotate_zhlobin_network
from sucre_transit import sources as sucre_sources, read_snapshot as read_sucre_snapshot, annotate as annotate_sucre_network
from sarajevo_transit import sources as sarajevo_sources, import_network as import_sarajevo_network, is_city as is_sarajevo
from estonia_sources import describe_source as describe_estonian_source, matches_selected_city as estonian_source_matches
from storage_maintenance import (storage_guard, cleanup as storage_cleanup, plan as storage_plan,
                                 inventory as storage_inventory, auto_cleanup, exclusive, best_sources,
                                 parser_fingerprint, import_key, cached_import)
from import_quality import ImportAudit, QualityImportError, finite_coordinates, health_counts, read_report, report_stats, report_issues, attach_canonical_report


ROOT = Path(__file__).resolve().parent
WEB = ROOT / "web"
DATA = ROOT / "data"
DB_PATH = DATA / "transit.db"
BEIJING = ZoneInfo("Asia/Shanghai")
POLL_SECONDS = 60
STALE_SECONDS = 120
DB_LOCK = threading.RLock()
REGION_LOCK = threading.RLock()
CITY_STORE=CityStore(DATA,REGION_LOCK)
CITY_REFRESH_LOCK=threading.Lock()
CITY_UPDATE_LOCKS={}
TRANSLATE_LOCK = threading.RLock()
TRANSLATION_LANGS={"JP":"ja","FR":"fr","DE":"de","ES":"es","IT":"it","NL":"nl","PT":"pt","BR":"pt","KR":"ko","CN":"zh-CN","TW":"zh-TW","HK":"zh-TW","TH":"th","ID":"id","MY":"ms","RU":"ru","TR":"tr","IN":"hi","GB":"en","US":"en","CA":"en","AU":"en","SG":"en","MX":"es","AR":"es","CL":"es","CO":"es","PE":"es","NO":"no","SE":"sv","DK":"da","FI":"fi","PL":"pl","CZ":"cs","GR":"el","IL":"he","VN":"vi","UA":"uk","RO":"ro","HU":"hu","AT":"de","CH":"de","BE":"nl","IE":"en","NZ":"en","ZA":"en"}
TOKYO_SOURCES = [
    {"id":"tokyo-toei-gtfs","name":"都营交通局 · 铁路/地铁 GTFS","provider":"東京都交通局","coverage":"东京东京都区部及周边；都营地铁、大江户线、浅草线、三田线、新宿线、荒川线、日暮里-舍人线","updated":"目录标注每日更新；选择后下载最新包","types":["GTFS 静态时刻表","线路与站点","站间时刻"],"license":"CC BY 4.0","auth_required":False,"kind":"gtfs","url":"https://api-public.odpt.org/api/v4/files/Toei/data/Toei-Train-GTFS.zip","rt":None},
    {"id":"tokyo-metro-gtfs","name":"东京 Metro · 铁路 GTFS","provider":"東京地下鉄株式会社","coverage":"东京 Metro 9 条地铁线路","updated":"ODPT 官方静态 GTFS；下载时查询更新时间","types":["GTFS 静态时刻表","线路与站点","站间时刻"],"license":"ODPT 条款","auth_required":True,"kind":"gtfs","url":"https://api.odpt.org/api/v4/files/TokyoMetro/data/TokyoMetro-Train-GTFS.zip","rt":"Mobility Database 目录当前未列出此源对应的 GTFS Realtime Feed"},
    {"id":"tokyo-osm","name":"OpenStreetMap · 公共交通线路关系","provider":"OpenStreetMap 社区","coverage":"东京及邻近区域（由线路关系成员决定）","updated":"选择时查询 Overpass","types":["线路几何","站点/线路关系"],"license":"ODbL","auth_required":False,"kind":"osm","url":None,"rt":None},
]
COUNTRY_CODES={"日本":"JP","日本国":"JP","japan":"JP","美国":"US","united states":"US","英国":"GB","united kingdom":"GB","法国":"FR","德国":"DE","新加坡":"SG","韩国":"KR","中国":"CN","中国大陆":"CN","china":"CN","people's republic of china":"CN","加拿大":"CA","澳大利亚":"AU","意大利":"IT","西班牙":"ES","荷兰":"NL","瑞士":"CH","印度":"IN","泰国":"TH","马来西亚":"MY","印度尼西亚":"ID","菲律宾":"PH","台湾":"TW","香港":"HK"}
COUNTRY_NAMES={"CN":"中国","JP":"日本","US":"美国","GB":"英国","FR":"法国","DE":"德国","SG":"新加坡","KR":"韩国","CA":"加拿大","AU":"澳大利亚"}
CITY_ALIASES={
    "东京":{"东京","東京","東京都","とうきょう","tokyo","tokyo-to","tokyo metropolis"},
    "上海":{"上海","上海市","shanghai","shanghai municipality"},
    "北京":{"北京","北京市","beijing","peking"},
    "广州":{"广州","广州市","guangzhou","canton"},
    "深圳":{"深圳","深圳市","shenzhen"},
    "香港":{"香港","香港特别行政区","hong kong","hong kong sar"},
    "台北":{"台北","台北市","taipei","taipei city"},
    "华盛顿":{"华盛顿","华盛顿特区","华盛顿哥伦比亚特区","washington, d.c.","washington dc","washington d.c.","district of columbia","wmata"},
    "纽约":{"纽约","纽约市","new york","new york city","nyc"},
    "洛杉矶":{"洛杉矶","洛杉矶市","los angeles"},
    "旧金山":{"旧金山","旧金山市","san francisco"},
    "芝加哥":{"芝加哥","chicago"},
    "波士顿":{"波士顿","boston"},
    "西雅图":{"西雅图","seattle"},
    "伦敦":{"伦敦","london"},
    "巴黎":{"巴黎","paris"},
    "新加坡":{"新加坡","singapore"},
    "首尔":{"首尔","서울","seoul"},
    "悉尼":{"悉尼","sydney"},
    "墨尔本":{"墨尔本","melbourne"},
    "多伦多":{"多伦多","toronto"},
    "温哥华":{"温哥华","vancouver"},
}
CITY_BOUNDS={
    "华盛顿":(-77.25,38.75,-76.85,39.10),"纽约":(-74.35,40.45,-73.65,41.05),
    "洛杉矶":(-118.85,33.55,-117.55,34.45),"旧金山":(-123.10,37.10,-121.45,38.15),
    "芝加哥":(-88.10,41.40,-87.30,42.20),"波士顿":(-71.65,42.05,-70.85,42.70),
    "西雅图":(-122.65,47.25,-121.75,47.90),"伦敦":(-0.60,51.20,0.35,51.80),
    "巴黎":(1.95,48.55,2.85,49.15),"新加坡":(103.55,1.10,104.10,1.50),
    "首尔":(126.65,37.25,127.25,37.80),"悉尼":(150.45,-34.20,151.50,-33.45),
    "墨尔本":(144.35,-38.05,145.55,-37.35),"多伦多":(-79.85,43.40,-78.95,44.05),
    "温哥华":(-123.45,48.95,-122.40,49.55),
}
for _city,(_country,_aliases,_bounds) in CITY_PROFILES.items():
    CITY_ALIASES.setdefault(_city,set()).update([_city,*_aliases])
    CITY_BOUNDS[_city]=_bounds
for _country,_names in COUNTRIES.items():
    COUNTRY_NAMES[_country]=_names[0]
    COUNTRY_CODES.update({name.casefold():_country for name in _names})
CATALOG_LOCK=threading.RLock()
CATALOG_RETRY_AFTER=0.0
CITY_CHOICES_CACHE={}

def country_code(country: str) -> str:
    value=(country or "").strip().lower()
    return COUNTRY_CODES.get(value,value.upper() if re.fullmatch(r"[a-zA-Z]{2}",value) else "")

def display_country(country: str, code: str = "") -> str:
    resolved=code or country_code(country)
    if resolved in CHINA_REGION_GROUPS:return '中国 · '+CHINA_REGION_GROUPS[resolved]
    return COUNTRY_NAMES.get(resolved,(country or "").strip())

def canonical_city(city: str) -> str:
    value=(city or "").strip().lower()
    for canonical,aliases in CITY_ALIASES.items():
        if value in {alias.lower() for alias in aliases}: return canonical
    return (city or "").strip()

def city_aliases(city: str) -> set[str]:
    canonical=canonical_city(city)
    return CITY_ALIASES.get(canonical,{canonical})


def _city_place(country: str, city: str) -> dict:
    return resolve_place(country_code(country),canonical_city(city),city_aliases(city),CITY_BOUNDS.get(canonical_city(city)),DATA,_http_bytes)


def _catalog_row_source(row: dict, city: str) -> dict:
    row=corrected_catalog_row(row)
    bbox=[]
    try:
        bbox=[float(row.get(f"location.bounding_box.{key}","")) for key in ("minimum_longitude","minimum_latitude","maximum_longitude","maximum_latitude")]
        if not all(math.isfinite(v) for v in bbox) or not (-180<=bbox[0]<=bbox[2]<=180 and -90<=bbox[1]<=bbox[3]<=90):bbox=[]
    except (TypeError,ValueError):bbox=[]
    dtype=row.get("data_type","").lower()
    urls=list(dict.fromkeys(url for url in (row.get("urls.latest"),row.get("urls.direct_download")) if url and urllib.parse.urlsplit(url).scheme in ("http","https")))
    # Some catalog rows label protobuf GTFS-Realtime endpoints as static GTFS.
    # A .pb payload is never a ZIP timetable and must not be offered for import.
    if dtype=="gtfs" and any(urllib.parse.urlsplit(url).path.lower().endswith('.pb') for url in urls):
        dtype="gtfs_rt"
    auth=row.get("urls.authentication_type") or "0"
    code=row.get("location.country_code","").upper()
    return {"id":"catalog-"+row.get("id",""),"catalog_id":row.get("id",""),"name":row.get("name") or row.get("provider") or row.get("id"),"provider":row.get("provider") or "Mobility Database","coverage":f"{row.get('location.municipality') or city}，{row.get('location.subdivision_name') or code}；"+(f"覆盖框 {bbox}" if bbox else "目录未提供覆盖框"),"bbox":bbox or None,"updated":f"目录范围更新：{row.get('location.bounding_box.extracted_on') or '未知'}；Feed 更新时间在下载时查询","types":["GTFS Realtime"] if dtype=="gtfs_rt" else ["GTFS 静态时刻表","线路与站点","站间时刻"],"license":row.get("urls.license") or "目录未标注","auth_required":auth not in ("0","","none","None"),"auth_mode":"header" if auth=="2" else "query_param","api_key_parameter":row.get("urls.api_key_parameter_name") or "key","kind":"gtfs_rt" if dtype=="gtfs_rt" else "gtfs","url":urls[0] if urls else "","download_urls":urls,"rt":None,"features":(row.get("features") or "").split("|"),"country_code":code,"city":canonical_city(city),"catalog_name":"Mobility Database","registries":["Mobility Database"],"catalog":True}


def catalog_sources(country: str, city: str, place: dict | None = None) -> tuple[list[dict], str]:
    cache=DATA/"feeds_v2.csv"
    code=country_code(country)
    if not code:return [],"无法识别国家名称；可输入 ISO 两位国家代码。"
    place=place or _city_place(country,city)
    global CATALOG_RETRY_AFTER
    refresh_note=""
    try:
        with CATALOG_LOCK:
            fresh=cache.exists() and time.time()-cache.stat().st_mtime<12*3600
            if not fresh and time.time()>=CATALOG_RETRY_AFTER:
                try:
                    payload,_=_http_bytes("https://files.mobilitydatabase.org/feeds_v2.csv",timeout=12,max_bytes=15_000_000)
                    first=next(csv.DictReader(io.StringIO(payload.decode("utf-8-sig"))),None)
                    if not first or not all(key in first for key in ("id","data_type","location.country_code")):raise ValueError("目录格式无效")
                    temp=cache.with_suffix(".tmp");temp.write_bytes(payload);temp.replace(cache)
                except (OSError,ValueError):
                    CATALOG_RETRY_AFTER=time.time()+15*60
                    if not cache.exists():raise
                    refresh_note="（在线更新暂不可用，继续使用已有目录）"
            elif not fresh:refresh_note="（使用已有目录，稍后自动重试更新）"
        with cache.open("r",encoding="utf-8-sig",newline="") as stream: rows=list(csv.DictReader(stream))
        city_key=canonical_city(city)
        city_terms={normalized(item) for item in place["terms"] if item}
        matches=[]
        for row in rows:
            row=corrected_catalog_row(row)
            allowed={code,"CN"} if code in ("HK","MO") else {code}
            if row.get("location.country_code","").upper() not in allowed or row.get("status","active") not in ("active",""):continue
            dtype=row.get("data_type","").lower()
            if dtype not in ("gtfs","gtfs_rt"): continue
            municipality=(row.get("location.municipality") or "").strip()
            subdivision=(row.get("location.subdivision_name") or "").strip()
            provider_name=normalized(f"{row.get('provider','')} {row.get('name','')}")
            municipality_l=normalized(municipality)
            source=_catalog_row_source(row,city)
            if not source["url"]:continue
            if is_sarajevo(code,city) and source['id']=='catalog-mdb-3427':
                # Livnobus is in Central Bosnia. Its catalog bbox stretches
                # across much of Europe and falsely overlaps Sarajevo.
                continue
            if code=='DE' and normalized(city) in ('frankfurt','frankfurt am main','法兰克福') and source['id']=='catalog-mdb-1172':
                # The VMT catalog bbox reaches Frankfurt, but its actual
                # stations are in Thuringia; it is not a Frankfurt feed.
                continue
            if city_key:
                def name_match(text):
                    return any((term in text if any(ord(c)>127 for c in term) else bool(re.search(r"(?<!\w)"+re.escape(term)+r"(?!\w)",text))) for term in city_terms)
                municipality_match=name_match(municipality_l)
                provider_match=name_match(provider_name)
                bbox_match=bbox_overlap(source.get("bbox"),place.get("bounds"))
                # Catalogs use different English names for the same province
                # (e.g. Lesser Poland / Lesser Poland Voivodeship). An exact
                # municipality match is stronger evidence than that wording.
                if place.get('subdivision') and normalized(subdivision)!=normalized(place['subdivision']) and not bbox_match and not municipality_match:
                    continue
                if city_key=="华盛顿":
                    # Avoid confusing Washington, D.C. with Washington State.
                    is_dc=("district of columbia" in subdivision.lower() or municipality_l in {"washington","washington, dc","washington, d.c."})
                    is_dc_operator=any(term in provider_name for term in ("wmata","dc circulator","dc streetcar","virginia railway express","fairfax connector","arlington transit","alexandria transit"))
                    city_match=is_dc or is_dc_operator or bbox_match
                else:
                    city_match=municipality_match or provider_match or bbox_match
                if not city_match:
                    continue
                source["match_basis"]="城市名称" if municipality_match else "运营机构名称" if provider_match else "覆盖范围相交"
            matches.append(source)
        # Keep static, downloadable feeds before realtime-only entries so the
        # first visible choices are immediately importable.
        def source_rank(item):
            name=f"{item['name']} {item['provider']}".lower()
            city_rank=0
            if city_key=="华盛顿":
                city_rank=0 if "wmata" in name else 1 if ("dc circulator" in name or "dc streetcar" in name) else 2 if any(term in name for term in ("virginia railway express","fairfax connector","arlington transit","alexandria transit")) else 3
            elif city_key=="纽约":
                city_rank=0 if any(term in name for term in ("mta","metro-north","long island rail road","path")) else 1
            bounds=item.get("bbox")
            coverage_area=(bounds[2]-bounds[0])*(bounds[3]-bounds[1]) if bounds and len(bounds)==4 else float("inf")
            return (item["kind"]!="gtfs", city_rank, coverage_area, not bool(item.get("url")), item["name"].lower())
        matches.sort(key=source_rank)
        return matches,f"Mobility Database：{len(rows)} 条目录记录，地区匹配 {len(matches)} 条{refresh_note}"
    except (OSError,urllib.error.URLError,TimeoutError,UnicodeError,ValueError) as exc:
        return [],"Mobility Database 目录暂不可用；其他目录和已缓存的数据仍可使用。"


def _http_bytes(url: str, timeout: int = 45, max_bytes: int = 80_000_000, headers: dict | None = None) -> tuple[bytes, dict]:
    request = urllib.request.Request(url, headers={"User-Agent":"TransitDataLab/1.0 (regional transit explorer)", **(headers or {})})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        payload = response.read(max_bytes + 1)
        if len(payload) > max_bytes:
            raise ValueError("数据包超过允许大小（80 MB）")
        return payload, dict(response.headers.items())


CITY_BACKGROUNDS = CityBackgrounds(DATA, WEB, read_boundary_url, _city_place, city_aliases)


_PARSER_FINGERPRINT = parser_fingerprint(Path(__file__).parent)

def _gtfs_lines(payload: bytes, source: dict, last_modified: str | None = None, region: dict | None = None) -> dict:
    place=region or {"country_code":source.get("country_code"),"city":source.get("city")}
    if isinstance(payload,Path):
        digest=hashlib.sha256()
        with payload.open('rb') as stream:
            while chunk:=stream.read(1024*1024):digest.update(chunk)
        sha256=digest.hexdigest()
    else:sha256=hashlib.sha256(payload).hexdigest()
    cache_key=import_key(sha256,source,place,_PARSER_FINGERPRINT)
    reused=cached_import(DATA.parent,cache_key)
    if reused:
        reused['imported_at']=iso(now())
        return reused
    cached_path=DATA/'source-cache'/'wienerlinien-network.json'
    def selected_region(result):
        result['source']=describe_vienna({**source,'last_modified':last_modified or '下载时未提供'})
        result['region'].update({key:value for key,value in place.items() if key in ('city','country_code','country') and value})
        result['imported_at']=iso(now())
        return result
    if is_vienna(source):
        try:
            cached=json.loads(cached_path.read_text(encoding='utf-8'))
            storage=cached['result']['timetable']['storage_file']
            if (cached.get('sha256')==sha256 and cached.get('version')==3 and cached.get('parser_fingerprint')==_PARSER_FINGERPRINT
                    and re.fullmatch(r'gtfs-[0-9a-f]{32}\.sqlite',storage)
                    and (DATA/'timetables'/storage).is_file()):
                return selected_region(cached['result'])
        except (OSError,ValueError,KeyError,TypeError):pass
    audit=ImportAudit(DATA,source,place);audit.sha256=sha256
    try:
        result=_parse_gtfs(payload,source,last_modified,region,audit)
        result['quality_report_id']=audit.finish()['id']
        result['import_cache_key']=cache_key
        if is_vienna(source):
            temp=cached_path.with_name('wienerlinien-'+audit.id+'.tmp')
            try:
                temp.write_text(json.dumps({'version':3,'parser_fingerprint':_PARSER_FINGERPRINT,'sha256':sha256,'result':result},ensure_ascii=False),encoding='utf-8');temp.replace(cached_path)
            except OSError:temp.unlink(missing_ok=True)
            result=selected_region(result)
        return result
    except (ValueError,KeyError,TypeError,OSError,zipfile.BadZipFile,UnicodeError) as exc:
        raise QualityImportError(str(exc),audit.finish('failed',str(exc))) from exc


def _parse_gtfs(payload,source,last_modified,region,audit):
    with zipfile.ZipFile(payload if isinstance(payload,Path) else io.BytesIO(payload)) as archive:
        names = {Path(name).name.lower(): name for name in archive.namelist()}
        audit.inventory=[{'name':member,'bytes':archive.getinfo(member).file_size,'read':False} for member in archive.namelist()]
        for name,member in names.items():
            duplicates=[item for item in archive.namelist() if Path(item).name.lower()==name]
            if len(duplicates)>1:audit.issue('duplicate_input_filename','同名文件冲突；仅读取最后一个文件',severity='ERROR',action='retained',table=name,details={'members':duplicates})
        read_files=set()
        for name in ('agency.txt','stops.txt','routes.txt','trips.txt','stop_times.txt'):
            if name not in names:audit.issue('missing_required_file','缺少导入所需文件',severity='ERROR',action='unavailable',category='missing_fields',table=name)
        if 'calendar.txt' not in names and 'calendar_dates.txt' not in names:audit.issue('missing_service_calendar','缺少运行日历；日期查询不可用',severity='ERROR',action='unavailable',category='missing_fields')
        def rows(name: str):
            read_files.add(name)
            audit.table(name)
            member = names.get(name)
            if not member:
                return
            for item in audit.inventory:
                if item['name']==member:item['read']=True
            with archive.open(member) as stream:
                reader=csv.DictReader(io.TextIOWrapper(stream, encoding="utf-8-sig", newline=""))
                fields=reader.fieldnames or []
                if not fields:audit.issue('empty_input_file','文件为空或无 CSV 表头',severity='ERROR',action='unavailable',table=name)
                if len(set(fields))!=len(fields):audit.issue('duplicate_csv_column','CSV 表头有重复列，后列覆盖前列',severity='ERROR',action='retained',table=name)
                for value in reader:
                    row=audit.observe(name,value,reader.line_num)
                    row.csv_invalid=None in value or any(v is None for v in value.values())
                    if row.csv_invalid:audit.issue('csv_column_mismatch','CSV 列数与表头不一致',row,severity='ERROR',action='retained')
                    yield row
        stops = {}
        for row in rows("stops.txt"):
            if not row.get('stop_id'):audit.drop(row,'missing_stop_id','缺少站点标识','missing_fields');continue
            if row['stop_id'] in stops:audit.drop(row,'duplicate_stop_id','重复站点标识；保留第一次有效记录','duplicate');continue
            if not finite_coordinates(row.get('stop_lat'),row.get('stop_lon')):
                audit.drop(row,'invalid_stop_coordinates','缺少或非法坐标；无法用于本项目绘图','missing_fields' if not row.get('stop_lat') or not row.get('stop_lon') else 'unmatched');continue
            if not row.get('stop_name'):audit.issue('missing_stop_name','缺少站名；使用站点标识显示',row,category='missing_fields')
            stops[row['stop_id']]={'id':row['stop_id'],'name':row.get('stop_name') or row['stop_id'],'lat':float(row['stop_lat']),'lon':float(row['stop_lon']),'parent_station':row.get('parent_station') or ''}
            audit.keep(row)
        route_rows={}
        for row in rows('routes.txt'):
            if not row.get('route_id'):audit.drop(row,'missing_route_id','缺少线路标识','missing_fields');continue
            audit.scope_name(row['route_id'],row.get('route_long_name') or row.get('route_short_name') or row['route_id'])
            if row['route_id'] in route_rows:audit.drop(row,'duplicate_route_id','重复线路标识；保留第一次有效记录','duplicate');continue
            if not row.get('route_long_name') and not row.get('route_short_name'):audit.issue('missing_route_name','线路缺少名称；使用标识显示',row,category='missing_fields')
            color=row.get('route_color') or ''
            if color and (len(color)!=6 or any(c not in '0123456789abcdefABCDEF' for c in color)):audit.issue('invalid_route_color','线路颜色无效；使用展示配色',row)
            route_rows[row['route_id']]=row;audit.keep(row)
        for route in route_rows.values():
            route.update(irish_route_style(source,route));route.update(vienna_route_style(source,route))
            route.update(canberra_route_style(source,route))
        translations={}
        for row in rows("translations.txt"):
            if (row.get("language") or '').lower() not in ("zh", "zh-cn", "zh-hans"):
                audit.ignore(row,'translation_language_not_used','本项目只使用中文译名；其他语言记录未使用');continue
            table,field=row.get("table_name"),row.get("field_name")
            original=row.get("field_value")
            if not original and table=="stops" and field=="stop_name":
                original=(stops.get(row.get("record_id")) or {}).get("name")
            if not original and table=="routes" and field in ("route_long_name","route_short_name"):
                original=(route_rows.get(row.get("record_id")) or {}).get(field)
            translated=clean_translation(row.get("translation", ""))
            if original and valid_translation(original,translated):translations[original]=translated;audit.keep(row)
            else:audit.drop(row,'unusable_translation','译名无法关联或不符合本项目中文译名要求','unmatched')
        disk=DiskTimetable(DATA) if archive.getinfo(names['stop_times.txt']).file_size>100_000_000 else None
        try:
            lines,timetable,routing_info=build_timetable(rows,stops,route_rows,audit,disk=disk)
        except BaseException:
            if disk is not None:disk.abort()
            raise
        if source.get('id') in CAIRO_FEEDS:
            source=describe_cairo_source(source,routing_info.get('service_start'),routing_info.get('service_end'))
        for line in lines:
            line['route_type']=route_rows.get(line.get('route_id'),{}).get('route_type')
            line['agency_id']=route_rows.get(line.get('route_id'),{}).get('agency_id')
        audit.inventory=[{'name':member,'bytes':archive.getinfo(member).file_size,'read':Path(member).name.lower() in read_files and names[Path(member).name.lower()]==member} for member in archive.namelist()]
        if not lines: raise ValueError("GTFS 包中没有可用的线路、站点和时刻表数据")
        latitudes=[float(station["lat"]) for line in lines for station in line["stations"]]
        longitudes=[float(station["lon"]) for line in lines for station in line["stations"]]
        default_bounds=[min(longitudes),min(latitudes),max(longitudes),max(latitudes)]
        region=region or {}
        city=canonical_city(region.get("city") or source.get("city") or "东京")
        code=region.get("country_code") or source.get("country_code") or country_code(region.get("country") or source.get("country") or "日本")
        country=region.get("country") or source.get("country") or display_country("",code) or "日本"
        # Directory extents are search hints and can contain incorrect geocodes.
        # Render and request backgrounds using the actual imported coordinates.
        bounds=default_bounds
        # Preserve Tokyo's wider metro-area view when a source has no catalog bbox.
        if code=="JP" and city=="东京" and not source.get("bbox") and not region.get("bounds"):
            bounds=[139.35,35.5,140.05,35.9]
        result={"region":{"country":country,"country_code":code,"city":city,"bounds":bounds},"source":{**describe_canberra_source(source),"last_modified":last_modified or "下载时未提供"},"lines":lines,"translations":translations,"timetable":timetable,"routing_info":routing_info,"imported_at":iso(now()),"data_capabilities":["线路","站点","静态时刻表","方向与支线","按出发时间查询"]+(["线路几何（GTFS shapes）"] if any(line.get('geometry_paths') for line in lines) else []),"realtime":{"available":False,"message":"按运行日历和静态班次查询，分别计算乘车、候车与换乘；未接入实时延误。"}}
        result=annotate_canberra_network(source,rows,result,audit)
        result=describe_seq_network(result)
        result=restore_curitiba_geometry(result,rows,DATA,audit)
        result=describe_sao_paulo_network(result)
        result=describe_sofia_network(result)
        result=describe_poznan_network(result)
        result=describe_copenhagen_network(result)
        result=describe_berlin_network(result)
        result=describe_cologne_network(result)
        result=describe_mannheim_network(result)
        result=describe_bordeaux_network(result)
        result=describe_dijon_network(result)
        result=describe_lille_network(result)
        result=describe_lyon_network(result)
        result=describe_marseille_network(result)
        result=describe_metz_network(result)
        result=describe_nantes_network(result)
        result=describe_strasbourg_network(result)
        result=describe_manila_network(result)
        result=describe_helsinki_network(result)
        result=describe_mikkeli_network(result)
        result=describe_oulu_network(result)
        result=describe_turku_network(result)
        result=describe_vaasa_network(result)
        result=describe_ottawa_network(result)
        result=describe_vancouver_network(result)
        result=describe_paris_network(result, DATA)
        result=describe_bogota_network(result,DATA)
        result=describe_amiens_network(result)
        result=describe_hamburg_network(result)
        result=describe_skopje_network(result)
        result=describe_brussels_network(result)
        result=describe_antwerp_network(result)
        result=describe_arlon_network(result)
        result=describe_reykjavik_network(result)
        result=describe_bermuda_network(result)
        for item in audit.inventory:
            if Path(item['name']).name.lower() in read_files:item['read']=True
        return result


def load_region(city_id: str | None = None) -> dict | None:
    try:
        region=CITY_STORE.load(city_id)
        if not isinstance(region,dict): return None
        region['source']=describe_canberra_source(describe_vienna(describe_estonian_source(describe_irish_source(region.get('source') or {}))))
        region=describe_seq_network(region)
        region=describe_curitiba_network(region)
        region=describe_sao_paulo_network(region)
        region=describe_sofia_network(region)
        region=describe_poznan_network(region)
        region=describe_copenhagen_network(region)
        region=describe_berlin_network(region)
        region=describe_cologne_network(region)
        region=describe_mannheim_network(region)
        region=describe_bordeaux_network(region)
        region=describe_dijon_network(region)
        region=describe_lille_network(region)
        region=describe_lyon_network(region)
        region=describe_marseille_network(region)
        region=describe_metz_network(region)
        region=describe_nantes_network(region)
        region=describe_strasbourg_network(region)
        region=describe_manila_network(region)
        region=describe_helsinki_network(region)
        region=describe_mikkeli_network(region)
        region=describe_oulu_network(region)
        region=describe_turku_network(region)
        region=describe_vaasa_network(region)
        region=describe_ottawa_network(region)
        region=describe_vancouver_network(region)
        region=describe_paris_network(region, DATA)
        region=describe_bogota_network(region,DATA)
        region=describe_amiens_network(region)
        region=describe_hamburg_network(region)
        region=describe_skopje_network(region)
        region=describe_brussels_network(region)
        region=describe_antwerp_network(region)
        region=describe_arlon_network(region,strict=False)
        region=describe_reykjavik_network(region)
        region=describe_bermuda_network(region)
        metadata=region.get('region') or {}
        code=metadata.get('country_code')
        if not metadata.get('selected_city_bounds'):
            name=normalized(metadata.get('directory_city') or metadata.get('city') or '')
            # Older saved cities get a local viewport hint too, without
            # reimporting the feed or depending on a boundary service response.
            bounds=next((bounds for city,(country,aliases,bounds) in region_city_profiles().items()
                         if country==code and name in {normalized(value) for value in (city,*aliases)}),None)
            if not bounds:
                bounds=next((city['bounds'] for city in capital_city_queries(code)
                             if name in {normalized(value) for value in (city['name'],*city['aliases'])}),None)
            if bounds:
                metadata={**metadata,'selected_city_bounds':bounds}
                region['region']=metadata
        if code in CHINA_REGION_GROUPS:
            region['region']={**metadata,'country':display_country('',code),
                              'selection_country_code':'CN','region_group':CHINA_REGION_GROUPS[code]}
        translations=region.get("translations")
        if isinstance(translations,dict):
            region["translations"]={k:clean_translation(v) for k,v in translations.items() if valid_translation(k,clean_translation(v))}
        else: region["translations"]={}
        if region.get('source',{}).get('kind')=='osm':
            return describe_network(region,cached_osm_tags(DATA,region['source']['id']))
        return describe_network(region)
    except (OSError,json.JSONDecodeError): return None


def public_region(region: dict) -> dict:
    region=antwerp_public_view(region)
    region=arlon_public_view(region)
    # Trip tables stay on the server; maps receive only patterns and capabilities.
    return {key:value for key,value in region.items() if key!="timetable"}


def journey_query(body: dict) -> dict:
    city_id=str(body.get("city_id") or selected_home_id())
    if city_id=="beijing":
        with DB_LOCK,connect() as db:network={"lines":line_data(db),"source":{"kind":"demo"}}
    else:
        network=load_region(city_id)
        if not network:raise ValueError("所选城市不存在")
    origin=body.get("origin") or {};destination=body.get("destination") or {}
    if not isinstance(origin,dict) or not isinstance(destination,dict):raise ValueError("起点和终点必须是站点对象")
    refs={(line['id'],station['id']) for line in network['lines'] for station in line['stations'] if not station.get('is_shape_point')}
    for item in (origin,destination):
        if (item.get('line_id'),item.get('station_id')) not in refs:raise ValueError("起点或终点站不属于所选城市")
    return calculate_journey(network,origin,destination,str(body.get("depart_at") or ""))


def home_region_choice(body):
    if body.get('region_id'):
        return str(body['region_id'])
    country=str(body.get('country',''))
    identifier=str(body.get('city_choice',''))
    choice=next((item for item in available_region_cities(country)['cities'] if choice_matches(item,identifier)),None)
    if not choice:raise ValueError('请先选择国家和城市')
    region={'country_code':choice['country_code'],'country':display_country('',choice['country_code']),
            'city':choice['name'],'directory_city':choice['name'],'city_choice':choice['id'],
            'selection_country_code':country_code(country),'bounds':choice['bounds'],
            'selected_city_bounds':choice['bounds'],'subdivision':choice['subdivision']}
    network={'region':region,'source':{'id':'no-source','kind':'none','name':'尚未选择数据源','auth_required':False},
             'lines':[],'translations':{},'imported_at':iso(now())}
    identifier=CITY_STORE.identifier(network)
    if not CITY_STORE.load(identifier):CITY_STORE.save(network)
    return identifier


def selected_home_id() -> str:
    with DB_LOCK,connect() as db:choice=setting(db,"home_region","beijing")
    if choice=="active":choice=CITY_STORE.latest_id() or "beijing"
    return choice if choice=="beijing" or CITY_STORE.load(choice) else "beijing"


def home_city_options() -> list[dict]:
    entries=CITY_STORE.list()
    names={entry['name']:sum(other['name']==entry['name'] for other in entries) for entry in entries}
    for entry in entries:
        code=entry.get('country_code')
        if code in CHINA_REGION_GROUPS:
            entry.update(country=display_country('',code),selection_country_code='CN',region_group=CHINA_REGION_GROUPS[code])
        if entry["name"]=="北京":entry["name"]="北京（已导入）"
        elif names[entry['name']]>1:entry["name"]+=f" · {entry.get('country') or entry['country_code']}"
    return [{"id":"beijing","name":"北京","builtin":True},*entries]


def update_saved_city(city_id: str, api_key: str = "") -> dict:
    with REGION_LOCK:update_lock=CITY_UPDATE_LOCKS.setdefault(city_id,threading.Lock())
    if not update_lock.acquire(blocking=False):raise ValueError("该城市正在更新，请稍后再试")
    try:return _update_saved_city(city_id,api_key)
    finally:update_lock.release()


def _update_saved_city(city_id: str, api_key: str = "") -> dict:
    region=load_region(city_id)
    if not region:raise ValueError("未找到该已保存城市")
    CITY_STORE.record_attempt(city_id)
    try:
        return select_region_source(region["source"]["id"],api_key,region["region"]["country_code"],region["region"]["city"],city_id=city_id,make_latest=False,force_refresh=True,expected_imported_at=region.get('imported_at'),city_choice=region['region'].get('city_choice',''))
    except Exception as exc:
        CITY_STORE.record_attempt(city_id,str(exc))
        raise


def refresh_saved_cities() -> None:
    if not CITY_REFRESH_LOCK.acquire(blocking=False):return
    try:
        for entry in CITY_STORE.list():
            if entry.get("source_kind") not in ("gtfs","openmetro") or entry.get("auth_required"):continue
            try:
                updated=datetime.fromisoformat(entry.get("updated_at","").replace("Z","+00:00"))
                current=datetime.now(timezone.utc)
                if current-updated.astimezone(timezone.utc)<timedelta(hours=24):continue
                attempt=entry.get("last_update_attempt")
                if attempt and current-datetime.fromisoformat(attempt).astimezone(timezone.utc)<timedelta(hours=1):continue
                update_saved_city(entry["id"])
            except Exception as exc:
                with DB_LOCK,connect() as db:add_issue(db,"source_error",f"{entry['name']}自动更新失败：{exc}",entry.get("source_name",""))
    finally:CITY_REFRESH_LOCK.release()


def region_quality_record(network: dict) -> dict:
    if network.get('quality_report_id'):
        report=read_report(DATA,network['quality_report_id'])
        return {'time':network.get('imported_at'),'source':network.get('source',{}).get('id'),'quality_basis':'raw_import_records','all':health_counts(report['totals']),'lines':{key:health_counts(report_stats(report,key)) for key in report['scopes']}}
    line_stats={}
    for line in network.get("lines",[]):
        stations=line.get("stations",[]);attempted=len(stations)
        named=sum(bool(s.get("id") and s.get("name")) for s in stations)
        located=sum(bool(s.get("id") and s.get("name") and s.get("lat") is not None and s.get("lon") is not None) for s in stations)
        line_stats[line["id"]]={"attempted":attempted,"accepted":located,"missing_fields":attempted-named,"unmatched":named-located}
    return {"time":network.get("imported_at"),"source":network.get("source",{}).get("id"),"lines":line_stats}


def _protobuf_fields(data: bytes) -> list[tuple[int,int,object]]:
    fields=[]; i=0
    def varint(pos):
        value=shift=0
        while pos<len(data):
            byte=data[pos];pos+=1;value|=(byte&127)<<shift
            if byte<128:return value,pos
            shift+=7
            if shift>70:break
        raise ValueError("GTFS Realtime protobuf 格式错误")
    while i<len(data):
        key,i=varint(i); number,wire=key>>3,key&7
        if wire==0: value,i=varint(i)
        elif wire==1: value=data[i:i+8];i+=8
        elif wire==2:
            size,i=varint(i);value=data[i:i+size];i+=size
        elif wire==5: value=data[i:i+4];i+=4
        else: raise ValueError("GTFS Realtime 含不支持的 protobuf 字段")
        fields.append((number,wire,value))
    return fields


def parse_gtfs_realtime(payload: bytes) -> dict:
    answer={"vehicles":[],"arrivals":[],"feed_timestamp":None}
    for number,wire,value in _protobuf_fields(payload):
        if number==1 and wire==2:
            for field,_,item in _protobuf_fields(value):
                if field==3: answer["feed_timestamp"]=item
        elif number==2 and wire==2:
            entity={}
            for field,_,item in _protobuf_fields(value):
                if field==1: entity["id"]=item.decode("utf-8","replace")
                if field==4:
                    vehicle={}
                    for vn,_,vitem in _protobuf_fields(item):
                        if vn==1:
                            for tn,_,titem in _protobuf_fields(vitem):
                                if tn==1: vehicle["trip_id"]=titem.decode("utf-8","replace")
                        elif vn==2:
                            for xn,_,xitem in _protobuf_fields(vitem):
                                if xn==1: vehicle["vehicle_id"]=xitem.decode("utf-8","replace")
                                elif xn==2: vehicle["label"]=xitem.decode("utf-8","replace")
                        elif vn==3:
                            position={}
                            for pn,_,pitem in _protobuf_fields(vitem):
                                if pn in (1,2) and len(pitem)==4: position["lat" if pn==1 else "lon"]=__import__("struct").unpack("<f",pitem)[0]
                            vehicle["position"]=position
                        elif vn==5: vehicle["stop_id"]=vitem.decode("utf-8","replace")
                        elif vn==7: vehicle["timestamp"]=int(vitem)
                    if vehicle: entity["vehicle"]=vehicle
                elif field==3:
                    trip_update={}
                    for un,_,uitem in _protobuf_fields(item):
                        if un==1:
                            for tn,_,titem in _protobuf_fields(uitem):
                                if tn==1: trip_update["trip_id"]=titem.decode("utf-8","replace")
                        elif un==2:
                            stop_update={}
                            for sn,_,sitem in _protobuf_fields(uitem):
                                if sn==4: stop_update["stop_id"]=sitem.decode("utf-8","replace")
                                elif sn in (2,3):
                                    for en,_,eitem in _protobuf_fields(sitem):
                                        if en==2: stop_update["arrival_timestamp"]=int(eitem)
                            if stop_update: trip_update.setdefault("stops",[]).append(stop_update)
                    if trip_update: entity["trip_update"]=trip_update
            if entity.get("vehicle"): answer["vehicles"].append(entity)
            if entity.get("trip_update"): answer["arrivals"].append(entity)
    answer["fetched_at"]=iso(now())
    return answer


def download_source(source: dict, api_key: str = "", *, force_refresh: bool = False, **options) -> tuple[bytes, dict]:
    if source.get('id')=='rotterdam-ret-gtfs':return download_rotterdam(DATA,force_refresh)
    if source.get('id')=='amsterdam-gvb-gtfs':return download_amsterdam(DATA,force_refresh)
    if is_arlon_tec(source):return download_arlon_tec(source,DATA,force_refresh)
    if is_delijn_city(source):return download_city_trams(source,DATA,force_refresh)
    source=describe_brussels_source(source)
    source=describe_hamburg_source(source)
    if not force_refresh:
        cached=cached_vancouver_payload(source,DATA)
        if cached:return cached
        if source.get('id')==HAMBURG_SOURCE_ID:
            cached=cached_hamburg_payload(DATA)
            if cached:
                source['download_used']=cached[1].get('X-Source-URL','')
                return cached
        cached=cached_brussels_payload(source,DATA)
        if cached:return cached
    source=describe_canberra_source(source)
    if is_vienna(source):return download_vienna(DATA,force_refresh)
    if source.get('country_code')=='CO' and source.get('id') in ('catalog-mdb-3358', 'atlas-f-d2g6-transmilenio~troncal~transmilenio~alimentadores~transmile'):
        return download_large_feed(source,DATA,force_refresh)
    cairo_feed=source.get('id') in CAIRO_FEEDS
    if cairo_feed and not force_refresh:
        cached=cached_cairo_payload(source,DATA)
        if cached:return cached
    urls=list(dict.fromkeys(source.get("download_urls") or [source.get("url")]))
    last_error=None
    for url in urls:
        if not url:continue
        headers={}
        if source.get("auth_required"):
            if not api_key:raise ValueError("该数据源需要运营机构提供的访问密钥。")
            parameter=source.get("api_key_parameter") or "key"
            if source.get("auth_mode")=="basic_auth":headers['Authorization']=canberra_authorization(api_key)
            elif source.get("auth_mode")=="header":headers[parameter]=api_key
            elif source.get("auth_mode") in (None,"query_param"):
                parsed=urllib.parse.urlsplit(url)
                query=[(k,v) for k,v in urllib.parse.parse_qsl(parsed.query) if k!=parameter]
                query.append((parameter,api_key))
                url=urllib.parse.urlunsplit(parsed._replace(query=urllib.parse.urlencode(query)))
            else:raise ValueError("该源使用特殊认证方式，请选择其他源。")
        try:
            payload,response_headers=_http_bytes(url,headers=headers,**options)
            if source.get('kind')=='gtfs' and not zipfile.is_zipfile(io.BytesIO(payload)):
                last_error=ValueError('目录地址未返回 GTFS ZIP，链接可能已失效或返回网页；原地图已保留，请选择其他数据源。')
                continue
            if cairo_feed:
                try:cache_cairo_payload(source,payload,response_headers,DATA,url)
                except OSError:pass  # A cache write failure must not prevent a valid import.
            if source.get('id')=='catalog-mdb-1088':
                try:cache_brussels_payload(DATA,payload,response_headers,url)
                except OSError:pass
            if source.get('id')==HAMBURG_SOURCE_ID:
                source['download_used']=url
                try:cache_hamburg_payload(DATA,payload,response_headers,url)
                except OSError:pass
                response_headers={**response_headers,'X-Source-URL':url}
            return payload,response_headers
        except (OSError,ValueError,zipfile.BadZipFile) as exc:last_error=exc
    if cairo_feed and not force_refresh:
        cached=cached_cairo_payload(source,DATA,allow_stale=True)
        if cached:
            source['cache_note']=' 下载暂不可用，使用上次成功下载的本地数据包。'
            return cached
    # Avoid exposing credentials from exception URLs.
    detail=f"HTTP {last_error.code}" if isinstance(last_error,urllib.error.HTTPError) else type(last_error).__name__
    if isinstance(last_error,ValueError) and str(last_error).startswith('目录地址未返回 GTFS ZIP'):raise last_error
    raise ValueError(f"数据源下载失败（{detail}）；已尝试目录中的下载地址，请选择其他数据源。")


def get_realtime(source_id: str, api_key: str = "") -> dict:
    source=atlas_source(source_id,DATA) if source_id.startswith("atlas-") else None
    if source_id.startswith("catalog-"):
        with (DATA/"feeds_v2.csv").open("r",encoding="utf-8-sig",newline="") as stream:
            row=next((r for r in csv.DictReader(stream) if "catalog-"+r.get("id","")==source_id),None)
        if row:source=_catalog_row_source(row,"")
    if not source or source["kind"]!="gtfs_rt":raise ValueError("目录中未找到该 GTFS Realtime 源")
    payload,_=download_source(source,api_key,timeout=25,max_bytes=15_000_000)
    result=parse_gtfs_realtime(payload)
    result["source_name"]=describe_canberra_source(source)["name"]
    result["feed_timestamp"]=int(result["feed_timestamp"]) if result.get("feed_timestamp") else None
    return result


TOKYO_NAME_TRANSLATIONS = {
    "銀座線":"银座线", "丸ノ内線":"丸之内线", "日比谷線":"日比谷线",
    "東西線":"东西线", "千代田線":"千代田线", "有楽町線":"有乐町线",
    "半蔵門線":"半藏门线", "南北線":"南北线", "副都心線":"副都心线",
    "浅草線":"浅草线", "三田線":"三田线", "新宿線":"新宿线", "大江戸線":"大江户线",
    "都営浅草線":"都营浅草线", "都営三田線":"都营三田线", "都営新宿線":"都营新宿线",
    "都営大江戸線":"都营大江户线", "日暮里・舎人ライナー":"日暮里－舍人线",
    "都電荒川線":"都电荒川线", "東京さくらトラム":"东京樱花有轨电车",
    "東京":"东京", "浅草橋":"浅草桥", "蔵前":"藏前", "日本橋":"日本桥",
    "東銀座":"东银座", "新橋":"新桥", "高輪台":"高轮台", "泉岳寺":"泉岳寺",
    "西馬込":"西马込", "馬込":"马込", "押上（スカイツリー前）":"押上（晴空塔前）",
    "とうきょうスカイツリー":"东京晴空塔", "羽田空港":"羽田机场", "成田空港":"成田机场",
    "お台場海浜公園":"台场海滨公园", "台場":"台场", "豊洲":"丰洲", "渋谷":"涩谷",
    "池袋":"池袋", "新宿":"新宿", "上野":"上野", "品川":"品川", "浅草":"浅草",
}


def clean_translation(value: object) -> str:
    if not isinstance(value,str): return ""
    # Some service responses contain literal Unicode escapes inside JSON strings.
    value=re.sub(r"\\u([0-9a-fA-F]{4})",lambda match:chr(int(match.group(1),16)),value)
    value=value.encode("utf-16",errors="surrogatepass").decode("utf-16",errors="replace")
    return re.sub(r"<[^>]*>","",html.unescape(value)).strip()


def valid_translation(original: str, value: object) -> bool:
    if not isinstance(value, str) or not value.strip() or len(value) > 600: return False
    if re.search(r"MYMEMORY WARNING|QUOTA|LIMIT EXCEEDED|INVALID LANGUAGE|QUERY LENGTH|ACCESS DENIED|TOO MANY REQUESTS", value, re.I): return False
    # Do not cache provider warnings or untranslated Latin/Japanese kana names as Chinese.
    return bool(re.search(r"[\u3400-\u9fff]", value)) and not bool(re.search(r"[\u3040-\u30ff]", value))


class TranslationNoResult(ValueError):
    """The service is reachable but did not translate this particular name."""


def _translate_remote(text: str, lang: str) -> str:
    if text.isascii() and lang in ("ja","ko","zh","zh-CN","zh-TW","th","ru","ar"):
        lang="en"
    query=urllib.parse.urlencode({"q":text,"langpair":f"{lang}|zh-CN"})
    payload,_=_http_bytes("https://api.mymemory.translated.net/get?"+query,timeout=6,max_bytes=300_000)
    response=json.loads(payload.decode("utf-8"))
    if not isinstance(response,dict) or str(response.get("responseStatus", "")) != "200" or response.get("quotaFinished"):
        raise ValueError("MyMemory 达到额度或拒绝了翻译请求")
    data=response.get("responseData")
    translated=clean_translation(data.get("translatedText","") if isinstance(data,dict) else "")
    if not valid_translation(text,translated): raise TranslationNoResult("服务未返回可用的中文译名")
    return translated


def translate_names(texts: list, source_lang: str = "", source_id: str = "", imported_at: str = "", city_id: str = "") -> dict:
    region=load_region(city_id or None) or {}
    city_id=region.get("city_id","")
    identity=(region.get("source",{}).get("id"),region.get("imported_at"))
    if (source_id and source_id != identity[0]) or (imported_at and imported_at != identity[1]):
        raise ValueError("地区数据源已切换，请重新翻译当前数据源")
    lang=source_lang or TRANSLATION_LANGS.get((region.get("region") or {}).get("country_code",""),"en")
    if not re.fullmatch(r"[a-zA-Z-]{2,12}",lang): raise ValueError("源语言代码无效")
    clean=list(dict.fromkeys(text.strip() for text in texts if isinstance(text,str) and text.strip()))
    if not clean or len(clean)>100: raise ValueError("每次最多翻译 100 个不同的线路或站名")
    cache_path=DATA/"translation_cache.json"
    cache_key=f"{lang}|zh-CN"
    with TRANSLATE_LOCK:
        try: cache=json.loads(cache_path.read_text(encoding="utf-8"))
        except (OSError,json.JSONDecodeError): cache={}
        if not isinstance(cache,dict): cache={}
        cached=cache.get(cache_key,{})
        if not isinstance(cached,dict): cached={}
        region_cache=region.get("translations") or {}
        mapping={}
        for text in clean:
            for candidate in (region_cache.get(text),cached.get(text)):
                value=clean_translation(candidate)
                if valid_translation(text,value): mapping[text]=value;break
    local={}
    skipped=[]
    for text in clean:
        if lang == "ja" and text in TOKYO_NAME_TRANSLATIONS:
            local[text]=TOKYO_NAME_TRANSLATIONS[text]
        elif (lang.lower() in ("zh","zh-cn") and valid_translation(text,text)) or re.fullmatch(r"(?:[A-Z]?[0-9]{1,4}|[A-Z]{1,3})",text):
            skipped.append(text)
    mapping.update(local)
    needed=[text for text in clean if text not in mapping and text not in skipped]
    errors={};results={};providers=set()
    # Probe once before starting workers: an unavailable service must not cause
    # hundreds of serial timeouts when the user translates a whole network.
    remote=[text for text in needed if len(text.encode("utf-8")) <= 500]
    for text in needed:
        if text not in remote: errors[text]="名称超过翻译服务的长度限制"
    chosen=None
    if remote:
        try:
            results[remote[0]]=_translate_remote(remote[0],lang)
            chosen="MyMemory";providers.add(chosen)
        except TranslationNoResult:
            chosen="MyMemory";providers.add(chosen)
            errors[remote[0]]="该专名暂未获得中文译名，保留原文"
        except (OSError,ValueError,TypeError,urllib.error.URLError,TimeoutError): pass
        if chosen:
            with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
                futures={pool.submit(_translate_remote,text,lang):text for text in remote[1:]}
                for future in concurrent.futures.as_completed(futures):
                    text=futures[future]
                    try: results[text]=future.result()
                    except (OSError,ValueError,TypeError,urllib.error.URLError,TimeoutError): errors[text]="在线服务未返回中文译名，请稍后重试"
        else:
            errors.update({text:"在线翻译暂不可用或额度已用完，请稍后重试" for text in remote})
    mapping.update(results)
    if mapping:
        with TRANSLATE_LOCK:
            # Reload before merging so simultaneous batches cannot erase each other.
            try: latest=json.loads(cache_path.read_text(encoding="utf-8"))
            except (OSError,json.JSONDecodeError): latest={}
            if not isinstance(latest,dict): latest={}
            bucket=latest.get(cache_key)
            if not isinstance(bucket,dict): bucket={}
            latest[cache_key]={**{k:clean_translation(v) for k,v in bucket.items() if valid_translation(k,clean_translation(v))},**mapping}
            temp=cache_path.with_suffix(".tmp")
            temp.write_text(json.dumps(latest,ensure_ascii=False),encoding="utf-8");temp.replace(cache_path)
        with REGION_LOCK:
            current=load_region(city_id)
            if current and (current.get("source",{}).get("id"),current.get("imported_at")) == identity:
                current["translations"]={**{k:clean_translation(v) for k,v in (current.get("translations") or {}).items() if valid_translation(k,clean_translation(v))},**mapping}
                CITY_STORE.save(current,make_latest=False,require_existing=True)
    return {"translations":mapping,"source_language":lang,"target_language":"zh-CN","translated":sum(mapping.get(t,t)!=t for t in clean),"resolved":len(mapping)+len(skipped),"requested":len(clean),"failed":list(errors),"skipped":skipped,"errors":errors,"provider":", ".join(sorted(providers)) or "本地译名/缓存","unavailable":bool(remote and not chosen),"note":"已保存可用译名；未翻译的名称保留原文，可重试。"}


def region_city_profiles():
    profiles=dict(CITY_PROFILES)
    extra={'US':['华盛顿','纽约','洛杉矶','旧金山','芝加哥','波士顿','西雅图'],'GB':['伦敦'],
           'FR':['巴黎'],'SG':['新加坡'],'KR':['首尔'],'AU':['悉尼','墨尔本'],'CA':['多伦多','温哥华']}
    for code, names in extra.items():
        for name in names:profiles[name]=(code, list(CITY_ALIASES[name]), CITY_BOUNDS[name])
    return profiles


def available_region_cities(country: str) -> dict:
    if not country.strip():
        try:
            with (DATA/'feeds_v2.csv').open(encoding='utf-8-sig',newline='') as stream:
                rows=list(csv.DictReader(stream))
        except (OSError,UnicodeError):rows=[]
        return {'countries': country_choices(rows,region_city_profiles(),CITY_ALIASES,COUNTRIES),
                'message':'国家列表来自可选城市目录与已配置的地区查询；实际数据覆盖以所选数据源为准。'}
    code=country_code(country)
    if not code:
        raise ValueError('无法识别国家，请从国家 / 地区列表重新选择。')
    # Reuse the existing catalog refresh and offline fallback policy.
    _, note=catalog_sources(country, '', {'terms': [], 'bounds': None})
    path=DATA/'feeds_v2.csv'
    stamp=path.stat().st_mtime_ns if path.exists() else 0
    with CATALOG_LOCK:
        cached=CITY_CHOICES_CACHE.get(code)
        if cached and cached['stamp']==stamp:
            choices=cached['cities']
        else:
            try:
                with path.open(encoding='utf-8-sig',newline='') as stream:rows=list(csv.DictReader(stream))
            except (OSError,UnicodeError):rows=[]
            choices=city_choices(code,rows,region_city_profiles(),CITY_ALIASES)
            CITY_CHOICES_CACHE[code]={'stamp':stamp,'cities':choices}
    choices=[{**item,'bounds':ANTWERP_BOUNDS[:]} if is_antwerp(code,item['name']) else item for item in choices]
    choices=[{**item,'bounds':ARLON_BOUNDS[:]} if is_arlon(code,item['name']) else item for item in choices]
    return {'country_code':code,'country':display_country(country,code),'cities':choices,
            'message':f'可选择 {len(choices)} 个城市 / 地区。列表来自公共目录和城市查询配置，实际覆盖及可用性以所选数据源为准。',
            'catalog_note':note}


def search_region(country: str, city: str, city_choice: str = '') -> dict:
    city_input=(city or "").strip();city_key=canonical_city(city_input)
    code=country_code(country)
    if not code or not city_key:
        return {"region":{"country":country.strip(),"country_code":code or "未识别","city":city_input},"sources":[],"catalog":"请输入国家与城市；国家可使用常用中英文名称或 ISO 两位代码。"}
    if city_choice:
        entry=next((entry for entry in available_region_cities(country)['cities'] if choice_matches(entry,city_choice)),None)
        if entry:city_choice=entry['id']
        if not entry:raise ValueError('城市选择已失效，请重新加载该国家的城市列表。')
        city_input=city_key=entry['name']
        code=entry['country_code'];country=code
        place={'bounds':entry['bounds'],'terms':entry['aliases'],'subdivision':entry['subdivision'],
               'boundary':'城市搜索范围（近似）' if entry['profile'] else '目录城市 / 地区的覆盖范围；实际覆盖以数据源为准'}
    else:
        place=_city_place(country,city_input)
    catalog,description=catalog_sources(country,city_input,place)
    atlas,atlas_note=atlas_sources(code,city_key,place,DATA,catalog)
    sources=[]
    metro=openmetro_source(code,city_key,DATA)
    if metro:sources.append(metro)
    if code=="JP" and city_key=="东京":
        for item in TOKYO_SOURCES:
            if item["kind"]=="osm":continue
            source={**item,"country_code":code,"city":city_key,"registries":["ODPT 官方目录"],"match_basis":"城市专用数据源","featured":True}
            if source["auth_required"]:source.update(auth_mode="query_param",api_key_parameter="acl:consumerKey")
            sources.append(source)
    cairo=cairo_sources(code,city_key,DATA)
    sources=[describe_sao_paulo_source(describe_curitiba_source(describe_seq_source(describe_canberra_source(describe_vienna(describe_estonian_source(describe_irish_source(source))))))) for source in merge_sources([describe_canberra_source(item) for item in [*sources,*cairo,*catalog,*atlas]])
             if estonian_source_matches(source,code,city_key) and canberra_source_matches(source,code,city_key)]
    sources=[describe_sofia_source(item) for item in sources]
    if is_amiens(code,city_key):
        sources=[describe_amiens_source(item) for item in sources
                 if item.get('id') != 'catalog-tdg-82277']
    sources=[describe_poznan_source(item) for item in sources]
    sources=[describe_copenhagen_source(item) for item in sources]
    if code=='DE' and normalized(city_key) in ('cologne','köln','koeln','科隆'):
        sources=[describe_cologne_source(item) for item in sources]
    if code=='DE' and normalized(city_key) in ('mannheim','曼海姆'):
        sources=[describe_mannheim_source(item) for item in sources]
    if code=='FR' and normalized(city_key) in ('bordeaux','波尔多'):
        sources=[describe_bordeaux_source(item) for item in sources]
    if is_dijon(code,city_key):
        sources=[describe_dijon_source(item) for item in sources]
    if is_lille(code,city_key):
        sources=[describe_lille_source(item) for item in sources]
    if is_lyon(code,city_key):
        sources=[describe_lyon_source(item) for item in sources]
    if is_marseille(code,city_key):
        sources=[describe_marseille_source(item) for item in sources]
    if is_metz(code,city_key):
        sources=[describe_metz_source(item) for item in sources]
    if is_nantes(code,city_key):
        sources=[describe_nantes_source(item) for item in sources]
    if is_strasbourg(code,city_key):
        sources=[describe_strasbourg_source(item) for item in sources]
    if is_manila(code,city_key):
        sources=[describe_manila_source(item) for item in sources]
    if is_helsinki(code,city_key):
        sources=[describe_helsinki_source(item) for item in sources]
    if code=='FI' and city_key.split(' · ')[0].casefold() in ('mikkeli','st. michel','s:t michel'):
        sources=[describe_mikkeli_source(item) for item in sources]
    if code=='FI' and city_key.split(' · ')[0].casefold()=='oulu':
        sources=[describe_oulu_source(item) for item in sources]
    if code=='FI' and city_key.split(' · ')[0].casefold()=='turku':
        sources=[describe_turku_source(item) for item in sources]
    if code=='FI' and city_key.split(' · ')[0].casefold() in ('vaasa','vasa'):
        sources=[describe_vaasa_source(item) for item in sources]
    sources=[describe_hamburg_source(item) for item in sources]
    sources=[describe_skopje_source(item) for item in sources]
    sources=[describe_brussels_source(item) for item in sources]
    sources=[describe_antwerp_source(item) for item in sources]
    sources=[describe_arlon_source(item) for item in sources if arlon_allowed_source(item,code,city_key)]
    curated_arlon=arlon_sources(code,city_key)
    if curated_arlon:
        sources=[*curated_arlon,*(item for item in sources if item['id'] not in ('catalog-mdb-1212','catalog-mdb-1868'))]
    sarajevo=sarajevo_sources(code,city_key)
    if sarajevo:
        sources=[*sarajevo,*(item for item in sources if item['id']!='catalog-mdb-3427')]
    curated_antwerp=antwerp_sources(code,city_key)
    if curated_antwerp:
        curated_ids={item['id'] for item in curated_antwerp}
        sources=[*curated_antwerp,*(item for item in sources if item['id'] not in curated_ids)]
    if any(item['id']=='catalog-mdb-684' and is_delijn_city(item) for item in sources):
        sources=[item for item in sources if not (item['id']=='catalog-mdb-1869' and is_delijn_city(item))]
    curated_brussels=brussels_sources(code,city_key)
    if curated_brussels:
        curated_ids={item['id'] for item in curated_brussels}
        sources=[*curated_brussels,*(item for item in sources if item['id'] not in curated_ids)]
    for item in sources:
        if item.get('id')=='catalog-mdb-1329' and 'weblink=18511ae7285412ca93169260c239d119' in item.get('url',''):
            item['coverage_warning']='此目录的旧 GTFS 下载链接已失效（2026-10-13 核查），可能无法导入；OSM 轨道源不包含城市公交全网。'
    if is_rotterdam_transit(code,city_key):
        sources=[rotterdam_source(),*(item for item in sources if item['id'] not in ('atlas-f-u-nl','catalog-mdb-1077'))]
    if is_amsterdam(code,city_key):
        sources=[amsterdam_source(),*(item for item in sources if item['id'] not in ('atlas-f-u-nl','catalog-mdb-1077'))]
    sources.extend(seoul_sources(code,city_key))
    sources.extend(tegucigalpa_sources(code,city_key))
    sources=[describe_ottawa_source(item) for item in sources]
    sources=[describe_vancouver_source(item) for item in sources]
    # Keep all regional choices and group downloadable static sources before realtime.
    sources.sort(key=lambda item:(item["kind"]=="gtfs_rt",not item.get("featured",False)))
    slug=re.sub(r"[^a-z0-9]+","-",city_key.lower()).strip("-")[:36] or city_key.encode("utf-8").hex()[:36]
    if city_choice and not entry['profile']:slug+='-'+city_choice[:8]
    urban=urban_rail_source(code,city_key,place.get('bounds'))
    if urban:sources.insert(0,urban)
    public=brasilia_public_sources(code,city_key)
    sources.extend(sorted(public,key=lambda item:item.get('mode')!=3))
    minsk=minsk_sources(code,city_key)
    sources.extend(minsk)
    zhlobin=zhlobin_sources(code,city_key)
    sources.extend(zhlobin)
    sucre=sucre_sources(code,city_key)
    sources.extend(sucre)
    generic={"id":f"osm-{code.lower()}-{slug}","name":"OpenStreetMap · 轨道线路（含铁路）","provider":"OpenStreetMap 社区","coverage":f"{city_key}行政区及周边；实际覆盖以线路关系为准","updated":"查询时获取；24 小时缓存","types":["地铁 / 电车 / 铁路几何","站点/线路关系（不含时刻表）"],"license":"ODbL","auth_required":False,"kind":"osm","url":None,"rt":None,"country":display_country(country,code),"country_code":code,"city":city_key,"bbox":place.get("bounds"),"registries":["OpenStreetMap"],"match_basis":"地区查询",
        "coverage_warning":"包含通勤或城际铁路，不代表城市地铁网，也不包含公交全网。"}
    if not public and not minsk and not zhlobin and not sucre and not is_tegucigalpa(code,city_key) and not is_rotterdam_transit(code,city_key) and not is_copenhagen(code,city_key) and not is_hamburg(code,city_key) and not (code=='CO' and normalized(city_key) in ('bogota','bogotá','波哥大')):sources.append(generic)  # Dedicated choices replace duplicate generic queries.
    candidate_count=len(sources)
    proven={item.get('source_id') for item in CITY_STORE.list()
            if item.get('country_code')==code and not item.get('last_update_error')}
    sources=best_sources(sources,proven)
    note=description+"；"+atlas_note+("；已提供 OpenMetro 城市专用数据" if metro else "")+("；已补充 Transport for Cairo 发布方的地铁与公交 GTFS（时刻表有效日期见来源卡）" if cairo else "")+("；已补充 OSM 地铁与 DF no Ponto / Mobilibus 的地铁、公交公开查询。它们不是 GTFS，不包含完整日期时刻查询" if public else "")+f"。去重后共 {len(sources)} 个可选数据源"+("。哥本哈根优先使用 Rejseplanen GTFS，避免 Overpass 超时。" if is_copenhagen(code,city_key) else "。汉堡优先使用 HVV 官方 GTFS，避免 Overpass 超时。" if is_hamburg(code,city_key) else "（含 OSM 备选）。")
    if minsk:note+=' 已补充明斯克地铁、有轨电车、无轨电车的OSM网络选项；均来自同一社区来源，无时刻表。'
    if zhlobin:note+=' 已补充日洛宾当地公交7、11、23路双向关系；仅为社区已收录部分，无时刻表。原途经铁路关系仅有一个停站成员，暂不列为可导入来源。'
    if sucre:note+=' 苏克雷当前未取得可用轨道线路；改用已核实的 OSM 公交关系快照，覆盖 36 个方向，不含完整站点及时刻表。'
    if is_tegucigalpa(code,city_key):
        note=description+'；'+atlas_note+f'。共 {len(sources)} 个已匹配数据源。'
        note+=' 已补充从 OSM 主站取得的 1 条公交关系几何快照，导入无需 Overpass；原始数据没有线路名称和停站成员，不代表当前完整公交网络。尚未取得可用的城市 GTFS。'
    note+=f" 已按城市适配、可用记录和覆盖范围优选，最多显示 5 个（本次 {len(sources)} 个）；原始目录保留供已保存城市更新使用。"
    return {"region":{"country":display_country(country,code),"country_code":code,"selection_country_code":"CN" if code in CHINA_REGION_GROUPS else code,"region_group":CHINA_REGION_GROUPS.get(code,""),"city":city_key,"city_choice":city_choice,"boundary":place.get("boundary") or "城市近似检索范围；实际覆盖以数据源为准","bbox":place.get("bounds")},"sources":sources,"catalog":note,"source_count":len(sources)}


def urban_rail_source(code,city,bounds=None):
    if code=='AE' and city=='迪拜':
        source_id='osm-urban-ae-e8bfaae68b9c'
        name='迪拜地铁与城市轨道'
        coverage='迪拜城市轨道；只查询地铁、轻轨、电车和单轨，不包含 Etihad Rail 城际铁路'
        bounds=bounds or CITY_BOUNDS['迪拜']
        relations_only=False
    elif is_cairo(code,city):
        source_id='osm-urban-eg-cairo'
        name='开罗地铁（含3号线）'
        coverage='大开罗地铁（含吉萨方向）；只查询地铁线路关系，不包含城际铁路或规划中的单轨'
        bounds=CAIRO_RAIL_BOUNDS
        relations_only=True
    elif code=='BR' and normalized(city) in ('brasilia','巴西利亚','巴西利亞'):
        source_id='osm-urban-br-brasilia'
        name='巴西利亚 Metrô-DF 地铁（绿线、橙线）'
        coverage='Central 至 Ceilândia、Samambaia 的地铁走廊；按线路关系及真实站点获取，不依赖同名城市行政关系'
        bounds=[-48.23,-16.02,-47.65,-15.5]
        relations_only=True
    elif code=='DE' and normalized(city) in ('frankfurt','frankfurt am main','法兰克福'):
        source_id='osm-urban-de-frankfurt'
        name='法兰克福地铁与有轨电车'
        coverage='法兰克福及邻近终点的 U-Bahn 和有轨电车线路关系；不包含全市公交或完整时刻表'
        bounds=[8.42,49.98,8.88,50.24]
        relations_only=True
    else:return None
    return {'id':source_id,'name':'OpenStreetMap · '+name,'provider':'OpenStreetMap 社区',
            'coverage':coverage,'updated':'查询时获取；24小时缓存',
            'types':['地铁 / 城市轨道线路几何','站点名称（不含时刻表）'],
            'license':'ODbL','auth_required':False,'kind':'osm','url':None,'rt':None,
            'country':display_country('',code),'country_code':code,'city':city,'bbox':list(bounds),
            'registries':['OpenStreetMap'],'match_basis':'城市轨道类型及大都市地理范围',
            'featured':True,'urban_rail_only':True,'relations_only':relations_only,
            'urban_rail_modes':['subway','metro'] if is_cairo(code,city) or source_id=='osm-urban-br-brasilia' else ['subway','light_rail','tram'] if source_id=='osm-urban-de-frankfurt' else list(URBAN_RAIL_MODES),
            'coverage_warning':'社区线路和真实站点几何，不含时刻表或实时到站数据；实际覆盖以查询结果为准。'}




def _osm_lines(osm,source,region_code,city_name):
    digest=hashlib.sha256()
    for piece in json.JSONEncoder(sort_keys=True,separators=(',',':')).iterencode(osm):digest.update(piece.encode())
    cache_key=import_key(digest.hexdigest(),source,{'country_code':region_code,'city':city_name},_PARSER_FINGERPRINT)
    reused=cached_import(DATA.parent,cache_key)
    if reused:
        reused['imported_at']=iso(now())
        return reused
    audit=ImportAudit(DATA,source,{'country_code':region_code,'city':city_name})
    try:
        for failure in osm.get('import_failures',[]):
            audit.issue('osm_relation_fetch_failed','公开线路关系失效或无法读取，未用于绘图',
                        severity='ERROR',action='unavailable',table='OSM relation requests',details=failure)
        result=_parse_osm(osm,source,region_code,city_name,audit)
        result['quality_report_id']=audit.finish()['id'];result['import_cache_key']=cache_key;return result
    except (ValueError,TypeError,KeyError,OSError) as exc:
        raise QualityImportError(str(exc),audit.finish('failed',str(exc))) from exc


def _parse_osm(osm,source,region_code,city_name,audit):
    source_id=source["id"]
    urban_modes=source.get('route_modes') or source.get('urban_rail_modes') or URBAN_RAIL_MODES
    lines=[];way_groups={};translations={};seen_elements=set();way_rows=[]
    stop_tags=node_tags(osm)
    def native_name(tags):
        original=tags.get("name") or tags.get("name:en")
        translated=clean_translation(tags.get("name:zh-Hans") or tags.get("name:zh"))
        if original and valid_translation(original,translated): translations[original]=translated
    for row_number,value in enumerate(osm.get('elements',[]),1):
        rel=audit.observe('OSM elements',value,row_number)
        identity=(rel.get('type'),rel.get('id'))
        if rel.get('id') is None:audit.drop(rel,'missing_osm_id','OSM 对象缺少标识','missing_fields');continue
        if identity in seen_elements:audit.drop(rel,'duplicate_osm_object','OSM 对象类型与标识重复','duplicate');continue
        seen_elements.add(identity)
        if rel.get("type")=="way":
            way_tags=rel.get("tags",{});geometry=rel.get("geometry",[])
            if source.get('urban_rail_only') and way_tags.get('railway') not in urban_modes:
                audit.ignore(rel,'outside_urban_rail_scope','仅绘制城市轨道；非城市轨道线段不用于回退');continue
            native_name(way_tags)
            if len(geometry)<2:audit.drop(rel,'short_osm_way','轨道线段不足两个几何点');continue
            way_name=way_tags.get("ref") or way_tags.get("name") or way_tags.get("railway") or "未命名轨道线路"
            rel.route_id=way_name;audit.scope_name(way_name,way_name)
            coordinates=[];bad=False
            for number,point in enumerate(geometry,1):
                item=audit.observe('OSM geometry points',point,number);item.route_id=way_name
                if not finite_coordinates(point.get('lat'),point.get('lon')):audit.drop(item,'invalid_osm_geometry','几何点坐标缺失或非法');bad=True;continue
                coordinates.append((float(point['lat']),float(point['lon'])));audit.keep(item)
            if bad:audit.drop(rel,'broken_osm_way','几何点无效；整段排除以避免跨缺失点连线');continue
            group=way_groups.setdefault(way_name,{"name":way_tags.get("name") or way_name,"short_name":way_tags.get("ref", ""),"color":way_tags.get("colour") or way_tags.get("color") or "#444444","paths":[],"transport_mode":way_tags.get('railway','rail')})
            group['paths'].append(coordinates);way_rows.append(rel)
            continue
        if rel.get('type')!='relation':audit.ignore(rel,'osm_object_not_used','独立节点或非线路对象未单独绘制');continue
        rel.route_id=str(rel['id'])
        route_tags=rel.get("tags",{}); members=[];geometry_paths=[]
        if (source.get('urban_rail_only') or source.get('route_modes')) and (route_tags.get('route') not in urban_modes
                or any(str(route_tags.get(key,'')).lower() in ('proposed','planned','construction','disused','abandoned') for key in ('state','status','railway'))):
            audit.ignore(rel,'outside_urban_rail_scope','仅导入城市轨道：铁路、非城市轨道或明确未运营线路不绘制');continue
        audit.scope_name(rel.route_id,route_tags.get('name') or route_tags.get('ref') or rel.route_id)
        native_name(route_tags)
        raw_members=[audit.observe('OSM relation members',member,number) for number,member in enumerate(rel.get('members',[]),1)]
        for member in raw_members:member.route_id=rel.route_id
        stop_members=[member for member in raw_members if member.get('type')=='node' and (member.get('role') or '').lower() in STOP_ROLES]
        broken=False
        for member in stop_members:
            if not finite_coordinates(member.get('lat'),member.get('lon')):audit.drop(member,'invalid_osm_stop','站点或站台坐标缺失、无效');broken=True;continue
            station_tags={**stop_tags.get(str(member.get('ref')),{}),**member.get("tags",{})}
            native_name(station_tags)
            audit.keep(member)
            label=stop_name(station_tags)
            if not label:audit.issue('missing_osm_stop_name','源节点缺少站名；显示明确标识',member,category='missing_fields')
            members.append({"id":str(member.get("ref",len(members))),"name":label or f"未命名站（{station_tags.get('ref') or member.get('ref')}）","name_en":station_tags.get('name:en'),"station_code":station_tags.get('ref'),"position":len(members),"lat":member["lat"],"lon":member["lon"],"segment_seconds":None})
        for member in raw_members:
            if member.outcome is not None:continue
            if member.get('type')!='way' or (member.get('role') or '').lower() not in TRACK_ROLES:
                audit.ignore(member,'osm_member_not_used','非轨道几何成员不用于绘制线路');continue
            geometry=member.get('geometry',[])
            if len(geometry)<2:audit.drop(member,'missing_osm_member_geometry','线路成员缺少可绘制几何');broken=True;continue
            path=[];invalid=False
            for i,p in enumerate(member.get("geometry",[])):
                item=audit.observe('OSM geometry points',p,i+1);item.route_id=rel.route_id
                if not finite_coordinates(p.get('lat'),p.get('lon')):audit.drop(item,'invalid_osm_geometry','几何点坐标缺失或非法');broken=True;invalid=True;continue
                audit.keep(item)
                path.append([float(p['lon']),float(p['lat'])])
                if not stop_members:
                    members.append({"id":f"{rel['id']}-{len(members)}","name":p.get("name") or route_tags.get("name") or "OSM 路线点","position":len(members),"lat":p["lat"],"lon":p["lon"],"segment_seconds":None,"is_shape_point":True})
            if invalid:audit.drop(member,'broken_osm_member_geometry','轨道成员含无效坐标；不跨缺失点连线');continue
            audit.keep(member)
            if member.get('role')=='backward':path.reverse()
            geometry_paths.append(path)
        if broken or len(members)<2:audit.drop(rel,'unusable_osm_relation','线路成员有无效坐标或不足两个点；整条排除');continue
        audit.keep(rel)
        lines.append(annotate_osm_line({"id":str(rel["id"]),"name":route_tags.get("name") or route_tags.get("ref") or "未命名线路","short_name":route_tags.get("ref",""),"color":route_tags.get("colour") or route_tags.get("color") or "#444444","stations":members,"geometry_paths":geometry_paths,"geometry_source":"osm_member_ways","is_loop":False},route_tags))
    for row in way_rows:
        if lines:audit.ignore(row,'osm_fallback_geometry_not_used','已有有效线路关系，备用轨道几何不绘制')
        else:audit.keep(row)
    if not lines and way_groups:
        # Some OSM contributors map the railway geometry as tagged ways
        # without route relations. Stitch contiguous ways by line name.
        def stitch_paths(paths):
            remaining=[path for path in paths if len(path)>=2];stitched=[]
            while remaining:
                current=remaining.pop(0)
                changed=True
                while changed:
                    changed=False;tail=current[-1]
                    for index,candidate in enumerate(remaining):
                        options=[(tail,candidate[0],False),(tail,candidate[-1],True)]
                        match=next(((reverse,other) for a,b,reverse in options if math.hypot((a[0]-b[0])*111320,(a[1]-b[1])*90000)<35 for other in [candidate]),None)
                        if match:
                            reverse,_=match;segment=list(reversed(candidate)) if reverse else candidate
                            current.extend(segment[1:]);remaining.pop(index);changed=True;break
                    if changed:continue
                    head=current[0]
                    for index,candidate in enumerate(remaining):
                        options=[(head,candidate[-1],False),(head,candidate[0],True)]
                        match=next(((reverse,other) for a,b,reverse in options if math.hypot((a[0]-b[0])*111320,(a[1]-b[1])*90000)<35 for other in [candidate]),None)
                        if match:
                            reverse,_=match;segment=list(reversed(candidate)) if reverse else candidate
                            current=segment[:-1]+current;remaining.pop(index);changed=True;break
                stitched.append(current)
            return stitched
        for index,(key,group) in enumerate(way_groups.items()):
            for part,coordinates in enumerate(stitch_paths(group["paths"])):
                stations=[{"id":f"{key}-{part}-{point_index}","name":group["name"],"position":point_index,"lat":lat,"lon":lon,"segment_seconds":None,"is_shape_point":True} for point_index,(lat,lon) in enumerate(coordinates)]
                if len(stations)>=2:lines.append({"id":f"osm-way-{index}-{part}","name":group["name"],"short_name":group["short_name"],"color":group["color"],"stations":stations,"is_loop":False,"transport_mode":group['transport_mode']})
    if not lines:
        if source.get('urban_rail_only'):
            raise ValueError('此范围未取得可绘制的地铁、轻轨、电车或单轨线路。原地图已保留；城际铁路不会作为地铁导入，请选择其他数据源或稍后重试。')
        types={kind:sum(1 for element in osm.get("elements",[]) if element.get("type")==kind) for kind in ("relation","way","node")}
        tagged_routes=[element.get("tags",{}) for element in osm.get("elements",[]) if element.get("type")=="relation" and (element.get("tags",{}).get("route") or element.get("tags",{}).get("route_master"))]
        railway_tags=sorted({element.get("tags",{}).get("railway","") for element in osm.get("elements",[]) if element.get("type")=="way"})
        raise ValueError(f"Overpass 返回了对象但未能解析线路（关系 {types['relation']}、轨道线段 {types['way']}、站点 {types['node']}；线路关系标签 {len(tagged_routes)}，轨道类型 {', '.join(railway_tags[:8]) or '无'}）。请重试或选 GTFS 数据源。")
    lats=[float(station["lat"]) for line in lines for station in line["stations"]];lons=[float(station["lon"]) for line in lines for station in line["stations"]]
    bounds=[min(lons),min(lats),max(lons),max(lats)] if lats and lons else None
    if source_id=="tokyo-osm":bounds=[139.35,35.5,140.05,35.9]
    result={"region":{"country":source.get('country') or display_country('',region_code),"country_code":region_code,"city":city_name,"bounds":bounds},"source":source,"lines":lines,"translations":translations,"imported_at":iso(now()),"data_capabilities":["线路几何（OSM）"],"realtime":{"available":False,"message":"OSM 线路关系不含 GTFS 时刻表；无法可靠计算到站时间。"}}
    return describe_network(result)


def validate_import_location(result, city, bounds):
    """Do not save an unrelated feed over the selected city's current network."""
    if not bounds:return
    west,south,east,north=bounds
    dx,dy=max(.05,(east-west)*.25),max(.05,(north-south)*.25)
    seen=set();covered=0
    has_stops=any(not p.get('is_shape_point') for line in result.get('lines',[]) for p in line.get('stations',[]))
    for line in result.get('lines',[]):
        for point in line.get('stations',[]):
            if has_stops and point.get('is_shape_point'):continue
            lon,lat=point.get('lon'),point.get('lat')
            if not finite_coordinates(lat,lon):continue
            key=(float(lon),float(lat))
            if key in seen:continue
            seen.add(key)
            if west-dx<=key[0]<=east+dx and south-dy<=key[1]<=north+dy:covered+=1
    if seen and not covered:
        raise ValueError(f"该数据源的真实站点不覆盖 {city}，导入已停止，原地图已保留。请选择覆盖所选城市的数据源。")
    result['geographic_coverage']={'checked':bool(seen),'city':city,'reference_bounds':bounds,
                                   'covered_points':covered,'total_points':len(seen)}


@storage_guard
def select_region_source(source_id: str, api_key: str = "", country: str = "日本", city: str = "东京", *, city_id: str = "", make_latest: bool = True, force_refresh: bool = False, expected_imported_at: str | None = None, city_choice: str = '') -> dict:
    source=next((item for item in TOKYO_SOURCES if item["id"]==source_id),None)
    region_code=country_code(country);city_name=canonical_city(city)
    choice=None
    if city_choice:
        choice=next((item for item in available_region_cities(country)['cities'] if choice_matches(item,city_choice)),None)
        if choice:city_choice=choice['id']
        if not choice:raise ValueError('城市选择已失效，请重新选择城市。')
        city_name=choice['name']
        region_code=choice['country_code'];country=region_code
    if is_tegucigalpa(region_code,city_name) and source_id.startswith('osm-'):
        source=tegucigalpa_sources(region_code,city_name)[0];source_id=source['id']
    if is_rotterdam_transit(region_code,city_name) and (source_id in ('rotterdam-ret-gtfs','atlas-f-u-nl','catalog-mdb-1077') or source_id.startswith('osm-')):
        source=rotterdam_source();source_id=source['id']
    if is_amsterdam(region_code,city_name) and source_id in ('amsterdam-gvb-gtfs','atlas-f-u-nl','catalog-mdb-1077'):
        source=amsterdam_source();source_id=source['id']
    if source_id=='korail-seoul-gtfs':
        source=next(iter(seoul_sources(region_code,city_name)),None)
    if is_amiens(region_code,city_name) and source_id=='catalog-tdg-82277':
        source_id='catalog-tdg-80223'
    if is_dijon(region_code,city_name) and source_id in MOBIGO_SOURCE_IDS:
        source_id=DIVIA_SOURCE_ID
    if is_lille(region_code,city_name) and source_id==LILLE_REGIONAL_RAIL_ID:
        source_id=LILLE_SOURCE_ID
    if is_metz(region_code,city_name) and source_id==METZ_REGIONAL_SOURCE_ID:
        source_id=METZ_SOURCE_ID
    if source_id.startswith("osm-") and not source:
        source={"id":source_id,"name":"OpenStreetMap · 公共交通线路关系","provider":"OpenStreetMap 社区","coverage":f"{city_name} 行政区范围","updated":"请求时查询","types":["线路几何","站点/线路关系"],"license":"ODbL","auth_required":False,"kind":"osm","url":None,"rt":None,"country":display_country(country,region_code),"country_code":region_code,"city":city_name}
        if source_id.startswith('osm-urban-'):
            source=urban_rail_source(region_code,city_name,choice.get('bounds') if choice else None)
            if not source or source['id']!=source_id:raise ValueError('此城市轨道数据源不属于所选城市，请重新搜索。')
        elif source_id.startswith('osm-br-') and region_code=='BR' and normalized(city_name) in ('brasilia','巴西利亚','巴西利亞'):
            # Old open pages still submit the generic ID. Reuse the confirmed
            # metro source and its successful cache, including without a choice.
            source=urban_rail_source(region_code,city_name)
            source_id=source['id']
        elif source_id=='osm-bo-sucre' and sucre_sources(region_code,city_name):
            # Pages opened before the bus source was added may still submit the
            # rail-only ID, which has no usable routes in Sucre.
            source=sucre_sources(region_code,city_name)[0]
            source_id=source['id']
    if source_id.startswith("catalog-"):
        with (DATA/"feeds_v2.csv").open("r",encoding="utf-8-sig",newline="") as stream:
            row=next((r for r in csv.DictReader(stream) if "catalog-"+r.get("id","")==source_id),None)
        if row:
            source=_catalog_row_source(row,city_name)
            source=describe_hamburg_source(source)
            if is_sarajevo(region_code,city_name) and source_id=='catalog-mdb-3427':
                raise ValueError('Livnobus 属于波黑其他地区，不覆盖 Sarajevo 市内交通。请选择 Sarajevo Canton 官方有轨电车来源；原地图已保留。')
            if region_code=='DE' and normalized(city_name) in ('frankfurt','frankfurt am main','法兰克福') and source_id=='catalog-mdb-1172':
                raise ValueError('VMT 实际服务图林根州，不覆盖法兰克福；请选择法兰克福城市轨道来源。原地图已保留。')
            allowed={region_code,'CN'} if region_code in ('HK','MO') else {region_code}
            if source['country_code'] not in allowed:
                raise ValueError(f"该数据源实际属于 {display_country('',source['country_code'])}，与所选城市不符。原地图已保留，请重新搜索数据源。")
    elif source_id.startswith("atlas-"):
        source=atlas_source(source_id,DATA,region_code,city_name)
    elif source_id.startswith("openmetro-"):
        source=openmetro_source(region_code,city_name,DATA)
        if source and source["id"]!=source_id:source=None
    elif source_id.startswith('tfc-'):
        source=cairo_source(source_id,region_code,city_name,DATA)
    elif source_id.startswith('dfnoponto-'):
        source=next((item for item in brasilia_public_sources(region_code,city_name) if item['id']==source_id),None)
    elif source_id.startswith('osm-minsk-'):
        source=next((item for item in minsk_sources(region_code,city_name) if item['id']==source_id),None)
    elif source_id.startswith('osm-zhlobin-'):
        source=next((item for item in zhlobin_sources(region_code,city_name) if item['id']==source_id),None)
    elif source_id=='osm-sucre-bus':
        source=next((item for item in sucre_sources(region_code,city_name) if item['id']==source_id),None)
    elif source_id=='sarajevo-ks-tram':
        source=next((item for item in sarajevo_sources(region_code,city_name) if item['id']==source_id),None)
    if source:
        if not arlon_allowed_source(source,region_code,city_name):
            raise ValueError('Eurostar 不停靠 Arlon；请重新搜索并选择 TEC 当地公交或 SNCB 相关铁路。原地图已保留。')
        if minsk_sources(region_code,city_name) and source_id.startswith('osm-by-'):
            source=minsk_sources(region_code,city_name)[0];source_id=source['id']
        if zhlobin_sources(region_code,city_name) and source_id.startswith('osm-by-'):
            source=zhlobin_sources(region_code,city_name)[0];source_id=source['id']
        source=describe_canberra_source(describe_vienna(describe_estonian_source(describe_irish_source(source))))
        source=describe_seq_source(source)
        if not canberra_source_matches(source,region_code,city_name):
            raise ValueError('该来源属于悉尼轨道网络，不是堪培拉轻轨。请重新搜索并选择堪培拉 CMO 或 MyWay+ 来源。')
        if not estonian_source_matches(source,region_code,city_name):
            raise ValueError('该地区来源不属于塔林，原地图已保留。请重新搜索并选择 Tallinn TLT 市内交通来源。')
    if source and source["kind"]=="gtfs_rt":raise ValueError("请选择读取实时更新；实时源不能作为静态线路图导入。")
    if not source: raise ValueError("未找到该地区数据源")
    if region_code=='CO' and normalized(city_name) in ('bogota','bogotá','波哥大') and source['kind']=='osm':
        # Previously opened pages can still submit the retired Overpass card.
        return select_region_source('catalog-mdb-3358',api_key,country,city,
                                    city_id=city_id,make_latest=make_latest,
                                    force_refresh=force_refresh,
                                    expected_imported_at=expected_imported_at,
                                    city_choice=city_choice)
    if is_copenhagen(region_code,city_name) and source['kind']=='osm':
        # Old tabs still submit the former generic Overpass option. Use the
        # available GTFS feed instead of waiting through three failing nodes.
        return select_region_source('catalog-mdb-1292',api_key,country,city,
                                    city_id=city_id,make_latest=make_latest,
                                    force_refresh=force_refresh,
                                    expected_imported_at=expected_imported_at,
                                    city_choice=city_choice)
    if is_hamburg(region_code,city_name) and source['kind']=='osm':
        # Older pages still submit the generic Overpass source; the official
        # city feed avoids several sequential timeout failures.
        return select_region_source(HAMBURG_SOURCE_ID,api_key,country,city,
                                    city_id=city_id,make_latest=make_latest,
                                    force_refresh=force_refresh,
                                    expected_imported_at=expected_imported_at,
                                    city_choice=city_choice)
    if source["auth_required"] and not api_key: raise ValueError("该数据源需要运营机构提供的访问密钥；可选择免密的其他 GTFS 源。")
    if is_copenhagen(region_code,city_name) and source_id=='catalog-mdb-1292' and not force_refresh and not city_id:
        saved_id=CITY_STORE.identifier({'region':{'country_code':region_code,'city':city_name}})
        saved=load_region(saved_id)
        if saved and saved.get('source',{}).get('id')==source_id:
            if make_latest:CITY_STORE.set_latest(saved_id)
            return saved
    if source['kind']=='sarajevo_ks':
        result=import_sarajevo_network(source,DATA,_http_bytes,lambda:iso(now()),force=force_refresh)
    elif source['kind']=='mobilibus':
        result=import_brasilia_public(source,DATA,force=force_refresh)
    elif source.get('minsk_api'):
        raw=read_minsk_network(source,DATA,read_boundary_url,force_refresh)
        result=annotate_minsk_network(_osm_lines(raw,source,region_code,city_name),raw)
    elif source.get('identity_api','').startswith('zhlobin-'):
        raw=read_zhlobin_network(source,DATA,read_boundary_url,force_refresh)
        result=annotate_zhlobin_network(_osm_lines(raw,source,region_code,city_name),raw)
    elif source_id=='osm-sucre-bus':
        raw=read_sucre_snapshot(DATA)
        result=annotate_sucre_network(_osm_lines(raw,source,region_code,city_name),raw)
    elif source_id=='osm-tegucigalpa-bus-snapshot':
        raw=read_tegucigalpa_snapshot(DATA)
        result=annotate_tegucigalpa_network(_osm_lines(raw,source,region_code,city_name))
    elif source["kind"]=="openmetro":
        result=parse_openmetro(source,DATA,_http_bytes,force_refresh=force_refresh)
        result["region"]["country"]=display_country(country,region_code)
    elif source["kind"]=="osm":
        route_pattern='|'.join(source.get('route_modes') or source.get('urban_rail_modes') or URBAN_RAIL_MODES) if source.get('urban_rail_only') or source.get('route_modes') else 'subway|metro|train|light_rail|tram|monorail'
        area_selectors=[]
        for area_name in sorted(set(city_aliases(city_name))|set(choice['aliases'] if choice else [])):
            safe=area_name.replace("\\","\\\\").replace('"','\\"')
            for name_key in ("name","name:en","name:zh"):
                area_selectors.append(f'relation(area.country)["{name_key}"="{safe}"]["boundary"="administrative"];')
        if region_code=="CN" and city_name=="上海":
            # Shanghai's routes are organized under a route_master relation.
            # Query its child route relations directly because bbox matching
            # can miss relations whose geometry is only present in members.
            bbox="30.65,120.85,31.92,122.15"
            query=f'[out:json][timeout:25];relation(6799988);rel(r);rel(r);(._;way["railway"~"^(subway|light_rail|tram|monorail)$"]({bbox}););out body geom;'
        elif source.get('urban_rail_only') or source.get('route_modes') or choice and choice['bounds'] and (not choice['profile'] or region_code=='BR' and normalized(city_name) in ('brasilia','巴西利亚','巴西利亞')):
            west,south,east,north=source['bbox'] if source.get('urban_rail_only') or source.get('route_modes') else choice['bounds'];bbox=f'{south},{west},{north},{east}'
            ways='' if source.get('relations_only') else f'way["railway"~"^(subway|light_rail|tram|monorail)$"]({bbox});'
            query=f'[out:json][timeout:35];(relation["route"~"^({route_pattern})$"]({bbox});{ways});out body geom;'
        else:
            query=f'[out:json][timeout:35];area["ISO3166-1"="{region_code}"]["admin_level"="2"]->.country;({"".join(area_selectors)});map_to_area->.a;(relation["route"~"^({route_pattern})$"](area.a);way["railway"~"^(subway|light_rail|tram|monorail)$"](area.a););out body geom;'
        # Relation geometry includes member coordinates, not their name tags.
        # Fetch only referenced nodes, avoiding every intermediate track node.
        query=query.removesuffix('out body geom;')+'(._;node(r););out body geom;'
        endpoints=("https://overpass-api.de/api/interpreter","https://overpass.kumi.systems/api/interpreter","https://overpass.private.coffee/api/interpreter")
        request_body=urllib.parse.urlencode({"data":query}).encode()
        headers={"User-Agent":"TransitDataLab/1.0","Content-Type":"application/x-www-form-urlencoded"}
        safe_source=re.sub(r"[^a-zA-Z0-9_-]+","_",source_id)
        osm_cache=DATA/f"osm-{safe_source}.json"
        osm=None;failures=[];cache_saved_at=None
        # City-only relation caches make repeat imports independent of a slow
        # Overpass endpoint. A manual update still requests fresh data.
        if source.get('relations_only') and not force_refresh:
            try:
                cached=json.loads(osm_cache.read_text(encoding='utf-8'))
                if (cached.get('source_id')==source_id and cached.get('city')==city_name
                        and now().timestamp()-datetime.fromisoformat(cached['saved_at']).timestamp()<24*3600):
                    osm=cached.get('data');cache_saved_at=cached['saved_at']
            except (OSError,ValueError,KeyError,TypeError,AttributeError):pass
        for endpoint in endpoints:
            if osm is not None:break
            try:
                req=(urllib.request.Request(endpoint+'?'+urllib.parse.urlencode({'data':query}),headers={'User-Agent':'TransitDataLab/1.0'})
                     if source.get('relations_only') else urllib.request.Request(endpoint,data=request_body,headers=headers))
                with urllib.request.urlopen(req,timeout=32) as response: candidate=json.loads(response.read(30_000_001).decode("utf-8"))
                if isinstance(candidate,dict) and isinstance(candidate.get('elements'),list):
                    osm=candidate;break
                failures.append(f"{endpoint}: 响应中没有 elements")
            except Exception as exc:
                failures.append(f"{endpoint}: {exc}")
        if osm is None:
            try:
                cached=json.loads(osm_cache.read_text(encoding="utf-8"))
                if not force_refresh and cached.get("source_id")==source_id and cached.get("city")==city_name:
                    osm=cached.get("data");cache_saved_at=cached.get('saved_at')
                    source['coverage_warning']=source.get('coverage_warning','')+' 当前查询暂不可用，使用上次成功取得的线路缓存。'
            except (OSError,ValueError,AttributeError):
                osm=None
            if osm is None:
                raise ValueError("Overpass 多个服务节点均超时或不可用；请稍后重试。"+("（"+failures[-1]+"）" if failures else ""))
        osm=enrich_stop_nodes(osm,DATA,read_boundary_url)
        try: osm_cache.write_text(json.dumps({"source_id":source_id,"city":city_name,"saved_at":cache_saved_at or iso(now()),"data":osm},ensure_ascii=False),encoding="utf-8")
        except OSError as exc: failures.append(f"本地缓存写入失败：{exc}")
        result=_osm_lines(osm,source,region_code,city_name)
    else:
        if source["id"]=="tokyo-metro-gtfs":source.update(auth_mode="query_param",api_key_parameter="acl:consumerKey")
        payload,headers=download_source(source,api_key,force_refresh=force_refresh)
        result=_gtfs_lines(payload,source,headers.get("Last-Modified"),{"country":source.get("country") or display_country(country,region_code),"country_code":source.get("country_code") or region_code,"city":source.get("city") or city_name,"bounds":source.get("bbox")})
        if source.get('id')==HAMBURG_SOURCE_ID and headers.get('X-Source-URL')!=HAMBURG_OCTOBER_URL:
            result['source']['coverage_warning']='2026 年 10 月官方资源暂不可用；当前显示目录中的旧版 HVV GTFS。请在来源卡上核对时刻有效期。'
    known_city=not choice or choice.get('profile') or choice.get('map_priority')=='capital'
    validation_bounds=(city_reference_bounds(region_code,city_name,choice['aliases'] if choice else (),
                                           choice.get('bounds') if choice else CITY_BOUNDS.get(city_name))
                       if known_city else choice.get('bounds'))
    validate_import_location(result,city_name,validation_bounds)
    result=describe_network(result)
    result["region"].update(country=display_country(country,region_code),country_code=region_code,city=city_name,
                           selection_country_code='CN' if region_code in CHINA_REGION_GROUPS else region_code,
                           region_group=CHINA_REGION_GROUPS.get(region_code,''))
    if choice:
        result['region'].update(city_choice=city_choice,directory_city=city_name,subdivision=choice['subdivision'])
        # Keep the selected-city viewport separate from the actual feed extent.
        # An intercity railway may otherwise fit hundreds of kilometres while
        # the city background is still loading.
        if known_city and validation_bounds:
            result['region']['selected_city_bounds']=validation_bounds
        if not choice['profile'] and choice['subdivision']:
            result['region']['city']=city_name+' · '+choice['subdivision']
    result_id=CITY_STORE.identifier(result)
    if city_id and result_id!=city_id:raise ValueError("更新的国家或城市与所选城市不一致")
    with REGION_LOCK:
        previous=load_region(result_id)
        if city_id and (not previous or previous.get("source",{}).get("id")!=source_id):
            raise ValueError("城市已删除或更换数据源，更新结果未覆盖现有数据")
        if expected_imported_at and previous.get('imported_at')!=expected_imported_at:
            raise ValueError("该城市已有新的导入数据，本次更新结果未覆盖它")
        same_source=previous and previous.get("source",{}).get("id")==result.get("source",{}).get("id")
        result["quality_history"]=(previous.get("quality_history",[]) if same_source else [])
        if not result.get("import_reused"):
            result["quality_history"].append(region_quality_record(result))
        result["quality_history"]=result["quality_history"][-500:]
        if same_source:result["translations"]={**previous.get("translations",{}),**result.get("translations",{})}
        CITY_STORE.save(result,make_latest=make_latest,require_existing=bool(city_id))
    return result


def now() -> datetime:
    return datetime.now(BEIJING)


def iso(value: datetime) -> str:
    return value.astimezone(BEIJING).isoformat(timespec="seconds")


def parse_time(value: object) -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("时间不能为空")
    if value.strip().lower() == "now":
        return now()
    parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=BEIJING)
    return parsed.astimezone(BEIJING)


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    DATA.mkdir(exist_ok=True)
    with DB_LOCK, connect() as db:
        db.executescript(
            """
            CREATE TABLE IF NOT EXISTS lines (
              id TEXT PRIMARY KEY, name TEXT NOT NULL, is_loop INTEGER NOT NULL,
              coordinate_type TEXT NOT NULL, source_note TEXT NOT NULL, color TEXT NOT NULL DEFAULT '#111111'
            );
            CREATE TABLE IF NOT EXISTS stations (
              id TEXT NOT NULL, line_id TEXT NOT NULL, name TEXT NOT NULL,
              position INTEGER NOT NULL, x REAL NOT NULL, y REAL NOT NULL,
              segment_seconds INTEGER NOT NULL, lat REAL, lon REAL,
              PRIMARY KEY(line_id, id),
              UNIQUE(line_id, position)
            );
            CREATE TABLE IF NOT EXISTS updates (
              id INTEGER PRIMARY KEY AUTOINCREMENT, train_id TEXT NOT NULL,
              line_id TEXT NOT NULL, direction INTEGER NOT NULL,
              current_station TEXT NOT NULL, next_station TEXT NOT NULL,
              observed_at TEXT NOT NULL, remaining_seconds INTEGER NOT NULL,
              source TEXT NOT NULL, received_at TEXT NOT NULL,
              UNIQUE(train_id, observed_at, current_station, next_station)
            );
            CREATE TABLE IF NOT EXISTS issues (
              id INTEGER PRIMARY KEY AUTOINCREMENT, code TEXT NOT NULL,
              detail TEXT NOT NULL, source TEXT NOT NULL, received_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS quality_batches (
              id INTEGER PRIMARY KEY AUTOINCREMENT, line_id TEXT,
              source TEXT NOT NULL, received_at TEXT NOT NULL,
              attempted INTEGER NOT NULL DEFAULT 0, accepted INTEGER NOT NULL DEFAULT 0,
              stale INTEGER NOT NULL DEFAULT 0, duplicate INTEGER NOT NULL DEFAULT 0,
              out_of_order INTEGER NOT NULL DEFAULT 0, missing_fields INTEGER NOT NULL DEFAULT 0,
              unmatched INTEGER NOT NULL DEFAULT 0, source_error INTEGER NOT NULL DEFAULT 0
            );
            CREATE INDEX IF NOT EXISTS idx_quality_batches_received ON quality_batches(received_at);
            CREATE INDEX IF NOT EXISTS idx_quality_batches_line_time ON quality_batches(line_id,received_at);
            CREATE TABLE IF NOT EXISTS views (
              id INTEGER PRIMARY KEY AUTOINCREMENT, line_id TEXT NOT NULL,
              station_id TEXT NOT NULL, viewed_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS settings (
              key TEXT PRIMARY KEY, value TEXT NOT NULL
            );
            """
        )
        station_columns = {row[1] for row in db.execute("PRAGMA table_info(stations)")}
        if "lat" not in station_columns:
            db.execute("ALTER TABLE stations ADD COLUMN lat REAL")
        if "lon" not in station_columns:
            db.execute("ALTER TABLE stations ADD COLUMN lon REAL")
        line_columns = {row[1] for row in db.execute("PRAGMA table_info(lines)")}
        if "color" not in line_columns:
            db.execute("ALTER TABLE lines ADD COLUMN color TEXT NOT NULL DEFAULT '#111111'")
        network = json.loads((DATA / "beijing_network.json").read_text(encoding="utf-8"))
        if db.execute("SELECT COUNT(*) FROM lines").fetchone()[0] < len(network):
            for route in network:
                save_line(db, route)
        db.execute("INSERT OR IGNORE INTO settings(key,value) VALUES ('mode','demo')")
        db.execute("INSERT OR IGNORE INTO settings(key,value) VALUES ('home_region','beijing')")


def setting(db: sqlite3.Connection, key: str, default: str = "") -> str:
    row = db.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    return row[0] if row else default


def set_setting(db: sqlite3.Connection, key: str, value: str) -> None:
    db.execute("INSERT INTO settings(key,value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, value))


def save_line(db: sqlite3.Connection, payload: dict) -> int:
    line = payload.get("line", {})
    items = payload.get("stations", [])
    line_id = str(line.get("id", "")).strip()
    line_name = str(line.get("name", "")).strip()
    if not line_id or not line_name or not isinstance(items, list) or len(items) < 2:
        raise ValueError("线路需要 id、name 和至少两个站点")
    coordinate_type = "geo" if all("lat" in s and "lon" in s for s in items) else "schematic"
    if coordinate_type == "geo":
        lons = [float(s["lon"]) for s in items]
        lats = [float(s["lat"]) for s in items]
        x_min, x_max = min(lons), max(lons)
        y_min, y_max = min(lats), max(lats)
    normalized = []
    seen_ids: set[str] = set()
    seen_positions: set[int] = set()
    for index, item in enumerate(items):
        station_id = str(item.get("id", "")).strip()
        name = str(item.get("name", "")).strip()
        position = int(item.get("order", index))
        if not station_id or not name or station_id in seen_ids or position in seen_positions:
            raise ValueError("站点 id、name、order 必须存在且互不重复")
        seen_ids.add(station_id)
        seen_positions.add(position)
        if coordinate_type == "geo":
            x = 10 + 80 * (float(item["lon"]) - x_min) / max(x_max - x_min, 1e-9)
            y = 90 - 80 * (float(item["lat"]) - y_min) / max(y_max - y_min, 1e-9)
        else:
            x, y = float(item["x"]), float(item["y"])
        if not (0 <= x <= 100 and 0 <= y <= 100):
            raise ValueError("示意坐标 x、y 必须在 0 到 100 之间")
        segment_seconds = int(item.get("segment_seconds", 150))
        if segment_seconds < 20 or segment_seconds > 3600:
            raise ValueError("segment_seconds 应在 20 到 3600 秒之间")
        lat = float(item["lat"]) if coordinate_type == "geo" else None
        lon = float(item["lon"]) if coordinate_type == "geo" else None
        normalized.append((station_id, line_id, name, position, x, y, segment_seconds, lat, lon))
    db.execute("DELETE FROM stations WHERE line_id=?", (line_id,))
    db.execute(
        "INSERT INTO lines(id,name,is_loop,coordinate_type,source_note,color) VALUES (?,?,?,?,?,?) "
        "ON CONFLICT(id) DO UPDATE SET name=excluded.name,is_loop=excluded.is_loop,coordinate_type=excluded.coordinate_type,source_note=excluded.source_note,color=excluded.color",
        (line_id, line_name, int(bool(line.get("loop", False))), coordinate_type, str(line.get("source_note", "用户提供的数据")), str(line.get("color", "#111111"))),
    )
    db.executemany(
        "INSERT INTO stations(id,line_id,name,position,x,y,segment_seconds,lat,lon) VALUES (?,?,?,?,?,?,?,?,?)",
        normalized,
    )
    return len(normalized)


def line_data(db: sqlite3.Connection) -> list[dict]:
    lines = []
    for line in db.execute("SELECT * FROM lines ORDER BY id"):
        stations = [dict(row) for row in db.execute("SELECT * FROM stations WHERE line_id=? ORDER BY position", (line["id"],))]
        lines.append({**dict(line), "stations": stations})
    return lines


def add_issue(db: sqlite3.Connection, code: str, detail: str, source: str) -> None:
    db.execute("INSERT INTO issues(code,detail,source,received_at) VALUES (?,?,?,?)", (code, detail, source, iso(now())))
    db.execute("DELETE FROM issues WHERE id NOT IN (SELECT id FROM issues ORDER BY id DESC LIMIT 500)")


QUALITY_FIELDS = ("attempted", "accepted", "stale", "duplicate", "out_of_order", "missing_fields", "unmatched")


def record_source_error(source: str) -> None:
    with DB_LOCK, connect() as db:
        db.execute("INSERT INTO quality_batches(line_id,source,received_at,attempted,source_error) VALUES (NULL,?,?,1,1)", (source, iso(now())))
        db.execute("DELETE FROM quality_batches WHERE id NOT IN (SELECT id FROM quality_batches ORDER BY id DESC LIMIT 100000)")


def ingest_rows(rows: list[dict], source: str, change_mode: bool = True) -> dict:
    counts = {key: 0 for key in ("accepted", "stale", "duplicate", "out_of_order", "missing_fields", "unmatched")}
    per_line: dict[str | None, dict[str, int]] = {}
    required = ("train_id", "line_id", "direction", "current_station", "next_station", "observed_at")
    with DB_LOCK, connect() as db:
        known_line_ids = {row[0] for row in db.execute("SELECT id FROM lines")}
        for row in rows:
            raw_line_id = str(row.get("line_id", "")).strip() if isinstance(row, dict) else ""
            line_bucket = raw_line_id if raw_line_id in known_line_ids else None
            metric = per_line.setdefault(line_bucket, {key: 0 for key in QUALITY_FIELDS})
            metric["attempted"] += 1
            if not isinstance(row, dict) or any(row.get(key) in (None, "") for key in required) or (row.get("remaining_seconds") in (None, "") and not row.get("next_arrival_at")):
                counts["missing_fields"] += 1
                metric["missing_fields"] += 1
                add_issue(db, "missing_fields", "缺少列车、线路、方向、站点、观测时间或剩余时间", source)
                continue
            try:
                train_id = str(row["train_id"]).strip()
                line_id = str(row["line_id"]).strip()
                direction = int(row["direction"])
                observed = parse_time(row["observed_at"])
                current = str(row["current_station"]).strip()
                next_station = str(row["next_station"]).strip()
                remaining = int(row["remaining_seconds"]) if row.get("remaining_seconds") not in (None, "") else round((parse_time(row["next_arrival_at"]) - observed).total_seconds())
                if direction not in (-1, 1) or remaining < 0 or remaining > 3600:
                    raise ValueError("方向或剩余秒数不合法")
            except (ValueError, TypeError, KeyError) as exc:
                counts["missing_fields"] += 1
                metric["missing_fields"] += 1
                add_issue(db, "missing_fields", f"字段格式不正确：{exc}", source)
                continue
            stations = db.execute("SELECT id,position FROM stations WHERE line_id=? ORDER BY position", (line_id,)).fetchall()
            line = db.execute("SELECT is_loop FROM lines WHERE id=?", (line_id,)).fetchone()
            station_ids = [s["id"] for s in stations]
            if not line or current not in station_ids or next_station not in station_ids:
                counts["unmatched"] += 1
                metric["unmatched"] += 1
                add_issue(db, "unmatched", f"{train_id} 的线路或站点无法匹配", source)
                continue
            current_index = station_ids.index(current)
            expected = current_index + direction
            if line["is_loop"]:
                expected %= len(station_ids)
            if not 0 <= expected < len(station_ids) or station_ids[expected] != next_station:
                counts["unmatched"] += 1
                metric["unmatched"] += 1
                add_issue(db, "unmatched", f"{train_id} 的下一站与方向/站序不一致", source)
                continue
            previous = db.execute("SELECT observed_at FROM updates WHERE train_id=? ORDER BY observed_at DESC LIMIT 1", (train_id,)).fetchone()
            if previous and observed < parse_time(previous["observed_at"]):
                counts["out_of_order"] += 1
                metric["out_of_order"] += 1
                add_issue(db, "out_of_order", f"{train_id} 的观测时间早于已接收更新", source)
                continue
            exists = db.execute(
                "SELECT 1 FROM updates WHERE train_id=? AND observed_at=? AND current_station=? AND next_station=?",
                (train_id, iso(observed), current, next_station),
            ).fetchone()
            if exists:
                counts["duplicate"] += 1
                metric["duplicate"] += 1
                add_issue(db, "duplicate", f"{train_id} 的更新重复", source)
                continue
            if (now() - observed).total_seconds() > STALE_SECONDS or (observed - now()).total_seconds() > 60:
                counts["stale"] += 1
                metric["stale"] += 1
                add_issue(db, "stale", f"{train_id} 的更新已过期或时间超前", source)
                continue
            db.execute(
                "INSERT INTO updates(train_id,line_id,direction,current_station,next_station,observed_at,remaining_seconds,source,received_at) VALUES (?,?,?,?,?,?,?,?,?)",
                (train_id, line_id, direction, current, next_station, iso(observed), remaining, source, iso(now())),
            )
            counts["accepted"] += 1
            metric["accepted"] += 1
        for line_id, metric in per_line.items():
            db.execute(
                "INSERT INTO quality_batches(line_id,source,received_at,attempted,accepted,stale,duplicate,out_of_order,missing_fields,unmatched) VALUES (?,?,?,?,?,?,?,?,?,?)",
                (line_id, source, iso(now()), *(metric[key] for key in QUALITY_FIELDS)),
            )
        db.execute("DELETE FROM quality_batches WHERE id NOT IN (SELECT id FROM quality_batches ORDER BY id DESC LIMIT 100000)")
        if change_mode and counts["accepted"]:
            set_setting(db, "mode", "external")
            db.execute("DELETE FROM updates WHERE train_id LIKE 'DEMO-%'")
        db.execute("DELETE FROM updates WHERE id NOT IN (SELECT id FROM updates ORDER BY id DESC LIMIT 10000)")
    return counts


def demo_rows() -> list[dict]:
    """每分钟生成新观测；仅用于展示处理链路，不代表真实列车。"""
    tick = int(now().timestamp() // POLL_SECONDS)
    observed = iso(now())
    with DB_LOCK, connect() as db:
        stations = [r["id"] for r in db.execute("SELECT id FROM stations WHERE line_id='2' ORDER BY position")]
    if len(stations) < 4:
        return []
    rows = []
    for offset, direction, name in ((0, 1, "DEMO-A"), (6, 1, "DEMO-B"), (10, -1, "DEMO-C"), (15, -1, "DEMO-D")):
        current_index = (tick // 2 * direction + offset) % len(stations)
        rows.append({
            "train_id": name, "line_id": "2", "direction": direction,
            "current_station": stations[current_index],
            "next_station": stations[(current_index + direction) % len(stations)],
            "observed_at": observed, "remaining_seconds": 110 - (tick % 2) * 60,
        })
    return rows


def parse_payload(payload: dict) -> tuple[str, object]:
    kind = str(payload.get("kind", "updates"))
    fmt = str(payload.get("format", "json"))
    content = payload.get("content")
    if isinstance(content, str):
        if fmt == "csv":
            data = list(csv.DictReader(io.StringIO(content)))
        else:
            data = json.loads(content)
    else:
        data = content
    if kind == "stations":
        if isinstance(data, list):
            first = data[0] if data else {}
            data = {"line": {"id": first.get("line_id"), "name": first.get("line_name"), "loop": str(first.get("loop", "false")).lower() in ("true", "1", "yes")}, "stations": data}
        if not isinstance(data, dict):
            raise ValueError("站点数据应为线路对象或 CSV")
        return kind, data
    if kind != "updates":
        raise ValueError("kind 只能是 stations 或 updates")
    if isinstance(data, dict):
        data = data.get("updates", [])
    if not isinstance(data, list) or len(data) > 5000:
        raise ValueError("更新数据应为至多 5000 条记录的数组")
    return kind, data


def latest_updates(db: sqlite3.Connection) -> list[dict]:
    rows = db.execute(
        "SELECT u.* FROM updates u JOIN (SELECT train_id,MAX(observed_at) AS latest FROM updates GROUP BY train_id) x ON u.train_id=x.train_id AND u.observed_at=x.latest ORDER BY u.observed_at DESC"
    ).fetchall()
    result = []
    for row in rows:
        item = dict(row)
        item["age_seconds"] = max(0, round((now() - parse_time(item["observed_at"])).total_seconds()))
        item["fresh"] = item["age_seconds"] <= STALE_SECONDS
        result.append(item)
    return result


def regional_health_snapshot(region: dict, window: str, line_filter: str) -> dict:
    lines=region.get("lines",[])
    report=read_report(DATA,region['quality_report_id']) if region.get('quality_report_id') else None
    counts_by_line={}
    for line in lines:
        stations=line.get("stations",[])
        attempted=len(stations)
        named=sum(bool(s.get("id") and s.get("name")) for s in stations)
        located=sum(bool(s.get("id") and s.get("name") and s.get("lat") is not None and s.get("lon") is not None) for s in stations)
        missing=max(0,attempted-named)
        unmatched=max(0,named-located)
        counts_by_line[line["id"]]={"attempted":attempted,"accepted":located,"stale":0,"duplicate":0,"out_of_order":0,"missing_fields":missing,"unmatched":unmatched,"source_error":0,"success_rate":located/attempted if attempted else None,"matched_rate":located/(attempted-missing) if attempted>missing else None,"stale_rate":None,"duplicate_rate":None,"out_of_order_rate":None,"missing_fields_rate":missing/attempted if attempted else None}
    all_counts={key:sum(value.get(key,0) for value in counts_by_line.values()) for key in ("attempted","accepted","stale","duplicate","out_of_order","missing_fields","unmatched","source_error")}
    all_counts["success_rate"]=all_counts["accepted"]/all_counts["attempted"] if all_counts["attempted"] else None
    all_counts["matched_rate"]=all_counts["accepted"]/max(1,all_counts["attempted"]-all_counts["missing_fields"]) if all_counts["attempted"]>all_counts["missing_fields"] else None
    all_counts["stale_rate"]=all_counts["duplicate_rate"]=all_counts["out_of_order_rate"]=None
    all_counts["missing_fields_rate"]=all_counts["missing_fields"]/all_counts["attempted"] if all_counts["attempted"] else None
    if report:
        alias=next((line.get('route_id') or line.get('physical_line_id') or line['id'] for line in lines if line['id']==line_filter),line_filter)
        line_filter=alias
        palette={line.get('route_id') or line.get('physical_line_id') or line['id']:line.get('color','#111') for line in lines}
        counts_by_line={key:health_counts(report_stats(report,key)) for key in report['scopes']}
        lines=[{'id':key,'name':value['name'],'color':palette.get(key,'#777')} for key,value in report['scopes'].items()]
        all_counts=health_counts(report['totals'])
    if line_filter!="all" and line_filter not in counts_by_line: raise ValueError("线路不存在")
    selected=all_counts if line_filter=="all" else counts_by_line[line_filter]
    history=region.get("quality_history") or [region_quality_record(region)]
    imported=region.get("imported_at")
    observed=history[-1].get("time") if history else imported
    source=region.get("source",{})
    line_items=[]
    for line in lines:
        line_items.append({"id":line["id"],"name":line.get("name",line["id"]),"color":line.get("color","#111"),"last_received_at":imported,"last_observed_at":observed,**counts_by_line[line["id"]]})
    duration_seconds=3600 if window=="1h" else 86400
    duration=duration_seconds
    bucket_seconds=300 if window=="1h" else 3600
    current=now(); first=int(current.timestamp())//bucket_seconds*bucket_seconds-(duration//bucket_seconds-1)*bucket_seconds
    series=[]
    for index in range(duration//bucket_seconds):
        value={"time":iso(datetime.fromtimestamp(first+index*bucket_seconds,BEIJING)),"success_rate":None,"matched_rate":None,"stale_rate":None,"duplicate_rate":None,"out_of_order_rate":None,"missing_fields_rate":None,'discard_rate':None}
        series.append(value)
    cutoff=current-timedelta(seconds=duration_seconds)
    for entry in history:
        try:
            timepoint=parse_time(entry.get("time"))
            if timepoint<cutoff: continue
            stamp=int(timepoint.timestamp())//bucket_seconds*bucket_seconds
            index=round((stamp-first)/bucket_seconds)
            if not 0<=index<len(series): continue
            if report:
                if entry.get('quality_basis')!='raw_import_records':continue
                item=entry.get('all',{}) if line_filter=='all' else entry.get('lines',{}).get(line_filter,{})
                for metric in ('success_rate','duplicate_rate','out_of_order_rate','missing_fields_rate','discard_rate'):series[index][metric]=item.get(metric)
                continue
            values=entry.get("lines",{})
            if line_filter=="all":
                records=list(values.values());attempted=sum(int(item.get("attempted",0)) for item in records);accepted=sum(int(item.get("accepted",0)) for item in records);missing=sum(int(item.get("missing_fields",0)) for item in records)
            else:
                item=values.get(line_filter,{})
                attempted=int(item.get("attempted",0));accepted=int(item.get("accepted",0));missing=int(item.get("missing_fields",0))
            series[index]["success_rate"]=accepted/attempted if attempted else None
            series[index]["matched_rate"]=accepted/(attempted-missing) if attempted>missing else None
            series[index]["missing_fields_rate"]=missing/attempted if attempted else None
        except (ValueError,TypeError): continue
    is_osm=source.get("kind")=="osm"
    note="OSM 路线几何校验：比例按带有效坐标的线路站点数计算；GTFS 时刻表及实时数据质量指标不适用。" if is_osm else "静态 GTFS 导入校验：解析成功率按带坐标站点占比，匹配率按具有完整站点字段的坐标匹配占比。未接入实时更新的过期、重复、乱序指标不适用。"
    if source.get("kind")=="openmetro":note="OpenMetro 网络导入校验：按线路与站点字段、坐标完整度统计；站间时间来自数据源记录。首末班车不是完整时刻表，实时更新指标不适用。"
    if report:note='导入记录保留率 = 有效记录 ÷（原始记录 − 未使用记录）；丢弃比例采用同一分母。警告单独展示，记录保留不代表符合全部标准。原始错误与关联丢弃均计入，合法反向几何合并不计为重复错误。新趋势不混入旧版站点坐标统计；未接入实时更新时，过期指标不适用。'
    else:note+=' 旧导入未保存原始丢弃记录，当前比例只反映已解析站点；更新或重新导入后可获得完整报告。'
    return {"window":window,"line_id":line_filter,"generated_at":iso(current),"bucket_seconds":bucket_seconds,"lines":line_items,"selected":selected,"series":series,"health_mode":"osm" if is_osm else "static_gtfs","region":region.get("region"),"source":source,"quality_report_id":report['id'] if report else None,"quality_basis":"raw_import_records" if report else "parsed_stations","note":note}


def health_snapshot(window: str, line_filter: str) -> dict:
    if window not in ("1h", "24h"):
        raise ValueError("window 只能是 1h 或 24h")
    home_id=selected_home_id()
    region=load_region(home_id) if home_id!="beijing" else None
    if region:
        return regional_health_snapshot(region,window,line_filter)
    duration_seconds = 3600 if window == "1h" else 86400
    bucket_seconds = 300 if window == "1h" else 3600
    current = now()
    cutoff = current - timedelta(seconds=duration_seconds)
    with DB_LOCK, connect() as db:
        lines = [dict(row) for row in db.execute("SELECT id,name,color FROM lines ORDER BY name")]
        rows = [dict(row) for row in db.execute(
            "SELECT line_id,received_at,attempted,accepted,stale,duplicate,out_of_order,missing_fields,unmatched,source_error "
            "FROM quality_batches WHERE received_at>=? ORDER BY received_at", (iso(cutoff),)
        )]
        last_observed = {row["line_id"]: row["last_observed"] for row in db.execute(
            "SELECT line_id,MAX(observed_at) AS last_observed FROM updates GROUP BY line_id"
        )}
        last_received = {row["line_id"]: row["last_received"] for row in db.execute(
            "SELECT line_id,MAX(received_at) AS last_received FROM quality_batches WHERE line_id IS NOT NULL GROUP BY line_id"
        )}

    count_fields = ("attempted", "accepted", "stale", "duplicate", "out_of_order", "missing_fields", "unmatched", "source_error")
    def empty_counts() -> dict[str, int]:
        return {field: 0 for field in count_fields}
    def add_counts(target: dict[str, int], row: dict) -> None:
        for field in count_fields:
            target[field] += int(row.get(field) or 0)
    def rates(counts: dict[str, int]) -> dict:
        attempted = counts["attempted"]
        data_attempted = max(0, attempted - counts["source_error"])
        matchable = max(0, data_attempted - counts["missing_fields"])
        return {
            **counts,
            "success_rate": counts["accepted"] / attempted if attempted else None,
            "matched_rate": max(0, matchable - counts["unmatched"]) / matchable if matchable else None,
            "stale_rate": counts["stale"] / data_attempted if data_attempted else None,
            "duplicate_rate": counts["duplicate"] / data_attempted if data_attempted else None,
            "out_of_order_rate": counts["out_of_order"] / data_attempted if data_attempted else None,
            "missing_fields_rate": counts["missing_fields"] / data_attempted if data_attempted else None,
        }

    line_counts = {line["id"]: empty_counts() for line in lines}
    total_counts = empty_counts()
    end_bucket = int(current.timestamp()) // bucket_seconds * bucket_seconds
    bucket_count = duration_seconds // bucket_seconds
    first_bucket = end_bucket - (bucket_count - 1) * bucket_seconds
    buckets = {first_bucket + i * bucket_seconds: empty_counts() for i in range(bucket_count)}
    for row in rows:
        add_counts(total_counts, row)
        if row["line_id"] in line_counts:
            add_counts(line_counts[row["line_id"]], row)
        elif row["line_id"] is None:
            # Feed-level polling failures affect each line's source availability.
            if row["source_error"]:
                for metrics in line_counts.values():
                    metrics["source_error"] += int(row["source_error"])
                    metrics["attempted"] += int(row["source_error"])
        stamp = int(parse_time(row["received_at"]).timestamp()) // bucket_seconds * bucket_seconds
        if stamp in buckets:
            add_counts(buckets[stamp], row)

    line_items = []
    for line in lines:
        metrics = rates(line_counts[line["id"]])
        line_items.append({
            "id": line["id"], "name": line["name"].replace("北京地铁 ", ""), "color": line["color"],
            "last_received_at": last_received.get(line["id"]), "last_observed_at": last_observed.get(line["id"]),
            **metrics,
        })
    if line_filter == "all":
        selected_counts = total_counts
    else:
        selected_counts = line_counts.get(line_filter)
        if selected_counts is None:
            raise ValueError("线路不存在")
    series_source = buckets
    if line_filter != "all":
        series_source = {stamp: empty_counts() for stamp in buckets}
        for row in rows:
            if row["line_id"] == line_filter or (row["line_id"] is None and row["source_error"]):
                stamp = int(parse_time(row["received_at"]).timestamp()) // bucket_seconds * bucket_seconds
                if stamp in series_source:
                    add_counts(series_source[stamp], row)
    series = []
    for stamp, counts in series_source.items():
        point = rates(counts)
        point["time"] = iso(datetime.fromtimestamp(stamp, BEIJING))
        series.append(point)
    return {
        "window": window, "line_id": line_filter, "generated_at": iso(current),
        "bucket_seconds": bucket_seconds, "lines": line_items,
        "selected": rates(selected_counts), "series": series,
    }


def predictions(db: sqlite3.Connection, line_id: str, station_id: str) -> list[dict]:
    line = db.execute("SELECT * FROM lines WHERE id=?", (line_id,)).fetchone()
    stations = [dict(s) for s in db.execute("SELECT * FROM stations WHERE line_id=? ORDER BY position", (line_id,))]
    station_ids = [s["id"] for s in stations]
    if not line or station_id not in station_ids:
        raise ValueError("线路或站点不存在")
    answer = []
    for train in latest_updates(db):
        if train["line_id"] != line_id or not train["fresh"] or train["next_station"] not in station_ids:
            continue
        index = station_ids.index(train["next_station"])
        remaining = train["remaining_seconds"] - train["age_seconds"]
        max_hops = len(stations) if line["is_loop"] else len(stations) - 1
        for hop in range(max_hops):
            if index < 0 or index >= len(stations):
                break
            if station_ids[index] == station_id:
                if remaining >= -30:
                    seconds = max(0, remaining)
                    answer.append({"train_id": train["train_id"], "direction": train["direction"], "eta_seconds": seconds, "eta_minutes": math.ceil(seconds / 60), "arrival_at": iso(now() + timedelta(seconds=seconds)), "observed_at": train["observed_at"], "source": train["source"], "hops": hop + 1})
                break
            next_index = index + train["direction"]
            if line["is_loop"]:
                next_index %= len(stations)
            if not 0 <= next_index < len(stations):
                break
            segment = stations[index]["segment_seconds"] if train["direction"] == 1 else stations[next_index]["segment_seconds"]
            remaining += segment
            index = next_index
    return sorted(answer, key=lambda item: item["eta_seconds"])[:6]


def snapshot() -> dict:
    home_id=selected_home_id()
    region=load_region(home_id) if home_id!="beijing" else None
    home_cities=home_city_options()
    with DB_LOCK, connect() as db:
        issues = [dict(row) for row in db.execute("SELECT * FROM issues ORDER BY id DESC LIMIT 12")]
        counts = {row["code"]: row["n"] for row in db.execute("SELECT code,COUNT(*) n FROM issues GROUP BY code")}
        trains = latest_updates(db)
        if region:
            return {"now":iso(now()),"mode":"regional","home_region":"active","home_city_id":home_id,"home_city":region.get("region",{}).get("city","地区"),"available_home_cities":home_cities,"region":region.get("region"),"source":region.get("source"),"transport_summary":region.get('transport_summary',[]),"transport_note":region.get('transport_note',''),"routing_info":region.get("routing_info"),"source_status":f"{region.get('source',{}).get('name','数据源')} · 导入于 {region.get('imported_at','未知')}","poll_seconds":POLL_SECONDS,"stale_seconds":STALE_SECONDS,"source_url":"","lines":region.get("lines",[]),"trains":[],"issues":[],"issue_counts":{},"translations":region.get("translations",{})}
        return {"now": iso(now()), "mode": setting(db, "mode", "demo"), "home_region":"beijing", "home_city_id":"beijing", "home_city":"北京", "available_home_cities":home_cities, "region":None, "source_url": setting(db, "source_url"), "source_status": setting(db, "source_status", "等待首次采集"), "lines": line_data(db), "trains": trains, "issues": issues, "issue_counts": counts}


def collect_once() -> None:
    with DB_LOCK, connect() as db:
        mode = setting(db, "mode", "demo")
        source_url = setting(db, "source_url")
        source_kind = setting(db, "source_kind", "updates")
        source_format = setting(db, "source_format", "json")
    if mode == "demo":
        result = ingest_rows(demo_rows(), "演示生成器", change_mode=False)
        status = f"演示更新：接收 {result['accepted']} 条"
    elif source_url:
        try:
            request = urllib.request.Request(source_url, headers={"User-Agent": "BeijingTransitLab/0.1"})
            with urllib.request.urlopen(request, timeout=10) as response:
                content = response.read(2_000_001)
            if len(content) > 2_000_000:
                raise ValueError("数据源响应超过 2 MB")
            kind, data = parse_payload({"kind": source_kind, "format": source_format, "content": content.decode("utf-8-sig")})
            if kind == "stations":
                with DB_LOCK, connect() as db:
                    count = save_line(db, data)
                status = f"线路更新：{count} 站"
            else:
                result = ingest_rows(data, source_url, change_mode=False)
                status = f"实时更新：接收 {result['accepted']} 条；异常 {sum(v for k,v in result.items() if k != 'accepted')} 条"
        except (ValueError, urllib.error.URLError, TimeoutError, UnicodeError, json.JSONDecodeError) as exc:
            status = f"采集失败：{exc}"
            with DB_LOCK, connect() as db:
                add_issue(db, "source_error", status, source_url)
            record_source_error(source_url)
    else:
        status = "外部数据模式；等待上传文件或配置数据源"
    with DB_LOCK, connect() as db:
        set_setting(db, "source_status", f"{iso(now())} · {status}")


def collector_loop() -> None:
    while True:
        try:
            refresh_catalog_if_due(DATA,_http_bytes)
            collect_once()
            threading.Thread(target=auto_cleanup,args=(DATA.parent,),name="storage-reclaim",daemon=True).start()
            threading.Thread(target=refresh_saved_cities,name="saved-city-refresh",daemon=True).start()
        except Exception as exc:  # Keep the local server available after a bad feed.
            with DB_LOCK, connect() as db:
                set_setting(db, "source_status", f"{iso(now())} · 采集异常：{exc}")
            record_source_error("采集线程")
        time.sleep(POLL_SECONDS)


class Handler(BaseHTTPRequestHandler):
    def send_json(self, value: object, status: int = 200) -> None:
        body = json.dumps(value, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def read_json(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0 or length > 3_000_000:
            raise ValueError("请求体须在 1 B 到 3 MB 之间")
        value = json.loads(self.rfile.read(length).decode("utf-8"))
        if not isinstance(value, dict):
            raise ValueError("请求体需要 JSON 对象")
        return value

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        try:
            if parsed.path == "/api/state":
                self.send_json(snapshot())
            elif parsed.path == '/api/storage':
                query=urllib.parse.parse_qs(parsed.query)
                with exclusive():
                    value=storage_plan(DATA.parent,downloads=query.get('downloads',['0'])[0]=='1',
                                       diagnostics=query.get('diagnostics',['0'])[0]=='1',
                                       unused_maps=query.get('unused_maps',['1'])[0]=='1')
                    value.update(storage_inventory(DATA.parent))
                self.send_json(value)
            elif parsed.path == "/api/regions/search":
                query=urllib.parse.parse_qs(parsed.query)
                self.send_json(search_region(query.get("country",[""])[0],query.get("city",[""])[0],query.get('city_choice',[''])[0]))
            elif parsed.path == '/api/regions/cities':
                query=urllib.parse.parse_qs(parsed.query)
                self.send_json(available_region_cities(query.get('country',[''])[0]))
            elif parsed.path == '/api/regions/outline':
                query=urllib.parse.parse_qs(parsed.query)
                country=query.get('country',[''])[0];identifier=query.get('city_choice',[''])[0]
                choice=next((item for item in available_region_cities(country).get('cities',[]) if choice_matches(item,identifier)),None)
                if not choice:raise ValueError('请先选择一个有效城市。')
                result=CITY_BACKGROUNDS.outline(choice['country_code'],choice['name'],choice['subdivision'],choice['bounds'],query.get('retry',['0'])[0]=='1',choice.get('map_detail'))
                self.send_json(result)
            elif parsed.path == "/api/regions/active":
                query=urllib.parse.parse_qs(parsed.query)
                self.send_json(public_region(load_region(query.get("city_id",[None])[0]) or {"region":None,"lines":[],"source":None}))
            elif parsed.path == "/api/regions/boundaries":
                query=urllib.parse.parse_qs(parsed.query)
                bounds=[float(value) for value in query['bounds'][0].split(',')] if query.get('bounds') else None
                country=query.get('country',[''])[0];code=country_code(country);city=canonical_city(query.get('city',[''])[0])
                identifier=query.get('city_choice',[''])[0]
                choices=available_region_cities(country).get('cities',[]) if code else []
                context=next((item for item in choices if choice_matches(item,identifier) and canonical_city(item['name'])==city),None) if identifier else None
                if not identifier:
                    # Older saved cities may predate selection identifiers. Only
                    # infer an exact city name, never a nearby catalog bbox.
                    matching=[item for item in choices if canonical_city(item['name'])==city]
                    context=next((item for item in matching if item['profile']),None)
                    if context is None and len(matching)==1:context=matching[0]
                if context:code=context['country_code']
                station_points=None
                if query.get('city_id'):
                    network=load_region(query['city_id'][0])
                    saved=(network or {}).get('region',{})
                    if (not network or canonical_city(saved.get('directory_city') or saved.get('city',''))!=city
                            or saved.get('country_code')!=code):
                        raise ValueError('背景请求与保存的城市不一致，请重新选择城市。')
                    points=sorted({(float(p['lon']),float(p['lat'])) for line in network.get('lines',[]) for p in line.get('stations',[])
                                   if not p.get('is_shape_point') and p.get('lon') is not None and p.get('lat') is not None
                                   and math.isfinite(float(p['lon'])) and math.isfinite(float(p['lat']))})
                    if not points:
                        points=sorted({(float(p['lon']),float(p['lat'])) for line in network.get('lines',[]) for p in line.get('stations',[])
                                       if p.get('lon') is not None and p.get('lat') is not None
                                       and math.isfinite(float(p['lon'])) and math.isfinite(float(p['lat']))})
                    # Bound polygon checks on large feeds; keep every stop on
                    # normal networks and spatially spread larger samples.
                    station_points=points if len(points)<=1000 else [points[len(points)*i//1000] for i in range(1000)]
                self.send_json(CITY_BACKGROUNDS.get(code,city,query.get('retry',['0'])[0]=='1',bounds,context,station_points))
            elif parsed.path == "/api/home-region":
                self.send_json({"selected":selected_home_id(),"cities":home_city_options()})
            elif parsed.path == "/api/regions/realtime":
                query=urllib.parse.parse_qs(parsed.query)
                self.send_json(get_realtime(query.get("source_id",[""])[0],query.get("api_key",[""])[0]))
            elif parsed.path == "/api/health":
                query = urllib.parse.parse_qs(parsed.query)
                self.send_json(health_snapshot(query.get("window", ["1h"])[0], query.get("line_id", ["all"])[0]))
            elif parsed.path in ('/api/quality/report','/api/quality/issues'):
                query=urllib.parse.parse_qs(parsed.query)
                report_id=query.get('report_id',[''])[0]
                if not report_id:
                    city_id=query.get('city_id',[selected_home_id()])[0]
                    region=load_region(city_id) if city_id!='beijing' else None
                    report_id=region.get('quality_report_id','') if region else ''
                if not report_id:
                    self.send_json({'report':None,'message':'此城市尚无原始导入质量报告。请更新所选城市或重新导入；内置演示网络的采集质量请查看上方统计。'})
                elif parsed.path.endswith('/issues'):
                    self.send_json(report_issues(DATA,report_id,**{key:query.get(key,[''])[0] for key in ('code','table','route_id','severity')},offset=query.get('offset',[0])[0],limit=query.get('limit',[50])[0]))
                else:self.send_json({'report':read_report(DATA,report_id)})
            elif parsed.path == "/api/history":
                with DB_LOCK, connect() as db:
                    rows = db.execute("SELECT v.*,s.name AS station_name,l.name AS line_name FROM views v LEFT JOIN stations s ON s.id=v.station_id AND s.line_id=v.line_id LEFT JOIN lines l ON l.id=v.line_id ORDER BY v.id DESC LIMIT 10").fetchall()
                self.send_json([dict(row) for row in rows])
            elif parsed.path == "/api/eta":
                query = urllib.parse.parse_qs(parsed.query)
                line_id = query.get("line_id", [""])[0]
                station_id = query.get("station_id", [""])[0]
                with DB_LOCK, connect() as db:
                    value = predictions(db, line_id, station_id)
                self.send_json({"line_id": line_id, "station_id": station_id, "predictions": value, "calculated_at": iso(now()), "disclaimer": "按最近一次列车观测和示意站间耗时估算；演示数据不是北京地铁官方实时数据。"})
            else:
                relative = "explore.html" if parsed.path=="/explore" else "index.html" if parsed.path in ("/", "/health") else parsed.path.lstrip("/")
                target = (WEB / relative).resolve()
                if not target.is_file() or WEB not in target.parents:
                    self.send_error(HTTPStatus.NOT_FOUND)
                    return
                mime = {".html": "text/html", ".css": "text/css", ".js": "text/javascript", ".svg": "image/svg+xml", ".png": "image/png", ".geojson": "application/geo+json"}.get(target.suffix, "application/octet-stream")
                data = target.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", f"{mime}; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
        except ValueError as exc:
            self.send_json({"error": str(exc)}, 400)

    def do_POST(self) -> None:
        try:
            body = self.read_json()
            if self.path == '/api/storage/cleanup':
                if any(key not in ('downloads','diagnostics','unused_maps') for key in body) or any(type(v) is not bool for v in body.values()):
                    raise ValueError('清理选项无效')
                self.send_json(storage_cleanup(DATA.parent,**body))
            elif self.path == "/api/regions/select":
                result=select_region_source(str(body.get("source_id","")),str(body.get("api_key","")),str(body.get("country","日本")),str(body.get("city","东京")),city_choice=str(body.get('city_choice','')))
                self.send_json(public_region(result))
            elif self.path == "/api/journey":
                self.send_json(journey_query(body))
            elif self.path == '/api/quality/canonical':
                self.send_json({'report':attach_canonical_report(DATA,str(body.get('report_id','')),body.get('report'),str(body.get('feed_sha256','')))})
            elif self.path == "/api/home-region":
                choice=home_region_choice(body)
                if choice=="active":choice=CITY_STORE.latest_id() or ""
                if not choice or choice!="beijing" and not load_region(choice):raise ValueError("未找到该已保存城市，请先导入线路")
                with DB_LOCK,connect() as db:set_setting(db,"home_region",choice)
                self.send_json(snapshot())
            elif self.path == "/api/home-region/delete":
                city_id=str(body.get("region_id") or selected_home_id())
                if city_id=="beijing":raise ValueError("北京为内置城市，不能删除")
                with exclusive():
                    deleted=CITY_STORE.delete(city_id)
                threading.Thread(target=auto_cleanup,args=(DATA.parent,),daemon=True).start()
                with DB_LOCK,connect() as db:
                    if setting(db,"home_region","beijing") in (city_id,"active"):set_setting(db,"home_region","beijing")
                self.send_json({"deleted":deleted["name"],"deleted_id":city_id,"home_city_id":selected_home_id(),"cities":home_city_options()})
            elif self.path == "/api/home-region/update":
                city_id=str(body.get("region_id") or selected_home_id())
                if city_id=="beijing":raise ValueError("请在地区数据源页导入北京网络，或选择已保存城市更新")
                result=update_saved_city(city_id,str(body.get("api_key","")))
                self.send_json({"updated":result["region"]["city"],"city_id":result["city_id"],"imported_at":result["imported_at"]})
            elif self.path == "/api/regions/realtime":
                self.send_json(get_realtime(str(body.get("source_id","")),str(body.get("api_key",""))))
            elif self.path == "/api/regions/translate":
                texts=body.get("texts",[])
                if not isinstance(texts,list): raise ValueError("texts 必须是文本列表")
                self.send_json(translate_names(texts,str(body.get("source_language","")),str(body.get("source_id","")),str(body.get("imported_at","")),str(body.get("city_id",""))))
            elif self.path == "/api/import":
                kind, data = parse_payload(body)
                if kind == "stations":
                    with DB_LOCK, connect() as db:
                        count = save_line(db, data)
                    self.send_json({"kind": kind, "imported": count})
                else:
                    self.send_json({"kind": kind, "counts": ingest_rows(data, "手动导入")})
            elif self.path == "/api/source":
                url = str(body.get("url", "")).strip()
                parsed = urllib.parse.urlparse(url)
                if url and parsed.scheme not in ("http", "https"):
                    raise ValueError("数据源只能使用 HTTP 或 HTTPS")
                if len(url) > 2048:
                    raise ValueError("URL 过长")
                fmt = str(body.get("format", "json"))
                if fmt not in ("json", "csv"):
                    raise ValueError("格式只能是 json 或 csv")
                with DB_LOCK, connect() as db:
                    set_setting(db, "source_url", url)
                    set_setting(db, "source_kind", "updates")
                    set_setting(db, "source_format", fmt)
                    set_setting(db, "mode", "external")
                    db.execute("DELETE FROM updates WHERE train_id LIKE 'DEMO-%'")
                if url:
                    threading.Thread(target=collect_once, daemon=True).start()
                self.send_json({"saved": True, "poll_seconds": POLL_SECONDS})
            elif self.path == "/api/history":
                line_id = str(body.get("line_id", ""))
                station_id = str(body.get("station_id", ""))
                with DB_LOCK, connect() as db:
                    found = db.execute("SELECT 1 FROM stations WHERE id=? AND line_id=?", (station_id, line_id)).fetchone()
                    if not found:
                        raise ValueError("线路或站点不存在")
                    db.execute("INSERT INTO views(line_id,station_id,viewed_at) VALUES (?,?,?)", (line_id, station_id, iso(now())))
                    db.execute("DELETE FROM views WHERE id NOT IN (SELECT id FROM views ORDER BY id DESC LIMIT 10)")
                self.send_json({"saved": True})
            elif self.path == "/api/demo/reset":
                with DB_LOCK, connect() as db:
                    set_setting(db, "mode", "demo")
                    set_setting(db, "source_url", "")
                    db.execute("DELETE FROM updates WHERE train_id LIKE 'DEMO-%'")
                collect_once()
                self.send_json({"mode": "demo"})
            else:
                self.send_json({"error": "接口不存在"}, 404)
        except (ValueError, json.JSONDecodeError, KeyError, TypeError, sqlite3.Error, urllib.error.URLError, TimeoutError, zipfile.BadZipFile, UnicodeError) as exc:
            self.send_json({"error": str(exc),**({'quality_report':exc.report} if isinstance(exc,QualityImportError) else {})}, 400)


class SingleInstanceHTTPServer(ThreadingHTTPServer):
    # Windows permits a second SO_REUSEADDR listener on the same port. That
    # served stale code and allowed an old Lille import to overwrite its fix.
    allow_reuse_address = False

    def server_bind(self):
        if hasattr(socket, 'SO_EXCLUSIVEADDRUSE'):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


def main() -> None:
    init_db()
    latest=CITY_STORE.latest_id()
    with DB_LOCK,connect() as db:
        if setting(db,"home_region","beijing")=="active":set_setting(db,"home_region",latest or "beijing")
    thread = threading.Thread(target=collector_loop, name="collector", daemon=True)
    thread.start()
    host = os.environ.get("TRANSIT_HOST", "127.0.0.1")
    port = int(os.environ.get("TRANSIT_PORT", "8765"))
    print(f"北京地铁数据实验台：http://{host}:{port}", flush=True)
    SingleInstanceHTTPServer((host, port), Handler).serve_forever()


if __name__ == "__main__":
    main()
