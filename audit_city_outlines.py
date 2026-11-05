"""Checkpointed audit of every selectable city, with explicit online refresh."""
import argparse
import concurrent.futures
import csv
import hashlib
import json
import math
import time

from app import DATA, CITY_BACKGROUNDS, CITY_ALIASES, COUNTRIES, region_city_profiles
from region_cities import city_choices, country_choices
from source_catalog import normalized
from city_map_policy import priority_matches
from city_boundaries import outline_policy_view, city_subdivision_coverage, feature_bounds, station_coverage
from city_boundaries import administrative_outline

REPORT = DATA / 'city-boundary-audit.json'
JOURNAL = DATA / 'city-boundary-audit-progress.jsonl'
CHECKLIST = DATA / 'city-boundary-checklist.md'


def latest_checks():
    """Resume evidence without turning an old failed attempt into current data."""
    latest = {}
    if not JOURNAL.exists(): return latest
    with JOURNAL.open(encoding='utf-8') as stream:
        for line in stream:
            try: row = json.loads(line)
            except (ValueError, TypeError): continue  # Interrupted final line.
            if row.get('id') and row.get('checked_at', 0) >= latest.get(row['id'], {}).get('checked_at', 0):
                latest[row['id']] = row
    return latest


def preserve_check(row, previous):
    if not previous: return row
    row['last_refresh_attempt'] = {key: previous.get(key) for key in
        ('checked_at', 'elapsed_seconds', 'status', 'district_count', 'detail', 'request_error')}
    row['checked_at'] = previous.get('checked_at')
    if row['status'] == 'unchecked':
        # Failed downloads have no geometry cache. Keep their recorded failure
        # visible, but never replace freshly warmed geometry with journal data.
        row.update(status='unavailable', detail=previous.get('detail') or previous.get('request_error') or '联网检查未取得可用轮廓。')
    return row


def policy(city):
    return {k: v for k, v in city.items() if k.startswith('map_')}


def cache_path(city):
    identity = ['outline-v6', city['map_detail'], city['country_code'], city['name'], city['subdivision'], city['bounds']]
    key = hashlib.sha256(json.dumps(identity, ensure_ascii=False).encode()).hexdigest()[:24]
    return key, CITY_BACKGROUNDS.directory / f'outline-{key}.json'


def stored_outline(city, path):
    legacy = hashlib.sha256(json.dumps(['outline-v5', city['country_code'], city['name'], city['subdivision'], city['bounds']], ensure_ascii=False).encode()).hexdigest()[:24]
    return CITY_BACKGROUNDS._read(path) or CITY_BACKGROUNDS._read(CITY_BACKGROUNDS.directory / f'outline-{legacy}.json')


def feature_name(feature):
    props = feature.get('properties') or {}
    return str(props.get('name') or props.get('local_name') or props.get('N03_004') or '').strip()


def geometry_errors(feature):
    geom = feature.get('geometry') or {}
    kind = geom.get('type')
    if kind not in ('Polygon', 'MultiPolygon'): return ['非面边界']
    polygons = [geom.get('coordinates', [])] if kind == 'Polygon' else geom.get('coordinates', [])
    if not polygons: return ['缺少多边形']
    for polygon in polygons:
        if not polygon: return ['空多边形']
        for ring in polygon:
            if len(ring) < 4 or ring[0][:2] != ring[-1][:2]: return ['边界环未闭合']
            if any(len(p) < 2 or not all(isinstance(v, (int, float)) and math.isfinite(v) for v in p[:2])
                   or not -180 <= p[0] <= 180 or not -90 <= p[1] <= 90 for p in ring):
                return ['坐标非有效 WGS84']
            if len({tuple(p[:2]) for p in ring}) < 3: return ['边界环无面积']
    return []


