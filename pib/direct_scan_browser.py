"""Browser test of the actual button with mocked GitHub responses only."""
import argparse,json
from functools import partial
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from pathlib import Path
from threading import Thread
from playwright.sync_api import sync_playwright,expect
def main():
 p=argparse.ArgumentParser();p.add_argument('--browser',required=True);a=p.parse_args()
 server=ThreadingHTTPServer(('127.0.0.1',0),partial(SimpleHTTPRequestHandler,directory=str(Path('site').resolve())))
 Thread(target=server.serve_forever,daemon=True).start()
 origin=f'http://127.0.0.1:{server.server_port}'
 fake='github_pat_'+'x'*40
 calls=[]
 try:
  with sync_playwright() as pw:
   browser=getattr(pw,a.browser).launch()
   context=browser.new_context(viewport={'width':390,'height':844},service_workers='block')
   def api(route):
    request=route.request
    if request.method=='OPTIONS':
     route.fulfill(status=204,headers={'Access-Control-Allow-Origin':origin,'Access-Control-Allow-Methods':'GET,POST,OPTIONS','Access-Control-Allow-Headers':'authorization,content-type,x-github-api-version,accept'})
     return
    assert request.headers.get('authorization')=='Bearer '+fake
    calls.append((request.method,request.url,request.post_data))
    payload={'workflow_runs':[]} if '/runs?' in request.url else {'workflow_run_id':42} if request.method=='POST' else {'id':42,'status':'completed','conclusion':'success'}
    route.fulfill(status=200,headers={'Access-Control-Allow-Origin':origin},json=payload)
   context.route('https://api.github.com/**',api)
   context.route('**/*',lambda route:route.fallback() if route.request.url.startswith('https://api.github.com/') else route.continue_() if route.request.url.startswith(origin+'/') else route.abort())
   page=context.new_page()
   errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
   page.goto(origin)
   page.locator('#manual-scan').click()
   page.locator('#scan-token').fill(fake)
   page.locator('#scan-auth-submit').click()
   expect(page.locator('#scan-help')).to_contain_text('Nuova ricerca richiesta')
   assert len(context.pages)==1 and page.url.startswith(origin)
   assert [m for m,_,_ in calls]==['GET','POST']
   assert json.loads(calls[1][2])=={'ref':'main','inputs':{'mode':'force_scan'}}
   assert page.locator('#scan-token').input_value()==''
   assert page.evaluate("(t)=>!JSON.stringify(localStorage).includes(t)&&!JSON.stringify(sessionStorage).includes(t)",fake)
   expect(page.locator('#scan-help')).to_contain_text('Ricerca completata',timeout=15000)
   page.locator('#manual-scan').click()
   expect(page.locator('#scan-help')).to_contain_text('Nuova ricerca richiesta')
   assert len([x for x in calls if x[0]=='POST'])==2
   assert not errors,errors
   browser.close()
  print('Direct scan button: authenticated mocked dispatch, no navigation, no persistent token, repeat click, status verified')
 finally:server.shutdown()
if __name__=='__main__':main()
