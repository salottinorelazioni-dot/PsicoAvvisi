'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const {start,status,validToken}=require('../site/manual-scan.js');
const fake='github_pat_'+'x'.repeat(40);
const response=(code,data)=>({ok:code>=200&&code<300,status:code,json:async()=>data});
test('one direct POST with fixed repository, main and force_scan',async()=>{
 const calls=[];
 const fetcher=async(url,options)=>{calls.push({url,options});return calls.length===1?response(200,{workflow_runs:[]}):response(200,{workflow_run_id:42});};
 assert.deepEqual(await start(fetcher,fake),{state:'accepted',id:42});
 assert.equal(calls.length,2);
 assert.equal(calls[1].url,'https://api.github.com/repos/salottinorelazioni-dot/PsicoAvvisi/actions/workflows/scan.yml/dispatches');
 assert.equal(calls[1].options.method,'POST');
 assert.deepEqual(JSON.parse(calls[1].options.body),{ref:'main',inputs:{mode:'force_scan'}});
 assert.equal(calls[1].options.headers.Authorization,'Bearer '+fake);
 assert.equal(calls[1].options.credentials,'omit');
 assert.equal(calls[1].options.redirect,'error');
});
test('no dispatch while a run is active',async()=>{
 let count=0;assert.deepEqual(await start(async()=>{count++;return response(200,{workflow_runs:[{id:12,status:'queued'}]});},fake),{state:'busy',id:12});
 assert.equal(count,1);
});
test('invalid token rejected before network',async()=>{
 assert.equal(validToken('ghp_test'),false);
 await assert.rejects(start(()=>assert.fail('network'),'bad'),/fine-grained/);
});
test('handles legacy accepted response without claiming run id',async()=>{
 let n=0;assert.deepEqual(await start(async()=>++n===1?response(200,{workflow_runs:[]}):response(204),fake),{state:'accepted',id:null});
});
test('denial and uncertain connection do not retry dispatch',async()=>{
 let n=0;await assert.rejects(start(async()=>++n===1?response(200,{workflow_runs:[]}):response(403),fake),/insufficienti/);assert.equal(n,2);
 n=0;await assert.rejects(start(async()=>{if(++n===1)return response(200,{workflow_runs:[]});throw Error('offline');},fake),/Esito non confermato/);assert.equal(n,2);
});
test('poll only exact numeric run id',async()=>{
 assert.deepEqual(await status(async(url)=>{assert.match(url,/\/actions\/runs\/42$/);return response(200,{id:42,status:'completed',conclusion:'success'});},fake,42),{status:'completed',conclusion:'success'});
 await assert.rejects(status(()=>assert.fail('network'),fake,'https://other.invalid'),/non valido/);
});
