/* ClueCraft – guided learning flow: concept -> 3-panel workspace -> test -> understanding -> summary.
   The server owns the workflow (stages, hint level, solution access). This file only renders it. */
const Learn = (() => {
  const { $, $$, esc, md, toast, fail, modal, busy, loader, LOGO, statusBadge, underBadge } = App;
  const MONACO = 'https://cdn.jsdelivr.net/npm/monaco-editor@0.52.2/min/vs';
  let S = null, editor = null, monacoPromise = null, completionDone = false;
  let lOpen = true, rOpen = true, onResize = null, draftKey = '';

  /* ------------------------------------------------------------ lifecycle */
  function leave() {
    if (editor) { saveDraft(); try { editor.dispose(); } catch (e) { /* ignore */ } editor = null; }
    if (onResize) { window.removeEventListener('resize', onResize); onResize = null; }
    S = null;
  }
  const saveDraft = () => { if (editor && draftKey) { try { localStorage.setItem(draftKey, editor.getValue()); } catch (e) { /* storage unavailable */ } } };
  const api = (p, b) => API.post(`/api/learning-sessions/${S.id}${p}`, b);

  async function open(id) {
    S = await API.get(`/api/learning-sessions/${id}`);
    draftKey = `cluecraft_draft_${S.id}`;
    ({ concept: showConcept, coding: showWorkspace, test: showTest, understanding: showUnderstanding, completed: showSummary }[S.stage] || showConcept)();
  }

  const pageWrap = (inner, max = 900) => { document.body.classList.remove('ws-mode'); App.view().innerHTML = `<div class="page" style="max-width:${max}px">${inner}</div>`; };
  const errorBox = (msg, retry) => `<div class="notice err"><b>The AI tutor could not finish this step.</b><br>${esc(msg)}</div><p><button class="btn btn-primary" id="retry-btn">Try again</button> <a class="btn btn-ghost" href="#/dashboard">Dashboard</a></p>`;

  /* ------------------------------------------------------------ shared renderers */
  const syntaxHtml = (c) => `${(c.syntax || []).length ? `<div class="sec"><h4>Important syntax</h4><div class="syn">${c.syntax.map((s) => `<div class="item"><b>${esc(s.name)}</b><div>${md(s.explanation)}</div>${s.snippet ? `<pre class="code"><code>${esc(s.snippet)}</code></pre>` : ''}</div>`).join('')}</div></div>` : ''}
    ${(c.important_statements || []).length ? `<div class="sec"><h4>Operators &amp; statements</h4><div class="syn">${c.important_statements.map((s) => `<div class="item"><b>${esc(s.name)}</b><div>${md(s.explanation)}</div></div>`).join('')}</div></div>` : ''}`;
  const examplesHtml = (c) => (c.examples || []).map((e, i) => `<div class="sec"><h4>Example ${i + 1}: ${esc(e.title || '')}</h4><pre class="code"><code>${esc(e.code)}</code></pre>${e.output ? `<div class="lbl">Output</div><pre class="code"><code>${esc(e.output)}</code></pre>` : ''}${(e.walkthrough || []).length ? `<ol>${e.walkthrough.map((w) => `<li>${md(String(w)).replace(/^<p>|<\/p>$/g, '')}</li>`).join('')}</ol>` : ''}</div>`).join('');
  const takeawaysHtml = (c) => (c.key_takeaways || []).length ? `<ul class="takeaways">${c.key_takeaways.map((k) => `<li>${md(String(k)).replace(/^<p>|<\/p>$/g, '')}</li>`).join('')}</ul>` : '';
  const introHtml = (c) => `<div class="sec"><h4>Introduction</h4>${md(c.introduction)}</div><div class="sec"><h4>What is it?</h4>${md(c.definition)}</div><div class="sec"><h4>Why do we need it?</h4>${md(c.why_needed)}</div>`;

  function fbHtml(fb) {
    if (!fb) return '<p class="muted">No feedback saved.</p>';
    const list = (t, arr) => (arr && arr.length ? `<h5>${t}</h5><ul>${arr.map((x) => `<li>${md(String(x)).replace(/^<p>|<\/p>$/g, '')}</li>`).join('')}</ul>` : '');
    const mistakes = (fb.mistakes || []).map((m) => `<li><span class="badge b-err">${esc((m.type || 'issue').replace('_', ' '))}</span> ${esc(m.description || '')}${m.where ? ` <span class="muted small">(${esc(m.where)})</span>` : ''}</li>`).join('');
    return `<div class="row" style="margin-bottom:6px">${statusBadge(fb.status)}</div><p>${esc(fb.summary)}</p>
      ${list('Done well', fb.correct_parts)}${mistakes ? `<h5>Mistakes to fix</h5><ul>${mistakes}</ul>` : ''}${list('How to improve', fb.improvement_suggestions)}
      ${fb.next_step ? `<h5>Next step</h5><p>${esc(fb.next_step)}</p>` : ''}
      <p class="small muted">${fb.retry_recommended ? 'Another attempt is recommended. ' : ''}<i>${esc(fb.analysis_type || 'AI code review – the code was not compiled or executed.')}</i></p>`;
  }
  function attemptsHtml(list, withLoad = false) {
    return (list || []).slice().reverse().map((a) => `<details class="tl-item" style="margin-bottom:8px"><summary style="cursor:pointer"><b>Attempt ${a.attempt_number}</b> ${a.is_final ? '<span class="badge b-info">Final</span>' : ''} ${statusBadge(a.status)} <span class="muted small">${App.when(a.created_at)}</span></summary><pre class="code"><code>${esc(a.code)}</code></pre>${fbHtml(a.feedback)}${withLoad ? `<p><button class="btn btn-ghost btn-sm" data-load="${a.id}">Load into editor</button></p>` : ''}</details>`).join('');
  }
  function solutionHtml(s) {
    return `<h3>Complete C program</h3><pre class="code"><code>${esc(s.complete_code)}</code></pre>
      <h3>Line-by-line explanation</h3><div class="tbl-wrap"><table class="t"><tbody>${(s.line_by_line || []).map((l) => `<tr><td><code>${esc(l.code)}</code></td><td>${esc(l.explanation)}</td></tr>`).join('')}</tbody></table></div>
      <h3 style="margin-top:14px">Logic</h3>${md(s.logic_explanation)}
      <div class="io"><div><h4>Sample input</h4><pre class="code">${esc(s.sample_input)}</pre></div><div><h4>Sample output</h4><pre class="code">${esc(s.sample_output)}</pre></div></div>
      <h3 style="margin-top:14px">Execution walkthrough</h3><ol>${(s.execution_walkthrough || []).map((w) => `<li>${esc(w)}</li>`).join('')}</ol>
      ${s.complexity ? `<h3>Complexity</h3><p><b>Time:</b> ${esc(s.complexity.time)}<br><b>Space:</b> ${esc(s.complexity.space)}</p>` : ''}
      ${(s.common_mistakes || []).length ? `<h3>Common mistakes</h3><ul>${s.common_mistakes.map((m) => `<li>${esc(m)}</li>`).join('')}</ul>` : ''}
      <p class="notice small">${esc(s.execution_note || 'Explained by reading the code; it was not compiled or run by ClueCraft.')}</p>`;
  }
  function checksHtml(checks) {
    return (checks || []).map((c) => `<div class="tl-item" style="margin-bottom:8px"><b>Q${c.question_number}.</b> ${md(c.question)}${c.answered ? `<p>Your answer: <code>${esc(c.student_answer)}</code> ${statusBadge(c.status)}</p><p class="muted small">Correct answer: ${esc(c.correct_answer)}${c.feedback ? ' – ' + esc(c.feedback.explanation) : ''}</p>` : '<p class="muted">Not answered.</p>'}</div>`).join('');
  }

  /* ------------------------------------------------------------ stage: concept */
  async function showConcept() {
    const p = S.problem;
    const head = `<a class="muted small" href="#/problem/${p.id}">← ${esc(p.title)}</a><p class="eyebrow" style="margin-top:8px">Step 1 · Understand the concept</p><h1 class="page-title">${esc(p.title)}</h1>`;
    pageWrap(head + loader('Your AI tutor is preparing a lesson for this problem…'));
    try {
      if (!S.concept) S.concept = (await api('/concept')).concept;
    } catch (e) { pageWrap(head + errorBox(e.message)); $('#retry-btn').onclick = showConcept; return; }
    renderConcept(head);
  }
  function renderConcept(head) {
    const c = S.concept;
    pageWrap(`${head}<div class="card">${introHtml(c)}${syntaxHtml(c)}${examplesHtml(c)}<div class="sec"><h4>Key takeaways</h4>${takeawaysHtml(c)}</div></div>
      <div class="card ready section"><h2>${esc(c.ready_question || 'Are you ready to try this problem?')}</h2><div class="row" style="justify-content:center">
        <button class="btn btn-primary" id="ready" data-busy="Opening workspace…">Yes, Start Coding</button>
        <button class="btn btn-ghost" id="again" data-busy="Asking for a simpler version…">Explain Again</button></div></div>`);
    $('#ready').onclick = (e) => busy(e.currentTarget, async () => { S = await api('/ready'); showWorkspace(); });
    $('#again').onclick = (e) => busy(e.currentTarget, async () => { S.concept = (await api('/concept/reexplain')).concept; renderConcept(head); window.scrollTo(0, 0); toast('Here is a simpler explanation.', 'ok'); });
  }

  /* ------------------------------------------------------------ Monaco */
  function loadMonaco() {
    if (window.monaco) return Promise.resolve();
    if (monacoPromise) return monacoPromise;
    window.MonacoEnvironment = { getWorkerUrl: () => `data:text/javascript;charset=utf-8,${encodeURIComponent(`self.MonacoEnvironment={baseUrl:'${MONACO}/'};importScripts('${MONACO}/base/worker/workerMain.js');`)}` };
    monacoPromise = new Promise((resolve, reject) => {
      const s = document.createElement('script');
      s.src = `${MONACO}/loader.js`;
      s.onload = () => { window.require.config({ paths: { vs: MONACO } }); window.require(['vs/editor/editor.main'], resolve, reject); };
      s.onerror = () => reject(new Error('Monaco Editor could not be downloaded from the CDN. Check your internet connection.'));
      document.head.appendChild(s);
    });
    monacoPromise.catch(() => { monacoPromise = null; });
    return monacoPromise;
  }

  function setupMonaco() {
    monaco.editor.defineTheme('cluecraft', {
      base: 'vs-dark', inherit: true,
      rules: [{ token: 'comment', foreground: '5C7396', fontStyle: 'italic' }, { token: 'keyword', foreground: '4DA3FF' }, { token: 'string', foreground: '00D4FF' }, { token: 'number', foreground: '7FC4FF' }, { token: 'type', foreground: '5CC8FF' }],
      colors: { 'editor.background': '#080E1A', 'editor.foreground': '#E6EEFF', 'editorLineNumber.foreground': '#41587F', 'editorLineNumber.activeForeground': '#00D4FF', 'editor.lineHighlightBackground': '#0E1B33', 'editorCursor.foreground': '#00D4FF', 'editor.selectionBackground': '#087BFF55', 'editorIndentGuide.background1': '#13233F' },
    });
    if (completionDone) return;
    completionDone = true;
    const kw = ['int', 'float', 'double', 'char', 'long', 'void', 'if', 'else', 'for', 'while', 'do', 'switch', 'case', 'break', 'continue', 'return', 'sizeof', 'const', 'unsigned', 'struct'];
    const fn = ['printf', 'scanf', 'strlen', 'strcpy', 'strcmp', 'getchar', 'puts', 'gets_s'];
    const snippets = [
      ['for loop', 'for (int ${1:i} = 0; ${1:i} < ${2:n}; ${1:i}++) {\n\t$0\n}'], ['while loop', 'while (${1:condition}) {\n\t$0\n}'],
      ['if', 'if (${1:condition}) {\n\t$0\n}'], ['if else', 'if (${1:condition}) {\n\t$2\n} else {\n\t$0\n}'],
      ['printf', 'printf("${1:%d}\\n", ${2:value});'], ['scanf', 'scanf("${1:%d}", &${2:variable});'], ['main', 'int main() {\n\t$0\n\treturn 0;\n}'], ['include stdio', '#include <stdio.h>'],
    ];
    monaco.languages.registerCompletionItemProvider('c', {
      provideCompletionItems: (model, pos) => {
        const w = model.getWordUntilPosition(pos); const range = { startLineNumber: pos.lineNumber, endLineNumber: pos.lineNumber, startColumn: w.startColumn, endColumn: w.endColumn };
        return { suggestions: [
          ...kw.map((k) => ({ label: k, kind: monaco.languages.CompletionItemKind.Keyword, insertText: k, range })),
          ...fn.map((k) => ({ label: k, kind: monaco.languages.CompletionItemKind.Function, insertText: k, range })),
          ...snippets.map(([l, t]) => ({ label: l, kind: monaco.languages.CompletionItemKind.Snippet, insertText: t, insertTextRules: monaco.languages.CompletionItemInsertTextRule.InsertAsSnippet, range, detail: 'ClueCraft snippet' })),
        ] };
      },
    });
  }

  /* ------------------------------------------------------------ stage: workspace */
  function timeline() {
    const items = [];
    (S.chat || []).forEach((m) => items.push({ t: m.created_at, k: m.role === 'student' ? 'me' : 'tutor', m }));
    S.hints.forEach((h) => items.push({ t: h.created_at, k: 'hint', h }));
    S.attempts.forEach((a) => items.push({ t: a.created_at, k: 'attempt', a }));
    return items.sort((x, y) => (x.t < y.t ? -1 : x.t > y.t ? 1 : 0));
  }
  const av = () => `<span class="tutor-av">${LOGO('')}</span>`;
  const bubbleTutor = (html, cls = '') => `<div class="msg">${av()}<div class="bubble ${cls}">${html}</div></div>`;
  const bubbleMe = (txt) => `<div class="msg me"><div class="bubble">${esc(txt)}</div></div>`;
  const hintCard = (h) => bubbleTutor(`<div class="stage"><span class="badge b-info">💡 Hint ${h.hint_number} of 3</span><b>${esc(h.content.hint_title || '')}</b></div>${md(h.content.hint)}${h.content.guiding_question ? `<div class="q">❓ ${esc(h.content.guiding_question)}</div>` : ''}${h.content.encouragement ? `<p class="muted small" style="margin-top:6px">${esc(h.content.encouragement)}</p>` : ''}`, 'hint-card');
  const attemptCard = (a) => bubbleTutor(`<div class="row between" style="margin-bottom:4px"><b>${a.is_final ? 'Final submission' : 'Attempt'} #${a.attempt_number}</b></div>${fbHtml(a.feedback)}`, 'fb-card');

  function showWorkspace() {
    const p = S.problem, c = S.concept || {};
    document.body.classList.add('ws-mode');
    const execOn = API.state.config.execution_enabled;
    const last = S.attempts[S.attempts.length - 1];
    App.view().innerHTML = `
    <div class="ws-page">
      <div class="ws-top"><a class="brand" href="#/dashboard">${LOGO()}<span>Clue<b>Craft</b></span></a><span class="muted small">/ C Programming / ${esc(p.topic)} /</span><h2>${esc(p.title)}</h2><span class="badge b-easy">${esc(p.difficulty)}</span><span class="ed-spacer" style="flex:1"></span><a class="btn btn-ghost btn-sm" href="#/dashboard">Exit workspace</a></div>
      <div class="tabs" id="tabs"><button data-tab="problem">Problem</button><button data-tab="editor" class="on">Editor</button><button data-tab="tutor">AI Tutor</button></div>
      <div class="ws" id="ws" data-tab="editor">
        <section class="panel" id="p-left" aria-label="Problem and concept">
          <div class="p-head"><button class="icon-btn collapse-btn" data-side="l" title="Collapse / expand problem panel">⇄</button><h3>📘 Problem &amp; Learning</h3><span class="vlabel">Problem</span></div>
          <div class="p-body left-body">
            <div class="row"><span class="badge b-easy">${esc(p.difficulty)}</span><span class="badge b-info">${esc(p.topic)}</span></div>
            <h2 style="margin-top:10px">${esc(p.title)}</h2><p style="white-space:pre-wrap">${esc(p.description)}</p>
            <div class="sec"><div class="lbl">Sample input</div><pre class="code">${esc(p.sample_input)}</pre><div class="lbl">Sample output</div><pre class="code">${esc(p.sample_output)}</pre></div>
            <div class="sec"><div class="lbl">Constraints</div><p>${esc(p.constraints)}</p></div>
            <div class="sec"><div class="lbl">Learning objectives</div><ul class="meta-list">${p.learning_objectives.map((o) => `<li>${esc(o)}</li>`).join('')}</ul></div>
            <details><summary>Learn Concept</summary><div>${introHtml(c)}</div></details>
            <details><summary>Important Syntax</summary><div>${syntaxHtml(c)}</div></details>
            <details><summary>Examples</summary><div>${examplesHtml(c)}</div></details>
            <details><summary>Key Takeaways</summary><div>${takeawaysHtml(c)}</div></details>
            <p><button class="btn btn-ghost btn-sm" id="reread">Explain the concept again (simpler)</button></p>
          </div>
        </section>
        <section class="panel" id="p-center" aria-label="Code editor">
          <div class="ed-bar"><span class="ws-name">ClueCraft workspace</span><span class="file-tab">main.c</span><span class="badge">C</span><span class="ed-spacer"></span>
            <button class="icon-btn" id="fs-dn" title="Smaller font">A−</button><button class="icon-btn" id="fs-up" title="Larger font">A+</button>
            <button class="btn btn-ghost btn-sm" id="copy">Copy Code </button><button class="btn btn-ghost btn-sm" id="reset">Reset Code</button></div>
          <div class="ed-wrap"><div id="editor"></div>
            <div class="console open" id="console"><div class="console-head" id="console-toggle">▾ Console / Output <span class="badge" style="margin-left:6px">${execOn ? 'Execution: Judge0' : 'Execution unavailable'}</span></div>
              <div class="console-body" id="console-body">${execOn ? `<div class="lbl">Program input (stdin)</div><textarea id="stdin" placeholder="Type the input your program reads, e.g. 7"></textarea><div id="run-out" class="muted">Press Run Code to compile and run in the isolated Judge0 sandbox.</div>` : `<span id="run-out">Run Code is disabled: no secure execution service (Judge0) is configured on this server, and ClueCraft never runs student code on its own server.\nYou can still use Get AI Hint and Submit Attempt – the AI tutor reads and reviews your code. That is a code review, not compilation or a test run.</span>`}</div></div></div>
          <div class="actions">
            <button class="btn btn-warn btn-sm" id="hint-btn" data-busy="Thinking…">💡 Get AI Hint (${S.hints_used}/3)</button>
            <button class="btn btn-ghost btn-sm" id="run-btn" ${execOn ? '' : 'disabled title="Code execution is not configured"'}>▶ Run Code</button>
            <button class="btn btn-ghost btn-sm" id="attempt-btn" data-busy="Reviewing…">Submit Attempt</button>
            <button class="btn btn-primary btn-sm" id="final-btn" data-busy="Evaluating…">Submit Final Code</button>
            <button class="btn btn-ghost btn-sm" id="sol-btn" data-busy="Loading…">Show Complete Solution</button>
            <button class="btn btn-ok btn-sm" id="test-btn" data-busy="Preparing test…" ${S.can_take_test ? '' : 'style="display:none"'}>Take Follow-up Test →</button>
            <button class="btn btn-ghost btn-sm" id="hist-btn"><span id="att-n">Attempts (${S.attempts.length})</span></button>
            <span class="status-chip" id="status-chip">${last ? 'Assessment (AI review): ' + statusBadge(last.status) : '<span class="muted">Not assessed yet</span>'}</span></div>
        </section>
        <section class="panel" id="p-right" aria-label="AI tutor">
          <div class="p-head"><span class="tutor-av">${LOGO('')}</span><h3>ClueCraft AI Tutor</h3><span class="ready-ind" id="ready-ind">Ready</span><button class="icon-btn collapse-btn" data-side="r" title="Collapse / expand tutor">⇄</button><span class="vlabel">AI Tutor</span></div>
          <div class="p-body"><div class="chat" id="chat"></div></div>
          <div class="p-foot"><div class="chips"><span class="chip" data-q="Can you explain what this problem is asking in simpler words?">Explain the problem</span><span class="chip" data-q="I'm stuck. Can you look at my code and tell me what to think about next?">I'm stuck</span><span class="chip" data-q="Can you check my current code and tell me if I'm on the right track?">Check my code</span></div>
            <div class="chat-in"><textarea id="chat-text" placeholder="Ask your tutor…" maxlength="1500"></textarea><button class="btn btn-primary btn-sm" id="chat-send">Send</button></div></div>
        </section>
      </div>
    </div>`;
    // chat: welcome + saved history
    const chat = $('#chat');
    chat.innerHTML = bubbleTutor(md("Welcome to ClueCraft! I'm here to help you understand the problem. Feel free to ask questions whenever you get stuck."))
      + timeline().map((i) => (i.k === 'me' ? bubbleMe(i.m.content) : i.k === 'tutor' ? bubbleTutor(md(i.m.content)) : i.k === 'hint' ? hintCard(i.h) : attemptCard(i.a))).join('');
    scrollChat();
    wireWorkspace();
    updateHintBtn();
    loadMonaco().then(initEditor).catch((e) => { $('#editor').outerHTML = `<div class="ed-fail"><b>The code editor could not load.</b><br>${esc(e.message)}<br><br><button class="btn btn-primary btn-sm" onclick="location.reload()">Reload</button></div>`; });
  }

  function initEditor() {
    if (!$('#editor') || !S) return;
    setupMonaco();
    const last = S.attempts[S.attempts.length - 1];
    let draft = null; try { draft = localStorage.getItem(draftKey); } catch (e) { /* none */ }
    const fs = +(localStorage.getItem('cluecraft_fs') || 14);
    editor = monaco.editor.create($('#editor'), {
      value: draft != null ? draft : (last ? last.code : S.problem.starter_code), language: 'c', theme: 'cluecraft',
      automaticLayout: true, fontSize: fs, fontFamily: 'JetBrains Mono, Cascadia Code, Consolas, monospace', minimap: { enabled: false },
      lineNumbers: 'on', autoIndent: 'full', formatOnType: true, matchBrackets: 'always', bracketPairColorization: { enabled: true },
      autoClosingBrackets: 'always', autoClosingQuotes: 'always', tabSize: 4, scrollBeyondLastLine: false, padding: { top: 10 },
      quickSuggestions: true, suggestOnTriggerCharacters: true, renderLineHighlight: 'line', smoothScrolling: true, wordWrap: 'off',
    });
    editor.onDidChangeModelContent(() => { clearTimeout(initEditor.t); initEditor.t = setTimeout(saveDraft, 600); });
    editor.addCommand(monaco.KeyMod.CtrlCmd | monaco.KeyCode.Enter, () => $('#attempt-btn') && $('#attempt-btn').click());
  }

  const code = () => (editor ? editor.getValue() : '');
  const scrollChat = () => { const b = $('#chat') && $('#chat').parentElement; if (b) b.scrollTop = b.scrollHeight; };
  const pushChat = (html) => { $('#chat').insertAdjacentHTML('beforeend', html); scrollChat(); };
  function thinking(on) {
    const ind = $('#ready-ind'); if (!ind) return;
    ind.classList.toggle('busy', on); ind.textContent = on ? 'Thinking…' : 'Ready';
    const old = $('#typing'); if (old) old.remove();
    if (on) pushChat(`<div class="msg" id="typing">${av()}<div class="bubble"><span class="typing"><i></i><i></i><i></i></span></div></div>`);
  }
  function updateHintBtn() {
    const b = $('#hint-btn'); if (!b) return;
    b.innerHTML = `💡 Get AI Hint (${S.hints_used}/3)`;
    b.disabled = S.hints_remaining <= 0;
    b.title = S.hints_remaining <= 0 ? 'All 3 hints used – submit your code, ask the tutor, or view the solution.' : '';
  }
  function afterAssessment(res) {
    S.attempts.push(res.attempt); S.total_attempts = res.attempt.attempt_number; S.final_status = res.final_status; S.can_take_test = res.can_take_test;
    $('#att-n').textContent = `Attempts (${S.attempts.length})`;
    $('#status-chip').innerHTML = `Assessment (AI review): ${statusBadge(res.attempt.status)}`;
    if (S.can_take_test) $('#test-btn').style.display = '';
    pushChat(attemptCard(res.attempt));
  }

  function applyLayout() {
    const ws = $('#ws'); if (!ws) return;
    const w = window.innerWidth, mobile = w <= 768, tablet = !mobile && w <= 1100;
    ws.classList.toggle('lc', !tablet && !mobile && !lOpen); ws.classList.toggle('rc', !tablet && !mobile && !rOpen);
    ws.classList.toggle('lo', tablet && lOpen); ws.classList.toggle('ro', tablet && rOpen);
    $('#p-left').classList.toggle('collapsed', !mobile && !lOpen); $('#p-right').classList.toggle('collapsed', !mobile && !rOpen);
  }

  function wireWorkspace() {
    const tablet = window.innerWidth <= 1100; lOpen = rOpen = !tablet;
    onResize = applyLayout; window.addEventListener('resize', onResize); applyLayout();
    $$('.collapse-btn').forEach((b) => b.addEventListener('click', () => { if (b.dataset.side === 'l') lOpen = !lOpen; else rOpen = !rOpen; if (tablet || window.innerWidth <= 1100) { if (b.dataset.side === 'l' && lOpen) rOpen = false; if (b.dataset.side === 'r' && rOpen) lOpen = false; } applyLayout(); }));
    $('#p-left .p-head').addEventListener('click', (e) => { if (!e.target.closest('button') && $('#p-left').classList.contains('collapsed')) { lOpen = true; applyLayout(); } });
    $('#p-right .p-head').addEventListener('click', (e) => { if (!e.target.closest('button') && $('#p-right').classList.contains('collapsed')) { rOpen = true; applyLayout(); } });
    $$('#tabs button').forEach((b) => b.addEventListener('click', () => { $$('#tabs button').forEach((x) => x.classList.toggle('on', x === b)); $('#ws').dataset.tab = b.dataset.tab; if (editor) setTimeout(() => editor.layout(), 50); }));
    $('#console-toggle').onclick = () => $('#console').classList.toggle('open');
    $('#fs-up').onclick = () => fontSize(1); $('#fs-dn').onclick = () => fontSize(-1);
    $('#copy').onclick = async () => { try { await navigator.clipboard.writeText(code()); toast('Code copied.', 'ok'); } catch (e) { editor.focus(); document.execCommand('copy'); toast('Select all and copy manually if nothing was copied.'); } };
    $('#reset').onclick = () => { const m = modal(`<h2>Reset code?</h2><p>Your editor will go back to the starter code. Previous attempts stay saved.</p><div class="modal-foot"><button class="btn btn-ghost" data-close>Cancel</button><button class="btn btn-primary" id="ok-reset">Reset</button></div>`, { small: true }); $('#ok-reset').onclick = () => { editor.setValue(S.problem.starter_code); m.close(); }; };
    $('#reread').onclick = (e) => busy(e.currentTarget, async () => { S.concept = (await api('/concept/reexplain')).concept; refreshConcept(); toast('Concept re-explained more simply – see Learn Concept.', 'ok'); });
    $('#hint-btn').onclick = getHint; $('#attempt-btn').onclick = (e) => submit(e.currentTarget, false); $('#final-btn').onclick = (e) => submit(e.currentTarget, true);
    $('#sol-btn').onclick = askSolution; $('#test-btn').onclick = (e) => busy(e.currentTarget, startTest);
    $('#hist-btn').onclick = showHistory; $('#run-btn').onclick = (e) => busy(e.currentTarget, runCode);
    $('#chat-send').onclick = () => sendChat($('#chat-text').value);
    $('#chat-text').addEventListener('keydown', (e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); sendChat($('#chat-text').value); } });
    $$('.chip').forEach((c) => c.addEventListener('click', () => sendChat(c.dataset.q)));
  }
  function refreshConcept() { const d = $$('#p-left details > div'); const c = S.concept; d[0].innerHTML = introHtml(c); d[1].innerHTML = syntaxHtml(c); d[2].innerHTML = examplesHtml(c); d[3].innerHTML = takeawaysHtml(c); d[0].parentElement.open = true; }
  function fontSize(d) { const n = Math.max(11, Math.min(24, (editor.getOption(monaco.editor.EditorOption.fontSize) || 14) + d)); editor.updateOptions({ fontSize: n }); try { localStorage.setItem('cluecraft_fs', n); } catch (e) { /* ignore */ } }

  async function getHint() {
    const btn = $('#hint-btn'); btn.disabled = true; thinking(true);
    try {
      const r = await api('/hints', { code: code() });
      S.hints.push(r.hint); S.hints_used = r.hints_used; S.hints_remaining = r.hints_remaining;
      thinking(false); pushChat(hintCard(r.hint));
      if (window.innerWidth <= 768) { $$('#tabs button')[2].click(); }
    } catch (e) { thinking(false); fail(e); } finally { updateHintBtn(); }
  }

  async function submit(btn, final) {
    if (!code().trim()) { toast('Write some code first.', 'error'); return; }
    await busy(btn, async () => {
      thinking(true);
      try { const r = await api('/attempts', { code: code(), is_final: final }); thinking(false); afterAssessment(r); if (window.innerWidth <= 768) $$('#tabs button')[2].click(); if (final && r.attempt.status === 'Correct') toast('Final submission reviewed: Correct (AI review).', 'ok'); }
      catch (e) { thinking(false); throw e; }
    });
  }

  async function sendChat(text) {
    text = (text || '').trim(); if (!text) return;
    $('#chat-text').value = ''; pushChat(bubbleMe(text)); thinking(true);
    try { const r = await api('/chat', { message: text, code: code() }); thinking(false); pushChat(bubbleTutor(md(r.reply))); S.chat = S.chat || []; }
    catch (e) { thinking(false); pushChat(bubbleTutor(`<span style="color:#F9A4A9">⚠ ${esc(e.message)}</span>`)); }
  }

  function askSolution() {
    if (S.solution_revealed) return showSolution(S.solution);
    const m = modal(`<h2>Show the complete solution?</h2><p>ClueCraft works best when you discover the answer yourself. Hints left: <b>${S.hints_remaining}</b>. You can still try another hint or attempt first.</p><p class="muted small">Viewing the solution will not mark the concept as understood – you will still take the follow-up test.</p><div class="modal-foot"><button class="btn btn-ghost" data-close>Keep trying</button><button class="btn btn-warn" id="yes-sol" data-busy="Preparing…">Show solution</button></div>`, { small: true });
    $('#yes-sol').onclick = (e) => busy(e.currentTarget, async () => { const r = await api('/solution'); m.close(); S.solution_revealed = true; S.solution = r.solution; S.can_take_test = true; $('#test-btn').style.display = ''; showSolution(r.solution); });
  }
  function showSolution(s) {
    const m = modal(`<h2>Complete solution &amp; explanation</h2>${solutionHtml(s)}<div class="modal-foot"><button class="btn btn-ghost" data-close>Back to workspace</button><button class="btn btn-ok" id="to-test" data-busy="Preparing test…">Continue to follow-up test →</button></div>`);
    $('#to-test').onclick = (e) => busy(e.currentTarget, async () => { await startTest(); m.close(); });
  }

  function showHistory() {
    const m = modal(`<h2>Your attempts</h2>${attemptsHtml(S.attempts, true) || '<p class="muted">No attempts yet. Submit an attempt to get AI feedback.</p>'}<div class="modal-foot"><button class="btn btn-ghost" data-close>Close</button></div>`);
    $$('[data-load]', m.el).forEach((b) => b.addEventListener('click', () => { const a = S.attempts.find((x) => x.id === +b.dataset.load); editor.setValue(a.code); m.close(); toast(`Attempt ${a.attempt_number} loaded into the editor.`, 'ok'); }));
  }

  async function runCode() {
    const out = $('#run-out'); $('#console').classList.add('open'); out.textContent = 'Running in Judge0…';
    const r = await API.post('/api/run', { code: code(), stdin: ($('#stdin') || {}).value || '' });
    out.textContent = [r.compile_output && `Compiler:\n${r.compile_output}`, r.stdout && `Output:\n${r.stdout}`, r.stderr && `Errors:\n${r.stderr}`, `Status: ${r.status} · executed by ${r.executed_by}${r.time ? ' · ' + r.time + 's' : ''}`].filter(Boolean).join('\n\n');
  }

  async function startTest() {
    const r = await api('/test/generate'); S.checks = r.questions; S.stage = 'test'; showTest();
  }

  /* ------------------------------------------------------------ stage: test */
  let picked = null;
  function showTest() {
    const qs = S.checks; const idx = qs.findIndex((q) => !q.answered);
    if (idx < 0) { S.stage = 'understanding'; return showUnderstanding(); }
    renderQuestion(idx);
  }
  function renderQuestion(idx, result) {
    const qs = S.checks, q = qs[idx]; picked = null;
    const answered = qs.filter((x) => x.answered).length;
    const typeLabel = { multiple_choice: 'Multiple choice', predict_output: 'Predict the output', conceptual: 'Concept question' }[q.question_type];
    pageWrap(`<p class="eyebrow">Follow-up test · ${esc(S.problem.title)}</p>
      <div class="test-card card"><div class="row between"><b>Question ${idx + 1} of ${qs.length}</b><span class="badge b-info">${typeLabel}</span></div>
        <div class="bar" style="margin:10px 0 18px"><i style="width:${App.pct(answered, qs.length)}%"></i></div>
        <div class="qs-q">${md(q.question)}</div>
        <div id="answer-area">${q.question_type === 'multiple_choice' ? q.options.map((o) => `<button class="opt" data-l="${esc(o.trim()[0].toUpperCase())}"><span>${esc(o)}</span></button>`).join('') : `<input class="text-in" id="txt" autocomplete="off" placeholder="${q.question_type === 'predict_output' ? 'Type the exact output' : 'Type your answer'}" maxlength="500">`}</div>
        <div id="fb"></div>
        <div class="row" style="margin-top:18px"><button class="btn btn-primary" id="submit-ans" data-busy="Evaluating…" disabled>Submit Answer</button></div></div>`, 760);
    const sub = $('#submit-ans');
    if (q.question_type === 'multiple_choice') $$('.opt').forEach((o) => o.addEventListener('click', () => { if (sub.dataset.done) return; $$('.opt').forEach((x) => x.classList.remove('sel')); o.classList.add('sel'); picked = o.dataset.l; sub.disabled = false; }));
    else { $('#txt').addEventListener('input', (e) => { picked = e.target.value.trim(); sub.disabled = !picked; }); $('#txt').addEventListener('keydown', (e) => { if (e.key === 'Enter' && picked) sub.click(); }); $('#txt').focus(); }
    sub.onclick = () => busy(sub, async () => {
      const r = await api('/test/answer', { question_id: q.id, answer: picked });
      qs[idx] = r.check; S.test_score = r.test_score;
      const c = r.check, cls = c.status === 'Correct' ? 'ok' : c.status === 'Incorrect' ? 'err' : 'warn';
      if (q.question_type === 'multiple_choice') $$('.opt').forEach((o) => { if (o.dataset.l === c.correct_answer) o.classList.add('right'); else if (o.dataset.l === c.student_answer) o.classList.add('wrong'); });
      else $('#txt').disabled = true;
      $('#fb').innerHTML = `<div class="fb-box ${cls}"><div class="row">${statusBadge(c.status)}</div><p style="margin-top:8px"><b>Correct answer:</b> ${esc(c.feedback.correct_answer || c.correct_answer)}</p><p>${esc(c.feedback.explanation)}</p>${c.feedback.why_correct ? `<p class="muted">${esc(c.feedback.why_correct)}</p>` : ''}${c.feedback.misunderstanding ? `<p><b>What to review:</b> ${esc(c.feedback.misunderstanding)}</p>` : ''}</div>`;
      sub.dataset.done = '1'; sub.outerHTML = `<button class="btn btn-primary" id="next-q">${r.test_complete ? 'See my result →' : 'Next question →'}</button>`;
      $('#next-q').onclick = () => { if (r.test_complete) { S.stage = 'understanding'; showUnderstanding(); } else showTest(); };
      sub.disabled = true;
    });
  }

  /* ------------------------------------------------------------ stage: understanding */
  function showUnderstanding() {
    const qs = S.checks, ok = qs.filter((c) => c.status === 'Correct').length;
    pageWrap(`<div class="card center"><p class="eyebrow">Test complete</p><div class="big-score">${S.test_score ?? 0}%</div><p class="muted">${ok} of ${qs.length} answers correct</p></div>
      <div class="card section"><h2>Do you now understand this concept and feel confident solving a similar problem independently?</h2>
        <div class="grid g3" style="margin-top:14px"><button class="btn btn-ok" data-r="yes">Yes, I understand.</button><button class="btn btn-warn" data-r="partial">I understand partially.</button><button class="btn btn-ghost" data-r="no">No, I need more explanation.</button></div>
        <p class="muted small" style="margin-top:12px">Be honest – there is no penalty. Viewing the solution does not count as understanding.</p></div>`, 820);
    $$('[data-r]').forEach((b) => b.addEventListener('click', () => busy(b, async () => {
      $$('[data-r]').forEach((x) => { if (x !== b) x.disabled = true; });
      const r = await api('/understanding', { response: b.dataset.r });
      S.stage = 'completed'; S.understanding_status = r.understanding_status; S.followup = r.followup; S.next = r.recommended_next;
      showFollowup(b.dataset.r, r);
    })));
  }
  function showFollowup(resp, r) {
    const f = r.followup;
    const next = r.recommended_next ? `<a class="btn btn-ghost" href="#/problem/${r.recommended_next.id}">Next: ${esc(r.recommended_next.title)}</a>` : '';
    pageWrap(`<div class="card center"><h1 class="page-title">${resp === 'yes' ? '🎉 Great job – concept understood!' : resp === 'partial' ? 'Almost there – a quick revision' : "Let's look at it differently"}</h1>
      <p class="muted">${resp === 'yes' ? 'Your progress has been saved and your dashboard is updated.' : 'This has been saved. Review the explanation below, then try again when you feel ready.'}</p></div>
      ${f ? `<div class="card section"><h3>${esc(f.title || 'Revision')}</h3>${(f.weak_concepts || []).length ? `<p>${f.weak_concepts.map((w) => `<span class="badge b-warn">${esc(w)}</span>`).join(' ')}</p>` : ''}${md(f.revision)}${f.analogy ? `<div class="notice"><b>Analogy:</b> ${esc(f.analogy)}</div>` : ''}${f.example ? `<h4 style="margin-top:12px">Another example</h4><pre class="code"><code>${esc(f.example.code)}</code></pre>${f.example.output ? `<pre class="code"><code>${esc(f.example.output)}</code></pre>` : ''}<p>${esc(f.example.explanation)}</p>` : ''}${f.next_step ? `<p><b>Next step:</b> ${esc(f.next_step)}</p>` : ''}</div>` : ''}
      <div class="row section"><button class="btn btn-primary" id="to-sum">View session summary →</button>${resp !== 'yes' ? '<button class="btn btn-warn" id="retry-prob" data-busy="Starting…">Try again with a new guided attempt</button>' : ''}${next}</div>`, 820);
    $('#to-sum').onclick = showSummary;
    const rp = $('#retry-prob'); if (rp) rp.onclick = (e) => busy(e.currentTarget, async () => { const n = await API.post('/api/learning-sessions', { problem_id: S.problem.id, new: true }); location.hash = `#/learn/${n.id}`; });
  }

  /* ------------------------------------------------------------ stage: summary */
  async function showSummary() {
    pageWrap(loader('Saving and summarising your session…'));
    let d;
    try { d = await API.get(`/api/learning-sessions/${S.id}/summary`); } catch (e) { pageWrap(errorBox(e.message)); $('#retry-btn').onclick = showSummary; return; }
    const s = d.stats, n = d.ai_note;
    const cell = (l, v) => `<div><div class="lbl">${l}</div><div class="v">${v}</div></div>`;
    pageWrap(`<p class="eyebrow">Session summary</p><h1 class="page-title">${esc(s.problem_title)}</h1>
      <div class="card"><div class="sum-grid">${cell('Topic learned', esc(s.topic))}${cell('Concept explanation', s.concept_explanation_completed ? 'Completed ✓' : '–')}${cell('Total attempts', s.total_attempts)}${cell('Hints used', s.total_hints_used + ' / 3')}
        ${cell('Final assessment (AI review)', statusBadge(s.final_assessment === 'No final submission' ? null : s.final_assessment))}${cell('Solution viewed', s.solution_viewed ? 'Yes' : 'No')}${cell('Follow-up test score', s.test_score != null ? s.test_score + '%' : '–')}
        ${cell('Correct / Partial / Incorrect', `${s.correct_answers} / ${s.partially_correct_answers} / ${s.incorrect_answers}`)}${cell('Understanding', underBadge(s.understanding))}${cell('Learning status', esc(s.learning_status))}</div></div>
      ${n ? `<div class="card section"><h3>Your tutor's note</h3><p>${esc(n.teacher_note)}</p>${(n.strengths || []).length ? `<h4>Strengths</h4><ul>${n.strengths.map((x) => `<li>${esc(x)}</li>`).join('')}</ul>` : ''}${(n.practice_next || []).length ? `<h4>Practise next</h4><ul>${n.practice_next.map((x) => `<li>${esc(x)}</li>`).join('')}</ul>` : ''}</div>` : '<p class="muted small section">The tutor note is unavailable right now; the statistics above are from your saved records.</p>'}
      <div class="row section">${d.recommended_next ? `<a class="btn btn-primary" href="#/problem/${d.recommended_next.id}">Recommended next: ${esc(d.recommended_next.title)} →</a>` : ''}<a class="btn btn-ghost" href="#/dashboard">Dashboard</a><a class="btn btn-ghost" href="#/history/${S.id}">Review this session</a></div>`, 900);
  }

  return { open, leave, attemptsHtml, solutionHtml, checksHtml };
})();
