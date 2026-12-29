'use strict';
const $=id=>document.getElementById(id); let data={notices:[],sources:[],last_scan:null},tab='home', registry={groups:[]}, coverage=null, diagnosticsPromise=null, registryPromise=null;
let saved=new Set();try{saved=new Set(JSON.parse(localStorage.getItem('psicoavvisi-saved')||'[]'))}catch{}
let feedback=noticeFeedback.read({getItem:key=>localStorage.getItem(key)});
let applications=noticeApplications.read(browserStorage());
let credentials=noticeApplications.readProfile(browserStorage());
const isSaved=r=>saved.has(r.id)||(r.alias_ids||[]).some(id=>saved.has(id));
function toggleSaved(r){if(isSaved(r)){saved.delete(r.id);for(const id of r.alias_ids||[])saved.delete(id)}else saved.add(r.id);try{localStorage.setItem('psicoavvisi-saved',JSON.stringify([...saved]))}catch{}}
const el=(tag,text,cls)=>{let n=document.createElement(tag);if(text!=null)n.textContent=text;if(cls)n.className=cls;return n};
function link(text,url){try{let u=new URL(url);if(!['http:','https:'].includes(u.protocol))return el('span','Link non valido');let a=el('a',text);a.href=u.href;a.target='_blank';a.rel='noopener noreferrer';return a}catch{return el('span','Link non disponibile')}}
const italianDate=new Intl.DateTimeFormat('sv-SE',{timeZone:'Europe/Rome',year:'numeric',month:'2-digit',day:'2-digit'});
const italianClock=new Intl.DateTimeFormat('it-IT',{timeZone:'Europe/Rome',hour:'2-digit',minute:'2-digit',hourCycle:'h23'});
const today=()=>italianDate.format();
const italyTime=()=>italianClock.format();
const closedStatuses={scaduto:'Scaduto',revocato:'Revocato',chiuso:'Chiuso',sospeso:'Sospeso',annullato:'Annullato','riservato agli interni':'Riservato agli interni','storico da verificare':'Storico da verificare'};
const expired=r=>Object.hasOwn(closedStatuses,r.status)||noticeOpportunities.isExpiredNotice(r,today(),italyTime());
const verified=r=>r.validity_version===2&&r.status==='scadenza rilevata'&&(r.positions?.length?r.positions.some(p=>p.deadline&&p.source&&p.deadline_evidence&&!expired(p)):!!r.deadline&&!!r.deadline_source&&!!r.deadline_evidence&&!expired(r));
const fmt=v=>v?new Date(v.length===10?v+'T12:00:00':v).toLocaleDateString('it-IT'):'—';
const openStatuses=new Set(['open','recent','imminent']);
const civilDays=(from,to)=>(Date.parse(to)-Date.parse(from))/86400000;
function daysUntil(row){
 const day=today(), clock=italyTime();
 return Math.min(Infinity,...(row.positions||[row]).map(p=>{
  const term=noticeOpportunities.verifiedDeadline(row,p,day,clock);
  const pending=noticeOpportunities.pendingDeadline(row,p,day);
  return term?civilDays(day,term.date):pending?civilDays(day,pending.earliest):Infinity;
 }));
}
function newlySeen(row){
 const seen=Date.parse(row.first_seen);
 const age=(Date.now()-seen)/86400000;
 return age>=0&&age<=7;
}
function render(){
 const root=$('results'), monitor=$('monitor-content'), schoolRoot=$('schools');
 const browsing=tab==='home';
 document.body.dataset.tab=tab;
 $('filters').hidden=!browsing;
 $('directory').hidden=!browsing&&tab!=='saved';
 $('sort-field').hidden=!browsing;
 $('saved-updates').hidden=tab!=='saved';
 $('my-applications').hidden=tab!=='saved';
 $('notifications').hidden=tab!=='notifications';
 $('monitor').hidden=tab!=='monitor';
 $('profile').hidden=tab!=='profile';
 schoolRoot.hidden=tab!=='schools';
 if(tab==='profile')return;
 if(tab==='notifications'){
  renderApplicationDashboard($('application-reminders'),true);
  renderUpdates($('notification-saved'),true);
  renderUpdates($('profile-updates'));
  return;
 }
 if(tab==='schools'){schoolRoot.replaceChildren();if(data.source_summary&&!data.sources.length){schoolRoot.append(el('p','Caricamento delle fonti…','meta'));loadDiagnostics();return;}loadSchools();renderSchools(schoolRoot);return;}
 if(tab==='monitor'){
  monitor.replaceChildren();
  if(data.source_summary&&!data.sources.length){monitor.append(el('p','Caricamento della diagnostica…','meta'));loadDiagnostics();return;}
  renderSchoolCoverage(monitor,false);
 const institutional=data.institutional_summary;
 if(institutional?.total){
  const summary=el('section',null,'profile-panel');
  summary.append(el('h3','Fonti istituzionali'),
   el('p',`${institutional.reached} / ${institutional.total} raggiunte · ${institutional.without_errors} senza errori rilevati`,'meta'),
   el('p',`Ambiti sociali: ${institutional.social_reached} / ${institutional.social_total} raggiunti · ${institutional.social_without_errors} senza errori rilevati`,'meta'));
  monitor.append(summary);
 }
 if(data.semantic?.documents>0)monitor.append(el('p','Analisi semantica sperimentale · '+data.semantic.documents+' documenti esaminati · '+data.semantic.to_review+' segnali da valutare.','meta'));
 if(data.semantic?.generic_reads)monitor.append(el('p',`Titoli generici analizzati: ${data.semantic.generic_reads} · Avvisi riconosciuti dalle regole: ${data.semantic.generic_matches}.`,'meta'));
 if(data.semantic?.error)monitor.append(el('p','Analisi semantica: '+data.semantic.error,'meta'));
 if(!data.sources.length)monitor.append(el('div','Nessuna scansione ancora eseguita. Il monitoraggio inizierà dopo l’attivazione del workflow.','empty'));
 const reports=el('div',null,'reports');
 reports.append(link('Validazione storica',new URL('benchmark.json',window.location.href).href),
  link('Confronto recente con Rivelio',new URL('confronto-campania.json',window.location.href).href),
  link('Confronto dei modelli IA',new URL('confronto-modelli.json',window.location.href).href),
  link('Classificatore supervisionato (sperimentale)',new URL('classificatore-supervisionato.json',window.location.href).href));
 monitor.append(reports);
 const pilots=data.sources.filter(s=>s.pilot);
 if(pilots.length){
  const reached=pilots.filter(s=>s.pages>0).length;
  const complete=pilots.filter(s=>s.status==='ok').length;
  monitor.append(el('p',`Fonti pilota: ${reached} su ${pilots.length} raggiunte, ${complete} senza errori rilevati.`,'meta'));
 }
 for(const s of data.sources){
  const c=el('article',null,'source');
  c.append(el('h3',s.name),el('div',s.province||'','meta'),el('span',s.status==='ok'?'Senza errori rilevati':s.status==='partial'?'Parziale':s.status==='unavailable'?'Sito mancante':'Non consultata','chip'));
  const a=s.acquisition;
  c.append(el('p',a?`${s.pages} pagine · ${a.links} link rilevati · ${a.details_read||0} schede lette · ${a.documents_read} documenti letti · ${s.matches} corrispondenze`:`${s.pages} pagine · ${s.details} avvisi analizzati · ${s.matches} corrispondenze`,'meta'));
  if(a){
   const steps=[['reverified_pdf','PDF verificati tramite impronta'],['active_rechecked','schede inPA attive ricontrollate'],['inpa_feed_regional_leads','segnalazioni regionali'],['inpa_feed_relevant_priority','schede prioritarie pertinenti o multiprofilo'],['inpa_document_low_priority','documenti non prioritari tentati'],['inpa_principal_read','documenti principali letti'],['portal_closed','chiusure confermate dal portale'],['generic_read','titoli generici letti'],['generic_matches','avvisi recuperati dalle regole'],['semantic_read','documenti letti dal modello'],['listing_errors','errori nelle pagine'],['detail_errors','errori nelle schede'],['document_errors','errori nei documenti'],['discarded','avvisi esclusi'],['missing_deadline','senza scadenza verificata'],['reused','letture riutilizzate'],['pending','letture da recuperare']];
   const details=steps.filter(([key])=>a[key]).map(([key,label])=>`${a[key]} ${label}`);
   if(details.length)c.append(el('p',details.join(' · '),'meta'));
  }
  if(s.url)c.append(link('Fonte originale',s.url));
  if(s.discovery_attribution)c.append(link(s.discovery_attribution.name,s.discovery_attribution.url));
  for(const err of s.errors||[])c.append(el('p',err.error+' — '+err.url,'meta'));
  for(const lead of s.inpa_unresolved||[]){c.append(el('p',lead.reason+' · '+lead.title,'meta'),link('Verifica scheda inPA',lead.url));}
  monitor.append(c);
 }return}
 root.replaceChildren();
 if(tab==='saved'){renderApplicationDashboard($('my-applications'));renderUpdates($('saved-updates'),true);}
 const current=tab==='saved'?{...defaultProfile,status:'all'}:Object.fromEntries(noticeFilters.profileFields.map(key=>[key,$(key).value]));
 const {province,sector,status,pay,access}=current;
 const query=noticeFilters.words(current.q);
 const criteria={...professionalCriteria(current),
  acceptPosition:(p,r)=>{
   if(status==='all')return true;
   if(status==='expired')return ['scaduto','revocato','annullato','chiuso'].includes(r.status)||noticeOpportunities.isExpiredNotice(r,today(),italyTime());
   if(openStatuses.has(status)){
    const confirmed=noticeOpportunities.verifiedDeadline(r,p,today(),italyTime());
    const pending=noticeOpportunities.pendingDeadline(r,p,today());
    const date=confirmed?.date||pending?.earliest;
    if(!date)return false;
    return status==='recent'?newlySeen(r):status==='imminent'?civilDays(today(),date)<=7:true;
   }
   if(status==='document')return r.status==='documento da acquisire';
   if(r.status==='documento da acquisire')return false;
   return !expired(r)&&(r.replaced_by||!expired(p))&&!(verified(r)&&p.deadline&&p.deadline_evidence);
  }};
 const scores=new Map();
 const rows=data.notices.filter(r=>{
  if((tab==='saved'&&!isSaved(r))||!noticeFilters.territoryMatches(r,province)||(sector&&r.sector!==sector))return false;
  const score=noticeFilters.score(r,query,pay,access,criteria);
  if(score<0)return false;
  scores.set(r.id,score);
  return true;
 });
 const learned=noticeFeedback.profiles(feedback);
 const sort=tab==='saved'?'relevance':$('sort-order').value;
 const compareDeadline=(a,b)=>{const x=daysUntil(a),y=daysUntil(b);return x===y?0:x<y?-1:1;};
 rows.sort((a,b)=>Number(expired(a)||false)-Number(expired(b)||false)||
   (sort==='deadline'?compareDeadline(a,b):sort==='newest'?(b.first_seen||'').localeCompare(a.first_seen||''):0)||
   (tab==='saved'?0:noticeFeedback.penalty(feedback,learned,a)-noticeFeedback.penalty(feedback,learned,b))||
   scores.get(b.id)-scores.get(a.id)|| (a.deadline||'9999').localeCompare(b.deadline||'9999'));
 const reviews=browsing&&status==='unknown'?(data.semantic_reviews||[]).filter(r=>
  noticeOpportunities.semanticReviewCurrent(r,today(),italyTime())&&
  noticeFilters.territoryMatches(r,province)&&(!sector||r.sector===sector)&&
  noticeFilters.matches({...r,document_evidence:{passage:{value:r.passage}}},query,pay,access,{...criteria,acceptPosition:null})):[];
 const pendingLeads=browsing?(data.institutional_leads||[]).filter(r=>
  noticeOpportunities.institutionalLeadCurrent(r,today(),italyTime())&&
  noticeFilters.territoryMatches(r,province)&&(!sector||r.sector===sector)&&
  noticeFilters.matches(r,query,pay,access,{...criteria,acceptPosition:null})):[];
 const shownLeads=status==='document'?pendingLeads:[];
 const total=rows.length+reviews.length+shownLeads.length;
 $('result-count').textContent=total===1?'1 risultato':`${total} risultati`;
 $('results-title').textContent=tab==='saved'?'Opportunità salvate':query.length?'Risultati di ricerca':
  ({open:'Bandi aperti e scadenze discordanti',recent:'Nuove opportunità',imminent:'Opportunità in scadenza',expired:'Archivio storico',
    document:'Documenti da acquisire',unknown:'Opportunità da verificare',all:'Archivio completo'}[status]);
 renderActiveFilters();
 if(browsing&&status!=='document'&&pendingLeads.length){
  const button=el('button',pendingLeads.length===1?'1 segnalazione da verificare':pendingLeads.length+' segnalazioni da verificare','pending-shortcut');
  button.type='button';button.onclick=()=>{$('status').value='document';updateFilters();};
  root.append(button);
 }
 if(!total){
  const empty=el('div',tab==='saved'?'Non hai ancora salvato bandi.':data.last_scan?'Nessun bando corrisponde ai filtri selezionati.':'Archivio in caricamento.','empty');
  if(browsing&&status==='open'&&data.notices.length){
   const review=el('button','Vedi i bandi da verificare');
   review.onclick=()=>{$('status').value='unknown';updateFilters();};
   empty.append(review);
  }
  root.append(empty);
 }
 const matches=r=>noticeFilters.matchingEvidence(r,query,pay,access,criteria);
 const grouped=new Map();
 for(const r of rows){const key=r.related_key||r.id;if(!grouped.has(key))grouped.set(key,[]);grouped.get(key).push(r)}
 for(const group of grouped.values())root.append(group.length===1?renderNotice(group[0],matches(group[0])):renderRelated(group,matches));
 for(const row of reviews){
  const card=el('article',null,'notice');
  card.append(el('span','Segnalazione AI da verificare','status-chip unknown'),el('h3',row.title),el('p',`${row.entity} · ${row.province}`,'entity-name'),
   el('p',row.hybrid?'Revisione locale NB/E5: non costituisce conferma del bando.':'Segnale semantico: verifica documentale necessaria.','meta'),
   el('blockquote',row.passage,'notice-summary'),link('Passaggio nella fonte ufficiale',row.source));
  if(row.url!==row.source)card.append(link('Vedi avviso',row.url));
  root.append(card);
 }
 for(const lead of shownLeads){
  const c=el('article',null,'notice pending-notice');
  c.append(el('span','Segnalazione non confermata','status-chip unknown'),el('h3',lead.title),
   el('p',lead.entity+' · '+lead.province,'entity-name'),
   el('p',(lead.kind==='indexed_official'?'Termine nella copia indicizzata: ':'Termine riportato su inPA: ')+fmt(lead.deadline)+(lead.deadline_time?' ore '+lead.deadline_time:''),'deadline-fact'),
   el('p',lead.priority_reason+'. '+lead.reason+(lead.kind==='indexed_official'?'':'. Profilo e requisiti non verificati nel bando integrale.'),'meta'));
  const actions=el('div',null,'notice-actions');
  const source=link('Consulta scheda ufficiale',lead.url);source.className='view-notice';
  actions.append(source);
  if(lead.issuer_url)actions.append(link('Sito dell’ente',lead.issuer_url));
  c.append(actions);root.append(c);
 }
}
const scrollPositions=new Map();
function showTab(next,{focusSearch=true}={}){
 const search=next==='list'; if(search)next='home';
 if(next!==tab){
  scrollPositions.set(tab,window.scrollY);
  tab=next;
  const active=['monitor','schools','notifications'].includes(tab)?'profile':tab;
  for(const button of document.querySelectorAll('nav button')){
   button.setAttribute('aria-pressed',String(button.dataset.tab===active));
  }
  render();
  window.scrollTo(0,scrollPositions.get(tab)||0);
 }
 if(search&&focusSearch)$('q').focus({preventScroll:true});
}
for(const control of document.querySelectorAll('[data-tab]:not(body)')){
 control.addEventListener('click',event=>{event.preventDefault();showTab(control.dataset.tab);});
}
$('clear-filters').onclick=()=>{restoreProfile(defaultProfile);$('q').focus();};
function renderActiveFilters(){
 for(const button of document.querySelectorAll('[data-region]'))button.setAttribute('aria-pressed',String(button.dataset.region===$('province').value));
 const panel=$('active-filters');
 panel.replaceChildren();
 const selected=noticeFilters.profileFields.filter(id=>!['q','status','province','sector'].includes(id)&&!$(id).disabled&&$(id).value!==defaultProfile[id]);
 for(const id of selected){
  const field=$(id);
  const title=field.selectedOptions?.[0]?.textContent||'Minimo € '+field.value;
  const chip=el('button',title+' ×','filter-chip');
  chip.setAttribute('aria-label','Rimuovi filtro '+title);
  chip.onclick=()=>{field.value=defaultProfile[id];updateFilters();$('filter-panel').querySelector('summary').focus();};
  panel.append(chip);
 }
 panel.hidden=!selected.length;
 $('clear-filters').hidden=!noticeFilters.profileFields.some(id=>!$(id).disabled&&$(id).value!==defaultProfile[id]);
 const count=$('filter-count');
 count.hidden=!selected.length;
 count.textContent=String(selected.length);
}
for(const button of document.querySelectorAll('[data-region]'))button.addEventListener('click',()=>{$('province').value=button.dataset.region;updateFilters();});
for(const id of noticeFilters.profileFields)$(id).addEventListener('input',updateFilters);
$('sort-order').addEventListener('change',render);
function updateFilters(){
 $('min-pay').disabled=!['hourly','total','annual'].includes($('pay').value);
 render();
}
function browserStorage(){try{return window.localStorage;}catch{return null;}}
const seenUpdatesKey='psicoavvisi-read-updates-v1';
const alertOptionKey='psicoavvisi-profile-alerts-v1';
function readSetting(key,fallback){
 try{return JSON.parse(browserStorage().getItem(key))??fallback;}catch{return fallback;}
}
function storeSetting(key,value){
 try{browserStorage().setItem(key,JSON.stringify(value));return true;}catch{return false;}
}
function professionalCriteria(profile){
 return {minimum:['hourly','total','annual'].includes(profile.pay)?profile['min-pay']:0,
  education:profile.education,register:profile['register-filter'],specialty:profile.specialty,experience:profile.experience,role:profile['role-filter']};
}
function renderUpdates(panel,forSaved=false){
 panel.replaceChildren();
 const profile=noticeFilters.readProfile(browserStorage());
 if(!forSaved&&(!$('profile-alerts').checked||!profile))return;
 const term=profile&&noticeFilters.words(profile.q);
 const criteria=profile&&professionalCriteria(profile);
 const stored=readSetting(seenUpdatesKey,[]);
 const seen=Array.isArray(stored)?stored:[];
 const events=noticeOpportunities.unread(data.notices,seen,{
  saved:row=>forSaved&&isSaved(row),
  matched:(row,position)=>!forSaved&&noticeFilters.territoryMatches(row,profile.province)&&
   (!profile.sector||row.sector===profile.sector)&&
   noticeFilters.matches({...row,positions:[position]},term,profile.pay,profile.access,criteria),
  today:today(),clock:italyTime()
 });
 if(!events.length){
  panel.append(el('p',forSaved?'Nessun aggiornamento per le opportunità salvate.':'Nessun nuovo bando per il profilo.','meta'));
  return;
 }
 panel.append(el('h3',forSaved?'Aggiornamenti dei preferiti':'Nuovi bandi per il profilo'));
 for(const event of events){
  const item=el('div',null,'update-item');
  item.append(el('strong',event.title),el('p',updateDescription(event),'meta'),link('Fonte ufficiale',event.source));
  panel.append(item);
 }
 const clear=el('button','Segna come letti');
 clear.onclick=()=>{
  const keys=[...new Set([...seen,...events.flatMap(event=>event.keys)])].slice(-1500);
  if(storeSetting(seenUpdatesKey,keys))renderUpdates(panel,forSaved);
 };
 panel.append(clear);
}
function updateDescription(event){
 const labels={nuovo:'Nuovo bando',proroga:'Proroga',revoca:'Revoca',rettifica:'Rettifica',riapertura:'Riapertura'};
 if(event.kind==='nuovo')return `Scadenza ${fmt(event.next)}${event.hour?' ore '+event.hour:''}`;
 const oldTerm=event.previous?' · Termine originario '+fmt(event.previous):'';
 const newTerm=event.next?' · Nuovo termine '+fmt(event.next):'';
 return labels[event.kind]+oldTerm+newTerm;
}
function calendarButton(row,position,index,reminder=false){
 if(!noticeOpportunities.verifiedDeadline(row,position,today(),italyTime()))return null;
 const button=el('button',reminder?'Calendario con avviso 1 giorno prima':'Aggiungi al calendario','calendar-button');
 button.onclick=()=>{
  const ics=noticeOpportunities.calendar(row,position,index,today(),italyTime(),new Date(),reminder?1:0);
  if(!ics)return;
  const url=URL.createObjectURL(new Blob([ics],{type:'text/calendar;charset=utf-8'}));
  const anchor=el('a');
  anchor.href=url;anchor.download='psicoavvisi-scadenza.ics';anchor.click();
  setTimeout(()=>URL.revokeObjectURL(url),1000);
 };
 return button;
}
function restoreProfile(profile){
 for(const [key,value] of Object.entries(profile||{})){
  const input=$(key);
  if(input.tagName!=='SELECT'||Array.from(input.options,o=>o.value).includes(value))input.value=value;
 }
 updateFilters();
}
const credentialLabels={degree:'Laurea in Psicologia (specifica classe da verificare)',register:'Iscrizione all’Albo degli psicologi',psychotherapy:'Specializzazione in psicoterapia',vat:'Partita IVA',insurance:'Polizza professionale',employee:'Dipendente pubblico o scolastico'};
function renderCredentialFields(){
 const root=$('credentials-fields');root.replaceChildren();
 for(const key of noticeApplications.fields){
  const label=el('label',credentialLabels[key]),select=el('select');select.id='credential-'+key;
  for(const [value,title] of [['unknown','Non indicato'],['yes','Sì'],['no','No']]){
   const option=el('option',title);option.value=value;select.append(option);
  }
  select.value=credentials[key];label.append(select);root.append(label);
 }
}
function persistApplications(next){
 if(!next||!noticeApplications.save(browserStorage(),next))return false;
 applications=next;return true;
}
function downloadText(text,name){
 const url=URL.createObjectURL(new Blob([text],{type:'text/plain;charset=utf-8'}));
 const anchor=el('a');anchor.href=url;anchor.download=name;anchor.click();
 setTimeout(()=>URL.revokeObjectURL(url),1000);
}
function assistantPanel(row,position,index){
 const box=el('details',null,'application-assistant');
 const initial=noticeApplications.current(applications,row,position,index);
 const header=el('summary','Assistente candidatura'+(initial.tracked?' · '+(initial.changed?'Da ricontrollare':initial.checked.length+'/6'):''));box.append(header);
 box.dataset.position=String(index);
 const body=el('div',null,'assistant-body');box.append(body);
 function refresh(){
  body.replaceChildren();
  const entry=noticeApplications.current(applications,row,position,index);
  const items=noticeApplications.evidence(row,position,credentials);
  const term=noticeOpportunities.verifiedDeadline(row,position,today(),italyTime());
  const status=el('p','','meta');status.setAttribute('role','status');
  header.textContent='Assistente candidatura'+(entry.tracked?' · '+(entry.changed?'Da ricontrollare':entry.checked.length+'/6'):'');
  body.append(el('p','Controllo orientativo: i requisiti estratti non garantiscono l’ammissione. Leggi il bando ufficiale.','meta'));
  if(entry.changed)body.append(el('p','Avviso o incarico modificato: ricontrolla i documenti. Le spunte e lo stato precedenti non sono confermati.','application-warning'));
  if(!term)body.append(el('p','Termine non verificato, trascorso o procedura non aperta: nessun promemoria automatico di scadenza.','application-warning'));
  else body.append(el('p','Termine documentato: '+fmt(term.date)+(term.hour?' ore '+term.hour:''),'application-term'),link('Fonte della scadenza',term.source));
  const openProfile=el('button','Modifica i requisiti personali','quiet-button');openProfile.type='button';
  openProfile.onclick=()=>{showTab('profile',{focusSearch:false});$('credentials-panel').scrollIntoView({block:'start'});$('credential-degree').focus({preventScroll:true});};
  const brief=noticeApplications.brief(row,position,credentials);
  body.append(el('h4','In breve'));
  for(const line of brief)body.append(el('p',line,'meta'));
  const calc=el('details',null,'requirement-item');
  calc.append(el('summary','Quanto rende questo incarico?'),el('p','Inserisci i dati di un solo incarico. La stima esclude imposte e contributi. I valori si azzerano quando aggiorni la scheda.','meta'));
  const result=el('p','Inserisci compenso e ore.','application-term');
  result.setAttribute('role','status');
  const inputs=['Compenso complessivo (€)','Ore retribuite','Ore extra di preparazione e viaggio','Km andata e ritorno per viaggio','Numero di viaggi','Costo stimato per km (€)','Altre spese (€)'].map((name,i)=>{
   const label=el('label',name),input=el('input');
   input.type='number';input.min='0';input.step=i===4?'1':'any';input.placeholder=i<2?'Obbligatorio':'0';
   input.oninput=()=>{
    const v=noticeApplications.estimate(...inputs.map(f=>f.validity.valid?Number(f.value):NaN));
    result.textContent=v?'Dopo le spese, prima delle imposte · '+money(v.balance)+' · '+money(v.rate)+'/ora effettiva · viaggio '+money(v.travel):'Controlla importo e ore. Se indichi i km, completa viaggi e costo per km.';
   };
   label.style.display='block';label.append(input);calc.append(label);return input;
  });
  calc.append(result);body.append(calc);
  body.append(openProfile,el('h4','Requisiti e passaggi documentati'));
  const list=el('div',null,'requirement-list');
  if(!items.length)list.append(el('p','Nessun requisito dettagliato verificabile nell’estrazione. Non significa che non siano richiesti requisiti.','meta'));
  for(const item of items){
   const part=el('div',null,'requirement-item');
   part.append(el('strong',item.label),el('span',item.state==='declared'?'Qualifica autodichiarata':item.state==='check'?'Da confrontare con il bando':'Verifica necessaria','status-chip '+(item.state==='check'?'unknown':'')));
   if(item.description)part.append(el('p',item.description));
   part.append(el('p',item.quote,'meta'),link('Fonte ufficiale',item.source));
   if(item.other)part.append(el('p',item.other.quote,'meta'),link('Clausola alternativa',item.other.source));
   list.append(part);
  }
  body.append(list,el('h4','Checklist personale'));
  body.append(el('p','Promemoria generico, non elenco certificato dei documenti richiesti. Le spunte sono una tua verifica.','meta'));
  const checkList=el('div',null,'application-checklist');
  let checked=entry.checked.slice();
  function update(patch){
   if(!persistApplications(noticeApplications.edit(applications,row,position,index,patch))){
    status.textContent='Salvataggio locale non disponibile o limite raggiunto.';return false;
   }
   const parent=box.closest('.application-item');
   const updated=noticeApplications.current(applications,row,position,index);
   if(parent){
    const progress=parent.querySelector('.application-progress');
    if(progress){progress.className='meta application-progress';progress.textContent=(updated.stage==='submitted'?'Invio autodichiarato':'In preparazione')+' · '+updated.checked.length+'/6 controlli';}
   }else if(tab==='saved')renderApplicationDashboard($('my-applications'));
   status.textContent='Salvato su questo dispositivo.';return true;
  }
  for(const [key,title] of noticeApplications.checklist){
   const label=el('label',null,'application-check'),input=el('input');input.type='checkbox';input.checked=checked.includes(key);
   input.dataset.check=key;label.append(input,el('span',title));checkList.append(label);
   input.onchange=()=>{
    const latest=noticeApplications.current(applications,row,position,index).checked;
    const next=input.checked?[...new Set([...latest,key])]:latest.filter(k=>k!==key);
    if(update({checked:next})){checked=next;header.textContent='Assistente candidatura · '+checked.length+'/6';
     if(!entry.tracked||entry.changed){refresh();body.querySelector('[data-check="'+key+'"]').focus();}
    }
    else input.checked=checked.includes(key);
   };
  }
  body.append(checkList);
  const tools=el('div',null,'application-tools');
  const track=el('button',entry.tracked?(entry.changed?'Ricontrolla e aggiorna candidatura':'Candidatura in preparazione'):'Segui candidatura');track.type='button';
  track.disabled=entry.tracked&&!entry.changed;
  track.onclick=()=>{if(update({checked:noticeApplications.current(applications,row,position,index).checked,stage:'preparing'}))refresh();};
  const submitted=el('button',entry.stage==='submitted'?'Segna di nuovo in preparazione':'Segna come inviata');submitted.type='button';
  submitted.onclick=()=>{
   const latest=noticeApplications.current(applications,row,position,index);
   if(update({checked:latest.checked,stage:latest.stage==='submitted'?'preparing':'submitted'})){
    if(tab==='notifications')renderApplicationDashboard($('application-reminders'),true);else refresh();
   }
  };
  if(!entry.tracked||entry.changed)tools.append(track);else tools.append(submitted);
  if(entry.tracked&&!entry.changed)body.append(el('p',entry.stage==='submitted'?'Invio dichiarato da te (non verificato dal portale).':'Candidatura in preparazione.','meta'));
  const draft=el('button','Scarica bozza da adattare');draft.type='button';
  draft.onclick=()=>downloadText(noticeApplications.template(row,position),'psicoavvisi-bozza-candidatura.txt');
  const project=el('button','Scarica traccia progetto e criteri');project.type='button';
  project.onclick=()=>downloadText(noticeApplications.project(row,position,credentials),'psicoavvisi-progetto.txt');
  tools.append(draft,project);
  const reminder=entry.changed?null:calendarButton(row,position,index,true);if(reminder){tools.append(reminder);body.append(el('p','Il promemoria vale dopo l’importazione nel calendario: controlla l’avviso e aggiornalo se il termine cambia.','meta'));}
  const share=noticeApplications.share(row,position);
  if(share)tools.append(link('Condividi bando su Telegram',share));
  if(entry.tracked){
   const remove=el('button','Rimuovi dalla lista candidature','quiet-button');remove.type='button';
   remove.onclick=()=>{if(persistApplications(noticeApplications.remove(applications,entry.id))){if(tab==='saved')renderApplicationDashboard($('my-applications'));else if(tab==='notifications')renderApplicationDashboard($('application-reminders'),true);refresh();}else status.textContent='Impossibile rimuovere la candidatura.';};
   tools.append(remove);
  }
  body.append(tools,status);
 }
 box.addEventListener('toggle',()=>{if(box.open)refresh();});
 return box;
}
function renderApplicationDashboard(root,reminders=false){
 root.replaceChildren();
 root.append(el('h3',reminders?'Promemoria candidature':'Le mie candidature'));
 root.append(el('p',reminders?'Scadenze documentate entro 7 giorni delle candidature in preparazione. Questi avvisi sono visibili nell’app; non sono notifiche push.':'Checklist e stato conservati solo su questo browser, anche senza aggiungere il bando ai preferiti.','meta'));
 if(!data.last_scan&&Object.keys(applications).length){root.append(el('p','Archivio in caricamento: le candidature sono conservate localmente.','meta'));return;}
 const rows=new Map(data.notices.map(r=>[r.id,r]));
 let visible=0;
 for(const [id,stored] of Object.entries(applications)){
  const [rowId,number]=id.split(':'),row=rows.get(rowId),index=Number(number);
  const position=row&&(row.positions?.length?row.positions[index]:index===0?row:null);
  const entry=position&&noticeApplications.current(applications,row,position,index);
  const term=entry&&!entry.changed&&noticeOpportunities.verifiedDeadline(row,position,today(),italyTime());
  const days=term?civilDays(today(),term.date):Infinity;
  if(reminders&&entry&&!entry.changed&&(entry.stage==='submitted'||days>7))continue;
  if(reminders&&!entry&&!data.last_scan)continue;
  visible++;
  const item=el('div',null,'application-item');
  item.append(el('strong',position?prettyTitle(position.title):'Avviso non più presente nell’archivio'));
  if(!position||entry.changed)item.append(el('p','Da ricontrollare: collegamento o documento modificato.','application-warning application-progress'));
  else{
   item.append(el('p',(entry.stage==='submitted'?'Invio autodichiarato':'In preparazione')+' · '+entry.checked.length+'/6 controlli','meta application-progress'));
   if(term)item.append(el('p',fmt(term.date)+(term.hour?' ore '+term.hour:'')+(days<=7?' · entro 7 giorni':''),'application-term'));
   else item.append(el('p','Nessun termine utilizzabile per un promemoria.','meta'));
  }
  if(position){
   item.append(assistantPanel(row,position,index));
  }
  const remove=el('button','Rimuovi','quiet-button');remove.type='button';remove.onclick=()=>{if(persistApplications(noticeApplications.remove(applications,id)))renderApplicationDashboard(root,reminders);else item.append(el('p','Rimozione non riuscita.','meta'));};
  item.append(remove);root.append(item);
 }
 if(!visible)root.append(el('p',reminders?'Nessun promemoria attuale.':'Nessuna candidatura seguita. Apri l’assistente da una scheda bando.','meta'));
}
renderCredentialFields();
$('save-credentials').onclick=()=>{
 const next=Object.fromEntries(noticeApplications.fields.map(k=>[k,$('credential-'+k).value]));
 const success=noticeApplications.saveProfile(browserStorage(),next);
 if(success)credentials=noticeApplications.cleanProfile(next);
 $('credentials-message').textContent=success?'Requisiti salvati solo su questo dispositivo.':'Salvataggio locale non disponibile.';
};
$('clear-credentials').onclick=()=>{
 if(!window.confirm('Cancellare requisiti e tutte le checklist su questo dispositivo? I preferiti restano.'))return;
 const success=noticeApplications.clear(browserStorage());
 if(success){credentials=noticeApplications.cleanProfile({});applications={};renderCredentialFields();}
 $('credentials-message').textContent=success?'Requisiti e candidature cancellati.':'Cancellazione locale non riuscita.';
};
const defaultProfile=Object.fromEntries(noticeFilters.profileFields.map(key=>[key,$(key).value]));
const profileMessage=$('profile-message');
const themeChoice=$('theme-choice');
const themeKey='psicoavvisi-theme-v1';
function applyTheme(value){
 const theme=['system','light','dark'].includes(value)?value:'system';
 if(theme==='system')delete document.documentElement.dataset.theme;
 else document.documentElement.dataset.theme=theme;
 themeChoice.value=theme;
 return theme;
}
applyTheme(readSetting(themeKey,'system'));
themeChoice.onchange=()=>{const theme=applyTheme(themeChoice.value);storeSetting(themeKey,theme);};
const profileAlerts=$('profile-alerts');
profileAlerts.checked=Boolean(readSetting(alertOptionKey,false));
profileAlerts.onchange=()=>{
 if(!storeSetting(alertOptionKey,profileAlerts.checked)){
  profileMessage.textContent='Salvataggio locale non disponibile.';
 }
 renderUpdates($('profile-updates'));
};
$('save-profile').onclick=()=>{
 const profile=Object.fromEntries(noticeFilters.profileFields.map(key=>[key,$(key).value]));
 const saved=noticeFilters.saveProfile(browserStorage(),profile);
 $('load-profile').disabled=!saved;
 profileMessage.textContent=saved?'Profilo salvato su questo dispositivo.':'Salvataggio locale non disponibile.';
 renderUpdates($('profile-updates'));
};
$('load-profile').onclick=()=>{
 restoreProfile(noticeFilters.readProfile(browserStorage()));
 profileMessage.textContent='Profilo applicato.';
 showTab('list',{focusSearch:false});
};
$('reset-profile').onclick=()=>{restoreProfile(defaultProfile);profileMessage.textContent='Filtri ripristinati.';};
$('load-profile').disabled=!noticeFilters.readProfile(browserStorage());
restoreProfile(noticeFilters.readProfile(browserStorage()));
const localScanDate=value=>new Date(value).toLocaleString('it-IT',{timeZone:'Europe/Rome',dateStyle:'medium',timeStyle:'short'});
function loadPublicJson(path){
 return fetch(path,{cache:'no-store'}).then(response=>{
  if(!response.ok)throw Error('HTTP '+response.status);
  return response.json();
 });
}
loadPublicJson('coverage.json').then(value=>{
 coverage=value;
 if($('home-coverage-count'))$('home-coverage-count').textContent=value.linked_references+'/'+value.reference_count+' riferimenti BURC';
 if(tab==='monitor'||tab==='schools')render();
}).catch(()=>{});
function loadDiagnostics(){
 if(diagnosticsPromise)return diagnosticsPromise;
 diagnosticsPromise=loadPublicJson('data.json').then(full=>{
  data.sources=full.sources||[];data.source_summary=null;
  if(tab==='monitor'||tab==='schools')render();
 }).catch(()=>{diagnosticsPromise=null;const root=tab==='monitor'?$('monitor-content'):$('schools');if(tab==='monitor'||tab==='schools')root.replaceChildren(el('p','Diagnostica non disponibile. Riprova riaprendo la sezione.','empty'));});
 return diagnosticsPromise;
}
function refreshArchive(){return loadPublicJson('catalog.json').catch(()=>loadPublicJson('data.json')).then(archive=>{
 data=archive;diagnosticsPromise=null;
 $('release').textContent=data.version?'Campania · Lazio scuole · '+data.version:'Campania · Lazio scuole';
 const latest=[data.last_scan,data.last_institutional_scan].filter(Boolean).sort().at(-1);
 $('updated').textContent=latest?localScanDate(latest):'Prima scansione non ancora eseguita';
 const scans=[];
 if(data.last_scan)scans.push('Scansione regionale '+localScanDate(data.last_scan)+' · '+data.requests+' richieste');
 if(data.last_institutional_scan)scans.push('Fonti istituzionali '+localScanDate(data.last_institutional_scan));
 $('scan-stats').textContent=scans.join(' · ');
 $('total').textContent=data.notices.length;
 $('valid').textContent=data.notices.filter(verified).length;
 $('sources').textContent=(data.source_summary?.ok??data.sources.filter(s=>s.status==='ok').length)+' / '+(data.source_summary?.total??data.sources.length);
 render();
 return archive;
});}
refreshArchive().catch(()=>{
 $('updated').textContent='Caricamento dei dati non riuscito.';
 $('results').replaceChildren(el('p','Archivio momentaneamente non disponibile.','empty'));
});
loadPublicJson('telegram.json').then(config=>{
 const username=config.username;
 if(typeof username==='string'&&/^[a-zA-Z0-9_]{5,32}$/.test(username)){
  $('telegram-bot').href='https://t.me/'+username;
  $('telegram-bot').textContent='Apri @'+username;
  $('telegram-bot').hidden=false;
 }
 const status={ready:'Bot e chat verificati.',missing:'Collegamento da configurare.',
  chat_missing:'Bot verificato. Manca l’identificativo della chat.',
  unavailable:'Collegamento non verificabile. Controlla la configurazione.'};
 $('telegram-status').textContent=status[config.status]||status.unavailable;
}).catch(()=>{$('telegram-status').textContent='Stato del collegamento non disponibile.';});
if('serviceWorker' in navigator)navigator.serviceWorker.register('./sw.js').catch(()=>{});

