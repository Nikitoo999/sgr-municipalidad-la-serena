(() => {
  const side = document.getElementById('side');
  if (!side) return;
  const nav = side.querySelector('.nav');
  const pin = side.querySelector('[data-pin="main"]');
  const desktop = matchMedia('(min-width:901px)');
  const key = 'sgr.navigation.' + side.dataset.user + '.';
  const read = name => { try { return localStorage.getItem(key + name); } catch { return null; } };
  const save = (name,value) => { try { localStorage.setItem(key + name,value); } catch {} };
  let pinned = read('main') !== '0';
  let hover = side.matches(':hover');
  function render() {
    side.toggleAttribute('data-main-expanded', pinned || hover);
    pin.setAttribute('aria-pressed',String(pinned));
    pin.title = pinned ? 'Soltar menú principal' : 'Fijar menú principal';
    pin.setAttribute('aria-label', pin.title);
    pin.querySelector('span').textContent = pin.title;
  }
  pin.onclick = () => { pinned = !pinned; save('main',Number(pinned)); render(); };
  side.onpointerenter = () => { hover=true; render(); };
  side.onpointerleave = () => { hover=false; render(); };
  desktop.addEventListener('change', () => {
    document.body.classList.remove('nav-open');
    const menu = document.getElementById('menuBtn');
    if (menu) {
      menu.setAttribute('aria-expanded', 'false');
      menu.setAttribute('aria-label', 'Abrir menú');
    }
    hover=false;
    render();
  });
  nav.querySelectorAll('details').forEach(group => {
    const name = group.querySelector('summary').title;
    group.open = !!group.querySelector('[aria-current=page]') || read(name)==='1';
    group.addEventListener('toggle', () => save(name, Number(group.open)));
  });
  nav.querySelectorAll('a:not([title])').forEach(a=>a.title=a.textContent.trim());
  side.dataset.ready='true';
  render();
  nav.scrollTop=Number(read('scroll'));
  const active=nav.querySelector('[aria-current=page]');
  if (active && desktop.matches) active.scrollIntoView({block:'nearest'});
  window.addEventListener('pagehide',()=>save('scroll',nav.scrollTop));
})();
