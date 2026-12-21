'use strict';

const assert=require('node:assert/strict');
const {test}=require('node:test');
const {amendment,calendar,unread,verifiedDeadline,institutionalLeadCurrent}=require('../site/opportunities.js');

const url='https://ente.example.it/bandi/32';
const base={id:'a',title:'Psicologo, centro famiglie',entity:'Comune',url,
 first_seen:'2026-12-09T08:13:00Z',deadline:'2026-12-11',deadline_source:url,
 deadline_evidence:'Scadenza 11 dicembre',validity_version:2,status:'scadenza rilevata'};
const today='2026-12-09',clock='16:00',now=Date.parse('2026-12-09T15:00:00Z');

test('exports verified Roman time and leaves an unknown hour as a date',()=>{
 const at={...base,notice_details:{deadline_time:'12:00'}};
 const file=calendar(at,at,0,today,clock,new Date(now));
 assert.match(file,/DTSTART;TZID=Europe\/Rome:20261211T120000/);
 assert.match(file,/DTSTAMP:20261209T150000Z/);
 assert.match(file,/SUMMARY:Scadenza candidatura · Psicologo\\, centro famiglie/);
 assert.match(calendar(base,base,0,today,clock,new Date(now)),/DTSTART;VALUE=DATE:20261211/);
 const long={...base,title:'è'.repeat(70)};
 assert.ok(calendar(long,long,0,today,clock,new Date(now)).split('\r\n').every(line=>Buffer.byteLength(line)<=75));
});

test('excludes expired, revoked, conflicting and internal-only positions from reminders',()=>{
 for(const patch of [{deadline:'2026-12-08'},{replaced_by:{type:'revoca'}},
                     {deadline_conflicts:[{date:'2026-12-12'}]},
                     {document_evidence:{external_access:{value:'restricted'}}}]){
  const row={...base,...patch};
  assert.equal(verifiedDeadline(row,row,today,clock),null);
 }
});

test('saved updates keep original and new evidence while aliases deduplicate read events',()=>{
 const next={...base,replaced_by:{type:'proroga',url:url+'/proroga',deadline:'2026-12-14',deadline_evidence:'Termine prorogato'}};
 const alias={...next,id:'b',alias_ids:['a']};
 const criteria={saved:()=>true,matched:()=>false,today,clock,now};
 const events=unread([next,alias],[],criteria);
 assert.equal(events.length,1);
 assert.equal(events[0].previous,'2026-12-11');
 assert.equal(events[0].next,'2026-12-14');
 assert.equal(events[0].source,url+'/proroga');
 assert.equal(unread([alias],events[0].keys,criteria).length,0);
 assert.equal(amendment({...next,replaced_by:{...next.replaced_by,deadline_evidence:null}}).next,null);
});

test('profile alerts respect the same position, confirmed eligibility and recency',()=>{
 const related={...base,source:url,notice_details:{deadline_time:'10:00'}};
 const internal={...related,title:'Altro profilo',document_evidence:{external_access:{value:'restricted'}}};
 const row={...base,positions:[related,internal]};
 const criteria={saved:()=>false,matched:(_,position)=>position.title===related.title,today,clock,now};
 const events=unread([row],[],criteria);
 assert.equal(events[0].hour,'10:00');
 assert.equal(unread([{...row,first_seen:'2026-11-29T10:00:00Z'}],[],criteria).length,0);
 assert.equal(unread([row],events[0].keys,criteria).length,0);
 assert.equal(unread([row],[],{...criteria,matched:(_,position)=>position===internal}).length,0);
});

