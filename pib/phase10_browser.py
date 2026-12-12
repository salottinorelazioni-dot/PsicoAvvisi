"""Phase 10 browser rehearsal: original production archive + isolated UI fixtures.

Never writes catalogue, uses no private corpus, sends no Telegram notifications.
"""
import argparse
from datetime import datetime,timedelta
from functools import partial
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
import json
from pathlib import Path
from threading import Thread
from zoneinfo import ZoneInfo
from playwright.sync_api import sync_playwright,expect

class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*args):pass

def ids(page):
    return page.locator('#results article.notice[id]').evaluate_all("(nodes)=>nodes.map(n=>n.id).sort()")

def set_field(page,key,value):
    field=page.locator('#'+key)
    field.evaluate("(n,v)=>{n.value=v;n.dispatchEvent(new Event('input',{bubbles:true}));}",value)

def ready(page,url):
    page.goto(url,wait_until='networkidle')
    expect(page.locator('#release')).to_contain_text('Campania ·')
    expect(page.locator('#updated')).not_to_contain_text('Caricamento')
    expect(page.locator('#updated')).not_to_contain_text('non riuscito')

def fixture():
    now=datetime.now(ZoneInfo('Europe/Rome'))
    def row(id,title,days,province,sector,status='scadenza rilevata',seen=0):
        url='https://example.test/'+id+'.pdf'
        deadline=(now.date()+timedelta(days=days)).isoformat() if days is not None else None
        return dict(id=id,title=title,entity='Ente dimostrativo',province=province,sector=sector,
                    category='Dirigente psicologo' if id=='b' else 'Psicologo',url=url,
                    documents=[url],primary_document_url=url,deadline=deadline,
                    deadline_source=url,deadline_evidence='Termine dichiarato nel documento' if deadline else '',
                    deadline_document_read=bool(deadline),validity_version=2,status=status,
                    first_seen=(now-timedelta(days=seen)).isoformat(),last_seen=now.isoformat(),
                    hourly_rates=[dict(amount=40,source=url,evidence='40 euro/ora')],
                    document_evidence={'external_access':{'value':'allowed','source':url,'evidence':'Aperto agli esterni'}},
                    notice_details={},match_reason='Esempio esclusivamente per collaudo grafico')
    return dict(version='UI-test',last_scan=now.isoformat(),requests=0,sources=[],semantic_reviews=[],
        notices=[row('a','Sportello di ascolto psicologico',2,'Napoli','Scuole',seen=3),
                 row('b','Dirigente psicologo',8,'Salerno','Sanità',seen=1),
                 row('c','Selezione psicoterapeuta',-2,'Napoli','Scuole','scaduto',seen=5),
                 row('d','Avviso psicologo da verificare',None,'Caserta','Enti pubblici','da ricontrollare',seen=2),
                 row('e','Incarico di psicologia',5,'Napoli','Scuole',seen=0)])

