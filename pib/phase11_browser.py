"""Phase 11 real browser gate. Synthetic interaction fixture + immutable public archive.
No private holdout, external request, Telegram delivery or production write.
"""
import argparse,json
from functools import partial
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from pathlib import Path
from threading import Thread
from urllib.parse import urlsplit,parse_qs
from playwright.sync_api import sync_playwright,expect
from pib.phase10_browser import fixture,ready,assert_layout

def main():
 p=argparse.ArgumentParser()
 p.add_argument('--site',type=Path,required=True)
 p.add_argument('--archive',type=Path,required=True)
 p.add_argument('--out',type=Path,required=True)
 p.add_argument('--browser',choices=('chromium','webkit'),default='chromium')
 p.add_argument('--executable',type=Path)
 a=p.parse_args()
 a.out.mkdir(parents=True,exist_ok=True)
 archive=json.loads(a.archive.read_text())
 payload=fixture()
 first=payload['notices'][0]
 first['document_evidence'].update(degree={'value':'Laurea in Psicologia','evidence':'Laurea in Psicologia','source':first['url']},
      register={'value':'Albo degli Psicologi','evidence':'Iscrizione all’Albo degli Psicologi','source':first['url']})
 first['supervised_review']={'source':first['url'],'mandatory_requirements':['Almeno uno tra i titoli elencati nel documento'],'preferred_requirements':['Esperienza con minori'],'scored_requirements':['Master: 10 punti']}
 first['smart_validation']={'scored_mentions':[{'value':'scored','evidence':'Specializzazione in psicoterapia: punti 2','source':first['url']}]}
 other=payload['notices'][1]
 other['positions']=[{'title':'Dirigente psicologo – sede A','source':other['url'],'deadline':other['deadline'],'deadline_evidence':other['deadline_evidence'],'notice_details':{},'document_evidence':{'register':{'value':'Albo degli Psicologi','evidence':'Albo degli Psicologi','source':other['url']}}},
                     {'title':'Dirigente psicologo – sede B','source':other['url'],'deadline':other['deadline'],'deadline_evidence':other['deadline_evidence'],'notice_details':{},'document_evidence':{'experience':{'value':'Esperienza clinica','evidence':'Esperienza clinica','source':other['url']}}}]
 active={'data':payload}
 hits=[];external=[];errors=[]
 class Handler(SimpleHTTPRequestHandler):
  def log_message(self,*args):pass
  def do_GET(self):
   path=urlsplit(self.path).path
   hits.append(('GET',self.path))
   if path=='/legacy-shell-fixture':
    self.send_response(200)
    self.send_header('Content-Type','text/html; charset=utf-8')
    self.end_headers()
    self.wfile.write(b'<!doctype html><title>Previous shell fixture</title>')
   elif path in ('/data.json','/telegram.json','/schools.json'):
    data={'/data.json':active['data'],'/telegram.json':{'status':'missing'},'/schools.json':{'groups':[]}}[path]
    raw=json.dumps(data).encode()
    self.send_response(200);self.send_header('Content-Type','application/json');self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)
   else:super().do_GET()
  def do_POST(self):
   hits.append(('POST',self.path));self.send_error(403)
 server=ThreadingHTTPServer(('127.0.0.1',0),partial(Handler,directory=str(a.site.resolve())))
 Thread(target=server.serve_forever,daemon=True).start()
 origin=f'http://127.0.0.1:{server.server_port}'
 def inspect_overflow(page):
  assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
 with sync_playwright() as pw:
  launch={'executable_path':str(a.executable)} if a.executable else {}
  browser=getattr(pw,a.browser).launch(headless=True,**launch)
  def make_page(scheme='light',width=390):
   ctx=browser.new_context(viewport={'width':width,'height':844},color_scheme=scheme,timezone_id='Europe/Rome',accept_downloads=True)
   ctx.route('**/*',lambda route:route.continue_() if route.request.url.startswith(origin+'/') else (external.append(route.request.url),route.abort()))
   page=ctx.new_page()
   page.on('pageerror',lambda e:errors.append(str(e)))
   return page
  page=make_page()
  page.goto(origin+'/legacy-shell-fixture')
  assert page.evaluate("""async()=>{await caches.open('psicoavvisi-v35');await caches.open('unrelated-cache');return await caches.has('psicoavvisi-v35')}""")
  ready(page,origin+'/')
  page.evaluate("()=>navigator.serviceWorker.ready")
  page.reload(wait_until='networkidle')
  page.wait_for_function("()=>!!navigator.serviceWorker.controller")
  cache=page.evaluate("""async()=>{const c=await caches.open('psicoavvisi-v38');return (await c.keys()).map(x=>new URL(x.url).pathname+new URL(x.url).search)}""")
  assert '/applications.js?v=002' in cache and '/opportunities.js?v=071' in cache
  assert not any('/data.json' in x or '/telegram.json' in x or '/coverage.json' in x for x in cache)
  cache_names=page.evaluate("()=>caches.keys()")
  assert 'psicoavvisi-v35' not in cache_names and 'unrelated-cache' in cache_names
  navigation=page.get_by_role('navigation',name='Navigazione principale')
  settings=navigation.get_by_role('button',name='Impostazioni')
  settings.focus()
  expect(settings).to_be_focused()
  settings.press('Enter')
  expect(settings).to_have_attribute('aria-pressed','true')
  assert page.locator('#credential-degree').evaluate('(control) => [...control.labels].some(label => label.textContent.trim())')
  page.locator('#credentials-panel > summary').click()
  expect(page.locator('#credential-degree')).to_have_value('unknown')
  page.locator('#credential-degree').select_option('yes')
  page.locator('#credential-register').select_option('no')
  page.locator('#save-credentials').click()
  expect(page.locator('#credentials-message')).to_contain_text('salvati solo')
  page.locator('nav [data-tab="home"]').click()
  card=page.locator('#psico-notice-a')
  card.locator('.notice-actions > .notice-details > summary').click()
  panel=card.locator('.application-assistant')
  panel.locator(':scope > summary').click()
  expect(panel.get_by_text('Specializzazione in psicoterapia: punti 2',exact=True)).to_be_visible()
  expect(panel.get_by_text('Qualifica autodichiarata',exact=True)).to_have_count(1)
  expect(panel.get_by_text('Da confrontare con il bando',exact=True)).to_have_count(1)
  expect(panel.get_by_text('Preferenziale',exact=True)).to_be_visible()
  expect(panel.get_by_text('Valutabile a punteggio',exact=True)).to_be_visible()
  expect(panel.get_by_text('Almeno uno tra i titoli elencati nel documento',exact=True)).to_be_visible()
  panel.get_by_role('button',name='Segui candidatura',exact=True).click()
  panel.locator('[data-check="read"]').check()
  panel.locator('[data-check="cv"]').check()
  expect(panel.locator(':scope > summary')).to_contain_text('2/6')
  assert panel.locator('[data-check="cv"]').is_checked()
  inspect_overflow(page)
  panel.screenshot(path=str(a.out/'assistant-mobile.png'))
  with page.expect_download() as downloaded:panel.get_by_role('button',name='Scarica bozza da adattare').click()
  draft=Path(downloaded.value.path()).read_text()
  assert '[nome e cognome]' in draft and 'Non costituisce una domanda valida' in draft
  with page.expect_download() as downloaded:panel.get_by_role('button',name='Calendario con avviso 1 giorno prima').click()
  ics=Path(downloaded.value.path()).read_text()
  assert 'BEGIN:VALARM' in ics and 'TRIGGER:-P1D' in ics
  share=urlsplit(panel.get_by_role('link',name='Condividi bando su Telegram').get_attribute('href'))
  params=parse_qs(share.query)
  assert share.netloc=='t.me' and set(params)=={'url','text'} and params['url']==[first['url']]
  card.locator('.heart').click()
  page.locator('nav [data-tab="saved"]').click()
  dashboard=page.locator('#my-applications')
  expect(dashboard).to_contain_text('2/6 controlli')
  dashboard.locator('.application-assistant > summary').click()
  dashboard.locator('[data-check="form"]').check()
  expect(dashboard).to_contain_text('3/6 controlli')
  page.locator('nav [data-tab="profile"]').click()
  page.locator('#profile [data-tab="notifications"]').click()
  expect(page.locator('#application-reminders')).to_contain_text('entro 7 giorni')
  page.reload(wait_until='networkidle')
  page.locator('nav [data-tab="saved"]').click()
  expect(dashboard).to_contain_text('3/6 controlli')
  dashboard.locator('.application-assistant > summary').click()
  expect(dashboard.locator('[data-check="form"]')).to_be_checked()
  dashboard.get_by_role('button',name='Segna come inviata').click()
  expect(dashboard).to_contain_text('Invio autodichiarato')
  page.locator('nav [data-tab="profile"]').click()
  page.locator('#profile [data-tab="notifications"]').click()
  expect(page.locator('#application-reminders')).to_contain_text('Nessun promemoria attuale')
  first['deadline_evidence']='Termine modificato nel documento'
  page.reload(wait_until='networkidle')
  page.locator('nav [data-tab="saved"]').click()
  expect(dashboard).to_contain_text('Da ricontrollare')
  dashboard.locator('.application-assistant > summary').click()
  expect(dashboard.locator('[data-check="read"]')).not_to_be_checked()
  expect(dashboard.get_by_role('button',name='Calendario con avviso 1 giorno prima')).to_have_count(0)
  dashboard.get_by_role('button',name='Ricontrolla e aggiorna candidatura').click()
  expect(dashboard).to_contain_text('0/6 controlli')
  page.locator('nav [data-tab="home"]').click()
  multi=page.locator('#psico-notice-b')
  multi.locator('.notice-actions > .notice-details > summary').click()
  positions=multi.locator('.positions > .position')
  positions.nth(0).locator(':scope > summary').click()
  positions.nth(0).locator('.application-assistant > summary').click()
  expect(positions.nth(0).locator('.requirement-list')).to_contain_text('Albo degli Psicologi')
  positions.nth(0).locator('[data-check="read"]').check()
  positions.nth(1).locator(':scope > summary').click()
  positions.nth(1).locator('.application-assistant > summary').click()
  expect(positions.nth(1).locator('.requirement-list')).to_contain_text('Esperienza clinica')
  expect(positions.nth(1).locator('.requirement-list')).not_to_contain_text('Albo degli Psicologi')
  expect(positions.nth(1).locator('[data-check="read"]')).not_to_be_checked()
  page.locator('#status').select_option('unknown')
  page.locator('#psico-notice-d .notice-actions > .notice-details > summary').click()
  unknown=page.locator('#psico-notice-d .application-assistant')
  unknown.locator(':scope > summary').click()
  expect(unknown).to_contain_text('Termine non verificato')
  expect(unknown.get_by_role('button',name='Calendario con avviso 1 giorno prima')).to_have_count(0)
  page.locator('nav [data-tab="profile"]').click()
  if not page.locator('#credentials-panel').evaluate('(n)=>n.open'):page.locator('#credentials-panel > summary').click()
  expect(page.locator('#credential-degree')).to_have_value('yes')
  page.once('dialog',lambda dialog:dialog.accept())
  page.locator('#clear-credentials').click()
  expect(page.locator('#credentials-message')).to_contain_text('cancellati')
  expect(page.locator('#credential-degree')).to_have_value('unknown')
  page.locator('nav [data-tab="saved"]').click()
  expect(dashboard).to_contain_text('Nessuna candidatura seguita')
  expect(page.locator('#result-count')).to_have_text('1 risultato')
  # The application storage keys are absent, while existing favorite persists.
  stored=page.evaluate("()=>Object.keys(localStorage)")
  assert 'psicoavvisi-applications-v1' not in stored and 'psicoavvisi-credentials-v1' not in stored
  assert 'psicoavvisi-saved' in stored
  page.context.close()
  active['data']=archive
  # Real archive: all searchable original rows unchanged; open actual assistant.
  for scheme in ['light','dark']:
   page=make_page(scheme,width=320)
   ready(page,origin+'/')
   assert_layout(page,scheme)
   page.locator('#filter-panel summary').click()
   page.locator('#status').select_option('all')
   expect(page.locator('#result-count')).to_have_text(f"{len(archive['notices'])} risultati")
   parent=page.locator('#results .notice-actions > .notice-details').filter(has=page.locator('.application-assistant')).first
   parent.locator(':scope > summary').click()
   panel=parent.locator('.application-assistant').first
   panel.locator(':scope > summary').click()
   expect(panel).to_contain_text('Checklist personale')
   inspect_overflow(page)
   panel.screenshot(path=str(a.out/f'real-archive-{scheme}.png'))
   page.context.close()
  browser.close()
 server.shutdown()
 assert not errors,errors
 assert not external,external
 assert all(method=='GET' for method,_ in hits),hits
 assert all('credential' not in path and 'application-state' not in path for _,path in hits)
 report={'role':'phase11_application_browser','browser':a.browser,'technical_gate':True,'public_archive_notices':len(archive['notices']),
  'profile_and_checklist_local':True,'per_position_isolation':True,'revision_invalidates_checks':True,'unknown_deadline_no_alarm':True,
  'draft_download':True,'calendar_alarm_download':True,'telegram_share_public_fields_only':True,'reminders_and_submission_state':True,
  'clear_preserves_favorites':True,'service_worker_shell_verified':True,'real_archive_320px_light_dark':True,
  'keyboard_navigation_and_credential_label':True,
  'external_requests':external,'page_errors':errors,'post_requests':0,'catalog_written':False,
  'limitations':['Browser emulation; no physical phone, external calendar import or live Telegram delivery.',
                 'Documented evidence and self-declared profile are guidance, not an admission decision.',
                 'Checklist and credentials local only, no account sync; in-app reminders are not push notifications.']}
 (a.out/'report.json').write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
 print(json.dumps(report,indent=2,ensure_ascii=False))
if __name__=='__main__':main()
