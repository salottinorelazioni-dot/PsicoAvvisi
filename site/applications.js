'use strict';
/* Local application assistant. No networking, eligibility decision or personal identifiers. */
const noticeApplications=(()=>{
 const key='psicoavvisi-applications-v1',profileKey='psicoavvisi-credentials-v1';
 const fields=['degree','register','psychotherapy','vat','insurance','employee'];
 const choices=new Set(['unknown','yes','no']);
 const cleanProfile=p=>Object.fromEntries(fields.map(k=>[k,choices.has(p?.[k])?p[k]:'unknown']));
 const checklist=[
  ['read','Leggere integralmente avviso e allegati'],['requirements','Verificare requisiti, alternative e incompatibilità'],
  ['form','Controllare modello di domanda e modalità di invio'],['cv','Verificare se occorrono CV e titoli'],
  ['attachments','Preparare gli allegati effettivamente richiesti'],['signature','Controllare firma, formato e ricevuta di invio']
 ];
 const validUrl=v=>{try{const u=new URL(v);return ['https:','http:'].includes(u.protocol)&&!u.username&&!u.password?u.href:''}catch{return ''}};
 const fact=(p,k)=>{const f=p.document_evidence?.[k];return f&&validUrl(f.source)&&typeof f.evidence==='string'&&f.evidence.trim()?f:null};
 const norm=s=>String(s??'').normalize('NFD').replace(/\p{M}/gu,'').toLowerCase().replace(/[’']/g,' ');
 const reviewKeys={mandatory_requirements:'Obbligatorio da verifica supervisionata',preferred_requirements:'Preferenziale',scored_requirements:'Valutabile a punteggio'};
 const labels={degree:'Titolo di studio',register:'Iscrizione all’Albo',specialization:'Specializzazione',registration_seniority:'Anzianità di iscrizione',vat_requirement:'Partita IVA',experience:'Esperienza',preferred_experience:'Esperienza preferenziale',external_access:'Accesso esterni',degree_scope:'Alternative al titolo',eligibility:'Ammissibilità indicativa'};
 const accessLabels={allowed:'Aperto agli esterni',conditional:'Esterni ammessi a condizione',restricted:'Riservato al personale interno',conflict:'Clausole discordanti'};
 function evidence(row,p,profile){
  const values=cleanProfile(profile), result=[];
  // Evidence in a multi-position notice must belong to that position.
  // Never infer that a term is mandatory from a mere extracted mention.
  for(const [k,label] of Object.entries(labels)){
   const f=fact(p,k);if(!f)continue;
   let field=null;
   const text=norm(f.value+' '+f.evidence);
   if(k==='degree'&&/psicolog|lm\s*[- ]?51/.test(text))field='degree';
   if(k==='register'&&/psicolog/.test(text))field='register';
   if(k==='specialization'&&/psicoterap/.test(text))field='psychotherapy';
   if(k==='vat_requirement'&&/partita\s+iva/.test(text))field='vat';
   let state='review';
   // User declaration matches a term, not the full legal requirement.
   if(field&&values[field]!=='unknown')state=values[field]==='yes'?'declared':'check';
   if(k==='external_access'&&(f.value==='conditional'||f.value==='restricted'||f.value==='conflict'))state='check';
   result.push({label,quote:f.evidence,source:validUrl(f.source),state,
     kind:k==='preferred_experience'?'preferential':'documented',
     description:k==='external_access'?accessLabels[f.value]||'Da verificare':null,
     other:f.other_evidence&&validUrl(f.other_source)?{quote:f.other_evidence,source:validUrl(f.other_source)}:null});
  }
  if(p===row&&validUrl(row.supervised_review?.source)){
   for(const [k,label] of Object.entries(reviewKeys)){
    for(const quote of row.supervised_review[k]||[]){
     if(typeof quote!=='string'||!quote.trim())continue;
     // Only show a declaration as contextual information, never as proof of meeting a clause.
     const text=norm(quote);
     const field=/polizza|assicurazione professionale/.test(text)?'insurance':/dipendente (?:pubblic|di altra|di una)/.test(text)?'employee':null;
     result.push({label,quote,source:validUrl(row.supervised_review.source),state:field&&values[field]!=='unknown'?'check':'review',kind:k});
    }
   }
  }
  for(const item of p.smart_validation?.access_list_logic||[]){
   if(validUrl(item.source)&&Number.isInteger(item.value?.minimum))
    result.push({label:'Requisiti alternativi',quote:'Almeno '+item.value.minimum+' elementi dell’elenco: controllare tutte le clausole originali.',source:validUrl(item.source),state:'review',kind:'documented'});
  }
  for(const item of p.smart_validation?.scored_mentions||[]){
   const source=validUrl(item?.source);
   if(item?.value==='scored'&&source&&typeof item.evidence==='string'&&item.evidence.trim())
    result.push({label:'Titolo a punteggio da verificare',quote:item.evidence,source,state:'review',kind:'scored_requirements'});
  }
  return result;
 }
 const safeId=v=>typeof v==='string'&&/^[a-zA-Z0-9_-]{1,100}$/.test(v);
 function revision(row,p,index){
  // Exact snapshot of relevant facts; no hash collisions or index-only identity.
  // Any changed or reordered position, source, deadline or evidence invalidates checks.
  return JSON.stringify([index,row.title,row.status,row.portal_status||null,row.replaced_by||null,row.amendment_history||[],row.primary_document_url||row.url,row.documents||[],row.primary_hashes||[],
   row.smart_validation||null,row.supervised_review||null,row.positions?.map(x=>[x.title,x.source,x.document_evidence,x.deadline,x.deadline_evidence])||null,
   p.title,p.source||p.url,p.deadline,p.deadline_source,p.deadline_evidence,p.deadline_conflicts,p.document_evidence,p.notice_details,p.smart_validation||null]);
 }
 const identity=(row,index)=>safeId(row.id)&&Number.isInteger(index)&&index>=0&&index<500?row.id+':'+index:null;
 const cleanEntry=e=>e&&typeof e.revision==='string'&&e.revision.length<=120000?{
   revision:e.revision,checked:checklist.map(([k])=>k).filter(k=>Array.isArray(e.checked)&&e.checked.includes(k)),
   stage:['preparing','submitted'].includes(e.stage)?e.stage:'preparing'}:null;
 function read(storage){
  try{const raw=JSON.parse(storage.getItem(key)||'{}');
   if(!raw||typeof raw!=='object'||Array.isArray(raw))return {};
   return Object.fromEntries(Object.entries(raw).slice(0,200).filter(([k,v])=>/^[\w-]{1,100}:\d{1,3}$/.test(k)&&cleanEntry(v)).map(([k,v])=>[k,cleanEntry(v)]));
  }catch{return {}}
 }
 function readProfile(storage){try{return cleanProfile(JSON.parse(storage.getItem(profileKey)||'{}'))}catch{return cleanProfile({})}}
 function saveProfile(storage,p){try{storage.setItem(profileKey,JSON.stringify(cleanProfile(p)));return true}catch{return false}}
 function save(storage,state){try{storage.setItem(key,JSON.stringify(state));return true}catch{return false}}
 function current(state,row,p,index){
  const id=identity(row,index),rev=revision(row,p,index);
  const old=id&&state[id];
  return {id,revision:rev,checked:old?.revision===rev?old.checked:[],stage:old?.revision===rev?old.stage:'preparing',changed:!!old&&old.revision!==rev,tracked:!!old};
 }
 function edit(state,row,p,index,patch){
  const entry=current(state,row,p,index);if(!entry.id||entry.revision.length>120000)return null;
  const next=cleanEntry({...entry,...patch,revision:entry.revision});
  if(!next)return null;
  const updated={...state,[entry.id]:next};
  return Object.keys(updated).length<=200?updated:null;
 }
 function remove(state,id){const copy={...state};delete copy[id];return copy}
 function clear(storage){try{storage.removeItem(key);storage.removeItem(profileKey);return true}catch{return false}}
 function estimate(total,hours,extra=0,km=0,trips=0,cost=0,expenses=0){
  if(![total,hours,extra,km,trips,cost,expenses].every(n=>Number.isFinite(n)&&n>=0)||!hours||!total||!Number.isInteger(trips)||(km&&(!trips||!cost)))return null;
  const travel=km*trips*cost;
  const balance=total-travel-expenses;
  return {travel,balance,rate:balance/(hours+extra)};
 }
 function brief(row,p,profile){
  const clauses=evidence(row,p,profile);
  const lines=[p.title||row.title,row.entity].filter(Boolean);
  for(const [key,label] of Object.entries({activity:'Attività',site:'Sede',external_access:'Accesso esterni'})){
   const f=fact(p,key);
   if(f)lines.push(label+' — '+f.evidence);
  }
  const d=p.notice_details||{};
  for(const [items,field,unit] of [[p.hourly_rates,'amount','€/ora'],[d.totals,'amount','€/incarico'],[d.durations,'hours','ore']]){
   for(const v of items||[])if(Number.isFinite(v[field]))lines.push((['massimo','maximum','max'].includes(v.kind)?'Fino a ':'')+v[field].toLocaleString('it-IT')+' '+unit+(v.basis?' · '+v.basis:''));
  }
  if(d.compensation_conflicts?.length)lines.push('Importi discordanti da controllare nel documento.');
  const checks=clauses.filter(c=>c.state==='check').map(c=>c.label);
  if(checks.length)lines.push('Da confrontare con il tuo profilo — '+checks.join(', '));
  return lines;
 }
 function project(row,p,profile){
  const clauses=evidence(row,p,profile);
  const lines=['TRACCIA DI LAVORO',...brief(row,p,profile),'','Requisiti e criteri da controllare'];
  for(const c of clauses){
   lines.push(c.label+' — '+c.quote,c.source);
   if(c.other)lines.push(c.other.quote,c.other.source);
   lines.push('[Indica prova, allegato e punti previsti dalla griglia, se applicabili]');
  }
  return lines.concat(['Verifica la griglia completa e i massimali nel bando ufficiale.',validUrl(p.source||row.primary_document_url||row.url)||'Fonte da verificare','',
   'Proposta progettuale da completare se richiesta',
   '1. Bisogni e destinatari [classi, numero di partecipanti, contesto]',
   '2. Obiettivi [risultato osservabile per ciascun bisogno]',
   '3. Attività [metodo, incontri, durata e materiali]',
   '4. Organizzazione [sedi, calendario, raccordo con i referenti]',
   '5. Valutazione [indicatori iniziali e finali, restituzione]',
   '6. Quadro economico [ore, tariffa, costi e tetto di spesa]',
   'Prima di inviare, verifica modello, limiti di pagine e modalità di consegna.']).join('\\n');
 }
 function template(row,p){
  // No invented submission address, declaration or required attachment.
  return ['Oggetto: Richiesta di partecipazione – '+p.title,'Ente: '+row.entity,'',
   'Bozza personale da adattare al modello ufficiale. Non costituisce una domanda valida da inviare automaticamente.',
   'Io sottoscritto/a [nome e cognome], intendo presentare domanda per il profilo indicato.',
   '[Inserire esclusivamente le dichiarazioni e i dati previsti dal modello ufficiale.]',
   '[Verificare requisiti, documenti, firma, canale e termine di presentazione.]','',
   'Riferimento ufficiale: '+(validUrl(p.source||row.primary_document_url||row.url)||'da verificare'),
   'Data e firma: [da completare]'].join('\n');
 }
 function share(row,p){
  const url=validUrl(p.source||row.primary_document_url||row.url);
  if(!url)return '';
  const target=new URL('https://t.me/share/url');target.searchParams.set('url',url);
  target.searchParams.set('text',String(p.title||row.title).slice(0,300));return target.href;
 }
 return {estimate,brief,project,fields,checklist,cleanProfile,evidence,read,readProfile,saveProfile,save,current,edit,remove,clear,template,share};
})();
if(typeof module!=='undefined')module.exports=noticeApplications;
