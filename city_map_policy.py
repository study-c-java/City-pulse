"""Offline, country-scoped priorities for city map detail."""
import json
import math
import re
from functools import lru_cache
from pathlib import Path
from source_catalog import normalized, CITY_PROFILES
from regional_map_overrides import detailed_region, BOUNDARY_ALIASES


def city_key(value):
    value=normalized(value).replace('臺','台')
    value=re.sub(r'^(?:city of|metropolitan city of|regiao metropolitana de|metropolitan area of)\s+','',value)
    value=re.sub(r'(?:\s+city council|\s+city|市)$','',value)
    return re.sub(r'[\s_\-.,，。\'’]+','',value)


@lru_cache(maxsize=1)
def priority_cities():
    return json.loads(Path(__file__).with_name('city-map-priorities.json').read_text(encoding='utf-8'))['cities']


@lru_cache(maxsize=1)
def priority_index():
    index={}
    for row in priority_cities():
        for name in row['names']:
            key=(row['code'],city_key(name))
            if key[1]:index.setdefault(key,[]).append(row)
    return index


def priority_matches(code,city,aliases=(),bounds=None):
    """Resolve identity before using a city's multilingual boundary names."""
    keys=dict.fromkeys(city_key(name) for name in (city,*aliases) if name)
    matches={}
    for key in keys:
        for row in priority_index().get((code,key),[]):
            lon,lat=row['point'][:2]
            if bounds and not (bounds[0]-.15<=lon<=bounds[2]+.15 and bounds[1]-.15<=lat<=bounds[3]+.15):
                continue
            matches[row['source_id']]=row
    return list(matches.values())


@lru_cache(maxsize=128)
def capital_city_queries(code):
    """Known city identities supplement catalogs that only name a district.

    The rectangle is a search window around a reference point, never a
    manufactured city boundary. Map loading still requires real polygons.
    """
    # La Paz is Bolivia's seat of government, while Sucre alone is its
    # constitutional capital. Keep La Paz discoverable as a priority city.
    rows={row['source_id']:row for row in priority_cities()
          if row['code']==code and (row['capital'] or code=='BO' and row['source_id']==1159151133)}
    result=[]
    for row in rows.values():
        lon,lat=row['point'][:2]
        dx=.25/max(.3,math.cos(math.radians(lat)))
        result.append({'name':row['lookup_name'],'aliases':list(row['names']),
                       'bounds':[max(-180,lon-dx),max(-90,lat-.2),min(180,lon+dx),min(90,lat+.2)]})
    return result


def city_reference_bounds(code, city, aliases=(), fallback=None):
    """Use independently identified cities to check imported feed coordinates."""
    keys = {city_key(name) for name in (city, *aliases) if name}
    if code == 'EE' and keys.intersection({'tallinn', 'tallin', '塔林'}):
        from estonia_sources import TALLINN_BOUNDS
        return list(TALLINN_BOUNDS)
    for name, (country, names, bounds) in CITY_PROFILES.items():
        if country == code and keys.intersection(city_key(value) for value in (name, *names)):
            return list(bounds)
    for capital in capital_city_queries(code):
        if keys.intersection(city_key(value) for value in (capital['name'], *capital['aliases'])):
            return list(capital['bounds'])
    return list(fallback) if fallback else None


def city_boundary_names(code,city,aliases=(),bounds=None):
    """Expand only aliases belonging to this country and reference location."""
    names=list(dict.fromkeys(value for value in (city,*aliases) if value))
    for (country,name),extra in BOUNDARY_ALIASES.items():
        if country==code and normalized(name) in {normalized(value) for value in names}:names.extend(extra)
    region=detailed_region(code,city,aliases)
    if region:names.extend(region['aliases'])
    for row in priority_matches(code,city,aliases,bounds):
        names.extend(value for value in (*row['names'],row.get('lookup_name')) if value)
    keys={city_key(value) for value in names}
    for name,(country,local_names,_) in CITY_PROFILES.items():
        if country==code and keys.intersection(city_key(value) for value in (name,*local_names)):
            names.extend((name,*local_names))
    return list(dict.fromkeys(names))


def city_map_policy(code,city,aliases=(),bounds=None,common=False):
    """Names never match a different country or an arbitrary nearby city."""
    keys={city_key(name) for name in (city,*aliases) if name}
    known=common or any(country==code and keys.intersection(city_key(v) for v in (name,*names))
                       for name,(country,names,_) in CITY_PROFILES.items())
    matches=priority_matches(code,city,aliases,bounds)
    region=detailed_region(code,city,aliases)
    known=known or bool(region)
    capital=code not in ('TW','HK','MO') and any(row['capital'] for row in matches)
    government_seat=code=='BO' and any(row['source_id']==1159151133 for row in matches)
    major=any(row['major'] for row in matches)
    detail='districts' if capital or major or known else 'city'
    # This verified source provides the municipality outline, not city wards.
    if code=='BM' and keys.intersection(city_key(name) for name in ('Hamilton','Hamilton1','City of Hamilton','哈密尔顿','漢密爾頓')):
        detail='city'
    # These Moroccan communes do not use the arrondissement subdivision tier.
    # Show their actual municipality boundary, not invented internal districts.
    if code=='MA' and keys.intersection(city_key(name) for name in ('阿加迪尔','Agadir','得土安','Tetouan','Tétouan')):
        detail='city'
    reference=next((row for row in matches if row['capital']),None) or next(iter(matches),None)
    return {'map_detail':detail,'map_detail_label':'详细行政区划' if detail=='districts' else '城市外轮廓',
            'map_priority':'capital' if capital else 'government_seat' if government_seat else 'common' if known else 'major' if major else 'ordinary',
            'map_priority_label':'宪法首都' if code=='BO' and capital else '首都' if capital else '行政首都（政府所在地）' if government_seat else '详细地区' if region else '常用城市' if known else '主要城市' if major else '普通城市',
            'map_policy_version':2 if region else 1,'map_lookup_name':reference.get('lookup_name') if reference else None}