def assert_layout(page,label):
    dims=page.evaluate("()=>({width:innerWidth,scroll:document.documentElement.scrollWidth})")
    assert dims['scroll']<=dims['width']+1,(label,dims)
    for selector in ('#q','#province','#sector','#status','#filter-panel summary','#sort-order'):
        item=page.locator(selector)
        expect(item).to_be_visible()
        assert item.bounding_box()['height']>=43,(label,selector,item.bounding_box())
    # Body and primary action color contrast under both palettes.
    ratios=page.evaluate("""()=>{
      const css=getComputedStyle(document.documentElement);
      const lum=c=>{let s=c.trim().replace('#','');if(s.length===3)s=s.split('').map(x=>x+x).join('');
        const a=[0,2,4].map(i=>parseInt(s.slice(i,i+2),16)/255).map(v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4);
        return .2126*a[0]+.7152*a[1]+.0722*a[2];};
      const ratio=(a,b)=>{let x=lum(css.getPropertyValue(a)),y=lum(css.getPropertyValue(b));return (Math.max(x,y)+.05)/(Math.min(x,y)+.05)};
      return [['--text','--card'],['--muted','--card'],['--brand','--card'],['--on-brand','--brand'],['--hero-muted','--hero-end'],['--active','--active-bg'],['--urgent','--urgent-bg'],['--alert','--alert-bg']].map(([a,b])=>[a,b,ratio(a,b)]);
    }""")
    assert all(v>=4.5 for _,_,v in ratios),(label,ratios)
    return {'viewport':dims['width'],'theme':page.evaluate("()=>getComputedStyle(document.documentElement).colorScheme"),
            'min_contrast':round(min(x[2] for x in ratios),2)}

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--candidate',type=Path,required=True)
    p.add_argument('--baseline',type=Path,required=True)
    p.add_argument('--archive',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--browser',choices=('chromium','webkit'),default='chromium')
    p.add_argument('--executable',type=Path)
    a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=True)
    servers=[ThreadingHTTPServer(('127.0.0.1',0),partial(Quiet,directory=str(folder.resolve()))) for folder in (a.candidate,a.baseline)]
    for s in servers:Thread(target=s.serve_forever,daemon=True).start()
    urls=[f'http://127.0.0.1:{s.server_port}/' for s in servers]
    archive=json.loads(a.archive.read_text())
    errors=[];blocked=[];comparisons=[];layouts=[]
    with sync_playwright() as pw:
        launch={'executable_path':str(a.executable)} if a.executable else {}
        browser=getattr(pw,a.browser).launch(headless=True,**launch)
        def page_for(payload,width=1280,height=900,scheme='light'):
            ctx=browser.new_context(viewport={'width':width,'height':height},color_scheme=scheme,service_workers='block',timezone_id='Europe/Rome',accept_downloads=True)
            ctx.route('**/*',lambda route:route.fulfill(json=payload) if route.request.url.endswith('/data.json') else
                route.fulfill(json={'status':'missing'}) if route.request.url.endswith('/telegram.json') else
                route.fulfill(json={'groups':[]}) if route.request.url.endswith('/schools.json') else
                route.continue_() if route.request.url.startswith('http://127.0.0.1:') else (blocked.append(route.request.url),route.abort()))
            page=ctx.new_page()
            page.on('pageerror',lambda e:errors.append(str(e)))
            return page
        pages=[page_for(archive) for _ in urls]
        for page,url in zip(pages,urls):ready(page,url)
        for status,province,sector,query in [('open','','',''),('all','','',''),('expired','Napoli','Scuole',''),
                                              ('unknown','','',''),('all','','','psicologia'),('document','','',''),
                                              ('imminent','','',''),('recent','','','')]:
            for page in pages:
                for k,v in [('status',status),('province',province),('sector',sector),('q',query)]:set_field(page,k,v)
            assert ids(pages[0])==ids(pages[1]),(status,province,sector,query)
            assert pages[0].locator('#result-count').inner_text()==pages[1].locator('#result-count').inner_text()
            comparisons.append({'status':status,'province':province,'sector':sector,'query':query,'results':pages[0].locator('#result-count').inner_text()})
        for page in pages:page.context.close()
        for width,height in [(320,740),(390,844),(768,1024),(1280,900)]:
            for scheme in ('light','dark'):
                page=page_for(archive,width,height,scheme);ready(page,urls[0])
                layouts.append(assert_layout(page,f'{width}-{scheme}'))
                if width in (390,1280):page.screenshot(path=str(a.out/f'archive-{width}-{scheme}.png'),full_page=False)
                page.locator('#filter-panel summary').click()
                expect(page.locator('#pay')).to_be_visible()
                assert_layout(page,f'{width}-{scheme}-expanded')
                page.locator('#q').fill('psicologia')
                assert_layout(page,f'{width}-{scheme}-search')
                page.context.close()
        page=page_for(fixture(),390,844)
        ready(page,urls[0])
        expect(page.locator('#result-count')).to_have_text('3 risultati')
        expect(page.locator('nav button')).to_have_count(3)
        expect(page.locator('#manual-scan')).to_have_attribute('type','button')
        expect(page.locator('#pay')).not_to_be_visible()
        page.locator('#manual-scan').click()
        expect(page.locator('#scan-auth-dialog')).to_be_visible()
        expect(page.locator('#scan-token')).to_have_attribute('type','password')
        page.locator('#scan-auth-cancel').click()
        expect(page.locator('#scan-auth-dialog')).not_to_be_visible()
        page.locator('#status').select_option('unknown')
        expect(page.locator('#result-count')).to_have_text('1 risultato')
        page.locator('#status').select_option('open')
        page.locator('#province').select_option('Napoli')
        expect(page.locator('#result-count')).to_have_text('2 risultati')
        page.locator('#clear-filters').click()
        page.locator('#sort-order').select_option('newest')
        expect(page.locator('#results article.notice').first).to_have_attribute('id','psico-notice-e')
        page.locator('#sort-order').select_option('deadline')
        expect(page.locator('#results article.notice').first).to_have_attribute('id','psico-notice-a')
        card=page.locator('#psico-notice-a')
        card.locator('.heart').click()
        expect(card.locator('.heart')).to_have_attribute('aria-pressed','true')
        card.locator('.notice-actions > .notice-details > summary').click()
        expect(card.get_by_text('Dettagli e documenti',exact=True)).to_be_visible()
        expect(card.locator('.view-notice')).to_have_attribute('href','https://example.test/a.pdf')
        with page.expect_download() as download:card.locator('.calendar-button').click()
        assert download.value.suggested_filename.endswith('.ics')
        page.locator('nav [data-tab="saved"]').click()
        expect(page.locator('#result-count')).to_have_text('1 risultato')
        page.locator('nav [data-tab="profile"]').click()
        page.locator('#theme-choice').select_option('dark')
        expect(page.locator('html')).to_have_attribute('data-theme','dark')
        page.reload(wait_until='networkidle')
        expect(page.locator('html')).to_have_attribute('data-theme','dark')
        page.locator('nav [data-tab="profile"]').click()
        page.locator('#theme-choice').select_option('light')
        expect(page.locator('html')).to_have_attribute('data-theme','light')
        page.locator('#theme-choice').select_option('system')
        assert page.locator('html').get_attribute('data-theme') is None
        page.locator('nav [data-tab="profile"]').click()
        page.locator('#profile [data-tab="notifications"]').click()
        expect(page.locator('#telegram-status')).to_have_text('Collegamento da configurare.')
        page.locator('nav [data-tab="home"]').click()
        page.locator('#q').fill('sportello')
        expect(page.locator('#result-count')).to_have_text('1 risultato')
        page.locator('#q').fill('')
        page.screenshot(path=str(a.out/'fixture-mobile-light.png'),full_page=False)
        page.context.close()
        browser.close()
    for server in servers:server.shutdown()
    assert not errors,errors
    assert not blocked,blocked
    report=dict(role='phase10_browser_rehearsal',browser=a.browser,archive_version=archive['version'],archive_notices=len(archive['notices']),
                comparisons=comparisons,layouts=layouts,fixture_interactions='passed',calendar_download=True,
                errors=errors,external_requests=blocked,catalog_written=False,technical_gate=True,
                limitations=['Browser emulation; no physical iOS/Android device test.',
                             'Screenshots from local rehearsal; no live deployment.',
                             'Contrast checks selected palette token pairs, not complete accessibility audit.'])
    (a.out/'report.json').write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
    print(json.dumps(report,indent=2,ensure_ascii=False))
if __name__=='__main__':main()
