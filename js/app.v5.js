/* ============================================================
   WebToApp — Frontend Logic
   Zero dependencies. Every function earns its place.
   ============================================================ */

(function () {
  'use strict';

  const setMotionVisible = window.WtaMotion?.setVisible || ((element, visible) => element.classList.toggle('hidden', !visible));
  const resizeWithMotion = window.WtaMotion?.resize || ((_element, update) => update());
  // --- Short-lived render cache ---
  // The APIs are fast at the origin but can spend seconds behind the CDN.
  // Paint the last real response immediately, then replace it with fresh data.
  const RENDER_CACHE_PREFIX = 'webtoapp-render-cache-v1:';
  const RENDER_CACHE_TTL_MS = 24 * 60 * 60 * 1000;

  function readRenderCache(name) {
    try {
      const raw = window.localStorage.getItem(RENDER_CACHE_PREFIX + name);
      if (!raw) return null;
      const entry = JSON.parse(raw);
      if (!entry || typeof entry.ts !== 'number') return null;
      if (Date.now() - entry.ts > RENDER_CACHE_TTL_MS) return null;
      return entry.value;
    } catch (_err) {
      return null;
    }
  }

  function writeRenderCache(name, value) {
    try {
      window.localStorage.setItem(RENDER_CACHE_PREFIX + name, JSON.stringify({ ts: Date.now(), value }));
    } catch (_err) {
      // Storage may be unavailable or full; the cache is optional.
    }
  }

  // --- Counter Animation ---
  const reducedMotionQuery = window.matchMedia
    ? window.matchMedia('(prefers-reduced-motion: reduce)')
    : null;

  function animateCount(el, target, duration = 1800) {
    const fmt = (n) => n.toLocaleString('en-US');
    if (reducedMotionQuery && reducedMotionQuery.matches) {
      el.textContent = fmt(target);
      return;
    }
    const start = performance.now();
    const tick = (now) => {
      const progress = Math.min((now - start) / duration, 1);
      const eased = 1 - Math.pow(1 - progress, 3);
      el.textContent = fmt(Math.floor(target * eased));
      if (progress < 1) requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
  }

  const animatedCounters = new WeakSet();
  const counterObserver = new IntersectionObserver((entries) => {
    entries.forEach(e => {
      if (e.isIntersecting) {
        const target = parseInt(e.target.dataset.count);
        if (!Number.isNaN(target) && !animatedCounters.has(e.target)) {
          animateCount(e.target, target);
          animatedCounters.add(e.target);
        }
        counterObserver.unobserve(e.target);
      }
    });
  }, { threshold: 0.5 });
  document.querySelectorAll('[data-count]').forEach(el => counterObserver.observe(el));

  function paintHomepageStats(stats, animate) {
    const mappings = [
      ['stat-generated-apps', stats.generatedApps],
      ['stat-downloads', stats.downloads],
      ['stat-views', stats.views],
    ];
    mappings.forEach(([id, value]) => {
      const el = document.getElementById(id);
      if (!el || Number.isNaN(Number(value))) return;
      const target = Number(value);
      el.dataset.count = String(target);
      if (animate) {
        el.textContent = '0';
        animatedCounters.delete(el);
        animateCount(el, target);
      } else {
        el.textContent = target.toLocaleString('en-US');
      }
      // A painted (cached) value must not be animated from zero later.
      animatedCounters.add(el);
    });
  }

  async function loadHomepageStats() {
    const cached = readRenderCache('stats');
    if (cached) paintHomepageStats(cached, false);
    try {
      const prefetched = takePrefetch('stats');
      const res = prefetched ? await prefetched : await fetch('/api/stats');
      if (!res.ok) throw new Error('Failed to load stats');
      const stats = await res.json();
      paintHomepageStats(stats, !cached);
      writeRenderCache('stats', stats);
    } catch (_err) {
      // Leave the cached/zero values in place rather than inventing numbers.
    }
  }


  // --- DOM refs ---
  const urlInput = document.getElementById('url-input');
  const distillBtn = document.getElementById('distill-btn');
  const distillBtnLabel = distillBtn.querySelector('[data-i18n]');
  const workspace = document.getElementById('workspace');
  const analysisBody = document.getElementById('analysis-body');
  const analysisStatus = document.getElementById('analysis-status');
  const appNameInput = document.getElementById('app-name');
  const appDescInput = document.getElementById('app-desc');
  const aboutTextInput = document.getElementById('about-text');
  const aboutImagesInput = document.getElementById('about-images-input');
  const aboutImagesName = document.getElementById('about-images-name');
  const aboutImagesPreview = document.getElementById('about-images-preview');
  const aboutImagesClear = document.getElementById('about-images-clear');
  const appNameSourceNote = document.getElementById('app-name-source-note');
  const appColorInput = document.getElementById('app-color');
  const customIconInput = document.getElementById('custom-icon-input');
  const customIconFileName = document.getElementById('custom-icon-file-name');
  const customIconPreview = document.getElementById('custom-icon-preview');
  const customIconPlaceholder = document.getElementById('custom-icon-placeholder');
  const customIconClearBtn = document.getElementById('custom-icon-clear');
  const iconMissingNote = document.getElementById('icon-missing-note');
  const androidVersionNameInput = document.getElementById('android-version-name');
  const androidVersionCodeInput = document.getElementById('android-version-code');
  const androidPackagePrefixInput = document.getElementById('android-package-prefix');
  const immersiveFullscreenInput = document.getElementById('feature-immersive-fullscreen');
  const desktopModeInput = document.getElementById('feature-desktop-mode');
  const windowsWidthInput = document.getElementById('windows-window-width');
  const windowsHeightInput = document.getElementById('windows-window-height');
  const windowsMaximizedInput = document.getElementById('windows-window-maximized');
  const linuxWidthInput = document.getElementById('linux-window-width');
  const linuxHeightInput = document.getElementById('linux-window-height');
  const linuxMaximizedInput = document.getElementById('linux-window-maximized');
  const colorHex = document.getElementById('color-hex');
  const generateBtn = document.getElementById('generate-btn');
  const updateFields = document.getElementById('app-update-fields');
  const updateUrlField = document.getElementById('app-update-url-field');
  const updateUrl = document.getElementById('app-update-url');
  const updateHtmlField = document.getElementById('app-update-html-field');
  const updateHtml = document.getElementById('app-update-html');
  const resultTitle = document.getElementById('result-title');
  const resultPanel = document.getElementById('result-panel');
  const appLink = document.getElementById('app-link');
  const copyBtn = document.getElementById('copy-btn');
  const previewFrame = document.getElementById('preview-frame');
  const resultPreview = document.getElementById('result-preview');
  const resultDownload = document.getElementById('result-download');
  const resultPublish = document.getElementById('result-publish');
  const resultVisibility = document.getElementById('result-visibility');
  const pendingBuildList = document.getElementById('pending-builds');
  const configPanel = document.getElementById('config-panel');
  const pageContent = document.getElementById('page-content');
  const visibilityHint = document.getElementById('visibility-hint');
  document.getElementById('platform-outputs').open = window.matchMedia('(min-width: 1181px)').matches;
  const platformConfig = configPanel.querySelector('.platform-config');
  const configGrid = configPanel.querySelector('.config-grid');
  const configActions = configPanel.querySelector('.config-actions');
  const buildProgress = document.getElementById('build-progress');
  const buildProgressFill = document.getElementById('build-progress-fill');
  const buildProgressElapsed = document.getElementById('build-progress-elapsed');
  const buildSteps = document.getElementById('build-steps');
  const buildPlatforms = document.getElementById('build-platforms');
  const buildError = document.getElementById('build-error');
  const buildErrorText = document.getElementById('build-error-text');
  const buildRetryBtn = document.getElementById('build-retry-btn');
  const buildOutput = document.getElementById('build-output');
  const outputName = document.getElementById('output-name');
  const outputIcon = document.getElementById('output-icon');
  const outputInitial = document.getElementById('output-initial');
  const buildTimer = document.getElementById('build-timer');
  const buildReconnect = document.getElementById('build-reconnect');
  const platformCount = document.getElementById('platform-count');
  const historyList = document.getElementById('history-list');
  const historyEmpty = document.getElementById('history-empty');
  const historyExportBtn = document.getElementById('history-export-btn');
  const historyImportBtn = document.getElementById('history-import-btn');
  const historyImportInput = document.getElementById('history-import-input');
  const historyManageBtn = document.getElementById('history-manage-btn');
  const tagsPicker = document.getElementById('tags-picker');
  const tagCustomInput = document.getElementById('tag-custom-input');
  const tagAdd = document.getElementById('tag-add');
  const tagCount = document.getElementById('tag-count');


  const historySelectBar = document.getElementById('history-select-bar');
  const historySelectAll = document.getElementById('history-select-all');
  const historySelectCount = document.getElementById('history-select-count');
  const historyDeleteSelectedBtn = document.getElementById('history-delete-selected-btn');
  const historyCancelSelectBtn = document.getElementById('history-cancel-select-btn');
  const historyToggleBtn = document.getElementById('history-toggle-btn');
  const historyStats = document.getElementById('history-stats');
  const visibilityPrivateBtn = document.getElementById('visibility-private-btn');
  const visibilityPublicBtn = document.getElementById('visibility-public-btn');
  const modeUrlBtn = document.getElementById('mode-url-btn');
  const modeHtmlBtn = document.getElementById('mode-html-btn');
  const createSource = document.querySelector('.create-source');
  const urlInputWrap = document.getElementById('url-input-wrap');
  const htmlInputWrap = document.getElementById('html-input-wrap');
  const htmlFileInput = document.getElementById('html-file-input');
  const htmlDropzone = document.getElementById('html-dropzone');
  const htmlFileLabel = document.getElementById('html-file-label');
  const htmlFileHint = document.getElementById('html-file-hint');
  const htmlUploadProgress = document.getElementById('html-upload-progress');
  const htmlUploadRetry = document.getElementById('html-upload-retry');
  const htmlFileError = document.getElementById('html-file-error');
  const htmlFileErrorReason = document.getElementById('html-file-error-reason');
  let currentUrl = '';
  let inputMode = 'url'; // 'url' | 'html'
  let htmlFile = null;
  // Chunked-upload session (#341): one staged upload feeds both the
  // analysis and the build, so a large file is streamed only once.
  let htmlUploadSession = null;
  let activeHtmlRequest = null;
  const HTML_CHUNK_BYTES = 128 * 1024;
  const HTML_CHUNK_THRESHOLD = 256 * 1024;
  let editingApp = null;
  let pendingAutoScrollTimer = null;
  let revealAfterAnalysis = false;
  let customIconDataUrl = '';
  // About-fold images: null = untouched (rebuilds keep stored images),
  // [] = user cleared, [...] = replacement data URLs (max 3).
  let aboutImageDataUrls = null;
  let detectedIconDataUrl = '';
  let siteIconPreview = null;
  let restoreIconDataUrl = '';
  let restoreIconLabel = '';
  let restoreIconFileName = '';
  let lastHistoryItems = [];
  let historySelectMode = false;
  let historyExpanded = false;
  const HISTORY_PREVIEW_COUNT = 5;
  const historySelected = new Set();
  let analysisPending = false;
  let analysisSequence = 0;
  let nameEditedAt = -1;
  let colorEditedAt = -1;
  let iconEditedAt = -1;
  let resultApp = null;
  // A finished build turns the hero button into "finish creating", which
  // resets the page in place instead of forcing a reload (#325).
  let creationDone = false;
  // Link visibility for the build: Public lists in the market, Private keeps
  // the link working without a listing. Public is the default (#345).
  let currentVisibility = 'public';
  const pendingBuilds = new Map();
  const pendingBuildPrefix = 'webtoapp-build:';
  const pendingBuildMaxAge = 24 * 60 * 60 * 1000;
  const selectedTags = new Set();

  // --- App language picker ---
  const LANGUAGES = [
    { code: 'en', name: 'English' },
    { code: 'zh', name: '中文' },
    { code: 'ja', name: '日本語' },
    { code: 'ko', name: '한국어' },
    { code: 'ar', name: 'العربية' },
    { code: 'ru', name: 'Русский' },
    { code: 'es', name: 'Español' },
    { code: 'pt', name: 'Português' },
    { code: 'fr', name: 'Français' },
    { code: 'de', name: 'Deutsch' },
  ];
  const LANGUAGE_CODES = new Set(LANGUAGES.map((item) => item.code));
  const langPrimaryGrid = document.getElementById('lang-primary-grid');
  const langAdditionalGrid = document.getElementById('lang-additional-grid');
  const langAdditionalWrap = document.getElementById('lang-additional-wrap');
  const langMultilingual = document.getElementById('lang-multilingual');
  const languagePicker = document.getElementById('language-picker');
  const initialUiLanguage = window.I18n && window.I18n.current;
  let primaryLanguage = LANGUAGE_CODES.has(initialUiLanguage) ? initialUiLanguage : 'en';
  let multilingual = false;
  const additionalLanguages = new Set();

  function languageLabel(code) {
    if (code === 'mul') return t('language.mul');
    if (code === 'other') return t('language.other');
    if (code === 'und') return t('language.und');
    const found = LANGUAGES.find((item) => item.code === code);
    return found ? found.name : code;
  }

  function currentLanguages() {
    return multilingual ? [primaryLanguage, ...Array.from(additionalLanguages)] : [primaryLanguage];
  }

  function hasValidLanguages() {
    return !multilingual || additionalLanguages.size > 0;
  }

  function renderLanguagePicker() {
    if (langPrimaryGrid) {
      langPrimaryGrid.querySelectorAll('[data-lang]').forEach((chip) => {
        chip.setAttribute('aria-pressed', chip.dataset.lang === primaryLanguage ? 'true' : 'false');
      });
    }
    if (langMultilingual) {
      langMultilingual.checked = multilingual;
      const disabled = primaryLanguage === 'und';
      langMultilingual.disabled = disabled;
      const label = langMultilingual.closest('.lang-multi-toggle');
      if (label) label.classList.toggle('is-disabled', disabled);
    }
    if (langAdditionalWrap) langAdditionalWrap.classList.toggle('hidden', !multilingual);
    if (langAdditionalGrid) {
      langAdditionalGrid.querySelectorAll('[data-add-lang]').forEach((chip) => {
        const code = chip.dataset.addLang;
        chip.setAttribute('aria-pressed', additionalLanguages.has(code) ? 'true' : 'false');
        chip.disabled = code === primaryLanguage;
      });
    }
  }

  function setLanguageSelection(codes) {
    const list = Array.isArray(codes) ? codes.map((code) => String(code || '').toLowerCase()) : [];
    const validPrimary = list.find((code) => LANGUAGE_CODES.has(code) || code === 'other' || code === 'und');
    primaryLanguage = validPrimary || 'en';
    additionalLanguages.clear();
    list.forEach((code) => {
      if (code !== primaryLanguage && (LANGUAGE_CODES.has(code) || code === 'other')) {
        additionalLanguages.add(code);
      }
    });
    multilingual = additionalLanguages.size > 0 && primaryLanguage !== 'und';
    if (!multilingual) additionalLanguages.clear();
    renderLanguagePicker();
  }

  if (langPrimaryGrid) {
    langPrimaryGrid.addEventListener('click', (event) => {
      const chip = event.target.closest('[data-lang]');
      if (!chip) return;
      primaryLanguage = chip.dataset.lang;
      additionalLanguages.delete(primaryLanguage);
      if (primaryLanguage === 'und') {
        multilingual = false;
        additionalLanguages.clear();
      }
      renderLanguagePicker();
    });
  }
  if (langAdditionalGrid) {
    langAdditionalGrid.addEventListener('click', (event) => {
      const chip = event.target.closest('[data-add-lang]');
      if (!chip || chip.disabled) return;
      const code = chip.dataset.addLang;
      if (additionalLanguages.has(code)) additionalLanguages.delete(code);
      else additionalLanguages.add(code);
      renderLanguagePicker();
    });
  }
  if (langMultilingual) {
    langMultilingual.addEventListener('change', () => {
      if (primaryLanguage === 'und') {
        langMultilingual.checked = false;
        return;
      }
      multilingual = langMultilingual.checked;
      if (!multilingual) additionalLanguages.clear();
      renderLanguagePicker();
    });
  }
  renderLanguagePicker();
  // edit_token is the only proof of app ownership — visibility/URL edits
  // require it server-side, so persist it across reloads like the fingerprint.
  const EDIT_TOKENS_KEY = 'webtoapp-edit-tokens-v1';
  let editTokens = {};
  try { editTokens = JSON.parse(localStorage.getItem(EDIT_TOKENS_KEY) || '{}') || {}; } catch (e) { editTokens = {}; }
  function saveEditTokens() {
    try { localStorage.setItem(EDIT_TOKENS_KEY, JSON.stringify(editTokens)); } catch (e) {}
  }
  function saveBuildEditToken(appId, token) {
    try {
      const stored = JSON.parse(localStorage.getItem(EDIT_TOKENS_KEY) || '{}') || {};
      editTokens = { ...editTokens, ...stored };
    } catch (_err) {}
    editTokens[appId] = token;
    saveEditTokens();
  }

  let restoreIconButtonLabel = '';
  let deviceFingerprint = '';
  const DEVICE_STORAGE_KEY = 'webtoapp-device-fingerprint-v1';
  const DEVICE_COOKIE_KEY = 'webtoapp_device_fingerprint';
  const t = (key, params) => (window.I18n ? window.I18n.t(key, params) : key);
  const locale = () => (window.I18n ? window.I18n.locale() : 'en-US');
  function takePrefetch(name) {
    const bucket = window.__wtaPrefetch;
    if (!bucket || !bucket[name]) return null;
    const promise = bucket[name];
    try { delete bucket[name]; } catch (_err) { bucket[name] = null; }
    return promise;
  }
  restoreIconButtonLabel = t('icon.noRestore');

  function normalizeFeatureOptions(raw) {
    const options = raw && typeof raw === 'object' ? raw : {};
    const immersiveFullscreen = options['feature-immersive-fullscreen'] === true || options.feature_immersive_fullscreen === true;
    const desktopMode = options['feature-desktop-mode'] === true || options.feature_desktop_mode === true;
    const windowOpts = {};
    ['windows', 'linux'].forEach((prefix) => {
      windowOpts[`${prefix}-window-width`] = sanitizeWindowSize(
        options[`${prefix}-window-width`] != null ? options[`${prefix}-window-width`] : options[`${prefix}_window_width`]
      );
      windowOpts[`${prefix}-window-height`] = sanitizeWindowSize(
        options[`${prefix}-window-height`] != null ? options[`${prefix}-window-height`] : options[`${prefix}_window_height`]
      );
      windowOpts[`${prefix}-window-maximized`] =
        options[`${prefix}-window-maximized`] === true || options[`${prefix}_window_maximized`] === true;
    });
    return {
      immersiveFullscreen,
      desktopMode,
      ...windowOpts,
    };
  }

  function applyFeatureOptionsToForm(raw) {
    const options = normalizeFeatureOptions(raw);
    immersiveFullscreenInput.checked = options.immersiveFullscreen;
    desktopModeInput.checked = options.desktopMode;
    syncInputValue(windowsWidthInput, options['windows-window-width'] ? String(options['windows-window-width']) : '');
    syncInputValue(windowsHeightInput, options['windows-window-height'] ? String(options['windows-window-height']) : '');
    windowsMaximizedInput.checked = options['windows-window-maximized'];
    syncInputValue(linuxWidthInput, options['linux-window-width'] ? String(options['linux-window-width']) : '');
    syncInputValue(linuxHeightInput, options['linux-window-height'] ? String(options['linux-window-height']) : '');
    linuxMaximizedInput.checked = options['linux-window-maximized'];
  }

  function collectFeatureOptions() {
    const featureOptions = normalizeFeatureOptions({
      'feature-immersive-fullscreen': immersiveFullscreenInput.checked,
      'feature-desktop-mode': desktopModeInput.checked,
      'windows-window-width': windowsWidthInput.value,
      'windows-window-height': windowsHeightInput.value,
      'windows-window-maximized': windowsMaximizedInput.checked,
      'linux-window-width': linuxWidthInput.value,
      'linux-window-height': linuxHeightInput.value,
      'linux-window-maximized': linuxMaximizedInput.checked,
    });
    return {
      'feature-immersive-fullscreen': featureOptions.immersiveFullscreen,
      'feature-desktop-mode': featureOptions.desktopMode,
      'windows-window-width': featureOptions['windows-window-width'],
      'windows-window-height': featureOptions['windows-window-height'],
      'windows-window-maximized': featureOptions['windows-window-maximized'],
      'linux-window-width': featureOptions['linux-window-width'],
      'linux-window-height': featureOptions['linux-window-height'],
      'linux-window-maximized': featureOptions['linux-window-maximized'],
    };
  }

  function cancelPendingAutoScroll() {
    revealAfterAnalysis = false;
    if (pendingAutoScrollTimer) {
      clearTimeout(pendingAutoScrollTimer);
      pendingAutoScrollTimer = null;
    }
  }

  function isMostlyInViewport(el, threshold = 0.7) {
    if (!el) return true;
    const rect = el.getBoundingClientRect();
    const viewportHeight = window.innerHeight || document.documentElement.clientHeight;
    const visibleTop = Math.max(rect.top, 0);
    const visibleBottom = Math.min(rect.bottom, viewportHeight);
    const visibleHeight = Math.max(0, visibleBottom - visibleTop);
    const targetHeight = Math.max(1, Math.min(rect.height, viewportHeight));
    return (visibleHeight / targetHeight) >= threshold;
  }

  // A freshly revealed workspace must land at the top of the viewport, or the
  // generate button below the fold goes unnoticed (#327).
  const WORKSPACE_REVEAL_VISIBILITY = 0.9;

  function revealBuildOutput() {
    cancelPendingAutoScroll();
    pendingAutoScrollTimer = window.setTimeout(() => {
      pendingAutoScrollTimer = null;
      if (!buildOutput.getClientRects().length) return;
      const rect = buildOutput.getBoundingClientRect();
      if (rect.top >= nav.getBoundingClientRect().bottom && rect.bottom <= window.innerHeight) return;
      buildOutput.scrollIntoView({ behavior: reducedMotionQuery?.matches ? 'instant' : 'smooth', block: 'start' });
    }, 60);
  }

  // Reveal the workspace *and* keep the generate button on screen: aligning
  // the panel top under the sticky nav can still leave the button under the
  // fold in a short window (#339).
  function scheduleWorkspaceReveal(delay = 120) {
    cancelPendingAutoScroll();
    pendingAutoScrollTimer = window.setTimeout(() => {
      pendingAutoScrollTimer = null;
      if (!workspace.getClientRects().length) return;
      const viewportH = window.innerHeight || document.documentElement.clientHeight;
      const navOffset = parseFloat(window.getComputedStyle(workspace).scrollMarginTop) || 0;
      const panelTop = window.scrollY + workspace.getBoundingClientRect().top - navOffset;
      const button = generateBtn.getBoundingClientRect();
      revealAfterAnalysis = analysisPending;
      const actionsHeight = configActions.getBoundingClientRect().height;
      const nameBottom = appNameInput.getBoundingClientRect().bottom;
      const contentBottom = analysisBody.querySelector('.analysis-notice')
        ? button.bottom : Math.max(button.bottom, nameBottom + actionsHeight);
      const buttonTarget = button.height ? window.scrollY + contentBottom + 16 - viewportH : 0;
      const panelNeedsScroll = !isMostlyInViewport(workspace, WORKSPACE_REVEAL_VISIBILITY);
      const buttonNeedsScroll = button.height > 0 && button.bottom > viewportH - 8;
      if (!panelNeedsScroll && !buttonNeedsScroll) return;
      const target = Math.max(panelTop, buttonTarget);
      if (target <= window.scrollY + 4) return;
      window.scrollTo({ top: target, behavior: 'smooth' });
    }, delay);
  }

  configPanel.addEventListener('focusin', ({ target }) => {
    if (configActions.contains(target) || !target.matches('input, textarea, button, summary')) return;
    requestAnimationFrame(() => {
      if (document.activeElement !== target) return;
      const field = target.matches('input[type="file"].sr-only') ? target.nextElementSibling : target;
      const rect = field.getBoundingClientRect();
      if (rect.bottom > configActions.getBoundingClientRect().top || rect.top < nav.getBoundingClientRect().bottom) {
        field.scrollIntoView({ behavior: 'instant', block: 'center' });
      }
    });
  });

  function sanitizeAndroidVersionName(value) {
    const cleaned = String(value || '').replace(/[^0-9A-Za-z._-]/g, '').replace(/^[._-]+|[._-]+$/g, '');
    return cleaned || '1.0.0';
  }

  function sanitizeAndroidVersionCode(value) {
    if (value === null || value === undefined) return '';
    if (String(value).trim() === '') return '';
    const parsed = parseInt(String(value || '').trim(), 10);
    return Number.isFinite(parsed) && parsed > 0 ? parsed : '';
  }

  // Desktop shell window dimension (px). '' = browser default (no flag).
  function sanitizeWindowSize(value) {
    if (value === null || value === undefined) return '';
    if (String(value).trim() === '') return '';
    const parsed = parseInt(String(value).trim(), 10);
    if (!Number.isFinite(parsed)) return '';
    return Math.max(320, Math.min(7680, parsed));
  }

  function sanitizeAndroidPackagePrefix(value) {
    const raw = String(value || '').toLowerCase();
    const parts = raw.split('.').map((chunk) => {
      let token = chunk.replace(/[^a-z0-9_]/g, '');
      if (!token) return '';
      if (/^[0-9]/.test(token)) token = `p${token}`;
      return token;
    }).filter(Boolean);
    return parts.length >= 2 ? parts.join('.') : 'com.webtoapp';
  }

  function getDeviceFingerprint() {
    function syncFingerprintCookie(value) {
      if (!value) return;
      const secure = window.location.protocol === 'https:' ? '; Secure' : '';
      document.cookie = `${DEVICE_COOKIE_KEY}=${encodeURIComponent(value)}; Max-Age=31536000; Path=/; SameSite=Lax${secure}`;
    }
    try {
      const existing = window.localStorage.getItem(DEVICE_STORAGE_KEY);
      if (existing) {
        syncFingerprintCookie(existing);
        return existing;
      }
      const bytes = new Uint8Array(16);
      window.crypto.getRandomValues(bytes);
      const created = Array.from(bytes, (value) => value.toString(16).padStart(2, '0')).join('');
      window.localStorage.setItem(DEVICE_STORAGE_KEY, created);
      syncFingerprintCookie(created);
      return created;
    } catch (_err) {
      const fallback = `volatile-${Date.now().toString(16)}`;
      syncFingerprintCookie(fallback);
      return fallback;
    }
  }

  function apiHeaders() {
    return {
      'Content-Type': 'application/json',
      'X-Device-Fingerprint': deviceFingerprint,
    };
  }

  // Multipart uploads must not carry a JSON Content-Type; the browser sets
  // the multipart boundary itself.
  function apiUploadHeaders() {
    return { 'X-Device-Fingerprint': deviceFingerprint };
  }

  function apiErrorMessage(detail, fallbackKey) {
    if (detail && typeof detail === 'object') {
      if (detail.code) {
        const params = { msg: detail.message || '' };
        if (detail.limit != null) params.limit = detail.limit;
        if (detail.threshold != null) params.size = formatBytes(Number(detail.threshold) || 0);
        const translated = t(detail.code, params);
        if (translated !== detail.code) return translated;
      }
      if (detail.message) return String(detail.message);
      return t(fallbackKey);
    }
    if (typeof detail === 'string' && detail) return detail;
    return t(fallbackKey);
  }

  function setVisibility(scope) {
    currentVisibility = scope === 'private' ? 'private' : 'public';
    visibilityHint.dataset.i18n = currentVisibility === 'public' ? 'config.publicHint' : 'config.privateHint';
    visibilityHint.textContent = t(visibilityHint.dataset.i18n);
    visibilityPublicBtn.classList.toggle('active', currentVisibility === 'public');
    visibilityPrivateBtn.classList.toggle('active', currentVisibility === 'private');
    visibilityPublicBtn.setAttribute('aria-pressed', String(currentVisibility === 'public'));
    visibilityPrivateBtn.setAttribute('aria-pressed', String(currentVisibility === 'private'));
  }
  visibilityPublicBtn.addEventListener('click', () => setVisibility('public'));
  visibilityPrivateBtn.addEventListener('click', () => setVisibility('private'));
  setVisibility('public');

  function setInputMode(mode) {
    clearAppUpdate();
    setCreationDone(false);
    const nextMode = mode === 'html' ? 'html' : 'url';
    if (nextMode !== inputMode) {
      stopHtmlRequest();
      setHtmlFileError('');
      urlInputWrap.classList.add('is-mode-switched');
      analysisSequence += 1;
      analysisPending = false;
      generateBtn.disabled = buildInFlight;
      workspace.classList.add('hidden');
    }
    inputMode = nextMode;
    modeUrlBtn.classList.toggle('active', inputMode === 'url');
    modeHtmlBtn.classList.toggle('active', inputMode === 'html');
    modeUrlBtn.setAttribute('aria-pressed', String(inputMode === 'url'));
    modeHtmlBtn.setAttribute('aria-pressed', String(inputMode === 'html'));
    urlInputWrap.classList.toggle('hidden', inputMode === 'html');
    htmlInputWrap.classList.toggle('hidden', inputMode !== 'html');
  }

  // --- Platform tabs (per-platform settings) ---
  // Only Android currently exposes extra knobs (they drive the real APK
  // build); the other panels document their fixed shells + shared-settings
  // reuse. IDs of the Android inputs are unchanged so the submit path below
  // keeps working untouched.
  const platformTabs = Array.from(document.querySelectorAll('[data-platform-tab]'));
  const platformPanels = Array.from(document.querySelectorAll('[data-platform-panel]'));
  function selectPlatformTab(name, focusTab) {
    const target = String(name || 'android');
    platformTabs.forEach((tab) => {
      const active = tab.dataset.platformTab === target;
      tab.classList.toggle('active', active);
      tab.setAttribute('aria-selected', active ? 'true' : 'false');
      tab.tabIndex = active ? 0 : -1;
      if (active && focusTab) tab.focus();
    });
    resizeWithMotion(platformPanels[0]?.parentElement, () => {
      platformPanels.forEach((panel) => {
        panel.hidden = panel.dataset.platformPanel !== target;
      });
    });
  }
  platformTabs.forEach((tab) => {
    tab.addEventListener('click', () => selectPlatformTab(tab.dataset.platformTab, false));
    tab.addEventListener('keydown', (e) => {
      if (e.key !== 'ArrowRight' && e.key !== 'ArrowLeft') return;
      e.preventDefault();
      const dir = e.key === 'ArrowRight' ? 1 : -1;
      const rtl = document.documentElement.dir === 'rtl';
      const next = platformTabs[(platformTabs.indexOf(tab) + (rtl ? -dir : dir) + platformTabs.length) % platformTabs.length];
      if (next) selectPlatformTab(next.dataset.platformTab, true);
    });
  });

  function formatBytes(bytes) {
    const n = Number(bytes || 0);
    if (n >= 1024 * 1024) return `${(n / (1024 * 1024)).toFixed(1)} MB`;
    if (n >= 1024) return `${(n / 1024).toFixed(1)} KB`;
    return `${n} B`;
  }

  // The server reports HtmlUploadError in English; map the ones a creator can
  // actually hit so the inline message reads in their own language (#327).
  const HTML_UPLOAD_ERRORS = {
    'Archive must contain index.html at its root': 'htmlUpload.err.noIndex',
    'Only .html, .htm and .zip uploads are supported': 'htmlUpload.err.type',
    'Uploaded file is empty': 'htmlUpload.err.empty',
    'Uploaded file is too large': 'htmlUpload.err.tooLarge',
    'File is not a valid zip archive': 'htmlUpload.err.notZip',
    'Archive is empty': 'htmlUpload.err.emptyArchive',
  };

  // Returns the translated reason plus whether the "single .html / zip with
  // index.html" hint applies. A size or gateway rejection is not about the
  // file's shape, so that hint would be wrong there (#333).
  function htmlUploadFailure(detail, status) {
    if (detail && typeof detail === 'object' && detail.code === 'htmlUpload.tooLarge') {
      const limit = Number(detail.limit);
      return {
        message: Number.isFinite(limit) && limit > 0
          ? t('htmlUpload.tooLarge', { limit: formatBytes(limit) })
          : t('htmlUpload.err.tooLarge'),
        hint: false,
      };
    }
    if (detail && typeof detail === 'object' && detail.code === 'htmlUpload.largeQuota') {
      return { message: apiErrorMessage(detail, 'err.generateFailed'), hint: false };
    }
    // nginx answers an oversized body with its own HTML page, so the JSON
    // parse failed but the status still says why.
    if (status === 413) return { message: t('htmlUpload.err.tooLarge'), hint: false };
    const raw = detail && typeof detail === 'object' ? String(detail.message || '') : '';
    const key = raw ? HTML_UPLOAD_ERRORS[raw] : '';
    if (!key && !detail && status >= 500) {
      // A gateway timeout on a slow upload looks like a failed request here.
      return { message: t('err.network'), hint: false };
    }
    return { message: key ? t(key) : apiErrorMessage(detail, 'err.generateFailed'), hint: true };
  }

  function setHtmlFileError(message, options = {}) {
    if (!htmlFileError) return;
    htmlDropzone.classList.toggle('has-error', Boolean(message));
    htmlUploadRetry.classList.add('hidden');
    htmlFileErrorReason.textContent = message || '';
    const hint = htmlFileError.querySelector('[data-i18n]');
    if (hint) hint.classList.toggle('hidden', !message || options.hint === false);
    htmlFileError.classList.toggle('hidden', !message);
  }

  function resetHtmlFile() {
    discardHtmlUpload();
    htmlFile = null;
    htmlFileInput.value = '';
    htmlDropzone.classList.remove('has-file');
    htmlFileLabel.textContent = t('mode.htmlPick');
    htmlFileHint.textContent = t('mode.htmlHint');
    setHtmlFileError('');
  }

  async function attachHistoryItem(appId) {
    const value = String(appId || '').trim();
    if (!value) return null;
    const res = await fetch(`/api/history/attach/${encodeURIComponent(value)}`, {
      method: 'POST',
      headers: apiHeaders(),
    });
    if (!res.ok) throw new Error('attach failed');
    return res.json();
  }

  function formatHistoryTime(value) {
    if (!value) return t('history.justNow');
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return t('history.justNow');
    return date.toLocaleString(locale(), {
      year: 'numeric',
      month: 'numeric',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    });
  }

  function getAbsoluteUrl(pathOrUrl) {
    if (!pathOrUrl) return '';
    try {
      return new URL(pathOrUrl, window.location.origin).toString();
    } catch (_err) {
      return String(pathOrUrl || '');
    }
  }

  function escapeHtml(value) {
    return String(value || '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function setIconMissingNote(visible) {
    if (!iconMissingNote) return;
    iconMissingNote.classList.toggle('hidden', !visible);
  }

  function fillIconPreview(dataUrl, label, emptyPlaceholder) {
    if (dataUrl) {
      customIconDataUrl = dataUrl;
      customIconPreview.src = dataUrl;
      customIconPreview.parentElement.classList.add('has-image');
      customIconPlaceholder.textContent = label || t('icon.refilled');
      setIconMissingNote(false);
      syncRestoreIconButton();
      return;
    }
    customIconDataUrl = '';
    customIconInput.value = '';
    if (customIconFileName) customIconFileName.textContent = t('icon.notUploaded');
    customIconPreview.removeAttribute('src');
    customIconPreview.parentElement.classList.remove('has-image');
    customIconPlaceholder.textContent = emptyPlaceholder || t('config.iconAutoFetch');
    syncRestoreIconButton();
  }

  function syncRestoreIconButton() {
    if (!customIconClearBtn) return;
    if (restoreIconDataUrl) {
      customIconClearBtn.textContent = restoreIconButtonLabel;
      customIconClearBtn.disabled = false;
      return;
    }
    if (customIconDataUrl) {
      customIconClearBtn.textContent = t('icon.clear');
      customIconClearBtn.disabled = false;
      return;
    }
    customIconClearBtn.textContent = t('icon.noRestore');
    customIconClearBtn.disabled = true;
  }

  function setRestoreIconState(dataUrl, options = {}) {
    restoreIconDataUrl = String(dataUrl || '').trim();
    restoreIconLabel = String(options.label || '').trim();
    restoreIconFileName = String(options.fileName || '').trim();
    restoreIconButtonLabel = String(options.buttonLabel || t('icon.noRestore')).trim() || t('icon.noRestore');
    syncRestoreIconButton();
  }

  function nameSourceLabel(source) {
    const key = String(source || '').trim();
    const known = ['site_name', 'application_name', 'apple_mobile_web_app_title',
      'title_host_match', 'title_first_part', 'title_full', 'host_fallback'];
    return known.indexOf(key) !== -1 ? t('nameSource.' + key) : t('nameSource.default');
  }

  function updateAppNameSourceNote(source, suggestedName) {
    if (!appNameSourceNote) return;
    if (!suggestedName) {
      appNameSourceNote.textContent = t('config.appNameNote');
      return;
    }
    if (!source) {
      appNameSourceNote.textContent = t('note.currentRefilled');
      return;
    }
    const label = nameSourceLabel(source);
    appNameSourceNote.textContent = t('note.filledBy', { source: label });
  }

  function syncInputValue(input, value) {
    const text = value == null ? '' : String(value);
    input.value = text;
    input.setAttribute('value', text);
  }

  let historyQuery = '';
  let historySort = 'newest';
  let historyVisibility = '';

  function historyHostOf(item) {
    const raw = item.target_url || (item.recipe && item.recipe.url) || '';
    try {
      return new URL(raw).hostname.replace(/^www\./, '');
    } catch (_err) {
      return String(raw || '');
    }
  }

  function visibleHistoryItems() {
    const q = historyQuery.trim().toLowerCase();
    let list = lastHistoryItems.slice();
    if (historyVisibility) {
      list = list.filter((item) => (item.visibility === 'public' ? 'public' : 'private') === historyVisibility);
    }
    if (q) {
      list = list.filter((item) => {
        const haystack = `${item.name || ''} ${item.target_url || ''} ${(item.tags || []).join(' ')}`.toLowerCase();
        return haystack.includes(q);
      });
    }
    if (historySort === 'visits') {
      list.sort((a, b) => Number(b.visit_count || 0) - Number(a.visit_count || 0));
    } else if (historySort === 'downloads') {
      list.sort((a, b) => Number(b.download_count || 0) - Number(a.download_count || 0));
    } else {
      list.sort((a, b) => String(b.updated_at || '').localeCompare(String(a.updated_at || '')));
    }
    return list;
  }

  historyList.addEventListener('error', (event) => {
    const image = event.target;
    if (image instanceof HTMLImageElement && image.closest('.app-row-icon')) image.remove();
  }, true);

  function renderHistoryStats(items) {
    const list = Array.isArray(items) ? items : [];
    const visits = list.reduce((sum, a) => sum + Number(a.visit_count || 0), 0);
    const downloads = list.reduce((sum, a) => sum + Number(a.download_count || 0), 0);
    const published = list.filter((a) => a.visibility === 'public').length;
    const tiles = [
      [t('profile.statApps'), list.length.toLocaleString(locale())],
      [t('profile.statVisits'), visits.toLocaleString(locale())],
      [t('profile.statDownloads'), downloads.toLocaleString(locale())],
      [t('history.statPublic'), published.toLocaleString(locale())],
    ];
    historyStats.innerHTML = tiles.map(([label, value]) => `
      <div class="profile-stat">
        <dt>${escapeHtml(label)}</dt>
        <dd>${escapeHtml(value)}</dd>
      </div>`).join('');
  }

  function renderHistory(items, animate = false) {
    lastHistoryItems = Array.isArray(items) ? items : [];
    const filtered = visibleHistoryItems();
    historyList.innerHTML = '';
    historyList.removeAttribute('aria-busy');
    renderHistoryStats(lastHistoryItems);
    historyEmpty.classList.toggle('hidden', filtered.length > 0);
    historyEmpty.querySelector('a').hidden = lastHistoryItems.length > 0;
    const emptyText = historyEmpty.querySelector('p');
    if (emptyText) {
      const key = lastHistoryItems.length && !filtered.length ? 'history.noMatches' : 'history.empty';
      emptyText.setAttribute('data-i18n', key);
      emptyText.textContent = t(key);
    }
    historyList.classList.toggle('selecting', historySelectMode);
    updateHistorySelectBar();
    updateHistoryToggle(filtered.length);
    if (!filtered.length) return;

    // Collapsed by default to keep the page short; selection mode and any
    // active filter render everything so nothing stays out of reach.
    const visibleList = (historySelectMode || historyExpanded || historyQuery.trim() || historyVisibility)
      ? filtered
      : filtered.slice(0, HISTORY_PREVIEW_COUNT);
    const fragment = document.createDocumentFragment();
    visibleList.forEach((item) => {
      const row = document.createElement('article');
      const appId = item.app_id || '';
      const publicPath = getAbsoluteUrl(item.public_path || `/a/${appId}`);
      const host = historyHostOf(item);
      const breakdown = item.visit_breakdown || {};
      const downloadBreakdown = item.download_breakdown || {};
      const platformChips = Object.entries(downloadBreakdown)
        .filter(([, count]) => Number(count || 0) > 0)
        .map(([platform, count]) => `<span class="detail-chip">${escapeHtml(platform)} ${Number(count).toLocaleString(locale())}</span>`)
        .join('');
      const iconHtml = item.icon_url
        ? `<img src="${escapeHtml(item.icon_preview_url || item.icon_url)}" alt="" loading="lazy" decoding="async">`
        : '';
      const initial = Array.from(item.name || appId || '?')[0].toUpperCase();
      const isHtmlApp = !!(item.recipe && item.recipe.source_type === 'html');
      const isPublic = item.visibility === 'public';
      const ratingHtml = item.rating_count
        ? `<span class="market-card-rating"><span class="market-star">★</span>${Number(item.rating_avg).toFixed(1)}<span class="market-rating-cnt">(${Number(item.rating_count).toLocaleString(locale())})</span></span>`
        : '';
      const tagsHtml = (Array.isArray(item.tags) ? item.tags.slice(0, 6) : [])
        .map((tag) => `<span class="market-tag">${escapeHtml(tag)}</span>`)
        .join('');
      row.className = 'app-row';
      row.classList.toggle('motion-reveal', animate);
      row.classList.toggle('selected', historySelected.has(appId));
      row.classList.toggle('is-public', isPublic);
      row.dataset.appId = appId;
      row._historyItem = item;
      row.innerHTML = `
        <div class="app-row-check">
          <input type="checkbox" aria-label="${escapeHtml(item.name || appId)}" data-select="${escapeHtml(appId)}" ${historySelected.has(appId) ? 'checked' : ''}>
        </div>
        <div class="app-row-icon">${iconHtml}<span class="app-row-letter" aria-hidden="true">${escapeHtml(initial)}</span></div>
        <div class="app-row-main" ${historySelectMode ? '' : 'data-expand tabindex="0" role="button" aria-expanded="false"'}>
          <div class="app-row-title">
            <span class="app-row-name">${escapeHtml(item.name || appId)}</span>
            <span class="pill ${isPublic ? 'pill-public' : 'pill-private'}">${escapeHtml(isPublic ? t('history.visibilityPublic') : t('publish.linkOnly'))}</span>
            ${isHtmlApp ? `<span class="pill">${escapeHtml(t('history.badgeHtml'))}</span>` : ''}
            <span class="pill pill-lang">${escapeHtml(languageLabel(item.language_category || 'und'))}</span>
            ${ratingHtml}
          </div>
          <div class="app-row-sub">
            ${host ? `<span class="app-row-host">${escapeHtml(host)}</span><span aria-hidden="true">·</span>` : ''}
            <span>${escapeHtml(relTime(item.updated_at))}</span>
          </div>
          ${item.description ? `<p class="app-row-desc">${escapeHtml(item.description)}</p>` : ''}
          ${tagsHtml ? `<div class="app-row-tags">${tagsHtml}</div>` : ''}
        </div>
        <div class="app-row-metrics">
          <span class="metric" title="${escapeHtml(t('history.visitsLabel'))}">
            <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7-10-7-10-7z"/><circle cx="12" cy="12" r="2.6"/></svg>
            ${Number(item.visit_count || 0).toLocaleString(locale())}
          </span>
          <span class="metric" title="${escapeHtml(t('history.downloadsLabel'))}">
            <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3v12"/><path d="m7 11 5 5 5-5"/><path d="M4 20h16"/></svg>
            ${Number(item.download_count || 0).toLocaleString(locale())}
          </span>
        </div>
        <div class="app-row-actions">
          <button class="app-row-open" type="button" data-open="${escapeHtml(publicPath)}">${escapeHtml(t('market.open'))}</button>
          <button class="icon-btn app-row-menu-btn" type="button" data-row-menu aria-haspopup="menu" aria-expanded="false" aria-label="${escapeHtml(t('history.more'))}">
            <svg viewBox="0 0 24 24" width="16" height="16" fill="currentColor" aria-hidden="true"><circle cx="5" cy="12" r="1.7"/><circle cx="12" cy="12" r="1.7"/><circle cx="19" cy="12" r="1.7"/></svg>
          </button>
          <div class="row-menu hidden" role="menu">
            ${cloudAvailable && editTokens[appId] ? `<button type="button" role="menuitem" data-cloud="${escapeHtml(appId)}">${escapeHtml(t('cloud.manage'))}</button>` : ''}
            <button type="button" role="menuitem" data-copy="${escapeHtml(publicPath)}">${escapeHtml(t('history.copyLink'))}</button>
            ${editTokens[appId] ? `<button type="button" role="menuitem" data-edit="${escapeHtml(appId)}">${escapeHtml(t('update.action'))}</button>
            <button type="button" role="menuitem" data-regenerate="${escapeHtml(appId)}">${escapeHtml(t('history.regenerate'))}</button>` : ''}
            ${editTokens[appId] ? `<button type="button" role="menuitem" data-visibility-toggle="${escapeHtml(appId)}">${escapeHtml(t(isPublic ? 'publish.unlist' : 'publish.action'))}</button>` : ''}
            <button type="button" role="menuitem" data-report="${escapeHtml(appId)}">${escapeHtml(t('history.report'))}</button>
            <button type="button" role="menuitem" class="danger" data-delete="${escapeHtml(appId)}">${escapeHtml(t(editTokens[appId] ? 'history.delete' : 'history.removeLocal'))}</button>
          </div>
        </div>
        <div class="app-row-detail" hidden>
          <div class="detail-grid">
            <div class="detail-item"><span>${escapeHtml(t('history.rowLanding'))}</span><strong>${Number(breakdown.landing || 0).toLocaleString(locale())}</strong></div>
            <div class="detail-item"><span>${escapeHtml(t('history.rowInstall'))}</span><strong>${Number(breakdown.install || 0).toLocaleString(locale())}</strong></div>
            <div class="detail-item"><span>${escapeHtml(t('history.rowPwa'))}</span><strong>${Number(breakdown.pwa || 0).toLocaleString(locale())}</strong></div>
            <div class="detail-item"><span>${escapeHtml(t('history.rowLaunch'))}</span><strong>${Number(breakdown.launch || 0).toLocaleString(locale())}</strong></div>
          </div>
          <div class="detail-platforms">
            <span class="detail-label">${escapeHtml(t('history.rowPlatform'))}</span>
            ${platformChips || `<span class="detail-chip muted">${escapeHtml(t('history.none'))}</span>`}
          </div>
        </div>
      `;
      fragment.appendChild(row);
    });
    historyList.appendChild(fragment);
  }

  const historyError = document.getElementById('history-error');
  let historyRequest = 0;
  document.getElementById('history-retry').addEventListener('click', loadHistory);
  async function loadHistory() {
    const request = ++historyRequest;
    historyError.classList.add('hidden');
    // Only the initial load may paint the cached list. Reloads after a
    // delete/visibility change must not flash the pre-action rows.
    const cached = lastHistoryItems.length ? null : readRenderCache('history');
    if (cached && Array.isArray(cached.items)) renderHistory(cached.items);
    try {
      const prefetched = takePrefetch('history');
      let res;
      try {
        res = prefetched ? await prefetched : await fetch('/api/history', {
          headers: { 'X-Device-Fingerprint': deviceFingerprint },
        });
      } catch (_err) {
        res = await fetch('/api/history', {
          headers: { 'X-Device-Fingerprint': deviceFingerprint },
        });
      }
      if (!res.ok) throw new Error('failed');
      const data = await res.json();
      const items = data.items || [];
      if (request !== historyRequest) return lastHistoryItems;
      renderHistory(items);
      writeRenderCache('history', { items });
      return items;
    } catch (_err) {
      if (request !== historyRequest) return lastHistoryItems;
      renderHistory(lastHistoryItems);
      historyError.classList.remove('hidden');
      historyEmpty.classList.add('hidden');
      return lastHistoryItems;
    }
  }

  function relTime(iso) {
    const ts = Date.parse(iso || '');
    if (!ts) return '';
    const s = Math.max(0, (Date.now() - ts) / 1000);
    if (s < 60) return t('time.justNow');
    const m = Math.floor(s / 60);
    if (m < 60) return t('time.minutesAgo', { n: m });
    const h = Math.floor(m / 60);
    if (h < 24) return t('time.hoursAgo', { n: h });
    const d = Math.floor(h / 24);
    if (d < 30) return t('time.daysAgo', { n: d });
    const mo = Math.floor(d / 30.44);
    if (mo < 12) return t('time.monthsAgo', { n: mo });
    return t('time.yearsAgo', { n: Math.floor(mo / 12) });
  }

  async function recoverHistoryFromPageContext() {
    const candidates = new Set();
    const currentLink = appLink && appLink.value ? appLink.value : '';
    [currentLink, window.location.href].forEach((value) => {
      const match = String(value || '').match(/\/a\/([a-f0-9]{8})(?:[/?#]|$)/i);
      if (match) candidates.add(match[1]);
    });
    if (!candidates.size) return [];
    for (const appId of candidates) {
      try {
        await attachHistoryItem(appId);
      } catch (_err) {
        // Ignore failed recovery attempts; the app may no longer exist.
      }
    }
    return loadHistory();
  }

  deviceFingerprint = getDeviceFingerprint();
  function notify(message, type) {
    if (window.WtaUI) window.WtaUI.toast(message, { type: type || 'info' });
    else window.alert(message);
  }

  function ask(message, options) {
    if (window.WtaUI) return window.WtaUI.confirm(message, options);
    return Promise.resolve(window.confirm(message));
  }

  function flashLabel(button, text, ms) {
    if (!button.dataset.label) button.dataset.label = button.textContent;
    button.textContent = text;
    window.clearTimeout(Number(button.dataset.flashTimer || 0));
    button.dataset.flashTimer = String(window.setTimeout(() => {
      button.textContent = button.dataset.label;
      delete button.dataset.label;
      delete button.dataset.flashTimer;
    }, ms || 1600));
  }

  function copyPlainText(text) {
    const legacy = () => new Promise((resolve, reject) => {
      const area = document.createElement('textarea');
      area.value = text;
      area.setAttribute('readonly', '');
      area.style.position = 'fixed';
      area.style.insetInlineStart = '-9999px';
      document.body.appendChild(area);
      area.select();
      try {
        const ok = document.execCommand('copy');
        area.remove();
        if (ok) resolve();
        else reject(new Error('copy failed'));
      } catch (err) {
        area.remove();
        reject(err);
      }
    });
    if (navigator.clipboard && window.isSecureContext) {
      return navigator.clipboard.writeText(text).catch(() => legacy());
    }
    return legacy();
  }

  function initQqGroup() {
    const btn = document.getElementById('qq-group-btn');
    const panel = document.getElementById('qq-group-panel');
    const closeBtn = document.getElementById('qq-group-close');
    const copyBtn = document.getElementById('qq-group-copy');
    const numberEl = document.getElementById('qq-group-number');
    const statusEl = document.getElementById('qq-group-status');
    if (!btn || !panel || !closeBtn || !copyBtn || !numberEl || !statusEl) return;

    let statusTimer = 0;
    const isOpen = () => !panel.classList.contains('hidden');

    function clearStatus() {
      window.clearTimeout(statusTimer);
      statusTimer = 0;
      statusEl.textContent = '';
      statusEl.classList.remove('is-failed');
    }

    function showStatus(message, failed) {
      window.clearTimeout(statusTimer);
      statusEl.textContent = message;
      statusEl.classList.toggle('is-failed', !!failed);
      statusTimer = window.setTimeout(clearStatus, 2000);
    }

    function openPanel() {
      setMotionVisible(panel, true);
      btn.setAttribute('aria-expanded', 'true');
      const join = panel.querySelector('.community-link');
      if (join) join.focus();
    }

    function closePanel(restoreFocus) {
      if (!isOpen()) return;
      setMotionVisible(panel, false);
      btn.setAttribute('aria-expanded', 'false');
      clearStatus();
      if (restoreFocus) btn.focus();
    }

    btn.addEventListener('click', (event) => {
      event.stopPropagation();
      if (isOpen()) closePanel(false);
      else openPanel();
    });

    closeBtn.addEventListener('click', () => closePanel(true));

    document.addEventListener('click', (event) => {
      if (!isOpen()) return;
      if (panel.contains(event.target) || btn.contains(event.target)) return;
      closePanel(false);
    });

    document.addEventListener('keydown', (event) => {
      if (event.key === 'Escape' && isOpen()) {
        event.preventDefault();
        closePanel(true);
      }
    });

    panel.addEventListener('focusout', (event) => {
      if (!isOpen()) return;
      const next = event.relatedTarget;
      if (!next || panel.contains(next) || next === btn) return;
      closePanel(false);
    });

    copyBtn.addEventListener('click', () => {
      const number = (numberEl.textContent || '').trim();
      copyPlainText(number).then(() => {
        showStatus(t('nav.qqCopied'), false);
      }).catch(() => {
        showStatus(t('nav.qqCopyFailed'), true);
      });
    });

    window.addEventListener('i18n:changed', () => {
      if (!statusEl.textContent) return;
      statusEl.textContent = statusEl.classList.contains('is-failed')
        ? t('nav.qqCopyFailed')
        : t('nav.qqCopied');
    });
  }

  function renderAppUpdateFields() {
    updateFields.classList.toggle('hidden', !editingApp);
    updateUrlField.hidden = editingApp?.sourceType !== 'url';
    updateHtmlField.hidden = editingApp?.sourceType !== 'html';
    // An update submits the file from #app-update-html only, so leaving the
    // top source picker on screen let a creator drop the new file into an
    // input that was then silently ignored (#307).
    if (createSource) createSource.classList.toggle('hidden', Boolean(editingApp));
    androidPackagePrefixInput.disabled = Boolean(editingApp);
    generateBtn.dataset.i18n = editingApp ? 'update.action' : 'config.generateBtn';
    generateBtn.textContent = t(generateBtn.dataset.i18n);
  }

  function clearAppUpdate() {
    if (!editingApp || buildInFlight) return;
    editingApp = null;
    discardHtmlUpload();
    updateHtml.value = '';
    analysisSequence += 1;
    analysisPending = false;
    generateBtn.disabled = false;
    workspace.classList.add('hidden');
    renderAppUpdateFields();
  }

  document.getElementById('app-update-cancel').addEventListener('click', clearAppUpdate);

  async function applyHistoryItemToForm(item) {
    if (buildInFlight || !editTokens[item.app_id]) return false;
    setCreationDone(false);
    window.WtaPages.go('/WebToApp/');
    const sequence = ++analysisSequence;
    analysisPending = true;
    generateBtn.disabled = true;
    const recipe = item.recipe || {};
    const featureOptions = recipe.options || item.options || {};
    const sourceType = (recipe.source_type || item.source_type) === 'html' ? 'html' : 'url';
    editingApp = {
      id: item.app_id,
      sourceType,
      contentHash: String(recipe.content_hash || item.content_hash || ''),
    };
    updateUrl.value = item.target_url || recipe.url || '';
    updateHtml.value = '';
    // The top dropzone is hidden while updating; drop whatever it held so no
    // file the user can no longer see is left behind.
    resetHtmlFile();
    buildOutput.classList.add('hidden');
    resultPanel.classList.add('hidden');
    lastUpdateOutcome = null;
    renderAppUpdateFields();
    syncInputValue(appNameInput, item.name || recipe.name || '');
    const storedAbout = recipe.about || {};
    syncInputValue(aboutTextInput, storedAbout.text || '');
    // Stored about images can't be re-loaded into a file input; show them
    // as previews and leave the untouched sentinel so the build keeps them.
    const storedImgs = (storedAbout.images || []).filter((n) => /^about-\d\.webp$/.test(n));
    if (storedImgs.length) {
      aboutImageDataUrls = null;
      aboutImagesPreview.innerHTML = storedImgs
        .map((n) => `<img src="/a/${encodeURIComponent(item.app_id)}/about/${n}" alt="" loading="lazy" decoding="async">`)
        .join('');
      aboutImagesName.textContent = t('config.aboutImagesCount', { n: storedImgs.length });
    } else {
      aboutImageDataUrls = null;
      aboutImagesPreview.innerHTML = '';
      aboutImagesName.textContent = t('config.noFileChosen');
    }
    updateAppNameSourceNote('', item.name || recipe.name || '');
    syncInputValue(appDescInput, recipe.description || item.description || '');
    pageContent.open = !!(appDescInput.value || aboutTextInput.value || storedImgs.length);
    tagCustomInput.value = '';
    setVisibility(recipe.visibility || item.visibility || 'public');
    tagsPicker.querySelectorAll('[data-custom-tag]').forEach((chip) => chip.remove());
    selectedTags.clear();
    (recipe.tags || item.tags || []).forEach((value) => {
      selectedTags.add(value);
      if (!tagsPicker.querySelector(`[data-tag="${CSS.escape(value)}"]`)) addCustomTag(value);
    });
    tagCustomInput.value = '';
    refreshTagChips();
    const storedLanguages = recipe.languages || item.languages;
    const uiLanguage = window.I18n?.current || 'en';
    setLanguageSelection(storedLanguages?.some((code) => code !== 'und') ? storedLanguages : [uiLanguage]);
    const color = item.color || recipe.color || '#7c3aed';
    syncInputValue(appColorInput, color);
    colorHex.textContent = color;
    syncInputValue(
      androidVersionNameInput,
      sanitizeAndroidVersionName(String(item.android_version_name || recipe.android_version_name || '1.0.0'))
    );
    const previousVersionCode = sanitizeAndroidVersionCode(item.android_version_code || recipe.android_version_code || '');
    syncInputValue(androidVersionCodeInput, '');
    androidVersionCodeInput.placeholder = previousVersionCode
      ? t('versionCode.lastValue', { n: previousVersionCode })
      : t('config.versionCodePlaceholder');
    syncInputValue(
      androidPackagePrefixInput,
      sanitizeAndroidPackagePrefix(item.android_package_prefix || recipe.android_package_prefix || 'com.webtoapp')
    );
    applyFeatureOptionsToForm(featureOptions);
    setIconMissingNote(false);
    if (item.icon_url) {
      try {
        const iconRes = await fetch(item.icon_url);
        if (!iconRes.ok) throw new Error('icon fetch failed');
        const iconBlob = await iconRes.blob();
        const iconDataUrl = await readFileAsDataUrl(iconBlob);
        if (sequence !== analysisSequence) return false;
        detectedIconDataUrl = '';
        setRestoreIconState(iconDataUrl, {
          label: t('icon.recovered'),
          fileName: t('icon.recoveredFile'),
          buttonLabel: t('icon.restoreCurrent'),
        });
        fillIconPreview(iconDataUrl, t('icon.recovered'));
        if (customIconFileName) customIconFileName.textContent = t('icon.recoveredFile');
      } catch (_err) {
        if (sequence !== analysisSequence) return false;
        detectedIconDataUrl = '';
        setRestoreIconState('', {});
        fillIconPreview('', '');
      }
    } else {
        detectedIconDataUrl = '';
        setRestoreIconState('', {});
        fillIconPreview('', '');
    }
    showRecoveredAnalysisResults(item);
    workspace.classList.remove('hidden');
    analysisPending = false;
    generateBtn.disabled = false;
    return true;
  }

  // --- Build progress ---
  const BUILD_STEP_ORDER = ['queued', 'fetching_icon', 'writing_shell', 'building_platforms', 'uploading_cdn'];
  const BUILD_STAGE_STEP = {
    queued: 'queued',
    starting: 'queued',
    running: 'fetching_icon',
    fetching_icon: 'fetching_icon',
    writing_shell: 'writing_shell',
    building_platforms: 'building_platforms',
    platform_done: 'building_platforms',
    platform_error: 'building_platforms',
    uploading_cdn: 'uploading_cdn',
    done: 'uploading_cdn',
  };
  const platformItems = Array.from(buildPlatforms.querySelectorAll('[data-platform]'));
  const platformStateLabels = {
    pending: 'build.pending', active: 'build.packing', done: 'build.ready',
    checking: 'build.checking', error: 'build.platformFailed', stopped: 'build.stopped',
  };
  platformItems.forEach((item) => {
    const tab = document.getElementById('tab-' + item.dataset.platform);
    const status = document.createElement('span');
    status.className = 'platform-state';
    item.append(tab.querySelector('svg').cloneNode(true), tab.querySelector('span').cloneNode(true), status);
  });
  const buildProgressTitle = document.getElementById('build-progress-title');
  const buildProgressLive = document.getElementById('build-progress-live');
  let buildInFlight = false;
  let buildStartedAt = 0;
  let buildClock = null;
  let buildPercentShown = 0;
  let lastPlatformStatus = {};
  let lastAnnouncedStep = '';

  function formatElapsed(ms) {
    const total = Math.max(0, Math.round(ms / 1000));
    return `${String(Math.floor(total / 60)).padStart(2, '0')}:${String(total % 60).padStart(2, '0')}`;
  }

  function tickBuildClock() {
    if (buildProgressElapsed) buildProgressElapsed.textContent = formatElapsed(Date.now() - buildStartedAt);
  }

  function stopBuildClock() {
    window.clearInterval(buildClock);
    buildClock = null;
    tickBuildClock();
  }

  function setBuildLocked(locked) {
    buildInFlight = locked;
    if (configGrid) {
      configGrid.inert = locked;
      configGrid.classList.toggle('is-locked', locked);
      configGrid.setAttribute('aria-busy', locked ? 'true' : 'false');
    }
    if (platformConfig) platformConfig.inert = locked;
    updateFields.inert = locked;
    distillBtn.disabled = locked;
    visibilityPrivateBtn.disabled = locked;
    visibilityPublicBtn.disabled = locked;
    modeUrlBtn.disabled = locked;
    modeHtmlBtn.disabled = locked;
    htmlFileInput.disabled = locked;
    generateBtn.disabled = locked || analysisPending;
    generateBtn.textContent = t(locked ? 'build.buttonBusy' : generateBtn.dataset.i18n);
  }

  function setBuildStep(stepKey, failed) {
    if (!buildSteps) return;
    const activeIndex = BUILD_STEP_ORDER.indexOf(stepKey);
    buildSteps.querySelectorAll('li[data-step]').forEach((li) => {
      const i = BUILD_STEP_ORDER.indexOf(li.dataset.step);
      let state = 'pending';
      if (i < activeIndex) state = 'done';
      else if (i === activeIndex) state = failed ? 'error' : 'active';
      li.dataset.state = state;
      if (i === activeIndex) li.setAttribute('aria-current', 'step');
      else li.removeAttribute('aria-current');
      if (i === activeIndex && !failed && buildProgressLive && lastAnnouncedStep !== stepKey) {
        lastAnnouncedStep = stepKey;
        buildProgressLive.textContent = li.textContent.trim();
      }
    });
  }

  function renderPlatformStates(states, fallback, errors = {}) {
    let ready = 0;
    platformItems.forEach((item) => {
      const key = item.dataset.platform;
      const state = ['done', 'error'].includes(states[key]) ? states[key] : fallback;
      if (state === 'done') ready++;
      item.dataset.state = state;
      item.classList.toggle('is-ready', state === 'done');
      item.classList.toggle('is-error', state === 'error');
      if (state === 'error' && errors[key]) item.title = String(errors[key]);
      else item.removeAttribute('title');
      const label = item.querySelector('.platform-state');
      label.dataset.i18n = platformStateLabels[state];
      label.textContent = t(label.dataset.i18n);
    });
    platformCount.textContent = `${ready} / ${platformItems.length}`;
  }

  outputIcon.addEventListener('error', () => { outputIcon.hidden = true; });

  function showOutputIdentity(name, icon) {
    outputName.textContent = name;
    outputInitial.textContent = Array.from(name.trim())[0]?.toUpperCase() || 'W';
    outputIcon.hidden = !icon;
    if (icon) outputIcon.src = icon;
    else outputIcon.removeAttribute('src');
  }

  function showBuildState(state) {
    const success = state === 'success';
    buildOutput.dataset.state = state;
    buildOutput.classList.remove('hidden');
    buildTimer.classList.toggle('hidden', success);
    buildProgressTitle.classList.toggle('hidden', success);
    resultTitle.classList.toggle('hidden', !success);
    resultVisibility.classList.toggle('hidden', !success);
    resultDownload.classList.toggle('hidden', !success);
    resultPreview.classList.toggle('hidden', !success);
    buildReconnect.classList.add('hidden');
    if (success) {
      buildProgressLive.textContent = [outputName.textContent, resultTitle.textContent, platformCount.parentElement.textContent].join(' · ');
    } else {
      buildProgressTitle.dataset.i18n = state === 'failed' ? 'build.failedTitle' : 'build.title';
      buildProgressTitle.textContent = t(buildProgressTitle.dataset.i18n);
    }
    revealBuildOutput();
  }

  function buildPercent(stepKey, progress) {
    if (stepKey === 'fetching_icon') return 12;
    if (stepKey === 'writing_shell') return 22;
    if (stepKey === 'uploading_cdn') return 94;
    if (stepKey === 'building_platforms') {
      const total = Number(progress && progress.total) || platformItems.length;
      const done = Math.min(Number(progress && progress.done) || 0, total);
      return 28 + Math.round((done / total) * 60);
    }
    return 4;
  }

  function updateBuildProgress(stage, progress) {
    if (!buildProgress) return;
    const stepKey = BUILD_STAGE_STEP[stage] || 'fetching_icon';
    const statusMap = progress && progress.platform_status;
    if (statusMap && Object.keys(statusMap).length) lastPlatformStatus = { ...statusMap };
    setBuildStep(stepKey, false);
    buildReconnect.classList.add('hidden');
    const fallback = stepKey === 'building_platforms' ? 'active'
      : stepKey === 'uploading_cdn' ? 'checking' : 'pending';
    renderPlatformStates(lastPlatformStatus, fallback);
    buildPercentShown = Math.max(buildPercentShown, buildPercent(stepKey, progress));
    if (buildProgressFill) buildProgressFill.style.width = `${buildPercentShown}%`;
    buildProgress.dataset.step = stepKey;
  }

  function startBuildProgress() {
    setBuildLocked(true);
    if (!buildProgress) return;
    lastPlatformStatus = {};
    lastAnnouncedStep = '';
    buildPercentShown = 0;
    buildProgress.classList.remove('hidden', 'is-failed');
    if (buildError) buildError.classList.add('hidden');
    if (buildErrorText) buildErrorText.textContent = '';
    resultPanel.classList.add('hidden');
    resultPreview.open = false;
    previewFrame.removeAttribute('src');
    const sourceName = editingApp ? updateHtml.files[0]?.name || updateUrl.value : htmlFile?.name || currentUrl;
    showOutputIdentity(appNameInput.value.trim() || sourceName || 'WebToApp', customIconDataUrl);
    showBuildState('building');
    if (buildOutput.getClientRects().length) buildOutput.focus({ preventScroll: true });
    buildStartedAt = Date.now();
    tickBuildClock();
    window.clearInterval(buildClock);
    buildClock = window.setInterval(tickBuildClock, 1000);
    updateBuildProgress('queued', null);
  }

  function finishBuildProgress() {
    stopBuildClock();
    setBuildLocked(false);
    buildProgress.classList.add('hidden');
    showBuildState('success');
  }

  function failBuildProgress(message) {
    stopBuildClock();
    setBuildLocked(false);
    if (!buildProgress) return;
    buildProgress.classList.remove('hidden');
    buildProgress.classList.add('is-failed');
    setBuildStep(buildProgress.dataset.step || 'queued', true);
    renderPlatformStates(lastPlatformStatus, 'stopped');
    if (buildErrorText) buildErrorText.textContent = message || t('err.generateFailed');
    if (buildError) buildError.classList.remove('hidden');
    showBuildState('failed');
  }

  function renderResultPlatforms(platformErrors) {
    const errors = platformErrors || {};
    const failed = Object.fromEntries(Object.keys(errors).map(key => [key, 'error']));
    renderPlatformStates(failed, 'done', errors);
  }

  async function generateAppFromCurrentForm() {
    if (buildInFlight || analysisPending) throw new Error(t('build.busy'));
    startBuildProgress();
    try {
      const data = await runBuildRequest();
      renderResultPlatforms(data && data.platform_errors);
      finishBuildProgress();
      loadHistory();
      return data;
    } catch (err) {
      failBuildProgress(err && err.message);
      throw err;
    }
  }

  function renderPendingBuilds() {
    pendingBuildList.classList.toggle('hidden', !pendingBuilds.size);
    pendingBuildList.innerHTML = Array.from(pendingBuilds.values(), (build) => {
      const status = build.error || (build.reconnecting ? t('build.reconnecting') : t('build.title'));
      const step = BUILD_STAGE_STEP[build.stage] || 'queued';
      const detail = buildSteps.querySelector(`[data-step="${step}"] [data-i18n]`);
      const stage = !build.error && !build.reconnecting && detail ? t(detail.dataset.i18n) : '';
      const message = stage ? `${status} · ${stage}` : status;
      const dismiss = build.error ? `<button type="button" class="btn-secondary" data-dismiss-build="${escapeHtml(build.id)}">${escapeHtml(t('build.dismiss'))}</button>` : '';
      return `<article class="pending-build"><div><strong>${escapeHtml(build.name || t('build.title'))}</strong><p>${escapeHtml(message)}</p></div>${dismiss}</article>`;
    }).join('');
  }

  async function fetchBuildStatus(id) {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 10000);
    try {
      const response = await fetch(`/api/distill/${encodeURIComponent(id)}`, {
        headers: apiHeaders(),
        signal: controller.signal,
      });
      if ([408, 429, 502, 503, 504].includes(response.status)) return null;
      const data = await response.json().catch(() => null);
      return data ? { status: response.status, data } : null;
    } catch (_error) {
      return null;
    } finally {
      clearTimeout(timeout);
    }
  }

  async function pollBuild(build, onProgress) {
    let delay = 400;
    while (Date.now() - build.startedAt < pendingBuildMaxAge) {
      if (document.hidden) {
        await sleep(1000);
        continue;
      }
      const result = await fetchBuildStatus(build.id);
      if (!result) {
        if (!build.reconnecting) {
          build.reconnecting = true;
          if (onProgress) buildReconnect.classList.remove('hidden');
          renderPendingBuilds();
        }
        delay = Math.min(5000, delay * 2);
      } else {
        const { status, data } = result;
        if (status === 404) throw new Error(t('err.taskMissing'));
        if (status !== 200) throw new Error(apiErrorMessage(data.detail, 'err.generateFailed'));
        if (!data.task_id && data.app_id && data.url) return data;
        if (data.task_id !== build.id) throw new Error(t('err.generateFailed'));
        const stage = data.stage || data.status;
        if (build.stage !== stage || build.reconnecting) {
          build.stage = stage;
          build.reconnecting = false;
          renderPendingBuilds();
        }
        onProgress?.(stage, data.progress);
        delay = Math.min(1000, delay + 100);
      }
      await sleep(delay);
    }
    throw new Error(t('err.generateTimeout'));
  }

  async function trackBuild(record, onProgress) {
    if (pendingBuilds.has(record.id)) return;
    const build = { ...record, stage: 'queued' };
    pendingBuilds.set(build.id, build);
    renderPendingBuilds();
    try {
      const result = await pollBuild(build, onProgress);
      if (result.edit_token) saveBuildEditToken(result.app_id, result.edit_token);
      pendingBuilds.delete(build.id);
      return result;
    } catch (error) {
      build.error = error.message || t('err.generateFailed');
      throw error;
    } finally {
      try { localStorage.removeItem(pendingBuildPrefix + build.id); } catch (_err) {}
      renderPendingBuilds();
    }
  }

  function restoreBuilds() {
    try {
      const keys = Object.keys(localStorage).filter((key) => key.startsWith(pendingBuildPrefix));
      for (const key of keys) {
        try {
          const record = JSON.parse(localStorage.getItem(key));
          if (record && key === pendingBuildPrefix + record.id && /^[a-f0-9]{32}$/.test(record.id)
            && typeof record.name === 'string' && Number.isFinite(record.startedAt)
            && Date.now() - record.startedAt < pendingBuildMaxAge) {
            trackBuild(record).then((result) => {
              if (result) loadHistory();
            }).catch(() => {});
            continue;
          }
        } catch (_error) {}
        localStorage.removeItem(key);
      }
    } catch (_error) {}
  }

  pendingBuildList.addEventListener('click', (event) => {
    const button = event.target.closest('[data-dismiss-build]');
    if (!button) return;
    pendingBuilds.delete(button.dataset.dismissBuild);
    renderPendingBuilds();
  });

  // A rejected fetch() carries only the browser's raw "Failed to fetch", which
  // tells the user nothing about what to do next.
  async function postBuild(url, init) {
    try {
      return await fetch(url, init);
    } catch (_error) {
      throw new Error(t('err.network'));
    }
  }

  // An update used to report success unconditionally — including when no
  // replacement file was sent and the hosted files were simply reused (#307).
  let lastUpdateOutcome = null;

  function renderUpdateOutcome() {
    let note = document.getElementById('update-outcome-note');
    if (!note) {
      note = document.createElement('p');
      note.id = 'update-outcome-note';
      note.className = 'result-note';
      if (resultPanel) resultPanel.appendChild(note);
    }
    if (!lastUpdateOutcome) {
      note.textContent = '';
      note.classList.add('hidden');
      return;
    }
    note.textContent = t(`update.outcome.${lastUpdateOutcome.outcome}`, lastUpdateOutcome.params);
    note.classList.remove('hidden');
  }

  async function submitUrlBuild(payload) {
    const headers = apiHeaders();
    if (window.crypto?.randomUUID) headers['Idempotency-Key'] = window.crypto.randomUUID();
    const options = payload.options;
    const icon = options['custom-icon-data-url'];
    if (icon && icon === siteIconPreview?.dataUrl) {
      options['analysis-icon-ref'] = siteIconPreview.iconRef;
      delete options['custom-icon-data-url'];
    }
    let retried = false;
    while (true) {
      let response;
      try {
        response = await postBuild('/api/distill', {
          method: 'POST', headers, body: JSON.stringify(payload),
        });
      } catch (error) {
        if (retried || !headers['Idempotency-Key']) throw error;
      }
      if (response?.status === 409 && options['analysis-icon-ref']) {
        const detail = await response.clone().json().catch(() => null);
        if (detail?.detail?.code === 'icon.expired') {
          delete options['analysis-icon-ref'];
          options['custom-icon-data-url'] = icon;
          continue;
        }
      }
      if (response && (retried || !headers['Idempotency-Key'] || ![408, 502, 503, 504].includes(response.status))) {
        return response;
      }
      retried = true;
      await new Promise(resolve => setTimeout(resolve, 500));
    }
  }

  async function runBuildRequest() {
    const options = {};
    const versionName = sanitizeAndroidVersionName(androidVersionNameInput.value);
    const versionCode = sanitizeAndroidVersionCode(androidVersionCodeInput.value);
    const packagePrefix = sanitizeAndroidPackagePrefix(androidPackagePrefixInput.value);
    syncInputValue(androidVersionNameInput, versionName);
    syncInputValue(androidVersionCodeInput, versionCode ? String(versionCode) : '');
    syncInputValue(androidPackagePrefixInput, packagePrefix);
    options['android-version-name'] = versionName;
    if (versionCode) options['android-version-code'] = versionCode;
    options['android-package-prefix'] = packagePrefix;
    if (customIconDataUrl) options['custom-icon-data-url'] = customIconDataUrl;
    Object.assign(options, collectFeatureOptions());
    if (selectedTags.size > 0) options['tags'] = Array.from(selectedTags);
    options['visibility'] = currentVisibility;
    options['language'] = primaryLanguage;
    options['languages'] = currentLanguages();
    const formDescription = appDescInput.value.trim();
    if (formDescription) options['description'] = formDescription;
    options['about-text'] = aboutTextInput.value || '';
    if (aboutImageDataUrls !== null) options['about-images'] = aboutImageDataUrls;
    const update = editingApp;
    const sourceType = update?.sourceType || inputMode;
    const formName = appNameInput.value;
    const formColor = appColorInput.value;
    const formFile = sourceType === 'html' ? (update ? updateHtml.files[0] : htmlFile) : null;
    // Large HTML uploads stream once (analysis) and the build reuses the
    // staged session; expired sessions are re-uploaded here (#341).
    const stagedUploadId = formFile ? await prepareHtmlUpload(formFile) : '';
    const formUrl = update && sourceType === 'url' ? normalizedUpdateUrl() : currentUrl;
    if (update && sourceType === 'url' && !formUrl) throw new Error(t('update.invalidUrl'));
    if (sourceType === 'html' && !formFile && !update) throw new Error(t('err.htmlNoFile'));
    const updateCredentials = update ? { app_id: update.id, edit_token: editTokens[update.id] || '' } : {};
    const buildDefaults = update ? {} : { display: 'fullscreen', orientation: 'any' };

    // Invisible proof-of-work (#244): mirrors build cost back to the
    // submitter. Solved in a Worker before the request; null only when the
    // solver is unavailable, in which case the server's 428 explains why.
    let pow = null;
    if (window.WtaPow) {
      updateBuildProgress('queued', null);
      pow = await window.WtaPow.solve();
    }
    const powFields = pow ? { pow_challenge: pow.challenge, pow_solution: pow.solution } : {};

    let submitRes;
    if (sourceType === 'html') {
      const form = new FormData();
      if (stagedUploadId) form.append('upload_id', stagedUploadId);
      else if (formFile) form.append('file', formFile, formFile.name);
      const fields = { name: formName, color: formColor, options: JSON.stringify(options), ...buildDefaults, ...updateCredentials, ...powFields };
      for (const [name, value] of Object.entries(fields)) form.append(name, value);
      submitRes = await postBuild('/api/distill/html', {
        method: 'POST',
        headers: apiUploadHeaders(),
        body: form,
      });
    } else {
      submitRes = await submitUrlBuild({
        url: formUrl,
        name: formName,
        color: formColor,
        options,
        ...buildDefaults,
        ...updateCredentials,
        ...powFields,
      });
    }
    if (!submitRes.ok) {
      const err = await submitRes.json().catch(() => null);
      if (err && err.detail && err.detail.code === 'upload.expired') htmlUploadSession = null;
      throw new Error(apiErrorMessage(err && err.detail, 'err.generateFailed'));
    }
    const task = await submitRes.json();
    if (!task.task_id) throw new Error(t('err.taskSubmitFailed'));

    const record = {
      id: task.task_id,
      name: formName || formUrl || formFile?.name || '',
      startedAt: Date.now(),
    };
    try { localStorage.setItem(pendingBuildPrefix + record.id, JSON.stringify(record)); } catch (_err) {}
    const data = await trackBuild(record, updateBuildProgress);
    if (stagedUploadId) htmlUploadSession = null;
    const resultLabel = update ? 'update.done' : 'result.title';
    resultTitle.dataset.i18n = resultLabel;
    resultTitle.textContent = t(resultLabel);
    if (update) updateHtml.value = '';
    if (update) {
      const nextHash = String(data.recipe?.content_hash || '');
      let outcome = 'url';
      if (update.sourceType === 'html') {
        if (!formFile) outcome = 'kept';
        else if (update.contentHash && nextHash && update.contentHash === nextHash) outcome = 'same';
        else outcome = 'applied';
      }
      lastUpdateOutcome = {
        outcome,
        params: { file: formFile ? formFile.name : '', url: String(data.recipe?.url || '') },
      };
    } else {
      lastUpdateOutcome = null;
    }
    renderUpdateOutcome();
    const installLink = getAbsoluteUrl(data.url);
    appLink.value = installLink;
    resultDownload.href = installLink;
    showOutputIdentity(data.recipe?.name || record.name, `/a/${encodeURIComponent(data.app_id)}/icon.webp?v=${buildStartedAt}`);
    resultApp = { app_id: data.app_id, recipe: data.recipe, visibility: data.recipe?.visibility };
    renderResultVisibility();
    resultPanel.classList.remove('hidden');
    setCreationDone(true);
    const androidMeta = data.android || {};
    let note = document.getElementById('android-fallback-note');
    if (!note) {
      note = document.createElement('p');
      note.id = 'android-fallback-note';
      note.dataset.i18n = 'result.androidFallback';
      note.className = 'result-note';
      if (resultPanel) resultPanel.appendChild(note);
    }
    if (androidMeta.fallback && !androidMeta.apk) {
      note.textContent = t('result.androidFallback');
      note.classList.remove('hidden');
    } else {
      note.textContent = '';
      note.classList.add('hidden');
    }
    return data;
  }

  // --- Color picker sync ---
  appNameInput.addEventListener('input', () => { nameEditedAt = analysisSequence; });
  appColorInput.addEventListener('input', () => {
    colorEditedAt = analysisSequence;
    colorHex.textContent = appColorInput.value;
  });
  ['wheel', 'touchstart', 'pointerdown', 'keydown'].forEach((eventName) => {
    window.addEventListener(eventName, cancelPendingAutoScroll, { passive: true });
  });
  customIconInput.addEventListener('change', async () => {
    const file = customIconInput.files && customIconInput.files[0];
    if (!file) return;
    iconEditedAt = analysisSequence;
    try {
      customIconDataUrl = await readFileAsDataUrl(file);
      if (customIconFileName) customIconFileName.textContent = file.name;
      customIconPreview.src = customIconDataUrl;
      customIconPreview.parentElement.classList.add('has-image');
      customIconPlaceholder.textContent = file.name;
      setIconMissingNote(false);
      syncRestoreIconButton();
    } catch (_err) {
      customIconDataUrl = '';
      customIconInput.value = '';
      if (customIconFileName) customIconFileName.textContent = t('icon.readFailed');
      customIconPreview.removeAttribute('src');
      customIconPreview.parentElement.classList.remove('has-image');
      customIconPlaceholder.textContent = t('icon.readFailed');
      syncRestoreIconButton();
    }
  });
  customIconClearBtn.addEventListener('click', () => {
    iconEditedAt = analysisSequence;
    if (restoreIconDataUrl) {
      fillIconPreview(restoreIconDataUrl, restoreIconLabel || t('icon.recovered'));
      if (customIconFileName) customIconFileName.textContent = restoreIconFileName || t('icon.recovered');
      syncRestoreIconButton();
      return;
    }
    fillIconPreview('', '');
    syncRestoreIconButton();
  });
  androidVersionNameInput.addEventListener('blur', () => {
    androidVersionNameInput.value = sanitizeAndroidVersionName(androidVersionNameInput.value);
  });
  androidVersionCodeInput.addEventListener('blur', () => {
    const sanitized = sanitizeAndroidVersionCode(androidVersionCodeInput.value);
    androidVersionCodeInput.value = sanitized ? String(sanitized) : '';
  });
  androidPackagePrefixInput.addEventListener('blur', () => {
    androidPackagePrefixInput.value = sanitizeAndroidPackagePrefix(androidPackagePrefixInput.value);
  });

  async function compressImageFile(file) {
    // Anything already under the cap goes through untouched; larger files
    // are downscaled through canvas until WebP q90 fits inside 800KB.
    const LIMIT = 800 * 1024;
    if (file.size <= LIMIT) return file;
    const bmp = await createImageBitmap(file);
    let scale = Math.min(1, 2048 / Math.max(bmp.width, bmp.height, 1));
    while (scale > 0.04) {
      const w = Math.max(1, Math.round(bmp.width * scale));
      const h = Math.max(1, Math.round(bmp.height * scale));
      const cv = document.createElement('canvas');
      cv.width = w;
      cv.height = h;
      cv.getContext('2d').drawImage(bmp, 0, 0, w, h);
      let q = 0.9;
      let blob = await new Promise((r) => cv.toBlob(r, 'image/webp', q));
      while (blob && blob.size > LIMIT && q > 0.55) {
        q -= 0.12;
        blob = await new Promise((r) => cv.toBlob(r, 'image/webp', q));
      }
      if (blob && blob.size <= LIMIT) return blob;
      scale *= 0.65;
    }
    return file;  // give up — the server-side pass will still re-encode
  }

  function renderAboutImagesPreview() {
    const list = aboutImageDataUrls || [];
    aboutImagesPreview.innerHTML = list
      .map((d) => `<img src="${d}" alt="" loading="lazy" decoding="async">`)
      .join('');
    aboutImagesName.textContent = list.length
      ? t('config.aboutImagesCount', { n: list.length })
      : t('config.noFileChosen');
  }

  aboutImagesInput.addEventListener('change', async () => {
    const files = Array.from(aboutImagesInput.files || []).slice(0, 3);
    aboutImageDataUrls = [];
    try {
      for (const file of files) {
        const blob = await compressImageFile(file);
        aboutImageDataUrls.push(await readFileAsDataUrl(blob));
      }
    } catch (_err) {
      aboutImageDataUrls = null;
      aboutImagesInput.value = '';
      aboutImagesName.textContent = t('icon.readFailed');
      return;
    }
    renderAboutImagesPreview();
  });
  aboutImagesClear.addEventListener('click', () => {
    aboutImageDataUrls = [];
    aboutImagesInput.value = '';
    renderAboutImagesPreview();
  });
  [windowsWidthInput, windowsHeightInput, linuxWidthInput, linuxHeightInput].forEach((input) => {
    input.addEventListener('blur', () => {
      const sanitized = sanitizeWindowSize(input.value);
      input.value = sanitized ? String(sanitized) : '';
    });
  });

  // --- URL Validation ---
  function isValidUrl(str) {
    try { const u = new URL(str.startsWith('http') ? str : 'https://' + str); return !!u.hostname.includes('.'); } catch { return false; }
  }

  function normalizeUrl(str) {
    return str.startsWith('http') ? str : 'https://' + str;
  }

  function normalizedUpdateUrl() {
    const entered = updateUrl.value.trim();
    const candidate = entered.includes('://') ? entered : `https://${entered}`;
    try {
      const url = new URL(candidate);
      return ['http:', 'https:'].includes(url.protocol) ? candidate : '';
    } catch (_error) {
      return '';
    }
  }

  // --- Distill Flow ---
  function setCreationDone(done) {
    if (creationDone === done) return;
    creationDone = done;
    const key = done ? 'hero.doneBtn' : 'hero.startBtn';
    distillBtnLabel.dataset.i18n = key;
    distillBtnLabel.textContent = t(key);
  }

  // Everything a creation leaves on the page, cleared in place: reloading
  // just to get a clean first screen threw away the scroll position and any
  // in-flight history refresh (#325).
  function resetCreationWorkspace() {
    if (buildInFlight) return;
    cancelPendingAutoScroll();
    clearUrlInvalid();
    urlInput.value = '';
    currentUrl = '';
    analysisSequence += 1;
    analysisPending = false;

    editingApp = null;
    updateUrl.value = '';
    updateHtml.value = '';
    renderAppUpdateFields();
    resetHtmlFile();

    syncInputValue(appNameInput, '');
    syncInputValue(aboutTextInput, '');
    pageContent.open = false;
    aboutImageDataUrls = null;
    aboutImagesInput.value = '';
    aboutImagesPreview.innerHTML = '';
    aboutImagesName.textContent = t('config.noFileChosen');
    updateAppNameSourceNote('', '');
    syncInputValue(appColorInput, '#7c3aed');
    colorHex.textContent = '#7C3AED';
    detectedIconDataUrl = '';
    setRestoreIconState('', {});
    fillIconPreview('', '');
    setIconMissingNote(false);
    syncInputValue(androidVersionNameInput, '1.0.0');
    syncInputValue(androidVersionCodeInput, '');
    androidVersionCodeInput.placeholder = t('config.versionCodePlaceholder');
    syncInputValue(androidPackagePrefixInput, 'com.webtoapp');
    applyFeatureOptionsToForm({});
    generateBtn.disabled = false;

    selectedTags.clear();
    tagsPicker.querySelectorAll('[data-custom-tag]').forEach((chip) => chip.remove());
    tagCustomInput.value = '';
    refreshTagChips();
    setLanguageSelection([window.I18n?.current || 'en']);

    resultApp = null;
    lastUpdateOutcome = null;
    renderUpdateOutcome();
    appLink.value = '';
    resultDownload.removeAttribute('href');
    resultPreview.open = false;
    previewFrame.removeAttribute('src');
    buildOutput.classList.add('hidden');
    resultPanel.classList.add('hidden');
    workspace.classList.add('hidden');

    setCreationDone(false);
    setVisibility('public');
    syncInputValue(appDescInput, '');
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }

  distillBtn.addEventListener('click', () => {
    if (creationDone) {
      resetCreationWorkspace();
      return;
    }
    startDistill();
  });
  urlInput.addEventListener('keydown', (e) => { if (e.key === 'Enter' && inputMode === 'url') startDistill(); });
  modeUrlBtn.addEventListener('click', () => setInputMode('url'));
  modeHtmlBtn.addEventListener('click', () => {
    const switched = inputMode !== 'html';
    setInputMode('html');
    if (switched && htmlFile) startHtmlAnalyze(htmlFile);
  });

  function syncTagInput() {
    const full = selectedTags.size >= 5;
    tagCustomInput.disabled = full;
    tagAdd.disabled = full || !tagCustomInput.value.trim();
  }

  function refreshTagChips() {
    tagCount.value = `${selectedTags.size} / 5`;
    syncTagInput();
    tagsPicker.querySelectorAll('.tag-chip').forEach((chip) => {
      const selected = selectedTags.has(chip.dataset.tag);
      chip.disabled = !selected && selectedTags.size >= 5;
      chip.classList.toggle('active', selected);
      chip.setAttribute('aria-pressed', String(selected));
    });
  }

  tagsPicker.addEventListener('click', (event) => {
    const chip = event.target.closest('.tag-chip');
    if (!chip) return;
    const tag = chip.dataset.tag;
    if (selectedTags.has(tag)) selectedTags.delete(tag);
    else if (selectedTags.size < 5) selectedTags.add(tag);
    refreshTagChips();
  });

  function commitCustomTag() {
    const value = tagCustomInput.value.trim().replace(/\s+/g, ' ').slice(0, 24);
    if (!value || selectedTags.size >= 5) return;
    const existing = [...tagsPicker.querySelectorAll('[data-tag]')]
      .find((chip) => chip.dataset.tag.toLowerCase() === value.toLowerCase());
    selectedTags.add(existing ? existing.dataset.tag : value);
    if (!existing) addCustomTag(value);
    tagCustomInput.value = '';
    refreshTagChips();
    if (!tagCustomInput.disabled) tagCustomInput.focus();
    else tagsPicker.querySelector('.tag-chip.active')?.focus();
  }

  refreshTagChips();
  tagAdd.addEventListener('click', commitCustomTag);
  tagCustomInput.addEventListener('input', syncTagInput);
  tagCustomInput.addEventListener('keydown', (event) => {
    if (event.key !== 'Enter' || event.isComposing) return;
    event.preventDefault();
    commitCustomTag();
  });
  htmlFileInput.addEventListener('change', () => {
    const file = htmlFileInput.files && htmlFileInput.files[0];
    if (!file) return;
    selectHtmlFile(file);
  });
  ['dragover', 'dragenter'].forEach((eventName) => {
    htmlDropzone.addEventListener(eventName, (e) => {
      e.preventDefault();
      htmlDropzone.classList.add('dragover');
    });
  });
  ['dragleave', 'drop'].forEach((eventName) => {
    htmlDropzone.addEventListener(eventName, () => htmlDropzone.classList.remove('dragover'));
  });
  htmlDropzone.addEventListener('drop', (e) => {
    e.preventDefault();
    const file = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0];
    if (file) selectHtmlFile(file);
  });

  async function selectHtmlFile(file) {
    if (buildInFlight) return;
    clearAppUpdate();
    setCreationDone(false);
    setHtmlFileError('');
    discardHtmlUpload();
    htmlFileInput.value = '';
    htmlFile = file;
    htmlFileLabel.textContent = file.name;
    htmlFileHint.textContent = `${formatBytes(file.size)} · ${t('mode.htmlHint')}`;
    htmlDropzone.classList.add('has-file');
    await startHtmlAnalyze(file);
  }

  function setHtmlUploadProgress(percent, status = 'mode.htmlUploading', attempt = 0) {
    if (!htmlFile) return;
    htmlUploadProgress.value = percent;
    htmlUploadProgress.dataset.status = status;
    htmlUploadProgress.dataset.attempt = attempt;
    htmlFileLabel.textContent = htmlFile.name;
    htmlFileHint.textContent = `${formatBytes(htmlFile.size)} · ${t(status, { percent, attempt })}`;
  }

  function stopHtmlRequest() {
    activeHtmlRequest?.abort();
    htmlUploadSession?.controller?.abort();
    htmlDropzone.removeAttribute('aria-busy');
    htmlUploadProgress.classList.add('hidden');
  }

  function discardHtmlUpload() {
    stopHtmlRequest();
    if (!htmlUploadSession) return;
    const { uploadId } = htmlUploadSession;
    htmlUploadSession = null;
    fetch(`/api/upload/html/${uploadId}`, {
      method: 'DELETE', headers: apiUploadHeaders(), keepalive: true,
    }).catch(() => {});
  }

  function htmlRequest(path, body, { method = 'POST', json = false, timeout, onProgress }) {
    return new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      activeHtmlRequest = xhr;
      xhr.open(method, path);
      xhr.responseType = 'json';
      xhr.timeout = timeout;
      const headers = json ? apiHeaders() : apiUploadHeaders();
      for (const [key, value] of Object.entries(headers)) xhr.setRequestHeader(key, value);
      if (onProgress) {
        xhr.upload.onprogress = (event) => {
          if (activeHtmlRequest === xhr && event.lengthComputable) onProgress(event.loaded / event.total);
        };
      }
      const fail = (failure, transient = false) => {
        reject(Object.assign(new Error(failure.message), { htmlUploadFailure: failure, transient }));
      };
      const interrupted = () => fail({ message: t('err.network'), hint: false, retry: true }, true);
      xhr.onerror = xhr.ontimeout = xhr.onabort = interrupted;
      xhr.onload = () => {
        const { status, response } = xhr;
        if (status >= 200 && status < 300 && response) {
          resolve(response);
          return;
        }
        const detail = response?.detail;
        if (status === 408 || detail?.code === 'upload.outOfOrder' || [502, 504, 524].includes(status)
            || (!detail && (status === 400 || status >= 500 || status < 300))) {
          interrupted();
          return;
        }
        if (activeHtmlRequest === xhr && detail?.code === 'upload.expired') htmlUploadSession = null;
        const failure = htmlUploadFailure(detail, status);
        if (status === 429 || status >= 500 || detail?.code?.startsWith('upload.')) {
          failure.hint = false;
          failure.retry = true;
        }
        fail(failure);
      };
      xhr.onloadend = () => {
        if (activeHtmlRequest === xhr) activeHtmlRequest = null;
      };
      xhr.send(json ? JSON.stringify(body) : body);
    });
  }

  async function gzipHtmlBlob(raw) {
    const stream = raw.stream().pipeThrough(new CompressionStream('gzip'));
    const packed = await new Response(stream).blob();
    return packed.slice(0, packed.size, 'application/gzip');
  }

  async function parallelPartSize(file, gzip) {
    if (file.size <= HTML_CHUNK_THRESHOLD) return 0;
    let wireSize = file.size;
    if (gzip && file.size <= 1024 * 1024) {
      try {
        wireSize = (await gzipHtmlBlob(file)).size;
      } catch {}
    }
    if (wireSize <= 32 * 1024) return 0;
    const count = Math.min(96, Math.ceil(file.size / 16384), Math.ceil(wireSize / 5500));
    const width = Math.max(16384, Math.ceil(file.size / count));
    return width <= 1024 * 1024 ? width : 0;
  }

  async function htmlUploadChunk(session) {
    const { file, received, chunkBytes, maxBytes } = session;
    const slice = bytes => file.slice(received, received + bytes);
    if (session.gzip) {
      try {
        let size = Math.min(maxBytes, Math.ceil(chunkBytes * session.expansion));
        for (let pass = 0; pass < 2; pass++) {
          const raw = slice(size);
          const packed = await gzipHtmlBlob(raw);
          session.expansion = Math.max(1, raw.size / packed.size);
          if (packed.size >= raw.size * 0.95) break;
          if (packed.size <= chunkBytes) {
            return { blob: packed, rawBytes: raw.size };
          }
          size = Math.floor(chunkBytes * session.expansion * 0.95);
        }
      } catch {
        session.gzip = false;
      }
    }
    const blob = slice(chunkBytes);
    return { blob, rawBytes: blob.size };
  }

  function htmlUploadOrigin(start) {
    if (!start.write_token || !start.upload_origin || location.protocol !== 'https:') return '';
    try {
      const url = new URL(start.upload_origin);
      if (url.protocol === 'https:' && url.origin === start.upload_origin && url.origin !== location.origin) {
        return url.origin;
      }
    } catch {}
    return '';
  }

  async function sendHtmlPart(session, index, blob, origin, signal) {
    const path = `/api/upload/html/${session.uploadId}/${index}`;
    const headers = origin ? { 'X-Upload-Token': session.writeToken } : apiUploadHeaders();
    const response = await fetch(origin + path, {
      method: 'PUT', body: blob, headers, signal, redirect: 'error',
      credentials: origin ? 'omit' : 'same-origin', referrerPolicy: 'no-referrer',
    });
    const ack = await response.json().catch(() => null);
    if (response.ok && ack?.index === index && ack.size === session.file.size) return ack;
    const detail = ack?.detail;
    if (!origin && (detail || response.status === 429) && response.status < 500) {
      if (detail?.code === 'upload.expired' && session === htmlUploadSession) htmlUploadSession = null;
      const failure = htmlUploadFailure(detail, response.status);
      throw Object.assign(new Error(failure.message), { htmlUploadFailure: { ...failure, retry: true } });
    }
    throw new Error(t('err.network'));
  }

  async function uploadParallelParts(session, checkActive) {
    const { file, partBytes, confirmed } = session;
    const controller = new AbortController();
    session.controller = controller;
    const { signal } = controller;
    const alternate = location.origin === 'https://shiaho.sbs' && !!session.writeToken;
    const total = Math.ceil(file.size / partBytes);
    const indices = Array.from({ length: total }, (_, i) => i);
    const concurrency = partBytes <= 32768 ? 12 : 5;
    function report(attempt) {
      session.received = 0;
      for (const i of confirmed) session.received += Math.min(partBytes, file.size - i * partBytes);
      setHtmlUploadProgress(Math.min(99, Math.floor(session.received * 100 / file.size)),
        attempt ? 'upload.retrying' : 'mode.htmlUploading', attempt);
    }
    async function sync(attempt) {
      let state;
      for (const timeout of [4000, 8000, 15000]) {
        checkActive();
        if (signal.aborted) throw new DOMException('Cancelled', 'AbortError');
        try {
          state = await htmlRequest(`/api/upload/html/${session.uploadId}`, null, { method: 'GET', timeout });
          break;
        } catch (error) {
          if (!error.transient || timeout === 15000) throw error;
          await sleep(300);
        }
      }
      checkActive();
      if (state.size !== file.size || !Array.isArray(state.parts)
          || state.parts.some(i => !Number.isInteger(i) || i < 0 || i >= total)) throw new Error(t('err.network'));
      for (const i of state.parts) confirmed.add(i);
      report(attempt);
    }
    async function send(index, attempt, probe = false) {
      const raw = file.slice(index * partBytes, (index + 1) * partBytes);
      const packed = session.gzip ? await gzipHtmlBlob(raw).catch(() => null) : null;
      const blob = packed && packed.size < raw.size * 0.95 ? packed : raw;
      checkActive();
      if (signal.aborted) return;
      const part = new AbortController();
      const cancel = () => part.abort();
      signal.addEventListener('abort', cancel, { once: true });
      const direct = attempt === 0 && session.directOrigin;
      const useBackup = alternate && attempt === 1 && !session.directFailed && blob.size <= 32768;
      const origin = direct || (useBackup ? 'https://api.shiaho.sbs' : '');
      const normalTimeout = blob.size <= 8192 ? [9000, 15000, 30000][attempt] : 90000;
      const directTimeout = (probe ? 1200 : 3000) + Math.ceil(blob.size / 128) * 10;
      const timeout = setTimeout(cancel, direct ? Math.min(normalTimeout, directTimeout) : normalTimeout);
      let ack;
      try {
        ack = await sendHtmlPart(session, index, blob, origin, part.signal);
      } catch (error) {
        if (signal.aborted) return;
        if (error.htmlUploadFailure) throw error;
        if (direct) {
          session.directOrigin = '';
          session.directFailed = true;
        }
        return;
      } finally {
        clearTimeout(timeout);
        signal.removeEventListener('abort', cancel);
      }
      checkActive();
      if (signal.aborted) return;
      if (ack.received === file.size && ack.next_index === total) {
        for (const i of indices) confirmed.add(i);
        controller.abort();
      } else {
        confirmed.add(index);
      }
      report(attempt);
    }
    try {
      if (session.syncParts) await sync(0);
      session.syncParts = true;
      if (session.directOrigin && !confirmed.size) await send(0, 0, true);
      for (let attempt = 0; attempt <= 2 && confirmed.size < total; attempt++) {
        const pending = indices.filter(i => !confirmed.has(i));
        const workers = Math.min(pending.length, attempt ? 4 : concurrency);
        let cursor = 0;
        await Promise.all(Array.from({ length: workers }, async () => {
          while (!signal.aborted && cursor < pending.length) await send(pending[cursor++], attempt);
        }));
        checkActive();
        if (signal.aborted && confirmed.size !== total) throw new DOMException('Cancelled', 'AbortError');
        if (confirmed.size < total) await sync(Math.min(2, attempt + 1));
      }
      if (session.received !== file.size) throw new Error(t('err.network'));
    } finally {
      controller.abort();
      if (session.controller === controller) session.controller = null;
    }
  }

  async function prepareHtmlUpload(file) {
    if (htmlUploadSession && htmlUploadSession.file !== file) discardHtmlUpload();
    if (!file) return '';
    const gzip = /\.html?$/i.test(file.name) && typeof CompressionStream === 'function';
    if (file.size <= (gzip ? 64 * 1024 : HTML_CHUNK_THRESHOLD)) return '';
    const sequence = analysisSequence;
    if (!htmlUploadSession) {
      const partBytes = await parallelPartSize(file, gzip);
      if (sequence !== analysisSequence) throw new DOMException('Cancelled', 'AbortError');
      const start = await htmlRequest('/api/upload/html', { filename: file.name, size: file.size, part_bytes: partBytes }, {
        json: true, timeout: 20000,
      });
      if (sequence !== analysisSequence) throw new DOMException('Cancelled', 'AbortError');
      if (!start.upload_id) throw new Error(t('err.network'));
      const maxBytes = Math.min(Number(start.chunk_max_bytes) || HTML_CHUNK_BYTES, 1024 * 1024);
      const canCompress = gzip && start.gzip_chunks === true;
      const chunkBytes = Math.min(maxBytes, canCompress ? 64 * 1024 : HTML_CHUNK_BYTES);
      htmlUploadSession = {
        file, uploadId: start.upload_id, received: 0, index: 0, maxBytes,
        gzip: canCompress, expansion: maxBytes / chunkBytes,
        partBytes: start.part_bytes === partBytes ? partBytes : 0,
        confirmed: new Set(), writeToken: start.write_token,
        directOrigin: htmlUploadOrigin(start), directFailed: false,
        chunkBytes, pendingSizes: new Set(),
      };
    }
    const session = htmlUploadSession;
    const percent = (bytes) => Math.min(99, Math.floor(bytes * 100 / file.size));
    const checkActive = () => {
      if (sequence !== analysisSequence || session !== htmlUploadSession) throw new DOMException('Cancelled', 'AbortError');
    };
    if (session.partBytes && session.received < file.size) {
      await uploadParallelParts(session, checkActive);
      return session.uploadId;
    }
    const shrink = () => Math.min(session.maxBytes, Math.max(32 * 1024, Math.floor(session.chunkBytes / 2)));
    while (session.received < file.size) {
      const { uploadId, index, received } = session;
      for (let attempt = 0; ; attempt++) {
        checkActive();
        try {
          if (session.pendingSizes.size) {
            const status = await htmlRequest(`/api/upload/html/${uploadId}`, null, { method: 'GET', timeout: 15000 });
            checkActive();
            if (status.size !== file.size) throw new Error(t('err.network'));
            if (status.next_index === index + 1 && session.pendingSizes.has(status.received - received)) {
              session.received = status.received;
              session.index = status.next_index;
              session.pendingSizes.clear();
              break;
            }
            if (status.next_index !== index || status.received !== received) throw new Error(t('err.network'));
            session.chunkBytes = shrink();
          }
          const { blob, rawBytes } = await htmlUploadChunk(session);
          checkActive();
          const progress = ratio => setHtmlUploadProgress(percent(received + ratio * rawBytes),
            attempt ? 'upload.retrying' : 'mode.htmlUploading', attempt);
          progress(0);
          session.pendingSizes.add(rawBytes);
          const started = performance.now();
          const ack = await htmlRequest(`/api/upload/html/${uploadId}/${index}`, blob, {
            method: 'PUT', timeout: 90000, onProgress: progress,
          });
          checkActive();
          if (ack.received !== received + rawBytes || ack.next_index !== index + 1) {
            throw new Error(t('err.network'));
          }
          session.received = ack.received;
          session.index = ack.next_index;
          session.pendingSizes.clear();
          const elapsed = performance.now() - started;
          if (elapsed < 1500) session.chunkBytes = Math.min(session.maxBytes, session.chunkBytes * 2);
          else if (elapsed > 6000) session.chunkBytes = shrink();
          break;
        } catch (err) {
          if (sequence !== analysisSequence || !err.transient || attempt >= 2) throw err;
          setHtmlUploadProgress(percent(received), 'upload.retrying', attempt + 1);
          await sleep(700 * (attempt + 1));
        }
      }
    }
    checkActive();
    return session.uploadId;
  }

  htmlUploadRetry.addEventListener('click', () => {
    if (htmlFile && !analysisPending && !buildInFlight) startHtmlAnalyze(htmlFile);
  });

  async function startHtmlAnalyze(file) {
    const sequence = ++analysisSequence;
    stopHtmlRequest();
    analysisPending = true;
    generateBtn.disabled = true;
    workspace.classList.add('hidden');
    setHtmlFileError('');
    htmlDropzone.setAttribute('aria-busy', 'true');
    htmlUploadProgress.classList.remove('hidden');
    setHtmlUploadProgress(0);
    let data = null;
    let uploadFailure = null;
    try {
      const uploadId = await prepareHtmlUpload(file);
      if (sequence !== analysisSequence) return;
      const form = new FormData();
      if (uploadId) form.append('upload_id', uploadId);
      else form.append('file', file, file.name);
      const analyzing = () => setHtmlUploadProgress(100, 'analysis.statusAnalyzing');
      if (uploadId) analyzing();
      data = await htmlRequest('/api/analyze/html', form, {
        timeout: uploadId ? 30000 : 90000,
        onProgress: ratio => ratio >= 1 ? analyzing() : setHtmlUploadProgress(Math.floor(ratio * 100)),
      });
    } catch (err) {
      uploadFailure = err.htmlUploadFailure || { message: t('err.network'), hint: false, retry: true };
    }
    if (sequence !== analysisSequence) return;
    stopHtmlRequest();
    analysisPending = false;
    generateBtn.disabled = buildInFlight;
    if (uploadFailure) {
      setHtmlFileError(uploadFailure.message, { hint: uploadFailure.hint });
      htmlUploadRetry.classList.toggle('hidden', !uploadFailure.retry);
      if (uploadFailure.retry && htmlUploadSession) {
        const confirmed = Math.floor(htmlUploadSession.received * 100 / file.size);
        setHtmlUploadProgress(confirmed, 'upload.saved');
        htmlUploadProgress.classList.remove('hidden');
      } else {
        setHtmlUploadProgress(0, 'mode.htmlHint');
      }
      workspace.classList.add('hidden');
      return;
    }
    setHtmlUploadProgress(100, 'analysis.statusDone');
    workspace.classList.remove('hidden');
    buildOutput.classList.add('hidden');
    resultPanel.classList.add('hidden');
    showHtmlAnalysisResults(data);
    scheduleWorkspaceReveal(120);
  }

  function showHtmlAnalysisResults(data) {
    analysisStatus.textContent = t('analysis.statusDone');
    analysisStatus.className = 'status-badge done';
    const suggestedName = String(data.name || '').trim()
      || (htmlFile ? htmlFile.name.replace(/\.(html?|zip)$/i, '') : '');
    if (suggestedName) {
      syncInputValue(appNameInput, suggestedName);
      updateAppNameSourceNote(data.name ? 'title_full' : '', suggestedName);
    }
    const themeColor = String(data.color || '').trim();
    if (/^#[0-9a-fA-F]{3,8}$/.test(themeColor)) {
      syncInputValue(appColorInput, themeColor);
      colorHex.textContent = themeColor.toUpperCase();
    }
    if (data.iconDataUrl) {
      detectedIconDataUrl = String(data.iconDataUrl);
      setRestoreIconState(detectedIconDataUrl, {
        label: t('icon.autoFetched'),
        fileName: t('icon.autoFetchedFile'),
        buttonLabel: t('icon.restoreAutoFetch'),
      });
      fillIconPreview(detectedIconDataUrl, t('icon.autoFetched'));
      if (customIconFileName) customIconFileName.textContent = t('icon.autoFetchedFile');
    } else {
      detectedIconDataUrl = '';
      setRestoreIconState('', {});
      // Nothing to auto-fetch from an uploaded bundle — say so instead of
      // leaving the icon area looking like the upload never happened (#329).
      fillIconPreview('', '', t('config.iconNone'));
      setIconMissingNote(true);
    }
    analysisBody.innerHTML = `
      <div class="analysis-results">
        <div class="analysis-item"><span class="label">${escapeHtml(t('analysis.suggestedName'))}</span><span class="value good">${escapeHtml(suggestedName || t('analysis.notSaved'))}</span></div>
        <div class="analysis-item"><span class="label">${escapeHtml(t('analysis.iconStatus'))}</span><span class="value ${data.iconDataUrl ? 'good' : 'info'}">${escapeHtml(data.iconDataUrl ? t('analysis.iconAutoFetched') : t('analysis.iconNotDetected'))}</span></div>
        <div class="analysis-item"><span class="label">${escapeHtml(t('analysis.htmlFiles'))}</span><span class="value info">${Number(data.fileCount || 0).toLocaleString(locale())}</span></div>
        <div class="analysis-item"><span class="label">${escapeHtml(t('analysis.htmlTotalSize'))}</span><span class="value info">${escapeHtml(formatBytes(data.totalBytes || 0))}</span></div>
        <div class="analysis-item"><span class="label">${escapeHtml(t('analysis.htmlSource'))}</span><span class="value info">${escapeHtml(t('analysis.htmlSourceValue'))}</span></div>
      </div>`;
  }

  let urlInvalidTimer = null;
  function clearUrlInvalid() {
    clearTimeout(urlInvalidTimer);
    urlInputWrap.classList.remove('is-invalid');
    urlInput.removeAttribute('aria-invalid');
  }
  function markUrlInvalid() {
    clearTimeout(urlInvalidTimer);
    urlInputWrap.classList.add('is-invalid');
    urlInput.setAttribute('aria-invalid', 'true');
    urlInput.focus();
    urlInvalidTimer = setTimeout(clearUrlInvalid, 2400);
  }
  urlInput.addEventListener('input', () => {
    clearUrlInvalid();
    setCreationDone(false);
  });

  async function startDistill(reanalyzingUpdate = false) {
    const raw = urlInput.value.trim();
    const url = reanalyzingUpdate ? normalizedUpdateUrl() : normalizeUrl(raw);
    if (reanalyzingUpdate ? !url : !raw || !isValidUrl(raw)) {
      if (reanalyzingUpdate) notify(t('update.invalidUrl'), 'error');
      else markUrlInvalid();
      return;
    }
    if (buildInFlight) return;
    if (!reanalyzingUpdate) {
      clearAppUpdate();
      setCreationDone(false);
      currentUrl = url;
    }
    const sequence = ++analysisSequence;
    analysisPending = true;
    generateBtn.disabled = true;
    workspace.classList.remove('hidden');
    buildOutput.classList.add('hidden');
    resultPanel.classList.add('hidden');
    analysisStatus.textContent = t('analysis.statusAnalyzing');
    analysisStatus.className = 'status-badge';
    analysisBody.innerHTML = `<div class="analysis-loader"><div class="loader-bar"></div><p id="loader-text">${escapeHtml(t('analysis.fetching'))}</p></div>`;
    scheduleWorkspaceReveal(120);

    const unlockTimer = setTimeout(() => {
      if (sequence !== analysisSequence || buildInFlight) return;
      analysisPending = false;
      generateBtn.disabled = false;
      if (!reanalyzingUpdate) applySiteDefaults(simulateAnalysis(url));
      analysisBody.innerHTML = `<div class="analysis-item analysis-notice"><span class="value info">${escapeHtml(t('analysis.waiting'))}</span></div>`;
      if (revealAfterAnalysis) scheduleWorkspaceReveal(0);
    }, 2200);

    let data;
    let failureReason = '';
    try {
      const res = await fetch('/api/analyze', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ url }),
      });
      if (res.ok) {
        data = await res.json();
      } else {
        const err = await res.json().catch(() => null);
        failureReason = apiErrorMessage(err && err.detail, 'analysis.failed.generic');
      }
    } catch (_err) {
      failureReason = t('analysis.failed.network');
    } finally {
      clearTimeout(unlockTimer);
    }

    if (!data) {
      data = simulateAnalysis(url);
      data.analysisFailed = true;
      data.failureReason = failureReason || t('analysis.failed.generic');
    }
    if (sequence !== analysisSequence || buildInFlight || creationDone) return;
    analysisPending = false;
    generateBtn.disabled = buildInFlight;
    showAnalysisResults(data);
    if (data.iconToken) loadAnalysisIcon(data.iconToken, sequence);
    if (revealAfterAnalysis) scheduleWorkspaceReveal(0);
  }

  function simulateAnalysis(url) {
    const host = new URL(url).hostname.replace('www.', '');
    const suggestedName = host.split('.')[0].charAt(0).toUpperCase() + host.split('.')[0].slice(1);
    return {
      title: suggestedName,
      suggestedName,
      suggestedNameSource: 'host_fallback',
      url: url,
      host: host,
      favicon: `https://www.google.com/s2/favicons?domain=${host}&sz=64`,
      faviconDataUrl: '',
      themeColor: '#7c3aed',
      // Analysis didn't run (fetch failed) — show N/A rather than fabricated
      // numbers. Previously this returned random ad/tracker counts, which
      // misled users about sites we never actually inspected.
      originalSize: 'N/A',
      distilledSize: 'N/A',
      speedBoost: 'N/A',
    };
  }

  function buildRecoveredAnalysisData(item) {
    const recipe = item && item.recipe && typeof item.recipe === 'object' ? item.recipe : {};
    const targetUrl = String(item.target_url || recipe.url || '').trim();
    let host = '';
    try {
      host = new URL(targetUrl).hostname.replace(/^www\./i, '');
    } catch (_err) {}
    const suggestedName = String(item.name || recipe.name || host || item.app_id || '').trim();
    const title = String(
      recipe.title
      || recipe.site_title
      || recipe.site_name
      || suggestedName
      || host
    ).trim();
    const suggestedNameSource = String(
      recipe.suggestedNameSource
      || recipe.suggested_name_source
      || recipe.name_source
      || ''
    ).trim();
    return {
      title,
      suggestedName,
      suggestedNameSource,
      host,
      targetUrl,
      hasIcon: !!item.icon_url || !!recipe.custom_icon_uploaded,
    };
  }

  function showRecoveredAnalysisResults(item) {
    const data = buildRecoveredAnalysisData(item || {});
    analysisStatus.textContent = t('analysis.statusRecovered');
    analysisStatus.className = 'status-badge done';
    analysisBody.innerHTML = `
      <div class="analysis-results">
        <div class="analysis-item"><span class="label">${escapeHtml(t('analysis.siteTitle'))}</span><span class="value info">${escapeHtml(data.title || t('analysis.notSaved'))}</span></div>
        <div class="analysis-item"><span class="label">${escapeHtml(t('analysis.suggestedName'))}</span><span class="value good">${escapeHtml(data.suggestedName || t('analysis.notSaved'))}</span></div>
        <div class="analysis-item"><span class="label">${escapeHtml(t('analysis.nameSource'))}</span><span class="value info">${escapeHtml(data.suggestedNameSource ? nameSourceLabel(data.suggestedNameSource) : t('analysis.fromHistory'))}</span></div>
        <div class="analysis-item"><span class="label">${escapeHtml(t('analysis.iconStatus'))}</span><span class="value ${data.hasIcon ? 'good' : 'info'}">${escapeHtml(data.hasIcon ? t('analysis.iconRecovered') : t('analysis.iconNotSaved'))}</span></div>
        <div class="analysis-item"><span class="label">${escapeHtml(t('analysis.targetUrl'))}</span><span class="value info">${escapeHtml(data.targetUrl || data.host || t('analysis.notSaved'))}</span></div>
      </div>
      ${editingApp?.sourceType === 'url' ? `<div class="analysis-actions">
        <button id="reanalyze-btn" class="btn-secondary" type="button">${escapeHtml(t('analysis.reanalyze'))}</button>
      </div>` : ''}`;
    const reanalyzeBtn = document.getElementById('reanalyze-btn');
    if (reanalyzeBtn) {
      reanalyzeBtn.addEventListener('click', async () => {
        reanalyzeBtn.disabled = true;
        reanalyzeBtn.textContent = t('analysis.reanalyzing');
        try {
          await startDistill(true);
        } finally {
          reanalyzeBtn.disabled = false;
          reanalyzeBtn.textContent = t('analysis.reanalyze');
        }
      });
    }
  }

  function applySiteIcon(dataUrl, iconRef) {
    siteIconPreview = iconRef && dataUrl ? { dataUrl, iconRef } : null;
    detectedIconDataUrl = dataUrl || '';
    if (detectedIconDataUrl) {
      setRestoreIconState(detectedIconDataUrl, {
        label: t('icon.autoFetched'),
        fileName: t('icon.autoFetchedFile'),
        buttonLabel: t('icon.restoreAutoFetch'),
      });
      if (iconEditedAt === analysisSequence) return;
      fillIconPreview(detectedIconDataUrl, t('icon.autoFetched'));
      if (customIconFileName) customIconFileName.textContent = t('icon.autoFetchedFile');
    } else {
      setRestoreIconState('', {});
      if (iconEditedAt !== analysisSequence) fillIconPreview('', '');
    }
  }

  function applySiteDefaults(data) {
    if (nameEditedAt !== analysisSequence) {
      const name = String(data.suggestedName || data.siteName || data.title || data.host || '').trim();
      syncInputValue(appNameInput, name);
      updateAppNameSourceNote(data.suggestedNameSource, name);
    }
    if (colorEditedAt !== analysisSequence) {
      const color = String(data.themeColor || '#7c3aed').trim() || '#7c3aed';
      syncInputValue(appColorInput, color);
      colorHex.textContent = color.toUpperCase();
    }
    applySiteIcon(data.faviconDataUrl, data.iconRef);
  }

  async function loadAnalysisIcon(token, sequence) {
    let preview;
    try {
      const res = await fetch('/api/analyze/icon/' + encodeURIComponent(token), { cache: 'no-store' });
      if (res.ok) preview = await res.json();
    } catch {}
    if (sequence !== analysisSequence || buildInFlight || creationDone) return;
    const icon = preview?.faviconDataUrl;
    if (icon) applySiteIcon(icon, preview.iconRef);
    const label = analysisBody.querySelector('[data-icon-status]');
    if (label) {
      label.className = icon ? 'value good' : 'value info';
      label.textContent = t(icon ? 'analysis.iconAutoFetched' : 'analysis.iconNotDetected');
    }
  }

  function showAnalysisResults(data) {
    const status = data.partial ? 'analysis.statusPartial' : 'analysis.statusDone';
    analysisStatus.textContent = t(data.analysisFailed ? 'analysis.statusFailed' : status);
    analysisStatus.className = data.analysisFailed ? 'status-badge warn' : 'status-badge done';
    const title = String(data.title || data.host || '').trim();
    const suggestedName = String(data.suggestedName || data.siteName || data.title || data.host || '').trim();
    const suggestedNameSourceLabel = nameSourceLabel(data.suggestedNameSource);
    const iconStatus = data.iconToken ? 'analysis.iconLoading' : data.faviconDataUrl ? 'analysis.iconAutoFetched' : 'analysis.iconNotDetected';
    setIconMissingNote(false);
    applySiteDefaults(data);

    if (data.analysisFailed) {
      analysisBody.innerHTML = `
        <div class="analysis-results">
          <div class="analysis-item analysis-notice">
            <span class="value warn">${escapeHtml(data.failureReason)}</span>
          </div>
          <div class="analysis-item"><span class="label">${escapeHtml(t('analysis.suggestedName'))}</span><span class="value info">${escapeHtml(suggestedName)}</span></div>
          <div class="analysis-item analysis-hint">
            <span class="value info">${escapeHtml(t('analysis.failed.hint'))}</span>
          </div>
        </div>`;
      return;
    }

    if (data.authProtected) {
      // Site sits behind an auth proxy (Authelia / Cloudflare Access). The
      // server can't see the real page, so don't show the usual (empty)
      // ad/tracker stats — show an explanatory notice and point the user at
      // the manual name/icon fields. The generated app itself is unaffected:
      // the user authenticates inside the WebView on first launch.
      const providerLabel = data.authProvider === 'cloudflare_access'
        ? t('analysis.authProvider.cloudflare')
        : t('analysis.authProvider.authelia');
      analysisBody.innerHTML = `
        <div class="analysis-results">
          <div class="analysis-item analysis-notice">
            <span class="value warn">${escapeHtml(t('analysis.authProtected.notice', { provider: providerLabel }))}</span>
          </div>
          <div class="analysis-item"><span class="label">${escapeHtml(t('analysis.suggestedName'))}</span><span class="value good">${escapeHtml(suggestedName)}</span></div>
          <div class="analysis-item"><span class="label">${escapeHtml(t('analysis.nameSource'))}</span><span class="value info">${escapeHtml(suggestedNameSourceLabel)}</span></div>
          <div class="analysis-item"><span class="label">${escapeHtml(t('analysis.iconStatus'))}</span><span class="value info">${escapeHtml(t('analysis.authProtected.iconHint'))}</span></div>
          <div class="analysis-item"><span class="label">${escapeHtml(t('analysis.originalSize'))}</span><span class="value">${escapeHtml(String(data.originalSize))}</span></div>
          <div class="analysis-item analysis-hint">
            <span class="value info">${escapeHtml(t('analysis.authProtected.appWorks'))}</span>
          </div>
        </div>`;
      return;
    }

    const metrics = data.partial
      ? `<div class="analysis-item analysis-notice"><span class="value info">${escapeHtml(t('analysis.partialNotice'))}</span></div>`
      : `
        <div class="analysis-item"><span class="label">${escapeHtml(t('analysis.originalSize'))}</span><span class="value">${escapeHtml(String(data.originalSize))}</span></div>
        <div class="analysis-item"><span class="label">${escapeHtml(t('analysis.distilledSize'))}</span><span class="value good">${escapeHtml(String(data.distilledSize))}</span></div>
        <div class="analysis-item"><span class="label">${escapeHtml(t('analysis.speedBoost'))}</span><span class="value good">${escapeHtml(String(data.speedBoost))}</span></div>`;
    analysisBody.innerHTML = `
      <div class="analysis-results">
        <div class="analysis-item"><span class="label">${escapeHtml(t('analysis.siteTitle'))}</span><span class="value info">${escapeHtml(title)}</span></div>
        <div class="analysis-item"><span class="label">${escapeHtml(t('analysis.suggestedName'))}</span><span class="value good">${escapeHtml(suggestedName)}</span></div>
        <div class="analysis-item"><span class="label">${escapeHtml(t('analysis.nameSource'))}</span><span class="value info">${escapeHtml(suggestedNameSourceLabel)}</span></div>
        <div class="analysis-item"><span class="label">${escapeHtml(t('analysis.iconStatus'))}</span><span data-icon-status class="value ${data.faviconDataUrl ? 'good' : 'info'}">${escapeHtml(t(iconStatus))}</span></div>
        ${metrics}
      </div>`;
  }

  // --- Generate App ---

  async function handleGenerateClick() {
    if (buildInFlight || analysisPending) return;
    try {
      await generateAppFromCurrentForm();
    } catch (_err) {
      // failBuildProgress() already shows the error inline with a retry button.
    }
  }

  generateBtn.addEventListener('click', handleGenerateClick);
  if (buildRetryBtn) buildRetryBtn.addEventListener('click', handleGenerateClick);

  syncRestoreIconButton();

  // --- Copy Link ---
  copyBtn.addEventListener('click', () => {
    copyPlainText(appLink.value)
      .then(() => flashLabel(copyBtn.querySelector('span'), t('result.copied'), 2000))
      .catch(() => {
        appLink.focus();
        appLink.select();
        notify(t('err.copyManual'), 'error');
      });
  });

  resultPreview.addEventListener('toggle', () => {
    if (resultPreview.open && !previewFrame.hasAttribute('src')) previewFrame.src = appLink.value;
  });

  function renderResultVisibility() {
    if (!resultApp) return;
    const isPublic = resultApp.visibility === 'public';
    resultVisibility.textContent = t(isPublic ? 'publish.listed' : 'publish.unlisted');
    if (resultPublish) {
      const label = isPublic ? 'publish.edit' : 'publish.action';
      resultPublish.textContent = t(label);
      resultPublish.setAttribute('data-i18n', label);
      resultPublish.classList.toggle('hidden', !editTokens[resultApp.app_id]);
    }
  }

  function addCustomTag(value) {
    const chip = document.createElement('button');
    chip.type = 'button';
    chip.className = 'tag-chip';
    chip.dataset.tag = value;
    chip.dataset.customTag = '';
    chip.textContent = value;
    tagsPicker.querySelector('.tags-builtins').appendChild(chip);
  }

  async function savePublication(appId, options) {
    const res = await fetch(`/api/history/${encodeURIComponent(appId)}/visibility`, {
      method: 'POST',
      headers: apiHeaders(),
      body: JSON.stringify({ ...options, edit_token: editTokens[appId] || '' }),
    });
    if (!res.ok) {
      const detail = await res.json().catch(() => ({}));
      if (detail.detail === 'duplicate_public_app') throw new Error(t('err.duplicatePublic'));
      throw new Error(apiErrorMessage(detail.detail, 'err.visibilityRetry'));
    }
    const data = await res.json();
    const items = data.history?.items || [];
    renderHistory(items);
    writeRenderCache('history', { items });
    if (resultApp) {
      const updated = items.find((item) => item.app_id === resultApp.app_id);
      if (updated) resultApp = updated;
      renderResultVisibility();
    }
    loadMarket();
  }


  const navMore = document.getElementById('nav-more-btn');
  const navSecondary = document.getElementById('nav-secondary');
  const compactNavigation = window.matchMedia('(max-width: 720px)');

  function setNavMore(open) {
    navSecondary.inert = compactNavigation.matches && !open;
    navSecondary.classList.toggle('is-open', open);
    navMore.setAttribute('aria-expanded', String(open));
  }

  setNavMore(false);
  compactNavigation.addEventListener?.('change', () => setNavMore(false));
  navMore.addEventListener('click', () => setNavMore(!navSecondary.classList.contains('is-open')));
  document.addEventListener('click', (event) => {
    if (!navMore.contains(event.target) && !navSecondary.contains(event.target)) setNavMore(false);
  });
  document.addEventListener('keydown', (event) => {
    if (event.key !== 'Escape' || !navSecondary.classList.contains('is-open')) return;
    if (navSecondary.querySelector('[aria-expanded="true"]')) return;
    setNavMore(false);
    navMore.focus();
  });

  function closeRowMenus(except) {
    historyList.querySelectorAll('.row-menu').forEach((menu) => {
      if (menu === except) return;
      setMotionVisible(menu, false);
      const btn = menu.parentElement.querySelector('[data-row-menu]');
      if (btn) btn.setAttribute('aria-expanded', 'false');
    });
  }

  historyList.addEventListener('click', async (event) => {
    const row = event.target.closest('.app-row');
    const item = row && row._historyItem;
    if (historySelectMode) {
      const id = (item && item.app_id) || '';
      if (!id) return;
      const box = event.target.closest('input[data-select]');
      if (box) {
        if (box.checked) historySelected.add(id); else historySelected.delete(id);
      } else if (historySelected.has(id)) {
        historySelected.delete(id);
      } else {
        historySelected.add(id);
      }
      // Local update: toggling one checkbox used to rebuild the entire list
      // DOM. Only this row's class/checkbox and the select bar change.
      const selected = historySelected.has(id);
      row.classList.toggle('selected', selected);
      const rowBox = row.querySelector('input[data-select]');
      if (rowBox && rowBox !== box) rowBox.checked = selected;
      updateHistorySelectBar();
      return;
    }

    const menuBtn = event.target.closest('[data-row-menu]');
    if (menuBtn && row) {
      const menu = row.querySelector('.row-menu');
      const willOpen = menu.classList.contains('hidden');
      closeRowMenus(willOpen ? menu : null);
      setMotionVisible(menu, willOpen);
      menu.classList.remove('is-up');
      if (willOpen && menu.getBoundingClientRect().bottom > window.innerHeight - 8) {
        menu.classList.add('is-up');
      }
      menuBtn.setAttribute('aria-expanded', willOpen ? 'true' : 'false');
      return;
    }

    const expandEl = event.target.closest('[data-expand]');
    if (expandEl && row) {
      const detail = row.querySelector('.app-row-detail');
      const willOpen = detail.hasAttribute('hidden');
      resizeWithMotion(row, () => {
        detail.toggleAttribute('hidden', !willOpen);
        row.classList.toggle('is-expanded', willOpen);
      });
      expandEl.setAttribute('aria-expanded', willOpen ? 'true' : 'false');
      return;
    }

    const target = event.target.closest('[data-cloud], [data-open], [data-copy], [data-edit], [data-regenerate], [data-visibility-toggle], [data-report], [data-delete]');
    if (!target) {
      closeRowMenus();
      return;
    }
    closeRowMenus();

    if (target.dataset.cloud) {
      window.WtaPages.go('?view=cloud&app=' + encodeURIComponent(target.dataset.cloud));
      return;
    }
    if (target.dataset.report) {
      const appId = target.dataset.report;
      const name = (item && (item.name || item.app_id)) || appId;
      if (!(await ask(t('history.confirmReport', { name })))) return;
      try {
        target.disabled = true;
        const res = await fetch(`/api/apps/${encodeURIComponent(appId)}/report`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json', 'X-Device-Fingerprint': deviceFingerprint },
          body: JSON.stringify({ reason: t('history.reportDefaultReason') }),
        });
        if (!res.ok) throw new Error('report failed');
        notify(t('history.reportThanks'), 'success');
      } catch (_err) {
        notify(t('history.reportFailed'), 'error');
      } finally {
        target.disabled = false;
      }
      return;
    }
    if (target.dataset.delete) {
      const appId = target.dataset.delete;
      const name = (item && (item.name || item.app_id)) || appId;
      const token = editTokens[appId];
      const message = t(token ? 'history.confirmPurge' : 'history.confirmDelete', { name });
      const okText = t(token ? 'history.delete' : 'history.removeLocal');
      if (!(await ask(message, { danger: true, okText }))) return;
      target.disabled = true;
      try {
        const headers = { 'X-Device-Fingerprint': deviceFingerprint };
        if (token) headers['X-Edit-Token'] = token;
        const res = await fetch(`/api/history/${encodeURIComponent(appId)}${token ? '?purge=true' : ''}`, {
          method: 'DELETE', headers,
        });
        await finishHistoryDelete(res, token ? [appId] : [], false);
      } catch (_err) {
        notify(t('err.removeRetry'), 'error');
      } finally {
        target.disabled = false;
      }
      return;
    }
    if (target.dataset.visibilityToggle) {
      target.disabled = true;
      try {
        const next = (item && item.visibility === 'public') ? 'private' : 'public';
        await savePublication(target.dataset.visibilityToggle, { visibility: next });
        notify(t(next === 'public' ? 'publish.listed' : 'publish.unlist'), 'success');
      } catch (error) {
        notify(error.message || t('err.visibilityRetry'), 'error');
      } finally {
        target.disabled = false;
      }
      return;
    }
    if (target.dataset.open) {
      window.open(target.dataset.open, '_blank', 'noopener,noreferrer');
      return;
    }
    if (target.dataset.edit) {
      if (!item) return;
      if (!(await applyHistoryItemToForm(item))) return;
      scheduleWorkspaceReveal(80);
      return;
    }
    if (target.dataset.regenerate) {
      if (!item) return;
      if (buildInFlight) {
        notify(t('build.busy'), 'info');
        return;
      }
      try {
        target.disabled = true;
        target.textContent = t('history.regenerating');
        if (!(await applyHistoryItemToForm(item))) return;
        await generateAppFromCurrentForm();
      } catch (_err) {
        notify(t('err.regenerateRetry'), 'error');
      } finally {
        target.disabled = false;
        target.textContent = t('history.regenerate');
      }
      return;
    }
    if (target.dataset.copy) {
      try {
        await copyPlainText(target.dataset.copy);
        flashLabel(target, t('history.copied'), 1600);
      } catch (_err) {
        notify(t('err.copyManual'), 'error');
      }
      return;
    }
  });

  historyList.addEventListener('keydown', (event) => {
    if (event.key !== 'Enter' && event.key !== ' ') return;
    const expandEl = event.target.closest('[data-expand]');
    if (!expandEl) return;
    event.preventDefault();
    expandEl.click();
  });

  document.addEventListener('click', (event) => {
    if (event.target.closest('.row-menu') || event.target.closest('[data-row-menu]')) return;
    closeRowMenus();
  });

  document.addEventListener('keydown', (event) => {
    if (event.key !== 'Escape') return;
    closeRowMenus();
    if (historyMorePanel && !historyMorePanel.classList.contains('hidden')) {
      setMotionVisible(historyMorePanel, false);
      historyMoreBtn.setAttribute('aria-expanded', 'false');
      historyMoreBtn.focus();
    }
  });

  const historySearchInput = document.getElementById('history-search');
  const historySortSelect = document.getElementById('history-sort');
  const historyMoreBtn = document.getElementById('history-more-btn');
  const historyMorePanel = document.getElementById('history-more-panel');

  let historySearchTimer = null;
  if (historySearchInput) {
    historySearchInput.addEventListener('input', () => {
      // Debounce like the market search: re-rendering the whole list DOM on
      // every keystroke janked long histories.
      clearTimeout(historySearchTimer);
      historySearchTimer = setTimeout(() => {
        historyQuery = historySearchInput.value;
        renderHistory(lastHistoryItems, true);
      }, 200);
    });
  }
  if (historySortSelect) {
    historySortSelect.addEventListener('change', () => {
      historySort = historySortSelect.value || 'newest';
      renderHistory(lastHistoryItems, true);
    });
  }
  const historyVisTabs = Array.from(document.querySelectorAll('[data-history-vis]'));
  historyVisTabs.forEach((tab) => {
    tab.addEventListener('click', () => {
      if (tab.classList.contains('active')) return;
      historyVisibility = tab.dataset.historyVis || '';
      historyVisTabs.forEach((el) => {
        const active = el === tab;
        el.classList.toggle('active', active);
        el.setAttribute('aria-pressed', active ? 'true' : 'false');
      });
      renderHistory(lastHistoryItems, true);
    });
  });
  if (historyMoreBtn && historyMorePanel) {
    historyMoreBtn.addEventListener('click', (event) => {
      event.stopPropagation();
      const willOpen = historyMorePanel.classList.contains('hidden');
      setMotionVisible(historyMorePanel, willOpen);
      historyMoreBtn.setAttribute('aria-expanded', willOpen ? 'true' : 'false');
    });
    document.addEventListener('click', (event) => {
      if (historyMorePanel.classList.contains('hidden')) return;
      if (historyMorePanel.contains(event.target) || historyMoreBtn.contains(event.target)) return;
      setMotionVisible(historyMorePanel, false);
      historyMoreBtn.setAttribute('aria-expanded', 'false');
    });
  }

  function updateHistorySelectBar() {
    const visible = visibleHistoryItems();
    historySelectCount.textContent = t('history.selectedCount', { n: String(historySelected.size) });
    historyDeleteSelectedBtn.disabled = historySelected.size === 0;
    const onlyLocal = historySelected.size && !Array.from(historySelected).some(id => editTokens[id]);
    historyDeleteSelectedBtn.textContent = t(onlyLocal ? 'history.removeLocal' : 'history.deleteSelected');
    historySelectAll.checked = visible.length > 0
      && visible.every((entry) => historySelected.has(entry.app_id || ''));
    historySelectAll.indeterminate = historySelected.size > 0 && !historySelectAll.checked;
  }

  function updateHistoryToggle(total) {
    // While filtering every match is rendered, so "show all" would lie.
    const show = total > HISTORY_PREVIEW_COUNT
      && !historySelectMode
      && !historyQuery.trim()
      && !historyVisibility;
    historyToggleBtn.classList.toggle('hidden', !show);
    historyToggleBtn.textContent = historyExpanded
      ? t('history.showLess')
      : t('history.showAll', { n: String(total) });
  }

  historyToggleBtn.addEventListener('click', () => {
    historyExpanded = !historyExpanded;
    renderHistory(lastHistoryItems, true);
  });

  function setHistorySelectMode(on) {
    historySelectMode = on;
    if (!on) historySelected.clear();
    historySelectBar.classList.toggle('hidden', !on);
    historyManageBtn.classList.toggle('hidden', on);
    historyExportBtn.classList.toggle('hidden', on);
    historyImportBtn.classList.toggle('hidden', on);
    if (historyMoreBtn) {
      historyMoreBtn.classList.toggle('hidden', on);
      if (on && historyMorePanel) {
        setMotionVisible(historyMorePanel, false);
        historyMoreBtn.setAttribute('aria-expanded', 'false');
      }
    }
    renderHistory(lastHistoryItems);
  }

  historyManageBtn.addEventListener('click', () => setHistorySelectMode(true));
  historyCancelSelectBtn.addEventListener('click', () => setHistorySelectMode(false));

  historySelectAll.addEventListener('change', () => {
    const visible = visibleHistoryItems();
    historySelected.clear();
    if (historySelectAll.checked) {
      visible.forEach((entry) => historySelected.add(entry.app_id || ''));
    }
    renderHistory(lastHistoryItems);
  });

  async function finishHistoryDelete(res, owned, bulk) {
    if (!res.ok) {
      const key = res.status === 409 ? 'history.managedDelete' :
        res.status === 403 ? 'history.deleteDenied' : 'err.removeRetry';
      notify(t(key), 'error');
      if (res.status >= 500 || res.status === 404) await loadHistory();
      return;
    }
    const data = await res.json();
    const purged = bulk ? data.purged : (data.purged ? [data.app_id] : []);
    const failed = owned.filter(id => !purged?.includes(id));
    if (purged.length) {
      try {
        const stored = JSON.parse(localStorage.getItem(EDIT_TOKENS_KEY) || '{}');
        for (const id of purged) {
          if (stored[id] === editTokens[id]) delete stored[id];
        }
        localStorage.setItem(EDIT_TOKENS_KEY, JSON.stringify(stored));
      } catch (_err) {}
      for (const id of purged) delete editTokens[id];
      if (resultApp && purged.includes(resultApp.app_id)) resetCreationWorkspace();
      loadMarket(purged);
    }
    historyRequest++;
    takePrefetch('history');
    const items = data.history.items;
    writeRenderCache('history', { items });
    if (bulk && failed.length) {
      historySelected.clear();
      for (const id of failed) historySelected.add(id);
    } else if (bulk) {
      setHistorySelectMode(false);
    }
    renderHistory(items);
    if (failed.length) {
      notify(t('err.removeRetry'), 'error');
      return;
    }
    notify(t(purged.length ? 'history.purged' : 'history.deleted', { n: purged.length }), 'success');
  }

  historyDeleteSelectedBtn.addEventListener('click', async () => {
    const ids = Array.from(historySelected);
    if (!ids.length) return;
    const owned = ids.filter(id => editTokens[id]);
    const edit_tokens = Object.fromEntries(owned.map(id => [id, editTokens[id]]));
    const messages = [];
    if (owned.length) messages.push(t('history.confirmPurgeBulk', { n: owned.length }));
    if (ids.length > owned.length) messages.push(t('history.confirmDeleteBulk', { n: ids.length - owned.length }));
    const okText = t(owned.length ? 'history.deleteSelected' : 'history.removeLocal');
    if (!(await ask(messages.join(' '), { danger: true, okText }))) return;
    try {
      historyDeleteSelectedBtn.disabled = true;
      const res = await fetch('/api/history/delete-bulk', {
        method: 'POST',
        headers: apiHeaders(),
        body: JSON.stringify({ app_ids: ids, edit_tokens }),
      });
      await finishHistoryDelete(res, owned, true);
    } catch (_err) {
      notify(t('err.removeRetry'), 'error');
    } finally {
      updateHistorySelectBar();
    }
  });

  historyExportBtn.addEventListener('click', async () => {
    try {
      const res = await fetch('/api/history/export', {
        headers: { 'X-Device-Fingerprint': deviceFingerprint },
      });
      if (!res.ok) throw new Error('export failed');
      const data = await res.json();
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
      const href = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = href;
      link.download = `webtoapp-history-${new Date().toISOString().slice(0, 10)}.json`;
      link.click();
      URL.revokeObjectURL(href);
    } catch (_err) {
      notify(t('err.exportRetry'), 'error');
    }
  });

  historyImportBtn.addEventListener('click', () => {
    historyImportInput.click();
  });

  historyImportInput.addEventListener('change', async () => {
    const file = historyImportInput.files && historyImportInput.files[0];
    if (!file) return;
    try {
      const text = await file.text();
      const payload = JSON.parse(text);
      const res = await fetch('/api/history/import', {
        method: 'POST',
        headers: apiHeaders(),
        body: JSON.stringify(payload),
      });
      if (!res.ok) throw new Error('import failed');
      const data = await res.json();
      renderHistory((data.history && data.history.items) || []);
      notify(t('history.importDone', { imported: data.imported, restored: data.restored }), 'success');
    } catch (_err) {
      notify(t('err.importFormat'), 'error');
    } finally {
      historyImportInput.value = '';
    }
  });

  // --- Recipe Cards ---
  document.querySelectorAll('.recipe-card').forEach(card => {
    card.addEventListener('click', () => {
      const url = card.dataset.url;
      if (url) {
        urlInput.value = url;
        cancelPendingAutoScroll();
        if (window.scrollY > 120) {
          window.scrollTo({ top: 0, behavior: 'smooth' });
        }
        setTimeout(startDistill, 500);
      }
    });
  });

  // --- Nav scroll effect ---
  const nav = document.getElementById('nav');
  let navScrolled = null;
  let navTicking = false;
  function syncNavScrolled() {
    navTicking = false;
    const scrolled = window.scrollY > 50;
    if (scrolled === navScrolled) return;
    navScrolled = scrolled;
    nav.classList.toggle('is-scrolled', scrolled);
  }
  window.addEventListener('scroll', () => {
    if (navTicking) return;
    navTicking = true;
    window.requestAnimationFrame(syncNavScrolled);
  }, { passive: true });
  syncNavScrolled();

  // --- Util ---
  function readFileAsDataUrl(file) {
    return new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(String(reader.result || ''));
      reader.onerror = () => reject(reader.error || new Error('file read failed'));
      reader.readAsDataURL(file);
    });
  }

  // --- Language switcher ---
  (function initLanguageSwitcher() {
    const select = document.getElementById('lang-select');
    if (!select || !window.I18n) return;
    window.I18n.supported.forEach((lang) => {
      const opt = document.createElement('option');
      opt.value = lang;
      opt.textContent = window.I18n.nativeNames[lang] || lang;
      select.appendChild(opt);
    });
    select.value = window.I18n.current;
    select.addEventListener('change', () => {
      window.I18n.setLanguage(select.value);
    });
    // Re-render dynamic (JS-generated) content whenever the language changes.
    window.addEventListener('i18n:changed', () => {
      select.value = window.I18n.current;
      if (lastHistoryItems.length) renderHistory(lastHistoryItems);
      renderPendingBuilds();
      if (htmlFile && htmlUploadProgress.dataset.status) {
        setHtmlUploadProgress(htmlUploadProgress.value, htmlUploadProgress.dataset.status, htmlUploadProgress.dataset.attempt);
      }
      if (buildInFlight) generateBtn.textContent = t('build.buttonBusy');
      renderResultVisibility();
      renderUpdateOutcome();
    });
  })();

  initQqGroup();
  const pageServices = { t, locale, relTime, escapeHtml, notify, ask, apiHeaders, apiUploadHeaders,
    takePrefetch, readRenderCache, writeRenderCache, getAbsoluteUrl, languageLabel };
  const loadBoard = window.WtaBoard(pageServices);
  const loadProfile = window.WtaProfile(pageServices);
  const loadMarket = window.WtaMarket(pageServices);
  let statsLoaded = false;
  let cloudAvailable = false;
  let cloudCapabilities;
  function loadCloudCapabilities() {
    return cloudCapabilities ||= fetch('/api/cloud/capabilities').then(r => r.json()).then(data => {
      cloudAvailable = !!data.enabled;
      if (cloudAvailable && lastHistoryItems.length) renderHistory(lastHistoryItems);
    }).catch(() => {});
  }
  window.WtaPages.start((page, user) => {
    if (page === 'cloud') window.WtaCloud.start({
      token:id=>editTokens[id] || '', save:saveBuildEditToken, confirm:text=>ask(text,{danger:true}),
      build:async id=>{
        let items=await loadHistory();
        if(!items.some(row=>row.app_id===id)){await attachHistoryItem(id);items=await loadHistory();}
        const item=items.find(row=>row.app_id===id);
        if(item)await applyHistoryItemToForm(item);
        else throw new Error(t('cloud.restoreHistory'));
      }
    });
    cancelPendingAutoScroll();
    setNavMore(false);
    if (page === 'create' && !statsLoaded) {
      statsLoaded = true;
      loadHomepageStats();
    }
    if (page === 'history') Promise.all([loadHistory(), loadCloudCapabilities()]).then(async ([items]) => {
      const detached=document.getElementById('cloud-detached');
      detached.hidden=true;
      detached.replaceChildren();
      if(cloudAvailable){
        const list=await fetch('/api/cloud/mine').then(r=>r.json()).catch(()=>({apps:[]}));
        for(const managed of (list.apps || [])){
          if(items.some(row=>row.app_id===managed.id))continue;
          const a=document.createElement('a');
          a.className='btn-secondary';
          a.textContent=t('cloud.manage')+' · '+managed.name;
          a.href='?view=cloud&app='+encodeURIComponent(managed.id);
          a.dataset.viewLink='';
          detached.append(a);
          detached.hidden=false;
        }
      }
      if (!items.length) recoverHistoryFromPageContext();
    });
    if (page === 'create') loadMarket();
    if (page === 'board') loadBoard();
    if (page === 'profile') loadProfile(user);
  });
  restoreBuilds();

  function sleep(ms) { return new Promise(r => setTimeout(r, ms)); }


})();
