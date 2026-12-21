"""Public UI rendering with a strict same-origin, robots-aware network budget."""
from pathlib import Path
from shutil import which
from time import monotonic
from urllib.parse import urlsplit
import re

def render(url,ua,reserve,action,on_denied):
    from playwright.sync_api import sync_playwright,Error
    host=urlsplit(url).netloc
    ends=monotonic()+70
    with sync_playwright() as pw:
        executable=None if Path(pw.chromium.executable_path).exists() else which('chromium') or which('google-chrome')
        with pw.chromium.launch(headless=True,executable_path=executable,timeout=8000) as browser:
            context=browser.new_context(user_agent=ua,service_workers='block',accept_downloads=False)
            def handle(route):
                req=route.request;parsed=urlsplit(req.url)
                if (req.method!='GET' or parsed.scheme!='https' or parsed.netloc!=host
                    or req.resource_type not in ('document','script','xhr','fetch')
                    or monotonic()>=ends or not reserve(req.url)):
                    route.abort();return
                try:
                    response=route.fetch(max_redirects=0,timeout=7000)
                    if 300<=response.status<400 or response.status in (401,403,429,503):
                        route.abort()
                        if req.resource_type=='document' and response.status in (401,403,429,503):
                            # No new requests after a site refusal in this browser context.
                            on_denied(url)
                            context.set_offline(True)
                    else:route.fulfill(response=response)
                except Error:route.abort()
            context.route('**/*',handle)
            page=context.new_page()
            try:
                response=page.goto(url,wait_until='domcontentloaded',timeout=25000)
                if not response or not response.ok:return None
                return action(page)
            finally:context.close()

def arianna(url,ua,reserve,on_denied):
    def action(page):
        page.get_by_role('link',name='Fonte ufficiale',exact=True).first.wait_for(timeout=10000)
        return page.content()
    return render(url,ua,reserve,action,on_denied)

def jobs(url,ua,reserve,region,on_denied):
    def action(page):
        # Reuse the public, rendered list when it contains source anchors.
        from institutional_monitor import links,scoped
        html=page.content()
        if any(scoped(u,ctx,region,[]) for u,ctx in links(html,url)):
            return [(url,html)],True
        def select_region():
            field=page.get_by_role('combobox',name=re.compile('Regione',re.I)).first
            field.wait_for(timeout=9000)
            if field.evaluate("el => el.tagName")=='SELECT':
                field.select_option(label=region,timeout=5000)
            else:
                field.click(timeout=4000)
                page.get_by_role('option',name=region,exact=True).click(timeout=4000)
        select_region()
        cards=page.locator('a[href*="/lavoro-psicologi/"],button').filter(has_text=re.compile('Scopri la proposta|Vedi dettagli',re.I))
        cards.first.wait_for(timeout=7000)
        result=[];count=cards.count()
        for i in range(min(count,5)):
            # Normal public interaction only; no guessed UUIDs or API endpoints.
            cards.nth(i).click(timeout=5000)
            page.wait_for_url(re.compile(r'/lavoro-psicologi/[a-f0-9-]{36}'),timeout=5000)
            page.locator('a[href^="https://"]').filter(has_text=re.compile('fonte|originale|sito ufficiale|candidatura',re.I)).first.wait_for(timeout=6000)
            result.append((page.url,page.content()))
            if i+1<min(count,5):
                page.back(wait_until='domcontentloaded',timeout=10000)
                select_region()
                cards.first.wait_for(timeout=7000)
        return result,count>5
    return render(url,ua,reserve,action,on_denied)
