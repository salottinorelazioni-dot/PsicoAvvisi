"""Verify the actual generated school coverage directory in a real browser."""
import argparse, json
from functools import partial
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from pathlib import Path
from threading import Thread
from playwright.sync_api import sync_playwright,expect
def main():
 p=argparse.ArgumentParser();p.add_argument('--browser',required=True);args=p.parse_args()
 site=Path('site').resolve()
 data=json.loads((site/'coverage.json').read_text())
 server=ThreadingHTTPServer(('127.0.0.1',0),partial(SimpleHTTPRequestHandler,directory=str(site)))
 Thread(target=server.serve_forever,daemon=True).start()
 origin=f'http://127.0.0.1:{server.server_port}'
 try:
    with sync_playwright() as pw:
        browser=getattr(pw,args.browser).launch()
        for width,scheme in [(320,'dark'),(1280,'light')]:
            page=browser.new_page(viewport={'width':width,'height':850},color_scheme=scheme,service_workers='block')
            page.goto(origin)
            expect(page.locator('#home-coverage-count')).to_have_text(f"{data['linked_references']}/{data['reference_count']} riferimenti BURC")
            page.locator('nav [data-tab="profile"]').click()
            page.locator('.coverage-shortcut').click()
            expect(page.locator('#schools .coverage-panel')).to_be_visible()
            expect(page.locator('#schools .coverage-stat').first).to_contain_text(str(data['configured_sources']))
            page.get_by_role('searchbox',name='Cerca istituto BURC').fill('NAI14300X')
            expect(page.locator('#schools .coverage-entry')).to_have_count(1)
            expect(page.locator('#schools .coverage-entry')).to_contain_text('DELLA PORTA')
            page.get_by_role('searchbox',name='Cerca istituto BURC').fill('')
            page.get_by_label('Stato riferimento').select_option('unlinked')
            expect(page.locator('#schools .coverage-entry')).to_have_count(min(data['not_linked'],30))
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
            page.close()
        browser.close()
    print('Coverage directory: actual data, query, unresolved filter, mobile/desktop OK')
 finally: server.shutdown()
if __name__=='__main__': main()