function renderSchoolCoverage(root,withDirectory){
 if(!coverage)return;
 const panel=el('section',null,'coverage-panel');
 panel.append(el('h2','Copertura scolastica'),el('p','Anagrafe MIM, Indice PA e riferimenti BURC · configurazione delle fonti, non numero di bandi aperti.','meta'));
 const stats=el('div',null,'coverage-stats');
 for(const [number,label] of [[coverage.configured_sources,'Fonti complessive configurate'],
    [coverage.linked_references+'/'+coverage.reference_count,'Riferimenti BURC associati'],
    [coverage.linked_with_configured_url,'Riferimenti con URL'],[coverage.not_linked,'Da riconciliare']]){
    const cell=el('div',null,'coverage-stat');cell.append(el('strong',String(number)),el('span',label));stats.append(cell);
 }
 panel.append(stats);
 const comparison=data.competition_audit;
 if(comparison)panel.append(el('p','Confronto puntuale del '+fmt(comparison.observed_on)+': '+comparison.present+'/'+comparison.sample_size+' riferimenti presenti, '+comparison.verified+' con scadenza verificata. Campione datato, non misura della copertura complessiva.','meta'));
 const monitoring=data.competition_monitor;
 if(monitoring){
   panel.append(el('h3','Controllo periodico delle opportunità'));
   panel.append(el('p','Controllo del '+fmt(monitoring.observed_on)+': '+monitoring.matched+' corrispondenze esatte · '+monitoring.missing+' riferimenti da approfondire · '+monitoring.issuer_only+' pagine generiche. Non è una misura della copertura complessiva.','meta'));
   const labels={ok:'letto',catalogo_vuoto:'nessun bando dichiarato dal portale',parziale_elenco:'elenco pubblico parziale, solo schede con territorio identificabile',accesso_negato:'accesso negato',filtro_non_leggibile:'filtro non leggibile',risultati_non_leggibili:'risultati non leggibili',robots_non_consentito:'non consentito da robots.txt',robots_non_accessibile:'robots.txt non accessibile',parziale_limite:'parziale (limite richieste)',parziale_dettagli:'dettagli parziali',richiede_filtro_interattivo:'filtro interattivo non automatizzato',errore_rete:'errore di rete'};
   for(const report of monitoring.reports||[])panel.append(el('p',report.portal+' · '+report.region+': '+(labels[report.status]||'lettura non completata')+(report.links_read?' ('+report.links_read+' collegamenti pertinenti)':report.status==='parziale_elenco'?' · nessuna corrispondenza nel campione':''),'meta'));
   for(const item of monitoring.observations||[]){
     if(item.state!=='mancante')continue;
     const row=el('p',null,'meta'),link=el('a','Consulta riferimento originale');
     link.href=item.url;link.target='_blank';link.rel='noopener noreferrer';
     const reason={fonte_non_raggiunta:'fonte ufficiale non raggiunta',fonte_registrata_senza_corrispondenza:'fonte già censita, da rileggere',fonte_da_censire:'fonte da censire'}[item.reason]||'da approfondire';
     row.append(document.createTextNode(item.region+' · '+item.observed_in.join(', ')+' · '+reason+' · '),link);panel.append(row);
   }
 }
 const meter=el('progress');meter.max=coverage.reference_count||1;meter.value=coverage.linked_references||0;meter.setAttribute('aria-label','Riferimenti BURC associati');panel.append(meter);
 for(const [region,count] of Object.entries(coverage.school_regions||{})){
   if(!Number.isFinite(count.reached))continue;
   const routes=coverage.school_recovery?.[region];
   panel.append(el('p',region+': '+count.reached+'/'+count.scanned+' fonti scolastiche lette · '+count.not_reached+' non raggiunte · '+count.without_url+' senza URL','meta'));
   if(routes&&routes.configured)panel.append(el('p','Rotte alternative IPA: '+routes.reached+'/'+routes.attempted+' lette ('+routes.configured+' configurate)','meta'));
 }
 panel.append(el('p',coverage.review_policy+'. '+coverage.validation_status+'.','meta'));
 panel.append(el('p','Le fonti nuove o con indirizzo cambiato non sono conteggiate come già scansionate. I siti bloccati non vengono forzati.','meta'));
 if(withDirectory){
   const filters=el('div',null,'coverage-filters'),query=el('input'),province=el('select'),state=el('select');
   query.type='search';query.placeholder='Nome istituto o codice';query.setAttribute('aria-label','Cerca istituto BURC');
   province.setAttribute('aria-label','Provincia istituto');state.setAttribute('aria-label','Stato riferimento');
   for(const [v,label] of [['','Tutte le province'],...Object.keys(coverage.provinces||{}).map(p=>[p,p])]){const opt=el('option',label);opt.value=v;province.append(opt)}
   for(const [v,label] of [['','Tutti i riferimenti'],['linked','Associati'],['unlinked','Da riconciliare'],['missing','Senza URL']]){const opt=el('option',label);opt.value=v;state.append(opt)}
   filters.append(query,province,state);
   const count=el('p',null,'meta'),list=el('div',null,'coverage-directory'),more=el('button','Mostra altri risultati','quiet-button');more.type='button';
   let limit=30;
   function draw(){
     const q=query.value.trim().toLocaleLowerCase('it-IT');
     const rows=(coverage.references||[]).filter(r=>(!q||(r.name+' '+r.code+' '+(r.sources||[]).map(s=>s.name).join(' ')).toLocaleLowerCase('it-IT').includes(q))
       &&(!province.value||r.province===province.value)&&(!state.value||(state.value==='linked'?r.linked:state.value==='unlinked'?!r.linked:!r.configured)));
     count.textContent=rows.length+' riferimenti · '+Math.min(rows.length,limit)+' visualizzati';
     list.replaceChildren();
     for(const r of rows.slice(0,limit)){
       const item=el('article',null,'coverage-entry');item.append(el('h3',r.name),el('p',r.code+' · '+r.province,'meta'));
       if(!r.linked)item.append(el('p','Da riconciliare','meta'));
       for(const source of r.sources||[]){
         item.append(el('p',source.name+' · '+({ok:'Ultima scansione senza errori',partial:'Ultima scansione parziale',error:'Ultima scansione non consultabile',unavailable:'Sito non disponibile',not_scanned:'URL configurato, da scansionare',missing_url:'URL mancante'}[source.status]||'Da verificare'),'meta'));
         if(source.url)item.append(link('Sito istituzionale',source.url));
       }
       list.append(item);
     }
     more.hidden=rows.length<=limit;
   }
   for(const control of [query,province,state])control.addEventListener(control===query?'input':'change',()=>{limit=30;draw()});
   more.onclick=()=>{limit+=30;draw()};
   panel.append(filters,count,list,more);draw();
 }
 root.append(panel);
}
function renderSchools(root){
 const reg=data.school_registry||{};root.append(el('h2','Anagrafe scuole · Campania e Lazio'));
 renderSchoolCoverage(root,true);
 root.append(el('p',reg.fetched_at?'Fonte: MIM · '+(reg.datasets||[]).map(d=>d.kind+' '+d.year).join(' · ')+' · '+(reg.plessi||0)+' plessi censiti · '+(reg.groups||0)+' gruppi di pubblicazione':'Importazione anagrafe non ancora confermata.','meta'));
 if(reg.error||registry.error)root.append(el('p','Errore di aggiornamento dell’anagrafe: '+(reg.error||registry.error),'empty'));
 if(reg.ipa?.recovered_groups)root.append(el('p','Siti recuperati tramite Indice PA: '+reg.ipa.recovered_groups+' gruppi scolastici.','meta'));
 if(reg.ipa?.error)root.append(el('p','Indice PA: '+reg.ipa.error,'meta'));
 if(!(data.school_scan_regions||[]).includes('LAZIO'))root.append(el('p','Lazio: prima scansione non ancora confermata.','meta'));
 const diag=new Map(data.sources.map(s=>[s.school_registry_id||s.id,s]));
 for(const p of ['Avellino','Benevento','Caserta','Napoli','Salerno','Frosinone','Latina','Rieti','Roma','Viterbo']){
  const rows=(registry.groups||[]).filter(s=>s.province===p);
  const section=el('details',null,'source');const total=rows.reduce((n,s)=>n+s.schools.length,0);const ok=rows.filter(s=>diag.get(s.id)?.status==='ok').length;
  section.append(el('summary',p+' · '+total+' plessi · '+rows.length+' gruppi · '+ok+' senza errori rilevati'));
  section.addEventListener('toggle',()=>{if(!section.open||section.dataset.loaded)return;section.dataset.loaded='1';
   for(const s of rows){const item=el('div',null,'schoolitem');let d=diag.get(s.id);item.append(el('h3',s.name),el('p',d && !(d.status==='unavailable' && s.url)?({ok:'Senza errori rilevati',partial:'Parziale',error:'Non consultabile',unavailable:'Sito mancante'}[d.status]||d.status):'Non ancora scansionata','meta'));if(s.url)item.append(link('Sito istituzionale',s.url));
    for(const x of s.schools)item.append(el('div',x.name+' · '+x.code+' · '+x.grade+' · '+x.municipality+' · '+x.kind,'meta'));section.append(item)}
  });root.append(section)
 }
}
function loadSchools(){if(registryPromise)return registryPromise;registryPromise=loadPublicJson('schools.json').then(d=>{registry=d;if(tab==='schools')render()}).catch(()=>{registry={groups:[],error:'Archivio non ancora disponibile'};if(tab==='schools')render()});return registryPromise;}

