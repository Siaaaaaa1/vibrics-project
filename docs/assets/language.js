'use strict';

// Keep the same players, form controls and expanded panels when switching languages.
const language = (() => {
  const root = document.documentElement;
  const catalog = window.VIBRICS_ZH;
  const dictionary = {...catalog.page, ...catalog.controls, ...catalog.examples};
  const reverse = new Map(Object.entries(catalog.page).map(([en, zh]) => [zh, en]));
  const original = root.lang;
  const links = [...document.querySelectorAll('[data-language]')];
  const fields = [];

  function bind(value, write) {
    const clean = value.trim();
    const en = original === 'en' ? clean : reverse.get(clean);
    if (!en || !Object.hasOwn(catalog.page, en)) return;
    const zh = catalog.page[en];
    const before = value.replace(clean, en);
    const after = value.replace(clean, zh).replace(/^ +(?=[，。])/, '');
    const english = /^[，。]/.test(zh) && /^[a-z]/i.test(en) ? ' ' + before.trimStart() : before;
    fields.push(chinese => write(chinese ? after : english));
  }

  const walker = document.createTreeWalker(document, NodeFilter.SHOW_TEXT);
  while (walker.nextNode()) {
    const node = walker.currentNode;
    if (node.parentElement?.closest('script,style,code,[data-language]')) continue;
    bind(node.data, value => { node.data = value; });
  }
  for (const node of document.querySelectorAll('[title],[alt],[aria-label],meta[name=description]')) {
    for (const attr of ['title', 'alt', 'aria-label', 'content']) {
      if (node.hasAttribute(attr)) bind(node.getAttribute(attr), value => node.setAttribute(attr, value));
    }
  }

  function target() {
    const other = root.lang === 'en' ? 'zh-CN' : 'en';
    const path = other === 'en' ? 'index.html' : 'zh.html';
    links.forEach(link => {
      link.lang = link.hreflang = other;
      link.textContent = other === 'en' ? 'English' : '\u4e2d\u6587';
      link.href = window.VIBRICS_FILES ? '#' : path + location.hash;
    });
  }

  function show(code) {
    root.lang = code;
    fields.forEach(write => write(code === 'zh-CN'));
    target();
  }

  function translate(source, ...args) {
    const localized = root.lang === 'zh-CN' && Object.hasOwn(dictionary, source) ? dictionary[source] : source;
    return args.length ? localized.replace(/\{(\d+)\}/g, (_, n) => args[n]) : localized;
  }

  for (const link of links) link.addEventListener('click', event => {
    if (!window.VIBRICS_FILES && (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey)) return;
    event.preventDefault();
    const top = link.getBoundingClientRect().top;
    const next = link.lang;
    const url = !window.VIBRICS_FILES && /^https?:$/.test(location.protocol) ? link.href : location.href;
    history.replaceState({...history.state, language: next}, '', url);
    show(next);
    document.dispatchEvent(new Event('vibrics-language'));
    window.scrollBy({top: link.getBoundingClientRect().top - top, behavior: 'instant'});
  });
  window.addEventListener('hashchange', target);
  const saved = history.state?.language;
  if (['en','zh-CN'].includes(saved) && saved !== original) show(saved);
  else target();
  return {translate, target};
})();
