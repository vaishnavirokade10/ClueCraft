/* ClueCraft API client. Talks only to the FastAPI backend – the Gemini key never reaches the browser. */
const API = (() => {
  const KEY = 'cluecraft_session_token';
  const mem = {};
  const store = {
    get(k) { try { return localStorage.getItem(k); } catch (e) { return mem[k] || null; } },
    set(k, v) { try { localStorage.setItem(k, v); } catch (e) { mem[k] = v; } },
    del(k) { try { localStorage.removeItem(k); } catch (e) { delete mem[k]; } },
  };

  class ApiError extends Error {
    constructor(status, message, code) { super(message); this.status = status; this.code = code; }
  }

  const state = { token: null, lostProgress: false, config: { execution_enabled: false, gemini_configured: true, max_hints: 3 }, offline: false };

  async function raw(method, path, body, token) {
    const headers = { 'Content-Type': 'application/json' };
    if (token) headers['X-Session-Token'] = token;
    let res;
    try {
      res = await fetch(path, { method, headers, body: body !== undefined ? JSON.stringify(body) : undefined });
    } catch (e) {
      throw new ApiError(0, 'Cannot reach the ClueCraft server. Is it running (uvicorn) and is MySQL started in XAMPP?', 'network');
    }
    let data = null;
    try { data = await res.json(); } catch (e) { /* empty body */ }
    if (!res.ok) {
      const msg = (data && (data.detail && (typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail)))) || `Request failed (${res.status})`;
      throw new ApiError(res.status, msg, data && data.error_code);
    }
    return data;
  }

  async function createSession() {
    const d = await raw('POST', '/api/sessions/anonymous');
    state.token = d.session_token;
    store.set(KEY, d.session_token);
    return d;
  }

  async function init() {
    const saved = store.get(KEY);
    if (saved) {
      try {
        await raw('GET', `/api/sessions/anonymous/${encodeURIComponent(saved)}`);
        state.token = saved;
      } catch (e) {
        if (e.status === 404) { state.lostProgress = true; await createSession(); } else throw e;
      }
    } else {
      await createSession();
    }
    try { state.config = Object.assign(state.config, await raw('GET', '/api/config')); } catch (e) { /* non-fatal */ }
  }

  async function call(method, path, body) {
    try {
      return await raw(method, path, body, state.token);
    } catch (e) {
      if (e.status === 401) { // session unknown to the server (e.g. database was reset)
        state.lostProgress = true;
        await createSession();
        window.dispatchEvent(new CustomEvent('cluecraft:session-reset'));
        return raw(method, path, body, state.token);
      }
      throw e;
    }
  }

  function reset() { store.del(KEY); state.token = null; }

  return { init, call, state, store, reset, ApiError,
    get: (p) => call('GET', p), post: (p, b) => call('POST', p, b === undefined ? {} : b) };
})();
