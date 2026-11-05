"""Country-wide open administrative datasets, spatially selected for a city."""
from __future__ import annotations

import hashlib
import json
import math
import re
import threading
import time
import urllib.parse
from pathlib import Path

from city_subdivisions import normalized_feature
from city_map_policy import city_boundary_names, city_key
from source_catalog import normalized
from albania_boundaries import asig_city_outer


ISO3 = dict(pair.split(':') for pair in (
    'JP:JPN CN:CHN US:USA GB:GBR FR:FRA CA:CAN AU:AUS NZ:NZL FI:FIN SE:SWE NO:NOR DK:DNK '
    'BE:BEL AT:AUT CZ:CZE PL:POL PT:PRT IE:IRL BR:BRA MX:MEX AR:ARG CL:CHL CO:COL PE:PER '
    'ZA:ZAF GR:GRC HU:HUN RO:ROU TR:TUR RU:RUS UA:UKR IL:ISR VN:VNM MO:MAC DE:DEU ES:ESP '
    'IT:ITA NL:NLD CH:CHE TW:TWN HK:HKG KR:KOR SG:SGP TH:THA MY:MYS ID:IDN IN:IND PH:PHL '
    'AE:ARE SA:SAU EG:EGY IS:ISL LU:LUX MT:MLT EE:EST LV:LVA LT:LTU SK:SVK SI:SVN HR:HRV '
    'RS:SRB BA:BIH ME:MNE AL:ALB MK:MKD BG:BGR CY:CYP GE:GEO AM:ARM AZ:AZE KZ:KAZ UZ:UZB '
    'PK:PAK BD:BGD LK:LKA NP:NPL MM:MMR KH:KHM LA:LAO MN:MNG NG:NGA KE:KEN MA:MAR TN:TUN '
    'TZ:TZA UG:UGA GH:GHA ET:ETH EC:ECU BO:BOL UY:URY PY:PRY VE:VEN PA:PAN CR:CRI GT:GTM '
    'DO:DOM PR:PRI JM:JAM CU:CUB SV:SLV HN:HND NI:NIC BH:BHR QA:QAT OM:OMN KW:KWT '
    'BY:BLR CG:COG DZ:DZA MC:MCO MD:MDA'
).split())
_LOCK = threading.Lock()
_DOWNLOAD_LOCKS = {}


def region_kind(code, canonical):
    kind = str(canonical or '').casefold()
    if 'electoral' in kind or 'constituenc' in kind:
        return '地方选区（非区县行政区）'
    if code == 'SG' or 'planning' in kind:
        return '规划区域（非行政区）'
    if 'statistic' in kind or 'census' in kind:
        return '统计区域（非行政区）'
    if not kind or kind == 'unknown':
        return '内部区域（源未标明类型）'
    return '区县等行政区'


def remote_json(fetch, directory, url, deadline, metadata=False, cached_only=False):
    key = hashlib.sha256(url.encode()).hexdigest()[:24]
    path = Path(directory) / f'global-source-{key}.json'
    if cached_only:
        # Read the last successfully saved geometry without waiting for an
        # unrelated national download or a geocoding server.
        try:return json.loads(path.read_text(encoding='utf-8'))
        except (OSError,ValueError) as error:raise ValueError('该行政边界尚未缓存') from error
    with _LOCK:
        lock = _DOWNLOAD_LOCKS.setdefault(key, threading.Lock())
    if not lock.acquire(timeout=max(0, deadline - time.monotonic())):
        raise ValueError('备用区划数据仍在下载，稍后可重试')
    try:
        cached = None
        if path.exists():
            try: cached = json.loads(path.read_text(encoding='utf-8'))
            except (OSError, ValueError): pass
        if cached is not None and time.time() - path.stat().st_mtime < 30 * 86400:
            return cached
        remaining = deadline - time.monotonic()
        if remaining < 2: raise ValueError('备用区划查询已达到时间上限')
        try:
            urls=[url]
            parsed=urllib.parse.urlparse(url)
            parts=parsed.path.split('/')
            if parsed.hostname=='github.com' and len(parts)>5 and parts[3]=='raw':
                urls.insert(0,'https://raw.githubusercontent.com/'+parts[1]+'/'+parts[2]+'/'+'/'.join(parts[4:]))
            error=None
            for download_url in urls:
                remaining=deadline-time.monotonic()
                if remaining<2:break
                try:
                    payload, _ = fetch(download_url, timeout=min(15 if metadata else 25,remaining),
                                       max_bytes=2_000_000 if metadata else 30_000_000)
                    # Git LFS pointers are not geometry; use the provider's
                    # redirecting download URL when the raw endpoint returns one.
                    if payload.startswith(b'version https://git-lfs'):raise ValueError('备用区划原始地址返回 LFS 指针')
                    error=None;break
                except (OSError,ValueError) as exc:error=exc
            if error is not None:raise error
            if remaining<2:raise ValueError('备用区划查询达到时间上限')
            data = json.loads(payload)
            if metadata:
                if not isinstance(data, list): raise ValueError('该国家暂无备用区划目录')
            elif data.get('type') != 'FeatureCollection' or not data.get('features'):
                raise ValueError('备用区划源未返回真实面边界')
            path.parent.mkdir(parents=True, exist_ok=True)
            temporary = path.with_suffix('.tmp')
            temporary.write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
            temporary.replace(path)
            return data
        except (OSError, ValueError):
            if cached is not None: return cached
            raise
    finally:
        lock.release()


