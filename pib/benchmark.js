"use strict";
function canonical(u){return (u||"").replace(/^https?:\/\/(?:www\.)?/i,"").split("#")[0].replace(/\/$/,"");}

function trainingRows(archive){
 const positive=new Set(["explicit","explicit_for_path_1","explicit_priority_psychology","explicit_for_psychologist_and_conditionally_counselor","eligible","eligible_if_specific_competences"]),negative=new Set(["related_activity_not_external_opportunity","thematically_relevant_not_professional_recruitment"]);
 const seen=new Set(),rows=[];
 for(const x of archive.reviews){if(x.split!=="training_candidate"||!(positive.has(x.professional_relevance)||negative.has(x.professional_relevance)))continue;const excerpt=(x.evidence||[]).filter(e=>e.text&&!e.interpretation).map(e=>e.text).join(" ");if(!excerpt||!x.title)continue;const text=x.title+" "+excerpt,expected=positive.has(x.professional_relevance),key=JSON.stringify([text.toLowerCase().replace(/\s+/g," ").trim(),expected]);if(seen.has(key))continue;seen.add(key);rows.push({id:x.id,text,expected,group:x.leakage_group||(x.entity&&x.procedure_id?JSON.stringify([x.entity,x.procedure_id]):x.id),urls:[x.url,x.document_url].filter(Boolean)});}
 return rows;
}

function features(s){const w=s.toLowerCase().match(/[a-zàèéìòù0-9]+/g)||[],m=new Map();for(const k of [...w,...w.slice(1).map((v,i)=>w[i]+" "+v)])m.set(k,(m.get(k)||0)+1);return m;}

function fit(rows,mode){
 const counts=[new Map(),new Map()],groups=new Map(),classWeight=[0,0],df=new Map();
 for(const r of rows){const k=JSON.stringify([r.expected,r.group]);groups.set(k,(groups.get(k)||0)+1);}
 for(const r of rows){const i=+r.expected,f=features(r.text),weight=1/groups.get(JSON.stringify([r.expected,r.group])),norm=mode==="normalized"?Math.max(1,[...f.values()].reduce((a,b)=>a+b,0)):1;classWeight[i]+=weight;for(const [k,v] of f){counts[i].set(k,(counts[i].get(k)||0)+weight*(mode==="bernoulli"?1:v/norm));df.set(k,(df.get(k)||0)+1);}}
 if(classWeight.some(v=>!v))throw Error("Missing class");
 const vocab=new Set([...counts[0].keys(),...counts[1].keys()]);const totals=counts.map(m=>[...m.values()].reduce((a,b)=>a+b,0));
 return {mode,counts,vocab,totals,classWeight,df,n:rows.length};
}

function predict(m,text){
 const f=features(text),s=[0,0],V=m.vocab.size;
 if(m.mode==="bernoulli"){for(const k of m.vocab)for(let i=0;i<2;i++){const p=((m.counts[i].get(k)||0)+1)/(m.classWeight[i]+2);s[i]+=Math.log(f.has(k)?p:1-p);}return s[1]>s[0];}
 if(m.mode==="centroid"){const lens=[0,0];for(const k of m.vocab){const idf=Math.log((m.n+1)/((m.df.get(k)||0)+1))+1;for(let i=0;i<2;i++){const v=(m.counts[i].get(k)||0)*idf;lens[i]+=v*v;s[i]+=(f.get(k)||0)*idf*v;}}return s[1]/Math.sqrt(lens[1]||1)>s[0]/Math.sqrt(lens[0]||1);}
 const alpha=m.mode==="normalized"?1/V:1;
 for(const [k,n] of f)if(m.vocab.has(k))for(let i=0;i<2;i++)s[i]+=n*Math.log(((m.counts[i].get(k)||0)+alpha)/(m.totals[i]+V*alpha));
 return s[1]>s[0];
}

