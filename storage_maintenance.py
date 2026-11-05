"""Conservative storage collection. Bundled maps, snapshots and saved cities are never evicted."""
from pathlib import Path
from collections import Counter
from contextlib import contextmanager
from functools import wraps
import hashlib
import json
import os
import re
import threading
import time

LOCK = threading.RLock()
TABLE = re.compile(r'gtfs-[0-9a-f]{32}\.sqlite')
GROUP_FIELDS = ('code', 'table', 'severity', 'action', 'category', 'route_id')
LIMITS = {'INFO': 500, 'WARNING': 750, 'ERROR': 750}


def storage_guard(fn):
    @wraps(fn)
    def guarded(*args, **kwargs):
        with LOCK:
            return fn(*args, **kwargs)
    return guarded


@contextmanager
def exclusive():
    if not LOCK.acquire(blocking=False):
        raise ValueError('正在导入或清理数据，请完成后再试。')
    try:
        yield
    finally:
        LOCK.release()


def atomic_json(path, value):
    temp = path.with_name(path.name + '.maintenance-tmp')
    temp.write_text(json.dumps(value, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    temp.replace(path)


def safe_file(root, path):
    """No junctions/symlinks, and never follow a path outside the project."""
    root = root.resolve()
    if path.is_symlink() or not path.is_file() or root not in path.resolve().parents:
        raise ValueError('清理路径不在项目内：' + str(path))
    for parent in path.parents:
        if parent == root:
            return path
        if parent.is_symlink() or (hasattr(parent, 'is_junction') and parent.is_junction()):
            raise ValueError('不清理链接目录：' + str(parent))
    raise ValueError('清理路径无效')


def references(root):
    """Fail closed: all stored JSON, including backups and parsed caches, protects its tables."""
    data = root / 'data'
    files = [p for p in data.glob('*.json') if p.name != 'storage-last-cleanup.json']
    for directory in ('cities', 'source-cache', 'import-backups'):
        files.extend((data / directory).rglob('*.json'))
    refs = set()
    for path in files:
        safe_file(root, path)
        with path.open(encoding='utf-8', errors='strict') as stream:
            tail = ''
            while chunk := stream.read(1024 * 1024):
                refs.update(TABLE.findall(tail + chunk))
                tail = chunk[-100:]
    return refs


def inventory(root):
    totals = Counter()
    for path in root.rglob('*'):
        if not path.is_file() or path.is_symlink():
            continue
        rel = path.relative_to(root).parts
        key = '/'.join(rel[:2]) if len(rel) > 2 and rel[0] == 'data' else rel[0] if len(rel) > 1 else '其他文件'
        totals[key] += path.stat().st_size
    return {'total_bytes': sum(totals.values()), 'categories': dict(totals.most_common())}


def plan(root, *, downloads=False, diagnostics=False, unused_maps=True, min_age=86400):
    root = Path(root).resolve()
    refs = references(root)
    threshold = time.time() - min_age
    candidates = []
    def add(path, kind):
        safe_file(root, path)
        if path.stat().st_mtime < threshold:
            candidates.append({'path': str(path.relative_to(root)), 'bytes': path.stat().st_size, 'kind': kind})
    for path in (root / 'data/timetables').glob('gtfs-*.sqlite'):
        if TABLE.fullmatch(path.name) and path.name not in refs:
            add(path, '旧时刻表')
    if unused_maps:
        index_path = root / 'data/cities/index.json'
        # Missing or corrupt index must never make every city look unused.
        if index_path.is_file():
            index = json.loads(index_path.read_text(encoding='utf-8'))
            if not isinstance(index.get('cities'), dict):
                raise ValueError('城市目录异常，已停止清理。')
            saved = set(index['cities'])
            for directory, suffixes in (('cities', ('.json',)), ('city-icons', ('.png','.webp','.svg')),
                                        ('map-previews', ('.png','.webp','.json'))):
                for path in (root / 'data' / directory).glob('city-*'):
                    if (re.fullmatch(r'city-[0-9a-f]{24}', path.stem) and path.suffix in suffixes
                            and path.stem not in saved and path.stat().st_mtime < time.time() - 7 * 86400):
                        add(path, '未使用的城市图包与图标')
    # Temporary files are only evicted after a day, even in the initial cleanup.
    for directory in ('source-cache', 'quality', 'timetables'):
        for path in (root / 'data' / directory).glob('*.tmp*'):
            if path.is_file() and path.stat().st_mtime < time.time() - 86400:
                add(path, '过期临时文件')
    if downloads:
        for path in (root / 'data/source-cache').glob('*.zip'):
            add(path, '下载缓存（可重新下载）')
    if diagnostics:
        for pattern in ('*-qa.png', '*-result.png', '*.log'):
            for path in root.glob(pattern):
                if path.stat().st_mtime < time.time() - 7 * 86400:
                    add(path, '旧截图与日志')
    summaries = Counter()
    for item in candidates:
        summaries[item['kind']] += item['bytes']
    quality_bytes = sum(p.stat().st_size for p in (root / 'data/quality').glob('*.jsonl'))
    return {'candidates': candidates, 'candidate_bytes': sum(summaries.values()),
            'by_kind': dict(summaries), 'quality_detail_bytes': quality_bytes,
            'protected': '保留全部已保存城市、有效地图、内置快照、数据源目录、导入备份和被引用时刻表。'}


def compact_report(root, path):
    """Retain exact counts in the summary; keep bounded evidence with honest pagination."""
    report_path = path.with_suffix('.json')
    if not report_path.is_file():
        return 0
    safe_file(root, path)
    report = json.loads(report_path.read_text(encoding='utf-8'))
    if report.get('detail_policy', {}).get('version') == 1:
        return 0
    counts, levels = Counter(), Counter()
    temp = path.with_name(path.name + '.maintenance-tmp')
    before = path.stat().st_size
    try:
        with path.open(encoding='utf-8') as source, temp.open('w', encoding='utf-8') as output:
            for line in source:
                item = json.loads(line)
                key = tuple(item.get(k, '') for k in GROUP_FIELDS)
                severity = item.get('severity', 'INFO')
                if counts[key] >= 50 or levels[severity] >= LIMITS.get(severity, 500):
                    continue
                counts[key] += 1
                levels[severity] += 1
                output.write(json.dumps(item, ensure_ascii=False, separators=(',', ':')) + '\n')
        temp.replace(path)
        report['detail_policy'] = {'version': 1, 'sampled': True, 'per_group_limit': 50,
                                   'retained': sum(levels.values()),
                                   'note': '完整计数保留；明细仅保存分类示例，最多 2000 条。'}
        atomic_json(report_path, report)
        return max(0, before - path.stat().st_size)
    finally:
        temp.unlink(missing_ok=True)


def cleanup(root, *, downloads=False, diagnostics=False, unused_maps=True, min_age=86400):
    root = Path(root).resolve()
    with exclusive():
        current = plan(root, downloads=downloads, diagnostics=diagnostics, unused_maps=unused_maps, min_age=min_age)
        removed, errors, freed = [], [], 0
        for item in current['candidates']:
            path = root / item['path']
            try:
                safe_file(root, path)
                size = path.stat().st_size
                path.unlink()
                removed.append(item)
                freed += size
            except OSError as error:
                errors.append(str(error))
        reports = 0
        for path in (root / 'data/quality').glob('*.jsonl'):
            try:
                saved = compact_report(root, path)
                freed += saved
                reports += bool(saved)
            except (OSError, ValueError) as error:
                errors.append(str(error))
        result = {'completed_at': time.time(), 'freed_bytes': freed, 'removed_count': len(removed),
                  'compacted_reports': reports, 'removed': removed, 'errors': errors,
                  'protected': current['protected']}
        atomic_json(root / 'data/storage-last-cleanup.json', result)
        return result


_last_auto = 0
def auto_cleanup(root):
    global _last_auto
    if time.time() - _last_auto < 86400:
        return
    try:
        with exclusive():
            cleanup(root)
            _last_auto = time.time()
    except (OSError, ValueError):
        pass  # A busy importer or collection failure never interrupts service.


def parser_fingerprint(root):
    digest = hashlib.sha256(b'transit-parser-v1')
    for path in sorted(Path(root).glob('*.py')):
        digest.update(path.name.encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()


def import_key(sha256, source, place, fingerprint):
    # Catalog timestamps, labels and warnings do not change parsing. All source-specific
    # filters and geometry policies remain in the identity.
    display_fields = {'name','provider','coverage','updated','license','registries','catalog_name',
                      'catalog_url','match_basis','featured','coverage_warning','download_used','cache_note'}
    config = {key:value for key,value in source.items() if key not in display_fields}
    return hashlib.sha256(json.dumps([sha256, config, place, fingerprint], sort_keys=True,
                                    ensure_ascii=False, default=str).encode()).hexdigest()


def cached_import(root, key):
    """Reuse saved successful networks only; no second copy of the large network is written."""
    root = Path(root)
    for path in (root / 'data/cities').glob('city-*.json'):
        # Fast prefilter, then parse only a matching file.
        with path.open(encoding='utf-8') as stream:
            tail, found = '', False
            while chunk := stream.read(1024 * 1024):
                if key in tail + chunk:
                    found = True
                    break
                tail = chunk[-80:]
        if not found:
            continue
        result = json.loads(path.read_text(encoding='utf-8'))
        if result.get('import_cache_key') != key or not result.get('lines'):
            continue
        storage = result.get('timetable', {}).get('storage_file')
        if storage and (not TABLE.fullmatch(storage) or not (root / 'data/timetables' / storage).is_file()):
            continue
        report = root / 'data/quality' / (str(result.get('quality_report_id', '')) + '.json')
        if not report.is_file():
            continue
        result['import_reused'] = True
        return result
    return None


def best_sources(sources, proven=(), limit=5):
    """Rank local evidence, curated sources, city match and free static feeds. No network probes."""
    proven = set(proven)
    def rank(item):
        warning = str(item.get('coverage_warning', ''))
        broken = any(word in warning for word in ('已失效', '不覆盖', '不属于'))
        featured = bool(item.get('featured'))
        peripheral = any(word in warning for word in ('跨河', '周边数据源', '不代表该城市', '仅补充'))
        return (broken, item.get('kind') == 'gtfs_rt', peripheral, not featured,
                item.get('id') not in proven, item.get('auth_required', False),
                item.get('kind') == 'osm', '相交' in str(item.get('match_basis', '')))
    result, ids, urls = [], set(), set()
    for item in sorted(sources, key=rank):
        # Same endpoint with distinct operator/mode filters can be separate valid choices.
        urlkey = (item.get('kind'), item.get('url'), json.dumps({k:v for k,v in item.items()
                  if k.endswith('_only') or k in ('agency_ids','route_modes','operator','mode')}, sort_keys=True))
        if item['id'] in ids or (item.get('url') and urlkey in urls):
            continue
        ids.add(item['id'])
        if item.get('url'):
            urls.add(urlkey)
        result.append(item)
        if len(result) >= limit:
            break
    return result


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', required=True)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    value = cleanup(args.root, min_age=0) if args.apply else plan(args.root, min_age=0)
    print(json.dumps(value, ensure_ascii=False))
