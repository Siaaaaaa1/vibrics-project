'use strict';

const $ = selector => document.querySelector(selector);
const all = selector => [...document.querySelectorAll(selector)];
const data = window.VIBRICS_PAPER;
const t = language.translate;
const icon = (button, id) => button.querySelector('use').setAttribute('href', '#' + id);
const label = (button, value) => {
  button.title = value;
  button.setAttribute('aria-label', value);
};

// A GitHub Pages deployment can point at its own repository. Local copies use
// the bundled, portable source download and never contact a remote API.
const host = location.hostname.match(/^([a-z\d-]+)\.github\.io$/i);
const project = location.pathname.split('/')[1];
if (host && project && /^[\w.-]+$/.test(project) && !project.endsWith('.html')) {
  const link = $('[data-repository]');
  link.href = 'https://github.com/' + host[1] + '/' + project;
  link.removeAttribute('download');
  link.querySelector('span').textContent = 'GitHub';
  link.querySelector('.small use').setAttribute('href', '#arrow');
}

function switcher(name, render) {
  const buttons = all('[data-' + name + ']');
  function show(clicked) {
    for (const button of buttons) button.setAttribute('aria-pressed', String(button === clicked));
    render(clicked.dataset[name]);
  }
  buttons.forEach(button => button.addEventListener('click', () => show(button)));
  show(buttons.find(button => button.getAttribute('aria-pressed') === 'true'));
}

function cell(tr, tag, value, scope) {
  const item = document.createElement(tag);
  if (scope) item.scope = scope;
  item.textContent = value;
  tr.appendChild(item);
  return item;
}

function results(section) {
  const study = section.dataset.study;
  const ordering = study === 'alignment', rows = data[study];
  const key = ordering ? 'evaluator' : 'method';
  const score = ordering ? 'mean_order_pct' : 'top1_pct';
  const leader = ordering ? 'Vibrics (Holistic)' : 'Vibrics-Refine';
  const selected = ordering ? [leader, 'Vibrics (Utility)', 'VideoArgus', 'CLIPScore', 'Holistic VLM']
                            : [leader, 'VISTA', 'Free-form', 'VQQA', 'Resample'];
  const lookup = Object.fromEntries(rows.map(row => [row[key], row]));
  section.querySelector('.large-stat').textContent = lookup[leader][score] + '%';
  section.querySelector('.bars').replaceChildren(...selected.map(name => {
    const bar = document.createElement('div');
    bar.className = name === leader ? 'bar-row top' : 'bar-row';
    const number = lookup[name][score];
    bar.append(t(name), document.createElement('b'), document.createElement('i'));
    bar.querySelector('b').textContent = number + '%';
    bar.style.setProperty('--width', number + '%');
    return bar;
  }));
  const table = section.querySelector('.results-table');
  table.replaceChildren();
  const header = table.createTHead().insertRow();
  const titles = ordering ? ['Evaluator','Kendall','Spearman','Pearson','Expert A','Expert B','Mean (%)']
    : ['Method','Mean rank ↓','Top-1 (%)','F','C','U','Subject','Background','Imaging','Alignment','Visual','Physical'];
  titles.forEach(title => cell(header, 'th', t(title), 'col'));
  const body = table.createTBody();
  for (const row of rows) {
    const tr = body.insertRow();
    if (row[key].startsWith('Vibrics')) tr.className = 'ours';
    cell(tr, 'th', t(row[key]), 'row');
    Object.values(row).slice(1).forEach(value => cell(tr, 'td', value || '—'));
  }
}

