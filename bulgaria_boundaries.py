"""Bulgarian administrative polygons joined to the official EKATTE register."""
from __future__ import annotations

import io
import json
import re
import threading
import time
import zipfile
from pathlib import Path

from city_map_policy import city_boundary_names, city_key
from city_subdivisions import arcgis_query, cached_json, normalized_feature


REGISTRY_YEAR = 2025
REGISTRY_URL = 'https://nrnm.nsi.bg/index.php/ekatte/archive/json/Ekatte-2025-json.zip/download'
REGISTRY_PAGE = 'https://nrnm.nsi.bg/index.php/ekatte/archive'
CADASTRE_SERVICE = 'https://inspire.cadastre.bg/arcgis/rest/services/Administrative_Unit/MapServer'
CADASTRE_METADATA = 'https://inspireportal.egov.bg/geonetwork/srv/api/records/c56d8289-c61c-4233-9803-fe30c6ba81de/formatters/xml'
_REGISTRY_LOCK = threading.Lock()
_REGISTRY_FILES = ('ek_obst.json', 'ek_atte.json', 'ek_raion.json')


def _valid_registry(data):
    if not isinstance(data, dict) or not all(isinstance(data.get(key), list) for key in _REGISTRY_FILES):
        return False
    # The published files also contain a final explanatory record.
    return (any(re.fullmatch(r'[A-Z]{3}\d{2}', str(row.get('obshtina', '')))
                and row.get('name') for row in data['ek_obst.json'] if isinstance(row, dict))
            and any(re.fullmatch(r'\d{5}', str(row.get('ekatte', '')))
                    and row.get('obshtina') and row.get('name')
                    for row in data['ek_atte.json'] if isinstance(row, dict)))


def _registry(fetch, directory):
    path = Path(directory) / f'bulgaria-ekatte-{REGISTRY_YEAR}.json'
    with _REGISTRY_LOCK:
        if path.exists():
            try:
                data = json.loads(path.read_text(encoding='utf-8'))
                if _valid_registry(data):
                    return data
            except (OSError, ValueError):
                pass
        payload, _ = fetch(REGISTRY_URL, timeout=15, max_bytes=6_000_000)
        try:
            with zipfile.ZipFile(io.BytesIO(payload)) as archive:
                files = {Path(info.filename).name: info for info in archive.infolist() if not info.is_dir()}
                if any(key not in files or files[key].file_size > 12_000_000 for key in _REGISTRY_FILES):
                    raise ValueError('保加利亚官方名录缺少必要行政关系文件')
                data = {key: json.loads(archive.read(files[key]).decode('utf-8-sig')) for key in _REGISTRY_FILES}
        except (zipfile.BadZipFile, UnicodeError, KeyError) as error:
            raise ValueError('保加利亚官方名录下载无效') from error
        if not _valid_registry(data):
            raise ValueError('保加利亚官方名录未返回有效行政代码和名称')
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix('.tmp-' + str(time.time_ns()))
        try:
            temporary.write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)
        return data


def _municipality(registry, names):
    keys = {city_key(name) for name in names if name}
    municipalities = {row['obshtina']: row for row in registry['ek_obst.json']
                      if isinstance(row, dict) and re.fullmatch(r'[A-Z]{3}\d{2}', str(row.get('obshtina', '')))}
    matches = {code: row for code, row in municipalities.items()
               if keys.intersection(city_key(row.get(field, '')) for field in ('name', 'name_en'))}
    # Sofia's municipality is named Stolichna. Resolve through the registered
    # municipal seat, never through an arbitrary nearby town or bounding box.
    for settlement in registry['ek_atte.json']:
        if not isinstance(settlement, dict):
            continue
        municipality = municipalities.get(settlement.get('obshtina'))
        if (municipality and settlement.get('ekatte') == municipality.get('ekatte')
                and keys.intersection(city_key(settlement.get(field, '')) for field in ('name', 'name_en'))):
            matches[municipality['obshtina']] = municipality
    return next(iter(matches.values())) if len(matches) == 1 else None


def _units(fetch, directory, layer, level, expected, simplify):
    codes = sorted(expected)
    if not codes or len(codes) > 200 or any(not re.fullmatch(r'(?:[A-Z]{3}\d{2}|\d{5}(?:-\d{2})?)', code) for code in codes):
        raise ValueError('保加利亚区划代码无效或区域数量过多')
    where = 'nationalcode=' + repr(codes[0]) if len(codes) == 1 else 'nationalcode IN (' + ','.join(repr(code) for code in codes) + ')'
    url = arcgis_query(CADASTRE_SERVICE + '/' + str(layer), where, '*')
    raw = cached_json(fetch, directory, url)
    grouped = {}
    for feature in raw.get('features', []):
        properties = feature.get('properties') or {}
        code = str(properties.get('nationalcode') or '').strip()
        if code not in expected or properties.get('country') != 'BG' or properties.get('nationallevel') != level:
            raise ValueError('保加利亚边界与所请求的官方行政代码或层级不一致')
        item = normalized_feature(feature, expected[code]['name'], 'bulgaria-agcc-' + code, simplify)
        geometry = item['geometry']
        polygons = [geometry['coordinates']] if geometry['type'] == 'Polygon' else geometry['coordinates']
        if code not in grouped:
            item['geometry'] = {'type': 'MultiPolygon', 'coordinates': []}
            item['properties'].update(national_code=code, country_code='BG', boundary_level=level,
                                      name_en=expected[code].get('name_en', ''))
            grouped[code] = item
        # Disconnected parts share one administrative ID; preserve islands and
        # holes without counting them as additional internal regions.
        for polygon in polygons:
            if polygon not in grouped[code]['geometry']['coordinates']:
                grouped[code]['geometry']['coordinates'].append(polygon)
    return [grouped[code] for code in codes if code in grouped], url, sorted(set(codes) - grouped.keys())


