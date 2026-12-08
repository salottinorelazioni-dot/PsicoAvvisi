'use strict';
const $=id=>document.getElementById(id); let data={notices:[],sources:[],last_scan:null},tab='list', registry={groups:[]};
let saved=new Set();try{saved=new Set(JSON.parse(localStorage.getItem('psicoavvisi-saved')||'[]'))}catch{}
const el=(tag,text,cls)=>{let n=document.createElement(tag);if(text!=null)n.textContent=text;if(cls)n.className=cls;return n};
function link(text,url){try{let u=new URL(url);if(!['http:','https:'].includes(u.protocol))return el('span','Link non valido');let a=el('a',text);a.href=u.href;a.target='_blank';a.rel='noopener noreferrer';return a}catch{return el('span','Link non disponibile')}}
const today=()=>new Intl.DateTimeFormat('sv-SE',{timeZone:'Europe/Rome',year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date());
const expired=r=>r.deadline&&r.deadline<today();
const recentUnknown=r=>{if(r.deadline)return !expired(r);let m=r.title.match(/^\s*(20\d{2})\s+\d{1,2}\s+[a-zà]+|^\s*\d{1,2}\s+[a-zà]+\s+(20\d{2})\b/i);if(m&&Number(m[1]||m[2])<Number(today().slice(0,4)))return false;return true};
const fmt=v=>v?new Date(v.length===10?v+'T12:00:00':v).toLocaleDateString('it-IT'):'—';
function render(){const root=$('results'), monitor=$('monitor');root.replaceChildren();monitor.replaceChildren();const schoolRoot=$('schools');schoolRoot.replaceChildren();$('filters').hidden=tab==='monitor'||tab==='schools';root.hidden=tab==='monitor'||tab==='schools';monitor.hidden=tab!=='monitor';schoolRoot.hidden=tab!=='schools';if(tab==='schools'){renderSchools(schoolRoot);return}if(tab==='monitor'){
 if(!data.sources.length)monitor.append(el('div','Nessuna scansione ancora eseguita. Il monitoraggio inizierà dopo l’attivazione del workflow.','empty'));
 for(const s of data.sources){let c=el('article',null,'source');c.append(el('h3',s.name),el('div',s.province||'','meta'),el('span',s.status==='ok'?'Senza errori rilevati':s.status==='partial'?'Parziale':s.status==='unavailable'?'Sito mancante':'Non consultata','chip'),el('p',s.pages+' pagine · '+s.details+' avvisi analizzati · '+s.matches+' corrispondenze','meta'),link('Fonte originale',s.url));for(const err of s.errors||[])c.append(el('p',err.error+' — '+err.url,'meta'));monitor.append(c)}return}
 const q=$('q').value.trim().toLowerCase(),province=$('province').value,sector=$('sector').value,status=$('status').value,pay=$('pay').value;
 let rows=data.notices.filter(r=>(pay!=='known'||(r.hourly_rates||[]).length>0)&&(tab!=='saved'||saved.has(r.id))&&(!q||(r.title+' '+r.entity+' '+r.sector+' '+(r.category||'')).toLowerCase().includes(q))&&(!province||r.province===province)&&(!sector||r.sector===sector)&&(status==='all'||(!expired(r)&&recentUnknown(r)&&(status!=='known'||r.deadline&&r.status==='scadenza rilevata'))));rows.sort((a,b)=>Number(expired(a)||false)-Number(expired(b)||false)||(a.deadline||'9999').localeCompare(b.deadline||'9999'));
 if(!rows.length)root.append(el('div',data.last_scan?'Nessun risultato con questi filtri. Consulta il monitoraggio per verificare la copertura.':'Nessun dato reale ancora acquisito. La prima scansione deve essere eseguita.','empty'));
 for(const r of rows){let c=el('article',null,'notice'),info=el('div',r.sector+' · '+r.province+' · '+r.entity,'meta');c.append(info,el('h3',r.title),el('span',r.category||'Pertinenza professionale','chip'),el('p',r.match_reason||'Verifica del profilo richiesto sul documento','meta'),el('p',expired(r)?'Scadenza rilevata trascorsa: '+fmt(r.deadline):r.deadline?'Scadenza rilevata: '+fmt(r.deadline)+' — verifica sul bando':'Scadenza da verificare'),el('div','Prima rilevazione: '+fmt(r.first_seen)+' · Ultima rilevazione: '+fmt(r.last_seen)+(r.status==='da ricontrollare'?' · Non confermato nell’ultima scansione':''),'meta'));c.append(renderPay(r));let a=el('div',null,'actions');a.append(link('Apri avviso originale',r.url));for(const [i,d] of (r.documents||[]).entries())if(d!==r.url)a.append(link('Documento '+(i+1),d));let b=el('button',saved.has(r.id)?'★ Salvato':'☆ Salva');b.setAttribute('aria-pressed',String(saved.has(r.id)));b.onclick=()=>{saved.has(r.id)?saved.delete(r.id):saved.add(r.id);try{localStorage.setItem('psicoavvisi-saved',JSON.stringify([...saved]))}catch{}render()};a.append(b);c.append(a);root.append(c)}
}
for(const b of document.querySelectorAll('nav button'))b.onclick=()=>{tab=b.dataset.tab;for(const x of document.querySelectorAll('nav button'))x.setAttribute('aria-pressed',String(x===b));render()};for(const id of ['q','province','sector','status','pay'])$(id).addEventListener('input',render);
fetch('data.json',{cache:'no-store'}).then(r=>{if(!r.ok)throw Error('HTTP '+r.status);return r.json()}).then(d=>{data=d;$('updated').textContent=d.last_scan?'Ultima scansione: '+new Date(d.last_scan).toLocaleString('it-IT',{timeZone:'Europe/Rome'})+' · '+d.requests+' richieste':'Prima scansione non ancora eseguita';$('total').textContent=d.notices.length;$('valid').textContent=d.notices.filter(r=>r.deadline&&!expired(r)&&r.status==='scadenza rilevata').length;$('sources').textContent=d.sources.filter(s=>s.status==='ok').length+' / '+d.sources.length;render()}).catch(()=>{$('updated').textContent='Errore di caricamento dei dati. Nessuna scansione confermata.';render()});
if('serviceWorker' in navigator)navigator.serviceWorker.register('./sw.js').catch(()=>{});

function renderSchools(root){
 const reg=data.school_registry||{};root.append(el('h2','Anagrafe scuole della Campania'));
 root.append(el('p',reg.fetched_at?'Fonte: MIM · '+(reg.datasets||[]).map(d=>d.kind+' '+d.year).join(' · ')+' · '+(reg.plessi||0)+' plessi censiti · '+(reg.groups||0)+' gruppi di pubblicazione':'Importazione anagrafe non ancora confermata.','meta'));
 if(reg.error||registry.error)root.append(el('p','Errore di aggiornamento dell’anagrafe: '+(reg.error||registry.error),'empty'));
 const diag=new Map(data.sources.map(s=>[s.id,s]));
 for(const p of ['Avellino','Benevento','Caserta','Napoli','Salerno']){
  const rows=(registry.groups||[]).filter(s=>s.province===p);
  const section=el('details',null,'source');const total=rows.reduce((n,s)=>n+s.schools.length,0);const ok=rows.filter(s=>diag.get(s.id)?.status==='ok').length;
  section.append(el('summary',p+' · '+total+' plessi · '+rows.length+' gruppi · '+ok+' senza errori rilevati'));
  section.addEventListener('toggle',()=>{if(!section.open||section.dataset.loaded)return;section.dataset.loaded='1';
   for(const s of rows){const item=el('div',null,'schoolitem');let d=diag.get(s.id);item.append(el('h3',s.name),el('p',d?({ok:'Senza errori rilevati',partial:'Parziale',error:'Non consultabile',unavailable:'Sito mancante'}[d.status]||d.status):'Non ancora scansionata','meta'));if(s.url)item.append(link('Sito istituzionale',s.url));
    for(const x of s.schools)item.append(el('div',x.name+' · '+x.code+' · '+x.grade+' · '+x.municipality+' · '+x.kind,'meta'));section.append(item)}
  });root.append(section)
 }
}
fetch('schools.json',{cache:'no-store'}).then(r=>{if(!r.ok)throw Error('HTTP '+r.status);return r.json()}).then(d=>{registry=d;if(tab==='schools')render()}).catch(()=>{registry={groups:[],error:'Archivio non ancora disponibile'};if(tab==='schools')render()});

function renderPay(r){
 const box=el('div',null,'paybox'),rates=r.hourly_rates||[];
 if(!rates.length){box.append(el('div',r.compensation_checked?'Compenso orario non rilevato':'Compenso orario da verificare','meta'));return box}
 const groups=new Map();
 for(const x of rates){const key=[x.amount,x.basis||'',x.kind||''].join('|');if(!groups.has(key))groups.set(key,{...x,sources:new Set()});groups.get(key).sources.add(x.source)}
 box.append(el('div',groups.size>1?'Tariffe orarie rilevate — verificare profilo e condizioni':'Compenso orario rilevato','meta'));
 for(const x of groups.values()){
  const line=el('div',null,'payline');line.append(el('strong',(x.kind==='massimo'?'Fino a ':'')+new Intl.NumberFormat('it-IT',{style:'currency',currency:'EUR'}).format(x.amount)+'/ora'),el('span',x.basis?' · '+x.basis:' · lordo/netto da verificare','meta'));
  for(const [i,url] of [...x.sources].entries())line.append(link('Fonte'+(x.sources.size>1?' '+(i+1):''),url));box.append(line)
 }
 box.append(el('div','Importi riportati nei documenti, non compensi netti stimati. Verificare che si riferiscano all’incarico di interesse.','meta'));return box
}
