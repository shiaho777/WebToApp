window.WtaBoard = function ({ t, relTime, escapeHtml, notify, ask, apiHeaders, apiUploadHeaders, takePrefetch }) {
  const page = document.getElementById('board-page');
  const composer = document.getElementById('board-composer');
  const form = document.getElementById('board-form');
  const bodyInput = document.getElementById('board-body');
  const countEl = document.getElementById('board-count');
  const imageButton = form.querySelector('.board-img-btn');
  const formMsg = document.getElementById('board-form-msg');
  const tagHint = document.getElementById('board-tag-hint');
  const listEl = document.getElementById('board-list');
  const emptyEl = document.getElementById('board-empty');
  const errorEl = document.getElementById('board-error');
  const retryBtn = document.getElementById('board-retry');
  const loadMoreBtn = document.getElementById('board-load-more');
  const filters = Array.from(page.querySelectorAll('.board-filter'));

  const PAGE = 20;
  const MAX_IMAGES = 6;
  const MAX_TOTAL = 5 * 1024 * 1024;
  let currentTag = '';
  let items = [];
  let hasMore = false;
  let loading = false;
  let reqSeq = 0;
  const imagePickers = new WeakMap();

  function showComposer(open) {
    if (!open) cancelPending(form);
    composer.setAttribute('aria-expanded', String(open));
    const update = () => form.classList.toggle('hidden', !open);
    if (window.WtaMotion) window.WtaMotion.resize(form.parentElement, update);
    else update();
  }

  composer.addEventListener('click', () => showComposer(form.classList.contains('hidden')));

  const TAG_HINT = {
    suggestion: 'board.tagHint.suggestion',
    question: 'board.tagHint.question',
    help: 'board.tagHint.help',
  };

  form.querySelectorAll('input[name="board-tag"]').forEach((radio) => {
    radio.addEventListener('change', () => {
      tagHint.dataset.i18n = TAG_HINT[radio.value] || 'board.tagHint.default';
      tagHint.textContent = t(tagHint.dataset.i18n);
    });
  });

  bodyInput.addEventListener('input', () => {
    countEl.textContent = `${bodyInput.value.length} / 500`;
  });

  const uploadQueue = [];
  let uploading = 0;

  function prepareImage(entry) {
    const file = entry.file;
    if (file.size < 160 * 1024 || !window.Worker || !window.OffscreenCanvas) return file;
    return new Promise(resolve => {
      let worker;
      try {
        worker = new Worker('/js/board-image-worker.js?v=20261213-perf1');
      } catch {
        resolve(file);
        return;
      }
      const finish = blob => {
        clearTimeout(timer);
        worker.terminate();
        entry.abort = null;
        resolve(blob);
      };
      const timer = setTimeout(() => finish(file), 10000);
      entry.abort = () => finish(file);
      worker.onmessage = e => {
        if (e.data.preview && !entry.removed && !entry.img.src) setPreview(entry, e.data.preview);
        finish(e.data.blob);
      };
      worker.onerror = () => finish(file);
      worker.postMessage(file);
    });
  }

  function uploadImage(entry, blob) {
    return new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      xhr.open('POST', `/api/board/uploads?original_size=${entry.file.size}`);
      xhr.responseType = 'json';
      xhr.timeout = 240000;
      let idle;
      const arm = () => {
        clearTimeout(idle);
        idle = setTimeout(() => xhr.abort(), 30000);
      };
      xhr.onloadend = () => clearTimeout(idle);
      xhr.setRequestHeader('Content-Type', 'application/octet-stream');
      entry.abort = () => xhr.abort();
      xhr.upload.onprogress = e => {
        arm();
        if (e.lengthComputable) entry.status.textContent = Math.min(99, Math.floor(100 * e.loaded / e.total)) + '%';
      };
      xhr.onabort = xhr.ontimeout = xhr.onerror = () => reject(new Error(t('err.network')));
      xhr.onload = () => {
        if (xhr.status === 200 && xhr.response?.token) resolve(xhr.response);
        else reject(new Error(boardErrorText(xhr.status, xhr.response?.detail)));
      };
      xhr.send(blob);
      arm();
    });
  }

  function releaseToken(token) {
    if (token) fetch(`/api/board/uploads/${token}`, { method: 'DELETE', keepalive: true }).catch(() => {});
  }

  async function drainUploads() {
    if (uploading >= 2 || !uploadQueue.length) return;
    const { entry, done } = uploadQueue.shift();
    uploading++;
    try {
      if (entry.removed) return;
      const blob = await prepareImage(entry);
      if (entry.removed) return;
      if (!entry.img.src) setPreview(entry, blob);
      const result = await uploadImage(entry, blob);
      if (entry.removed) return releaseToken(result.token);
      entry.token = result.token;
      entry.expires = Date.now() + (result.ttl - 10) * 1000;
      entry.status.textContent = '✓';
      entry.status.title = t('build.ready');
      entry.wrap.dataset.state = 'ready';
    } catch (error) {
      if (!entry.removed) {
        entry.error = error.message;
        entry.wrap.dataset.state = 'failed';
        entry.status.textContent = '!';
        entry.status.title = entry.error;
        entry.retry.hidden = false;
        notify(entry.error, 'error');
      }
    } finally {
      entry.abort = null;
      uploading--;
      done();
      drainUploads();
    }
  }

  function setPreview(entry, blob) {
    const url = URL.createObjectURL(blob);
    entry.url = url;
    entry.img.onload = entry.img.onerror = () => URL.revokeObjectURL(url);
    entry.img.src = url;
  }

  function stageImage(entry) {
    entry.retry.hidden = true;
    entry.wrap.dataset.state = 'uploading';
    entry.status.textContent = '0%';
    entry.status.title = '';
    entry.error = '';
    entry.token = '';
    entry.task = new Promise(done => uploadQueue.push({ entry, done }));
    drainUploads();
  }

  function setupImages(target) {
    const files = [];
    const picker = { files, addFiles, pending: null };
    imagePickers.set(target, picker);
    const input = target.querySelector('input[type="file"]');
    const acceptedTypes = input.accept.split(',');
    const hint = document.createElement('span');
    hint.className = 'board-drop-hint';
    hint.dataset.i18n = 'board.dropImages';
    hint.textContent = t('board.dropImages');
    input.closest('.board-img-btn').after(hint);
    const notice = document.createElement('div');
    notice.className = 'board-upload-notice';
    notice.dataset.i18n = 'board.uploadNotice';
    notice.textContent = t('board.uploadNotice');
    target.querySelector('.board-form-foot').after(notice);
    const previews = target.querySelector('.board-previews');
    const count = target.querySelector('.board-image-count');
    const updateCount = () => { count.textContent = `${files.length} / ${MAX_IMAGES}`; };
    updateCount();

    function remove(entry) {
      entry.removed = true;
      entry.abort?.();
      releaseToken(entry.token);
      if (entry.url) URL.revokeObjectURL(entry.url);
      const queued = uploadQueue.findIndex(task => task.entry === entry);
      if (queued !== -1) uploadQueue.splice(queued, 1)[0].done();
      entry.wrap.remove();
      files.splice(files.indexOf(entry), 1);
      updateCount();
    }

    function addFiles(selected) {
      if (picker.sending) return;
      cancelPending(target);
      let total = files.reduce((sum, entry) => sum + entry.file.size, 0);
      for (const file of selected) {
        if (files.length >= MAX_IMAGES) { notify(t('board.tooManyImages'), 'error'); break; }
        const supported = file.type ? acceptedTypes.includes(file.type) : /\.(png|jpe?g|webp)$/i.test(file.name);
        if (!supported || !file.size) { notify(t('board.badImage'), 'error'); continue; }
        if (file.size > MAX_TOTAL) { notify(t('board.imageTooLarge'), 'error'); continue; }
        if (total + file.size > MAX_TOTAL) { notify(t('board.imagesTooLarge'), 'error'); break; }
        total += file.size;
        const wrap = document.createElement('span');
        wrap.className = 'board-preview';
        const img = document.createElement('img');
        img.alt = file.name;
        img.decoding = 'async';
        const status = document.createElement('span');
        status.className = 'board-image-status';
        const retry = document.createElement('button');
        retry.type = 'button';
        retry.className = 'board-image-retry';
        retry.dataset.i18n = 'board.retry';
        retry.textContent = t('board.retry');
        const entry = { file, wrap, status, retry, img };
        files.push(entry);
        retry.onclick = () => stageImage(entry);
        const rm = document.createElement('button');
        rm.type = 'button';
        rm.className = 'board-preview-rm';
        rm.textContent = '×';
        rm.dataset.i18nAriaLabel = 'board.removeImage';
        rm.setAttribute('aria-label', t('board.removeImage'));
        rm.onclick = () => {
          if (picker.sending) return;
          cancelPending(target);
          remove(entry);
        };
        wrap.append(img, status, retry, rm);
        previews.appendChild(wrap);
        stageImage(entry);
      }
      input.value = '';
      updateCount();
    }

    input.addEventListener('change', () => addFiles(input.files));
    target.addEventListener('input', () => cancelPending(target));
    picker.clear = () => {
      cancelPending(target);
      for (const entry of [...files]) remove(entry);
    };
    target.addEventListener('reset', picker.clear);
  }

  let dropTarget = null;
  let dropHighlightTimer;

  function highlightDropTarget(target) {
    window.clearTimeout(dropHighlightTimer);
    if (target) dropHighlightTimer = window.setTimeout(() => highlightDropTarget(null), 1200);
    if (target === dropTarget) return;
    dropTarget?.classList.remove('is-dragging');
    dropTarget = target;
    dropTarget?.classList.add('is-dragging');
  }

  function handleFileDrag(event) {
    const transfer = event.dataTransfer;
    if (page.hidden || !transfer || !(transfer.types.includes('Files') || transfer.files.length)) return;
    event.preventDefault();
    const target = event.target.closest?.('form');
    const picker = imagePickers.get(target);
    const enabled = picker && !target.inert && !target.classList.contains('hidden')
      && !target.querySelector('[type="submit"]').disabled;
    if (event.type === 'drop') {
      highlightDropTarget(null);
      if (enabled) picker.addFiles(transfer.files);
      return;
    }
    transfer.dropEffect = enabled ? 'copy' : 'none';
    highlightDropTarget(enabled ? target : null);
  }

  document.addEventListener('dragenter', handleFileDrag);
  document.addEventListener('dragover', handleFileDrag);
  document.addEventListener('drop', handleFileDrag);
  document.addEventListener('dragleave', (event) => {
    if (dropTarget && dropTarget.contains(event.target) && !dropTarget.contains(event.relatedTarget)) {
      highlightDropTarget(null);
    }
  });
  document.addEventListener('dragend', () => highlightDropTarget(null));

  function setSendLabel(target, key) {
    const button = target.querySelector('button[type="submit"]');
    button.dataset.i18n = key || (target === form ? 'board.post' : 'board.sendReply');
    button.textContent = t(button.dataset.i18n);
  }

  function cancelPending(target) {
    const picker = imagePickers.get(target);
    if (!picker?.pending || picker.sending) return;
    picker.pending = null;
    setSendLabel(target);
  }

  function boardData(target, body) {
    const fd = new FormData();
    fd.append('body', body);
    imagePickers.get(target).files.forEach(entry => fd.append('image_tokens', entry.token));
    return fd;
  }

  async function submitBoard(target, body, tag) {
    const picker = imagePickers.get(target);
    if (picker.pending) {
      cancelPending(target);
      return;
    }
    const ticket = {};
    picker.pending = ticket;
    const button = target.querySelector('button[type="submit"]');
    const input = target.querySelector('textarea');
    const tid = target.dataset.boardReplyForm;
    const endpoint = tid ? `/api/board/topics/${tid}/replies` : '/api/board/topics';
    try {
      for (const entry of picker.files) {
        if (entry.error || (entry.token && Date.now() >= entry.expires)) {
          releaseToken(entry.token);
          stageImage(entry);
        }
      }
      if (picker.files.some(entry => !entry.token)) {
        setSendLabel(target, 'board.waiting');
        await Promise.all(picker.files.map(entry => entry.task));
        if (picker.pending !== ticket || !target.isConnected || page.hidden || target.classList.contains('hidden')) return;
        if (picker.files.some(entry => !entry.token)) return;
      }
      picker.sending = true;
      button.disabled = true;
      input.readOnly = true;
      target.setAttribute('aria-busy', 'true');
      setSendLabel(target, 'board.sending');
      const fd = boardData(target, body);
      if (tag) fd.append('tag', tag);
      const controller = new AbortController();
      const timeout = setTimeout(() => controller.abort(), 20000);
      try {
        const res = await fetch(endpoint, { method: 'POST', headers: apiUploadHeaders(), body: fd, signal: controller.signal });
        const data = await res.json().catch(() => ({}));
        if (!res.ok) {
          if (data.detail === 'board.uploadExpired') picker.files.forEach(entry => { entry.expires = 0; });
          throw new Error(boardErrorText(res.status, data.detail));
        }
        picker.files.forEach(entry => { entry.token = ''; });
        target.reset();
        return data;
      } finally {
        clearTimeout(timeout);
      }
    } catch (error) {
      const message = error.name === 'AbortError' || error instanceof TypeError ? t('err.network') : error.message;
      if (target === form) formMsg.textContent = message;
      else notify(message, 'error');
    } finally {
      if (picker.pending === ticket) {
        picker.pending = null;
        picker.sending = false;
        button.disabled = false;
        input.readOnly = false;
        target.removeAttribute('aria-busy');
        setSendLabel(target);
      }
    }
  }

  setupImages(form);

  function authorHtml(item) {
    const name = item.name || ('#' + item.user_num);
    const avatar = item.avatar_url
      ? `<img class="board-avatar" loading="lazy" src="${escapeHtml(item.avatar_url)}" alt="">`
      : `<span class="board-avatar board-avatar-fallback" aria-hidden="true">${escapeHtml(Array.from(name)[0].toUpperCase())}</span>`;
    const badge = item.is_admin ? `<span class="board-admin-badge">${escapeHtml(t('board.admin'))}</span>` : '';
    return `<a class="board-author" data-view-link href="/WebToApp/?u=${item.user_num}" data-board-user="${item.user_num}">${avatar}<span class="board-author-name">${escapeHtml(name)}</span></a>${badge}`;
  }

  function imagesHtml(images) {
    if (!images || !images.length) return '';
    return `<div class="board-images">${images.map((im) =>
      `<a class="board-image-link" href="${escapeHtml(im.url)}" target="_blank" rel="noopener"><img class="board-image" loading="lazy" decoding="async" src="${escapeHtml(im.url)}?thumb=1" alt=""></a>`
    ).join('')}</div>`;
  }

  function likeHtml(item, type) {
    const cls = item.liked ? 'board-like liked' : 'board-like';
    return `<button type="button" class="${cls}" title="${escapeHtml(t('board.like'))}" data-board-like="${type}:${item.id}" aria-pressed="${item.liked ? 'true' : 'false'}">
      <svg viewBox="0 0 24 24" width="14" height="14" fill="${item.liked ? 'currentColor' : 'none'}" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M14 9V5a3 3 0 0 0-3-3l-4 9v11h11.28a2 2 0 0 0 2-1.7l1.38-9a2 2 0 0 0-2-2.3zM7 22H4a2 2 0 0 1-2-2v-7a2 2 0 0 1 2-2h3"/></svg>
      <span class="sr-only">${escapeHtml(t('board.like'))}</span>
      <span class="board-like-count">${item.like_count || 0}</span></button>`;
  }

  function replyHtml(reply) {
    const del = reply.mine
      ? `<button type="button" class="board-del" data-board-del-reply="${reply.id}">${escapeHtml(t('board.delete'))}</button>` : '';
    return `<div class="board-reply" data-board-reply="${reply.id}">
      <div class="board-reply-head">${authorHtml(reply)}<span class="board-when">${escapeHtml(relTime(reply.created_at))}</span>${del}</div>
      <div class="board-reply-body">${escapeHtml(reply.body).replace(/\n/g, '<br>')}</div>
      ${imagesHtml(reply.images)}
      <div class="board-reply-foot">${likeHtml(reply, 'reply')}</div>
    </div>`;
  }

  function topicHtml(topic) {
    const del = topic.mine
      ? `<button type="button" class="board-del" data-board-del-topic="${topic.id}">${escapeHtml(t('board.delete'))}</button>` : '';
    const replies = (topic.replies || []).map(replyHtml).join('');
    const replyToggle = `<button type="button" class="board-reply-toggle" data-board-reply-toggle="${topic.id}" aria-expanded="false" aria-controls="board-reply-${topic.id}">
      <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round" aria-hidden="true"><path d="M3 4h18v13H9l-6 4z"/></svg>
      ${escapeHtml(t('board.reply'))}</button>`;
    return `<article class="board-topic" data-board-topic="${topic.id}">
      <div class="board-topic-head">
        ${authorHtml(topic)}
        <span class="board-tag-chip tag-${escapeHtml(topic.tag)}">${escapeHtml(t('board.tag.' + topic.tag))}</span>
        <span class="board-when">${escapeHtml(relTime(topic.created_at))}</span>
        ${del}
      </div>
      <div class="board-topic-body">${escapeHtml(topic.body).replace(/\n/g, '<br>')}</div>
      ${imagesHtml(topic.images)}
      <div class="board-topic-foot">
        ${likeHtml(topic, 'topic')}
        ${replyToggle}
        <span class="board-reply-count">${topic.reply_count || 0} ${escapeHtml(t('board.replies'))}</span>
      </div>
      <div class="board-replies">${replies}</div>
      <form id="board-reply-${topic.id}" class="board-reply-form hidden" data-board-reply-form="${topic.id}">
        <textarea class="board-reply-input" data-i18n-aria-label="board.replyPlaceholder" aria-label="${escapeHtml(t('board.replyPlaceholder'))}" rows="2" maxlength="500" data-i18n-placeholder="board.replyPlaceholder" placeholder="${escapeHtml(t('board.replyPlaceholder'))}"></textarea>
        <div class="board-form-foot">
          <button type="submit" class="btn-secondary board-reply-submit" data-i18n="board.sendReply">${escapeHtml(t('board.sendReply'))}</button>
        </div>
        <div class="board-previews"></div>
        <p class="board-rules" data-i18n="board.rules">${escapeHtml(t('board.rules'))}</p>
      </form>
    </article>`;
  }

  function restoreReplyForm(draft) {
    const article = listEl.querySelector(`[data-board-topic="${draft.dataset.boardReplyForm}"]`);
    if (!article) return imagePickers.get(draft)?.clear();
    article.querySelector('.board-reply-form').replaceWith(draft);
    article.querySelector('[data-board-reply-toggle]').setAttribute('aria-expanded', String(!draft.classList.contains('hidden')));
  }

  function renderList() {
    const drafts = Array.from(listEl.querySelectorAll('.board-reply-form')).filter(rf => imagePickers.has(rf));
    listEl.innerHTML = items.map(topicHtml).join('');
    drafts.forEach(restoreReplyForm);
    listEl.setAttribute('aria-busy', 'false');
    emptyEl.classList.toggle('hidden', items.length > 0);
    loadMoreBtn.classList.toggle('hidden', !hasMore);
  }

  async function loadBoard(append) {
    if (append && loading) return;
    loading = true;
    const seq = ++reqSeq;
    errorEl.classList.add('hidden');
    listEl.setAttribute('aria-busy', 'true');
    const params = new URLSearchParams({ limit: String(PAGE), offset: append ? String(items.length) : '0' });
    if (currentTag) params.set('tag', currentTag);
    try {
      const initial = !append && !currentTag && takePrefetch('board');
      const res = (initial && await initial.catch(() => null)) || await fetch(`/api/board/topics?${params.toString()}`, { headers: apiHeaders() });
      if (seq !== reqSeq) return;
      if (!res.ok) throw new Error('load failed');
      const data = await res.json();
      if (seq !== reqSeq) return;
      items = append ? items.concat(data.items || []) : (data.items || []);
      hasMore = !!data.has_more;
      renderList();
    } catch (_err) {
      if (seq !== reqSeq) return;
      listEl.setAttribute('aria-busy', 'false');
      if (append) notify(t('board.loadFailed'), 'error');
      else { errorEl.classList.remove('hidden'); emptyEl.classList.add('hidden'); }
    } finally {
      if (seq === reqSeq) loading = false;
    }
  }

  filters.forEach((btn) => {
    btn.addEventListener('click', () => {
      currentTag = btn.dataset.boardFilter || '';
      filters.forEach((b) => {
        const active = b === btn;
        b.classList.toggle('active', active);
        b.setAttribute('aria-pressed', active ? 'true' : 'false');
      });
      items = [];
      listEl.querySelectorAll('.board-reply-form').forEach(rf => imagePickers.get(rf)?.clear());
      listEl.replaceChildren();
      loadMoreBtn.classList.add('hidden');
      loadBoard(false);
    });
  });
  retryBtn.addEventListener('click', () => loadBoard(false));
  loadMoreBtn.addEventListener('click', () => loadBoard(true));

  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    formMsg.textContent = '';
    const tag = (form.querySelector('input[name="board-tag"]:checked') || {}).value || '';
    const body = bodyInput.value.trim();
    if (!tag) { formMsg.textContent = t('board.tagRequired'); return; }
    if (!body) { formMsg.textContent = t('board.emptyBody'); return; }
    if (body.length > 500) { formMsg.textContent = t('board.bodyTooLong'); return; }
    const result = await submitBoard(form, body, tag);
    if (!result?.topic) return;
    countEl.textContent = '0 / 500';
    showComposer(false);
    if (!page.hidden) composer.focus();
    tagHint.dataset.i18n = 'board.tagHint.default';
    tagHint.textContent = t(tagHint.dataset.i18n);
    notify(t('board.posted'), 'success');
    if (currentTag && currentTag !== tag) return;
    if (loading || !errorEl.classList.contains('hidden')) return loadBoard(false);
    if (!items.some(item => item.id === result.topic.id)) {
      items.unshift(result.topic);
      listEl.insertAdjacentHTML('afterbegin', topicHtml(result.topic));
      emptyEl.classList.add('hidden');
    }
  });

  function boardErrorText(status, detail) {
    const code = typeof detail === 'string' ? detail : (detail && detail.code) || '';
    if (status === 429) {
      return code === 'board.hourlyLimit' ? t('board.hourlyLimit') : t('board.tooFast');
    }
    const map = {
      'board.tagRequired': 'board.tagRequired',
      'board.emptyBody': 'board.emptyBody',
      'board.bodyTooLong': 'board.bodyTooLong',
      'board.imageTooLarge': 'board.imageTooLarge',
      'board.imagesTooLarge': 'board.imagesTooLarge',
      'board.tooManyImages': 'board.tooManyImages',
      'board.badImage': 'board.badImage',
      'board.uploadExpired': 'board.uploadExpired',
      'upload.busy': 'upload.busy',
    };
    return t(map[code] || 'board.postFailed');
  }

  listEl.addEventListener('click', async (e) => {
    const likeBtn = e.target.closest('[data-board-like]');
    if (likeBtn) {
      const [type, id] = likeBtn.dataset.boardLike.split(':');
      likeBtn.disabled = true;
      try {
        const res = await fetch(`/api/board/${type}/${id}/like`, { method: 'POST', headers: apiHeaders() });
        if (res.ok) {
          const info = await res.json();
          likeBtn.classList.toggle('liked', info.liked);
          likeBtn.setAttribute('aria-pressed', info.liked ? 'true' : 'false');
          likeBtn.querySelector('.board-like-count').textContent = info.like_count;
          const svg = likeBtn.querySelector('svg');
          if (svg) svg.setAttribute('fill', info.liked ? 'currentColor' : 'none');
          syncItemLike(type, Number(id), info);
        }
      } catch (_err) {}
      finally { likeBtn.disabled = false; }
      return;
    }
    const replyToggle = e.target.closest('[data-board-reply-toggle]');
    if (replyToggle) {
      const tid = replyToggle.dataset.boardReplyToggle;
      const rf = listEl.querySelector(`[data-board-reply-form="${tid}"]`);
      if (rf) {
        const hidden = rf.classList.toggle('hidden');
        replyToggle.setAttribute('aria-expanded', String(!hidden));
        if (!imagePickers.has(rf)) {
          const button = imageButton.cloneNode(true);
          button.querySelector('input').removeAttribute('id');
          rf.querySelector('.board-form-foot').prepend(button);
          setupImages(rf);
        }
        if (hidden) cancelPending(rf);
        if (!hidden) rf.querySelector('textarea').focus();
      }
      return;
    }
    const delTopic = e.target.closest('[data-board-del-topic]');
    if (delTopic) {
      const tid = delTopic.dataset.boardDelTopic;
      if (!(await ask(t('board.confirmDeleteTopic'), { danger: true, okText: t('board.delete') }))) return;
      try {
        const res = await fetch(`/api/board/topics/${tid}`, { method: 'DELETE', headers: apiHeaders() });
        if (res.ok) {
          items = items.filter((i) => String(i.id) !== String(tid));
          renderList();
          notify(t('board.deleted'), 'success');
        } else notify(t('board.deleteFailed'), 'error');
      } catch (_err) { notify(t('board.deleteFailed'), 'error'); }
      return;
    }
    const delReply = e.target.closest('[data-board-del-reply]');
    if (delReply) {
      const rid = delReply.dataset.boardDelReply;
      if (!(await ask(t('board.confirmDeleteReply'), { danger: true, okText: t('board.delete') }))) return;
      try {
        const res = await fetch(`/api/board/replies/${rid}`, { method: 'DELETE', headers: apiHeaders() });
        if (res.ok) {
          const article = delReply.closest('.board-topic');
          const tid = article && article.dataset.boardTopic;
          await refreshTopic(tid);
          notify(t('board.deleted'), 'success');
        } else notify(t('board.deleteFailed'), 'error');
      } catch (_err) { notify(t('board.deleteFailed'), 'error'); }
      return;
    }
  });

  function syncItemLike(type, id, info) {
    const item = items.find((i) => String(i.id) === String(id));
    const liked = type === 'topic' ? item : items.flatMap(topic => topic.replies || []).find(reply => Number(reply.id) === id);
    if (liked) { liked.liked = info.liked; liked.like_count = info.like_count; }
  }

  async function refreshTopic(tid) {
    if (!tid) return;
    try {
      const res = await fetch(`/api/board/topics/${tid}`, { headers: apiHeaders() });
      if (!res.ok) return;
      const data = await res.json();
      const idx = items.findIndex((i) => String(i.id) === String(tid));
      if (idx >= 0 && data.topic) {
        items[idx] = data.topic;
        const article = listEl.querySelector(`[data-board-topic="${tid}"]`);
        if (article) {
          const draft = article.querySelector('.board-reply-form');
          article.outerHTML = topicHtml(data.topic);
          if (imagePickers.has(draft)) restoreReplyForm(draft);
        }
      }
    } catch (_err) {}
  }

  listEl.addEventListener('submit', async (e) => {
    const rf = e.target.closest('[data-board-reply-form]');
    if (!rf) return;
    e.preventDefault();
    const tid = rf.dataset.boardReplyForm;
    const input = rf.querySelector('textarea');
    const body = input.value.trim();
    if (!body) { notify(t('board.emptyBody'), 'error'); input.focus(); return; }
    const result = await submitBoard(rf, body);
    if (!result?.reply) return;
    rf.classList.add('hidden');
    const article = rf.closest('.board-topic');
    const topic = items.find(item => String(item.id) === tid);
    if (!topic || !article) return;
    article.querySelector('[data-board-reply-toggle]').setAttribute('aria-expanded', 'false');
    const replies = topic.replies ||= [];
    if (!replies.some(reply => reply.id === result.reply.id)) {
      replies.push(result.reply);
      topic.reply_count = replies.length;
      article.querySelector('.board-replies').insertAdjacentHTML('beforeend', replyHtml(result.reply));
      article.querySelector('.board-reply-count').textContent = `${replies.length} ${t('board.replies')}`;
    }
  });

  new MutationObserver(() => {
    if (page.hidden) page.querySelectorAll('form').forEach(cancelPending);
  }).observe(page, { attributes: true, attributeFilter: ['hidden'] });

  window.addEventListener('pagehide', event => {
    if (event.persisted) return;
    page.querySelectorAll('form').forEach(target => {
      const picker = imagePickers.get(target);
      if (picker && !picker.sending) picker.clear();
    });
  });

  window.addEventListener('i18n:changed', () => {
    if (!page.hidden && items.length) renderList();
  });

  return () => loadBoard(false);
};
