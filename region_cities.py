"""Country city choices derived from catalog metadata and search profiles."""
import hashlib
from source_catalog import normalized, bbox_overlap, corrected_catalog_row
from city_map_policy import city_map_policy, capital_city_queries, city_key, city_reference_bounds
from regional_map_overrides import DETAILED_REGIONS, detailed_region

CHINA_REGION_GROUPS = {'HK': '香港特别行政区', 'MO': '澳门特别行政区', 'TW': '台湾地区'}
COUNTRY_DISPLAY_NAMES = {'MA': '摩洛哥王国', 'MC': '摩纳哥公国'}


def choice_matches(choice, identifier):
    return choice['id']==identifier or identifier in choice.get('legacy_ids',[])


def country_choices(rows, profiles, aliases, country_names):
    """Only offer countries with selectable catalog cities or search profiles."""
    grouped = {}
    for row in rows:
        row = corrected_catalog_row(row)
        code = row.get('location.country_code', '').strip().upper()
        if len(code) == 2 and code.isascii() and code.isalpha():
            grouped.setdefault('CN' if code in CHINA_REGION_GROUPS else code, []).append(row)
    result = []
    for code in sorted(set(grouped) | {country for country, _ in DETAILED_REGIONS} | {'CN' if profile[0] in CHINA_REGION_GROUPS else profile[0] for profile in profiles.values()}):
        cities = city_choices(code, grouped.get(code, []), profiles, aliases)
        if not cities:
            continue
        names = country_names.get(code, (code,))
        result.append({'code': code, 'name': names[0], 'display_name': COUNTRY_DISPLAY_NAMES.get(code, names[0]), 'aliases': list(names),
                       'city_count': len(cities),
                       'catalog_records': sum(city['catalog_records'] for city in cities)})
    return result


