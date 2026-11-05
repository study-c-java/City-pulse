"""Official French municipal boundaries and named internal city divisions."""
from __future__ import annotations

import re
import time
import urllib.parse

from city_map_policy import city_boundary_names, city_key
from city_subdivisions import cached_json, normalized_feature


COMMUNES_URL = 'https://geo.api.gouv.fr/communes'
COMMUNES_DOC = 'https://geo.api.gouv.fr/decoupage-administratif/communes'
IRIS_WFS = 'https://data.geopf.fr/wfs/ows'
IRIS_DOC = 'https://www.data.gouv.fr/datasets/contours-iris-r-2'
_ARRONDISSEMENTS = {'75056': 20, '69123': 9, '13055': 16}


def _query(params):
    return COMMUNES_URL + '?' + urllib.parse.urlencode(params)


def _resolve_city(fetch, directory, city, aliases, bounds, simplify, feature_bounds):
    names = city_boundary_names('FR', city, aliases, bounds)
    keys = {city_key(name) for name in names}
    queries = list(dict.fromkeys(name for name in names if re.search(r'[a-zA-ZÀ-ÿ]', name)))[:2]
    for name in queries:
        url = _query({'nom': name, 'fields': 'nom,code,codeDepartement,codeRegion',
                      'type': 'commune-actuelle', 'format': 'geojson', 'geometry': 'contour', 'limit': 20})
        raw = cached_json(fetch, directory, url)
        matches = {}
        for feature in raw.get('features', []):
            props = feature.get('properties') or {}
            code = str(props.get('code') or '')
            if city_key(props.get('nom', '')) not in keys or not re.fullmatch(r'(?:\d{5}|2[AB]\d{3})', code):
                continue
            outer = normalized_feature(feature, props['nom'], 'fr-commune-' + code, simplify)
            extent = feature_bounds(outer)
            if bounds and not (extent[0] <= bounds[2] and extent[2] >= bounds[0]
                               and extent[1] <= bounds[3] and extent[3] >= bounds[1]):
                continue
            outer['properties'].update(outline=True, municipality_code=code, country_code='FR')
            matches[code] = outer
        # Name equality and a unique official municipal code are both required.
        # Broad transit-feed coverage alone cannot resolve a homonymous town.
        if len(matches) == 1:
            code, outer = next(iter(matches.items()))
            return code, outer, url
        if len(matches) > 1:
            raise ValueError('法国目录城市对应多个同名自治市，无法确定真实轮廓')
    return None, None, None


def _group_regions(raw, municipality, label_field, code_field, parent_field, simplify, iris=False):
    if raw.get('numberMatched') == 'unknown' or raw.get('links') and any(
            link.get('rel') == 'next' for link in raw['links'] if isinstance(link, dict)):
        raise ValueError('法国详细分区数据未完整返回')
    matched = raw.get('numberMatched', raw.get('totalFeatures'))
    if matched is not None and str(matched).isdigit() and int(matched) != len(raw.get('features', [])):
        raise ValueError('法国详细分区数据被截断，等待重新获取')
    grouped = {}
    for feature in raw.get('features', []):
        props = feature.get('properties') or {}
        identity = str(props.get(code_field) or '')
        label = str(props.get(label_field) or '').strip()
        if str(props.get(parent_field) or '') != municipality:
            raise ValueError('法国详细分区不属于所选官方城市代码')
        if not label or not (re.fullmatch(re.escape(municipality) + r'\d{4}', identity) if iris
                             else re.fullmatch(r'\d{5}', identity)):
            raise ValueError('法国详细分区缺少有效的官方代码或名称')
        if not iris and props.get('type') != 'arrondissement-municipal':
            raise ValueError('法国市辖区数据返回了不同的行政层级')
        item = normalized_feature(feature, label, ('fr-iris-' if iris else 'fr-arrondissement-') + identity, simplify)
        item['properties'].update(region_code=identity, municipality_code=municipality, country_code='FR')
        if iris:
            item['properties']['iris_type'] = props.get('type_iris')
        geometry = item['geometry']
        polygons = [geometry['coordinates']] if geometry['type'] == 'Polygon' else geometry['coordinates']
        if identity not in grouped:
            item['geometry'] = {'type': 'MultiPolygon', 'coordinates': []}
            grouped[identity] = item
        elif grouped[identity]['properties']['name'] != label:
            raise ValueError('法国详细分区的代码与名称不一致')
        for polygon in polygons:
            if polygon not in grouped[identity]['geometry']['coordinates']:
                grouped[identity]['geometry']['coordinates'].append(polygon)
    return list(grouped.values())


