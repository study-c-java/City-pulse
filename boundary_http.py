"""Bounded HTTPS reads with a certificate-verified Windows transport fallback."""
import os
from pathlib import Path
import ssl
import subprocess
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request


def read_url(url, timeout=25, max_bytes=24_000_000, headers=None):
    headers = {'User-Agent': 'CityPulse/1.0 (local transit map)', **(headers or {})}
    started = time.monotonic()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=timeout) as response:
            payload = response.read(max_bytes + 1)
            if len(payload) > max_bytes:
                raise ValueError('边界数据超过允许大小')
            return payload, dict(response.headers.items())
    except (urllib.error.URLError, ssl.SSLError, ConnectionResetError) as error:
        reason = error.reason if isinstance(error, urllib.error.URLError) else error
        native = Path(os.environ.get('SystemRoot', 'C:/Windows')) / 'System32' / 'curl.exe'
        remaining = timeout - (time.monotonic() - started)
        if (os.name != 'nt' or urllib.parse.urlparse(url).scheme != 'https'
                or not isinstance(reason, (ssl.SSLError, ConnectionResetError))
                or not native.is_file() or remaining < 1):
            raise
        # Schannel uses the Windows certificate store. Both the first request
        # and redirects retain certificate verification; no trust is weakened.
        with tempfile.TemporaryDirectory(prefix='city-boundary-') as folder:
            body, metadata = Path(folder) / 'body', Path(folder) / 'headers'
            command = [str(native), '--fail', '--silent', '--show-error', '--location',
                       '--proto', '=https', '--proto-redir', '=https',
                       '--max-time', str(round(remaining, 2)), '--max-filesize', str(max_bytes),
                       '--output', str(body), '--dump-header', str(metadata)]
            for name, value in headers.items():
                if '\r' in name + value or '\n' in name + value:
                    raise ValueError('HTTP 请求头无效')
                command.extend(['--header', name + ': ' + value])
            command.extend(['--', url])
            try:
                result = subprocess.run(command, capture_output=True, timeout=remaining + 1,
                                        creationflags=subprocess.CREATE_NO_WINDOW)
            except subprocess.TimeoutExpired as native_error:
                raise OSError('边界 HTTPS 下载超时') from native_error
            if result.returncode:
                raise OSError('边界 HTTPS 下载失败：' + result.stderr.decode('utf-8', 'replace')[:180]) from error
            if not body.exists() or body.stat().st_size > max_bytes:
                raise ValueError('边界数据超过允许大小')
            response_headers = {}
            for line in metadata.read_text(encoding='iso-8859-1').splitlines():
                if line.startswith('HTTP/'):
                    response_headers = {}
                elif ':' in line:
                    name, value = line.split(':', 1)
                    response_headers[name.strip()] = value.strip()
            return body.read_bytes(), response_headers
