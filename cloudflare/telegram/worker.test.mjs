import test from 'node:test';
import assert from 'node:assert/strict';
import worker,{TelegramState,listing,authorized,answer} from './worker.mjs';
const prefs={province:'Tutte',sector:'Tutti',paused:false,reminders:true};
const env={BOT_TOKEN:'fake',CHAT_ID:'123',WEBHOOK_SECRET:'webhook-fake',CONTROL_SECRET:'control-fake',GITHUB_ACTIONS_TOKEN:'fake-pat'};
const now=new Date('2026-12-13T10:00:00Z');
const data={schema:1,last_scan:now.toISOString(),rows:[{title:'Psicologo',province:'Napoli',sector:'Scuole',entity:'Scuola',url:'https://example.edu.it/bando',first_seen:now.toISOString(),dates:[['2026-12-15','']]}]};
function store(initial={}){
 const m=new Map(Object.entries(initial));const s={async get(k){return m.get(k)},async put(k,v){m.set(k,v)},async transaction(fn){return fn(s)}};return s;
}
function update(id=1,text='/start',chat=123){return {update_id:id,message:{text,date:Math.floor(Date.now()/1000),chat:{id:chat,type:'private'},from:{id:chat,is_bot:false}}};}
function req(u){return new Request('https://worker.test/telegram',{method:'POST',headers:{'X-Telegram-Bot-Api-Secret-Token':env.WEBHOOK_SECRET},body:JSON.stringify(u)});}
test('gateway rejects wrong secret without touching storage',async()=>{
 const stub={...env,BOT_STATE:{get(){assert.fail('unauthorized storage access')}}};
 assert.equal((await worker.fetch(new Request('https://worker.test/telegram',{method:'POST',body:'{}'}),stub)).status,403);
 assert.equal((await worker.fetch(new Request('https://worker.test/admin/preferences'),stub)).status,403);
});
test('only owner and deduplicated updates deliver replies',async()=>{
 const s=store({prefs});const obj=new TelegramState({storage:s},env);let sends=0;
 obj.fetcher=async(url,opt)=>{assert.match(url,/\/sendMessage$/);assert.equal(JSON.parse(opt.body).chat_id,'123');sends++;return Response.json({ok:true,result:{message_id:1}})};
 assert.equal((await obj.fetch(req(update(1,'/start',124)))).status,200);
 await obj.fetch(req(update()));await obj.fetch(req(update()));
 assert.equal(sends,1);assert.equal(authorized(update(5,'/cerca',124),'123'),false);
});
test('listing filters documented open dates, date in Rome, sector and deadline',()=>{
 const rows=[...data.rows,{...data.rows[0],title:'Scaduto',dates:[['2026-12-13','10:00']]},{...data.rows[0],title:'Sanitario',sector:'Sanità'}];
 const out=listing({...data,rows},'/scuole',now);
 assert.match(out,/Psicologo/);assert.doesNotMatch(out,/Scaduto|Sanitario/);
});
test('preferences update in one state store',async()=>{
 const s=store({prefs});const noNetwork=()=>assert.fail('unexpected network');
 await answer('Provincia: Napoli',s,env,noNetwork,now,0);
 await answer('Pausa notifiche',s,env,noNetwork,now,0);
 assert.deepEqual(await s.get('prefs'),{...prefs,province:'Napoli',paused:true});
});
test('scan dispatch fixed to force_scan and cooldown protected',async()=>{
 const s=store({prefs});let dispatch=0;
 const mock=async(url,opt)=>{
  if(url.includes('/runs?'))return Response.json({workflow_runs:[]});
  assert.match(url,/\/dispatches$/);assert.equal(opt.method,'POST');assert.deepEqual(JSON.parse(opt.body),{ref:'main',inputs:{mode:'force_scan'}});
  dispatch++;return new Response(null,{status:204});
 };
 const date=Math.floor(now.getTime()/1000);
 assert.match((await answer('/cerca',s,env,mock,now,date)).text,/richiesta a GitHub/);
 assert.match((await answer('/cerca',s,env,mock,now,date)).text,/già registrata/);
 assert.equal(dispatch,1);
});
test('stale or ongoing scan never dispatches',async()=>{
 const s=store({prefs});const date=Math.floor(now.getTime()/1000);
 assert.match((await answer('/cerca',s,env,()=>assert.fail(),now,date-1801)).text,/non recente/);
 assert.match((await answer('/cerca',s,env,async()=>Response.json({workflow_runs:[{status:'queued'}]}),now,date)).text,/già in corso/);
});

test('outbound requests use supported manual redirect and reject redirects without forwarding credentials',async()=>{
 const {request}=await import('./worker.mjs');
 let calls=0;
 const remote=async (url,options)=>{
  calls++;assert.equal(options.redirect,'manual');
  return new Response(null,{status:302,headers:{Location:'https://example.invalid/'}});
 };
 await assert.rejects(request(remote,'https://api.github.com/',{headers:{Authorization:'Bearer fake'}}),/remote failure/);
 assert.equal(calls,1);
});

test('Lazio shortcut lists school notices only; province preferences preserve existing settings',async()=>{
 const rows=[...data.rows,{...data.rows[0],title:'Roma scuola',province:'Roma'},{...data.rows[0],title:'Latina scuola',province:'Latina'},{...data.rows[0],title:'Roma sanità',province:'Roma',sector:'Sanità'}];
 const out=listing({...data,rows},'/lazio',now);
 assert.match(out,/Roma scuola/);assert.match(out,/Latina scuola/);assert.doesNotMatch(out,/Roma sanità|Napoli/);
 const s=store({prefs:{...prefs,sector:'Sanità',paused:true}});
 const noNetwork=()=>assert.fail('unexpected network');
 const menu=await answer('/start',s,env,noNetwork,now,0);
 assert.ok(menu.keyboard.keyboard.flat().includes('Lazio (scuole)'));
 const settings=await answer('/impostazioni',s,env,noNetwork,now,0);
 for(const p of ['Lazio','Roma','Frosinone','Latina','Rieti','Viterbo'])assert.ok(settings.keyboard.keyboard.flat().includes('Provincia: '+p));
 await answer('Provincia: Lazio',s,env,noNetwork,now,0);
 assert.deepEqual(await s.get('prefs'),{...prefs,province:'Lazio',sector:'Scuole',paused:true});
 await answer('Settore: Sanità',s,env,noNetwork,now,0);
 assert.equal((await s.get('prefs')).sector,'Scuole');
 await answer('Provincia: Viterbo',s,env,noNetwork,now,0);
 assert.equal((await s.get('prefs')).province,'Viterbo');
});
