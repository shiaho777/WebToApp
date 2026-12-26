(() => {
  'use strict';

  const reduce = matchMedia('(prefers-reduced-motion: reduce)');
  if (window.visualViewport) {
    function syncKeyboard() {
      const editing = document.activeElement?.matches('input, textarea, [contenteditable=true]');
      const keyboard = editing && innerHeight - visualViewport.height * visualViewport.scale > 120;
      document.documentElement.classList.toggle('keyboard-open', Boolean(keyboard));
    }
    visualViewport.addEventListener('resize', syncKeyboard);
    document.addEventListener('focusin', syncKeyboard);
    document.addEventListener('focusout', syncKeyboard);
  }

  for (const field of document.querySelectorAll('.tool-search')) {
    const input = field.querySelector('input');
    const clear = field.querySelector('.search-clear');
    if (!clear) continue;
    field.addEventListener('click', event => {
      if (clear.contains(event.target)) {
        input.value = '';
        input.dispatchEvent(new Event('input', { bubbles: true }));
      }
      input.focus({ preventScroll: true });
    });
  }

  function setupColorSheet() {
    const input = document.getElementById('app-color');
    const sheet = document.getElementById('color-sheet');
    if (!input || !sheet?.showModal) return;
    const header = sheet.querySelector('.sheet-header');
    const code = sheet.querySelector('#color-code');
    const draft = sheet.querySelector('#color-draft');
    const confirm = sheet.querySelector('#color-apply');
    const channels = Array.from(sheet.querySelectorAll('[type=range]'));
    const palette = sheet.querySelector('.color-samples');
    const samples = new Map();
    const hex = rgb => '#' + rgb.map(n => n.toString(16).padStart(2, '0')).join('');

    function initializePalette() {
      for (let row = 0; row < 8; row++) {
        for (let col = 0; col < 12; col++) {
          const hue = (200 + col * 30) / 30;
          const light = row ? .16 + (row - 1) * .13 : 1 - col / 11;
          const saturation = row ? 1 - Math.max(0, row - 4) * .06 : 0;
          const chroma = saturation * Math.min(light, 1 - light);
          const value = hex([0, 8, 4].map(offset => {
            const k = (hue + offset) % 12;
            return Math.round(255 * (light - chroma * Math.max(-1, Math.min(k - 3, 9 - k, 1))));
          }));
          const swatch = document.createElement('input');
          swatch.type = 'radio';
          swatch.name = 'color-sample';
          swatch.value = value;
          swatch.setAttribute('aria-label', value.toUpperCase());
          swatch.style.backgroundColor = value;
          samples.set(value, swatch);
          palette.appendChild(swatch);
        }
      }
    }

    function preview(value, keepText = false) {
      const rgb = value.slice(1).match(/../g).map(pair => parseInt(pair, 16));
      draft.value = value;
      if (!keepText) code.value = value.toUpperCase();
      confirm.disabled = false;
      const selected = samples.get(value);
      const previous = palette.querySelector(':checked');
      if (previous) previous.checked = false;
      if (selected) selected.checked = true;
      channels.forEach((range, index) => {
        range.value = rgb[index];
        range.nextElementSibling.value = rgb[index];
        const colorAt = n => hex(rgb.map((v, i) => i === index ? n : v));
        range.style.backgroundImage = 'linear-gradient(to right,' + colorAt(0) + ',' + colorAt(255) + ')';
      });
    }

    input.setAttribute('aria-haspopup', 'dialog');
    input.addEventListener('click', event => {
      event.preventDefault();
      if (sheet.open || input.disabled) return;
      if (!samples.size) initializePalette();
      preview(input.value);
      sheet.showModal();
    });
    channels.forEach(range => range.addEventListener('input', () => preview(hex(channels.map(c => c.valueAsNumber)))));
    draft.addEventListener('input', () => preview(draft.value));
    palette.addEventListener('change', event => preview(event.target.value));
    code.addEventListener('input', () => {
      confirm.disabled = !code.validity.valid;
      if (!confirm.disabled) preview('#' + code.value.replace(/^#/, '').toLowerCase(), true);
    });
    sheet.querySelector('form').addEventListener('submit', event => {
      event.preventDefault();
      if (confirm.disabled || input.disabled) return;
      input.value = draft.value;
      input.dispatchEvent(new Event('input', { bubbles: true }));
      input.dispatchEvent(new Event('change', { bubbles: true }));
      sheet.close();
    });
    sheet.querySelector('#color-cancel').addEventListener('click', () => sheet.close());
    sheet.addEventListener('click', event => {
      if (event.target === sheet) sheet.close();
    });
    let drag;
    header.addEventListener('pointerdown', event => {
      if (!event.isPrimary || event.button || event.target.closest('button') || !matchMedia('(max-width: 600px)').matches) return;
      drag = { id: event.pointerId, y: event.clientY };
      header.setPointerCapture(event.pointerId);
    });
    header.addEventListener('pointermove', event => {
      if (event.pointerId !== drag?.id) return;
      sheet.style.translate = '0 ' + Math.max(0, event.clientY - drag.y) + 'px';
    });
    function releaseSheet(event) {
      if (event.pointerId !== drag?.id) return;
      const dy = event.clientY - drag.y;
      drag = null;
      sheet.style.removeProperty('translate');
      if (event.type === 'pointerup' && dy > 80) sheet.close();
      else if (!reduce.matches && dy > 0 && sheet.animate) sheet.animate([{ translate: '0 ' + dy + 'px' }, { translate: '0 0' }], { duration: 280, easing: 'ease-out' });
    }
    header.addEventListener('pointerup', releaseSheet);
    header.addEventListener('pointercancel', releaseSheet);
    header.addEventListener('lostpointercapture', releaseSheet);
  }

  setupColorSheet();

  const damping = .68;
  const phase = Math.sqrt(1 - damping ** 2);
  const samples = Array.from({ length: 41 }, (_, index) => {
    const t = 2 * Math.PI * .56 * index / (40 * .36);
    return 1 - Math.exp(-damping * t) * (Math.cos(t * phase) + damping / phase * Math.sin(t * phase));
  });
  samples[40] = 1;
  const slide = 'linear(' + samples.map(sample => sample.toFixed(4)).join(', ') + ')';

  function bindSlider(host, { start, move, reset, commit, fling = false }) {
    let drag;
    let blockClick = false;

    host.addEventListener('pointerdown', event => {
      if (!event.isPrimary || event.button !== 0 || drag || event.metaKey || event.ctrlKey || event.altKey || event.shiftKey) return;
      blockClick = false;
      const bounds = start(event.target);
      if (!bounds) return;
      const direction = getComputedStyle(host).direction === 'rtl' ? -1 : 1;
      drag = {
        id: event.pointerId, start: event.clientX, last: event.clientX, time: event.timeStamp,
        initial: bounds.index * bounds.step, step: bounds.step, travel: bounds.step * ((bounds.count || 2) - 1),
        direction, speed: 0, active: false
      };
      event.target.setPointerCapture(event.pointerId);
    });

    host.addEventListener('pointermove', event => {
      if (drag?.id !== event.pointerId) return;
      const dx = (event.clientX - drag.start) * drag.direction;
      if (!drag.active && Math.abs(dx) < 4) return;
      drag.active = true;
      drag.speed = (event.clientX - drag.last) * drag.direction * 1000 / Math.max(1, event.timeStamp - drag.time);
      drag.time = event.timeStamp;
      drag.last = event.clientX;
      drag.offset = Math.max(0, Math.min(drag.travel, drag.initial + dx));
      host.classList.add('is-dragging');
      move(drag.offset, drag.direction, Math.round(drag.offset / drag.step));
    });

    function release(event) {
      if (drag?.id !== event.pointerId) return;
      const current = drag;
      drag = null;
      if (!current.active) return;
      host.classList.remove('is-dragging');
      reset();
      if (event.type !== 'pointerup') return;
      const speed = event.timeStamp - current.time > 75 ? 0 : current.speed;
      blockClick = true;
      commit(fling && Math.abs(speed) > 300 ? Number(speed > 0) : Math.round(current.offset / current.step));
    }

    host.addEventListener('pointerup', release);
    host.addEventListener('lostpointercapture', release);
    host.addEventListener('pointercancel', release);
    host.addEventListener('click', event => {
      if (!blockClick || !event.detail) return;
      blockClick = false;
      event.preventDefault();
      event.stopPropagation();
    }, true);
  }

  const dock = document.querySelector('.workspace-nav');
  const tabs = Array.from(dock.querySelectorAll('a'));
  const compact = matchMedia('(max-width: 720px)');
  dock.addEventListener('dragstart', event => {
    if (compact.matches) event.preventDefault();
  });
  bindSlider(dock, {
    start(target) {
      const tab = target.closest('a');
      if (!compact.matches || !tab) return;
      return { index: tabs.indexOf(tab), count: tabs.length, step: tab.getBoundingClientRect().width };
    },
    move(offset) {
      dock.style.setProperty('--dock-offset', offset + 'px');
    },
    reset() {
      dock.style.removeProperty('--dock-offset');
    },
    commit(index) {
      if (!tabs[index].hasAttribute('aria-current')) tabs[index].click();
    }
  });

  for (const host of document.querySelectorAll('.switch')) {
    const input = host.querySelector('input');
    const track = host.querySelector('.switch-ui');
    if (CSS.supports('transition-timing-function', slide)) track.style.setProperty('--slide', slide);
    bindSlider(host, {
      fling: true,
      start() {
        if (input.disabled) return;
        return { index: Number(input.checked), step: parseFloat(getComputedStyle(track).getPropertyValue('--travel')) };
      },
      move(offset, direction, on) {
        track.style.setProperty('--offset', offset + 'px');
        track.style.setProperty('--track', on ? 'var(--switch-on)' : 'var(--switch-off)');
      },
      reset() {
        track.style.removeProperty('--offset');
        track.style.removeProperty('--track');
      },
      commit(next) {
        if (!input.disabled && input.checked !== Boolean(next)) input.click();
      }
    });
  }

  for (const host of document.querySelectorAll('.source-mode')) {
    const buttons = host.querySelectorAll('.mode-btn');
    bindSlider(host, {
      start(target) {
        const active = target.closest('.mode-btn.active:enabled');
        if (!active) return;
        return { index: Number(active === buttons[1]), step: active.offsetWidth };
      },
      move(offset, direction) {
        host.style.setProperty('--segment-offset', (offset * direction) + 'px');
      },
      reset() {
        host.style.removeProperty('--segment-offset');
      },
      commit(next) {
        const button = buttons[next];
        if (!button.disabled && !button.classList.contains('active')) button.click();
      }
    });
  }

  document.addEventListener('click', event => {
    const chip = event.target.closest('.market-tab, .board-filter, .platform-tab');
    if (!chip) return;
    const row = chip.parentElement;
    if (row.scrollWidth <= row.clientWidth) return;
    const bounds = chip.getBoundingClientRect();
    const viewport = row.getBoundingClientRect();
    const left = Math.min(0, bounds.left - viewport.left - 8) + Math.max(0, bounds.right - viewport.right + 8);
    if (left) row.scrollBy({left, behavior: reduce.matches ? 'instant' : 'smooth'});
  });
})();
