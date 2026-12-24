"""Optional Obscura for the public Arianna comparison only."""
from contextlib import contextmanager
from functools import lru_cache
import hashlib
import os
from pathlib import Path
import socket
import subprocess
import tarfile
import tempfile
import time

import requests

RELEASE = 'https://github.com/h4ckf0r0day/obscura/releases/download/v0.2.9/obscura-x86_64-linux.tar.gz'
DIGEST = 'c96b3997f6a9993b113d3f680d4c0799583dace51bc6329803b34d9ec9c71b25'


@lru_cache(maxsize=1)
def executable():
    configured = os.getenv('PSICO_OBSCURA')
    if configured is not None:
        return configured or None
    if os.getenv('GITHUB_ACTIONS') != 'true' or os.getenv('RUNNER_OS') != 'Linux' or os.getenv('RUNNER_ARCH') != 'X64':
        return None
    try:
        with tempfile.TemporaryFile() as archive:
            digest = hashlib.sha256()
            end = time.monotonic() + 35
            with requests.get(RELEASE, stream=True, timeout=(5, 10)) as response:
                response.raise_for_status()
                for block in response.iter_content(262144):
                    if time.monotonic() > end or archive.tell() + len(block) > 80000000:
                        return None
                    digest.update(block)
                    archive.write(block)
            if digest.hexdigest() != DIGEST:
                return None
            archive.seek(0)
            folder = Path(tempfile.mkdtemp(dir=os.environ['RUNNER_TEMP']))
            with tarfile.open(fileobj=archive, mode='r:gz') as package:
                for name in ('obscura', 'obscura-worker'):
                    item = package.getmember(name)
                    if not item.isfile():
                        return None
                    (folder / name).write_bytes(package.extractfile(item).read())
                    (folder / name).chmod(0o700)
            return str(folder / 'obscura')
    except (OSError, KeyError, tarfile.TarError):
        return None


@contextmanager
def server(binary):
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    # No direct browser egress. Only intercepted GETs use the monitor session.
    process = subprocess.Popen(
        [binary, 'serve', '--host', '127.0.0.1', '--port', str(port),
         '--proxy', 'http://127.0.0.1:1'],
        env={'HOME': tempfile.gettempdir(), 'PATH': os.defpath},
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(60):
            if process.poll() is not None:
                break
            with socket.socket() as probe:
                if probe.connect_ex(('127.0.0.1', port)) == 0:
                    yield f'http://127.0.0.1:{port}'
                    return
            time.sleep(.05)
        raise TimeoutError('Obscura startup')
    finally:
        process.terminate()
        try:
            process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


def render(reader, url, origin, binary, initial):
    from playwright.sync_api import sync_playwright
    from urllib.parse import urlsplit
    if url not in (origin+'/?region=Campania', origin+'/?region=Lazio'):
        return ''
    end = time.monotonic() + 42
    cache = {}
    if initial:
        cache[url] = (initial.encode(), 'text/html; charset=utf-8')

    def handle(route):
        req = route.request
        target = req.url
        path = urlsplit(target).path
        if (req.method != 'GET' or not target.startswith(origin+'/')
                or origin in reader.blocked or time.monotonic() >= end
                or not (target == url or path.startswith('/_next/static/')
                        or path in ('/api/snapshot', '/sql-wasm.wasm'))):
            return route.abort()
        if target not in cache:
            if not reader._browser_reserve(target):
                return route.abort()
            try:
                with reader.session.get(target, stream=True, allow_redirects=False, timeout=(4, 7)) as r:
                    if r.status_code in (401, 403, 429, 503):
                        reader._denied(target)
                    if r.status_code != 200:
                        return route.abort()
                    data = bytearray()
                    for block in r.iter_content(65536):
                        data.extend(block)
                        if len(data) > 12000000 or time.monotonic() >= end:
                            return route.abort()
                    cache[target] = (bytes(data), r.headers.get('Content-Type','application/octet-stream'))
            except requests.RequestException:
                return route.abort()
        data, mime = cache[target]
        route.fulfill(body=data, content_type=mime)

    with server(binary) as endpoint, sync_playwright() as pw:
        browser = pw.chromium.connect_over_cdp(endpoint, timeout=5000)
        context = browser.new_context(service_workers='block', accept_downloads=False)
        context.route('**/*', handle)
        page = context.new_page()
        page.goto(url, wait_until='domcontentloaded', timeout=40000)
        page.locator('a[href^="https://"]').filter(has_text='Fonte ufficiale').first.wait_for(
            state='attached', timeout=10000)
        page.wait_for_timeout(400)
        return page.content()