function metrics(cases){let tp=0,tn=0,fp=0,fn=0;for(const r of cases){if(r.expected){if(r.predicted)tp++;else fn++;}else if(r.predicted)fp++;else tn++;}const div=(a,b)=>b?a/b:null;return {tp,tn,fp,fn,precision:div(tp,tp+fp),recall:div(tp,tp+fn),specificity:div(tn,tn+fp),f1:div(2*tp,2*tp+fp+fn),accuracy:div(tp+tn,cases.length)};}

function benchmark(archive,historical,fresh){
 const rows=trainingRows(archive),urls=new Set(rows.flatMap(r=>r.urls.map(canonical))),ids=new Set(rows.map(r=>r.id)),allUrls=new Set(),allIds=new Set();
 for(const c of [...historical,...fresh]){const u=canonical(c.source);if(!u||allUrls.has(u)||allIds.has(c.id)||urls.has(u)||ids.has(c.id)||ids.has("review-"+c.id))throw Error("Overlap or missing identity: "+c.id);if(typeof c.expected!=="boolean"||!c.title||!c.body)throw Error("Missing label or text: "+c.id);allUrls.add(u);allIds.add(c.id);}
 const added=fresh.map(c=>({id:"review-"+c.id,group:c.group,expected:c.expected,text:c.title+" "+c.body,urls:[c.source]}));
 const report={training_before:{positive:rows.filter(r=>r.expected).length,negative:rows.filter(r=>!r.expected).length},training_candidate:{positive:rows.filter(r=>r.expected).length+added.filter(r=>r.expected).length,negative:rows.filter(r=>!r.expected).length+added.filter(r=>!r.expected).length},models:{}};
 const evaluate=(cases,model)=>{const predictions=cases.map(c=>({id:c.id,kind:c.kind||null,expected:c.expected,predicted:predict(model,c.title+" "+c.body)}));return {...metrics(predictions),cases:predictions};};
 for(const mode of ["multinomial","normalized","bernoulli","centroid"]){const before=fit(rows,mode),after=fit([...rows,...added],mode),held=fresh.map(c=>({id:c.id,kind:c.kind,expected:c.expected,predicted:predict(fit([...rows,...added.filter(r=>r.group!==c.group)],mode),c.title+" "+c.body)}));report.models[mode]={historical_before:evaluate(historical,before),historical_after:evaluate(historical,after),fresh_before:evaluate(fresh,before),fresh_group_holdout:{...metrics(held),cases:held}};}
 return report;
}

function selfTest(){
 const assert=(v,m)=>{if(!v)throw Error(m);};
 const a=metrics([{expected:true,predicted:true},{expected:false,predicted:true},{expected:false,predicted:false},{expected:true,predicted:false}]);
 assert(a.tp===1&&a.fp===1&&a.fn===1&&a.tn===1&&a.f1===0.5,"confusion matrix");
 assert(metrics([{expected:false,predicted:false}]).recall===null,"absent positives");
 const rows=[{expected:true,group:"p",text:"lavoro incarico lavoro"},{expected:false,group:"n",text:"corso iscrizione corso"}];
 for(const m of ["multinomial","normalized","bernoulli","centroid"]){const model=fit(rows,m);assert(predict(model,"lavoro incarico"),m+" positive");assert(!predict(model,"corso iscrizione"),m+" negative");}
 assert(canonical("https://www.a.it/p.pdf#page=2")==="a.it/p.pdf","fragment alias");
}

module.exports={benchmark,selfTest,metrics};
if(require.main===module){const fs=require("node:fs");const path=require("node:path");const cp=require("node:child_process");const root=path.resolve(__dirname,"..");const manifest=JSON.parse(fs.readFileSync(path.join(__dirname,"manifest.json"),"utf8"));const readPinned=p=>JSON.parse(cp.execFileSync("git",["show",manifest.base_commit+":"+p],{cwd:root,encoding:"utf8",maxBuffer:10*1024*1024}));selfTest();const result=benchmark(readPinned("supervised/reviews.json"),readPinned("validation/semantica-campania-2026-12-09.json").cases,JSON.parse(fs.readFileSync(path.join(__dirname,"cases-59-64.json"),"utf8")).cases);process.stdout.write(JSON.stringify(result,null,2)+"\n");}
