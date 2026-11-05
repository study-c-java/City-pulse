"""Bounded downloads and disk-backed timetable construction for large GTFS feeds."""
import gzip
import hashlib
import json
import pickle
import sqlite3
import time
import urllib.request
import uuid
import zipfile
import re
import zlib
from pathlib import Path


VIENNA_URL = 'https://files.mobilitydatabase.org/mdb-648/latest.zip'


def is_vienna(source):
    return source.get('id') == 'catalog-mdb-648' and source.get('country_code') == 'AT'


def describe_vienna(source):
    if not is_vienna(source):return source
    return {**source,'name':'Wiener Linien · 维也纳地铁、电车与公交（含 WLB）',
            'featured':True,'match_basis':'维也纳运营机构',
            'coverage_warning':'完整 GTFS 数据包较大；首次导入需要下载和解析时刻表，请等待完成。'}


def vienna_route_style(source, route):
    if not is_vienna(source) or route.get('agency_id') not in ('03','04') or not route.get('route_short_name'):return {}
    identity='wl:'+route['agency_id']+':'+route.get('route_type','')+':'+route['route_short_name']
    return {'display_route_id':identity,'display_name':route['route_short_name']}


def download_vienna(data_dir, force_refresh=False):
    root = Path(data_dir) / 'source-cache'
    root.mkdir(parents=True, exist_ok=True)
    path = root / 'vienna-mirror.zip'
    metadata = path.with_suffix('.json')
    if not force_refresh and path.exists() and metadata.exists():
        try:
            info = json.loads(metadata.read_text(encoding='utf-8'))
            if time.time() - path.stat().st_mtime < 86400 and info.get('bytes') == path.stat().st_size and isinstance(info.get('headers'),dict):
                return path, info['headers']
        except (OSError,ValueError,TypeError):pass
    temp = root / ('vienna-' + uuid.uuid4().hex + '.tmp')
    try:
        request = urllib.request.Request(VIENNA_URL, headers={'User-Agent': 'TransitDataLab/1.0'})
        size = 0; digest = hashlib.sha256(); started = time.monotonic()
        with urllib.request.urlopen(request, timeout=60) as response, temp.open('wb') as stream:
            headers = dict(response.headers.items())
            while chunk := response.read(1024 * 1024):
                size += len(chunk)
                if size > 256_000_000: raise ValueError('维也纳数据包超过 256 MB 下载上限')
                if time.monotonic() - started > 600: raise ValueError('维也纳数据包下载超时，请重试')
                stream.write(chunk); digest.update(chunk)
        with zipfile.ZipFile(temp) as archive:
            names = set(archive.namelist())
            if not {'agency.txt','stops.txt','routes.txt','trips.txt','stop_times.txt'} <= names:
                raise ValueError('维也纳地址未返回完整 GTFS 数据包；原地图已保留')
            if sum(item.file_size for item in archive.infolist()) > 2_000_000_000:
                raise ValueError('维也纳数据包解压大小超过 2 GB 上限')
        temp.replace(path)
        info = {'url': VIENNA_URL, 'bytes': size, 'sha256': digest.hexdigest(), 'headers': headers}
        meta_temp = metadata.with_name(metadata.name + '.' + uuid.uuid4().hex + '.tmp')
        meta_temp.write_text(json.dumps(info), encoding='utf-8'); meta_temp.replace(metadata)
        return path, headers
    finally:
        temp.unlink(missing_ok=True)