def inspect(city):
    key, path = cache_path(city)
    local = (city['country_code'], city['name']) in (('CN', '北京'), ('JP', '东京'))
    if local:
        result = CITY_BACKGROUNDS.outline(city['country_code'], city['name'])
    else:
        result = CITY_BACKGROUNDS.outline_states.get(key) or stored_outline(city, path) or {}
        result = outline_policy_view(result, city['country_code'], policy(city)) or {}
    features = result.get('geojson', {}).get('features', [])
    children = [f for f in features if not f.get('properties', {}).get('outline')
                and not f.get('properties', {}).get('background_land')]
    count = min(len(children), result.get('district_count', 0))
    warnings = []
    issues = [f'{f.get("id", "?")}: {error}' for f in features for error in geometry_errors(f)]
    if count and any(not feature_name(f) for f in children): issues.append('内部区域缺少名称')
    if count == 1 and city['map_detail'] == 'districts': issues.append('仅有单个区域，不能确认完整内部分区')
    if count > 1 and len({feature_name(f).casefold() for f in children}) < 2: issues.append('多个内部区域只有同一名称')
    shapes = [hashlib.sha256(json.dumps(f.get('geometry'), sort_keys=True).encode()).hexdigest() for f in children]
    if count and len(set(shapes)) != len(shapes): issues.append('内部区域边界重复')
    outer = next((f for f in features if f.get('properties', {}).get('outline')), None)
    coverage = None
    if outer and count and not issues:
        coverage = round(city_subdivision_coverage(children, outer), 4)
        source_defined = (result.get('source') == 'bydgoszcz_official'
                          and result.get('coverage_policy') == 'official_source_defined' and count == 29)
        if coverage < .9:
            if source_defined:
                warnings.append('已取得完整官方社区名单；官方社区面不覆盖全部市域，未填补其余范围')
            else:
                issues.append('内部区域未完整覆盖城市轮廓')
    reference = priority_matches(city['country_code'], city['name'], city['aliases'], city['bounds'])
    if features and reference and not issues and not any(station_coverage(features, [r['point'][:2]]) for r in reference):
        # Natural Earth points are approximate city references, not legal
        # municipal centroids; e.g. Lille's point is in a neighbouring commune.
        boxes = list(map(feature_bounds, features))
        distant = all(min(math.hypot(max(b[0]-r['point'][0], 0, r['point'][0]-b[2])*111.32*math.cos(math.radians(r['point'][1])),
                                    max(b[1]-r['point'][1], 0, r['point'][1]-b[3])*111.32) for b in boxes) > 5 for r in reference)
        if distant: issues.append('城市参考位置距地图超过5公里，需复查城市身份')
        else: warnings.append('城市名录参考点位于轮廓外；参考点不能替代行政区身份核对')
    if features and city['bounds'] and not issues:
        w, s, e, n = city['bounds']
        if not any(b[0] <= e and b[2] >= w and b[1] <= n and b[3] >= s for b in map(feature_bounds, features)):
            issues.append('地图范围与目录覆盖范围不相交')
    status = ('districts_partial' if result.get('partial') else 'districts') if count else 'outer_only' if features else 'unavailable' if result else 'unchecked'
    satisfied = bool(features) and not issues and (city['map_detail'] != 'districts' or (count > 1 and not result.get('partial')))
    return {'id': city['id'], 'country_code': city['country_code'], 'city': city['name'], **policy(city),
            'subdivision': city['subdivision'], 'status': status, 'requirement_satisfied': satisfied,
            'district_count': count, 'coverage': coverage,
            'region_kind': result.get('region_kind') or result.get('boundary_kind') or ('区县行政区' if local else ''),
            'boundary_kind': result.get('boundary_kind'), 'source': result.get('source'),
            'source_url': result.get('source_url'), 'geometry_source_url': result.get('geometry_source_url'),
            'fetched_at': result.get('fetched_at'), 'data_year': result.get('data_year'), 'source_version': result.get('source_version'),
            'scope_note': result.get('scope_note'), 'administrative': administrative_outline(result) if count else None,
            'detail': result.get('detail') or result.get('message'), 'issues': issues, 'warnings': warnings,
            'cache': str(path.relative_to(DATA)) if not local else '内置 GeoJSON'}


def refresh(city, timeout):
    started = time.monotonic()
    key, path = cache_path(city)
    try:
        if (city['country_code'], city['name']) in (('CN', '北京'), ('JP', '东京')):
            CITY_BACKGROUNDS.outline(city['country_code'], city['name'])
        else:
            CITY_BACKGROUNDS._load_outline(key, path, city['country_code'], city['name'], city['subdivision'],
                                         city['bounds'], stored_outline(city, path), policy(city), timeout=timeout)
        result = inspect(city)
    except Exception as error:
        result = {**inspect(city), 'request_error': str(error)[:250]}
    return {**result, 'checked_at': time.time(), 'elapsed_seconds': round(time.monotonic() - started, 1)}


def write_report(countries, inspected, run):
    counts = {status: sum(c['status'] == status for c in inspected)
              for status in ('districts', 'districts_partial', 'outer_only', 'unavailable', 'unchecked')}
    major = [c for c in inspected if c['map_detail'] == 'districts']
    report = {'generated_at': time.time(), 'country_count': len(countries), 'city_count': len(inspected),
              'summary': counts, 'major_summary': {'total': len(major),
              'complete': sum(c['requirement_satisfied'] for c in major),
              'needs_review': sum(not c['requirement_satisfied'] for c in major),
              'unchecked': sum(c['status'] == 'unchecked' for c in major),
              'online_checked': sum(bool(c.get('checked_at')) for c in major),
              'administrative_complete': sum(c['requirement_satisfied'] and c.get('administrative') is True for c in major),
              'other_detail_complete': sum(c['requirement_satisfied'] and c.get('administrative') is False for c in major)},
              'run': run, 'cities': inspected}
    temporary = REPORT.with_suffix('.tmp')
    temporary.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    temporary.replace(REPORT)
    return report