def boundary_name_key(value):
    """Municipal labels are safe aliases; provinces/counties are not."""
    value=normalized(value)
    value=re.sub(r'^(?:municipality of|municipal council of)\s+','',value)
    value=re.sub(r'(?:\s+metropolitan municipality|\s+municipality|\s+municipal council)$','',value)
    return city_key(value)


def known_invalid_boundary(feature):
    # This PRT ADM2 Porto feature is a seven-vertex polygon located north of
    # the actual municipality. Do not reuse it as a city or fallback outline.
    identifier=str(feature.get('id') or (feature.get('properties') or {}).get('shapeID') or '')
    if identifier.removeprefix('geoboundaries-')=='2272694B36422085880740':return True
    if feature.get('properties',{}).get('outline') and identifier in (
            'geoboundaries-75397710B25312484100608','geoboundaries-10019604B30424798991477',
            'osm-relation-1255534','osm-relation-1250106'):
        # Vlorë's pre-reform city unit and Tirana's county/old city are not
        # the municipalities formed by the 2015 territorial reform.
        return True
    return False


def urban_governorate(code,names,properties):
    # Port Said is an urban governorate. This is an explicit identity mapping,
    # not a rule stripping "Governorate" from arbitrary Egyptian provinces.
    # SIS documents a boundary amendment in 2024; older geometry keeps its year.
    if code!='EG' or not names.intersection(boundary_name_key(value) for value in ('Port Said','Bur Said','Bursaid','بورسعيد','塞得港')):
        return None
    if properties.get('shapeISO')!='EG-PTS' or boundary_name_key(properties.get('shapeName',''))!=boundary_name_key('Port Said Governorate'):
        return None
    return {'extent_kind':'城市省级行政范围','extent_name':properties['shapeName'],
            'boundary_update_year':2024,
            'boundary_update_url':'https://sis.gov.eg/en/media-center/news/republican-decree-amending-administrative-boundaries-of-port-said-governorate/'}


def global_city_outer(fetch,directory,code,city,aliases,bounds,simplify,feature_bounds,deadline,cached_only=False):
    """Resolve exact municipality names in a hierarchy if geocoding misses it."""
    if code=='AL':
        if cached_only and not (Path(directory)/'asig-municipalities.json').exists():return None,None
        return asig_city_outer(fetch,directory,city,aliases,bounds,simplify,feature_bounds)
    iso=ISO3.get(code)
    if not iso:return None,None
    names={boundary_name_key(value) for value in city_boundary_names(code,city,aliases,bounds)}
    catalog=remote_json(fetch,directory,f'https://www.geoboundaries.org/api/current/gbOpen/{iso}/ALL/',deadline,True,cached_only)
    rows=[r for r in catalog if r.get('boundaryISO')==iso and r.get('boundaryType') in ('ADM0','ADM1','ADM2','ADM3','ADM4','ADM5')]
    # Metropolitan municipalities may be first-level units (Seoul, Bangkok).
    # Country-level geometry is only useful for an exact city-state match.
    matches=[]
    for row in sorted(rows,key=lambda r:r['boundaryType'],reverse=True):
        if deadline-time.monotonic()<2:break
        url=row.get('simplifiedGeometryGeoJSON','')
        if urllib.parse.urlparse(url).hostname not in ('github.com','raw.githubusercontent.com'):continue
        try:
            data=remote_json(fetch,directory,url,deadline,cached_only=cached_only)
        except (OSError,ValueError,TypeError,KeyError):
            # A missing tier must not hide valid municipalities in another tier.
            continue
        for f in data.get('features',[]):
            if known_invalid_boundary(f):continue
            props=f.get('properties') or {}
            extent=urban_governorate(code,names,props)
            if boundary_name_key(props.get('shapeName','')) not in names and not extent:continue
            if (f.get('geometry') or {}).get('type') not in ('Polygon','MultiPolygon'):continue
            box=feature_bounds(f)
            if not all(math.isfinite(value) for value in box):continue
            if bounds and not(box[0]<=bounds[2] and box[2]>=bounds[0] and box[1]<=bounds[3] and box[3]>=bounds[1]):continue
            distance=abs(box[0]+box[2]-bounds[0]-bounds[2])+abs(box[1]+box[3]-bounds[1]-bounds[3]) if bounds else 0
            matches.append((bool(extent),-int(row['boundaryType'][-1]),distance,f,row,extent))
        # A matching municipality at this tier needs no other downloads.
        if matches and not matches[-1][0]:break
    if matches:
        _,_,_,f,row,extent=min(matches,key=lambda item:item[:3])
        outer=normalized_feature(f,city,'geoboundaries-'+str(f['properties'].get('shapeID')),simplify)
        outer['properties'].update(outline=True,local_name=f['properties'].get('shapeName'),boundary_level=row['boundaryType'],
                                   data_year=row.get('boundaryYearRepresented'))
        provider={'attribution':'geoBoundaries gbOpen · '+str(row.get('boundarySource') or iso)+' · '+str(row.get('boundaryYearRepresented') or '')+' · CC BY 4.0',
                  'source_url':'https://www.geoboundaries.org/api.html','boundary_level':row['boundaryType'],
                  'extent_level':row['boundaryType'],'extent_year':row.get('boundaryYearRepresented'),
                  'download_url':row['simplifiedGeometryGeoJSON'],**(extent or {})}
        if extent:
            provider['scope_note']=f"外轮廓采用 {extent['extent_name']} 的 {provider['extent_year']} 年行政范围；2024 年边界已有调整，当前为历史边界。"
        return outer,provider
    return None,None


