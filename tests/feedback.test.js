'use strict';

const assert = require('node:assert/strict');
const {test} = require('node:test');
const feedback = require('../site/feedback.js');

function memory() {
  const values = new Map();
  return {getItem: key => values.get(key), setItem: (key, value) => values.set(key, value)};
}

test('la segnalazione resta disponibile con alias e può essere annullata', () => {
  const store = memory();
  const entries = feedback.edit(store, {}, {id:'old'}, 'duplicate');
  const row = {id:'new', alias_ids:['old']};
  assert.equal(feedback.reported(feedback.read(store), row), 'duplicate');
  assert.equal(feedback.reported(feedback.edit(store, entries, row, ''), row), '');
});

test('la nuova scadenza supera una precedente segnalazione di scadenza', () => {
  const row = {id:'a', status:'scadenza rilevata', deadline:'2026-12-10', deadline_source:'https://ente.it/bando'};
  const entries = feedback.edit(memory(), {}, row, 'expired');
  assert.equal(feedback.reported(entries, row), 'expired');
  assert.equal(feedback.reported(entries, {...row, deadline:'2026-12-24'}), '');
});

test('solo più segnalazioni pertinenti abbassano la priorità del profilo', () => {
  const store = memory();
  const similar = {entity:'Comune', category:'Mentoring'};
  let entries = feedback.edit(store, {}, {id:'1', ...similar}, 'irrelevant');
  const candidate = {id:'2', ...similar};
  assert.equal(feedback.penalty(entries, feedback.profiles(entries), candidate), 0);
  entries = feedback.edit(store, entries, {id:'3', ...similar}, 'irrelevant');
  assert.equal(feedback.penalty(entries, feedback.profiles(entries), candidate), 1);
  assert.equal(feedback.penalty(entries, feedback.profiles(entries), {...candidate, entity:'Altro'}), 0);
});
