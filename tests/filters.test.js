'use strict';

const assert = require('node:assert/strict');
const {test} = require('node:test');
const filters = require('../site/filters.js');

test('search includes subjects, activities and degree classes in evidence',()=>{
 const row={title:'Avviso di selezione',document_evidence:{
  degree:{value:'Classe LM-51'},activity:{value:'Sportello d’ascolto'}
 }};
 assert.equal(filters.matches(row,'sportello ascolto lm51','all','all'),true);
 assert.equal(filters.matches(row,'supervisione aba','all','all'),false);
});

test('each compensation unit is filterable and unknown amounts stay unknown',()=>{
 const row={notice_details:{annual:[{amount:25000}],totals:[{amount:1000}]}};
 for(const unit of ['known','annual','total'])assert.equal(filters.matches(row,'',unit,'all'),true);
 assert.equal(filters.matches(row,'','hourly','all'),false);
 assert.equal(filters.matches({},'','known','all'),false);
});

test('access filter requires documentary evidence and distinguishes conditional access',()=>{
 const make=value=>({document_evidence:{external_access:{value,evidence:'clausola',source:'https://example.test'}}});
 assert.equal(filters.matches(make('allowed'),'','all','allowed'),true);
 assert.equal(filters.matches(make('conditional'),'','all','allowed'),false);
 assert.equal(filters.matches(make('conditional'),'','all','conditional'),true);
 assert.equal(filters.matches(make('conflict'),'','all','unknown'),true);
 assert.equal(filters.matches({document_evidence:{eligibility:{value:'esterni'}}},'','all','allowed'),false);
});

test('professional filters and the pay threshold apply to the same position',()=>{
 const doc=(value)=>({value,evidence:'clausola',source:'https://example.test/atto'});
 const row={title:'Avviso per psicologo ed educatore',positions:[
  {title:'Psicologo',document_evidence:{external_access:doc('allowed'),degree:doc('LM-51')},hourly_rates:[{amount:35}]},
  {title:'Educatore',document_evidence:{external_access:doc('restricted')},hourly_rates:[{amount:60}]},
 ]};
 assert.equal(filters.matches(row,'psicologo','hourly','allowed',{minimum:45}),false);
 assert.equal(filters.matches(row,'psicologia','hourly','allowed',{minimum:30,education:'psychology'}),true);
 assert.equal(filters.matches(row,'educatore','hourly','allowed'),false);
 assert.equal(filters.matches(row,'psicologo','hourly','allowed',{acceptPosition:p=>p.title==='Educatore'}),false);
 assert.equal(filters.matches({hourly_rates:[{amount:80,kind:'massimo'}]},'','hourly','all',{minimum:35}),false);
});

test('explicit qualifications keep related degrees and junior roles distinct from unknowns',()=>{
 const doc=value=>({value,evidence:'requisito',source:'https://example.test/bando'});
 const row={document_evidence:{degree:doc('LM-51'),degree_scope:doc('related'),experience_status:doc('not-required')}};
 assert.equal(filters.matches(row,'','all','all',{education:'related',experience:'junior'}),true);
 assert.equal(filters.matches(row,'','all','all',{education:'exclusive'}),false);
 assert.equal(filters.matches({},'','all','all',{experience:'junior'}),false);
});

test('Italian synonyms match documented terms and title matches rank first',()=>{
 const title={title:'Supervisione in Analisi Applicata del Comportamento'};
 const evidence={title:'Avviso aperto',document_evidence:{activity:{value:'Supervisione ABA'}}};
 assert.ok(filters.score(title,'supervisione ABA')>filters.score(evidence,'supervisione ABA'));
 assert.equal(filters.matches({title:'Attività di counselling'},'counseling','all','all'),true);
 assert.equal(filters.matches({title:'Bando per psicoterapeuti'},'psicoterapia','all','all'),true);
 assert.equal(filters.matches({title:'Piscina'},'psicologia','all','all'),false);
});

test('a local profile restores filters and tolerates unavailable storage',()=>{
 const entries={};
 const storage={getItem:k=>entries[k],setItem:(k,v)=>{entries[k]=v}};
 const saved={q:'psicoterapeuta',province:'Napoli',access:'allowed','min-pay':'50',pay:'hourly'};
 assert.equal(filters.saveProfile(storage,{...saved,unused:'ignored'}),true);
 assert.deepEqual(filters.readProfile(storage),saved);
 assert.equal(filters.readProfile(null),null);
 assert.equal(filters.saveProfile(null,saved),false);
});

test('matching evidence stays with the same position and requires official excerpts',()=>{
 const source='https://www.ente.it/bando.pdf';
 const degree={value:'LM-51',evidence:'Laurea magistrale LM-51',source};
 const row={title:'Bando',positions:[
  {title:'Psicologo',document_evidence:{degree,external_access:{value:'conditional',evidence:'Esterni in subordine',source}}},
  {title:'Contabile',document_evidence:{external_access:{value:'allowed',evidence:'Avviso aperto',source}}},
  {title:'Educatore',document_evidence:{degree:{value:'LM-51'}}}
 ]};
 const matches=filters.matchingEvidence(row,'','all','all',{education:'psychology'});
 assert.deepEqual(matches,[{title:'Psicologo',facts:[
  {name:'external_access',value:'conditional',evidence:'Esterni in subordine',source},{name:'degree',...degree}
 ]}]);
 assert.deepEqual(filters.matchingEvidence(row,'','all','allowed',{education:'psychology'}),[]);
});

test('territory filter includes Lazio schools only and preserves Campania sectors',()=>{
 const school={province:'Roma',sector:'Scuole'},health={province:'Roma',sector:'Sanità'},naples={province:'Napoli',sector:'Sanità'};
 assert.equal(filters.territoryMatches(school,'region:lazio'),true);
 assert.equal(filters.territoryMatches(school,'Roma'),true);
 assert.equal(filters.territoryMatches(health,''),false);
 assert.equal(filters.territoryMatches(health,'region:lazio'),false);
 assert.equal(filters.territoryMatches(naples,'region:campania'),true);
 assert.equal(filters.territoryMatches(naples,'region:lazio'),false);
});

test('generic title with psychology degree is discoverable without implying psychotherapy',()=>{
 const row={title:'Selezione esperti',sector:'Scuole',document_evidence:{degree:{value:'Classe LM-51',evidence:'Laurea LM-51',source:'https://example.test/atto'}}};
 assert.equal(filters.matches(row,'psicologo scolastico'),true);
 assert.equal(filters.matches(row,'psicoterapia'),false);
 assert.equal(filters.matches({title:'Supporto scolastico per Disturbi Specifici dell’apprendimento'},'scuola DSA'),true);
 assert.ok(filters.score({title:'Psicologo'},'psicologo')>filters.score(row,'psicologo'));
});
