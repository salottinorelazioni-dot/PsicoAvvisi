'use strict';

const noticeFilters = (() => {
 const lazio=new Set(['Lazio','Roma','Frosinone','Latina','Rieti','Viterbo']);
 const campania=new Set(['Campania','Napoli','Caserta','Avellino','Benevento','Salerno']);
 function territoryMatches(row,choice=''){
  if(lazio.has(row.province)&&row.sector!=='Scuole')return false;
  if(choice==='region:lazio')return lazio.has(row.province);
  if(choice==='region:campania')return campania.has(row.province);
  return !choice||row.province===choice;
 }
 const profileKey='psicoavvisi-search-profile-v1';
 const profileFields=['q','province','sector','status','pay','access','min-pay','education','register-filter','specialty','experience','role-filter'];
 const normalize=value=>String(value??'').normalize('NFD').replace(/\p{M}/gu,'').toLowerCase()
  .replace(/[^\p{L}\p{N}]+/gu,' ')
  .replace(/\b(?:lm\s*51|58\s*s)\b/g,'lm51')
  .replace(/\b(?:l\s*24)\b/g,'l24')
  .replace(/\b(?:psycholog\w*|psicolog\w*)\b/g,'psicologia')
  .replace(/\b(?:psicoterap\w*)\b/g,'psicoterapia')
  .replace(/\bcounsell?(?:ing|or)\b/g,'counseling')
  .replace(/\banalisi applicata del comportamento\b/g,'aba')
  .replace(/\bdisturb[oi] specific[oi] (?:dell |di )?apprendimento\b/g,'dsa')
  .replace(/\b(?:scuol[ae]|scolastic[oaie])\b/g,'scuola')
  .replace(/\bsportell[oi] (?:di |d )?ascolto\b/g,'sportello ascolto')
  .replace(/\s+/g,' ').trim();
 const ignored=new Set(['a','al','con','d','da','dei','del','della','di','e','in','la','o','per']);
 const words=value=>[...new Set(normalize(value).split(' ').filter(x=>x&&!ignored.has(x)))];
 // A documented psychology degree can make a generic selection searchable,
 // but never implies a psychotherapy specialization or an exclusive profile.
 const aliases={psicologia:['lm51'],scuola:['scolastic','scolastica']};
 const aliasMatch=(terms,word)=>(aliases[word]||[]).some(term=>terms.includes(term));
 const units={hourly:row=>row.hourly_rates||[],total:row=>row.notice_details?.totals||[],annual:row=>row.notice_details?.annual||[]};
 const field=(row,name)=>row.document_evidence?.[name];
 const verifiedField=(row,name)=>{
  const item=field(row,name);
  return item?.source&&item?.evidence?item.value:null;
 };
 function profileMatches(row,criteria){
  const {education,register,specialty,experience}=criteria;
  if(education==='psychology'&&!verifiedField(row,'degree'))return false;
  if(education==='related'&&verifiedField(row,'degree_scope')!=='related')return false;
  if(education==='exclusive'&&verifiedField(row,'degree_scope')!=='exclusive')return false;
  if(register==='required'&&!verifiedField(row,'register'))return false;
  if(specialty==='psychotherapy'&&!/\bpsicoterapia\b/.test(normalize(verifiedField(row,'specialization'))))return false;
  if(specialty==='not-required'&&verifiedField(row,'specialization_status')!=='not-required')return false;
  if(experience==='required'&&!(verifiedField(row,'experience')&&!/^senza\s+esperienza/i.test(verifiedField(row,'experience'))))return false;
  if(experience==='junior'&&verifiedField(row,'experience_status')!=='not-required'&&!/^senza\s+esperienza/i.test(verifiedField(row,'experience')||''))return false;
  return true;
 }
 function scoreOne(row,parent,query,pay,access,criteria){
  const dirigente=parent.category==='Dirigente psicologo'||/\bdirigent[ei]\s+(?:sanitari[oa]\s+)?psicolog[oaie]\b/i.test(row.title||'');
  if(criteria.role==='dirigente'&&!dirigente||criteria.role==='other'&&dirigente)return -1;
  if(!profileMatches(row,criteria))return -1;
  const min=Number(criteria.minimum)||0;
  if(units[pay]&&!units[pay](row).some(item=>!min||(item.amount>=min&&item.kind!=='massimo')))return -1;
  if(pay==='known'&&!Object.values(units).some(read=>read(row).length))return -1;
  const external=verifiedField(row,'external_access')||'unknown';
  if(access!=='all'&&(access==='unknown'?!['unknown','conflict'].includes(external):external!==access))return -1;
  if(!query.length)return 0;
  const title=words(row.title);
  const evidence=words(Object.values(row.document_evidence||{}).flatMap(item=>[item?.value,item?.evidence,item?.other_evidence]).join(' '));
  const context=words([parent.entity,parent.province,parent.sector,parent.category,...(row===parent?[row.match_reason]:[])].join(' '));
  let relevance=0;
  for(const word of query){
   if(title.includes(word))relevance+=6;
   else if(evidence.includes(word))relevance+=4;
   else if(context.includes(word))relevance+=2;
   else if(aliasMatch(title,word)||aliasMatch(evidence,word)||aliasMatch(context,word))relevance+=2;
   else if(word.length>=4&&[...title,...evidence,...context].some(term=>term.startsWith(word)))relevance+=1;
   else return -1;
  }
  return relevance;
 }
 function score(row,query,pay='all',access='all',criteria={}){
  const terms=Array.isArray(query)?query:words(query);
  const positions=row.positions?.length?row.positions:[row];
  return Math.max(-1,...positions.filter(p=>!criteria.acceptPosition||criteria.acceptPosition(p,row))
   .map(p=>scoreOne(p,row,terms,pay,access,criteria)));
 }
 const requirementLabels={education:'degree',register:'register',specialty:'specialization',experience:'experience'};
 function matchingEvidence(row,query,pay,access,criteria){
  const positions=row.positions?.length?row.positions:[row];
  const terms=Array.isArray(query)?query:words(query);
  return positions.flatMap(position=>{
   if((criteria.acceptPosition&&!criteria.acceptPosition(position,row))||scoreOne(position,row,terms,pay,access,criteria)<0)return [];
   const names=new Set(['external_access']);
   for(const [key,name] of Object.entries(requirementLabels)){
    if(criteria[key]){
     if(key==='specialty'&&criteria[key]==='not-required')names.add('specialization_status');
     else if(key==='experience'&&criteria[key]==='junior'&&!verifiedField(position,name))names.add('experience_status');
     else names.add(name);
    }
   }
   const facts=[...names].map(name=>({name,...field(position,name)})).filter(item=>item.source&&item.evidence);
   return [{title:position.title,facts}];
  });
 }
 function readProfile(storage){
  try{
   const profile=JSON.parse(storage.getItem(profileKey));
   return profile&&typeof profile==='object'&&!Array.isArray(profile)?Object.fromEntries(profileFields.filter(k=>typeof profile[k]==='string').map(k=>[k,profile[k]])):null;
  }catch{return null;}
 }
 function saveProfile(storage,profile){
  try{
   storage.setItem(profileKey,JSON.stringify(Object.fromEntries(profileFields.filter(k=>typeof profile[k]==='string').map(k=>[k,profile[k]]))));
   return true;
  }catch{return false;}
 }
 return {territoryMatches,words,score,matchingEvidence,matches:(...args)=>score(...args)>=0,readProfile,saveProfile,profileFields};
})();

if(typeof module!=='undefined')module.exports=noticeFilters;
