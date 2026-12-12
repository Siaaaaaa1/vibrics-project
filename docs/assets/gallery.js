'use strict';

function initGallery(cases, sprint) {
  const tr = language.translate;
  const get = selector => document.querySelector(selector);
  const left = get('#before'), right = get('#after'), videos = [left, right];
  const screen = get('#screen'), baseline = get('#baseline'), play = get('#play-button');
  const seek = get('#seek'), audio = get('#audio'), loop = get('#repeat'), queue = get('#playlist');
  const scores = Object.fromEntries(sprint.map(row => [row.id, row.utility]));
  const names = Object.keys(cases);
  const packed = window.VIBRICS_FILES;
  const asset = path => packed ? packed.get(path) : path;
  const web = !packed && /^https?:$/.test(location.protocol);
  const total = names.reduce((sum, key) => sum + cases[key].duration, 0);
  const runtime = Math.floor(total / 60) + ':' + String(total % 60).padStart(2, '0');
  let current, item, playing = false, frame, ticket = 0, activeMark, position;
  let preview, speaker, looping = false, remaining = 0, rangeSupport, inView = false;
  const pending = new Map();

  function make(tag, text) {
    const el = document.createElement(tag);
    if (text !== undefined) el.textContent = text;
    return el;
  }
  function press(button, value) {
    button.setAttribute('aria-pressed', String(value));
  }
  function action(button, symbol, name) {
    button.querySelector('use').setAttribute('href', '#' + symbol);
    button.title = tr(name);
    button.setAttribute('aria-label', tr(name));
  }
  function mediaLink(link, path, text) {
    link.href = asset(path);
    if (text) link.textContent = text;
    link.target = '_blank';
    link.rel = 'noopener';
    if (packed || web) link.download = path.slice(6).replaceAll('/', '-');
  }

  // Use native streaming for local media and servers with byte ranges.
  // A plain static server may need a seekable blob for the current pair.
  async function attach(video, path, revision) {
    if (!web) {
      video.src = asset(path);
      return;
    }
    if (!rangeSupport) {
      rangeSupport = fetch(path, {method: 'HEAD'})
        .then(r => r.ok && /bytes/i.test(r.headers.get('Accept-Ranges') || ''))
        .catch(() => false);
    }
    const native = await rangeSupport;
    if (revision !== video.dataset.revision) return;
    if (native) {
      video.src = path;
      return;
    }
    const response = await fetch(path, {signal: video.controller.signal});
    if (!response.ok) throw new Error('Video unavailable');
    const blob = await response.blob();
    if (revision !== video.dataset.revision) return;
    video.localURL = URL.createObjectURL(blob);
    video.src = video.localURL;
  }
  function load(video) {
    if (pending.has(video)) return;
    const revision = video.dataset.revision;
    video.preload = 'auto';
    const task = attach(video, video.dataset.source, revision);
    pending.set(video, task);
    task.catch(() => { if (revision === video.dataset.revision) failed(); });
  }
  function prepare(video, path, name) {
    video.setAttribute('aria-label', [tr(name), tr(item.title), tr(item.origin)].join(' · '));
    mediaLink(get(video === left ? '#fallback-left' : '#fallback-right'), path);
    if (video.dataset.source === path) return;
    video.dataset.revision = String(Number(video.dataset.revision || 0) + 1);
    video.dataset.source = path;
    video.controller?.abort();
    video.controller = new AbortController();
    pending.delete(video);
    video.removeAttribute('src');
    video.poster = asset(path.replace(/\.mp4$/, '.jpg'));
    video.load();
    if (video.localURL) {
      URL.revokeObjectURL(video.localURL);
      video.localURL = null;
    }
    if (inView) load(video);
  }
  function ensureMedia() {
    inView = true;
    videos.forEach(load);
  }
  function display(time) {
    position = Math.min(item.duration, Math.max(0, time));
    seek.value = position;
    seek.style.setProperty('--progress', 100 * position / item.duration + '%');
    get('#time').value = position.toFixed(1);
    seek.setAttribute('aria-valuetext', tr('{0} seconds', position.toFixed(1)));
    const marks = item.shots;
    const index = marks.findIndex((entry, i) =>
      i === marks.length - 1 || position < (entry[1] + marks[i + 1][1]) / 2);
    if (index === activeMark) return;
    marksUI.forEach((mark, i) => mark.setAttribute('aria-current', String(i === index)));
    activeMark = index;
  }
  function jump(time) {
    display(time);
    for (const video of videos) if (video.readyState >= 1) video.currentTime = position;
  }
  function pause() {
    ticket++;
    playing = false;
    cancelAnimationFrame(frame);
    videos.forEach(video => video.pause());
    action(play, 'play', 'Play both videos');
  }
  function queueMode(count) {
    remaining = count;
    press(queue, count > 0);
    action(queue, count ? 'stop' : 'play', count ? 'Stop playlist' : 'Play all comparisons from the beginning');
    queue.querySelector('span').textContent = tr(count ? 'Stop' : 'Play all');
    queue.querySelector('small').textContent = count ? (names.length - count + 1) + ' / ' + names.length : runtime;
  }
  function loopMode(on) {
    looping = on;
    press(loop, on);
    loop.querySelector('span').textContent = tr(on ? 'Stop loop' : 'Loop moment');
    action(loop, 'reset', on ? 'Stop looping' : 'Repeat the featured moment in both clips');
  }
  function loopStart() {
    return Math.min(item.duration - 3, Math.max(0, item.start - 1.9));
  }
  function finish() {
    pause();
    if (looping) {
      jump(loopStart());
      start();
    } else if (remaining > 1) {
      queueMode(remaining - 1);
      select(names[names.length - remaining], true);
      start();
    } else {
      queueMode(0);
      jump(item.duration);
    }
  }
  function tick() {
    if (!playing) return;
    if (looping && right.currentTime >= Math.min(item.duration, loopStart() + 3.8) - .025) {
      jump(loopStart());
    } else if (right.currentTime >= item.duration || videos.some(v => v.ended)) {
      finish();
      return;
    } else {
      if (!left.seeking && !right.seeking && Math.abs(left.currentTime - right.currentTime) > .085) {
        left.currentTime = right.currentTime;
      }
      display(right.currentTime);
    }
    frame = requestAnimationFrame(tick);
  }
  function failed() {
    pause();
    queueMode(0);
    loopMode(false);
    get('#media-error').hidden = false;
  }
  async function start() {
    const token = ++ticket;
    ensureMedia();
    if (preview || position >= item.duration - .04) jump(looping ? loopStart() : 0);
    preview = false;
    playing = true;
    action(play, 'pause', 'Pause both videos');
    try {
      if (web) await Promise.all(pending.values());
      if (token !== ticket) return;
      await Promise.all(videos.map(v => v.play()));
      if (ticket === token) tick();
    } catch {
      if (ticket === token) failed();
    }
  }
  function toggle() { playing ? pause() : start(); }
  function cue(time) {
    pause();
    loopMode(false);
    preview = false;
    ensureMedia();
    jump(time);
  }
  function updateAudio() {
    videos.forEach(video => {
      video.muted = speaker !== video;
      video.parentElement.classList.toggle('audible', speaker === video);
    });
    const name = baseline.selectedOptions[0].textContent;
    audio.querySelector('span').textContent = speaker === left ? name : tr(speaker ? 'Refined' : 'Sound');
    action(audio, speaker ? 'sound' : 'mute',
      speaker === left ? 'Mute both videos' : speaker ? tr('Play {0} audio', name) : 'Play refined audio');
  }

  function evidence() {
    get('#case-request').textContent = tr(item.request);
    get('#case-note').textContent = tr(item.note);
    get('#case-source').href = asset(item.source);
    get('#case-source span').textContent = tr(item.checks ? 'Prompts and results' : current === 'sprint' ? 'Case scores' : 'Case data');
    get('#case-files').replaceChildren(...item.files.map((path, index) => {
      const link = make('a');
      const label = index === 0 ? (item.checks ? 'Direct' : 'Initial') :
        index === item.files.length - 1 ? 'Refined' : 'Free-form';
      mediaLink(link, path, tr(label) + ' MP4');
      return link;
    }));
    get('#run-evidence').hidden = !item.checks;
    get('#case-rubric').hidden = !item.checks;
    get('#case-rubric').removeAttribute('href');
    get('#evidence-count').textContent = item.checks ? tr('{0} checks', item.checks.length) : '';
    if (!item.checks) return;
    get('#case-rubric').href = asset(item.rubric);
    get('#case-review').textContent = tr(item.review);
    get('#events').replaceChildren(...item.shotsPlan.map(event => {
      const row = make('li');
      row.append(make('span', tr('{0} s', event.start_s + '–' + event.end_s)), make('p', tr(event.action)));
      return row;
    }));
    const labels = {met:'Met', not_met:'Missed', insufficient_evidence:'Unclear', not_applicable:'N/A'};
    get('#check-rows').replaceChildren(...item.checks.map(([id, requirement, before, after]) => {
      const row = make('tr'), title = make('th');
      title.scope = 'row';
      title.append(make('span', id), tr(requirement));
      row.append(title);
      for (const outcome of [before, after]) {
        const cell = make('td', tr(labels[outcome] || outcome));
        cell.dataset.result = outcome;
        row.append(cell);
      }
      return row;
    }));
  }
  function caseLabels() {
    get('#case-goal').textContent = tr(item.goal);
    get('#case-origin').textContent = tr(current === 'sprint' ? 'Fig. 11 · LTX 2.5' : item.origin);
    baseline.options[0].textContent = tr(item.checks ? 'Direct' : 'Initial');
    baseline.options[1].textContent = tr('Free-form');
    get('.end').textContent = tr('{0} s', item.duration.toFixed(1));
    marksUI.forEach((button, i) => {
      const [title, time] = item.shots[i];
      button.dataset.time = time;
      button.replaceChildren(make('span', tr(title)), tr('{0} s', time.toFixed(1)));
      button.setAttribute('aria-label', tr('Compare {0} at {1} seconds', tr(title).toLowerCase(), time));
    });
    options.forEach(button => {
      const spec = cases[button.dataset.case];
      button.querySelector('span').textContent = tr(spec.label);
      button.setAttribute('aria-label', [tr(spec.label), tr(spec.origin), tr('{0} seconds', spec.duration)].join(' · '));
    });
  }
  function selectBaseline() {
    pause();
    get('#media-error').hidden = true;
    const free = baseline.value === 'free-form';
    baseline.classList.toggle('wide', free);
    prepare(left, item.files[free ? 1 : 0], baseline.selectedOptions[0].text);
    get('#left-score').textContent = current === 'sprint' ? scores[baseline.value] : '';
    get('#case-description').textContent = tr(free && item.freeform ? item.freeform : item.caption);
    updateAudio();
  }
  function select(name, writeHash = false) {
    if (!Object.hasOwn(cases, name)) return;
    pause();
    loopMode(false);
    current = name;
    item = cases[name];
    const isSprint = current === 'sprint';
    const extra = Boolean(item.checks);
    preview = true;
    if (!remaining) speaker = null;
    options.forEach(button => press(button, button.dataset.case === name));
    get('#case-count').textContent = String(names.indexOf(name) + 1).padStart(2, '0') + ' / ' + String(names.length).padStart(2, '0');
    get('#figure-10 a').hidden = !isSprint;
    baseline.value = 'initial';
    baseline.disabled = extra;
    baseline.closest('label').classList.toggle('fixed', extra);
    screen.querySelectorAll('.score').forEach(el => el.hidden = !isSprint);
    get('#right-score').textContent = isSprint ? scores.refined : '';
    seek.max = item.duration;
    for (const panel of get('#case-evidence').querySelectorAll('details')) panel.open = false;
    get('#case-evidence').open = false;
    caseLabels();
    activeMark = null;
    display(item.start);
    prepare(right, item.files.at(-1), 'Vibrics-Refine');
    selectBaseline();
    jump(item.start);
    evidence();
    if (writeHash && location.hash !== '#' + item.anchor) {
      history.replaceState(history.state, '', '#' + item.anchor);
      language.target();
    }
  }
  function fromHash() {
    if (location.hash === '#compare') return names[0];
    if (location.hash === '#figure-10') return 'sprint';
    return names.find(key => '#' + cases[key].anchor === location.hash);
  }
  const marksUI = Array.from({length: 4}, () => {
    const button = make('button');
    button.type = 'button';
    button.addEventListener('click', () => cue(Number(button.dataset.time)));
    get('.shots').appendChild(button);
    return button;
  });
  const options = names.map(key => {
    const spec = cases[key], button = make('button'), img = make('img');
    if (!document.getElementById(spec.anchor)) {
      const anchor = make('span');
      anchor.id = spec.anchor;
      anchor.className = 'gallery-anchor';
      get('.cinema').prepend(anchor);
    }
    button.type = 'button';
    button.dataset.case = key;
    button.setAttribute('aria-controls','comparison');
    img.src = asset(spec.cover);
    img.alt = '';
    button.append(img, make('span', spec.label));
    button.addEventListener('click', () => {
      queueMode(0);
      select(key,true);
      ensureMedia();
      const box = get('.cinema').getBoundingClientRect();
      if (box.top < -12) get('.cinema').scrollIntoView({block:'start'});
    });
    get('.case-picker').appendChild(button);
    return button;
  });
  videos.forEach(video => {
    video.addEventListener('loadedmetadata', () => { video.currentTime = position; });
    video.addEventListener('error', () => { if (video.error) failed(); });
    video.addEventListener('click', toggle);
  });
  play.addEventListener('click', toggle);
  get('#restart').addEventListener('click', () => { cue(0); start(); });
  seek.addEventListener('input', () => cue(Number(seek.value)));
  queue.addEventListener('click', () => {
    if (remaining) {
      pause();
      queueMode(0);
    } else {
      queueMode(names.length);
      select(names[0], true);
      start();
    }
  });
  loop.addEventListener('click', () => {
    pause();
    queueMode(0);
    if (looping) {
      loopMode(false);
      jump(item.start);
      preview = true;
    } else {
      loopMode(true);
      jump(loopStart());
      start();
    }
  });
  audio.addEventListener('click', () => {
    speaker = speaker === null ? right : speaker === right ? left : null;
    updateAudio();
  });
  baseline.addEventListener('change', selectBaseline);
  document.addEventListener('vibrics-language', () => {
    caseLabels();
    evidence();
    queueMode(remaining);
    loopMode(looping);
    display(position);
    updateAudio();
    action(play, playing ? 'pause' : 'play', playing ? 'Pause both videos' : 'Play both videos');
    const free = baseline.value === 'free-form';
    get('#case-description').textContent = tr(free && item.freeform ? item.freeform : item.caption);
    prepare(left, item.files[free ? 1 : 0], baseline.selectedOptions[0].text);
    prepare(right, item.files.at(-1), 'Vibrics-Refine');
  });
  queueMode(0);
  select(fromHash() || names[0]);
  function showGallery() {
    ensureMedia();
    get('.cinema').scrollIntoView({block:'start', behavior:'instant'});
  }
  if (fromHash()) {
    window.addEventListener('load', () => requestAnimationFrame(showGallery), {once:true});
  }
  window.addEventListener('hashchange', () => {
    const key = fromHash();
    if (key) {
      queueMode(0);
      select(key);
      showGallery();
    }
  });
  if ('IntersectionObserver' in window) {
    const observer = new IntersectionObserver(entries => {
      if (entries.some(entry => entry.isIntersecting)) {
        observer.disconnect();
        ensureMedia();
      }
    }, {rootMargin:'420px 0px'});
    observer.observe(screen);
  } else ensureMedia();
  get('#fullscreen').addEventListener('click', async () => {
    if (document.fullscreenElement) return document.exitFullscreen();
    if (screen.classList.contains('expanded')) return screen.classList.remove('expanded');
    try { await screen.requestFullscreen(); }
    catch { screen.classList.add('expanded'); }
  });
  document.addEventListener('keydown', event => {
    if (event.key === 'Escape') screen.classList.remove('expanded');
  });
  document.addEventListener('visibilitychange', () => { if (document.hidden) pause(); });
}