// The links still open the original figures when dialogs are unavailable.
function figures() {
  const viewer = $('#viewer');
  if (typeof viewer.showModal !== 'function') return;
  const canvas = viewer.querySelector('.viewer-canvas');
  const preview = canvas.querySelector('img');
  const zoom = $('#zoom');
  const plan = $('#figure-10 a[data-figure]');
  function setZoom(enabled, point) {
    const x = point ? point.offsetX / preview.clientWidth : .5;
    const y = point ? point.offsetY / preview.clientHeight : .5;
    canvas.classList.toggle('zoomed', enabled);
    zoom.textContent = t(enabled ? 'Fit' : 'Zoom in');
    zoom.setAttribute('aria-pressed', String(enabled));
    if (enabled) {
      canvas.scrollLeft = x * preview.clientWidth - canvas.clientWidth / 2;
      canvas.scrollTop = y * preview.clientHeight - canvas.clientHeight / 2;
    } else {
      canvas.scrollTo(0, 0);
    }
  }
  all('[data-figure]').forEach(link => {
    link.setAttribute('aria-haspopup', 'dialog');
    link.addEventListener('click', event => {
      if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      const number = link.dataset.figure;
      const source = $('#figure-' + number + ' img');
      preview.alt = link === plan
        ? t('The revised sprint plan assigns 0–3 seconds to the start, 3–9 to the sprint, 9–12 to the finish and 12–15 to the closing shot.')
        : source.alt;
      $('#viewer-label').textContent = t('Figure {0}',number);
      preview.src = link.href;
      $('#original').href = link.href;
      setZoom(false);
      viewer.showModal();
    });
  });
  zoom.addEventListener('click', () => setZoom(!canvas.classList.contains('zoomed')));
  preview.addEventListener('click', event => setZoom(!canvas.classList.contains('zoomed'), event));
  $('#close-figure').addEventListener('click', () => viewer.close());
  viewer.addEventListener('click', event => {
    if (event.target === viewer) viewer.close();
  });
}

// Each row in Table 9 opens a request from the corresponding category.
function requestBrowser() {
  const list = $('#categories');
  const examples = new Map(data.requests.map(row => [row.id, row]));
  const cases = Object.values(window.VIBRICS_CASES);
  let rows, index;

  function select(i) {
    index = (i + rows.length) % rows.length;
    const row = rows[index], sample = examples.get(row.example_id);
    const selected = list.children[index];
    for (const button of list.children) button.setAttribute('aria-pressed', String(button === selected));
    const delta = selected.getBoundingClientRect().top - list.getBoundingClientRect().top;
    if (delta < 0) list.scrollTop += delta;
    else if (delta + selected.offsetHeight > list.clientHeight) list.scrollTop += delta + selected.offsetHeight - list.clientHeight;
    $('#sample-id').textContent = sample.id;
    $('#sample-position').textContent = (index + 1) + ' / ' + rows.length;
    $('#sample-title').textContent = t(sample.title);
    $('#sample-text').textContent = t(sample.request);
    $('#sample-spec').textContent = [t('{0} s', sample.duration_s), sample.aspect_ratio, sample.resolution].join('  ·  ');
    const video = $('#sample-video');
    const anchor = cases.find(item => item.taskId === sample.id)?.anchor;
    video.hidden = !anchor;
    if (anchor) video.href = '#' + anchor;
    else video.removeAttribute('href');
  }

  function group(dimension, position = 0) {
    list.dataset.group = dimension;
    rows = data.composition.filter(row => row.dimension === dimension);
    const maximum = Math.max(...rows.map(row => Number(row.count)));
    list.replaceChildren(...rows.map((row, i) => {
      const button = document.createElement('button');
      button.type = 'button';
      button.setAttribute('aria-controls', 'sample');
      button.style.setProperty('--length', (100 * Number(row.count) / maximum) + '%');
      const name = document.createElement('span');
      name.textContent = t(row.category);
      const bar = document.createElement('i');
      const count = document.createElement('b');
      count.textContent = row.count;
      const share = document.createElement('small');
      share.textContent = row.share_pct + '%';
      button.append(name, bar, count, share);
      button.addEventListener('click', () => select(i));
      return button;
    }));
    list.scrollTop = 0;
    select(position);
  }
  switcher('dimension', group);
  $('#previous-sample').addEventListener('click', () => select(index - 1));
  $('#next-sample').addEventListener('click', () => select(index + 1));
  document.addEventListener('vibrics-language', () => group(rows[index].dimension, index));
}

