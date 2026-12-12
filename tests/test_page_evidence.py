import unittest
from page_evidence import enrich
from notice_details import extract_details


class Evidence(unittest.TestCase):
    def test_relative_date_requires_anchor(self):
        for days in (15,30):
            row={}
            enrich(row,'doc',f'Cover\fDisattivata alle ore 23.59 del {days}° giorno successivo alla data di pubblicazione del presente bando su InPA.')
            self.assertNotIn('deadline',row)
            fact=row['page_evidence'][0]
            self.assertEqual((fact['days'],fact['page'],fact['time']),(days,2,'23:59'))
            self.assertTrue(fact['review_required'])

    def test_or_scope(self):
        row={}
        enrich(row,'doc','Titoli di studio: a. Diploma di Laurea in Psicologia previgente; b. Laurea magistrale classe LM-51. C. Iscrizione obbligatoria.')
        self.assertEqual(row['page_evidence'][0]['options'][-1],'Laurea magistrale classe LM-51')

    def test_ambiguous_quote(self):
        q='Termine ultimo di presentazione'
        row=dict(deadline_source='doc',deadline_evidence=q,deadline='2026-12-27')
        enrich(row,'doc',q+'\f'+q)
        self.assertNotIn('page_evidence',row)

    def test_ceiling(self):
        text='Compenso complessivo massimo pari a € 1.500,00'
        details=extract_details([('pdf',text)])
        enrich({'notice_details':details},'pdf','Prima\f'+text)
        self.assertEqual(details['totals'],[dict(amount=1500,source='pdf',maximum=True,page=2,evidence=text)])
        self.assertFalse(extract_details([('pdf',text+' /ora')])['totals'])
