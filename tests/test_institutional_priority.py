from datetime import date
from pathlib import Path
from unittest import TestCase
import json

from institutional_priority import rank, rank_lead
from institutional_catalog import catalog, review_leads

URL='https://www.inpa.gov.it/bandi-e-avvisi/dettaglio-bando-avviso/?concorso_id=42311d40cccd4addbaf0f91117302aeb'

class PriorityTests(TestCase):
    def test_explicit_and_generic_signals(self):
        self.assertEqual(rank('Concorso per funzionario psicologo'),0)
        self.assertEqual(rank_lead({'title':'Selezione pubblica','professions':'psicoterapeuta'}),0)
        self.assertEqual(rank('Selezione per 4 unità destinate al Centro Famiglia'),1)
        self.assertEqual(rank('Concorso per 4 unità di personale','Comune'),2)
        self.assertEqual(rank('Selezione pubblica','Azienda Speciale Sociale'),2)
        self.assertEqual(rank('Concorso per istruttore amministrativo','ASL'),4)
        self.assertEqual(rank('Selezione di diversi profili tra cui assistente sociale'),2)
        self.assertEqual(rank('Manifestazione di interesse per enti del terzo settore'),4)
        self.assertEqual(rank('Nomina commissione'),3)

    def test_leads_are_not_notices(self):
        lead={'url':URL,'title':'Selezione Centro Famiglia','priority':1,'portal_open':True,
              'deadline':'2026-12-27','last_checked':'2026-12-18'}
        data={'notices':[],'sources':[{'id':'inpa','sector':'Enti pubblici','status':'ok','pages':2,'inpa_unresolved':[lead]}]}
        result=catalog(data,date(2026,12,18))
        self.assertEqual(result['notices'],[])
        self.assertEqual(len(result['institutional_leads']),1)
        self.assertEqual(result['institutional_summary']['reached'],1)
        for override in ({'portal_open':False},{'priority':2},{'last_checked':'2026-12-16'},
                         {'deadline':'2026-12-17'},{'url':'https://example.com'},
                         {'url':'https://['}):
            data['sources'][0]['inpa_unresolved']=[{**lead,**override}]
            self.assertEqual(review_leads(data,date(2026,12,18)),[])
        data['sources'][0]['inpa_unresolved']=[lead]
        data['notices']=[{'url':URL}]
        self.assertEqual(review_leads(data,date(2026,12,18)),[])

    def test_social_sources_identifiers_geography_and_registry(self):
        sources=json.loads(Path('sources.json').read_text())
        self.assertEqual(len(sources),len({s['id'] for s in sources}))
        social=[s for s in sources if s.get('social_source')]
        self.assertGreaterEqual(len(social),14)
        self.assertTrue(all(s['province'] in ('Napoli','Avellino','Benevento','Caserta','Salerno') and s.get('read_generic_notices') for s in social))