def bulgarian_city_outline(fetch, directory, city, aliases, bounds, simplify,
                           feature_bounds, select_children, coverage, include_children=True):
    deadline = time.monotonic() + 40

    def bounded_fetch(url, **kwargs):
        remaining = deadline - time.monotonic()
        if remaining < 1:
            raise ValueError('保加利亚区划获取达到时间上限')
        kwargs['timeout'] = min(kwargs.get('timeout', 15), 15, remaining)
        return fetch(url, **kwargs)

    registry = _registry(bounded_fetch, directory)
    municipality = _municipality(registry, city_boundary_names('BG', city, aliases, bounds))
    if not municipality:
        return None
    municipal_code = municipality['obshtina']
    outer_items, outer_url, missing = _units(bounded_fetch, directory, 3, '3rdOrder',
                                            {municipal_code: municipality}, simplify)
    if missing or len(outer_items) != 1:
        raise ValueError('保加利亚官方来源未返回所选自治市轮廓')
    outer = outer_items[0]
    extent = feature_bounds(outer)
    if bounds and not (extent[0] <= bounds[2] and extent[2] >= bounds[0]
                       and extent[1] <= bounds[3] and extent[3] >= bounds[1]):
        raise ValueError('保加利亚官方自治市与所选城市范围不相交')
    outer['properties'].update(outline=True, name=city, local_name=municipality['name'])
    credits = [{'attribution': '保加利亚 AGCC · INSPIRE 行政边界', 'source_url': CADASTRE_METADATA},
               {'attribution': f'保加利亚 NSI · EKATTE（{REGISTRY_YEAR} 年名录）', 'source_url': REGISTRY_PAGE}]
    result = {'status': 'ready', 'name': city, 'country_code': 'BG', 'source': 'bulgaria-agcc',
              'schema': 6, 'scope': 'city', 'stage': 'city', 'district_count': 0, 'partial': False,
              'coordinate_system': 'WGS84', 'boundary_level': '3rdOrder',
              'boundary_kind': '自治市（община）', 'municipality_code': municipal_code,
              'registry_year': REGISTRY_YEAR, 'registry_source_url': REGISTRY_URL,
              'geometry_source_url': outer_url, 'sources': credits,
              'attribution': ' / '.join(credit['attribution'] for credit in credits),
              'source_url': CADASTRE_METADATA, 'fetched_at': time.time(),
              'scope_note': f'自治市范围；名称与隶属关系采用 {REGISTRY_YEAR} 年官方名录，边界服务未注明区划年份。',
              'geojson': {'type': 'FeatureCollection', 'coordinate_system': 'WGS84', 'features': [outer]},
              'message': '城市外轮廓已加载。'}
    if not include_children:
        return result
    wards = {row['raion']: row for row in registry['ek_raion.json']
             if isinstance(row, dict) and str(row.get('raion', '')).startswith(municipality['ekatte'] + '-')}
    if wards:
        expected, layer, level, kind = wards, 1, '5thOrder', '城区行政区（райони）'
    else:
        expected = {row['ekatte']: row for row in registry['ek_atte.json']
                    if isinstance(row, dict) and row.get('obshtina') == municipal_code
                    and re.fullmatch(r'\d{5}', str(row.get('ekatte', ''))) and row.get('name')}
        layer, level, kind = 2, '4thOrder', '市镇领土（землища）'
    if len(expected) < 2:
        # A single territory supplies no internal division; let the generic
        # source try other actual administrative tiers instead.
        return None
    children, child_url, missing = _units(bounded_fetch, directory, layer, level, expected, simplify)
    children = select_children(children, outer)
    received = {child['properties']['national_code'] for child in children}
    missing = sorted(set(expected) - received)
    if not children:
        raise ValueError('保加利亚官方来源未返回有效的内部行政领土边界')
    ratio = coverage(children, outer)
    details = []
    if missing:
        details.append(f'名录列有 {len(expected)} 个区域，尚缺 {len(missing)} 个有效边界')
    if ratio < .9:
        details.append('现有内部边界尚未完整覆盖自治市')
    result.update(scope='districts', stage='districts', district_count=len(children), partial=bool(details),
                  region_kind=kind, boundary_kind=kind, boundary_level=level,
                  expected_district_count=len(expected), missing_region_codes=missing,
                  subdivision_coverage=ratio, geometry_source_urls=[outer_url, child_url],
                  detail='；'.join(details),
                  geojson={**result['geojson'], 'features': [outer, *children]},
                  message=f'已取得 {len(children)} 个{kind}的真实边界及名称。' + ('；'.join(details) + '，可重试补齐。' if details else ''))
    if not wards:
        result['scope_note'] = (f'显示自治市下属市镇领土（землища），名称与隶属关系采用 {REGISTRY_YEAR} 年官方名录；'
                                '这些区域不是城区街道分区，边界服务未注明区划年份。')
    return result
