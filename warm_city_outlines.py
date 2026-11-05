"""Download common-city district maps into the same cache used by the API.

Run manually with Python; this is deliberately not part of server startup.
"""
import argparse
import concurrent.futures
import csv
import hashlib
import json

from app import CITY_BACKGROUNDS, CITY_BOUNDS, CITY_PROFILES, DATA, CITY_ALIASES, region_city_profiles
from china_boundaries import CITY_CODES
from city_subdivisions import CITY_COUNTRIES, MUNICIPAL_SOURCES
from city_map_policy import city_map_policy
from city_boundaries import outline_policy_view, retain_detailed_outline
from region_cities import city_choices
from source_catalog import normalized


def acquire(city, code, bounds, include_global=False, subdivision='', policy=None):
    try:
        policy=policy or city_map_policy(code,city,CITY_BACKGROUNDS.aliases(city),bounds)
        key = hashlib.sha256(json.dumps(['outline-v6',policy['map_detail'], code, city, subdivision, bounds], ensure_ascii=False).encode()).hexdigest()[:24]
        path = CITY_BACKGROUNDS.directory / f'outline-{key}.json'
        result = CITY_BACKGROUNDS._direct_outline(code, city, bounds,policy['map_detail']=='districts')
        if not result and include_global:
            CITY_BACKGROUNDS._load_outline(key,path,code,city,subdivision,bounds,CITY_BACKGROUNDS._read(path),policy)
            result = CITY_BACKGROUNDS.outline_states[key]
        if not result or not result.get('geojson', {}).get('features'):
            raise ValueError((result or {}).get('message') or '未配置直接区划数据源')
        cached=outline_policy_view(CITY_BACKGROUNDS._read(path),code,policy)
        result = outline_policy_view(retain_detailed_outline(result,cached), code, policy)
        if not result: raise ValueError('区划数据与所选城市地图模式不匹配')
        CITY_BACKGROUNDS._write(path, result)
        return {'city': city, 'districts': result['district_count'], 'source': result['source'], 'partial': result['partial']}
    except Exception as error:
        return {'city': city, 'error': str(error)[:200]}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--city', action='append', help='只更新指定城市，可多次使用')
    parser.add_argument('--include-global', action='store_true', help='也获取通用备用区划数据')
    parser.add_argument('--country', help='按国家 ISO 两位代码获取地区目录中的实际城市缓存')
    parser.add_argument('--major-only', action='store_true', help='与 --country 一起使用，仅获取首都、主要和常用城市')
    options = parser.parse_args()
    if options.major_only and not options.country:parser.error('--major-only 需要指定 --country')
    if options.country:
        code=options.country.strip().upper()
        with (DATA/'feeds_v2.csv').open(encoding='utf-8-sig',newline='') as stream:rows=list(csv.DictReader(stream))
        choices=city_choices(code,rows,region_city_profiles(),CITY_ALIASES)
        if options.major_only:choices=[choice for choice in choices if choice['map_detail']=='districts']
        if options.city:
            requested={normalized(name) for name in options.city}
            choices=[choice for choice in choices if requested.intersection(normalized(name) for name in (choice['name'],*choice['aliases']))]
        if not choices:parser.error('没有符合条件的目录城市')
        tasks=[(choice['name'],code,choice['bounds'],options.include_global,choice.get('subdivision',''),
                {key:value for key,value in choice.items() if key.startswith('map_')}) for choice in choices]
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            jobs=[pool.submit(acquire,*task) for task in tasks]
            for job in concurrent.futures.as_completed(jobs):print(json.dumps(job.result(),ensure_ascii=False),flush=True)
        raise SystemExit(0)
    names = {**{city: 'HK' if city=='香港' else 'MO' if city=='澳门' else 'CN' for city in CITY_CODES if city != '北京'},
             **CITY_COUNTRIES, **{city: code for code, city in MUNICIPAL_SOURCES}, '华沙': 'PL'}
    if options.city:
        profiles = {**{city: profile[0] for city, profile in CITY_PROFILES.items()}, **names, '首尔': 'KR', '新加坡': 'SG'}
        names = {city: profiles[city] for city in options.city}
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        jobs = [pool.submit(acquire, city, code, CITY_BOUNDS.get(city), options.include_global) for city, code in names.items()]
        for job in concurrent.futures.as_completed(jobs):
            print(json.dumps(job.result(), ensure_ascii=False), flush=True)