def global_districts(fetch, directory, code, outer, simplify, feature_bounds, select_children, coverage, deadline):
    iso = ISO3.get(code)
    if not iso: return [], None, '该国家尚无可用的备用区划目录。'
    deadline = min(deadline, time.monotonic() + 55)
    catalog = remote_json(fetch, directory, f'https://www.geoboundaries.org/api/current/gbOpen/{iso}/ALL/', deadline, True)
    candidates = [row for row in catalog if row.get('boundaryISO') == iso and row.get('boundaryType') in ('ADM1','ADM2','ADM3','ADM4','ADM5')]
    candidates.sort(key=lambda row: row['boundaryType'], reverse=True)
    bounds = feature_bounds(outer)
    best = [], None, 0
    errors = []
    # Try available tiers from deep to shallow within the shared time budget,
    # rather than assuming ADM2 or discarding other tiers after two empty ones.
    # Nationwide files are cached once per country and tier.
    for row in candidates:
        if deadline - time.monotonic() < 2: break
        url = row.get('simplifiedGeometryGeoJSON')
        parsed = urllib.parse.urlparse(url or '')
        if parsed.scheme != 'https' or parsed.hostname not in ('github.com','raw.githubusercontent.com','www.geoboundaries.org','geoboundaries.org'):
            continue
        try:
            data = remote_json(fetch, directory, url, deadline)
            nearby = []
            for f in data['features']:
                if known_invalid_boundary(f):continue
                if (f.get('geometry') or {}).get('type') not in ('Polygon','MultiPolygon'): continue
                box = feature_bounds(f)
                if box[0] <= bounds[2] and box[2] >= bounds[0] and box[1] <= bounds[3] and box[3] >= bounds[1]:
                    nearby.append(f)
            nearby = select_children(nearby, outer)
            if not 2 <= len(nearby) <= 200: continue
            features = []
            for f in nearby:
                properties = f.get('properties') or {}
                name = properties.get('shapeName') or properties.get('name') or properties.get('NAME')
                if not name: continue
                identity = properties.get('shapeID') or hashlib.sha256(json.dumps(f['geometry']).encode()).hexdigest()[:20]
                features.append(normalized_feature(f, name, 'geoboundaries-' + str(identity), simplify))
            if len(features) < 2: continue
            # Some national tiers contain disconnected fragments of the same
            # municipality. Two city fragments are not two internal districts.
            if len({str(f['properties']['name']).strip().casefold() for f in features}) < 2:continue
            score = coverage(features, outer)
            provider = {'attribution': 'geoBoundaries gbOpen · ' + str(row.get('boundarySource') or iso)
                        + ' · ' + str(row.get('boundaryYearRepresented') or '') + ' · CC BY 4.0',
                        'source_url': 'https://www.geoboundaries.org/api.html',
                        'region_kind': region_kind(code, row.get('boundaryCanonical')),
                        'boundary_kind': row.get('boundaryCanonical') or row['boundaryType'],
                        'data_year': row.get('boundaryYearRepresented'), 'boundary_level': row['boundaryType']}
            if score >= .9: return features, provider, ''
            if not best[0] or score > best[2]: best = features, provider, score
        except (OSError, ValueError, TypeError, KeyError) as error:
            errors.append(str(error)[:200])
    if best[0]: return best[0], best[1], '备用源仅覆盖部分内部区域，地图会保留已取得区划。'
    return [], None, errors[-1] if errors else '备用目录未收录所选城市的内部区划。'
