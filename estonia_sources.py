"""Country-specific corrections for the Estonian transport registry bundles."""
import urllib.parse


# Shared, unreferenced stops made the catalog extents span other continents.
# These are discovery hints, never administrative polygons or moved coordinates.
TALLINN_BOUNDS = [24.45, 59.25, 25.10, 59.65]
EE_BOUNDS = [21.75, 57.45, 28.25, 59.85]
PACKAGES = {
    'tallinn.zip': ('Tallinn', 'Harju maakond', 'city'),
    'estonia_unified_gtfs.zip': ('Tallinn', 'Harju maakond', 'national'),
    'elron.zip': ('Tallinn', 'Harju maakond', 'national_rail'),
    'harjumaa.zip': ('Tallinn', 'Harju maakond', 'regional'),
    'tartu.zip': ('Tartu', 'Tartu maakond', 'city'),
    'parnu.zip': ('Pärnu', 'Pärnu maakond', 'city'),
    'narva.zip': ('Narva', 'Ida-Viru maakond', 'city'),
    'kohtla_jarve.zip': ('Kohtla-Järve', 'Ida-Viru maakond', 'city'),
    'rakvere.zip': ('Rakvere', 'Lääne-Viru maakond', 'city'),
    'ida_viru.zip': ('Ida-Virumaa', 'Ida-Viru maakond', 'regional'),
    'laanemaa.zip': ('Läänemaa', 'Lääne maakond', 'regional'),
    'laane_virumaa.zip': ('Lääne-Virumaa', 'Lääne-Viru maakond', 'regional'),
    'raplamaa.zip': ('Raplamaa', 'Rapla maakond', 'regional'),
    'jogevamaa.zip': ('Jõgevamaa', 'Jõgeva maakond', 'regional'),
    'jarvamaa.zip': ('Järvamaa', 'Järva maakond', 'regional'),
    'polvamaa.zip': ('Põlvamaa', 'Põlva maakond', 'regional'),
    'vorumaa.zip': ('Võrumaa', 'Võru maakond', 'regional'),
    'parnumaa.zip': ('Pärnumaa', 'Pärnu maakond', 'regional'),
    'tartumaa.zip': ('Tartumaa', 'Tartu maakond', 'regional'),
    'valgamaa.zip': ('Valgamaa', 'Valga maakond', 'regional'),
    'viljandimaa.zip': ('Viljandimaa', 'Viljandi maakond', 'regional'),
    'hiiumaa.zip': ('Hiiumaa', 'Hiiu maakond', 'regional'),
    'saaremaa.zip': ('Saaremaa', 'Saare maakond', 'regional'),
    'kaugliinid.zip': ('Tallinn', 'Harju maakond', 'national_bus'),
    'kaugliinid_rahvusvaheline.zip': ('Tallinn', 'Harju maakond', 'international_bus'),
    'tslaevad.zip': ('Lääne maakond', 'Lääne maakond', 'regional_ferry'),
}


def package_for_urls(urls):
    for url in urls:
        parsed = urllib.parse.urlsplit(url or '')
        filename = parsed.path.lstrip('/').casefold()
        if parsed.hostname == 'eu-gtfs.remix.com' and filename in PACKAGES:
            return filename
    return None


def corrected_row(row):
    if row.get('location.country_code', '').upper() != 'EE':
        return row
    # Realtime companions have the same corrupt catalog extent. Resolve only
    # the two known Elron endpoints, not arbitrary files carrying that name.
    realtime = {'mdb-3417': 'https://crowdsourcing.transitous.org/gtfsrt/ee-elron/trip-updates.pb',
                'mdb-3418': 'https://jbb.ghsq.de/gtfs/elron/VehiclePositions'}
    if row.get('id') in realtime and row.get('urls.direct_download') == realtime[row['id']]:
        row = {**row, 'location.municipality': 'Tallinn', 'location.subdivision_name': 'Harju maakond'}
        for key in list(row):
            if key.startswith('location.bounding_box.'):row[key] = ''
        for part, value in zip(('minimum_longitude', 'minimum_latitude', 'maximum_longitude', 'maximum_latitude'), EE_BOUNDS):
            row['location.bounding_box.' + part] = str(value)
        return row
    package = package_for_urls([row.get('urls.direct_download')])
    if not package:
        return row
    city, subdivision, scope = PACKAGES[package]
    row = {**row, 'location.municipality': city, 'location.subdivision_name': subdivision,
           '_estonia_package': package, '_coverage_scope': scope}
    for key in list(row):
        if key.startswith('location.bounding_box.'):
            row[key] = ''
    if city == 'Tallinn':
        # A national service window is not the selected city's validation extent.
        bounds = EE_BOUNDS if scope.startswith('national') or scope.startswith('international') else TALLINN_BOUNDS
        for part, value in zip(('minimum_longitude', 'minimum_latitude', 'maximum_longitude', 'maximum_latitude'), bounds):
            row['location.bounding_box.' + part] = str(value)
    return row


def describe_source(source):
    if source.get('country_code') != 'EE':
        return source
    package = package_for_urls([source.get('url'), *(source.get('download_urls') or [])])
    if not package:
        return source
    source = dict(source)
    city, subdivision, scope = PACKAGES[package]
    source['coverage_scope'] = scope
    source['catalog_extent_note'] = '目录中的异常覆盖框已停用；实际范围以导入行程的真实站点为准。'
    if package == 'tallinn.zip':
        source.update(name='Tallinn TLT · 塔林市内公交与有轨电车',
                      provider='Tallinna Linnatransport / Tallinna linn',
                      coverage='塔林市内及邻近地区；公交、有轨电车，保留方向及支线',
                      coverage_warning='此源为塔林 TLT 城市交通；实际范围按关联行程的站点与轨道几何绘制。',
                      match_basis='塔林城市专用数据源', featured=True,
                      fit_complete_urban_network=True, transit_system='tallinn_tlt', bbox=list(TALLINN_BOUNDS),
                      types=['公交 / 有轨电车', 'GTFS 静态时刻表', '站点与线路几何'])
    elif scope.startswith('national') or scope.startswith('international'):
        source.update(bbox=list(EE_BOUNDS), match_basis='全国 / 跨地区数据源',
                      coverage='爱沙尼亚全国或跨地区线路；包含塔林，但不代表塔林市内交通全网',
                      coverage_warning='跨地区数据源，线路可能延伸至塔林之外；市内交通优先选择 Tallinn TLT。')
    else:
        source.update(coverage=f'{city}，{subdivision}；实际范围以该地区的行程站点为准',
                      coverage_warning='地区来源；目录异常覆盖框不再用作城市匹配或导入验证。')
    return source


def matches_selected_city(source, code, city):
    if code != 'EE' or city.casefold().strip() not in ('tallinn', 'tallin', '塔林'):
        return True
    package = package_for_urls([source.get('url'), *(source.get('download_urls') or [])])
    return not package or PACKAGES[package][0] == 'Tallinn'
