"""Known development/public historical boards only, paired actual end-to-end scans."""
import argparse,json,subprocess,sys
from pathlib import Path
from collections import Counter
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scanner import Crawler,retain_notice
from dedup import deduplicate
from validity import set_status
from smart_discovery import failure_category
from datetime import datetime
from zoneinfo import ZoneInfo
HISTORICAL='https://nuvola.madisoft.it/bacheca-digitale/bacheca/NAIC8CN00X/7/0/773e2ec9-7111-44b9-9dcb-65d07cec8eae/show'

def worker():
    review=next(r for r in json.loads((ROOT/'supervised/reviews.json').read_text())['reviews']
                if r['id']=='review-041' and r['split']=='training_candidate')
    totals=Counter()
    per_board=[]
    today=datetime.now(ZoneInfo('Europe/Rome')).date().isoformat()
    for label,root in [('historical_public_board',HISTORICAL),('reviewed_development_board',review['url'])]:
        c=Crawler(36)
        counts=Counter()
        try:
            rows,diag=c.scan(dict(id='dev',name='Development school',province='NA',sector='Scuole',url=root))
            catalog=deduplicate(row for row in rows if retain_notice(row))
            # Verify actual hash and primary source, not a row title.
            verified=[row for row in catalog if row.get('primary_hashes') and row.get('primary_document_url')]
            counts.update(pages=diag['pages'],details=diag['details'],documents=diag['acquisition']['documents_read'],
                catalog=len(catalog),originals_with_hash=len(verified),
                deadline_from_document=sum(bool(row.get('deadline_document_read') and row.get('deadline')) for row in verified),
                past_deadline=sum(bool(row.get('deadline') and row['deadline']<today) for row in verified),
                confirmed_nuvola=diag['acquisition'].get('nuvola_original_confirmed',0))
            for k,v in diag['acquisition'].items():
                if k.startswith('acquisition_'):
                    counts[k]+=v
        except Exception as exc:
            counts[failure_category(exc)]+=1
        finally:
            counts['requests']=c.count
            c.session.close()
        totals.update(counts)
        per_board.append(dict(board=label,counts=counts))
    print(json.dumps(dict(totals=totals,per_board=per_board)))
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--baseline',type=Path)
    parser.add_argument('--worker',action='store_true')
    args=parser.parse_args()
    if args.worker:
        worker();return
    # Run same probe code against each checkout, keeping scanner imports local.
    script=Path(__file__).read_text()
    results=[]
    for checkout in (args.baseline.resolve(),ROOT):
        command=[sys.executable,'-c','import sys; sys.path.insert(0,"."); __file__="pib/nuvola_original_replay.py"; '+script,'--worker']
        result=subprocess.run(command,cwd=checkout,capture_output=True,text=True,check=True)
        results.append(json.loads(result.stdout.strip().splitlines()[-1]))
    print(json.dumps(dict(role='known_development_live_nuvola',before=results[0],after=results[1],
        limitation='Two bounded separate live scans of the same boards, not a frozen independent corpus. Historical example is not an open opportunity. Network responses can vary. No document text or decisions logged.'),indent=2))
if __name__=='__main__':main()
