(() => {
  const params = new URLSearchParams(location.search);
  const app = location.pathname.split('/')[2];
  const platform = params.get('platform');
  const version = Number(params.get('version'));
  const storage = 'wta-install-' + app + '-' + platform;
  const content = document.getElementById('runtime-content');
  const zh = (localStorage.getItem('webtoapp-lang-v1') || navigator.language).startsWith('zh');
  const label = (en, chinese) => zh ? chinese : en;
  const fragment = new URLSearchParams(location.hash.slice(1));
  let token = fragment.get('installation') || localStorage.getItem(storage);
  if (!token || !/^[0-9a-f]{64}$/.test(token)) {
    token = Array.from(crypto.getRandomValues(new Uint8Array(32)), n => n.toString(16).padStart(2, '0')).join('');
  }
  localStorage.setItem(storage, token);
  if (location.hash) history.replaceState(null, '', location.pathname + location.search);
  if ('serviceWorker' in navigator) navigator.serviceWorker.register('./runtime-worker', {scope: './runtime'}).catch(() => {});

  function element(tag, text, parent = content) {
    const el = document.createElement(tag);
    el.textContent = text;
    parent.append(el);
    return el;
  }
  function button(text, action, primary = false) {
    const el = element('button', text);
    el.type = 'button';
    el.className = primary ? 'btn-primary' : 'btn-secondary';
    el.addEventListener('click', action);
    return el;
  }
  async function api(path, body) {
    const res = await fetch('/api/apps/' + app + '/runtime/' + path, {
      method: 'POST', credentials: 'omit', cache: 'no-store',
      headers: {'Content-Type':'application/json', Authorization:'Bearer ' + token},
      body: JSON.stringify(body), signal: AbortSignal.timeout(8000)
    });
    if (!res.ok) {
      const error = new Error(String(res.status));
      error.status = res.status;
      throw error;
    }
    return res.json();
  }
  function openUrl(raw) {
    const url = new URL(raw, location.origin);
    if (['https:', 'http:'].includes(url.protocol)) location.replace(url.href);
  }
  function show(policy) {
    content.replaceChildren();
    document.getElementById('app-name').textContent = policy.name;
    document.title = policy.name;
    const next = policy.update;
    if (next && (next.required || localStorage.getItem(storage + '-skip') !== String(next.version))) {
      element('h2', next.required ? label('Update required', '需要更新') : label('Update available', '有新版本'));
      element('p', next.notes);
      button(label('Download update', '下载更新'), () => openUrl(next.url), true);
      button(label('Check again', '重新检查'), refresh);
      if (next.required) return;
      button(label('Skip this version', '跳过此版本'), () => {
        localStorage.setItem(storage + '-skip', String(next.version));
        openUrl(policy.target);
      });
      button(label('Later', '稍后'), () => openUrl(policy.target));
      return;
    }
    const messages = policy.messages || [];
    if (params.get('panel') || messages.some(m => !m.displayed && m.mode === 'popup')) {
      const visible = params.get('panel') ? messages : messages.filter(m => !m.displayed && m.mode === 'popup').slice(0,1);
      for (const m of visible) {
        element('h2', m.title);
        element('p', m.body);
        api('receipt', {notice:m.id, state:'displayed'}).catch(() => {});
        if (!m.opened) button(label('Mark as read', '标为已读'), async event => {
          await api('receipt', {notice:m.id, state:'opened'});
          event.currentTarget?.remove();
          refresh();
        });
      }
      element('p', label('Installation', '安装标识') + ' · ' + policy.device);
      if (platform === 'android' && window.WebToApp) {
        button(policy.subscribed ? label('Disable notifications','关闭系统通知') : label('Enable notifications','开启系统通知'), () => {
          location.href = policy.subscribed ? 'wta-cloud:disable' : 'wta-cloud:enable';
        });
      }
      button(label('Open app', '打开应用'), () => openUrl(policy.target), true);
    } else openUrl(policy.target);
  }
  async function refresh() {
    content.setAttribute('aria-busy', 'true');
    try {
      const pendingChannel = localStorage.getItem('wta-channel-' + app) || '';
      const policy = await api('check-in', {platform, version, channel: pendingChannel});
      localStorage.setItem(storage + '-policy', JSON.stringify({...policy, installed_version:version}));
      show(policy);
    } catch (error) {
      let saved;
      try { saved = JSON.parse(localStorage.getItem(storage + '-policy')); } catch {}
      if ((!error.status || error.status >= 500) && saved && saved.installed_version === version && saved.valid_until > Date.now()/1000) {
        show(saved);
      } else {
        content.replaceChildren();
        element('p', error.status === 410 ? label('This application has been retired.', '该应用已停用。') : label('Unable to check this installation.', '暂时无法验证本次安装。'));
        button(label('Retry', '重试'), refresh, true);
      }
    } finally { content.removeAttribute('aria-busy'); }
  }
  refresh();
})();