function matrix(metric) {
  const subset = $('#subset').value;
  const full = subset === 'full_240';
  $('[data-metric=human]').disabled = full;
  if (full && metric === 'human') return $('[data-metric=utility]').click();
  const rows = data.pipelines.filter(row => row.subset === subset);
  const inputs = ['Direct', 'Structured Skill', 'SCMAPR', 'VPO', 'APE'];
  const body = $('#matrix-body');
  body.replaceChildren();
  for (const generator of new Set(rows.map(row => row.generator))) {
    const values = inputs.map(source => rows.find(row => row.generator === generator && row.prompt_source === source)[metric]);
    const tr = body.insertRow();
    cell(tr, 'th', generator, 'row');
    values.forEach((value, index) => {
      const td = cell(tr, 'td', value);
      const intensity = Math.max(0, Math.min(1, (Number(value) - 20) / 70));
      td.style.setProperty('--cell', 'hsl(46 96% ' + (96 - intensity * 35) + '%)');
      if (Number(value) === Math.max(...values.map(Number))) td.classList.add('best');
      td.title = generator + ' × ' + t(inputs[index]) + ' · ' + value;
    });
  }
  const definitions = {
    utility: 'Utility gives equal weight to Fulfillment and Craft.',
    fulfillment: 'Fulfillment measures how well the video satisfies the request.',
    craft: 'Craft measures visual quality across applicable dimensions.',
    holistic: 'Holistic scores capture the Judge Agent’s overall viewing experience.',
    human: 'Experts rate overall satisfaction directly on the annotated subset.'
  };
  $('#definition').textContent = t(definitions[metric]) + ' ' + t('Scores use a 0–100 scale. Outlines mark row leaders.');
}

let noticeTimer;
function notify(message) {
  $('#notice').textContent = t(message);
  clearTimeout(noticeTimer);
  noticeTimer = setTimeout(() => { $('#notice').textContent = ''; }, 2500);
}
async function copy(button) {
  const target = document.getElementById(button.dataset.copy);
  try { await navigator.clipboard.writeText(target.textContent); }
  catch {
    const range = document.createRange();
    range.selectNodeContents(target);
    window.getSelection().removeAllRanges();
    window.getSelection().addRange(range);
    if (!document.execCommand('copy')) return notify('Text selected. Press Ctrl+C or ⌘C to copy.');
    window.getSelection().removeAllRanges();
  }
  icon(button, 'check');
  notify('Copied');
  setTimeout(() => icon(button, 'copy'), 1750);
}

initGallery(window.VIBRICS_CASES, data.sprint);
requestBrowser();
figures();
all('[data-study]').forEach(results);
switcher('metric', matrix);
$('#subset').addEventListener('change', () => matrix($('[data-metric][aria-pressed=true]').dataset.metric));
function runMode(mode) {
  const offline = mode === 'offline';
  $('#command').textContent = offline
    ? 'python -m examples.sprint'
    : 'python -m pip install -r requirements.txt\npython -m tools.pipeline examples/sprint.json --out runs/sprint --refine initial';
  $('#run-note').textContent = t(offline ? 'No API key or additional packages required.'
    : 'Requires FFmpeg, FFprobe and DASHSCOPE_API_KEY. This sends media to paid models and writes a new plan. Regeneration requires a generator adapter.');
}
switcher('run', runMode);
document.addEventListener('vibrics-language', () => {
  all('[data-study]').forEach(results);
  matrix($('[data-metric][aria-pressed=true]').dataset.metric);
  runMode($('[data-run][aria-pressed=true]').dataset.run);
  $('#notice').textContent = '';
});
all('[data-copy]').forEach(button => button.addEventListener('click', () => copy(button)));
