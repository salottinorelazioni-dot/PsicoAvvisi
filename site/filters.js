'use strict';

const noticeFilters = (() => {
 const normalize = value => String(value ?? '').normalize('NFD')
  .replace(/\p{M}/gu,'').toLowerCase().replace(/\blm[-– ]?51\b/g,'lm 51').replace(/[^\p{L}\p{N}]+/gu,' ').trim();

 function searchable(row){
  const evidence=Object.values(row.document_evidence||{}).flatMap(item=>[
   item?.value,item?.evidence,item?.other_evidence
  ]);
  return normalize([row.title,row.entity,row.sector,row.category,row.match_reason,...evidence].join(' '));
 }

 function matches(row,query,pay,access){
  const words=normalize(query).split(' ').filter(Boolean);
  if(words.length){
   const text=searchable(row);
   if(!words.every(word=>text.includes(word)))return false;
  }
  const details=row.notice_details||{};
  if(pay==='hourly'&&!row.hourly_rates?.length)return false;
  if(pay==='total'&&!details.totals?.length)return false;
  if(pay==='annual'&&!details.annual?.length)return false;
  if(pay==='known'&&!row.hourly_rates?.length&&!details.totals?.length&&!details.annual?.length)return false;
  const evidence=row.document_evidence?.external_access;
  const external=evidence?.source&&evidence?.evidence?evidence.value:'unknown';
  return access==='all'||(access==='unknown'?['unknown','conflict'].includes(external):external===access);
 }

 return {matches};
})();

if(typeof module!=='undefined')module.exports=noticeFilters;
