// Solo filtros de consulta. Los formularios de escritura mantienen su envío explícito.
(() => {
  const main = document.querySelector('#main');
  if (!main) return;
  const selector='form[data-live][method=get]';
  let timer, pending;
  function initTask(form) {
    const goal = form.querySelector('select[name=goal]');
    const staff = form.querySelector('select[name=assigned_to]');
    const delegation = form.querySelector('select[name=delegation]');
    const parent = goal || delegation;
    const child = staff || form.querySelector('select[name=responsible]');
    if (!parent || !child || !child.querySelector('[data-delegation]')) return;
    function sync() {
      const id = goal ? goal.selectedOptions[0]?.dataset.delegation : delegation.value;
      for (const option of child.options) {
        const hide = Boolean(id && option.value && option.dataset.delegation !== id);
        option.disabled = option.hidden = hide;
        if (hide && option.selected) child.value = '';
      }
    }
    parent.onchange = sync;
    sync();
  }
  function bind() { main.querySelectorAll('form').forEach(initTask); }
  bind();
  new MutationObserver(records => {
    for (const record of records) for (const node of record.addedNodes) {
      if (node.nodeType !== 1) continue;
      if (node.matches('form')) initTask(node);
      node.querySelectorAll('form').forEach(initTask);
    }
  }).observe(document.body,{childList:true,subtree:true});
  main.addEventListener('input',event=>{
    if (event.target.form?.method === 'post') {
      event.target.form.dataset.dirty='1';
      pending?.abort();
      clearTimeout(timer);
    }
  });
  function rememberPreviousPeriod(form) {
    const field = form.querySelector('select[name="periodo"], select[name="period"]');
    const current = document.getElementById('periodSel');
    if (!field || !current || current.value === field.value) return;
    const previous = new URL(location.href);
    if (!previous.searchParams.has(field.name)) {
      previous.searchParams.set(field.name, current.value);
      history.replaceState(history.state, '', previous);
    }
  }
  function syncContextControls(page) {
    for (const id of ['ctxSel', 'periodSel']) {
      const current = document.getElementById(id);
      const updated = page.getElementById(id);
      if (!current || !updated) continue;
      const next = current.form.elements.namedItem('next');
      const updatedNext = updated.form.elements.namedItem('next');
      if (next && updatedNext) next.value = updatedNext.value;
      if (id === 'periodSel') {
        const selected = updated.value;
        current.replaceChildren(...updated.options);
        current.value = selected;
        current.closest('.period-switch').title = updated.closest('.period-switch').title;
      }
    }
  }
  async function refresh(form) {
    clearTimeout(timer);
    pending?.abort();
    if (main.querySelector('form[data-dirty="1"]') &&
        !confirm('Hay cambios sin guardar. ¿Descartarlos y aplicar los filtros?')) return;
    const controller = pending = new AbortController();
    const url = new URL(form.action || location.href);
    url.search = new URLSearchParams(new FormData(form));
    main.setAttribute('aria-busy','true');
    try {
      const response = await fetch(url, {signal:controller.signal});
      if (response.redirected) { location.assign(response.url); return; }
      if (!response.ok) throw Error();
      const page = new DOMParser().parseFromString(await response.text(),'text/html');
      const next = page.querySelector('#main');
      const updated = next?.querySelector(selector);
      if (!updated || controller.signal.aborted) throw Error();
      const focus = document.activeElement;
      const caret = focus.type === 'search' ? focus.selectionStart : null;
      const name = form.contains(focus) && focus.name;
      rememberPreviousPeriod(form);
      syncContextControls(page);
      main.replaceChildren(...next.childNodes);
      if (url.href !== location.href) history.pushState({filtered:true},'',url);
      if (name) {
        const field=updated.elements.namedItem(name);
        field?.focus({preventScroll:true});
        if (field && caret !== null) field.setSelectionRange(caret,caret);
      }
      window.initTubeBoard?.();
      window.initOrgPickers?.(main);
    } catch(error) {
      if (!controller.signal.aborted) location.assign(url);
    } finally {
      if (controller===pending) main.removeAttribute('aria-busy');
    }
  }
  main.addEventListener('submit',e=>{
    if(e.target.matches(selector)){e.preventDefault();refresh(e.target);}
  });
  main.addEventListener('change',e=>{
    const form=e.target.form;
    if(!form || form.method!=='get' || e.target.tagName!=='SELECT') return;
    if(form.matches(selector)) refresh(form);
    else if(form.hasAttribute('method') && !form.closest('.smodal') && !form.querySelector('input[type=file]') && !e.target.onchange) form.requestSubmit();
  });
  main.addEventListener('input',e=>{
    if(e.target.type!=='search'||!e.target.form?.matches(selector)) return;
    pending?.abort();
    clearTimeout(timer);
    timer=setTimeout(()=>refresh(e.target.form),300);
  });
  if (main.querySelector(selector)) {
    window.addEventListener('popstate',()=>location.reload());
    window.refreshTube=()=>refresh(main.querySelector(selector));
  }
})();
