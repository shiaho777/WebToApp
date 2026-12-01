window.WtaPages = (() => {
  const screens = Array.from(document.querySelectorAll('[data-screen]'));
  const links = Array.from(document.querySelectorAll('[data-page]'));
  const names = new Set(screens.map(screen => screen.dataset.screen));
  const titles = { cloud: 'cloud.manage', history: 'history.title', market: 'market.title', board: 'board.title', profile: 'profile.title' };
  let onChange;
  let page = 'create';

  function syncTitle() {
    const key = titles[page];
    if (window.I18n) document.title = key ? window.I18n.t(key) + ' · WebToApp' : window.I18n.t('meta.title');
  }

  function render(focus) {
    const params = new URLSearchParams(location.search);
    const num = params.get('u');
    const user = num && /^\d+$/.test(num) ? num : null;
    const anchorPage = { '#history-section': 'history', '#market-section': 'market' }[location.hash];
    const requested = user ? 'profile' : params.get('view') || anchorPage;
    page = names.has(requested) ? requested : 'create';
    for (const screen of screens) screen.hidden = screen.dataset.screen !== page;
    for (const link of links) {
      if (link.dataset.page === page) link.setAttribute('aria-current', 'page');
      else link.removeAttribute('aria-current');
    }
    syncTitle();
    onChange(page, user);
    if (focus) {
      const heading = document.querySelector('[data-screen]:not([hidden]) h1');
      if (heading) {
        heading.tabIndex = -1;
        heading.focus({ preventScroll: true });
      }
      window.scrollTo({ top: 0, behavior: 'instant' });
    }
  }

  function go(href) {
    const url = new URL(href, location.href);
    if (url.href === location.href) return;
    history.pushState(null, '', url);
    render(true);
  }

  function start(change) {
    onChange = change;
    document.addEventListener('click', event => {
      const link = event.target.closest('a[data-view-link]');
      if (!link || event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      go(link.href);
    });
    window.addEventListener('popstate', () => render(true));
    window.addEventListener('i18n:changed', syncTitle);
    render(false);
  }

  return { go, start };
})();
