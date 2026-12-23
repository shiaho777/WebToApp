window.WtaProfile = function ({ t, locale, relTime, languageLabel, escapeHtml, takePrefetch, apiHeaders, notify }) {
  const page = document.getElementById('profile-page');
  const profileBtnAvatar = document.getElementById('profile-btn-avatar');
  const profileBtnIcon = document.getElementById('profile-btn-icon');
  const profileAvatarImg = document.getElementById('profile-avatar');
  const profileAvatarFallback = document.getElementById('profile-avatar-fallback');
  const avatarUploadBtn = document.getElementById('avatar-upload-btn');
  const avatarFile = document.getElementById('avatar-file');
  const profileNameView = document.getElementById('profile-name-view');
  const profileNumEl = document.getElementById('profile-num');
  const profileVisBadge = document.getElementById('profile-vis-badge');
  const profileJoinedEl = document.getElementById('profile-joined');
  const profileBioView = document.getElementById('profile-bio-view');
  const profileMsg = document.getElementById('profile-msg');
  const profileEditForm = document.getElementById('profile-edit');
  const profileNameInput = document.getElementById('profile-name-input');
  const profileBioInput = document.getElementById('profile-bio-input');
  const profileEditCancel = document.getElementById('profile-edit-cancel');
  const profileEditBtn = document.getElementById('profile-edit-btn');
  const profileAppsLabel = document.getElementById('profile-apps-label');
  const profileAppsEl = document.getElementById('profile-apps');
  const profileAppsCount = document.getElementById('profile-apps-count');
  const profileAppsSort = document.getElementById('profile-apps-sort');
  const profileStatsEl = document.getElementById('profile-stats');
  const profileCopyLink = document.getElementById('profile-copy-link');
  const PROFILE_CACHE_KEY = 'webtoapp-profile-v1';
  let profileSelfNum = null;
  let profileLoadSeq = 0;
  let displayed = null;
  let requestedUser = null;

  function profileCacheRead() {
    try { return JSON.parse(localStorage.getItem(PROFILE_CACHE_KEY)) || null; } catch (_e) { return null; }
  }

  function profileCacheWrite(profile) {
    try {
      localStorage.setItem(PROFILE_CACHE_KEY, JSON.stringify({
        user_num: profile.user_num, name: profile.name || '', avatar_url: profile.avatar_url || null,
      }));
    } catch (_e) {}
  }

  profileBtnAvatar.addEventListener('error', () => {
    profileBtnAvatar.classList.add('hidden');
    profileBtnIcon.classList.remove('hidden');
  });

  function paintNavAvatar(profile) {
    if (!profile) return;
    profileSelfNum = profile.user_num;
    profileBtnAvatar.classList.toggle('hidden', !profile.avatar_url);
    profileBtnIcon.classList.toggle('hidden', !!profile.avatar_url);
    if (profile.avatar_url) profileBtnAvatar.src = profile.avatar_url;
  }

  function profileShowMessage(msg) {
    profileMsg.textContent = msg || '';
  }

  const anonymousIcon = profileAvatarFallback.querySelector('svg');
  profileAvatarImg.addEventListener('error', () => {
    profileAvatarImg.classList.add('hidden');
    profileAvatarFallback.classList.remove('hidden');
  });

  function profileSetAvatar(url, name) {
    const initial = Array.from((name || '').trim())[0];
    profileAvatarFallback.replaceChildren(initial ? initial.toUpperCase() : anonymousIcon);
    profileAvatarImg.classList.toggle('hidden', !url);
    profileAvatarFallback.classList.toggle('hidden', !!url);
    if (url) profileAvatarImg.src = url;
  }

  function profileHostOf(item) {
    try {
      return new URL(item.target_url || '').hostname.replace(/^www\./, '');
    } catch (_err) {
      return String(item.target_url || '');
    }
  }

  function profileSorted(apps) {
    const list = (Array.isArray(apps) ? apps : []).slice();
    const mode = profileAppsSort ? profileAppsSort.value : 'newest';
    if (mode === 'downloads') {
      list.sort((a, b) => Number(b.download_count || 0) - Number(a.download_count || 0));
    } else if (mode === 'visits') {
      list.sort((a, b) => Number(b.visit_count || 0) - Number(a.visit_count || 0));
    } else {
      list.sort((a, b) => String(b.created_at || '').localeCompare(String(a.created_at || '')));
    }
    return list;
  }

  function profileRenderStats(apps) {
    const list = Array.isArray(apps) ? apps : [];
    const visits = list.reduce((sum, a) => sum + Number(a.visit_count || 0), 0);
    const downloads = list.reduce((sum, a) => sum + Number(a.download_count || 0), 0);
    const rated = list.filter((a) => Number(a.rating_count || 0) > 0);
    const ratingCount = rated.reduce((sum, a) => sum + Number(a.rating_count || 0), 0);
    const ratingAvg = ratingCount
      ? (rated.reduce((sum, a) => sum + Number(a.rating_avg || 0) * Number(a.rating_count || 0), 0) / ratingCount).toFixed(1)
      : '—';
    const tiles = [
      [t('profile.statApps'), list.length.toLocaleString(locale())],
      [t('profile.statVisits'), visits.toLocaleString(locale())],
      [t('profile.statDownloads'), downloads.toLocaleString(locale())],
      [t('profile.statRating'), ratingAvg],
    ];
    profileStatsEl.innerHTML = tiles.map(([label, value]) => `
      <div class="profile-stat">
        <dt>${escapeHtml(label)}</dt>
        <dd>${escapeHtml(value)}</dd>
      </div>`).join('');
  }

  profileAppsEl.addEventListener('error', (event) => {
    if (event.target.matches('.market-card-icon img')) event.target.hidden = true;
  }, true);

  function profileRenderApps(apps, mine) {
    const list = profileSorted(apps);
    profileAppsSort.classList.toggle('hidden', list.length < 2);
    profileAppsCount.textContent = list.length
      ? t('market.count', { n: list.length.toLocaleString(locale()) })
      : '';
    if (!list.length) {
      profileAppsEl.innerHTML = `<p class="profile-apps-empty">${escapeHtml(t('profile.noApps'))}</p>`;
      return;
    }
    profileAppsEl.innerHTML = list.map((a) => {
      const name = a.name || a.app_id || '?';
      const path = a.public_path || `/a/${a.app_id}`;
      const image = a.icon_url
        ? `<img src="${escapeHtml(a.icon_preview_url || a.icon_url)}" alt="" loading="lazy" decoding="async">`
        : '';
      const icon = `<span class="market-card-letter" aria-hidden="true">${escapeHtml(Array.from(String(name))[0].toUpperCase())}</span>${image}`;
      const ratingHtml = Number(a.rating_count || 0) > 0
        ? `<span class="market-card-rating"><span class="market-star">★</span>${Number(a.rating_avg).toFixed(1)}<span class="market-rating-cnt">(${Number(a.rating_count).toLocaleString(locale())})</span></span>`
        : `<span class="market-card-rating is-empty"><span class="market-star market-star-off">★</span><span class="market-rating-cnt">${escapeHtml(t('market.noRatings'))}</span></span>`;
      const tagChips = (Array.isArray(a.tags) ? a.tags.slice(0, 4) : [])
        .map((tag) => `<span class="market-tag">${escapeHtml(tag)}</span>`).join('');
      const langChip = `<span class="market-tag market-lang">${escapeHtml(languageLabel(a.language_category || 'und'))}</span>`;
      const visKey = a.visibility === 'private' ? 'publish.linkOnly'
        : a.visibility === 'public' ? 'history.visibilityPublic' : '';
      const vis = mine && visKey
        ? `<span class="profile-app-vis">${escapeHtml(t(visKey))}</span>` : '';
      const published = relTime(a.created_at || a.updated_at || '');
      const visits = Number(a.visit_count || 0).toLocaleString(locale());
      const downloads = Number(a.download_count || 0).toLocaleString(locale());
      return `
        <article class="market-card profile-app-card">
          <div class="market-card-head">
            <div class="market-card-icon">${icon}</div>
            <div class="market-card-heading">
              <h3 class="market-card-name" title="${escapeHtml(name)}">${escapeHtml(name)}</h3>
              <p class="market-card-host">${escapeHtml(profileHostOf(a))}</p>
            </div>
            ${ratingHtml}
          </div>
          ${a.description ? `<p class="market-card-desc">${escapeHtml(a.description)}</p>` : ''}
          <div class="market-card-tags">${langChip}${tagChips}${vis}</div>
          <div class="market-card-foot">
            <span class="profile-app-date">${escapeHtml(published)}</span>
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
          <a class="market-card-open" target="_blank" rel="noopener noreferrer" href="${escapeHtml(path)}">${escapeHtml(t('market.open'))}</a>
        </article>`;
    }).join('');
  }

  function profileRender(profile, apps, mine) {
    if (!profile) return;
    const name = profile.name || t('profile.anon');
    profileNameView.textContent = name;
    profileNumEl.textContent = `#${profile.user_num}`;
    profileJoinedEl.textContent = profile.created_at
      ? t('profile.joined', { d: new Date(profile.created_at).toLocaleDateString(locale()) })
      : '';
    profileSetAvatar(profile.avatar_url, profile.name);
    profileVisBadge.textContent = t('profile.publicView');
    profileVisBadge.classList.toggle('hidden', mine);
    profileBioView.innerHTML = profile.bio_md ? window.wtaMd(profile.bio_md) : '';
    profileAppsLabel.textContent = t(mine ? 'profile.myApps' : 'profile.publicApps');
    profileRenderStats(apps);
    profileRenderApps(apps, mine);
    avatarUploadBtn.classList.toggle('hidden', !mine);
    profileEditBtn.classList.toggle('hidden', !mine);
    profileEditForm.classList.add('hidden');
    profileShowMessage('');
  }

  async function openProfile(num) {
    profileShowMessage('');
    const mine = num == null || (profileSelfNum != null && Number(num) === profileSelfNum);
    requestedUser = num;
    displayed = null;
    page.dataset.state = 'loading';
    page.setAttribute('aria-busy', 'true');
    const seq = ++profileLoadSeq;
    try {
      const initial = mine && initialFullProfile;
      initialFullProfile = null;
      let data = initial && await initial;
      if (!data || !Array.isArray(data.apps)) {
        const res = await fetch(mine ? '/api/me' : `/api/users/${encodeURIComponent(num)}`);
        if (!res.ok) throw new Error('load failed');
        data = await res.json();
      }
      if (seq !== profileLoadSeq) return;
      if (mine && data.profile) {
        profileCacheWrite(data.profile);
        paintNavAvatar(data.profile);
      }
      displayed = { ...data, mine };
      page.dataset.state = 'ready';
      profileRender(data.profile, data.apps, mine);
    } catch (_err) {
      if (seq !== profileLoadSeq) return;
      profileNameView.textContent = '—';
      profileAppsEl.innerHTML = '';
      profileStatsEl.innerHTML = '';
      profileAppsCount.textContent = '';
      page.dataset.state = 'error';
      profileShowMessage(t('profile.loadFailed'));
    } finally {
      if (seq === profileLoadSeq) page.removeAttribute('aria-busy');
    }
  }

  const cachedProfile = profileCacheRead();
  if (cachedProfile) paintNavAvatar(cachedProfile);
  const prefetchedMe = takePrefetch('me');
  const initialMe = (prefetchedMe || fetch('/api/me?summary=1')).then(r => r.ok ? r.json() : null).catch(() => null);
  const query = new URLSearchParams(location.search);
  let initialFullProfile = query.get('view') === 'profile' && !query.has('u') ? initialMe : null;
  initialMe.then((d) => {
    if (d && d.profile) {
      profileCacheWrite(d.profile);
      paintNavAvatar(d.profile);
    }
  }).catch(() => {});
  profileEditBtn.addEventListener('click', () => {
    profileEditForm.classList.remove('hidden');
    profileEditBtn.classList.add('hidden');
    profileMsg.textContent = '';
    profileNameInput.value = displayed?.profile.name || '';
    profileBioInput.value = displayed?.profile.bio_md || '';
    profileNameInput.focus();
  });
  profileEditCancel.addEventListener('click', () => {
    profileEditForm.classList.add('hidden');
    profileEditBtn.classList.remove('hidden');
    profileShowMessage('');
    profileEditBtn.focus();
  });
  profileEditForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    const saveBtn = profileEditForm.querySelector('button[type=submit]');
    if (saveBtn && saveBtn.disabled) return;
    if (saveBtn) saveBtn.disabled = true;
    try {
      const res = await fetch('/api/me/profile', {
        method: 'POST',
        headers: apiHeaders(),
        body: JSON.stringify({ name: profileNameInput.value.trim(), bio_md: profileBioInput.value }),
      });
      const data = await res.json().catch(() => ({}));
      if (res.ok) {
        profileShowMessage(t('profile.saved'));
        profileEditForm.classList.add('hidden');
        profileEditBtn.classList.remove('hidden');
        if (!page.hidden && displayed?.mine) openProfile(requestedUser);
      } else {
        profileShowMessage(t(`profile.${data.detail || 'invalid_name'}`));
      }
    } catch (_err) {
      notify(t('profile.saveFailed'), 'error');
    } finally {
      if (saveBtn) saveBtn.disabled = false;
    }
  });
  avatarUploadBtn.addEventListener('click', () => avatarFile.click());
  avatarFile.addEventListener('change', async () => {
    const file = avatarFile.files && avatarFile.files[0];
    if (!file) return;
    const fd = new FormData();
    fd.append('file', file);
    avatarUploadBtn.disabled = true;
    try {
      const res = await fetch('/api/me/avatar', { method: 'POST', body: fd });
      if (!res.ok) throw new Error('avatar failed');
      const data = await res.json();
      const avatarUrl = data.avatar_preview_url || data.avatar_url;
      if (displayed?.mine) {
        displayed.profile.avatar_url = avatarUrl;
        profileSetAvatar(avatarUrl, displayed.profile.name);
      }
      const merged = profileCacheRead() || { user_num: profileSelfNum };
      merged.avatar_url = avatarUrl;
      profileCacheWrite(merged);
      paintNavAvatar(merged);
    } catch (_err) {
      profileShowMessage(t('profile.avatarFailed'));
      notify(t('profile.avatarFailed'), 'error');
    } finally {
      avatarUploadBtn.disabled = false;
      avatarFile.value = '';
    }
  });

  document.getElementById('profile-retry').addEventListener('click', () => openProfile(requestedUser));
  profileAppsSort.addEventListener('change', () => {
    if (displayed) profileRenderApps(displayed.apps, displayed.mine);
  });
  profileCopyLink.addEventListener('click', async () => {
    const num = displayed && displayed.profile ? displayed.profile.user_num : profileSelfNum;
    if (num == null) return;
    const url = new URL(window.location.href);
    url.search = '';
    url.hash = '';
    url.searchParams.set('u', String(num));
    try {
      await navigator.clipboard.writeText(url.toString());
      profileShowMessage(t('history.copied'));
    } catch (_err) {
      notify(t('err.copyManual'), 'error');
    }
  });
  window.addEventListener('i18n:changed', () => {
    if (!page.hidden && displayed && profileEditForm.classList.contains('hidden')) {
      profileRender(displayed.profile, displayed.apps, displayed.mine);
    }
  });
  return openProfile;
};
