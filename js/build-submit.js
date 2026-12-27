(function () {
  'use strict';

  const storageKey = 'wta:unconfirmed-build';
  const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
  const key = () => Array.from(crypto.getRandomValues(new Uint8Array(16)), n => n.toString(16).padStart(2, '0')).join('');
  const validTask = result => /^[a-f0-9]{32}$/.test(result?.task_id || '');

  async function request(path, init, timeout) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeout);
    try {
      const response = await fetch(path, { ...init, signal: controller.signal, cache: 'no-store' });
      const data = await response.json().catch(() => null);
      return { status: response.status, data };
    } catch {
      return { status: 0, data: null };
    } finally {
      clearTimeout(timer);
    }
  }

  function remember(id) {
    try {
      sessionStorage.setItem(storageKey, JSON.stringify({ id, time: Date.now() }));
    } catch {}
  }

  function clear(id) {
    try {
      if (JSON.parse(sessionStorage.getItem(storageKey))?.id === id) sessionStorage.removeItem(storageKey);
    } catch {}
  }

  async function lookup(id, headers) {
    const result = await request('/api/build-receipt', {
      headers: { ...headers, 'Idempotency-Key': id },
    }, 6000);
    return result.status === 200 ? result.data : null;
  }

  async function restore(headers, resume) {
    let record;
    try {
      record = JSON.parse(sessionStorage.getItem(storageKey));
    } catch { return; }
    if (!record || !/^[a-f0-9]{32}$/.test(record.id)) return;
    if (Date.now() - record.time > 6 * 3600000) return clear(record.id);
    for (const delay of [0, 1500, 4000, 9000]) {
      if (delay) await sleep(delay);
      const receipt = await lookup(record.id, headers);
      if (validTask(receipt)) {
        resume(receipt.task_id, record.time);
        clear(record.id);
        return;
      }
    }
  }

  async function send(id, path, headers, body, onRetry) {
    remember(id);
    for (let attempt = 0; attempt < 3; attempt++) {
      if (attempt) {
        onRetry();
        await sleep(600 * attempt);
        const receipt = await lookup(id, headers);
        if (validTask(receipt)) return { task: receipt };
        if (receipt?.status === 'pending') continue;
      }
      const { status, data } = await request(path, {
        method: 'POST', headers: { ...headers, 'Idempotency-Key': id }, body,
      }, 30000);
      if (status === 202 && validTask(data)) return { task: data };
      if (status === 0 || status === 408 || (status >= 500 && !data?.detail) || status < 300
          || data?.detail?.code === 'submission.pending' || (status === 400 && !data?.detail)) continue;
      if (attempt || status === 429 || data?.detail?.code === 'submission.conflict') {
        const receipt = await lookup(id, headers);
        if (validTask(receipt) && data?.detail?.code !== 'submission.conflict') return { task: receipt };
        if (receipt?.status === 'pending') continue;
      }
      clear(id);
      return { status, detail: data?.detail };
    }
    const receipt = await lookup(id, headers);
    return validTask(receipt) ? { task: receipt } : { uncertain: true };
  }

  function timings(html, id, started, staged = 0) {
    let stage = 'preparing';
    let since = started;
    const measures = { html, staged };
    function change(next) {
      const now = performance.now();
      measures[stage] = (measures[stage] || 0) + Math.round(now - since);
      since = now;
      stage = next;
    }
    function finish(accepted) {
      change(accepted ? 'accepted' : stage);
      fetch('/api/build-metrics', {
        method: 'POST', keepalive: true, headers: { 'Content-Type': 'application/json', 'Idempotency-Key': id },
        body: JSON.stringify({ ...measures, stage }),
      }).catch(() => {});
    }
    return { change, finish };
  }

  window.WtaSubmit = { key, clear, lookup, restore, send, timings, validTask };
})();
