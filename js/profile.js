window.WtaProfile = function ({ t, locale, escapeHtml, takePrefetch, apiHeaders, notify }) {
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

  function paintNavAvatar(profile) {
    if (!profile) return;
    profileSelfNum = profile.user_num;
    if (profile.avatar_url) {
      profileBtnAvatar.src = profile.avatar_url;
      profileBtnAvatar.classList.remove('hidden');
      profileBtnIcon.classList.add('hidden');
    }
  }

  function profileShowMessage(msg) {
    profileMsg.textContent = msg || '';
  }

  function profileSetAvatar(url, name, num) {
    const has = !!url;
    profileAvatarImg.classList.toggle('hidden', !has);
    profileAvatarFallback.classList.toggle('hidden', has);
    if (has) {
      profileAvatarImg.src = url;
    } else {
      profileAvatarFallback.textContent = num ? `#${num}` : (name || '#').charAt(0).toUpperCase();
    }
  }

  function profileRenderApps(apps, mine) {
    const list = Array.isArray(apps) ? apps : [];
    profileAppsEl.innerHTML = list.length
      ? list.map((a) => {
          const path = a.public_path || `/a/${a.app_id}`;
          const icon = a.icon_url
            ? `<img src="${escapeHtml(a.icon_url)}" alt="" loading="lazy">`
            : '<span class="profile-app-dot"></span>';
          const visKey = a.visibility === 'private' ? 'publish.linkOnly'
            : a.visibility === 'public' ? 'history.visibilityPublic' : '';
          const vis = mine && visKey
            ? `<em class="profile-app-vis">${escapeHtml(t(visKey))}</em>` : '';
          return `<a class="profile-app" href="${escapeHtml(path)}" target="_blank" rel="noopener noreferrer">${icon}<span>${escapeHtml(a.name || a.app_id)}</span>${vis}</a>`;
        }).join('')
      : `<p class="profile-apps-empty">${escapeHtml(t('profile.noApps'))}</p>`;
  }

  function profileRender(profile, apps, mine) {
    if (!profile) return;
    const name = profile.name || t('profile.anon');
    profileNameView.textContent = name;
    profileNumEl.textContent = `#${profile.user_num}`;
    profileJoinedEl.textContent = profile.created_at
      ? t('profile.joined', { d: new Date(profile.created_at).toLocaleDateString(locale()) })
      : '';
    profileSetAvatar(profile.avatar_url, name, profile.user_num);
    profileVisBadge.textContent = t('profile.publicView');
    profileVisBadge.classList.toggle('hidden', mine);
    profileBioView.innerHTML = profile.bio_md ? window.wtaMd(profile.bio_md) : '';
    profileAppsLabel.textContent = t(mine ? 'profile.myApps' : 'profile.publicApps');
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
      const res = await fetch(mine ? '/api/me' : `/api/users/${encodeURIComponent(num)}`);
      if (!res.ok) throw new Error('load failed');
      const data = await res.json();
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
      page.dataset.state = 'error';
      profileShowMessage(t('profile.loadFailed'));
    } finally {
      if (seq === profileLoadSeq) page.removeAttribute('aria-busy');
    }
  }

  const cachedProfile = profileCacheRead();
  if (cachedProfile) paintNavAvatar(cachedProfile);
  const prefetchedMe = takePrefetch('me');
  (prefetchedMe || fetch('/api/me')).then((r) => (r.ok ? r.json() : null)).then((d) => {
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
      if (displayed?.mine) {
        displayed.profile.avatar_url = data.avatar_url;
        profileSetAvatar(data.avatar_url, profileNameView.textContent, profileSelfNum);
      }
      const merged = profileCacheRead() || { user_num: profileSelfNum };
      merged.avatar_url = data.avatar_url;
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
  window.addEventListener('i18n:changed', () => {
    if (!page.hidden && displayed && profileEditForm.classList.contains('hidden')) {
      profileRender(displayed.profile, displayed.apps, displayed.mine);
    }
  });
  return openProfile;
};