def write_checklist(report):
    def cell(value):
        return str(value or '—').replace('|', '/').replace('\n', ' ').replace('\r', ' ')
    summary = report['major_summary']
    labels = {'districts':'已有细分地图', 'districts_partial':'部分区域', 'outer_only':'仅外轮廓',
              'unavailable':'获取失败', 'unchecked':'尚未联网检查'}
    lines = ['# 城市地图逐项筛查清单', '',
             '生成时间：' + time.strftime('%Y-%m-%d %H:%M:%S %z', time.localtime(report['generated_at'])), '',
             f"目录：{report['country_count']} 个国家/地区，{report['city_count']} 个城市/地区。", '',
             f"首都、主要或常用城市：{summary['total']} 个；已有符合检查的细分地图 {summary['complete']} 个，仍需复查或补充 {summary['needs_review']} 个；已记录联网检查 {summary['online_checked']} 个。", '',
             f"其中，行政区划地图 {summary['administrative_complete']} 个，明确标注为选区、统计或规划等分区的地图 {summary['other_detail_complete']} 个。后者不作为行政区县。", '',
             '其余城市按既定规则只要求外轮廓。本轮对全部目录检查本地记录，联网补查集中于需要详细地图且未通过检查的城市。', '',
             '检查项目：实际返回数量、区域名称、WGS84 坐标、闭合边界、重复几何、内部覆盖率、城市身份及目录范围。联网失败表示本次限时请求失败，不证明该城市不存在真实区划。', '',
             '| 国家代码 | 城市/地区 | 状态 | 区域数 | 区域类型 | 原因/说明 | 来源 |',
             '| --- | --- | --- | ---: | --- | --- | --- |']
    for row in sorted((r for r in report['cities'] if r['map_detail']=='districts'), key=lambda r:(r['country_code'], r['city'])):
        status = '通过' if row['requirement_satisfied'] else labels[row['status']]
        reason = '；'.join(row['issues']) or row.get('scope_note') or row.get('detail')
        source = cell(row.get('source_url'))
        if row.get('source_url'): source = f"[来源]({row['source_url']})"
        lines.append('| '+' | '.join((cell(row['country_code']), cell(row['city']), status,
             str(row['district_count']), cell(row['region_kind']), cell(reason), source))+' |')
    CHECKLIST.write_text('\n'.join(lines)+'\n', encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--country', action='append', help='Refresh only these ISO country codes')
    parser.add_argument('--city', action='append', help='Refresh exact city names or aliases')
    parser.add_argument('--major-only', action='store_true', help='Check capitals, important and common cities')
    parser.add_argument('--missing-only', action='store_true', help='Resume cities with incomplete required maps')
    parser.add_argument('--refresh', action='store_true', help='Download and recheck selected real maps')
    parser.add_argument('--timeout', type=int, default=110, help='Per-city fallback budget in seconds')
    parser.add_argument('--workers', type=int, choices=(1, 2, 3), default=2)
    args = parser.parse_args()
    if not 30 <= args.timeout <= 110: parser.error('--timeout must be between 30 and 110 seconds')
    if args.refresh and not args.city and not args.country and not args.major_only:
        parser.error('--refresh requires --city, --country or --major-only')
    rows = list(csv.DictReader((DATA / 'feeds_v2.csv').open(encoding='utf-8-sig')))
    profiles = region_city_profiles()
    countries = country_choices(rows, profiles, CITY_ALIASES, COUNTRIES)
    cities = [c for country in countries for c in city_choices(country['code'], rows, profiles, CITY_ALIASES)]
    previous = latest_checks()
    inspected = [preserve_check(inspect(city), previous.get(city['id'])) for city in cities]
    by_id = {row['id']: row for row in inspected}
    selected = [c for c in cities if (not args.country or c['country_code'] in args.country)
                and (not args.major_only or c['map_detail'] == 'districts')
                and (not args.missing_only or not by_id[c['id']]['requirement_satisfied'])]
    if args.city:
        names = {normalized(name) for name in args.city}
        selected = [c for c in selected if names.intersection(normalized(v) for v in (c['name'], *c['aliases']))]
    selected.sort(key=lambda c: (c['map_priority'] != 'capital', c['map_priority'] != 'common', c['country_code'], c['name']))
    run = {'mode': 'refresh' if args.refresh else 'offline', 'selected': len(selected), 'finished': 0,
           'started_at': time.time(), 'status': 'running' if args.refresh else 'complete'}
    write_report(countries, inspected, run)
    if args.refresh:
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
            jobs = [pool.submit(refresh, city, args.timeout) for city in selected]
            for job in concurrent.futures.as_completed(jobs):
                result = job.result()
                preserve_check(result, result)
                by_id[result['id']].update(result)
                run['finished'] += 1
                write_report(countries, inspected, run)
                event = {'completed': run['finished'], 'total': len(selected), **result}
                with JOURNAL.open('a', encoding='utf-8') as stream:
                    stream.write(json.dumps(event, ensure_ascii=False) + '\n')
                print(json.dumps({k: event[k] for k in ('completed', 'total', 'country_code', 'city',
                      'status', 'district_count', 'issues', 'elapsed_seconds')}, ensure_ascii=False), flush=True)
    run.update(status='complete', finished_at=time.time())
    report = write_report(countries, inspected, run)
    write_checklist(report)
    print(json.dumps({'report': str(REPORT), 'countries': len(countries), 'cities': len(cities),
                     **report['summary'], 'major_summary': report['major_summary']}, ensure_ascii=False))


if __name__ == '__main__':
    main()