const icons={pin:'<path d="M20 10c0 5-8 11-8 11S4 15 4 10a8 8 0 1 1 16 0Z"/><circle cx="12" cy="10" r="2.5"/>',building:'<rect x="4" y="3" width="16" height="18" rx="2"/><path d="M8 7h1m6 0h1m-8 4h1m6 0h1m-8 4h1m6 0h1M10 21v-3h4v3"/>',euro:'<path d="M19 5a8 8 0 1 0 0 14M3 9h12M3 14h10"/>',clock:'<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',calendar:'<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M7 3v4m10-4v4M3 10h18"/>',heart:'<path d="M20.8 4.6a5.5 5.5 0 0 0-7.8 0L12 5.7l-1.1-1.1a5.5 5.5 0 0 0-7.8 7.8L12 21l8.8-8.6a5.5 5.5 0 0 0 0-7.8Z"/>',dots:'<circle cx="12" cy="5" r="1"/><circle cx="12" cy="12" r="1"/><circle cx="12" cy="19" r="1"/>'};
function ico(name){const span=el('span',null,'ico');span.setAttribute('aria-hidden','true');span.innerHTML='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'+icons[name]+'</svg>';return span}
const money=n=>new Intl.NumberFormat('it-IT',{style:'currency',currency:'EUR',maximumFractionDigits:2}).format(n);
function infoRow(icon,text,cls=''){let row=el('div',null,'fact '+cls);row.append(ico(icon),el('span',text));return row}
function prettyTitle(t){return t===t.toLocaleUpperCase('it-IT')?t.charAt(0)+t.slice(1).toLocaleLowerCase('it-IT'):t}
function renderPositions(notice){
 const list=el('section',null,'positions');list.append(el('h4','Incarichi nel documento'));
 const labels={profession:'Profilo',degree:'Titolo di studio',register:'Albo',specialization:'Specializzazione',activity:'Attività',experience:'Esperienza',positions:'Posti',municipality:'Comune',site:'Sede',destinations:'Sedi indicate',external_access:'Accesso esterni'};
 const access={allowed:'Aperto agli esterni',conditional:'Esterni ammessi a condizione',restricted:'Riservato al personale interno',conflict:'Clausole in conflitto'};
 for(const [index,row] of notice.positions.entries()){
  const card=el('details',null,'position');card.append(el('summary',row.title));
  for(const [key,fact] of Object.entries(row.document_evidence||{})){
   if(!labels[key])continue;
   card.append(el('p',`${labels[key]} · ${key==='external_access'?access[fact.value]:fact.value}`,'meta'));
   if(fact.evidence&&fact.evidence!==fact.value)card.append(el('p',fact.evidence,'meta'));
   card.append(link(`Fonte ${labels[key].toLowerCase()}`,fact.source));
   if(fact.other_source)card.append(el('p',fact.other_evidence,'meta'),link('Seconda clausola',fact.other_source));
  }
  const details=row.notice_details||{};
  for(const [items,label,key,unit] of [[row.hourly_rates,'Compenso','amount','/ora'],[details.totals,'Compenso','amount','/incarico'],[details.annual,'Compenso','amount','/anno'],[details.durations,'Durata','hours',' ore'],[details.weekly,'Monte ore','hours',' ore/settimana'],[details.months,'Durata','months',' mesi']]){
   for(const item of items||[]){
    const value=key==='amount'?money(item[key]):item[key];
    const qualifier=item.kind==='massimo'?'fino a ':item.minimum?'almeno ':'';
    card.append(el('p',`${label} · ${qualifier}${value}${unit}${item.basis?' ('+item.basis+')':''}`,'meta'));
    if(item.evidence)card.append(el('p',item.evidence,'meta'));
    card.append(link(`Fonte ${label.toLowerCase()}`,item.source));
   }
  }
  if(row.deadline)card.append(el('p',`Scadenza · ${fmt(row.deadline)}${details.deadline_time?' ore '+details.deadline_time:''}`,'meta'),el('p',row.deadline_evidence,'meta'),link('Fonte scadenza',row.source));
  for(const item of row.deadline_conflicts||[])card.append(el('p',`Data discordante · ${fmt(item.date)} · ${item.evidence}`,'meta'),link('Fonte della data',item.source));
  const event=calendarButton(notice,row,index);if(event)card.append(event);
  card.append(assistantPanel(notice,row,index));
  list.append(card);
 }
 return list;
}

