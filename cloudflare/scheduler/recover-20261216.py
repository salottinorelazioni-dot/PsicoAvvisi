"""Request today's missing scan once; never force a scan or send Telegram."""
import json
import os
from datetime import datetime
import requests
from zoneinfo import ZoneInfo

repo = 'https://api.github.com/repos/salottinorelazioni-dot/PsicoAvvisi'
rome = ZoneInfo('Europe/Rome')
if datetime.now(rome).date().isoformat() != '2026-12-16':
    raise SystemExit(0)

s = requests.Session()
s.headers.update({'Authorization': 'Bearer ' + os.environ['PSICO_GITHUB_ACTIONS_TOKEN'],
                  'Accept': 'application/vnd.github+json'})
changed = s.get(f"{repo}/compare/{os.environ['BEFORE']}...{os.environ['EVENT_SHA']}", timeout=15, allow_redirects=False)
if changed.status_code != 200:
    raise SystemExit(f'Verifica commit GitHub non riuscita: HTTP {changed.status_code}')
if not any(f['filename'] == 'cloudflare/scheduler/recover-20261216.py' and f['status'] == 'added'
           for f in changed.json()['files']):
    raise SystemExit(0)
workflow = f'{repo}/actions/workflows/scan.yml'
response = s.get(workflow + '/runs', params={'per_page': 15}, timeout=15, allow_redirects=False)
if response.status_code != 200:
    raise SystemExit(f'Verifica esecuzioni GitHub non riuscita: HTTP {response.status_code}')
if any(r['status'] != 'completed' and r['event'] in ('workflow_dispatch', 'schedule')
       for r in response.json()['workflow_runs']):
    print('Scansione già richiesta; recupero non inviato.')
    raise SystemExit(0)
response = s.post(workflow + '/dispatches', json={'ref': 'main', 'inputs': {'mode': 'recovery_scan'}},
                  timeout=15, allow_redirects=False)
if response.status_code not in (200, 201, 202, 204):
    raise SystemExit(f'GitHub non ha accettato il recupero: HTTP {response.status_code}')
print('GitHub ha accettato il recupero non forzato, senza invii Telegram.')
