/* ClueCraft – app shell: helpers, nav, router and all non-workspace pages. */
const App = (() => {
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const view = () => $('#view');
  const LOGO = (cls = 'logo') => `<svg class="${cls}" aria-hidden="true"><use href="#cc-logo"/></svg>`;
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

  /* very small, safe markdown (escape first, then format) */
  function md(src) {
    let s = esc(src || '');
    const blocks = [];
    s = s.replace(/```[a-zA-Z]*\n?([\s\S]*?)```/g, (m, c) => { blocks.push(c.replace(/\n$/, '')); return `@@B${blocks.length - 1}@@`; });
    s = s.replace(/`([^`\n]+)`/g, '<code>$1</code>').replace(/\*\*([^*\n]+)\*\*/g, '<strong>$1</strong>');
    const out = []; let list = null;
    const close = () => { if (list) { out.push(`</${list}>`); list = null; } };
    for (const line of s.split('\n')) {
      const ul = line.match(/^\s*[-*]\s+(.*)/), ol = line.match(/^\s*\d+[.)]\s+(.*)/);
      if (ul || ol) {
        const t = ul ? 'ul' : 'ol';
        if (list !== t) { close(); out.push(`<${t}>`); list = t; }
        out.push(`<li>${(ul || ol)[1]}</li>`);
      } else if (!line.trim()) { close(); } else if (/^@@B\d+@@$/.test(line.trim())) { close(); out.push(line.trim()); } else { close(); out.push(`<p>${line}</p>`); }
    }
    close();
    return out.join('').replace(/@@B(\d+)@@/g, (m, i) => `<pre class="code"><code>${blocks[+i]}</code></pre>`);
  }

  function toast(msg, kind = '') {
    const t = document.createElement('div');
    t.className = `toast ${kind}`; t.textContent = msg;
    $('#toast-root').appendChild(t);
    setTimeout(() => t.remove(), kind === 'error' ? 7000 : 3500);
  }
  const fail = (e) => toast(e && e.message ? e.message : 'Something went wrong.', 'error');

  function modal(html, { small = false, onClose } = {}) {
    const root = $('#modal-root');
    root.innerHTML = `<div class="overlay" role="dialog" aria-modal="true"><div class="modal ${small ? 'sm' : ''}">${html}</div></div>`;
    const close = () => { root.innerHTML = ''; document.removeEventListener('keydown', onKey); onClose && onClose(); };
    const onKey = (e) => { if (e.key === 'Escape') close(); };
    document.addEventListener('keydown', onKey);
    $('.overlay', root).addEventListener('mousedown', (e) => { if (e.target.classList.contains('overlay')) close(); });
    $$('[data-close]', root).forEach((b) => b.addEventListener('click', close));
    return { close, el: $('.modal', root) };
  }

  async function busy(btn, fn) {
    if (!btn || btn.disabled) return;
    const html = btn.innerHTML; btn.disabled = true; btn.innerHTML = `<span class="spin"></span> ${btn.dataset.busy || 'Working…'}`;
    try { return await fn(); } catch (e) { fail(e); } finally { btn.disabled = false; btn.innerHTML = html; }
  }

  const loader = (msg = 'Loading…') => `<div class="loader"><svg class="bulb-load"><use href="#cc-logo"/></svg><p>${esc(msg)}</p></div>`;
  const when = (iso) => { try { return new Date(iso + 'Z').toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' }); } catch (e) { return ''; } };
  const statusBadge = (s) => {
    if (!s) return '<span class="badge">Not submitted</span>';
    const k = s === 'Correct' ? 'b-ok' : s === 'Incorrect' ? 'b-err' : 'b-warn';
    return `<span class="badge ${k}">${esc(s)}</span>`;
  };
  const underBadge = (u) => ({ understood: '<span class="badge b-ok">Understood</span>', partial: '<span class="badge b-warn">Partially</span>', not_understood: '<span class="badge b-err">Needs more help</span>' }[u] || '<span class="badge">Not confirmed</span>');
  const stageLabel = { concept: 'Learning concept', coding: 'Coding', test: 'Follow-up test', understanding: 'Confirming understanding', completed: 'Completed' };
  const pct = (a, b) => (b ? Math.round((100 * a) / b) : 0);

  /* ------------------------------------------------------------- nav */
  const APP_LINKS = [['#/dashboard', 'Dashboard'], ['#/practice', 'Practice'], ['#/tutor', 'AI Tutor'], ['#/progress', 'My Progress'], ['#/history', 'History'], ['#/about', 'About']];
  const LAND_LINKS = [['#/', 'Home'], ['#/practice', 'Explore Problems'], ['#how', 'How It Works'], ['#/about', 'About']];

  function renderNav(route) {
    const landing = route === '';
    const links = landing ? LAND_LINKS : APP_LINKS;
    const active = (h) => (h === '#/' + route.split('/')[0] ? 'active' : (landing && h === '#/' ? 'active' : ''));
    const id = (API.state.token || '').slice(0, 8);
    $('#nav').innerHTML = `
      <a class="brand" href="#/" aria-label="ClueCraft home">${LOGO()}<span>Clue<b>Craft</b></span></a>
      <div class="nav-links" id="nav-links">${links.map(([h, t]) => `<a href="${h}" class="${active(h)}" ${h === '#how' ? 'data-how' : ''}>${t}</a>`).join('')}</div>
      <div class="nav-right">
        ${landing ? '<a class="btn btn-primary btn-sm" href="#/dashboard">Start Learning</a>' : ''}
        <button class="avatar-btn" id="av-btn" aria-haspopup="true" aria-expanded="false" title="Anonymous learning session"><span class="av">${esc((id[0] || 'A').toUpperCase())}</span><span class="t">Anonymous</span></button>
        <button class="icon-btn menu-btn" id="menu-btn" aria-label="Menu">☰</button>
        <div class="dropdown glass" id="av-menu">
          <div class="lbl">Anonymous learner</div>
          <p class="small">Session <code>${esc(id)}…</code></p>
          <p class="muted small">No account needed. Your progress is saved in the database and linked to this browser only. Clearing browser storage or using another device starts a new, empty session.</p>
          <button class="btn btn-ghost btn-sm" id="new-sess">Start a fresh session</button>
        </div>
      </div>`;
    $('#menu-btn').onclick = () => $('#nav-links').classList.toggle('open');
    $('#av-btn').onclick = (e) => { e.stopPropagation(); const m = $('#av-menu'); const o = m.classList.toggle('open'); $('#av-btn').setAttribute('aria-expanded', o); };
    document.onclick = () => { const m = $('#av-menu'); m && m.classList.remove('open'); };
    $('#av-menu').onclick = (e) => e.stopPropagation();
    $('#new-sess').onclick = () => { if (confirm('Start a fresh anonymous session? Your current progress stays in the database but will no longer be linked to this browser.')) { API.reset(); location.hash = '#/'; location.reload(); } };
    $$('#nav-links a').forEach((a) => a.addEventListener('click', () => $('#nav-links').classList.remove('open')));
    const how = $('[data-how]');
    if (how) how.onclick = (e) => { e.preventDefault(); if (location.hash !== '#/' && location.hash !== '') location.hash = '#/'; setTimeout(() => { const t = document.getElementById('how'); t && t.scrollIntoView({ behavior: 'smooth' }); }, 60); };
  }

  /* ------------------------------------------------------------- router */
  const routes = [
    [/^$/, () => landing()], [/^dashboard$/, () => dashboard()], [/^practice$/, () => practice()],
    [/^topic\/(\d+)$/, (m) => topic(+m[1])], [/^problem\/(\d+)$/, (m) => problem(+m[1])],
    [/^learn\/(\d+)$/, (m) => Learn.open(+m[1])], [/^progress$/, () => progress()],
    [/^history$/, () => historyPage()], [/^history\/(\d+)$/, (m) => historyDetail(+m[1])],
    [/^about$/, () => about()], [/^tutor$/, () => tutorPage()],
  ];
  let renderToken = 0;
  async function route() {
    const r = location.hash.replace(/^#\/?/, '');
    if (r === 'how') return;
    const my = ++renderToken;
    Learn.leave();
    document.body.classList.remove('ws-mode');
    renderNav(r);
    const found = routes.find(([re]) => re.test(r));
    window.scrollTo(0, 0);
    if (!found) { view().innerHTML = `<div class="page center"><h1>Page not found</h1><a class="btn btn-primary" href="#/dashboard">Go to dashboard</a></div>`; return; }
    view().innerHTML = `<div class="page">${loader('Loading…')}</div>`;
    try { await found[1](r.match(found[0])); } catch (e) {
      if (my !== renderToken) return;
      view().innerHTML = `<div class="page"><div class="notice err"><b>Could not load this page.</b><br>${esc(e.message)}</div><p><button class="btn btn-ghost" onclick="location.reload()">Retry</button></p></div>`;
    }
    view().focus({ preventScroll: true });
  }

  /* ------------------------------------------------------------- pages */
  function landing() {
    view().innerHTML = `
    <section class="page hero">
      <div>
        <span class="badge b-info">C Programming · Beginner friendly · No login</span>
        <h1 style="margin-top:14px">Think. Discover.<br><span>Understand.</span></h1>
        <p class="tagline">Building understanding one clue at a time.</p>
        <p class="lead">Your personal AI programming companion that teaches concepts, guides you through difficult problems, and helps you discover solutions through intelligent hints.</p>
        <div class="row" style="margin-top:22px"><a class="btn btn-primary" href="#/dashboard">Start Learning →</a><a class="btn btn-ghost" href="#/practice">Explore Problems</a></div>
      </div>
      <div class="glass mock" aria-hidden="true">
        <div class="bar-top"><i></i><i></i><i></i></div>
        <div class="mock-body">
          <div class="mock-ed"><span class="c">// main.c</span><br><span class="k">#include</span> <span class="s">&lt;stdio.h&gt;</span><br><span class="k">int</span> <span class="n">main() {</span><br>&nbsp;&nbsp;<span class="k">int</span> <span class="n">number;</span><br>&nbsp;&nbsp;<span class="n">scanf(</span><span class="s">"%d"</span><span class="n">, &amp;number);</span><br>&nbsp;&nbsp;<span class="k">if</span> <span class="n">(number</span> <span class="k">%</span> <span class="n">2 == 0)</span><br>&nbsp;&nbsp;&nbsp;&nbsp;<span class="n">printf(</span><span class="s">"Even"</span><span class="n">);</span><br><span class="n">}</span></div>
          <div class="mock-chat"><div class="b">${LOGO('logo')} <b>Hint 1 of 3</b><br>What does <code>%</code> give you after a division?</div><div class="b me">The remainder?</div><div class="b">Exactly! Now what remainder do even numbers leave when divided by 2?<div class="dots"><i class="on"></i><i></i><i></i></div></div></div>
        </div>
      </div>
    </section>
    <section class="page" style="padding-top:20px">
      <div class="grid g4">
        ${[['💡', 'Learn Before You Code', 'A Gemini-powered lesson explains the concept in simple English before you touch the editor.'], ['🧩', 'Progressive AI Hints', 'Three hints – small clue, concept, specific guidance – each based on your actual code.'], ['🔍', 'Personalized Code Feedback', 'Every attempt is reviewed: what is right, what is wrong, and the next step.'], ['✅', 'Test Your Understanding', 'Short follow-up questions check that you really understood, not just copied.']].map(([i, t, d]) => `<div class="card feature"><div class="ic">${i}</div><h3>${t}</h3><p class="muted">${d}</p></div>`).join('')}
      </div>
      <div id="how" class="section">
        <p class="eyebrow">How it works</p><h2 class="page-title">Four steps from stuck to understood</h2>
        <div class="grid g4">${[['Choose a Problem', 'Pick from 15 beginner C problems.'], ['Understand the Concept', 'Read a short lesson made for that problem.'], ['Write Code and Get Hints', 'Code in a real Monaco editor, ask for clues when stuck.'], ['Test Your Understanding', 'Answer follow-up questions and confirm what you learned.']].map(([t, d], i) => `<div class="card step"><div class="num">${i + 1}</div><h3>${t}</h3><p class="muted">${d}</p></div>`).join('')}</div>
      </div>
      <div class="section"><p class="eyebrow">Not just another chatbot</p><h2 class="page-title">Discover the answer, don't just receive it</h2>
        <div class="compare">
          <div class="card"><h3>A regular AI chatbot</h3><ul><li>Hands you the full answer straight away</li><li>You copy, paste and move on</li><li>No check that you understood</li></ul></div>
          <div class="card good"><h3>ClueCraft</h3><ul><li>Teaches the concept first</li><li>Gives one hint at a time – the server controls the level</li><li>Reviews <i>your</i> code and lets you retry</li><li>Reveals the solution only when you ask</li><li>Tests understanding before marking it learned</li></ul></div>
        </div>
      </div>
      <div class="card center section"><h2 class="page-title">Ready to craft your first clue?</h2><p class="muted">No registration. Your progress is saved automatically in this browser.</p><a class="btn btn-primary" href="#/dashboard">Start Learning →</a></div>
    </section>`;
  }

  async function dashboard() {
    const [o, topics] = await Promise.all([API.get(`/api/progress/${API.state.token}`), API.get('/api/topics')]);
    const stat = (ic, n, l) => `<div class="card stat"><div class="ic">${ic}</div><div class="n">${n}</div><div class="l">${l}</div></div>`;
    const c = o.continue_session;
    const totalProblems = topics.reduce((a, t) => a + t.problem_count, 0);
    view().innerHTML = `<div class="page">
      <p class="eyebrow">Dashboard</p><h1 class="page-title">Welcome to ClueCraft 👋</h1>
      <p class="muted">Learn C programming one clue at a time. Everything below comes from your saved learning records.</p>
      <div class="grid g2 section">
        <div class="card"><p class="eyebrow">Continue Learning</p>${c ? `<h3>${esc(c.problem_title)}</h3><p class="muted">${esc(c.topic)} · ${esc(stageLabel[c.stage] || c.stage)} · ${c.attempts} attempts · ${c.hints_used} hints</p><a class="btn btn-primary" href="#/learn/${c.session_id}">Resume →</a>` : `<h3>No session in progress</h3><p class="muted">Pick a problem to begin your first guided session.</p><a class="btn btn-primary" href="#/practice">Explore Problems →</a>`}</div>
        <div class="card"><p class="eyebrow">Recommended next problem</p>${o.recommended_next ? `<h3>${esc(o.recommended_next.title)}</h3><p class="muted">${esc(o.recommended_next.topic)} · ${esc(o.recommended_next.short_description)}</p><a class="btn btn-ghost" href="#/problem/${o.recommended_next.id}">View problem</a>` : `<h3>All problems completed 🎉</h3><p class="muted">Revisit any problem from the library to practise again.</p>`}</div>
      </div>
      <div class="grid g4 section">
        ${stat('◎', o.problems_attempted, 'Problems attempted')}${stat('✓', `${o.problems_completed}<small class="muted" style="font-size:1rem"> / ${o.total_problems}</small>`, 'Problems completed')}
        ${stat('▤', o.learning_sessions, 'Learning sessions')}${stat('💡', o.total_hints_used, 'Hints used')}
      </div>
      <div class="grid g2 section">
        <a class="card hover" href="#/practice" style="color:inherit"><div class="topic-ic">C</div><h3>C Programming</h3><p class="muted">Beginner course · ${totalProblems} problems across ${topics.length} topics</p>
          <div class="bar"><i style="width:${pct(o.problems_completed, o.total_problems)}%"></i></div><p class="small muted" style="margin-top:6px">${pct(o.problems_completed, o.total_problems)}% complete</p></a>
        <div class="card"><p class="eyebrow">Follow-up test performance</p>${o.tests_taken ? `<div class="big-score">${o.average_test_score}%</div><p class="muted">average over ${o.tests_taken} test${o.tests_taken > 1 ? 's' : ''}</p>` : '<p class="muted">No follow-up tests taken yet. Finish a problem to unlock one.</p>'}</div>
      </div>
      <div class="grid g2 section">
        <div class="card"><h3>Topic-wise progress</h3>${o.topics.map((t) => `<div style="margin:12px 0"><div class="row between small"><span>${esc(t.name)}</span><span class="muted">${t.completed}/${t.total}</span></div><div class="bar"><i style="width:${pct(t.completed, t.total)}%"></i></div></div>`).join('')}</div>
        <div class="card"><h3>Recent activity</h3>${activityHtml(o.recent_activity)}</div>
      </div></div>`;
  }

  function activityHtml(list) {
    if (!list.length) return '<p class="muted">Nothing yet – your sessions will show up here.</p>';
    return `<div class="timeline">${list.map((a) => `<a class="tl-item" href="#/${a.stage === 'completed' ? 'history/' : 'learn/'}${a.session_id}" style="color:inherit;display:block"><div class="row between"><b>${esc(a.problem_title)}</b>${statusBadge(a.final_status)}</div><div class="muted small">${esc(stageLabel[a.stage] || a.stage)} · ${a.attempts} attempts · ${a.hints_used} hints · ${when(a.updated_at)}</div></a>`).join('')}</div>`;
  }

  async function practice() {
    const topics = await API.get('/api/topics');
    view().innerHTML = `<div class="page"><p class="eyebrow">Explore problems</p><h1 class="page-title">C Programming</h1>
      <p class="muted">The only subject in this MVP – built for complete beginners. Choose a topic.</p>
      <div class="grid auto section">${topics.map((t, i) => `
        <div class="card hover" ${t.problem_count ? `onclick="location.hash='#/topic/${t.id}'"` : ''}>
          <div class="topic-ic">${i + 1}</div><h3>${esc(t.name)}</h3><p class="muted">${esc(t.description)}</p>
          <div class="row between small"><span>${t.problem_count} problem${t.problem_count === 1 ? '' : 's'}</span><span class="muted">${t.completed_count}/${t.problem_count} done</span></div>
          <div class="bar" style="margin:8px 0 14px"><i style="width:${pct(t.completed_count, t.problem_count)}%"></i></div>
          ${t.problem_count ? `<a class="btn btn-primary btn-sm" href="#/topic/${t.id}">Explore</a>` : '<span class="badge">Problems coming soon</span>'}
        </div>`).join('')}</div></div>`;
  }

  async function topic(id) {
    const d = await API.get(`/api/topics/${id}/problems`);
    const lbl = { completed: ['b-ok', 'Completed'], in_progress: ['b-warn', 'In progress'], not_started: ['', 'Not started'] };
    view().innerHTML = `<div class="page"><a href="#/practice" class="muted small">← All topics</a><h1 class="page-title" style="margin-top:8px">${esc(d.topic.name)}</h1><p class="muted">${esc(d.topic.description)}</p>
      <div class="grid auto section">${d.problems.map((p) => `<div class="card hover" onclick="location.hash='#/problem/${p.id}'">
        <div class="row between"><span class="badge b-easy">${esc(p.difficulty)}</span><span class="badge ${lbl[p.status][0]}">${lbl[p.status][1]}</span></div>
        <h3 style="margin-top:12px">${esc(p.title)}</h3><p class="muted">${esc(p.short_description)}</p><p class="small muted">${esc(p.topic)}</p>
        <a class="btn btn-primary btn-sm" href="#/problem/${p.id}">Start Learning</a></div>`).join('')}</div></div>`;
  }

  async function problem(id) {
    const p = await API.get(`/api/problems/${id}`);
    view().innerHTML = `<div class="page" style="max-width:900px"><a href="#/topic/${p.topic_id}" class="muted small">← ${esc(p.topic)}</a>
      <div class="card" style="margin-top:10px">
        <div class="row"><span class="badge b-easy">${esc(p.difficulty)}</span><span class="badge b-info">${esc(p.topic)}</span></div>
        <h1 class="page-title" style="margin-top:12px">${esc(p.title)}</h1>
        <div class="section" style="margin-top:14px"><div class="lbl">Problem statement</div><p style="white-space:pre-wrap">${esc(p.description)}</p></div>
        <div class="io"><div><h4>Sample input</h4><pre class="code">${esc(p.sample_input)}</pre></div><div><h4>Sample output</h4><pre class="code">${esc(p.sample_output)}</pre></div></div>
        <div class="lbl" style="margin-top:12px">Constraints</div><p>${esc(p.constraints)}</p>
        <div class="lbl">Learning objectives</div><ul class="meta-list">${p.learning_objectives.map((o) => `<li>${esc(o)}</li>`).join('')}</ul>
        <div class="row" style="margin-top:24px"><button class="btn btn-primary" id="start-btn" data-busy="Opening…">Start Learning →</button><span class="muted small">You'll learn the concept first – the editor opens after that.</span></div>
      </div></div>`;
    $('#start-btn').onclick = (e) => busy(e.currentTarget, async () => {
      const s = await API.post('/api/learning-sessions', { problem_id: id });
      location.hash = `#/learn/${s.id}`;
    });
  }

  async function progress() {
    const [o, hist] = await Promise.all([API.get(`/api/progress/${API.state.token}`), API.get(`/api/progress/${API.state.token}/history`)]);
    view().innerHTML = `<div class="page"><p class="eyebrow">My progress</p><h1 class="page-title">How you're doing</h1>
      <div class="grid g4 section">
        <div class="card stat"><div class="n">${o.problems_attempted}</div><div class="l">Problems attempted</div></div>
        <div class="card stat"><div class="n">${o.problems_completed}</div><div class="l">Problems completed</div></div>
        <div class="card stat"><div class="n">${o.total_hints_used}</div><div class="l">Total hints used</div></div>
        <div class="card stat"><div class="n">${o.learning_sessions}</div><div class="l">Learning sessions</div></div>
      </div>
      <div class="grid g2 section">
        <div class="card"><h3>Test performance</h3>${o.tests_taken ? `<div class="big-score">${o.average_test_score}%</div><p class="muted">average across ${o.tests_taken} follow-up tests</p>` : '<p class="muted">No tests taken yet.</p>'}
          ${hist.filter((h) => h.test_score != null).slice(0, 5).map((h) => `<div class="row between small" style="margin-top:8px"><span>${esc(h.problem_title)}</span><b>${h.test_score}%</b></div>`).join('')}</div>
        <div class="card"><h3>Topic-wise progress</h3>${o.topics.map((t) => `<div style="margin:12px 0"><div class="row between small"><span>${esc(t.name)}</span><span class="muted">${t.completed}/${t.total} completed</span></div><div class="bar"><i style="width:${pct(t.completed, t.total)}%"></i></div></div>`).join('')}</div>
      </div>
      <div class="card section"><h3>Recent activity</h3>${activityHtml(o.recent_activity)}</div></div>`;
  }

  async function historyPage() {
    const rows = await API.get(`/api/progress/${API.state.token}/history`);
    view().innerHTML = `<div class="page"><p class="eyebrow">Learning history</p><h1 class="page-title">Your sessions</h1>
      ${rows.length ? `<div class="card section tbl-wrap"><table class="t"><thead><tr><th>Problem</th><th>Date</th><th>Attempts</th><th>Hints</th><th>Final assessment</th><th>Test</th><th>Understanding</th><th></th></tr></thead><tbody>
      ${rows.map((r) => `<tr><td><b>${esc(r.problem_title)}</b><div class="muted small">${esc(r.topic)}</div></td><td>${when(r.date)}</td><td>${r.attempts}</td><td>${r.hints_used}</td><td>${statusBadge(r.final_status)}</td><td>${r.test_score != null ? r.test_score + '%' : '–'}</td><td>${underBadge(r.understanding_status)}</td>
      <td><a class="btn btn-ghost btn-sm" href="#/${r.stage === 'completed' ? 'history' : 'learn'}/${r.session_id}">${r.stage === 'completed' ? 'Review' : 'Resume'}</a></td></tr>`).join('')}</tbody></table></div>`
        : `<div class="card center section"><h3>No sessions yet</h3><p class="muted">Your learning sessions will be listed here.</p><a class="btn btn-primary" href="#/practice">Explore Problems</a></div>`}</div>`;
  }

  async function historyDetail(id) {
    const s = await API.get(`/api/learning-sessions/${id}`);
    view().innerHTML = `<div class="page" style="max-width:960px"><a class="muted small" href="#/history">← History</a>
      <h1 class="page-title" style="margin-top:8px">${esc(s.problem.title)}</h1>
      <div class="row">${statusBadge(s.final_status)}${underBadge(s.understanding_status)}<span class="badge">${esc(stageLabel[s.stage])}</span><span class="muted small">${when(s.started_at)}</span></div>
      <div class="card section"><h3>Attempts (${s.attempts.length})</h3>${Learn.attemptsHtml(s.attempts) || '<p class="muted">No attempts.</p>'}</div>
      <div class="card section"><h3>Hints (${s.hints.length})</h3>${s.hints.map((h) => `<div class="tl-item" style="margin-bottom:8px"><span class="badge b-info">Hint ${h.hint_number} of 3</span> <b>${esc(h.content.hint_title || '')}</b><p>${esc(h.content.hint)}</p><p class="muted">${esc(h.content.guiding_question || '')}</p></div>`).join('') || '<p class="muted">No hints used.</p>'}</div>
      ${s.solution ? `<div class="card section"><h3>Solution explanation (you revealed this)</h3>${Learn.solutionHtml(s.solution)}</div>` : ''}
      <div class="card section"><h3>Follow-up test ${s.test_score != null ? `– ${s.test_score}%` : ''}</h3>${Learn.checksHtml(s.checks) || '<p class="muted">Test not taken.</p>'}</div>
      <div class="row section">${s.stage !== 'completed' ? `<a class="btn btn-primary" href="#/learn/${s.id}">Resume session</a>` : ''}<button class="btn btn-ghost" id="again" data-busy="Starting…">Try this problem again</button></div></div>`;
    $('#again').onclick = (e) => busy(e.currentTarget, async () => { const n = await API.post('/api/learning-sessions', { problem_id: s.problem.id, new: true }); location.hash = `#/learn/${n.id}`; });
  }

  async function tutorPage() {
    const rows = await API.get(`/api/progress/${API.state.token}/history`);
    const open = rows.find((r) => r.stage !== 'completed');
    if (open) { location.hash = `#/learn/${open.session_id}`; return; }
    view().innerHTML = `<div class="page center" style="max-width:640px"><div class="card"><div style="width:70px;margin:0 auto">${LOGO('logo" style="width:70px;height:70px')}</div><h1 class="page-title">ClueCraft AI Tutor</h1>
      <p class="muted">The tutor lives inside the coding workspace so it can see your problem, your code and your previous hints. Start a problem to chat with it.</p>
      <a class="btn btn-primary" href="#/practice">Choose a problem →</a></div></div>`;
  }

  function about() {
    view().innerHTML = `<div class="page" style="max-width:900px"><p class="eyebrow">About ClueCraft</p><h1 class="page-title">Building understanding one clue at a time</h1>
      <div class="card"><p>ClueCraft is an AI programming learning assistant that behaves like a personal teacher. Instead of handing out answers it teaches the concept first, gives progressive hints based on your own code, reviews each attempt, explains the full solution only when you ask, and then tests whether you truly understood.</p>
      <p class="muted">Built for <b>Homingo Hack Days 2026</b> · LLM Track – C3: A Tutor for Every Learner.</p></div>
      <div class="grid g2 section">
        <div class="card"><h3>What is real</h3><ul class="meta-list"><li>All lessons, hints, reviews and questions are generated live by Google Gemini through the FastAPI server.</li><li>Hint levels and solution access are controlled by the server, not the browser.</li><li>Progress, attempts, hints and test answers are saved in MySQL.</li></ul></div>
        <div class="card"><h3>Honest limits</h3><ul class="meta-list"><li>AI review reads your code – it does not compile or run it.</li><li>${API.state.config.execution_enabled ? 'Run Code uses the configured Judge0 service.' : 'Run Code is disabled because no secure execution service is configured.'}</li><li>No accounts: progress is tied to this browser's anonymous session.</li></ul></div>
      </div></div>`;
  }

  /* ------------------------------------------------------------- start */
  async function start() {
    view().innerHTML = `<div class="page">${loader('Starting ClueCraft…')}</div>`;
    try {
      await API.init();
    } catch (e) {
      renderNav('');
      view().innerHTML = `<div class="page"><div class="notice err"><b>ClueCraft server is not reachable.</b><br>${esc(e.message)}</div><p><button class="btn btn-primary" onclick="location.reload()">Retry</button></p></div>`;
      return;
    }
    if (API.state.lostProgress) {
      $('#banner').innerHTML = `<div class="notice">We could not find your earlier anonymous progress (browser storage was cleared, another device was used, or the database was reset), so a new empty session was created. <a href="#" id="bn-x">Dismiss</a></div>`;
      $('#bn-x').onclick = (e) => { e.preventDefault(); $('#banner').innerHTML = ''; };
    }
    window.addEventListener('hashchange', route);
    route();
  }

  return { $, $$, esc, md, toast, fail, modal, busy, loader, LOGO, when, statusBadge, underBadge, stageLabel, start, view, pct };
})();