const matchLabels={degree:'Titolo di studio',register:'Albo',specialization:'Specializzazione',
 specialization_status:'Specializzazione',experience:'Esperienza',experience_status:'Esperienza',external_access:'Accesso esterni'};
const matchAccess={allowed:'Aperto agli esterni',conditional:'Esterni ammessi a condizione',restricted:'Riservato agli interni',conflict:'Clausole discordanti'};
function renderMatches(r,matches){
 const panel=el('details',null,'notice-details matched-evidence');
 panel.append(el('summary',r.positions?.length?'Incarichi compatibili con i filtri':'Requisiti documentati'));
 for(const match of matches){
  if(r.positions?.length)panel.append(el('h4',match.title));
  if(!match.facts.some(fact=>fact.name==='external_access'))panel.append(el('p','Accesso per esterni da verificare','meta'));
  for(const fact of match.facts){
   const value=fact.name==='external_access'?matchAccess[fact.value]||'Da verificare':fact.evidence;
   panel.append(el('p',matchLabels[fact.name]+' · '+value,'meta'));
   if(value!==fact.evidence)panel.append(el('p',fact.evidence,'meta'));
   panel.append(link('Fonte ufficiale',fact.source));
   if(fact.other_source)panel.append(el('p',fact.other_evidence,'meta'),link('Seconda clausola',fact.other_source));
  }
 }
 return panel;
}
function renderNotice(r,matches=[]){
 const c=el('article',null,'notice '+(r.sector==='Scuole'?'school-card':'other-card'));c.id='psico-notice-'+r.id;
 const top=el('div',null,'notice-top');
 const remains=daysUntil(r);
 const pendingDates=(r.positions||[r]).map(p=>noticeOpportunities.pendingDeadline(r,p,today())).filter(Boolean).sort((a,b)=>a.earliest.localeCompare(b.earliest));
 const pending=pendingDates[0];
 const status=closedStatuses[r.status]||((pending||r.deadline_conflicts?.length)?'Scadenze in conflitto':
  expired(r)?'Scaduto':verified(r)?(remains<=7?'In scadenza':'Aperto'):
  r.status==='documento da acquisire'?'Documento da acquisire':'Da verificare');
 const tone=expired(r)?'expired':status==='Aperto'?'active':status==='In scadenza'||(pending&&remains<=7)?'urgent':'unknown';
 const tag=el('span',status,'status-chip '+tone);
 const heart=el('button',null,'heart');heart.append(ico('heart'));heart.setAttribute('aria-label',isSaved(r)?'Rimuovi dai preferiti':'Aggiungi ai preferiti');heart.setAttribute('aria-pressed',String(isSaved(r)));heart.onclick=()=>{toggleSaved(r);heart.setAttribute('aria-pressed',String(isSaved(r)));heart.setAttribute('aria-label',isSaved(r)?'Rimuovi dai preferiti':'Aggiungi ai preferiti');if(tab==='saved')render();};
 top.append(el('span',r.category||'Opportunità professionale','card-category'),tag,heart);c.append(top,el('h3',prettyTitle(r.positions?.length===1?r.positions[0].title:r.title)));
 const place=r.document_evidence?.municipality?.value;
 const territory=place&&place!==r.province?`${place} (${r.province})`:r.province;
 c.append(el('p',r.entity,'entity-name'),infoRow('pin',territory,'location-strip'));
 const facts=el('div',null,'facts'),details=r.notice_details||{},rates=r.hourly_rates||[];
 const hourly=[...new Set(rates.map(x=>(x.kind==='massimo'?'fino a ':'')+money(x.amount)+'/ora'+(x.basis?' ('+x.basis+')':'')))];
 const totals=[...new Set([...(details.totals||[]).map(x=>money(x.amount)+'/incarico'),...(details.annual||[]).map(x=>money(x.amount)+'/anno')])];
 const calculated=(details.calculated_totals||[]).map(x=>(x.kind==='maximum'?'Max calcolato: ':'Calcolato: ')+money(x.amount));
 const pay=[...totals,...hourly,...calculated];if(pay.length)facts.append(infoRow('euro',pay.join(' · '),'pay-fact'));else facts.append(infoRow('euro','Compenso non rilevato'));
 const allocation=r.document_evidence?.positions;
 if(allocation?.source&&allocation.evidence&&Number.isInteger(allocation.value)&&allocation.value>0)
  facts.append(infoRow('building',allocation.value+(allocation.value===1?' posto / incarico':' posti / incarichi'),'positions-fact'));
 const contract=r.contract_type||details.contract_type;
 if(contract)facts.append(infoRow('building',contract));
 const durations=[...new Set([...(details.durations||[]).map(x=>x.hours+' ore'),...(details.months||[]).map(x=>x.months+' mesi'),...(details.weekly||[]).map(x=>(x.minimum?'Almeno ':'')+x.hours+' ore/settimana')])];
 if(details.compensation_conflicts?.length)facts.append(el('p','Compenso incoerente nel documento: '+details.compensation_conflicts.map(x=>money(x.declared)+' dichiarati / '+money(x.calculated)+' calcolati').join(' · '),'meta'));
 if(durations.length)facts.append(infoRow('clock',durations.join(' / ')));
 const unread=r.documents?.length?'Allegato pubblicato · lettura automatica non disponibile':'Manca una fonte consultabile per la scadenza';
 const time=details.deadline_time||((r.deadline_evidence||'').match(/\bore\s+(\d{1,2}[:.]\d{2})\b/i)||[])[1];
 facts.prepend(infoRow('calendar',pending?`Date discordanti: ${fmt(pending.earliest)} – ${fmt(pending.latest)} · ${pending.earliest<today()?"primo termine trascorso, verifica subito":"verifica entro la prima data"}`:r.deadline?'Scadenza: '+fmt(r.deadline)+(time?' ore '+time.replace('.',':'):'')+(Number.isFinite(remains)?(remains===0?' · oggi':remains===1?' · 1 giorno':' · '+remains+' giorni'):''):r.positions?.some(p=>p.deadline)?'Scadenze per incarico':r.status==='documento da acquisire'?unread:r.manual_review?.manual_outcome==='expired'?'Scaduto – verifica manuale, data esatta non disponibile':r.status==='storico da verificare'?'Documento datato – scadenza non verificata':'Scadenza da verificare','deadline-fact'));c.append(facts);
 if(r.verification_level==='official_listing')c.append(el('p','Profilo e termine dalla scheda ufficiale · allegato da consultare','meta'));
 const access=r.document_evidence?.external_access;
 if(access?.source&&access.evidence&&matchAccess[access.value]){
  facts.append(el('span',matchAccess[access.value],'access-label'));
 }
 const more=el('details',null,'notice-details'),sum=el('summary','Dettagli e documenti');more.append(sum);if(!r.positions?.length)more.append(assistantPanel(r,r,0));const evidence=el('details',null,'source-details');evidence.append(el('summary','Fonti e verifica'),el('p',r.title),el('p',r.match_reason||'Verifica il profilo richiesto nel documento.','meta'),el('p','Prima rilevazione: '+fmt(r.first_seen)+' · Ultima rilevazione: '+fmt(r.last_seen),'meta'));
 if(matches.length)evidence.append(renderMatches(r,matches));
 if(r.supervised_review){const review=r.supervised_review;for(const [key,label] of [['mandatory_requirements','Requisiti obbligatori'],['preferred_requirements','Requisiti preferenziali'],['scored_requirements','Titoli valutabili']])for(const value of review[key]||[])evidence.append(el('p',label+' · '+value,'meta'));evidence.append(link('Fonte verifica supervisionata',review.source));}
 if(r.manual_review)evidence.append(el('p','Verifica manuale del '+fmt(r.manual_review.reviewed_on)+' · '+r.manual_review.evidence,'meta'));
 if(r.protocol_evidence)evidence.append(el('p','Data di protocollo: '+fmt(r.protocol_evidence.value)+' (non è la scadenza)','meta'),link('Fonte protocollo',r.protocol_evidence.source));
 if(r.deadline_source&&r.deadline_evidence)evidence.append(el('p',r.deadline_evidence,'meta'),link('Fonte scadenza',r.deadline_source));
 if(r.deadline_review){
  const review=r.deadline_review;
  const reference=[review.section,review.page?'pagina '+review.page:null].filter(Boolean).join(', ');
  evidence.append(el('p',`Scadenza verificata sul documento · ${reference}`,'meta'),
   link('Pubblicazione ufficiale',review.publication_url));
 }
 for(const item of r.deadline_conflicts||[])evidence.append(el('p',fmt(item.date)+' · '+item.evidence,'meta'),link('Fonte della data',item.source));
 const validation=r.smart_validation;
 if(validation?.deadline_review_required)evidence.append(el('p','Scadenza da ricontrollare: estrazioni dello stesso documento discordanti.','meta'));
 if(validation?.deadline_recovered)evidence.append(el('p',`Scadenza recuperata da viste concordanti · pagina ${validation.deadline_recovered.page}`,'meta'));
 for(const item of validation?.audience_deadlines||[]){
  const audience=item.audience==='external'?'Esterni':'Interni / altri istituti';
  evidence.append(el('p',`${audience} · ${fmt(item.date)} ${item.time}${validation.audience_scope_verified?'':' · da verificare'}`,'meta'),link('Fonte della data',item.source));
 }
 for(const item of validation?.role_allocations||[]){
  evidence.append(el('p',`${item.role} · ${item.hours} ore dichiarate nella ripartizione${item.calculated_eur!=null?' · € '+item.calculated_eur.toLocaleString('it-IT')+' calcolati, non dichiarati':''}`, 'meta'),link('Fonte della ripartizione',item.source));
 }
 for(const item of validation?.access_list_logic||[])evidence.append(el('p',`Elenco requisiti · almeno ${item.value.minimum} (verificare i requisiti professionali specifici)`, 'meta'),link('Fonte dei requisiti',item.source));
 const evidenceLabels={profession:'Profilo riportato',degree:'Titolo di studio',register:'Iscrizione all’albo',specialization:'Specializzazione',eligibility:'Ammissibilità indicativa',external_access:'Accesso per esterni',academic_subject:'Insegnamento',activity:'Attività',positions:'Posti o incarichi',publication:'Data di pubblicazione',portal_publication:'Pubblicazione sul portale',municipality:'Comune',registration_seniority:'Anzianità Albo',vat_requirement:'Partita IVA',preferred_experience:'Esperienza preferenziale'};
 for(const [key,item] of Object.entries(r.document_evidence||{})){
  if(!evidenceLabels[key])continue;
  const accessLabels={allowed:'Aperto agli esterni',conditional:'Esterni ammessi a condizione',restricted:'Riservato al personale interno',conflict:'Clausole in conflitto'};
  const value=key.endsWith('publication')?fmt(item.value):key==='eligibility'?item.evidence:key==='external_access'?accessLabels[item.value]:item.value;
  evidence.append(el('p',evidenceLabels[key]+' · '+value,'meta'),link('Fonte '+evidenceLabels[key].toLowerCase(),item.source));
  if(key==='external_access'){
   evidence.append(el('p',item.evidence,'meta'));
   if(item.other_source)evidence.append(el('p',item.other_evidence,'meta'),link('Seconda clausola',item.other_source));
  }
 }
 const change=noticeOpportunities.amendment(r);
 if(change)evidence.append(el('p',updateDescription(change),'meta'));
 for(const update of r.amendment_history||(r.replaced_by?[r.replaced_by]:[])){
  evidence.append(link('Atto collegato · '+update.type,update.url));
  if(update.deadline_evidence)evidence.append(el('p',update.deadline_evidence,'meta'));
 }
 if(r.publication_year_hint)evidence.append(el('p','Anno indicativo del documento: '+r.publication_year_hint+' (non data di pubblicazione verificata)','meta'));
 if(rates.length||totals.length){evidence.append(el('p','Verificare il profilo e il trattamento fiscale degli importi indicati.','meta'));const sources=[...new Set([...rates,...(details.totals||[]),...(details.annual||[]),...(details.durations||[]),...(details.months||[]),...(details.weekly||[])].map(x=>x.source).filter(Boolean))];for(const [i,url] of sources.entries())evidence.append(link('Fonte dati '+(i+1),url))}
 for(const [i,url] of (r.documents||[]).entries())if(url!==r.url)evidence.append(link('Allegato '+(i+1),url));
 for(const [i,url] of (r.alternate_urls||[]).entries())evidence.append(link('Altra pubblicazione '+(i+1),url));
 if(r.positions?.length)more.append(renderPositions(r));
 else{const event=calendarButton(r,r,0);if(event)more.append(event);}
 const target=r.primary_document_url||r.url;
 const share=new URL('https://t.me/share/url');
 share.searchParams.set('url',target);
 share.searchParams.set('text',prettyTitle(r.title));
 evidence.append(link('Condividi su Telegram',share.href),renderFeedback(r));more.append(evidence);
 const action=link(/\.pdf(?:$|[?#])/i.test(target)?'Apri PDF originale':r.primary_document_url?'Apri documento originale':'Apri avviso ufficiale',target);
 action.classList.add('view-notice');
 const actions=el('div',null,'notice-actions');actions.append(action,more);c.append(actions);return c
}

function renderRelated(group,matches){
 const d=el('details',null,'notice related-card'),s=el('summary',null,'related-summary'),r=group[0];
 s.append(el('span',r.entity+' · '+r.province,'meta'),el('h3',prettyTitle(r.title)),el('span',group.length+' avvisi collegati · Apri per confrontarli','chip'));
 d.append(s);const list=el('div',null,'related-list');for(const item of group)list.append(renderNotice(item,matches(item)));d.append(list);return d
}

function renderFeedback(row){
 const panel=el('div',null,'notice-feedback');
 const label=el('label','Segnala questo avviso');
 const select=el('select');
 const defaultOption=el('option','Scegli il motivo');defaultOption.value='';select.append(defaultOption);
 for(const [key,text] of Object.entries(noticeFeedback.reasons)){
  const option=el('option',text);option.value=key;select.append(option);
 }
 const reason=noticeFeedback.reported(feedback,row);
 select.value=reason;label.append(select);panel.append(label);
 const save=el('button',reason?'Aggiorna segnalazione':'Segnala');save.type='button';
 const status=el('p',reason?'Segnalato su questo dispositivo · '+noticeFeedback.reasons[reason]:'','meta');
 status.setAttribute('role','status');
 const undo=el('button','Annulla segnalazione');undo.type='button';undo.hidden=!reason;
 save.disabled=!select.value;
 select.onchange=()=>{save.disabled=!select.value};
 function update(value){
  try{
   feedback=noticeFeedback.edit(localStorage,feedback,row,value);
  }catch{
   status.textContent='Impossibile salvare la segnalazione su questo dispositivo.';
   return;
  }
  render();
  const notice=document.getElementById('psico-notice-'+row.id);
  if(!notice)return;
  const group=notice.closest('.related-card');if(group)group.open=true;
  notice.querySelector('.notice-details').open=true;
  const updated=notice.querySelector('.notice-feedback [role=status]');
  updated.textContent=value?'Segnalato su questo dispositivo · '+noticeFeedback.reasons[value]:'Segnalazione annullata';
  updated.tabIndex=-1;updated.focus();
 }
 save.onclick=()=>update(select.value);undo.onclick=()=>update('');
 panel.append(save,undo,status);
 return panel;
}
