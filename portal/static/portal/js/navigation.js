(function () {
  'use strict';
  const side = document.getElementById('side');
  if (!side) return;
  const desktop = window.matchMedia('(min-width: 901px)');
  const toggle = side.querySelector('.maintenance-toggle');
  const panel = side.querySelector('.maintenance-panel');
  const pins = side.querySelectorAll('[data-pin]');
  const storageKey = 'sgr.navigation.' + side.dataset.user + '.';
  const pinned = {};
  let pointerInside = false;
  let open = false;

  function render() {
    side.toggleAttribute('data-main-expanded', pointerInside || pinned.main);
    const visible = desktop.matches && (open || pinned.maintenance);
    side.toggleAttribute('data-maintenance-open', visible);
    if (toggle) toggle.setAttribute('aria-expanded', String(Boolean(visible)));
    pins.forEach(function (button) {
      button.setAttribute('aria-pressed', String(pinned[button.dataset.pin]));
      const label = button.getAttribute('aria-label');
      button.title = pinned[button.dataset.pin] ? label.replace('Fijar', 'Soltar') : label;
      button.querySelector('span').textContent = button.title;
    });
  }

  function setPin(name, value) {
    pinned[name] = value;
    try { localStorage.setItem(storageKey + name, value ? '1' : '0'); }
    catch { /* La preferencia sigue disponible en esta página. */ }
  }

  pins.forEach(function (button) {
    const name = button.dataset.pin;
    try { pinned[name] = localStorage.getItem(storageKey + name) === '1'; }
    catch { pinned[name] = false; }
    button.addEventListener('click', function () {
      setPin(name, !pinned[name]);
      if (name === 'maintenance') open = true;
      render();
    });
  });

  function closeMaintenance() {
    open = false;
    if (pinned.maintenance) setPin('maintenance', false);
    render();
  }

  side.addEventListener('pointerenter', function () {
    pointerInside = true;
    render();
  });
  side.addEventListener('pointerleave', function (event) {
    // Al perder el foco de la ventana no hay un nuevo destino dentro de la página.
    if (!event.relatedTarget || !document.hasFocus()) return;
    pointerInside = false;
    if (!side.querySelector(':focus-visible')) open = false;
    render();
  });
  side.addEventListener('focusout', function (event) {
    if (!pointerInside && event.relatedTarget && !side.contains(event.relatedTarget)) {
      open = false;
      render();
    }
  });
  document.addEventListener('pointerdown', function (event) {
    if ((!pointerInside && !open) || side.contains(event.target)) return;
    pointerInside = false;
    open = false;
    render();
  });

  if (toggle) {
    toggle.addEventListener('click', function () {
      if (open || pinned.maintenance) {
        closeMaintenance();
      } else {
        open = true;
        render();
      }
    });
    toggle.addEventListener('keydown', function (event) {
      if (event.key === 'ArrowRight') {
        event.preventDefault();
        open = true;
        render();
        panel.querySelector('a').focus();
      }
    });
    side.addEventListener('keydown', function (event) {
      if (event.key === 'Escape' && (open || pinned.maintenance)) {
        event.preventDefault();
        toggle.focus();
        closeMaintenance();
      }
    });
  }
  desktop.addEventListener('change', function () {
    pointerInside = side.matches(':hover');
    open = false;
    render();
  });
  side.querySelectorAll('.side-main a:not([title])').forEach(function (link) {
    link.title = link.textContent.trim();
  });
  side.dataset.ready = 'true';
  pointerInside = side.matches(':hover');
  render();
})();
