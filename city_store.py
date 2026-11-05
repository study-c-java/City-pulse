"""Independent, atomic city network storage. City names never become file paths."""
import hashlib
import json
import re
import threading
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from map_coordinates import normalize_network_coordinates


class CityStore:
    def __init__(self,data_dir,lock=None):
        self.root=Path(data_dir)/'cities'
        self.index_path=self.root/'index.json'
        self.legacy=Path(data_dir)/'region_network.json'
        self.lock=lock or threading.RLock()
        self._cache={}

    @staticmethod
    def identifier(network):
        region=network.get('region') or {}
        country=str(region.get('country_code') or '').strip().upper()
        city=unicodedata.normalize('NFKC',str(region.get('city') or '')).strip().casefold()
        if not country or not city:raise ValueError('城市数据缺少国家代码或城市名称')
        return 'city-'+hashlib.sha256((country+':'+city).encode()).hexdigest()[:24]

    def _path(self,city_id):
        if not re.fullmatch(r'city-[0-9a-f]{24}',city_id or ''):raise ValueError('城市标识无效')
        return self.root/(city_id+'.json')

    def _write(self,path,data):
        self.root.mkdir(parents=True,exist_ok=True)
        temp=path.with_suffix('.tmp')
        temp.write_text(json.dumps(data,ensure_ascii=False),encoding='utf-8')
        temp.replace(path)

    def _index(self):
        if self.index_path.exists():
            index=json.loads(self.index_path.read_text(encoding='utf-8'))
            if not isinstance(index,dict) or not isinstance(index.get('cities'),dict):raise ValueError('城市目录格式无效')
            return index
        index={'schema_version':1,'latest_id':None,'cities':{}}
        # Migrate the existing city once; keeping the old file preserves a backup.
        try:network=json.loads(self.legacy.read_text(encoding='utf-8'))
        except (OSError,ValueError):network=None
        if isinstance(network,dict) and network.get('lines'):
            city_id=self.identifier(network);network['city_id']=city_id
            self._write(self._path(city_id),network)
            index['cities'][city_id]=self._metadata(network)
            index['latest_id']=city_id
        self._write(self.index_path,index)
        return index

    def _metadata(self,network,previous=None):
        region=network['region'];source=network.get('source') or {}
        return {**(previous or {}),'id':network['city_id'],'name':region['city'],'country':region.get('country',''),'country_code':region['country_code'],'source_id':source.get('id'),'source_name':source.get('name'),'source_kind':source.get('kind'),'auth_required':bool(source.get('auth_required')),'updated_at':network.get('imported_at'),'line_count':len(network.get('lines',[])),'last_update_error':None}

    def latest_id(self):
        with self.lock:return self._index().get('latest_id')

    def set_latest(self, city_id):
        with self.lock:
            index=self._index()
            if city_id not in index['cities']:raise ValueError('城市已删除')
            if index.get('latest_id')!=city_id:
                index['latest_id']=city_id
                self._write(self.index_path,index)

    def list(self):
        with self.lock:
            index=self._index()
            return sorted((dict(entry) for entry in index['cities'].values()),key=lambda e:(e.get('name',''),e.get('country_code','')))

    def load(self,city_id=None):
        with self.lock:
            index=self._index();city_id=city_id or index.get('latest_id')
            if not city_id or city_id not in index['cities']:return None
            try:
                path=self._path(city_id);stat=path.stat();version=(stat.st_mtime_ns,stat.st_size)
                cached=self._cache.pop(city_id,None)
                network=cached[1] if cached and cached[0]==version else normalize_network_coordinates(json.loads(path.read_text(encoding='utf-8')))
                self._cache[city_id]=(version,network)
                while len(self._cache)>3:self._cache.pop(next(iter(self._cache)))
            except (OSError,ValueError):return None
            if not isinstance(network,dict) or (not network.get('lines') and network.get('source',{}).get('kind')!='none'):return None
            network['city_id']=city_id
            # Trip tables and map patterns are read-only; copy the mutable fields
            # that translations and import history update in place.
            return {**network,'translations':dict(network.get('translations') or {}),'quality_history':list(network.get('quality_history') or [])}

    def save(self,network,make_latest=True,require_existing=False):
        with self.lock:
            index=self._index();city_id=self.identifier(network)
            if require_existing and city_id not in index['cities']:raise ValueError('城市已删除，更新结果未保存')
            network['city_id']=city_id
            previous=index['cities'].get(city_id,{})
            self._write(self._path(city_id),network)
            self._cache.pop(city_id,None)
            index['cities'][city_id]=self._metadata(network,previous)
            if make_latest:index['latest_id']=city_id
            self._write(self.index_path,index)
            return city_id

    def delete(self,city_id):
        with self.lock:
            index=self._index()
            if city_id not in index['cities']:raise ValueError('未找到该已保存城市')
            entry=index['cities'].pop(city_id)
            # Commit the directory first so an interrupted delete cannot reload it.
            if index.get('latest_id')==city_id:
                index['latest_id']=max(index['cities'].values(),key=lambda e:e.get('updated_at') or '').get('id') if index['cities'] else None
            self._write(self.index_path,index)
            self._path(city_id).unlink(missing_ok=True)
            self._cache.pop(city_id,None)
            return entry

    def record_attempt(self,city_id,error=None):
        with self.lock:
            index=self._index();entry=index['cities'].get(city_id)
            if entry:
                entry['last_update_attempt']=datetime.now(timezone.utc).isoformat(timespec='seconds')
                entry['last_update_error']=error
                self._write(self.index_path,index)
