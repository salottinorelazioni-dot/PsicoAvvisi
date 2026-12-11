"""Conservative decision for static-only Pages pushes: never start a crawl."""
import sys

STATIC_PATHS=frozenset({
    'site/index.html','site/app.js','site/feedback.js','site/filters.js',
    'site/opportunities.js','site/applications.js','site/style.css','site/sw.js','site/icon.svg',
    'site/manifest.webmanifest','version.py',
})

def static_only(paths):
    paths=set(paths)
    return bool(paths) and paths<=STATIC_PATHS

if __name__=='__main__':
    paths=[p.decode('utf-8',errors='strict') for p in sys.stdin.buffer.read().split(b'\0') if p]
    raise SystemExit(0 if static_only(paths) else 1)
