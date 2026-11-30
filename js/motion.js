(function () {
  'use strict';

  const reduced = window.matchMedia('(prefers-reduced-motion: reduce)');
  const heights = new Map();
  const damping = 8;
  const frequency = 9;
  const samples = Array.from({ length: 25 }, (_, index) => {
    const time = index / 24;
    const phase = frequency * time;
    return 1 - Math.exp(-damping * time) * (Math.cos(phase) + damping / frequency * Math.sin(phase));
  });
  samples[samples.length - 1] = 1;
  const spring = `linear(${samples.map((value) => value.toFixed(4)).join(', ')})`;
  if (window.CSS?.supports('animation-timing-function', spring)) {
    document.documentElement.style.setProperty('--motion-spring', spring);
  }

  const heightSamples = Array.from({ length: 17 }, (_, index) => {
    const time = index * 8 / 16;
    return (1 - (1 + time) * Math.exp(-time)) / (1 - 9 * Math.exp(-8));
  });

  function setVisible(element, visible) {
    element.inert = !visible;
    element.classList.toggle('hidden', !visible);
  }

  function dismiss(element) {
    if (element.inert || !element.isConnected) return;
    element.inert = true;
    if (reduced.matches || !element.animate) {
      element.remove();
      return;
    }
    const opacity = getComputedStyle(element).opacity;
    const animation = element.animate([{ opacity }, { opacity: 0 }], { duration: 150, easing: 'ease-out' });
    animation.finished.then(() => element.remove(), () => element.remove());
  }

  function frameSize(box) {
    return ['borderTopWidth', 'borderBottomWidth', 'paddingTop', 'paddingBottom']
      .reduce((size, key) => size + parseFloat(box[key]), 0);
  }

  function playHeight(element, from, to, duration, open, finish) {
    const box = getComputedStyle(element);
    const frame = box.boxSizing === 'border-box' ? 0 : frameSize(box);
    const frames = heightSamples.map((value) => ({ height: `${Math.max(0, from + (to - from) * value - frame)}px` }));
    element.classList.add('is-fold-animating');
    const animation = element.animate(frames, { duration, fill: 'forwards' });
    const motion = { animation, open };
    heights.set(element, motion);
    animation.onfinish = () => {
      if (heights.get(element) !== motion) return;
      if (finish) finish();
      animation.cancel();
      element.classList.remove('is-fold-animating');
      heights.delete(element);
    };
  }

  function resize(element, update) {
    if (!element || reduced.matches || !element.animate) {
      update();
      return;
    }
    const from = element.getBoundingClientRect().height;
    const active = heights.get(element);
    active?.animation.cancel();
    element.classList.remove('is-fold-animating');
    heights.delete(element);
    update();
    const to = element.getBoundingClientRect().height;
    if (from > 0 && to > 0 && Math.abs(to - from) > 1) playHeight(element, from, to, 280);
  }

  function toggleFold(event) {
    const summary = event.target.closest('summary');
    const fold = summary?.parentElement;
    if (!fold?.matches('details[data-motion-fold]') || event.defaultPrevented ||
        event.target.closest('a, button, input, select, textarea') || reduced.matches || !fold.animate) return;

    event.preventDefault();
    const active = heights.get(fold);
    const open = !(fold.open && (active?.open ?? true));
    const from = fold.getBoundingClientRect().height;
    active?.animation.cancel();
    fold.open = true;
    const to = open ? fold.getBoundingClientRect().height
      : summary.getBoundingClientRect().height + frameSize(getComputedStyle(fold));
    playHeight(fold, from, to, open ? 320 : 230, open, () => {
      if (!open && fold.contains(document.activeElement) && !summary.contains(document.activeElement)) {
        summary.focus({ preventScroll: true });
      }
      if (!open) fold.open = false;
    });
  }

  document.addEventListener('click', toggleFold);
  reduced.addEventListener?.('change', () => {
    if (reduced.matches) heights.forEach(({ animation }) => animation.finish());
  });

  window.WtaMotion = { setVisible, dismiss, resize };
})();
