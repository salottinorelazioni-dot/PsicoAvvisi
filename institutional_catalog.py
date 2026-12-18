"""Generate a small browsing payload; diagnostics stay in the original archive."""
import json
from pathlib import Path

def catalog(data):
    sources=data.get('sources',[])
    return {**{k:v for k,v in data.items() if k not in ('sources','regional_resources','institutional_resources')},
            'sources':[], 'source_summary':{'total':len(sources),'ok':sum(s.get('status')=='ok' for s in sources)}}

def main():
    directory=Path('site')
    data=json.loads((directory/'data.json').read_text(encoding='utf-8'))
    (directory/'catalog.json').write_text(json.dumps(catalog(data),ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf-8')

if __name__=='__main__':main()
