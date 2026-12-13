window.WtaBoard = function ({ t, relTime, escapeHtml, notify, ask, apiHeaders, apiUploadHeaders }) {
  const page = document.getElementById('board-page');
  const composer = document.getElementById('board-composer');
  const form = document.getElementById('board-form');
  const bodyInput = document.getElementById('board-body');
  const countEl = document.getElementById('board-count');
  const imageButton = form.querySelector('.board-img-btn');
  const submitBtn = document.getElementById('board-submit');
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

  function setupImages(target) {
    const files = [];
    imagePickers.set(target, { files, addFiles });
    const input = target.querySelector('input[type="file"]');
    const acceptedTypes = input.accept.split(',');
    const hint = document.createElement('span');
    hint.className = 'board-drop-hint';
    hint.dataset.i18n = 'board.dropImages';
    hint.textContent = t('board.dropImages');
    input.closest('.board-img-btn').after(hint);
    const previews = target.querySelector('.board-previews');
    const count = target.querySelector('.board-image-count');
    const updateCount = () => { count.textContent = `${files.length} / ${MAX_IMAGES}`; };
    updateCount();

    function addFiles(selected) {
      let total = files.reduce((sum, file) => sum + file.size, 0);
      for (const file of selected) {
        if (files.length >= MAX_IMAGES) { notify(t('board.tooManyImages'), 'error'); break; }
        const supported = file.type ? acceptedTypes.includes(file.type) : /\.(png|jpe?g|webp)$/i.test(file.name);
        if (!supported || !file.size) { notify(t('board.badImage'), 'error'); continue; }
        if (file.size > MAX_TOTAL) { notify(t('board.imageTooLarge'), 'error'); continue; }
        if (total + file.size > MAX_TOTAL) { notify(t('board.imagesTooLarge'), 'error'); break; }
        files.push(file);
        total += file.size;
        const wrap = document.createElement('span');
        wrap.className = 'board-preview';
        const img = document.createElement('img');
        img.alt = file.name;
        img.onload = img.onerror = () => URL.revokeObjectURL(img.src);
        img.src = URL.createObjectURL(file);
        const rm = document.createElement('button');
        rm.type = 'button';
        rm.className = 'board-preview-rm';
        rm.textContent = '×';
        rm.dataset.i18nAriaLabel = 'board.removeImage';
        rm.setAttribute('aria-label', t('board.removeImage'));
        rm.addEventListener('click', () => {
          files.splice(files.indexOf(file), 1);
          wrap.remove();
          updateCount();
        });
        wrap.append(img, rm);
        previews.appendChild(wrap);
      }
      updateCount();
    }

    input.addEventListener('change', () => {
      addFiles(input.files);
      input.value = '';
    });

    target.addEventListener('reset', () => {
      files.length = 0;
      previews.replaceChildren();
      updateCount();
    });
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

  function boardData(target, body) {
    const fd = new FormData();
    fd.append('body', body);
    imagePickers.get(target).files.forEach((file) => fd.append('images', file, file.name));
    return fd;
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
      `<a class="board-image-link" href="${escapeHtml(im.url)}" target="_blank" rel="noopener"><img class="board-image" loading="lazy" src="${escapeHtml(im.url)}" alt=""></a>`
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
    if (!article) return;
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
      const res = await fetch(`/api/board/topics?${params.toString()}`, { headers: apiHeaders() });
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
    submitBtn.disabled = true;
    const fd = boardData(form, body);
    fd.append('tag', tag);
    try {
      const res = await fetch('/api/board/topics', { method: 'POST', headers: apiUploadHeaders(), body: fd });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        formMsg.textContent = boardErrorText(res.status, data.detail);
        return;
      }
      bodyInput.value = '';
      countEl.textContent = '0 / 500';
      form.reset();
      showComposer(false);
      if (!page.hidden) composer.focus();
      tagHint.dataset.i18n = 'board.tagHint.default';
      tagHint.textContent = t(tagHint.dataset.i18n);
      notify(t('board.posted'), 'success');
      items = [];
      await loadBoard(false);
    } catch (_err) {
      formMsg.textContent = t('board.postFailed');
    } finally {
      submitBtn.disabled = false;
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
    const btn = rf.querySelector('button[type="submit"]');
    if (btn.disabled) return;
    const fd = boardData(rf, body);
    btn.disabled = true;
    rf.inert = true;
    try {
      const res = await fetch(`/api/board/topics/${tid}/replies`, { method: 'POST', headers: apiUploadHeaders(), body: fd });
      if (res.ok) {
        rf.reset();
        rf.classList.add('hidden');
        const toggle = rf.closest('.board-topic').querySelector('[data-board-reply-toggle]');
        toggle.setAttribute('aria-expanded', 'false');
        await refreshTopic(tid);
      } else {
        const data = await res.json().catch(() => ({}));
        notify(boardErrorText(res.status, data.detail), 'error');
      }
    } catch (_err) {
      notify(t('board.postFailed'), 'error');
    } finally {
      rf.inert = false;
      btn.disabled = false;
    }
  });

  window.addEventListener('i18n:changed', () => {
    if (!page.hidden && items.length) renderList();
  });

  return () => loadBoard(false);
};