def city_choices(code, rows, profiles, aliases):
    choices = {}
    names = {}
    rows=[corrected_catalog_row(row) for row in rows]
    eligible=[row for row in rows if row.get('location.country_code','').upper()==code
              and row.get('status','active') in ('','active') and row.get('data_type','').lower() in ('gtfs','gtfs_rt')
              and (row.get('urls.latest') or row.get('urls.direct_download'))]
    for (country, name), region in DETAILED_REGIONS.items():
        if country != code:continue
        key = 'catalog:' + normalized(name) + ':' + normalized(region['subdivision'])
        choices[key] = {'name': name, 'subdivision': region['subdivision'], 'aliases': list(region['aliases']),
                        'bounds': list(region['bounds']), 'profile': False, 'kinds': set(), 'records': set()}
    for name, (country, local_aliases, bounds) in profiles.items():
        if country != code:
            continue
        key = 'profile:' + name
        choices[key] = {'name': name, 'subdivision': '', 'aliases': sorted(set([name, *local_aliases, *aliases.get(name, [])])),
                        'bounds': list(bounds), 'profile': True, 'kinds': set(), 'records': set()}
        for alias in choices[key]['aliases']:
            names.setdefault(normalized(alias), []).append(key)
    for row in rows:
        row = corrected_catalog_row(row)
        if row.get('location.country_code', '').upper() != code or row.get('status', 'active') not in ('', 'active'):
            continue
        kind = row.get('data_type', '').lower()
        if kind not in ('gtfs', 'gtfs_rt') or not (row.get('urls.latest') or row.get('urls.direct_download')):
            continue
        name = (row.get('location.municipality') or '').strip()
        if not name or name.casefold() in ('not_set', 'unknown', 'n/a'):
            continue
        subdivision = (row.get('location.subdivision_name') or '').strip()
        try:
            bounds = [float(row['location.bounding_box.' + part]) for part in
                      ('minimum_longitude', 'minimum_latitude', 'maximum_longitude', 'maximum_latitude')]
            if not (-180 <= bounds[0] < bounds[2] <= 180 and -90 <= bounds[1] < bounds[3] <= 90):
                bounds = None
        except (ValueError, TypeError, KeyError):
            bounds = None
        candidates=names.get(normalized(name), [])
        key = next((key for key in candidates
                    if bounds and bbox_overlap(bounds, choices[key]['bounds'])), None)
        if key is None and bounds is None and len(candidates)==1:
            # An exact, unique configured alias still identifies the city when
            # the publisher does not supply a bbox (e.g. MyWay+ Canberra).
            # A supplied, conflicting bbox must not silently merge homonyms.
            key=candidates[0]
            old_key='catalog:'+normalized(name)+':'+normalized(subdivision)
            old_id=hashlib.sha256((code+':'+old_key).encode()).hexdigest()[:24]
            choices[key].setdefault('legacy_ids',set()).add(old_id)
        if key is None:
            key = 'catalog:' + normalized(name) + ':' + normalized(subdivision)
        if key not in choices:
            choices[key] = {'name': name, 'subdivision': subdivision, 'aliases': [name], 'bounds': bounds,
                            'profile': False, 'kinds': set(), 'records': set()}
        item = choices[key]
        item['records'].add(row.get('id') or row.get('urls.latest') or row.get('urls.direct_download'))
        item['kinds'].add(kind)
        if not item['profile'] and bounds:
            old = item['bounds']
            item['bounds'] = [min(old[0], bounds[0]), min(old[1], bounds[1]), max(old[2], bounds[2]), max(old[3], bounds[3])] if old else bounds
    result = []
    # Supplement missing capitals only after catalog cities have been collected,
    # so existing capital entries keep their IDs and are not offered twice.
    existing_names={normalized(alias) for item in choices.values() for alias in item['aliases']}
    existing_capitals=set()
    for item in choices.values():
        policy=city_map_policy(code,item['name'],item['aliases'],item['bounds'],item['profile'])
        if policy['map_priority'] in ('capital','government_seat'):existing_capitals.add(city_key(policy['map_lookup_name'] or item['name']))
    if choices or eligible:
        for city in capital_city_queries(code):
            if existing_names.intersection(normalized(alias) for alias in city['aliases']) or city_key(city['name']) in existing_capitals:continue
            key='capital:'+city['name']
            choices[key]={'name':city['name'],'subdivision':'','aliases':city['aliases'],
                          'bounds':city['bounds'],'profile':True,'kinds':set(),'records':set(),
                          'query_origin':'capital_reference'}
    if code=='PL':
        krakow=choices.get('catalog:krakow:lesser poland')
        if krakow:
            former='catalog:krakow:lesser poland voivodeship'
            krakow.setdefault('legacy_ids',set()).add(hashlib.sha256((code+':'+former).encode()).hexdigest()[:24])
            # Feed bounding boxes include regional rail services. Use the
            # city's own search extent, not the union of every matched feed.
            krakow['bounds']=[19.7922,49.9676,20.2174,50.1262]
    for key, item in choices.items():
        if 'legacy_ids' in item:item['legacy_ids']=sorted(item['legacy_ids'])
        count = len(item.pop('records'))
        region = detailed_region(code,item['name'],item['aliases'])
        if region:item['bounds'] = list(region['bounds'])
        policy=city_map_policy(code,item['name'],item['aliases'],item['bounds'],item['profile'])
        if policy['map_priority'] in ('capital','government_seat'):
            # Keep the original choice ID while repairing a catalog's country-
            # wide or corrupt rectangle and supplementing native/Chinese names.
            item['bounds']=city_reference_bounds(code,item['name'],item['aliases'],item['bounds'])
            for capital in capital_city_queries(code):
                if city_key(item['name']) in {city_key(value) for value in (capital['name'],*capital['aliases'])}:
                    item['aliases']=sorted(set(item['aliases'])|set(capital['aliases']))
        result.append({**item, **policy, 'id': hashlib.sha256((code + ':' + key).encode()).hexdigest()[:24],
                       'country_code': code, 'catalog_records': count, 'kinds': sorted(item['kinds'])})
    priority={'capital':0,'government_seat':1}
    result=sorted(result, key=lambda item: (priority.get(item['map_priority'],2),item['map_detail']!='districts',not item['profile'], normalized(item['name']), normalized(item['subdivision'])))
    if code in CHINA_REGION_GROUPS:
        result=[{**item,'selection_country_code':'CN','region_group':CHINA_REGION_GROUPS[code]} for item in result]
    elif code == 'CN':
        # Preserve catalog region codes and existing selection IDs for lookup,
        # saved cities, translations and boundary caches; group them under China.
        for region_code in CHINA_REGION_GROUPS:
            result.extend(city_choices(region_code,rows,profiles,aliases))
    return result
