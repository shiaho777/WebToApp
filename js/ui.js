(function () {
  'use strict';
  if (window.WtaUI) return;

  var STYLE_ID = 'wta-ui-style';
  var CSS = [
    '.wta-toast-stack{position:fixed;left:50%;bottom:max(24px,env(safe-area-inset-bottom));transform:translateX(-50%);z-index:1000;display:flex;flex-direction:column;align-items:center;gap:8px;width:min(92vw,420px);pointer-events:none}',
    '.wta-toast{pointer-events:auto;display:flex;align-items:center;gap:12px;width:100%;min-height:52px;padding:6px 8px 6px 16px;border-radius:24px;background:var(--paper-strong,#fff);color:var(--ink,#000);font:400 .92rem/1.45 var(--font-sans,-apple-system,BlinkMacSystemFont,sans-serif);box-shadow:var(--shadow-pop,0 8px 28px -12px rgba(30,25,20,.18))}',
    '.wta-toast::before{content:"";flex:none;width:8px;height:8px;border-radius:50%;background:var(--tint,#0088ff)}',
    '.wta-toast[data-type=success]::before{background:var(--success,#34c759)}',
    '.wta-toast[data-type=error]::before{background:var(--danger,#ff383c)}',
    '.wta-toast-msg{flex:1;min-width:0;overflow-wrap:anywhere}',
    '.wta-toast-close{flex:none;display:grid;place-items:center;width:40px;height:40px;padding:0;border:0;border-radius:50%;background:transparent;color:inherit;font-size:1.1rem;line-height:1;cursor:pointer;transition:background .16s ease,color .16s ease}',
    '.wta-toast-close:hover{background:var(--paper-deep,rgba(30,25,20,.06));color:var(--ink,#000)}',
    '.wta-confirm{position:fixed;inset:0;z-index:1001;display:flex;align-items:center;justify-content:center;padding:20px;background:var(--scrim,rgba(30,25,20,.32))}',
    '.wta-confirm-card{width:min(340px,100%);padding:22px 16px 16px;text-align:center;border-radius:28px;max-height:90dvh;overflow:auto;background:var(--paper-strong,#fff);color:var(--ink,#000);box-shadow:var(--shadow-pop,0 8px 28px -12px rgba(30,25,20,.18));font:400 .95rem/1.55 var(--font-sans,-apple-system,BlinkMacSystemFont,sans-serif)}',
    '.wta-confirm-msg{margin:0 0 20px;white-space:pre-line;overflow-wrap:anywhere}',
    '.wta-confirm-actions{display:flex;flex-wrap:wrap;justify-content:center;gap:8px}',
    '.wta-confirm-actions button{flex:1 1 auto;min-height:44px;padding:0 18px;border-radius:999px;border:0;background:var(--control-fill,#eee);color:var(--ink,#000);font:500 .9rem var(--font-sans,-apple-system,BlinkMacSystemFont,sans-serif);cursor:pointer;transition:background .16s ease,border-color .16s ease}',
    '.wta-confirm-actions button:hover{background:var(--paper-deep,rgba(30,25,20,.06))}',
    '.wta-confirm-actions .wta-confirm-ok{background:var(--primary-action,#000);color:var(--on-accent,#fff)}',
    '.wta-confirm-actions .wta-confirm-ok:hover{background:var(--primary-hover,#333)}',
    '.wta-confirm-actions .wta-confirm-ok.is-danger,.wta-confirm-actions .wta-confirm-ok.is-danger:hover{background:var(--error-container,#fee);color:var(--danger-text,#bd1726)}',
    '.wta-confirm-actions button:focus-visible,.wta-toast-close:focus-visible{outline:2px solid var(--tint,#0088ff);outline-offset:2px}'
  ].join('\n');

  function ensureStyle() {
    if (document.getElementById(STYLE_ID)) return;
    var style = document.createElement('style');
    style.id = STYLE_ID;
    style.textContent = CSS;
    document.head.appendChild(style);
  }

  function label(key, fallback) {
    if (window.I18n && typeof window.I18n.t === 'function') {
      var value = window.I18n.t(key);
      if (value && value !== key) return value;
    }
    return fallback;
  }

  var stack = null;

  function dismissElement(element) {
    if (window.WtaMotion) window.WtaMotion.dismiss(element);
    else element.remove();
  }

  function getStack() {
    if (stack && document.body.contains(stack)) return stack;
    ensureStyle();
    stack = document.createElement('div');
    stack.className = 'wta-toast-stack';
    stack.setAttribute('role', 'status');
    stack.setAttribute('aria-live', 'polite');
    document.body.appendChild(stack);
    return stack;
  }

  function toast(message, options) {
    var opts = options || {};
    var type = opts.type || 'info';
    var duration = typeof opts.duration === 'number' ? opts.duration : (type === 'error' ? 6000 : 3200);
    var host = getStack();
    while (host.children.length >= 3) host.removeChild(host.firstChild);

    var el = document.createElement('div');
    el.className = 'wta-toast';
    el.setAttribute('data-type', type);
    if (type === 'error') el.setAttribute('role', 'alert');
    var msg = document.createElement('span');
    msg.className = 'wta-toast-msg';
    msg.textContent = String(message == null ? '' : message);
    var close = document.createElement('button');
    close.type = 'button';
    close.className = 'wta-toast-close';
    close.setAttribute('aria-label', label('ui.close', 'Close'));
    close.textContent = '\u00d7';
    el.appendChild(msg);
    el.appendChild(close);
    host.appendChild(el);

    var timer = null;
    function dismiss() {
      if (timer) clearTimeout(timer);
      dismissElement(el);
    }
    function arm() { if (duration > 0) timer = setTimeout(dismiss, duration); }
    close.addEventListener('click', dismiss);
    el.addEventListener('mouseenter', function () { if (timer) clearTimeout(timer); });
    el.addEventListener('mouseleave', arm);
    arm();
    return dismiss;
  }

  function confirmDialog(message, options) {
    var opts = options || {};
    ensureStyle();
    return new Promise(function (resolve) {
      var previous = document.activeElement;
      var overlay = document.createElement('div');
      overlay.className = 'wta-confirm';
      var card = document.createElement('div');
      card.className = 'wta-confirm-card';
      card.setAttribute('role', 'alertdialog');
      card.setAttribute('aria-modal', 'true');
      var msg = document.createElement('p');
      msg.className = 'wta-confirm-msg';
      msg.id = 'wta-confirm-msg-' + Date.now();
      msg.textContent = String(message == null ? '' : message);
      card.setAttribute('aria-labelledby', msg.id);
      var actions = document.createElement('div');
      actions.className = 'wta-confirm-actions';
      var cancel = document.createElement('button');
      cancel.type = 'button';
      cancel.className = 'wta-confirm-cancel';
      cancel.textContent = opts.cancelText || label('ui.cancel', 'Cancel');
      var ok = document.createElement('button');
      ok.type = 'button';
      ok.className = 'wta-confirm-ok' + (opts.danger ? ' is-danger' : '');
      ok.textContent = opts.okText || label('ui.confirm', 'OK');
      actions.appendChild(cancel);
      actions.appendChild(ok);
      card.appendChild(msg);
      card.appendChild(actions);
      overlay.appendChild(card);
      document.body.appendChild(overlay);

      function finish(result) {
        if (overlay.inert || !overlay.isConnected) return;
        document.removeEventListener('keydown', onKey, true);
        dismissElement(overlay);
        if (previous?.isConnected && previous.focus) previous.focus({ preventScroll: true });
        resolve(result);
      }
      function onKey(event) {
        if (event.key === 'Escape') {
          event.preventDefault();
          event.stopPropagation();
          finish(false);
        } else if (event.key === 'Tab') {
          event.preventDefault();
          (document.activeElement === ok ? cancel : ok).focus();
        }
      }
      cancel.addEventListener('click', function () { finish(false); });
      ok.addEventListener('click', function () { finish(true); });
      overlay.addEventListener('click', function (event) { if (event.target === overlay) finish(false); });
      document.addEventListener('keydown', onKey, true);
      (opts.danger ? cancel : ok).focus();
    });
  }

  window.WtaUI = { toast: toast, confirm: confirmDialog };
})();
