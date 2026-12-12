"""Compact public index for the low-CPU Telegram Worker."""
import argparse,json
from pathlib import Path
from notify_preview import live_deadlines
from scanner import public_http_url

def build_index(data):
    rows=[]
    for row in data['notices']:
        dates=live_deadlines(row,'0001-01-01','00:00')
        url=next((x for x in (row.get('primary_document_url'),row.get('url')) if x and public_http_url(x)),None)
        if not dates or not url:continue
        rows.append(dict(title=' '.join(row.get('title','Avviso').split())[:160],
            entity=str(row.get('entity') or row.get('source_name') or '')[:120],
            province=row.get('province',''),sector=row.get('sector',''),
            first_seen=row.get('first_seen'),dates=dates,url=url))
    return dict(schema=1,last_scan=data.get('last_scan'),rows=rows)

def main():
    p=argparse.ArgumentParser();p.add_argument('archive',type=Path);p.add_argument('output',type=Path);a=p.parse_args()
    a.output.write_text(json.dumps(build_index(json.loads(a.archive.read_text())),ensure_ascii=False,separators=(',',':'))+'\n')
if __name__=='__main__':main()
