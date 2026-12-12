'use strict';
const manualScan=(()=>{
 const api='https://api.github.com/repos/salottinorelazioni-dot/PsicoAvvisi/actions';
 const workflow=api+'/workflows/scan.yml';
 const validToken=value=>typeof value==='string'&&/^github_pat_[A-Za-z0-9_]{20,250}$/.test(value);
 const validId=value=>Number.isSafeInteger(value)&&value>0;
 class ScanError extends Error{constructor(message,status=0){super(message);this.status=status;}}
 async function request(fetcher,url,token,method='GET',body){
  const options={method,headers:{Accept:'application/vnd.github+json','X-GitHub-Api-Version':'2026-03-10',Authorization:'Bearer '+token},
   credentials:'omit',cache:'no-store',redirect:'error',referrerPolicy:'no-referrer'};
  if(body){options.headers['Content-Type']='application/json';options.body=JSON.stringify(body);}
  let response;
  try{response=await fetcher(url,options);}catch{throw new ScanError(method==='POST'?
   'Esito non confermato. Controlla se la ricerca è in corso prima di riprovare.':'GitHub non raggiungibile. Riprova.');}
  if(!response.ok){
   const messages={401:'Autorizzazione scaduta o non valida.',403:'Permessi GitHub insufficienti o limite API raggiunto.',404:'Repository o workflow non accessibile con questo token.',422:'GitHub ha rifiutato i parametri della ricerca.',429:'Limite richieste GitHub raggiunto.'};
   throw new ScanError(messages[response.status]||'GitHub non ha confermato la richiesta. Controlla prima di riprovare.',response.status);
  }
  return response;
 }
 async function start(fetcher,token){
  if(!validToken(token))throw new ScanError('Inserisci un token fine-grained GitHub valido.');
  const listing=await request(fetcher,workflow+'/runs?branch=main&per_page=30',token);
  const runs=await listing.json();
  if(!Array.isArray(runs.workflow_runs))throw new ScanError('Impossibile verificare le scansioni in corso.');
  const active=runs.workflow_runs.find(r=>r.status&&r.status!=='completed'&&validId(r.id));
  if(active)return {state:'busy',id:active.id};
  const response=await request(fetcher,workflow+'/dispatches',token,'POST',{ref:'main',inputs:{mode:'force_scan'}});
  if(response.status===204)return {state:'accepted',id:null};
  if(response.status!==200)throw new ScanError('GitHub non ha restituito una conferma riconosciuta.');
  let payload={};try{payload=await response.json();}catch{}
  return {state:'accepted',id:validId(payload.workflow_run_id)?payload.workflow_run_id:null};
 }
 async function status(fetcher,token,id){
  if(!validId(id))throw new ScanError('Identificativo ricerca non valido.');
  const response=await request(fetcher,api+'/runs/'+id,token);
  const run=await response.json();
  if(run.id!==id)throw new ScanError('Risposta GitHub non riconosciuta.');
  return {status:run.status,conclusion:run.conclusion};
 }
 function init(){
  const $=id=>document.getElementById(id);
  const button=$('manual-scan'),dialog=$('scan-auth-dialog'),input=$('scan-token'),help=$('scan-help');
  if(!button||!dialog)return;
  // No persistent credential: not in localStorage, sessionStorage, cookies,
  // URLs, logs or service-worker cache. Only the current JS page holds it.
  let token='',busy=false,runId=null,watch=null,launch=false,cooldown=null;
  const message=text=>{help.textContent=text;};
  const disconnected=()=>{$('scan-disconnect').hidden=!token;};
  function clear(){token='';input.value='';disconnected();if(watch){clearTimeout(watch);watch=null;}runId=null;busy=false;button.disabled=false;}
  function configure(andLaunch){
   launch=andLaunch;$('scan-auth-error').textContent='';input.value='';
   $('scan-auth-submit').textContent=andLaunch?'Autorizza e avvia':'Autorizza';
   dialog.showModal();input.focus();
  }
  function unlock(){busy=false;button.disabled=false;}
  function waitForRun(id){
   runId=id;
   const check=async()=>{
    if(!token||runId!==id)return;
    try{
     const run=await status(window.fetch.bind(window),token,id);
     if(runId!==id)return;
     if(run.status==='completed'){
      runId=null;unlock();
      if(run.conclusion==='success'){
       message('Ricerca completata. Aggiorna i risultati.');
       $('scan-reload').hidden=false;
      }else message('La ricerca è terminata senza successo. Puoi riprovare.');
     }else{
      message(run.status==='queued'||run.status==='pending'?'Ricerca in coda su GitHub.':'Ricerca in corso su GitHub.');
      watch=setTimeout(check,90000);
     }
    }catch(error){runId=null;unlock();message('Controllo dello stato non disponibile. La ricerca potrebbe essere ancora in corso.');}
   };
   watch=setTimeout(check,5000);
  }
  async function dispatch(){
   if(busy)return;
   if(!token){configure(true);return;}
   busy=true;button.disabled=true;$('scan-reload').hidden=true;message('Invio richiesta a GitHub…');
   try{
    const result=await start(window.fetch.bind(window),token);
    if(result.state==='busy')message('Una ricerca o pubblicazione è già in corso.');
    else message('Nuova ricerca richiesta a GitHub.');
    if(result.id)waitForRun(result.id);
    else { $('scan-reload').hidden=false;cooldown=setTimeout(unlock,60000); }
   }catch(error){
    unlock();message(error.message||'Richiesta non confermata.');
    if(error.status===401||error.status===403||error.status===404){token='';disconnected();}
   }
  }
  button.addEventListener('click',dispatch);
  $('scan-auth-settings').addEventListener('click',()=>configure(false));
  $('scan-disconnect').addEventListener('click',()=>{if(cooldown)clearTimeout(cooldown);clear();message('Autorizzazione rimossa.');});
  $('scan-auth-cancel').addEventListener('click',()=>dialog.close());
  dialog.addEventListener('close',()=>{input.value='';$('scan-auth-error').textContent='';});
  $('scan-auth-form').addEventListener('submit',event=>{
   event.preventDefault();
   const value=input.value.trim();
   if(!validToken(value)){$('scan-auth-error').textContent='Usa un token personale fine-grained (github_pat_…).';return;}
   token=value;input.value='';disconnected();dialog.close();
   if(launch)dispatch();else message('Autorizzazione inserita per questa pagina. Premi Nuova ricerca.');
  });
  $('scan-reload').addEventListener('click',async()=>{
   const reload=$('scan-reload');reload.disabled=true;
   try{await refreshArchive();message('Archivio ricaricato.');reload.hidden=true;}
   catch{message('Archivio non ancora disponibile. Riprova.');}
   finally{reload.disabled=false;}
  });
 }
 return {start,status,validToken,init};
})();
if(typeof module!=='undefined'&&module.exports)module.exports=manualScan;
if(typeof document!=='undefined')manualScan.init();
