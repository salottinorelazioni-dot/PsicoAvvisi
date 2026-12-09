'use strict';

const noticeFeedback = (() => {
  const reasons = Object.freeze({irrelevant:'Non pertinente', duplicate:'Duplicato', expired:'Scaduto'});
  const storageKey = 'psicoavvisi-feedback';
  const noticeIds = row => [row.id, ...(row.alias_ids || [])];
  const signature = row => JSON.stringify([row.deadline || '', row.deadline_source || '', row.status || '']);
  const profile = row => row.entity && row.category ? JSON.stringify([row.entity, row.category]) : null;

  function read(storage) {
    try {
      const data = JSON.parse(storage.getItem(storageKey) || '{}');
      if (!data || typeof data !== 'object' || Array.isArray(data)) return {};
      return Object.fromEntries(Object.entries(data).filter(([, entry]) => Object.hasOwn(reasons, entry?.reason)));
    } catch {
      return {};
    }
  }

  function edit(storage, entries, row, reason) {
    const ids = new Set(noticeIds(row));
    const next = Object.fromEntries(Object.entries(entries).filter(([id]) => !ids.has(id)));
    if (Object.hasOwn(reasons, reason)) {
      next[row.id] = {reason, profile: profile(row), signature: signature(row)};
    }
    storage.setItem(storageKey, JSON.stringify(next));
    return next;
  }

  function reported(entries, row) {
    for (const id of noticeIds(row)) {
      const entry = entries[id];
      if (!entry || !Object.hasOwn(reasons, entry.reason)) continue;
      if (entry.reason === 'expired' && entry.signature !== signature(row)) continue;
      return entry.reason;
    }
    return '';
  }

  function profiles(entries) {
    const totals = new Map();
    for (const entry of Object.values(entries)) {
      if (entry.reason === 'irrelevant' && entry.profile) {
        totals.set(entry.profile, (totals.get(entry.profile) || 0) + 1);
      }
    }
    return totals;
  }

  function penalty(entries, counts, row) {
    if (reported(entries, row)) return 2;
    return (counts.get(profile(row)) || 0) >= 2 ? 1 : 0;
  }

  return {reasons, read, edit, reported, profiles, penalty};
})();

if (typeof module !== 'undefined') module.exports = noticeFeedback;
