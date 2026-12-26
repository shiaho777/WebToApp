window.WtaMarket = function ({ t, locale, relTime, getAbsoluteUrl, escapeHtml, languageLabel, notify, takePrefetch, readRenderCache, writeRenderCache }) {
  const marketList = document.getElementById('market-list');
  marketList.addEventListener('error', (event) => {
    const image = event.target;
    if (!(image instanceof HTMLImageElement) || !image.closest('.market-card-icon')) return;
    image.hidden = true;
  }, true);
  const layouts = document.querySelectorAll('.catalog-view [data-layout]');
  const layoutKey = 'webtoapp-market-view';

  function showLayout(layout) {
    marketList.dataset.layout = layout;
    for (const button of layouts) {
      button.setAttribute('aria-pressed', String(button.dataset.layout === layout));
    }
  }

  let preferredLayout;
  try { preferredLayout = localStorage.getItem(layoutKey); } catch {}
  showLayout(preferredLayout === 'list' ? 'list' : 'grid');
  for (const button of layouts) {
    button.addEventListener('click', () => {
      const layout = button.dataset.layout;
      if (marketList.dataset.layout === layout) return;
      showLayout(layout);
      if (!matchMedia('(prefers-reduced-motion: reduce)').matches && marketList.animate) {
        marketList.animate([{ opacity: .45, translate: '0 6px' }, { opacity: 1, translate: '0 0' }],
          { duration: 280, easing: 'cubic-bezier(.2,.85,.3,1)' });
      }
      try { localStorage.setItem(layoutKey, layout); } catch {}
    });
  }

  const marketEmpty = document.getElementById('market-empty');
  const marketSearchInput = document.getElementById('market-search');
  const marketSortSelect = document.getElementById('market-sort');
  const marketLanguageSelect = document.getElementById('market-language');
  const marketCount = document.getElementById('market-count');
  const marketResetBtn = document.getElementById('market-reset');
  let marketSearchTimer = null;
  let marketRequestSeq = 0;
  let marketAbort = null;
  const marketError = document.getElementById('market-error');
  const marketRetryBtn = document.getElementById('market-retry');

  let lastMarketItems = [];
  let marketTotal = null;
  let marketHasMore = false;
  const marketLoadMoreBtn = document.getElementById('market-load-more');

  function marketHostOf(item) {
    try {
      return new URL(item.target_url || '').hostname.replace(/^www\./, '');
    } catch (_err) {
      return String(item.target_url || '');
    }
  }

  function marketFiltering() {
    const activeTag = document.querySelector('[data-market-tag].active');
    return !!marketSearchInput.value.trim()
      || !!(activeTag && activeTag.dataset.marketTag)
      || !!(marketLanguageSelect && marketLanguageSelect.value);
  }

  function syncMarketReset() {
    if (marketResetBtn) marketResetBtn.hidden = !marketFiltering();
  }

  function renderMarket(items, append, animate = false) {
    marketCount.textContent = marketTotal == null ? '' : t('market.count', { n: marketTotal });
    const list = Array.isArray(items) ? items : [];
    lastMarketItems = append ? lastMarketItems.concat(list) : list;
    if (!append) marketList.innerHTML = '';
    marketEmpty.classList.toggle('hidden', lastMarketItems.length > 0);
    const emptyText = marketEmpty.querySelector('p');
    if (emptyText) {
      const filtering = marketFiltering();
      const key = !lastMarketItems.length && filtering ? 'market.noMatches' : 'market.empty';
      emptyText.setAttribute('data-i18n', key);
      emptyText.textContent = t(key);
    }
    const fragment = document.createDocumentFragment();
    list.forEach((item, index) => {
      const publicPath = getAbsoluteUrl(item.public_path || `/a/${item.app_id}`);
      const tags = Array.isArray(item.tags) ? item.tags.slice(0, 4) : [];
      const tagChips = tags.map((tag) => `<span class="market-tag">${escapeHtml(tag)}</span>`).join('');
      const langChip = `<span class="market-tag market-lang">${escapeHtml(languageLabel(item.language_category || 'und'))}</span>`;
      const letter = `<span class="market-card-letter" aria-hidden="true">${escapeHtml((item.name || item.app_id || '?').charAt(0).toUpperCase())}</span>`;
      const iconHtml = item.icon_url
        ? `${letter}<img src="${escapeHtml(item.icon_preview_url || item.icon_url)}" alt="" loading="lazy" decoding="async">`
        : letter;
      const creatorAvatar = item.creator_avatar_url
        ? `<img class="market-creator-avatar" src="${escapeHtml(item.creator_avatar_url)}" alt="" loading="lazy">`
        : `<span class="market-creator-avatar avatar-fallback" aria-hidden="true">${escapeHtml((item.creator_name || '#').charAt(0).toUpperCase())}</span>`;
      const creatorHtml = item.creator_num
        ? `<a class="market-creator" data-view-link href="/WebToApp/?u=${encodeURIComponent(item.creator_num)}" data-user-num="${encodeURIComponent(item.creator_num)}">
             ${creatorAvatar}<span class="market-creator-name">${escapeHtml(item.creator_name || '#' + item.creator_num)}</span>
           </a>`
        : '';
      const ratingHtml = item.rating_count
        ? `<span class="market-card-rating"><span class="market-star">★</span>${Number(item.rating_avg).toFixed(1)}<span class="market-rating-cnt">(${Number(item.rating_count).toLocaleString(locale())})</span></span>`
        : `<span class="market-card-rating is-empty"><span class="market-star market-star-off">★</span><span class="market-rating-cnt">${escapeHtml(t('market.noRatings'))}</span></span>`;
      const createdIso = item.created_at || item.updated_at || '';
      const publishedRel = relTime(createdIso);
      const publishedAbs = absoluteTime(createdIso);
      const visits = Number(item.visit_count || 0).toLocaleString(locale());
      const downloads = Number(item.download_count || 0).toLocaleString(locale());
      const card = document.createElement('article');
      card.className = 'market-card';
      card.classList.toggle('motion-reveal', animate);
      if (animate) card.style.setProperty('--entry-delay', Math.min(260, index * 28) + 'ms');
      card.innerHTML = `
        <div class="market-card-head">
          <div class="market-card-icon">${iconHtml}</div>
          <div class="market-card-heading">
            <h3 class="market-card-name">${escapeHtml(item.name || item.app_id)}</h3>
            <p class="market-card-host">
              <span class="market-card-host-name">${escapeHtml(marketHostOf(item))}</span>
              ${publishedRel ? `<span class="market-card-dot" aria-hidden="true">·</span><span class="market-card-time" title="${escapeHtml(publishedAbs)}">${escapeHtml(publishedRel)}</span>` : ''}
            </p>
          </div>
          ${ratingHtml}
        </div>
        ${item.description ? `<p class="market-card-desc">${escapeHtml(item.description)}</p>` : ''}
        <div class="market-card-tags">${langChip}${tagChips}</div>
        <div class="market-card-foot">
          ${creatorHtml || `<span class="market-card-anon">${escapeHtml(t('profile.anon'))}</span>`}
          <span class="market-card-stats">
            <span class="market-card-stat" title="${escapeHtml(t('market.visits', { n: visits }))}">
              <svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7-10-7-10-7z"/><circle cx="12" cy="12" r="2.6"/></svg>
              ${visits}
            </span>
            <span class="market-card-stat" title="${escapeHtml(t('market.downloads', { n: downloads }))}">
              <svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3v12"/><path d="m7 11 5 5 5-5"/><path d="M4 20h16"/></svg>
              ${downloads}
            </span>
          </span>
        </div>
        <a class="market-card-open" target="_blank" rel="noopener noreferrer" href="${escapeHtml(publicPath)}">${escapeHtml(t('market.open'))}</a>
      `;
      fragment.appendChild(card);
    });
    marketList.appendChild(fragment);
    if (marketLoadMoreBtn) marketLoadMoreBtn.classList.toggle('hidden', !marketHasMore);
  }

  function absoluteTime(iso) {
    const ts = Date.parse(iso || '');
    if (!ts) return '';
    try {
      return new Intl.DateTimeFormat(locale(), {
        dateStyle: 'medium',
        timeStyle: 'short',
      }).format(ts);
    } catch (_err) {
      return String(iso || '');
    }
  }

  const MARKET_PAGE_SIZE = 24;

  async function loadMarket(options = {}) {
    if (marketList.closest('[hidden]')) return;
    const append = options.append === true;
    const activeTab = document.querySelector('[data-market-tag].active');
    const tag = activeTab ? activeTab.dataset.marketTag : '';
    syncMarketReset();
    const params = new URLSearchParams();
    if (tag) params.set('tag', tag);
    if (marketSearchInput.value.trim()) params.set('search', marketSearchInput.value.trim());
    if (marketLanguageSelect && marketLanguageSelect.value) params.set('language', marketLanguageSelect.value);
    params.set('sort', marketSortSelect.value || 'newest');
    if (!append) {
      const url = new URL(location.href);
      for (const key of ['tag', 'search', 'language', 'sort']) {
        const value = params.get(key);
        if (value && !(key === 'sort' && value === 'newest')) url.searchParams.set(key, value);
        else url.searchParams.delete(key);
      }
      if (url.href !== location.href) history.replaceState(history.state, '', url);
    }
    params.set('limit', String(MARKET_PAGE_SIZE));
    params.set('offset', String(append ? lastMarketItems.length : 0));
    const defaultQuery = !append
      && !tag
      && !marketSearchInput.value.trim()
      && !(marketLanguageSelect && marketLanguageSelect.value)
      && (marketSortSelect.value || 'newest') === 'newest';
    const cached = defaultQuery ? readRenderCache('market') : null;
    const cachedItems = cached && Array.isArray(cached.items) ? cached.items : null;
    const seq = ++marketRequestSeq;
    if (marketAbort) marketAbort.abort();
    const controller = typeof AbortController === 'function' ? new AbortController() : null;
    marketAbort = controller;
    marketList.setAttribute('aria-busy', 'true');
    if (marketLoadMoreBtn) marketLoadMoreBtn.disabled = true;
    if (cachedItems && cachedItems.length) {
      marketHasMore = cached.has_more === true;
      marketTotal = cached.total ?? cachedItems.length;
      marketError.classList.add('hidden');
      renderMarket(cachedItems, false);
    }
    try {
      const prefetched = defaultQuery ? takePrefetch('market') : null;
      let res;
      try {
        res = prefetched ? await prefetched : await fetch(`/api/market?${params.toString()}`, controller ? { signal: controller.signal } : undefined);
      } catch (_err) {
        res = await fetch(`/api/market?${params.toString()}`, controller ? { signal: controller.signal } : undefined);
      }
      if (!res.ok) throw new Error('market failed');
      const data = await res.json();
      if (seq !== marketRequestSeq) return;
      const items = data.items || [];
      marketHasMore = data.has_more === true;
      marketTotal = data.total ?? items.length;
      marketError.classList.add('hidden');
      renderMarket(items, append, options.animate === true);
      if (defaultQuery) {
        writeRenderCache('market', { items, total: data.total, has_more: marketHasMore });
      }
    } catch (err) {
      if (seq !== marketRequestSeq || (err && err.name === 'AbortError')) return;
      if (append && lastMarketItems.length) {
        notify(t('market.loadFailed'), 'error');
      } else if (cachedItems && cachedItems.length) {
        marketError.classList.remove('hidden');
      } else {
        marketTotal = null;
        marketHasMore = false;
        renderMarket([]);
        marketEmpty.classList.add('hidden');
        marketError.classList.remove('hidden');
      }
    } finally {
      if (seq === marketRequestSeq) {
        marketList.removeAttribute('aria-busy');
        marketAbort = null;
        if (marketLoadMoreBtn) marketLoadMoreBtn.disabled = false;
      }
    }
  }

  const marketTabs = Array.from(document.querySelectorAll('[data-market-tag]'));
  function selectMarketTab(tab) {
    marketTabs.forEach((el) => {
      const active = el === tab;
      el.classList.toggle('active', active);
      el.setAttribute('aria-pressed', active ? 'true' : 'false');
    });
  }
  selectMarketTab(marketTabs.find((el) => el.classList.contains('active')) || marketTabs[0]);
  marketTabs.forEach((tab) => {
    tab.addEventListener('click', () => {
      if (tab.classList.contains('active')) return;
      selectMarketTab(tab);
      loadMarket({ animate: true });
    });
  });

  marketSearchInput.addEventListener('input', () => {
    syncMarketReset();
    if (marketSearchTimer) clearTimeout(marketSearchTimer);
    marketSearchTimer = setTimeout(() => loadMarket({ animate: true }), 250);
  });

  marketSortSelect.addEventListener('change', () => loadMarket({ animate: true }));
  if (marketLanguageSelect) marketLanguageSelect.addEventListener('change', () => loadMarket({ animate: true }));
  if (marketResetBtn) {
    marketResetBtn.addEventListener('click', () => {
      marketSearchInput.value = '';
      if (marketLanguageSelect) marketLanguageSelect.value = '';
      selectMarketTab(marketTabs[0]);
      loadMarket({ animate: true });
    });
  }
  if (marketRetryBtn) marketRetryBtn.addEventListener('click', () => loadMarket());
  if (marketLoadMoreBtn) marketLoadMoreBtn.addEventListener('click', () => loadMarket({ append: true, animate: true }));
  if (marketLoadMoreBtn && 'IntersectionObserver' in window) {
    const marketMoreObserver = new IntersectionObserver((entries) => {
      if (!entries.some((entry) => entry.isIntersecting)) return;
      if (!marketHasMore) return;
      if (marketList.getAttribute('aria-busy') === 'true') return;
      loadMarket({ append: true });
    }, { rootMargin: '320px' });
    marketMoreObserver.observe(marketLoadMoreBtn);
  }


  window.addEventListener('i18n:changed', () => {
    if (marketTotal != null) renderMarket(lastMarketItems);
  });
  return function openMarket(purged = []) {
    if (purged.length) {
      marketRequestSeq++;
      if (marketAbort) marketAbort.abort();
      takePrefetch('market');
      writeRenderCache('market', null);
      const remaining = lastMarketItems.filter(item => !purged.includes(item.app_id));
      if (marketTotal != null) marketTotal -= lastMarketItems.length - remaining.length;
      renderMarket(remaining, false);
    }
    if (marketList.closest('[hidden]')) return;
    const params = new URLSearchParams(location.search);
    marketSearchInput.value = params.get('search') || '';
    marketSortSelect.value = params.get('sort') || 'newest';
    if (!marketSortSelect.value) marketSortSelect.value = 'newest';
    marketLanguageSelect.value = params.get('language') || '';
    selectMarketTab(marketTabs.find(tab => tab.dataset.marketTag === params.get('tag')) || marketTabs[0]);
    return loadMarket();
  };
};
