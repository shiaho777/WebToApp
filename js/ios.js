(() => {
  'use strict';

  const reduce = matchMedia('(prefers-reduced-motion: reduce)');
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
      if (!event.isPrimary || event.button !== 0 || drag) return;
      blockClick = false;
      const bounds = start(event.target);
      if (!bounds) return;
      const direction = getComputedStyle(host).direction === 'rtl' ? -1 : 1;
      drag = {
        id: event.pointerId, start: event.clientX, last: event.clientX, time: event.timeStamp,
        initial: bounds.checked ? bounds.travel : 0, travel: bounds.travel, direction, speed: 0, active: false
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
      move(drag.offset, drag.direction, drag.offset > drag.travel / 2);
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
      commit(fling && Math.abs(speed) > 300 ? speed > 0 : current.offset > current.travel / 2);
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

  for (const host of document.querySelectorAll('.switch')) {
    const input = host.querySelector('input');
    const track = host.querySelector('.switch-ui');
    if (CSS.supports('transition-timing-function', slide)) track.style.setProperty('--slide', slide);
    bindSlider(host, {
      fling: true,
      start() {
        if (input.disabled) return;
        return { checked: input.checked, travel: parseFloat(getComputedStyle(track).getPropertyValue('--travel')) };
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
        if (!input.disabled && input.checked !== next) input.click();
      }
    });
  }

  for (const host of document.querySelectorAll('.source-mode')) {
    const buttons = host.querySelectorAll('.mode-btn');
    bindSlider(host, {
      start(target) {
        const active = target.closest('.mode-btn.active:enabled');
        if (!active) return;
        return { checked: active === buttons[1], travel: active.offsetWidth };
      },
      move(offset, direction) {
        host.style.setProperty('--segment-offset', (offset * direction) + 'px');
      },
      reset() {
        host.style.removeProperty('--segment-offset');
      },
      commit(next) {
        const button = buttons[Number(next)];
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
