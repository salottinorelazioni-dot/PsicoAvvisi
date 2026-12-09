'use strict';

const assert = require('node:assert/strict');
const {test} = require('node:test');
const filters = require('../site/filters.js');

test('search includes subjects, activities and degree classes in evidence',()=>{
 const row={title:'Avviso di selezione',document_evidence:{
  degree:{value:'Classe LM-51'},activity:{value:'Sportello d’ascolto'}
 }};
 assert.equal(filters.matches(row,'sportello ascolto lm51','all','all'),true);
 assert.equal(filters.matches(row,'supervisione aba','all','all'),false);
});

test('each compensation unit is filterable and unknown amounts stay unknown',()=>{
 const row={notice_details:{annual:[{amount:25000}],totals:[{amount:1000}]}};
 for(const unit of ['known','annual','total'])assert.equal(filters.matches(row,'',unit,'all'),true);
 assert.equal(filters.matches(row,'','hourly','all'),false);
 assert.equal(filters.matches({},'','known','all'),false);
});

test('access filter requires documentary evidence and distinguishes conditional access',()=>{
 const make=value=>({document_evidence:{external_access:{value,evidence:'clausola',source:'https://example.test'}}});
 assert.equal(filters.matches(make('allowed'),'','all','allowed'),true);
 assert.equal(filters.matches(make('conditional'),'','all','allowed'),false);
 assert.equal(filters.matches(make('conditional'),'','all','conditional'),true);
 assert.equal(filters.matches(make('conflict'),'','all','unknown'),true);
 assert.equal(filters.matches({document_evidence:{eligibility:{value:'esterni'}}},'','all','allowed'),false);
});