test('archives only fully expired notices and preserves reopened or disputed deadlines',()=>{
 const {isExpiredNotice}=require('../site/opportunities.js');
 const late={...base,deadline:today,notice_details:{deadline_time:'12:00'}};
 assert.equal(isExpiredNotice(late,today,clock),true);
 assert.equal(isExpiredNotice({...late,notice_details:{}},today,clock),false);
 assert.equal(isExpiredNotice({...late,positions:[late,base]},today,clock),false);
 assert.equal(isExpiredNotice({...late,positions:[late,{...late,deadline:null}]},today,clock),false);
 assert.equal(isExpiredNotice({...late,replaced_by:{type:'riapertura'}},today,clock),false);
 assert.equal(isExpiredNotice({...late,deadline_conflicts:[{date:'2026-12-15'}]},today,clock),false);
});

test('AI review requires consulted documents and excludes candidates with elapsed dates',()=>{
 const {semanticReviewCurrent}=require('../site/opportunities.js');
 assert.equal(semanticReviewCurrent({},today,clock),false);
 assert.equal(semanticReviewCurrent({deadline_document_read:true},today,clock),true);
 assert.equal(semanticReviewCurrent({deadline_document_read:true,deadline:'2026-03-03'},today,clock),false);
 assert.equal(semanticReviewCurrent({deadline_document_read:true,
                    deadline_conflicts:[{date:'2026-03-03'},{date:'2026-03-04'}]},today,clock),false);
});

test('keeps 24:00 on the application day and exports local midnight in calendars',()=>{
 const midnight={...base, deadline:today, notice_details:{deadline_time:'24:00'}};
 assert.equal(verifiedDeadline(midnight,midnight,today,'23:59').hour,'24:00');
 assert.equal(verifiedDeadline(midnight,midnight,'2026-12-10','00:00'),null);
 assert.match(calendar(midnight,midnight,0,today,clock,new Date(now)),/DTSTART;TZID=Europe\/Rome:20261210T000000/);
});


test('SmartValidator discordance never creates a confirmed reminder or false expiry',()=>{
 const {isExpiredNotice}=require('../site/opportunities.js');
 const row={...base,deadline:'2026-12-01',status:'scaduto',smart_validation:{deadline_review_required:true}};
 assert.equal(isExpiredNotice(row,today,clock),false);
 const active={...base,smart_validation:{deadline_review_required:true}};
 assert.equal(verifiedDeadline(active,active,today,clock),null);
});

test('institutional leads expire separately from verified notices', () => {
 const lead={priority:1,deadline:'2026-12-18',deadline_time:'12:00',last_checked:'2026-12-17'};
 assert.equal(institutionalLeadCurrent(lead,'2026-12-18','11:59'),true);
 assert.equal(institutionalLeadCurrent(lead,'2026-12-18','12:01'),false);
 assert.equal(institutionalLeadCurrent({...lead,priority:2},'2026-12-18','11:59'),false);
 assert.equal(institutionalLeadCurrent({...lead,last_checked:'2026-12-16'},'2026-12-18','11:59'),false);
});

 test('current conflicting dates are visible but never verified or calendar-exportable',()=>{
 const {pendingDeadline}=require('../site/opportunities.js');
 const row={...base,status:'scadenze in conflitto',deadline:null,deadline_conflicts:[{date:'2026-12-11',source:url,evidence:'30 giorni'},{date:'2026-12-12',source:url+'/scheda',evidence:'Termine portale'}]};
 assert.deepEqual(pendingDeadline(row,row,today),{earliest:'2026-12-11',latest:'2026-12-12'});
 assert.equal(verifiedDeadline(row,row,today,clock),null);
 assert.equal(calendar(row,row,0,today,clock),'');
 assert.equal(pendingDeadline(row,row,'2026-12-12').latest,'2026-12-12');
 assert.equal(pendingDeadline(row,row,'2026-12-13'),null);
 for(const patch of [{status:'revocato'},{replaced_by:{type:'revoca'}},{document_evidence:{external_access:{value:'restricted'}}},{deadline_conflicts:[{date:'2026-12-12'}]}]){
  const altered={...row,...patch};assert.equal(pendingDeadline(altered,altered,today),null);
 }
 });
