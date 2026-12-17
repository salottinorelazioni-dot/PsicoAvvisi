import test from 'node:test';
import assert from 'node:assert/strict';
import {run} from './worker.mjs';
const a = '13,17 6-8 * * *', b = '13,17 6-8 * * *';
const env = {GITHUB_ACTIONS_TOKEN:'test-token'};
const check = (stamp, cron, fetcher, delta = 50) => {
  const t = Date.parse(stamp);
  return run({scheduledTime:t,cron}, env, fetcher, t+delta);
};
test('valid Rome slots in winter and summer dispatch non-forced scan',async()=>{
  for (const [stamp,cron] of [['2026-12-16T07:13:00Z',a],['2026-12-16T08:17:00Z',b],
                             ['2027-07-14T06:13:00Z',a],['2027-07-14T07:17:00Z',b]]) {
    let calls=0;
    assert.equal(await check(stamp,cron,async(url,params)=>{
      if (++calls===1) return Response.json({last_scan:'2026-12-13T03:00:00Z'});
      assert.match(url,/\/scan\.yml\/dispatches$/);
      assert.equal(params.headers.Authorization,'Bearer test-token');
      assert.deepEqual(JSON.parse(params.body),{ref:'main',inputs:{mode:'scheduled_scan'}});
      return new Response(null,{status:204});
    }),'dispatched');
    assert.equal(calls,2);
  }
});
test('wrong DST slots and late events make no request',async()=>{
  const unexpected=()=>assert.fail('unexpected request');
  assert.equal(await check('2026-12-16T06:13:00Z',a,unexpected),'skip_dst');
  assert.equal(await check('2027-07-14T08:17:00Z',b,unexpected),'skip_dst');
  assert.equal(await check('2026-12-16T07:13:00Z',a,unexpected,301000),'skip_outside_window');
});
test('fallback skips already published Lazio-inclusive catalogue',async()=>{
  assert.equal(await check('2026-12-16T08:17:00Z',b,async(url)=>{
    assert.match(url,/coverage\.json/);
    return Response.json({last_scan:'2026-12-16T07:13:00Z',school_regions:{Lazio:{scanned:1261}}});
  }),'skip_fresh');
});
test('unavailable Pages uses guarded CI, and dispatch failures surface',async()=>{
  let calls=0;
  await assert.rejects(check('2026-12-16T08:17:00Z',b,async()=>{
    return new Response(null,{status:++calls===1?503:403});
  }),/HTTP 403/);
  assert.equal(calls,2);
});

test('valid local time does not depend on cron text formatting',async()=>{
  assert.equal(await check('2026-12-17T07:13:00Z','13,17 6,7,8 * * *',async()=>{
    return Response.json({last_scan:'2026-12-17T07:00:00Z',school_regions:{Lazio:{scanned:1}}});
  }),'skip_fresh');
});

test('never follows redirect responses or forwards GitHub credentials',async()=>{
  let calls=0;
  await assert.rejects(check('2026-12-17T07:13:00Z',a,async(url,params)=>{
    assert.equal(params.redirect,'manual');
    if (++calls===1) {
      assert.match(url,/coverage\.json/);
      assert.equal(params.headers?.Authorization,undefined);
    } else {
      assert.match(url,/^https:\/\/api\.github\.com\//);
      assert.equal(params.headers.Authorization,'Bearer test-token');
    }
    return new Response(null,{status:307,headers:{Location:'https://example.invalid/'}});
  }),/HTTP 307/);
  assert.equal(calls,2);
});
