import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { runInNewContext } from 'node:vm';

const source = readFileSync(new URL('../js/build-submit.js', import.meta.url), 'utf8');
const task = { task_id: '1'.repeat(32), app_id: 'abcd1234' };
const key = 'a'.repeat(32);

function browser(responses, storage = new Map()) {
  const calls = [];
  const context = {
    window: {}, AbortController, clearTimeout, performance,
    setTimeout(callback, ms) {
      if (ms < 6000) queueMicrotask(callback);
    },
    sessionStorage: {
      getItem: name => storage.get(name),
      setItem: (name, value) => storage.set(name, value),
      removeItem: name => storage.delete(name),
    },
    async fetch(path, init) {
      calls.push({ path, ...init });
      const response = responses.shift();
      if (response instanceof Error) throw response;
      return { status: response[0], json: async () => response[1] };
    },
  };
  runInNewContext(source, context);
  const submit = context.window.WtaSubmit;
  return { calls, storage, submit, send: () => submit.send(key, '/api/distill/html', {}, 'form', () => {}) };
}

test('lost acknowledgement is recovered without sending another build', async () => {
  const { send, calls } = browser([new Error('offline'), [200, task]]);
  assert.equal((await send()).task.task_id, task.task_id);
  assert.deepEqual(calls.map(c => c.path), ['/api/distill/html', '/api/build-receipt']);
  assert.ok(calls.every(c => c.headers['Idempotency-Key'] === key));
});

test('an interrupted upload retries the same body and key after a negative receipt', async () => {
  const { calls, send } = browser([[400, null], [200, { status: 'unknown' }], [202, task]]);
  assert.equal((await send()).task.task_id, task.task_id);
  assert.equal(calls.length, 3);
  assert.equal(calls[0].body, calls[2].body);
  assert.equal(calls[0].headers['Idempotency-Key'], calls[2].headers['Idempotency-Key']);
});

test('pending submissions survive reload without creating another task', async () => {
  const pending = [200, { status: 'pending' }];
  const { send, storage, calls } = browser([[504, null], pending, pending, pending]);
  assert.equal((await send()).uncertain, true);
  assert.equal(calls.filter(c => c.method === 'POST').length, 1);
  const next = browser([[200, task]], storage);
  const resumed = [];
  await next.submit.restore({}, id => resumed.push(id));
  assert.deepEqual(resumed, [task.task_id]);
  assert.equal(storage.size, 0);
});

test('invalid files and failed verification do not cause blind resubmission', async () => {
  for (const status of [400, 422, 428]) {
    const { send, storage, calls } = browser([[status, { detail: 'rejected' }]]);
    assert.equal((await send()).status, status);
    assert.equal(calls.length, 1);
    assert.equal(storage.size, 0);
  }
});

test('conflicting settings never adopt the original task', async () => {
  const { send } = browser([[409, { detail: { code: 'submission.conflict' } }], [200, task]]);
  assert.equal((await send()).detail.code, 'submission.conflict');
});
