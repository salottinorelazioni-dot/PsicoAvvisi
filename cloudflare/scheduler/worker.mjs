const COVERAGE = 'https://salottinorelazioni-dot.github.io/PsicoAvvisi/coverage.json';
const DISPATCH = 'https://api.github.com/repos/salottinorelazioni-dot/PsicoAvvisi/actions/workflows/scan.yml/dispatches';
// Workers compatibility date 2026-12-01 does not support redirect: 'error'.
// Manual mode never follows redirects; 3xx is rejected by the response checks.
const rome = new Intl.DateTimeFormat('sv-SE', {
  timeZone: 'Europe/Rome', year: 'numeric', month: '2-digit', day: '2-digit',
  hour: '2-digit', minute: '2-digit', hourCycle: 'h23',
});
function local(ts) {
  const values = Object.fromEntries(rome.formatToParts(ts).map(p => [p.type,p.value]));
  return [values.year + '-' + values.month + '-' + values.day, values.hour + ':' + values.minute];
}
export async function run(controller, env, fetcher = fetch, now = Date.now()) {
  const scheduled = controller.scheduledTime;
  const [day, slot] = local(scheduled);
  // Match the intended time, not Cloudflare's serialized cron text.
  if (slot !== '08:13' && slot !== '09:17') return 'skip_dst';
  if (now < scheduled || now - scheduled > 5 * 60_000) return 'skip_outside_window';
  try {
    const res = await fetcher(COVERAGE + '?at=' + scheduled, {
      redirect: 'manual', cf: {cacheTtl: 0}, signal: AbortSignal.timeout(6000),
    });
    if (res.ok) {
      const data = await res.json();
      const last = Date.parse(data.last_scan);
      if (Number.isFinite(last) && local(last)[0] === day && data.school_regions?.Lazio?.scanned > 0) {
        return 'skip_fresh';
      }
    }
  } catch {
    // The workflow checks both main and Pages before crawling or publishing.
  }
  if (!env.GITHUB_ACTIONS_TOKEN) throw new Error('GitHub credential unavailable');
  const response = await fetcher(DISPATCH, {
    method: 'POST', redirect: 'manual', signal: AbortSignal.timeout(8000),
    headers: {
      Authorization: 'Bearer ' + env.GITHUB_ACTIONS_TOKEN, Accept: 'application/vnd.github+json',
      'Content-Type': 'application/json', 'X-GitHub-Api-Version': '2022-11-28',
      'User-Agent': 'PsicoAvvisi-Scheduler',
    },
    body: JSON.stringify({ref: 'main', inputs: {mode: 'scheduled_scan'}}),
  });
  if (!response.ok) throw new Error('GitHub dispatch failed: HTTP ' + response.status);
  return 'dispatched';
}
export default {
  async scheduled(controller, env) {
    const scheduled = new Date(controller.scheduledTime).toISOString();
    try {
      const result = await run(controller, env);
      console.log(JSON.stringify({scheduled, result}));
    } catch (error) {
      // Never log a request, response body, or credentials.
      console.error(JSON.stringify({scheduled, result: 'dispatch_failed', reason: /^GitHub (dispatch failed: HTTP [0-9]+|credential unavailable)$/.test(error?.message ?? '') ? error.message : 'network_or_runtime'}));
      throw new Error('Scheduled scan dispatch failed');
    }
  },
};
