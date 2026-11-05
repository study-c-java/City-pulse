"""Restore referenced OSM node tags without changing saved route geometry."""
import concurrent.futures
import json
import threading
import time
from datetime import datetime
from pathlib import Path


STOP_ROLES = {'stop', 'platform', 'stop_entry_only', 'stop_exit_only',
              'platform_entry_only', 'platform_exit_only'}
_LOCK = threading.RLock()


def stop_name(tags):
    return next((str(tags[key]).strip() for key in ('name', 'name:en', 'name:zh-Hans', 'name:zh', 'official_name')
                 if tags.get(key) and str(tags[key]).strip()), '')


def node_tags(osm):
    return {str(item['id']): item.get('tags', {}) for item in osm.get('elements', [])
            if item.get('type') == 'node' and item.get('id') is not None}


def enrich_stop_nodes(osm, directory, fetch):
    """Old relation-only caches need separate node records; new queries include them."""
    elements = osm.get('elements', [])
    references = {str(member['ref']) for relation in elements if relation.get('type') == 'relation'
                  for member in relation.get('members', [])
                  if member.get('type') == 'node' and member.get('role', '').lower() in STOP_ROLES
                  and member.get('ref') is not None}
    tags = node_tags(osm)
    missing = references - {identifier for identifier, value in tags.items() if stop_name(value)}
    if not missing:
        return osm
    path = Path(directory) / 'osm-stop-names.json'
    def read_cache():
        try:
            data = json.loads(path.read_text(encoding='utf-8'))
            return data.get('nodes', {}) if isinstance(data, dict) else {}
        except (OSError, ValueError):
            return {}
    with _LOCK:
        cache = read_cache()
    restored = {identifier: entry['element'] for identifier, entry in cache.items()
                if identifier in missing and time.time() - entry.get('fetched_at', 0) < 30 * 86400
                and stop_name(entry.get('element', {}).get('tags', {}))}
    ids = sorted(missing - restored.keys(), key=int)
    deadline = time.monotonic() + 28
    downloaded = {}
    def acquire(batch):
        remaining = deadline - time.monotonic()
        if remaining < 1:
            return [], None
        url = 'https://api.openstreetmap.org/api/0.6/nodes.json?nodes=' + ','.join(batch)
        try:
            body, _ = fetch(url, timeout=min(10, remaining), max_bytes=2_000_000)
            return json.loads(body).get('elements', []), url
        except (OSError, ValueError):
            return [], None
    batches = [ids[i:i+120] for i in range(0, len(ids), 120)]
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        for nodes, url in pool.map(acquire, batches):
            for item in nodes:
                identifier = str(item.get('id', ''))
                if item.get('type') != 'node' or identifier not in missing:
                    continue
                if stop_name(item.get('tags', {})):
                    restored[identifier] = item
                    downloaded[identifier] = {'element': item, 'fetched_at': time.time(), 'source_url': url}
                elif item.get('visible') is False and deadline - time.monotonic() > 1:
                    # A saved feed can refer to a subsequently deleted stop.
                    # Use its own visible history at the feed's timestamp.
                    history_url = f'https://api.openstreetmap.org/api/0.6/node/{identifier}/history.json'
                    try:
                        body, _ = fetch(history_url, timeout=min(8, deadline-time.monotonic()), max_bytes=500_000)
                        snapshot = osm.get('osm3s', {}).get('timestamp_osm_base')
                        cutoff = datetime.fromisoformat(snapshot.replace('Z', '+00:00')) if snapshot else None
                        history = [entry for entry in json.loads(body).get('elements', [])
                                   if entry.get('visible') is not False and stop_name(entry.get('tags', {}))
                                   and (cutoff is None or datetime.fromisoformat(entry['timestamp'].replace('Z', '+00:00')) <= cutoff)]
                        if history:
                            entry = max(history, key=lambda row: row.get('version', 0))
                            restored[identifier] = entry
                            downloaded[identifier] = {'element': entry, 'fetched_at': time.time(), 'source_url': history_url}
                    except (OSError, ValueError, KeyError, TypeError):
                        pass
    if downloaded:
        with _LOCK:
            combined = {**read_cache(), **downloaded}
            combined = dict(sorted(combined.items(), key=lambda pair: pair[1].get('fetched_at', 0))[-10_000:])
            path.parent.mkdir(parents=True, exist_ok=True)
            temporary = path.with_suffix('.tmp-' + str(time.time_ns()))
            try:
                temporary.write_text(json.dumps({'schema': 1, 'nodes': combined}, ensure_ascii=False), encoding='utf-8')
                temporary.replace(path)
            finally:
                temporary.unlink(missing_ok=True)
    if not restored:
        return osm
    return {**osm, 'elements': [item for item in elements if item.get('type') != 'node'
                              or str(item.get('id')) not in restored] + list(restored.values())}
