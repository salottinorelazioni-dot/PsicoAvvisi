'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const a=require('../site/applications.js');
const o=require('../site/opportunities.js');
const url='https://example.test/avviso.pdf';
const fact=(value,evidence=value,source=url)=>({value,evidence,source});
const row={id:'case-1',title:'Avviso psicologo',entity:'Ente demo',url,status:'scadenza rilevata',validity_version:2,deadline:'2026-12-30',deadline_source:url,deadline_evidence:'Termine 30 dicembre',document_evidence:{degree:fact('Laurea in Psicologia'),register:fact('Iscrizione all’Albo degli psicologi'),experience:fact('Esperienza specifica'),external_access:fact('conditional','Esterni in subordine')}};
const storage=()=>{const map=new Map();return {getItem:k=>map.get(k)||null,setItem:(k,v)=>map.set(k,v),removeItem:k=>map.delete(k),map};};
test('credentials whitelist, no identifying fields or default qualification',()=>{
 const s=storage();assert.equal(a.readProfile(s).degree,'unknown');
 assert.equal(a.saveProfile(s,{degree:'yes',register:'no',insurance:'invalid',name:'PERSONAL',token:'SECRET'}),true);
 assert.equal(a.readProfile(s).degree,'yes');assert.equal(a.readProfile(s).insurance,'unknown');
 assert.ok(!JSON.stringify([...s.map]).includes('PERSONAL'));assert.ok(!JSON.stringify([...s.map]).includes('SECRET'));
});
test('only sourced evidence, no automatic eligibility, conditional access stays uncertain',()=>{
 const r={...row,document_evidence:{...row.document_evidence,vat_requirement:fact('Partita IVA','Partita IVA','javascript:alert(1)'),specialization:{value:'Psicoterapia',evidence:'',source:url}}};
 const items=a.evidence(r,r,{degree:'yes',register:'no'});
 assert.equal(items.find(x=>x.label==='Titolo di studio').state,'declared');
 assert.equal(items.find(x=>x.label==='Iscrizione all’Albo').state,'check');
 assert.equal(items.find(x=>x.label==='Accesso esterni').state,'check');
 assert.ok(!items.some(x=>x.label==='Partita IVA'||x.label==='Specializzazione'||x.state==='eligible'));
});
test('preferred and scored requirements are kept apart and missing clauses not invented',()=>{
 const r={...row,supervised_review:{source:url,mandatory_requirements:['Almeno uno tra A e B'],preferred_requirements:['Esperienza con minori'],scored_requirements:['Master 10 punti']}};
 const items=a.evidence(r,r,{degree:'yes'});
 assert.ok(items.some(x=>x.kind==='mandatory_requirements'&&x.state==='review'));
 assert.ok(items.some(x=>x.kind==='preferred_requirements'));
 assert.ok(items.some(x=>x.kind==='scored_requirements'));
 assert.deepEqual(a.evidence(r,{title:'Secondo profilo'},{}),[]);
});
test('multi-position requirements do not inherit unrelated parent evidence',()=>{
 const p={title:'Altro profilo',source:url,document_evidence:{experience:fact('Esperienza clinica')}};
 const r={...row,positions:[p]};
 const items=a.evidence(r,p,{degree:'yes',register:'yes'});
 assert.equal(items.length,1);assert.equal(items[0].label,'Esperienza');
});
test('extracted scored titles are sourced and scoped to the current position',()=>{
 const title=fact('scored','Specializzazione in psicoterapia: punti 2');
 const p={title:'Altro profilo',smart_validation:{scored_mentions:[title,{...title,source:'javascript:alert(1)'}]}};
 const q={title:'Profilo senza titoli'};
 const r={...row,positions:[p,q],smart_validation:{scored_mentions:[fact('scored','Voto laurea: punti 10')]}};
 const items=a.evidence(r,p,{psychotherapy:'yes'});
 assert.deepEqual(items.map(x=>[x.quote,x.state,x.kind]),[[title.evidence,'review','scored_requirements']]);
 assert.deepEqual(a.evidence(r,q,{}),[]);
});
test('revision checks persist and changes invalidate prior completion and submitted status',()=>{
 const s=storage();const next=a.edit({},row,row,0,{checked:['read','cv','fake'],stage:'submitted'});
 assert.ok(a.save(s,next));const state=a.read(s);
 assert.deepEqual(a.current(state,row,row,0).checked,['read','cv']);
 assert.equal(a.current(state,row,row,0).stage,'submitted');
 for(const patch of [{deadline:'2026-12-31'},{primary_hashes:['new']},{status:'revocato'},{replaced_by:{type:'proroga',url}},{documents:[url,url+'?new']},{portal_status:'closed'},{document_evidence:{degree:fact('Requisito diverso')}}]){
  const r={...row,...patch},e=a.current(state,r,r,0);
  assert.equal(e.changed,true,JSON.stringify(patch));assert.deepEqual(e.checked,[]);assert.equal(e.stage,'preparing');
 }
 assert.deepEqual(a.remove(state,'case-1:0'),{});
});
test('same titled positions remain distinct and reorder invalidates checks',()=>{
 const p={title:'Psicologo',source:url,document_evidence:{site:fact('Sede A')}};
 const q={...p,document_evidence:{site:fact('Sede B')}};
 const r={...row,positions:[p,q]};const s=a.edit({},r,p,0,{checked:['read']});
 assert.deepEqual(a.current(s,r,q,1).checked,[]);
 assert.equal(a.current(s,{...r,positions:[q,p]},q,0).changed,true);
});
test('storage failures do not claim persisted state; clear preserves unrelated keys',()=>{
 const s=storage();s.setItem('psicoavvisi-saved','["x"]');a.saveProfile(s,{degree:'yes'});a.save(s,a.edit({},row,row,0,{checked:['read']}));
 assert.equal(a.clear(s),true);assert.deepEqual(a.read(s),{});assert.equal(a.readProfile(s).degree,'unknown');assert.equal(s.getItem('psicoavvisi-saved'),'["x"]');
 const blocked={getItem(){throw Error()},setItem(){throw Error()},removeItem(){throw Error()}};
 assert.deepEqual(a.read(blocked),{});assert.equal(a.save(blocked,{}),false);assert.equal(a.clear(blocked),false);
});
test('application template and Telegram use public source only, no profile payload',()=>{
 const txt=a.template(row,row);assert.ok(txt.includes('[nome e cognome]'));assert.ok(txt.includes('Non costituisce una domanda valida'));assert.ok(!txt.includes('@'));
 const share=new URL(a.share(row,row));assert.equal(share.origin,'https://t.me');assert.deepEqual([...share.searchParams.keys()].sort(),['text','url']);assert.equal(share.searchParams.get('url'),url);
 assert.equal(a.share({...row,url:'javascript:alert(1)'},{title:'x'}),'');
});
test('optional calendar alarm never bypasses verified deadline guard',()=>{
 const today='2026-12-11',clock='12:00',now=new Date('2026-12-11T11:00:00Z');
 const regular=o.calendar(row,row,0,today,clock,now);assert.ok(!regular.includes('VALARM'));
 const alarm=o.calendar(row,row,0,today,clock,now,1);assert.ok(alarm.includes('BEGIN:VALARM\r\nACTION:DISPLAY\r\nTRIGGER:-P1D'));assert.ok(alarm.includes('END:VALARM\r\nEND:VEVENT'));
 assert.equal(o.calendar({...row,status:'revocato'},row,0,today,clock,now,1),'');
 assert.equal(o.calendar(row,{...row,deadline_conflicts:[{}]},0,today,clock,now,1),'');
 assert.equal(o.calendar(row,{...row,document_evidence:{external_access:fact('restricted')}},0,today,clock,now,1),'');
});

test('estimate includes extra time and return journeys',()=>{
 assert.deepEqual(a.estimate(1000,18,2,20,5,0.5,50),{travel:50,balance:900,rate:45});
 assert.equal(a.estimate(100,0),null);
 assert.equal(a.estimate(100,2,0,20),null);
});
test('project uses only the selected position',()=>{
 const row={entity:'IC',title:'Avviso',url:'https://example.org',notice_details:{totals:[{amount:999}]}};
 const p={title:'Esperto',document_evidence:{activity:{source:row.url,evidence:'Screening DSA'}}};
 const output=a.project(row,p,{});
 assert.match(output,/Screening DSA/);assert.doesNotMatch(output,/999/);
});
