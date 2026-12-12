import unittest
from page_evidence import scoped_requirements
from pib.phase12_adapter import adapt


class Scoped(unittest.TestCase):
    clause=("A) FUNZIONARIO PSICOLOGO È richiesto il possesso di uno dei seguenti titoli di studio: "
            "a. Diploma di Laurea in Psicologia previgente; b. Laurea magistrale classe LM-51. "
            "e. È inoltre richiesta l'iscrizione all'Albo professionale degli Psicologi, sezione A. "
            "B) EDUCATORE Laurea in Pedagogia.")

    def project(self,items):
        return adapt(dict(id='demo',native_row={'scoped_requirements':items}))['fields']['requirements']

    def test_group_not_conjunction(self):
        items=scoped_requirements('doc','Intro\f'+self.clause)
        self.assertEqual(len(items),2)
        self.assertEqual(items[0]['page'],2)
        self.assertEqual(len(self.project(items+items)),2)
        self.assertNotIn('EDUCATORE',str(items))
        self.assertIn('uno dei',items[0]['requirement'])
        self.assertIn('sezione A',items[1]['requirement'])

    def test_no_inference(self):
        self.assertFalse(scoped_requirements('doc',self.clause.replace('PSICOLOGO','EDUCATORE')))
        self.assertFalse(scoped_requirements('doc',self.clause.replace('È richiesto','È preferito')))
        items=scoped_requirements('doc',self.clause)
        self.assertFalse(self.project([dict(items[0],page=0),dict(items[1],profile='Medico')]))


class SinglePosition(unittest.TestCase):
    role="Art. 1 Indizione È indetto il concorso pubblico, per esami, per n. 1 unità di personale nell’Area dei Funzionari con competenze nel counseling per le esigenze"
    clause=("Requisiti specifici per l’ammissione Ai fini della selezione è richiesto, a pena di esclusione, "
            "il possesso dei seguenti requisiti specifici: 1) Titoli di studio: "
            "• Diploma di Laurea in Psicologia previgente; • ovvero Laurea magistrale classe LM-51.")

    def project(self,items,**kwargs):
        return adapt(dict(id='demo',native_row=dict(scoped_requirements=items,**kwargs)))['fields']['requirements']

    def test_single_position_cross_page_group(self):
        items=scoped_requirements('doc',self.role+'\f'+self.clause)
        self.assertEqual(len(items),1)
        self.assertEqual((items[0]['profile_page'],items[0]['page']),(1,2))
        self.assertEqual(len(self.project(items)),1)
        self.assertIn('ovvero',self.project(items)[0]['requirement'])
        self.assertFalse(self.project([dict(items[0],profile='Medico')]))
        self.assertFalse(self.project([dict(items[0],profile_page=0)]))
        self.assertFalse(self.project([dict(items[0],evidence=items[0]['requirement'])]))

    def test_abstain_ambiguous_or_preferred(self):
        for role,clause in [(self.role.replace('n. 1','n. 2'),self.clause),
                            (self.role+' '+self.role,self.clause),
                            (self.role,self.clause.replace('richiesto','preferito'))]:
            self.assertFalse(scoped_requirements('doc',role+'\f'+clause))


class SchoolMandatory(unittest.TestCase):
    role="OGGETTO: AVVISO PUBBLICO PER L’INDIVIDUAZIONE DI UN PROFESSIONISTA PSICOLOGO PER IL SERVIZIO DI PSICOLOGIA SCOLASTICA."
    section=("Art. 4 - Requisiti di ammissibilità delle candidature "
             "Possono partecipare alla selezione di cui al presente Avviso, esclusivamente coloro che siano in possesso dei seguenti requisiti:")
    clauses=("- Diploma di laurea in psicologia; - Essere iscritti da almeno due anni all’albo professionale degli Psicologi; "
             "- Essere in regola con il versamento delle quote annuali di iscrizione all’Ordine degli Psicologi e non risultare sospesi a seguito di provvedimenti deontologici e/o amministrativi; "
             "- Essere titolari di Partita IVA.")
    end=" Art. 5 - Tempi e modalità per la presentazione delle candidature"
    def project(self,items,**kwargs):
        return adapt(dict(id='demo',native_row=dict(scoped_requirements=items,**kwargs)))['fields']['requirements']

    def test_requirements_after_page_break(self):
        layout=self.role+'\f'+self.section+'\f'+self.clauses+self.end
        items=scoped_requirements('doc',layout)
        self.assertEqual(len(items),4)
        self.assertTrue(all(i['page']==3 and i['section_page']==2 and i['profile_page']==1 for i in items))
        self.assertEqual(len(self.project(items)),4)
        self.assertFalse(self.project([dict(items[0],section_evidence='Titoli preferenziali')]))
        self.assertFalse(self.project([dict(items[0],profile='tutor')]))
        self.assertFalse(self.project(items,positions=[{'title':'tutor'}]))

    def test_preferred_and_ambiguous_do_not_promote(self):
        for role,section,end in [(self.role,self.section.replace('esclusivamente','preferibilmente'),self.end),
                                 (self.role.replace('PSICOLOGO','EDUCATORE'),self.section,self.end),
                                 (self.role,self.section,'')]:
            self.assertFalse(scoped_requirements('doc',role+'\f'+section+'\f'+self.clauses+end))


class RelativeProjection(unittest.TestCase):
    def test_rule_without_absolute_date(self):
        from page_evidence import enrich
        row={}
        rule='disattivata alle ore 23.59 del 30° giorno successivo alla data di pubblicazione del presente bando su InPA. Qualora detto giorno sia festivo, il termine è prorogato al primo giorno successivo non festivo.'
        enrich(row,'doc','Intro\f'+rule)
        result=adapt(dict(id='demo',native_row=row))
        self.assertEqual(len(result['fields']['deadline']),1)
        value=result['fields']['deadline'][0]
        self.assertIsNone(value['date'])
        self.assertEqual(value['time'],'23:59')
        self.assertIn('giorno successivo non festivo',value['relative_rule'])
        row['page_evidence'][0]['days']=15
        self.assertFalse(adapt(dict(id='demo',native_row=row))['fields']['deadline'])
