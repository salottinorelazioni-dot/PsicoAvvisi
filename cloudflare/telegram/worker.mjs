// Single-owner, event-driven Telegram bot. No public admin or token-bearing URLs.
const SITE='https://salottinorelazioni-dot.github.io/PsicoAvvisi/';
const WORKFLOW='https://api.github.com/repos/salottinorelazioni-dot/PsicoAvvisi/actions/workflows/scan.yml';
const DEFAULT={province:'Tutte',sector:'Tutti',paused:false,reminders:true};
const LAZIO=['Lazio','Frosinone','Latina','Rieti','Roma','Viterbo'];
const PROVINCES=['Tutte','Avellino','Benevento','Caserta','Napoli','Salerno','Campania',...LAZIO];
const SECTORS=['Tutti','Scuole','Sanità','Enti pubblici','Ordine professionale','Terzo settore'];
const BUTTONS={'Bandi aperti':'/bandi','Nuovi bandi':'/nuovi','Scuole':'/scuole','Sanità':'/sanita',
 Napoli:'/napoli','Lazio (scuole)':'/lazio',Scadenze:'/scadenze','Nuova ricerca':'/cerca','Stato ricerca':'/stato',Impostazioni:'/impostazioni',Menu:'/start'};
const MENU={keyboard:[['Bandi aperti','Nuovi bandi'],['Scuole','Sanità'],['Napoli','Lazio (scuole)'],['Scadenze','Stato ricerca'],['Nuova ricerca','Impostazioni']],resize_keyboard:true,is_persistent:true};
const JSON_HEADERS={'Content-Type':'application/json','Cache-Control':'no-store'};
const json=(value,status=200)=>new Response(JSON.stringify(value),{status,headers:JSON_HEADERS});
const ok=()=>new Response('ok',{headers:{'Cache-Control':'no-store'}});
const clock= new Intl.DateTimeFormat('sv-SE',{timeZone:'Europe/Rome',year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hourCycle:'h23'});
function local(now){const parts=Object.fromEntries(clock.formatToParts(now).map(x=>[x.type,x.value]));return {day:parts.year+'-'+parts.month+'-'+parts.day,time:parts.hour+':'+parts.minute};}
function same(a,b){
 if(typeof a!=='string'||typeof b!=='string'||!b||a.length!==b.length)return false;
 let diff=0;for(let i=0;i<a.length;i++)diff|=a.charCodeAt(i)^b.charCodeAt(i);return diff===0;
}
function authorized(update,chat){
 const m=update?.message;
 return Number.isSafeInteger(update?.update_id)&&m?.chat?.type==='private'&&String(m.chat.id)===chat&&String(m.from?.id)===chat&&m.from?.is_bot!==true&&typeof m.text==='string'&&m.text.length<=200;
}
function validPrefs(p){
 return p&&Object.keys(p).length===4&&PROVINCES.includes(p.province)&&SECTORS.includes(p.sector)&&typeof p.paused==='boolean'&&typeof p.reminders==='boolean';
}
function publicURL(value){try{const u=new URL(value);return u.protocol==='https:'||u.protocol==='http:'?value:null;}catch{return null;}}
function settings(p){
 const keyboard=[];for(let i=0;i<PROVINCES.length;i+=2)keyboard.push(PROVINCES.slice(i,i+2).map(x=>'Provincia: '+x));
 keyboard.push(...(LAZIO.includes(p.province)?['Scuole']:SECTORS).map(x=>['Settore: '+x]),['Pausa notifiche','Riprendi notifiche'],['Promemoria sì','Promemoria no'],['Ripristina filtri','Menu']);
 return {text:'Notifiche: '+(p.paused?'in pausa':'attive')+'\nProvincia: '+p.province+'\nSettore: '+p.sector+'\nPromemoria: '+(p.reminders?'attivi':'disattivati')+'\nLazio: solo scuole. I filtri valgono per le notifiche automatiche.',keyboard:{keyboard,resize_keyboard:true}};
}
function commandOf(text){const c=(BUTTONS[text]||text).trim();return c.startsWith('/')?c.split(/\s/)[0].split('@')[0].toLowerCase():c;}
async function request(fetcher,url,options={}){
 const response=await fetcher(url,{...options,redirect:'manual',signal:AbortSignal.timeout(8000)});
 if(!response.ok)throw Error('remote failure');
 return response;
}
async function archive(fetcher){
 const response=await request(fetcher,SITE+'telegram-index.json?live='+Date.now(),{headers:{'Cache-Control':'no-cache'}});
 const d=await response.json();if(d.schema!==1||!Array.isArray(d.rows)||d.rows.length>10000)throw Error('archive unavailable');return d;
}
function listing(d,cmd,now){
 const {day,time}=local(now),end=new Date(Date.parse(day+'T00:00:00Z')+7*86400000).toISOString().slice(0,10);
 const rows=[];
 for(const row of d.rows){
  if(LAZIO.includes(row.province)&&row.sector!=='Scuole')continue;
  if(cmd==='/lazio'&&!LAZIO.includes(row.province))continue;
  if(cmd==='/scuole'&&row.sector!=='Scuole'||cmd==='/sanita'&&row.sector!=='Sanità'||cmd==='/napoli'&&row.province!=='Napoli')continue;
  const age=now.getTime()-Date.parse(row.first_seen);
  if(cmd==='/nuovi'&&!(age>=0&&age<=172800000))continue;
  const dates=row.dates.filter(([date,hour])=>date>day||date===day&&(!hour||hour>=time));
  if(!dates.length||cmd==='/scadenze'&&dates[0][0]>end||!publicURL(row.url))continue;
  rows.push({...row,date:dates[0][0],hour:dates[0][1]});
 }
 rows.sort((a,b)=>(a.date+' '+a.hour).localeCompare(b.date+' '+b.hour));
 if(!rows.length)return 'Nessun bando aperto con scadenza verificata per questa selezione.\n'+SITE;
 let out=rows.length+' bandi verificati (massimo 8 mostrati)';
 for(const row of rows.slice(0,8)){
  const part='\n\n'+row.title+'\n'+[row.province,row.entity].filter(Boolean).join(' · ')+'\nScadenza: '+row.date+(row.hour?' ore '+row.hour:'')+'\n'+row.url;
  if(out.length+part.length+SITE.length>3600)break;out+=part;
 }
 return out+'\n\nArchivio completo: '+SITE;
}
async function gh(fetcher,env,path,method='GET',body){
 const res=await request(fetcher,WORKFLOW+path,{method,headers:{Authorization:'Bearer '+env.GITHUB_ACTIONS_TOKEN,Accept:'application/vnd.github+json','User-Agent':'PsicoAvvisi-Telegram','X-GitHub-Api-Version':'2022-11-28','Content-Type':'application/json'},...(body?{body:JSON.stringify(body)}:{})});
 return res.status===204?null:res.json();
}
async function runs(fetcher,env){const d=await gh(fetcher,env,'/runs?branch=main&per_page=20');if(!Array.isArray(d?.workflow_runs))throw Error('runs unavailable');return d.workflow_runs;}
async function telegram(fetcher,env,method,payload){
 const res=await request(fetcher,'https://api.telegram.org/bot'+env.BOT_TOKEN+'/'+method,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
 const data=await res.json();if(data.ok!==true)throw Error('telegram unavailable');return data.result;
}
async function answer(text,storage,env,fetcher,now,messageDate){
 const cmd=commandOf(text);
 if(cmd==='/start'||cmd==='/aiuto')return {text:'Benvenuto in PsicoAvvisi! Usa il menu per consultare i bandi verificati, le scadenze o chiedere una nuova ricerca.\n'+SITE,keyboard:MENU};
 if(['/bandi','/nuovi','/scuole','/sanita','/napoli','/lazio','/scadenze'].includes(cmd))return {text:listing(await archive(fetcher),cmd,now),keyboard:MENU};
 if(cmd==='/stato'){
  const [d,rr]=await Promise.all([archive(fetcher),runs(fetcher,env)]);
  const last=new Date(d.last_scan||'invalid');const stamp=Number.isFinite(last.getTime())?local(last):null;
  return {text:(rr.some(r=>r.status!=='completed')?'Scansione o pubblicazione in corso.':'Nessuna scansione o pubblicazione in corso.')+'\nUltima scansione pubblicata: '+(stamp?stamp.day+' '+stamp.time:'non disponibile'),keyboard:MENU};
 }
 if(cmd==='/cerca'){
  if(!Number.isInteger(messageDate)||now.getTime()/1000-messageDate>1800||messageDate>now.getTime()/1000)return {text:'Richiesta non recente. Premi di nuovo Nuova ricerca.',keyboard:MENU};
  const rr=await runs(fetcher,env);
  if(rr.some(r=>r.status!=='completed'))return {text:'Una scansione o pubblicazione è già in corso.',keyboard:MENU};
  if(rr.some(r=>r.event==='workflow_dispatch'&&now.getTime()-Date.parse(r.created_at)<900000))return {text:'Una richiesta manuale è stata registrata negli ultimi 15 minuti.',keyboard:MENU};
  const claimed=await storage.transaction(async tx=>{const last=await tx.get('lastDispatch')||0;if(now.getTime()-last<900000)return false;await tx.put('lastDispatch',now.getTime());return true;});
  if(!claimed)return {text:'Richiesta già registrata negli ultimi 15 minuti.',keyboard:MENU};
  await gh(fetcher,env,'/dispatches','POST',{ref:'main',inputs:{mode:'force_scan'}});
  return {text:'Nuova ricerca richiesta a GitHub. I risultati arriveranno dopo la pubblicazione.',keyboard:MENU};
 }
 if(cmd==='/impostazioni'||cmd==='Ripristina filtri'||cmd.startsWith('Provincia: ')||cmd.startsWith('Settore: ')||['Pausa notifiche','Riprendi notifiche','Promemoria sì','Promemoria no'].includes(cmd)){
  const p=await storage.get('prefs');if(!validPrefs(p))throw Error('prefs unavailable');
  if(cmd==='/impostazioni')return settings(p);
  const updated={...p};
  if(cmd==='Ripristina filtri')Object.assign(updated,DEFAULT);
  else if(cmd.startsWith('Provincia: ')&&PROVINCES.includes(cmd.slice(11))){updated.province=cmd.slice(11);if(LAZIO.includes(updated.province))updated.sector='Scuole';}
  else if(cmd.startsWith('Settore: ')&&SECTORS.includes(cmd.slice(9))){if(LAZIO.includes(updated.province)&&cmd.slice(9)!=='Scuole')return settings(p);updated.sector=cmd.slice(9);}
  else if(cmd==='Pausa notifiche')updated.paused=true;
  else if(cmd==='Riprendi notifiche')updated.paused=false;
  else if(cmd==='Promemoria sì')updated.reminders=true;
  else if(cmd==='Promemoria no')updated.reminders=false;
  else return {text:'Filtro non riconosciuto.',keyboard:MENU};
  await storage.put('prefs',updated);return settings(updated);
 }
 return {text:'Comando non riconosciuto. Usa il menu.',keyboard:MENU};
}
export class TelegramState {
 constructor(ctx,env){this.storage=ctx.storage;this.env=env;this.fetcher=(...args)=>globalThis.fetch(...args);}
 async fetch(req){
  const path=new URL(req.url).pathname,env=this.env,s=this.storage;
  try{
   if(path==='/admin/preferences'&&req.method==='GET'){
    const p=await s.get('prefs');return validPrefs(p)?json(p):json({error:'not initialized'},409);
   }
   if(path==='/admin/import'&&req.method==='POST'){
    const p=await req.json();if(!validPrefs(p))return json({error:'invalid'},400);
    await s.put('prefs',p);
    return json({ready:true});
   }
   if(path==='/admin/health'&&req.method==='GET'){
    if(!validPrefs(await s.get('prefs')))return json({ready:false},409);
    const results=await Promise.allSettled([archive(this.fetcher),runs(this.fetcher,env),telegram(this.fetcher,env,'getMe',{}),telegram(this.fetcher,env,'getChat',{chat_id:env.CHAT_ID})]);
    const [d,rr,bot,chat]=results.map(x=>x.status==='fulfilled'?x.value:null);
    const checks={archive:Array.isArray(d?.rows),github:Array.isArray(rr),bot:bot?.is_bot===true,chat:String(chat?.id)===env.CHAT_ID&&chat?.type==='private'};
    return Object.values(checks).every(Boolean)?json({ready:true}):json({ready:false,checks},503);
   }
   if(path!=='/telegram'||req.method!=='POST')return json({error:'not found'},404);
   const update=await req.json();
   if(!authorized(update,env.CHAT_ID))return ok();
   // Record before performing effects; retries cannot dispatch the same update twice.
   const claimed=await s.transaction(async tx=>{
    const seen=await tx.get('seen')||[];
    if(seen.includes(update.update_id))return false;
    await tx.put('seen',[...seen.slice(-255),update.update_id]);return true;
   });
   if(!claimed)return ok();
   let response;try{response=await answer(update.message.text.trim(),s,env,this.fetcher,new Date(),update.message.date);}
   catch{response={text:'Operazione non confermata. Controlla lo stato prima di riprovare.',keyboard:MENU};}
   // Do not retry an uncertain send or scan; report only generic failure externally.
   try{await telegram(this.fetcher,env,'sendMessage',{chat_id:env.CHAT_ID,text:response.text.slice(0,3900),reply_markup:response.keyboard,link_preview_options:{is_disabled:true}});}catch{}
   return ok();
  }catch{return json({error:'unavailable'},503);}
 }
}
export default {async fetch(req,env){
 const path=new URL(req.url).pathname;
 if(path==='/telegram'){
  if(req.method!=='POST'||!same(req.headers.get('X-Telegram-Bot-Api-Secret-Token'),env.WEBHOOK_SECRET))return new Response('forbidden',{status:403});
 }else if(['/admin/import','/admin/preferences','/admin/health'].includes(path)){
  if(!same(req.headers.get('Authorization'),'Bearer '+env.CONTROL_SECRET)||!env.CONTROL_SECRET)return new Response('forbidden',{status:403});
 }else return new Response('not found',{status:404});
 if(req.method==='POST'){
  const body=await req.text();if(body.length>32768)return new Response('too large',{status:413});
  req=new Request(req.url,{method:'POST',headers:{'Content-Type':'application/json'},body});
 }
 return env.BOT_STATE.get(env.BOT_STATE.idFromName('owner-v1')).fetch(req);
}};
export {authorized,listing,validPrefs,commandOf,answer,local,request};
