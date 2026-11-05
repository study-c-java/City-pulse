"""Publisher feeds for Cairo, including explicit dates for expired timetables."""
import csv
import hashlib
import io
import json
import time
import zipfile
from datetime import date, datetime
from pathlib import Path

from source_catalog import normalized


CAIRO_NAMES = {'cairo', 'al-qahirah', 'al qahirah', 'القاهرة', '开罗', '開羅'}
CAIRO_RAIL_BOUNDS = [31.05, 29.80, 31.65, 30.25]
FEEDS = {
    'tfc-cairo-metro': {
        'document': 87, 'mirror': 'mdb-3354',
        'name': 'Transport for Cairo · 开罗地铁1、2号线',
        'coverage': '大开罗地区（含吉萨）；地铁1、2号线，不包含3号线',
        'bbox': [31.200325, 29.849146, 31.338375, 30.163568],
        'period': ['2024-10-28', '2025-10-27'],
        'scope_note': '此包只含地铁1、2号线；3号线请选择开罗 OSM 城市轨道源。',
    },
    'tfc-cairo-bus': {
        'document': 88, 'mirror': 'mdb-3355',
        'name': 'Transport for Cairo · 大开罗公交与小巴',
        'coverage': '开罗、吉萨及大开罗周边；公交、小巴等道路公共交通，实际范围以包内线路为准',
        'bbox': [30.8771063, 29.744742042969605, 31.75538726157969, 30.295128],
        'period': ['2025-01-01', '2025-12-31'],
        'scope_note': '基于发布方2019—2023年的实地采集，不能代表当前全部公交服务。',
    },
}
CACHE_SECONDS = 24 * 3600


def is_cairo(code, city):
    return code == 'EG' and normalized(city) in {normalized(name) for name in CAIRO_NAMES}


def _cache_paths(data_dir, source_id):
    if source_id not in FEEDS:
        raise ValueError('未找到开罗发布方数据源')
    folder = Path(data_dir) / 'source-cache'
    return folder / (source_id + '.zip'), folder / (source_id + '.json')


def _metadata(data_dir, source_id):
    try:
        value = json.loads(_cache_paths(data_dir, source_id)[1].read_text(encoding='utf-8'))
        return value if value.get('source_id') == source_id else {}
    except (OSError, ValueError, AttributeError):
        return {}


def describe_source(source, start, end):
    result = dict(source)
    period = f'{start or "未标注"} 至 {end or "未标注"}'
    expired = bool(end and end < date.today().isoformat())
    result.update(service_start=start, service_end=end, timetable_expired=expired)
    result['updated'] = '发布方门户2025-09发布；GTFS时刻表有效期：' + period
    status = ('时刻表已到期，可导入绘图和查询历史日期，不能用于当前到站估算。'
              if expired else '仅按包内运行日历查询，不含实时延误。')
    result['coverage_warning'] = FEEDS[source['id']]['scope_note'] + status + source.get('cache_note', '')
    return result


def sources_for_city(code, city, data_dir):
    if not is_cairo(code, city):
        return []
    sources = []
    for source_id, feed in FEEDS.items():
        url = f"https://data.transportforcairo.com/documents/{feed['document']}/link"
        source = {
            'id': source_id, 'name': feed['name'], 'provider': 'Transport for Cairo (TfC)',
            'country_code': 'EG', 'city': city, 'country': '埃及',
            'coverage': feed['coverage'], 'bbox': list(feed['bbox']),
            'kind': 'gtfs', 'url': url,
            'download_urls': [url, f"https://files.mobilitydatabase.org/{feed['mirror']}/latest.zip"],
            'publisher_url': f"https://data.transportforcairo.com/catalogue/#/document/{feed['document']}",
            'types': ['线路与站点', 'GTFS静态时刻表（按有效日期查询）', '线路几何'],
            'license': 'Mobility Database标注CC BY-NC-SA 2.0；发布方门户未标注',
            'auth_required': False, 'rt': None, 'featured': True,
            'registries': ['Transport for Cairo 发布方门户', 'Mobility Database 下载镜像'],
            'match_basis': '开罗城市专用数据源',
        }
        cached = _metadata(data_dir, source_id)
        start, end = cached.get('service_start'), cached.get('service_end')
        sources.append(describe_source(source, start or feed['period'][0], end or feed['period'][1]))
    return sources


def source_for_city(source_id, code, city, data_dir):
    return next((source for source in sources_for_city(code, city, data_dir)
                 if source['id'] == source_id), None)


def cache_payload(source, payload, headers, data_dir, url):
    """Cache only a complete GTFS ZIP from one of this feed's known URLs."""
    if source['id'] not in FEEDS or url not in source['download_urls']:
        raise ValueError('开罗数据源缓存身份不一致')
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        names = {Path(name).name.lower(): name for name in archive.namelist()}
        if not {'agency.txt', 'routes.txt', 'trips.txt', 'stops.txt', 'stop_times.txt'} <= names.keys():
            raise ValueError('发布方未返回可导入的GTFS文件，原地图已保留')
        dates = []
        for table, fields in [('calendar.txt', ('start_date', 'end_date')),
                              ('calendar_dates.txt', ('date',))]:
            if table not in names:
                continue
            with archive.open(names[table]) as stream:
                for row in csv.DictReader(io.TextIOWrapper(stream, encoding='utf-8-sig')):
                    for field in fields:
                        try:
                            dates.append(datetime.strptime(row.get(field, ''), '%Y%m%d').date().isoformat())
                        except (ValueError, TypeError):
                            pass
        start, end = (min(dates), max(dates)) if dates else (None, None)
    metadata = {'source_id': source['id'], 'url': url, 'cached_at': time.time(),
                'sha256': hashlib.sha256(payload).hexdigest(), 'service_start': start, 'service_end': end,
                'last_modified': headers.get('Last-Modified')}
    path, manifest = _cache_paths(data_dir, source['id'])
    path.parent.mkdir(parents=True, exist_ok=True)
    # Separate temporary files avoid collisions between concurrent imports.
    import tempfile
    for target, content in [(path, payload), (manifest, json.dumps(metadata, ensure_ascii=False).encode('utf-8'))]:
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temporary:
            temporary.write(content)
            temp_path = Path(temporary.name)
        try:
            temp_path.replace(target)
        finally:
            temp_path.unlink(missing_ok=True)
    return describe_source(source, start, end)


def cached_payload(source, data_dir, allow_stale=False):
    metadata = _metadata(data_dir, source['id'])
    try:
        age = time.time() - float(metadata['cached_at'])
        if age >= CACHE_SECONDS and not allow_stale:
            return None
        if metadata.get('url') not in source['download_urls']:
            return None
        path, _ = _cache_paths(data_dir, source['id'])
        if path.stat().st_size > 80_000_000:
            return None
        payload = path.read_bytes()
        if hashlib.sha256(payload).hexdigest() != metadata['sha256']:
            return None
        return payload, {'Last-Modified': metadata.get('last_modified') or '',
                         'X-Transit-Cache': 'stale' if age >= CACHE_SECONDS else 'fresh'}
    except (OSError, ValueError, KeyError, TypeError):
        return None
