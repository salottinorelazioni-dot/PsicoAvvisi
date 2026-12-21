'use strict';

const noticeOpportunities = (() => {
 const datePattern=/^\d{4}-\d{2}-\d{2}$/;
 const hourPattern=/^(?:(?:[01]\d|2[0-3]):[0-5]\d|24:00)$/;
 const updates=new Set(['proroga','revoca','annullamento','riapertura','rettifica']);
 const remote=value=>{
  try{
   const url=new URL(value);
   return ['https:','http:'].includes(url.protocol)&&!url.username&&!url.password?url.href:'';
  }catch{return '';}
 };
 function deadlinePassed(entry,today,clock){
  const date=entry.deadline,hour=entry.notice_details?.deadline_time;
  return datePattern.test(date||'')&&(date<today||(date===today&&hourPattern.test(hour||'')&&hour<clock));
 }
 function isExpiredNotice(row,today,clock){
  if(row.smart_validation?.deadline_review_required&&!row.replaced_by&&!row.portal_status)return false;
  if(row.status==='scaduto')return true;
  if(row.replaced_by||row.portal_status||row.deadline_conflicts?.length)return false;
  const positions=row.positions?.length?row.positions:[row];
  return positions.every(position=>!position.deadline_conflicts?.length&&deadlinePassed(position,today,clock));
 }
 function institutionalLeadCurrent(lead,today,clock){
  if(![0,1].includes(lead.priority)||!datePattern.test(lead.deadline||'')||!datePattern.test(lead.last_checked||''))return false;
  const age=(Date.parse(today)-Date.parse(lead.last_checked))/86400000;
  return age>=0&&age<=1&&!deadlinePassed({deadline:lead.deadline,notice_details:{deadline_time:lead.deadline_time}},today,clock);
 }
 function semanticReviewCurrent(review,today,clock){
  if(review.deadline_document_read!==true||deadlinePassed(review,today,clock))return false;
  return !review.deadline_conflicts?.length||review.deadline_conflicts.some(item=>!deadlinePassed({deadline:item.date},today,clock));
 }
 // A conflicting date is not a verified deadline. Surface only current,
 // actionable conflicts whose latest documented date has not passed.
 function pendingDeadline(row,position,today){
  if(row.replaced_by||row.portal_status||['scaduto','revocato','chiuso','sospeso','annullato','riservato agli interni','storico da verificare'].includes(row.status)||
     position.document_evidence?.external_access?.value==='restricted'||row.document_evidence?.external_access?.value==='restricted')return null;
  const conflicts=position.deadline_conflicts?.length?position.deadline_conflicts:row.deadline_conflicts;
  if(!Array.isArray(conflicts)||conflicts.some(x=>!x||!datePattern.test(x.date||'')||!Number.isFinite(Date.parse(x.date))||new Date(x.date).toISOString().slice(0,10)!==x.date||!remote(x.source)||!x.evidence))return null;
  const dates=[...new Set(conflicts.map(x=>x.date))].sort();
  if(dates.length<2||dates.at(-1)<today)return null;
  return {earliest:dates[0],latest:dates.at(-1)};
 }
 function verifiedDeadline(row,position,today,clock){
  const date=position.deadline,hour=position.notice_details?.deadline_time||'';
  const source=remote(position.deadline_source||position.source);
  if(row.validity_version!==2||row.status!=='scadenza rilevata'||row.replaced_by||row.smart_validation?.deadline_review_required||position.smart_validation?.deadline_review_required||
     !source||!position.deadline_evidence||position.deadline_conflicts?.length||
     !datePattern.test(date||'')||date<today||(hour&&!hourPattern.test(hour))||
     (date===today&&hour&&hour<clock)||
     position.document_evidence?.external_access?.value==='restricted')return null;
  return {date,hour,source};
 }
 const escapeText=value=>String(value??'').replace(/\\/g,'\\\\').replace(/\r\n|\r|\n/g,'\\n').replace(/[,;]/g,'\\$&');
 function fold(line){
  const encoder=new TextEncoder();
  let length=0,result='';
  for(const char of line){
   const bytes=encoder.encode(char).length;
   if(length+bytes>75){result+='\r\n ';length=1;}
   result+=char;
   length+=bytes;
  }
  return result;
 }
 const compactDate=value=>value.replace(/-/g,'');
 const timezone=['BEGIN:VTIMEZONE','TZID:Europe/Rome','BEGIN:DAYLIGHT',
  'DTSTART:19810329T020000','RRULE:FREQ=YEARLY;BYMONTH=3;BYDAY=-1SU',
  'TZOFFSETFROM:+0100','TZOFFSETTO:+0200','END:DAYLIGHT','BEGIN:STANDARD',
  'DTSTART:19961027T030000','RRULE:FREQ=YEARLY;BYMONTH=10;BYDAY=-1SU',
  'TZOFFSETFROM:+0200','TZOFFSETTO:+0100','END:STANDARD','END:VTIMEZONE'];
 function calendar(row,position,index,today,clock,now=new Date(),reminderDays=0){
  const term=verifiedDeadline(row,position,today,clock);
  if(!term)return '';
  let day=compactDate(term.date);
  let hour=term.hour;
  if(hour==='24:00'){
   const followingDay=new Date(term.date+'T00:00:00Z');
   followingDay.setUTCDate(followingDay.getUTCDate()+1);
   day=compactDate(followingDay.toISOString().slice(0,10));
   hour='00:00';
  }
  const start=hour?`DTSTART;TZID=Europe/Rome:${day}T${hour.replace(':','')}00`:`DTSTART;VALUE=DATE:${day}`;
  return ['BEGIN:VCALENDAR','VERSION:2.0','PRODID:-//PsicoAvvisi//Scadenze//IT','CALSCALE:GREGORIAN',
          ...(term.hour?timezone:[]),'BEGIN:VEVENT',
          'UID:'+escapeText(row.id+'-'+index+'@psicoavvisi'),
          'DTSTAMP:'+now.toISOString().replace(/[-:]|\.\d{3}/g,''),start,
          'SUMMARY:'+escapeText('Scadenza candidatura · '+position.title),
          'DESCRIPTION:'+escapeText([row.entity,position.deadline_evidence].filter(Boolean).join('\n')),
          'URL:'+term.source,...([1,3].includes(reminderDays)?['BEGIN:VALARM','ACTION:DISPLAY','TRIGGER:-P'+reminderDays+'D','DESCRIPTION:Controlla la scadenza sul documento ufficiale','END:VALARM']:[]),'END:VEVENT','END:VCALENDAR',''].map(fold).join('\r\n');
 }
 function amendment(row){
  const change=row.replaced_by;
  const source=remote(change?.url);
  if(!source||!updates.has(change.type))return null;
  const next=change.deadline_evidence&&datePattern.test(change.deadline||'')?change.deadline:null;
  const previous=row.deadline_source&&row.deadline_evidence&&datePattern.test(row.deadline||'')?row.deadline:null;
  return {kind:change.type,source,next,previous,quote:change.deadline_evidence};
 }
 function unread(rows,seen,{saved,matched,today,clock,now=Date.now()}){
  const registered=new Set(seen);
  const events=[];
  for(const row of rows){
   const change=saved(row)?amendment(row):null;
   const mark=Date.parse(row.first_seen);
   const term=mark<=now&&mark>=now-7*86400000
    ?(row.positions?.length?row.positions:[row]).filter(position=>matched(row,position))
      .map(position=>verifiedDeadline(row,position,today,clock)).filter(Boolean)
      .sort((a,b)=>(a.date+a.hour).localeCompare(b.date+b.hour))[0]
    :null;
   const event=change||term&&{kind:'nuovo',source:term.source,next:term.date,hour:term.hour};
   if(!event)continue;
   const version=event.kind==='nuovo'?`${event.next}|${event.hour}`:`${event.source}|${event.next||''}`;
   const keys=[row.id,...(row.alias_ids||[])].map(id=>`${id}|${event.kind}|${version}`);
   if(keys.some(key=>registered.has(key)))continue;
   keys.forEach(key=>registered.add(key));
   events.push({...event,title:row.title,keys});
  }
  return events;
 }
 return {calendar,amendment,unread,verifiedDeadline,isExpiredNotice,semanticReviewCurrent,institutionalLeadCurrent,pendingDeadline};
})();

if(typeof module!=='undefined')module.exports=noticeOpportunities;
