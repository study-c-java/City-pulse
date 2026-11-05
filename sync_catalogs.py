"""Refresh Transitland metadata while retaining usable offline records."""
import concurrent.futures
import json
import time
import urllib.request
from pathlib import Path


def _fetch(url, timeout=12, max_bytes=5_000_000):
    request=urllib.request.Request(url,headers={'User-Agent':'TransitDataLab/1.0'})
    with urllib.request.urlopen(request,timeout=timeout) as response:
        data=response.read(max_bytes+1)
        if len(data)>max_bytes:raise ValueError('Catalog file exceeds size limit')
        return data,dict(response.headers)


def sync_catalog(data_dir, fetch=_fetch):
    directory=data_dir/'transitland';directory.mkdir(parents=True,exist_ok=True)
    index_path=data_dir/'transitland-index.json'
    try:
        payload,_=fetch('https://data.jsdelivr.com/v1/package/gh/transitland/transitland-atlas@main/flat',timeout=12,max_bytes=5_000_000)
        index=json.loads(payload)
        if not isinstance(index.get('files'),list):raise ValueError('Invalid directory index')
        temp=index_path.with_suffix('.tmp');temp.write_bytes(payload);temp.replace(index_path)
    except (OSError,ValueError):
        index=json.loads(index_path.read_text(encoding='utf-8'))
    paths=[item['name'] for item in index['files'] if item['name'].startswith('/feeds/') and item['name'].endswith('.dmfr.json')]
    def read(path):
        target=directory/path.rsplit('/',1)[-1]
        if target.exists() and time.time()-target.stat().st_mtime<86400:
            return path,json.loads(target.read_text(encoding='utf-8')),False
        try:
            payload,_=fetch('https://cdn.jsdelivr.net/gh/transitland/transitland-atlas@main'+path,timeout=8,max_bytes=5_000_000)
            data=json.loads(payload)
            if not isinstance(data.get('feeds'),list):raise ValueError('Invalid feed registry')
            temp=target.with_suffix('.tmp');temp.write_bytes(payload);temp.replace(target)
            return path,data,False
        except (OSError,ValueError):
            if target.exists():return path,json.loads(target.read_text(encoding='utf-8')),True
            return path,None,True
    feeds=[];failed=[]
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        for path,data,stale in pool.map(read,paths):
            if stale:failed.append(path)
            if not data:continue
            for feed in data.get('feeds',[]):
                if feed.get('spec') not in ('gtfs','gtfs-rt'):continue
                ops=list(feed.get('operators') or [])
                ops.extend(op for op in data.get('operators',[]) if any(item.get('feed_onestop_id')==feed.get('id') for item in op.get('associated_feeds',[])))
                feeds.append({**feed,'_operators':ops,'_registry_file':path})
    if not feeds:raise ValueError('No usable feed metadata; existing catalog retained')
    output={'catalog':'Transitland Atlas','license':'CC-BY-4.0','origin':'https://github.com/transitland/transitland-atlas','retrieved_at':time.time(),'feeds':feeds,'failed_files':failed}
    temp=data_dir/'transitland_catalog.tmp'
    temp.write_text(json.dumps(output,ensure_ascii=False),encoding='utf-8');temp.replace(data_dir/'transitland_catalog.json')
    return len(feeds)


if __name__=='__main__':
    print('Catalog records:',sync_catalog(Path(__file__).resolve().parent/'data'))