def french_city_outline(fetch, directory, city, aliases, bounds, simplify,
                        feature_bounds, select_children, coverage, include_children=True):
    deadline = time.monotonic() + 40

    def bounded_fetch(url, **kwargs):
        remaining = deadline - time.monotonic()
        if remaining < 1:
            raise ValueError('法国详细地图获取达到时间上限')
        kwargs['timeout'] = min(kwargs.get('timeout', 15), 15, remaining)
        return fetch(url, **kwargs)

    code, outer, outer_url = _resolve_city(bounded_fetch, directory, city, aliases, bounds, simplify, feature_bounds)
    if not outer:
        return None
    municipal_credit = {'attribution': '法国行政区 API · 官方 commune 市界', 'source_url': COMMUNES_DOC}
    result = {'status': 'ready', 'name': city, 'country_code': 'FR', 'source': 'fr-geo-api',
              'scope': 'city', 'stage': 'city', 'schema': 6, 'district_count': 0, 'partial': False,
              'coordinate_system': 'WGS84', 'municipality_code': code,
              'geometry_source_url': outer_url, 'sources': [municipal_credit], **municipal_credit,
              'fetched_at': time.time(), 'geojson': {'type': 'FeatureCollection', 'coordinate_system': 'WGS84', 'features': [outer]},
              'message': '城市外轮廓已加载。'}
    if not include_children:
        return result
    if code in _ARRONDISSEMENTS:
        child_url = _query({'codeParent': code, 'type': 'arrondissement-municipal',
                            'fields': 'nom,code,codeParent,type', 'format': 'geojson', 'geometry': 'contour'})
        raw = cached_json(bounded_fetch, directory, child_url)
        children = _group_regions(raw, code, 'nom', 'code', 'codeParent', simplify)
        if len(children) != _ARRONDISSEMENTS[code]:
            raise ValueError('法国市辖区来源返回的区域数量不完整')
        kind, provider = '市辖区（Arrondissements municipaux）', 'fr-geo-api'
        credits = [municipal_credit]
    else:
        # IRIS is the official nationwide neighbourhood statistical geography.
        # Keep this type explicit instead of presenting it as municipal wards.
        child_url = IRIS_WFS + '?' + urllib.parse.urlencode({
            'SERVICE': 'WFS', 'VERSION': '2.0.0', 'REQUEST': 'GetFeature',
            'TYPENAMES': 'STATISTICALUNITS.IRIS:contours_iris', 'CQL_FILTER': f"code_insee='{code}'",
            'SRSNAME': 'EPSG:4326', 'OUTPUTFORMAT': 'application/json', 'COUNT': 500})
        raw = cached_json(bounded_fetch, directory, child_url)
        children = _group_regions(raw, code, 'nom_iris', 'code_iris', 'code_insee', simplify, iris=True)
        kind, provider = '街区统计区域（IRIS，非行政区）', 'fr-ign-iris'
        credits = [municipal_credit, {'attribution': 'IGN / INSEE · Contours IRIS · Licence Ouverte 2.0', 'source_url': IRIS_DOC}]
        if len(children) <= 1:
            return {**result, 'partial': True, 'detail': '该 commune 在官方 IRIS 来源中未细分为多个街区。',
                    'message': '城市外轮廓已加载；官方 IRIS 来源未提供内部街区划分。'}
    expected = {child['properties']['region_code'] for child in children}
    children = select_children(children, outer)
    received = {child['properties']['region_code'] for child in children}
    if not children:
        raise ValueError('法国详细分区与官方城市轮廓不一致')
    ratio = coverage(children, outer)
    missing = sorted(expected - received)
    details = []
    if missing:
        details.append(f'尚缺 {len(missing)} 个有效区域边界')
    if ratio < .9:
        details.append('内部区域尚未完整覆盖城市范围')
    result.update(source=provider, scope='districts', stage='districts', district_count=len(children),
                  expected_district_count=len(expected), missing_region_codes=missing,
                  subdivision_coverage=ratio, partial=bool(details), region_kind=kind, boundary_kind=kind,
                  boundary_level='municipal-arrondissement' if code in _ARRONDISSEMENTS else 'IRIS',
                  sources=credits, attribution=' / '.join(credit['attribution'] for credit in credits),
                  geometry_source_urls=[outer_url, child_url], detail='；'.join(details),
                  geojson={**result['geojson'], 'features': [outer, *children]},
                  message=f'已取得 {len(children)} 个{kind}的真实边界及名称。' + ('；'.join(details) + '，可重试补齐。' if details else ''))
    if provider == 'fr-ign-iris':
        result['scope_note'] = '采用 IGN / INSEE 官方 IRIS 街区统计划分，按 commune 代码匹配城市范围。'
    return result
