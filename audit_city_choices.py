"""Inspect selectable countries/cities without fetching transit feeds or maps."""
import csv
import json
import math
import time
from collections import Counter

from app import DATA, COUNTRIES, CITY_ALIASES, region_city_profiles
from region_cities import country_choices, city_choices
from source_catalog import corrected_catalog_row


def main():
    with (DATA/'feeds_v2.csv').open(encoding='utf-8-sig',newline='') as stream:
        rows=list(csv.DictReader(stream))
    profiles=region_city_profiles()
    countries=country_choices(rows,profiles,CITY_ALIASES,COUNTRIES)
    outcomes=[]
    for country in countries:
        code=country['code'];cities=city_choices(code,rows,profiles,CITY_ALIASES)
        issues=[];identities=Counter(city['id'] for city in cities)
        if not cities:issues.append('国家没有可选城市或地区')
        if any(count>1 for count in identities.values()):issues.append('城市选择标识重复')
        for city in cities:
            if not str(city.get('name','')).strip():issues.append('城市名称为空')
            box=city.get('bounds')
            if box and (len(box)!=4 or not all(isinstance(v,(int,float)) and math.isfinite(v) for v in box)
                        or not(-180<=box[0]<box[2]<=180 and -90<=box[1]<box[3]<=90)):
                issues.append('城市查询范围无效：'+city['name'])
            if not city.get('aliases'):issues.append('城市缺少查询名称：'+city['name'])
        outcomes.append({'code':code,'city_count':len(cities),'issues':issues,
                         'supplemented_queries':[{'id':c['id'],'city':c['name']} for c in cities if c.get('query_origin')=='capital_reference'],
                         'cities':[{'id':c['id'],'name':c['name'],'catalog_records':c['catalog_records'],
                                    'map_detail':c['map_detail'],'query_origin':c.get('query_origin','catalog_or_profile')} for c in cities]})
    corrections=[]
    for row in rows:
        corrected=corrected_catalog_row(row)
        if corrected!=row:
            corrections.append({'id':row.get('id'),'provider':row.get('provider'),
                                'before':{k:row.get(k) for k in ('location.country_code','location.municipality')},
                                'after':{k:corrected.get(k) for k in ('location.country_code','location.municipality')}})
    report={'checked_at':time.time(),'scope':'国家城市目录结构与身份检查；不代表全部城市地图或交通源已联网验证',
            'network_requests':0,'catalog_records':len(rows),'country_count':len(countries),
            'city_count':sum(row['city_count'] for row in outcomes),
            'countries_with_issues':sum(bool(row['issues']) for row in outcomes),
            'supplemented_queries':sum(len(row['supplemented_queries']) for row in outcomes),
            'countries_supplemented':sum(bool(row['supplemented_queries']) for row in outcomes),
            'catalog_corrections':corrections,'countries':outcomes}
    path=DATA/'city-choice-audit.json'
    path.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k not in ('countries','catalog_corrections')},ensure_ascii=False))


if __name__=='__main__':main()