def download_large_feed(source, data_dir, force_refresh=False, *, max_bytes=200_000_000, max_unpacked=2_000_000_000):
    """Stream a large catalog GTFS to disk and reuse a validated download."""
    root = Path(data_dir) / 'source-cache'
    root.mkdir(parents=True, exist_ok=True)
    key = re.sub(r'[^a-zA-Z0-9_-]', '_', source['id'])
    path = root / (key + '.zip')
    metadata = root / (key + '.json')
    if not force_refresh and path.is_file() and metadata.is_file():
        try:
            info = json.loads(metadata.read_text(encoding='utf-8'))
            if (time.time() - path.stat().st_mtime < 86400
                    and info.get('bytes') == path.stat().st_size
                    and zipfile.is_zipfile(path)):
                return path, info.get('headers') or {}
        except (OSError, ValueError, TypeError):
            pass
    urls = list(dict.fromkeys(source.get('download_urls') or [source.get('url')]))
    errors = []
    for url in urls:
        if not url:
            continue
        temp = root / (key + '-' + uuid.uuid4().hex + '.tmp')
        try:
            request = urllib.request.Request(url, headers={'User-Agent': 'TransitDataLab/1.0', 'Accept-Encoding':'gzip'})
            size = 0
            started = time.monotonic()
            with urllib.request.urlopen(request, timeout=60) as response, temp.open('wb') as stream:
                headers = dict(response.headers.items())
                reader=gzip.GzipFile(fileobj=response) if response.headers.get('Content-Encoding','').lower()=='gzip' else response
                while chunk := reader.read(1024 * 1024):
                    size += len(chunk)
                    if size > max_bytes:
                        raise ValueError('GTFS 压缩包超过下载上限')
                    if time.monotonic() - started > 600:
                        raise TimeoutError('GTFS 下载超过 10 分钟')
                    stream.write(chunk)
            with zipfile.ZipFile(temp) as archive:
                names = {Path(name).name.lower() for name in archive.namelist()}
                if not {'agency.txt', 'stops.txt', 'routes.txt', 'trips.txt', 'stop_times.txt'} <= names:
                    raise ValueError('下载地址没有返回完整 GTFS ZIP')
                if sum(item.file_size for item in archive.infolist()) > max_unpacked:
                    raise ValueError('GTFS 解压大小超过 2 GB 上限')
            temp.replace(path)
            metadata.write_text(json.dumps({'url': url, 'bytes': size, 'headers': headers}), encoding='utf-8')
            return path, headers
        except (OSError, ValueError, TimeoutError, zipfile.BadZipFile) as exc:
            errors.append(f'{type(exc).__name__}: {exc}')
        finally:
            temp.unlink(missing_ok=True)
    raise ValueError('GTFS 下载失败；已尝试目录中的地址。' + (f' 最后错误：{errors[-1]}' if errors else ''))


class EventBucket:
    def __init__(self, store, trip_id): self.store=store; self.trip_id=trip_id
    def append(self, entry):
        self.store.connection.execute('INSERT INTO events VALUES (?,?)', (self.trip_id, pickle.dumps(entry, protocol=5)))


class DiskTimetable:
    def __init__(self, data_dir):
        root=Path(data_dir)/'timetables'; root.mkdir(parents=True,exist_ok=True)
        self.path=root/('gtfs-'+uuid.uuid4().hex+'.sqlite')
        self.connection=sqlite3.connect(self.path)
        self.connection.execute('PRAGMA journal_mode=OFF')
        self.connection.execute('PRAGMA synchronous=OFF')
        self.connection.execute('CREATE TABLE events (trip_id TEXT, payload BLOB)')
        self.connection.execute('CREATE TABLE trips (id TEXT PRIMARY KEY, service_id TEXT, payload BLOB)')
        self.count=0; self.max_time=86400; self.indexed=False
    def __getitem__(self, trip_id): return EventBucket(self, trip_id)
    def pop(self, trip_id, default):
        if not self.indexed:
            self.connection.execute('CREATE INDEX events_trip ON events(trip_id)'); self.indexed=True
        return [pickle.loads(row[0]) for row in self.connection.execute('SELECT payload FROM events WHERE trip_id=?',(trip_id,))]
    def append(self, trip):
        self.max_time=max(self.max_time,max(max(e[1] or 0,e[2] or 0) for e in trip['events']))
        self.connection.execute('INSERT INTO trips VALUES (?,?,?)', (trip['id'],trip['service_id'],zlib.compress(json.dumps(trip,separators=(',',':')).encode())))
        self.count+=1
    def __iter__(self):
        for row in self.connection.execute('SELECT payload FROM trips'): yield json.loads(zlib.decompress(row[0]))
    def __len__(self): return self.count
    def ids(self): return {row[0] for row in self.connection.execute('SELECT id FROM trips')}
    def trip(self, trip_id):
        row=self.connection.execute('SELECT payload FROM trips WHERE id=?',(trip_id,)).fetchone()
        return json.loads(zlib.decompress(row[0]))
    def finish(self):
        self.connection.execute('DROP TABLE events')
        self.connection.execute('CREATE INDEX trips_service ON trips(service_id)')
        self.connection.commit(); self.connection.execute('VACUUM'); self.connection.close()
        return {'storage_file':self.path.name,'max_time':self.max_time,'trip_count':self.count}
    def abort(self):
        self.connection.close(); self.path.unlink(missing_ok=True)


def stored_trips(table, services):
    name=table.get('storage_file','')
    import re
    if not re.fullmatch(r'gtfs-[0-9a-f]{32}\.sqlite',name): raise ValueError('时刻表存储标识无效')
    path=Path(__file__).resolve().parent/'data'/'timetables'/name
    connection=sqlite3.connect(path.as_uri()+'?mode=ro',uri=True)
    try:
        for service in services:
            for row in connection.execute('SELECT payload FROM trips WHERE service_id=?',(service,)):
                yield json.loads(zlib.decompress(row[0]))
    finally:connection.close()
