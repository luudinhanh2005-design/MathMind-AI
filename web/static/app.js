/* MathMind-AI — local web UI */
'use strict';

/* ------------------------------------------------------------------ helpers */
const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];
const el = (tag, cls, html) => {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (html !== undefined) node.innerHTML = html;
  return node;
};
const escapeHtml = (text) =>
  String(text).replace(/[&<>"']/g, (c) => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
  }[c]));
const debounce = (fn, ms) => {
  let t = null;
  return (...args) => {
    clearTimeout(t);
    t = setTimeout(() => fn(...args), ms);
  };
};

const md = window.markdownit({
  html: false,
  linkify: true,
  breaks: false,
  replacements: false, // giữ nguyên backslash để KaTeX thấy \( \) \[ \]
});

/**
 * Tự bọc delimiter cho LaTeX bị model in thô.
 *
 * Model đôi khi sinh "(\angle BEC = 90^{\circ})" thay vì "$\angle BEC = ...$".
 * Quy tắc an toàn:
 * - Ưu tiên giữ nguyên $...$, $$...$$, \(...\), \[...\] (đã hợp lệ).
 * - Ngoặc (…) / […] chứa ký tự toán (\\, {, }, ^, _) và KHÔNG chứa
 *   dấu tiếng Việt -> bọc $...$ / $$...$$.
 * - Ngoặc không phải toán ("(3) và (2)", "(Power of a Point)") giữ nguyên.
 * - Ngoặc lồng có tiếng Việt: giữ lớp ngoài, xử lý đệ quy bên trong.
 */
function autoWrapMath(text) {
  const source = String(text || '');
  // Dấu tiếng Việt mang thanh: toán học thuần không có chúng.
  const hasVietnamese = /[À-ỹĐđ]/;
  const looksMathy = (inner) =>
    !hasVietnamese.test(inner) &&
    (inner.includes('\\') || inner.includes('{') || inner.includes('}') ||
     inner.includes('^') || inner.includes('_'));

  function findBalanced(str, start, open, close) {
    let depth = 1;
    for (let p = start + 1; p < str.length; p++) {
      const c = str[p];
      if (c === open) depth++;
      else if (c === close) {
        depth--;
        if (depth === 0) return p;
      }
    }
    return -1;
  }

  function process(str) {
    let out = '';
    let i = 0;
    const n = str.length;
    while (i < n) {
      const ch = str[i];

      // Delimiter $ ... $ (hoặc $$ ... $$) đã hợp lệ: giữ nguyên.
      if (ch === '$') {
        const double = str.startsWith('$$', i);
        const size = double ? 2 : 1;
        const end = str.indexOf(double ? '$$' : '$', i + size);
        if (end !== -1) {
          out += str.slice(i, end + size);
          i = end + size;
          continue;
        }
        out += ch;
        i += 1;
        continue;
      }

      // \( ... \) hoặc \[ ... \]: giữ nguyên.
      if (ch === '\\') {
        const two = str.slice(i, i + 2);
        if (two === '\\(' || two === '\\[') {
          const close = two === '\\(' ? '\\)' : '\\]';
          const end = str.indexOf(close, i + 2);
          if (end !== -1) {
            out += str.slice(i, end + 2);
            i = end + 2;
            continue;
          }
        }
      }

      // ( ... ) hoặc [ ... ]: bọc nếu là toán, không thì duyệt nội dung bên trong.
      if (ch === '(' || ch === '[') {
        const open = ch;
        const close = open === '(' ? ')' : ']';
        const end = findBalanced(str, i, open, close);
        if (end !== -1) {
          const inner = str.slice(i + 1, end);
          if (looksMathy(inner)) {
            const wrap = open === '(' ? '$' : '$$';
            out += wrap + inner + wrap;
          } else {
            out += open + process(inner) + close;
          }
          i = end + 1;
          continue;
        }
      }

      out += ch;
      i += 1;
    }
    return out;
  }

  return process(source);
}

function renderMarkdownInto(answerEl, text) {
  const wrapped = autoWrapMath(text || '');
  const html = DOMPurify.sanitize(md.render(wrapped), { USE_PROFILES: { html: true } });
  answerEl.innerHTML = html;
  if (window.renderMathInElement) {
    window.renderMathInElement(answerEl, {
      delimiters: [
        { left: '$$', right: '$$', display: true },
        { left: '\\[', right: '\\]', display: true },
        { left: '$', right: '$', display: false },
        { left: '\\(', right: '\\)', display: false },
      ],
      throwOnError: false,
    });
  }
}

/* ------------------------------------------------------------------ state */
const state = {
  settings: {
    theme: 'light',
    top_k: '',
    max_tokens: '',
    temperature: '',
    reasoning_effort: 'auto',
    default_provider: '',
  },
  config: null,
  providers: [],
  currentController: null,
  currentAssistant: null,
  currentHistoryId: null,
};

const chat = $('#chat');
const composer = $('#composer');
const input = $('#input');
const sendBtn = $('#send');
const stopBtn = $('#stop');
const progressEl = $('#progress');
const progressFill = $('#progress-fill');
const progressLabel = $('#progress-label');
const statusPill = $('#status-pill');
const statusText = $('#status-text');
const toastEl = $('#toast');

/* ------------------------------------------------------------------ toast */
let toastTimer = null;
function showToast(message, ms = 3200) {
  toastEl.textContent = message;
  toastEl.classList.remove('hidden');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => toastEl.classList.add('hidden'), ms);
}

/* ------------------------------------------------------------------ health/config/quota */
async function loadHealth() {
  try {
    const res = await fetch('/api/health');
    const health = await res.json();
    applyHealth(health);
    if (health.status !== 'ready' && health.status !== 'error') {
      setTimeout(loadHealth, 1500);
    }
  } catch (error) {
    applyHealth({ status: 'error', error: String(error) });
    setTimeout(loadHealth, 3000);
  }
}
function applyHealth(health) {
  if (health.status === 'ready') {
    statusPill.className = 'status-pill ready';
    statusText.textContent = 'Sẵn sàng';
    sendBtn.disabled = false;
  } else if (health.status === 'error') {
    statusPill.className = 'status-pill error';
    statusText.textContent = 'Lỗi nạp pipeline';
    sendBtn.disabled = true;
    if (health.error) showToast('Không nạp được pipeline: ' + health.error, 6000);
  } else {
    statusPill.className = 'status-pill loading';
    statusText.textContent = 'Đang nạp model…';
    sendBtn.disabled = true;
  }
}

async function loadConfig() {
  try {
    const res = await fetch('/api/config');
    state.config = await res.json();
    const topK = state.config.top_k ?? '–';
    const provider = state.config.provider ?? 'auto';
    $('#cfg-chip').textContent = `top_k=${topK} · ${provider}`;
  } catch (error) {
    $('#cfg-chip').textContent = '';
  }
}

async function loadProviders() {
  try {
    const res = await fetch('/api/providers');
    const data = await res.json();
    state.providers = data.providers || [];
    // Selector
    const select = $('#opt-provider');
    const current = select.value;
    select.innerHTML = '<option value="">Tự động</option>' +
      state.providers.filter((p) => p.configured)
        .map((p) => `<option value="${escapeHtml(p.provider)}">${escapeHtml(p.provider)}</option>`)
        .join('');
    if ([...select.options].some((o) => o.value === current)) select.value = current;
    // Quota chips
    const quota = $('#quota');
    quota.innerHTML = state.providers.map((p) => {
      const configured = p.configured ? '' : ' off';
      if (!p.configured) return `<span class="quota-pill off">${escapeHtml(p.provider)} — chưa có key</span>`;
      if (p.remaining === null || p.remaining === undefined) {
        return `<span class="quota-pill ok">${escapeHtml(p.provider)} ∞</span>`;
      }
      const low = p.remaining <= Math.max(5, Math.floor((p.limit || 0) * 0.1));
      const cls = p.remaining === 0 ? 'off' : low ? 'low' : 'ok';
      return `<span class="quota-pill ${cls}${configured}">${escapeHtml(p.provider)} ${p.remaining}/${p.limit}</span>`;
    }).join('');
  } catch (error) {
    $('#quota').textContent = '';
  }
}

/* ------------------------------------------------------------------ history */
function verificationDot(status) {
  if (status === 'verified') return 'verified';
  if (status === 'failed') return 'failed';
  return 'unverified';
}
function timeLabel(iso) {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return '';
  const now = new Date();
  const startOfDay = (d) => new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime();
  const dayDiff = Math.round((startOfDay(now) - startOfDay(date)) / 86400000);
  const time = date.toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' });
  if (dayDiff === 0) return `Hôm nay · ${time}`;
  if (dayDiff === 1) return `Hôm qua · ${time}`;
  return `${date.toLocaleDateString('vi-VN', { day: '2-digit', month: '2-digit' })} · ${time}`;
}

async function loadHistoryList() {
  const listEl = $('#history');
  try {
    const res = await fetch('/api/history?limit=40');
    const data = await res.json();
    const items = data.items || [];
    if (!items.length) {
      listEl.innerHTML = '<div class="history-empty">Chưa có lịch sử.</div>';
      return;
    }
    const groups = new Map();
    for (const item of items) {
      const key = timeLabel(item.created_at).split(' ·')[0];
      if (!groups.has(key)) groups.set(key, []);
      groups.get(key).push(item);
    }
    let html = '';
    for (const [day, dayItems] of groups) {
      html += `<div class="history-day">${escapeHtml(day)}</div>`;
      for (const item of dayItems) {
        const dot = verificationDot(item.verification_status);
        const time = timeLabel(item.created_at).split('· ').pop() || '';
        html += `
          <button class="history-item" data-id="${item.id}">
            <span class="dot ${dot}"></span>
            <span class="qtext">${escapeHtml(item.question)}</span>
            <span class="qtime">${escapeHtml(time)}</span>
            <span class="delete" data-delete="${item.id}" title="Xoá">✕</span>
          </button>`;
      }
    }
    listEl.innerHTML = html;
    $$('.history-item', listEl).forEach((btn) => {
      btn.addEventListener('click', (event) => {
        const deleteId = event.target.closest('[data-delete]')?.dataset.delete;
        if (deleteId) {
          event.stopPropagation();
          deleteHistoryItem(Number(deleteId));
          return;
        }
        openHistoryItem(Number(btn.dataset.id));
      });
    });
  } catch (error) {
    listEl.innerHTML = '<div class="history-empty">Không tải được lịch sử.</div>';
  }
}

async function deleteHistoryItem(id) {
  await fetch(`/api/history/${id}`, { method: 'DELETE' }).catch(() => {});
  loadHistoryList();
}

async function openHistoryItem(id) {
  const res = await fetch(`/api/history/${id}`);
  if (!res.ok) { showToast('Không tìm thấy lịch sử.'); return; }
  const item = await res.json();
  resetChat(false);
  appendUserMessage(item.question);
  const art = createAssistantPlaceholder();
  state.currentAssistant = art;
  state.currentHistoryId = item.id;
  renderMarkdownInto($('.answer', art), item.answer || '');
  if (item.final_answer) {
    const finalBox = $('.final-answer', art);
    $('.final-value', finalBox).textContent = item.final_answer;
    finalBox.classList.remove('hidden');
  }
  renderMeta(art, {
    verification: item.verification_status
      ? { status: item.verification_status, method: item.verification_method }
      : null,
    difficulty: item.difficulty,
    provider: item.provider,
    model: item.model,
    latency: item.latency,
    used_rag: Boolean(item.used_rag),
  });
  wireActions(art, item.answer || '', item.question);
  renderSources(art, item.sources || []);
  if (item.explanation) {
    const box = $('.explanation', art);
    box.innerHTML = DOMPurify.sanitize(
      md.render(autoWrapMath(item.explanation)),
      { USE_PROFILES: { html: true } }
    );
    box.classList.remove('hidden');
  }
  if (item.figure_path) {
    const slot = $('.figure-slot', art);
    slot.innerHTML = `<img src="/figures/${encodeURIComponent(item.figure_path.split('/').pop() || '')}" alt="Hình vẽ">`;
    slot.classList.remove('hidden');
  }
  scrollChatToBottom();
}

/* ------------------------------------------------------------------ chat rendering */
function verificationChip(v) {
  if (!v) return '';
  const status = v.status || '';
  const label = status === 'verified' ? '✓ verified' : status === 'failed' ? '✗ failed' : '? unverified';
  return `<span class="chip ${escapeHtml(status)}" title="${escapeHtml(v.method || '')}">${label}</span>`;
}

function renderMeta(art, info) {
  const meta = $('.meta', art);
  const chips = [];
  chips.push(verificationChip(info.verification));
  if (info.difficulty === 'hard') chips.push('<span class="chip hard">khó</span>');
  if (info.provider) chips.push(`<span class="chip">${escapeHtml(info.provider)}${info.model ? '/' + escapeHtml(info.model) : ''}</span>`);
  if (typeof info.latency === 'number' && info.latency > 0) chips.push(`<span class="chip">${info.latency.toFixed(1)}s</span>`);
  chips.push(`<span class="chip">RAG ${info.used_rag ? 'có' : 'không'}</span>`);
  meta.innerHTML = chips.filter(Boolean).join('');
  meta.classList.remove('hidden');
}

function renderSources(art, sources) {
  const box = $('.sources', art);
  if (!sources.length) {
    box.innerHTML = '<div class="history-empty">Không có nguồn.</div>';
    return;
  }
  box.innerHTML = sources.map((s, i) => `
    <div class="source-item">
      <div class="source-head">
        <span>#${i + 1}</span>
        <span>${escapeHtml([s.subject, s.type, s.level].filter(Boolean).join(' · '))}</span>
        <span>score ${Number(s.score || 0).toFixed(2)}</span>
      </div>
      <div class="source-body">${escapeHtml(s.problem || '')}</div>
    </div>`).join('');
}

function wireActions(art, answerText, question) {
  const sourcesBtn = $('[data-action="sources"]', art);
  const copyBtn = $('[data-action="copy"]', art);
  const explainBtn = $('[data-action="explain"]', art);
  const figureBtn = $('[data-action="figure"]', art);

  sourcesBtn?.addEventListener('click', () => {
    $('.sources', art).classList.toggle('hidden');
  });
  copyBtn?.addEventListener('click', async () => {
    try {
      await navigator.clipboard.writeText(answerText);
      showToast('Đã copy lời giải.');
    } catch {
      showToast('Không copy được (clipboard bị chặn).');
    }
  });
  explainBtn?.addEventListener('click', () => generateExplanation(art, question, answerText));
  figureBtn?.addEventListener('click', () => generateFigure(art, question, answerText));
}

function createAssistantPlaceholder() {
  const art = el('article', 'msg assistant');
  art.innerHTML = `
    <div class="avatar">∑</div>
    <div class="bubble">
      <div class="answer"></div>
      <div class="final-answer hidden">
        <span class="final-label">Đáp án cuối</span>
        <code class="final-value"></code>
      </div>
      <div class="meta hidden"></div>
      <div class="actions hidden">
        <button class="action-btn" data-action="sources">Nguồn</button>
        <button class="action-btn" data-action="explain">Giải thích</button>
        <button class="action-btn" data-action="figure">Vẽ hình</button>
        <button class="action-btn" data-action="copy">Copy</button>
      </div>
      <div class="sources hidden"></div>
      <div class="explanation hidden"></div>
      <div class="figure-slot hidden"></div>
      <div class="partial-note hidden">Chưa hoàn chỉnh</div>
    </div>`;
  chat.appendChild(art);
  scrollChatToBottom();
  return art;
}

function appendUserMessage(text) {
  const art = el('article', 'msg user');
  art.innerHTML = `<div class="bubble">${escapeHtml(text)}</div>`;
  chat.appendChild(art);
  scrollChatToBottom();
}

function scrollChatToBottom() {
  chat.scrollTop = chat.scrollHeight;
}

function resetChat(showHero = true) {
  chat.innerHTML = '';
  if (showHero) {
    const hero = el('div', 'hero');
    hero.innerHTML = `
      <h1>Giải toán <em>THPT</em> cùng AI</h1>
      <p>RAG + LLM free tier · kiểm chứng SymPy · vẽ hình 2D · đọc đề từ ảnh</p>
      <div class="suggestions"></div>`;
    const suggestions = [
      'Giải phương trình x^2 - 5x + 6 = 0',
      'Tính diện tích hình tròn có bán kính 5',
      'Cho tam giác ABC có AB=6, AC=8, BC=10. Tam giác ABC là tam giác gì?',
      'Có bao nhiêu số nguyên n thỏa mãn 4n+3 < 25 và -7n+5 < 24?',
    ];
    const box = $('.suggestions', hero);
    for (const text of suggestions) {
      const btn = el('button', 'suggestion', escapeHtml(text));
      btn.addEventListener('click', () => { input.value = text; input.focus(); autoResize(); });
      box.appendChild(btn);
    }
    chat.appendChild(hero);
  }
}

/* ------------------------------------------------------------------ progress */
function setProgress(step, label) {
  progressEl.classList.remove('hidden');
  progressLabel.textContent = label || '';
  const widths = { analyze: 15, sources: 35, generate: 65, verify: 88, done: 100 };
  progressFill.style.width = `${widths[step] || 10}%`;
}
function hideProgress() {
  progressEl.classList.add('hidden');
  progressFill.style.width = '8%';
}

/* ------------------------------------------------------------------ ask flow */
const renderThrottle = (() => {
  let timer = null;
  let pending = null;
  return (art, text, fn) => {
    pending = { art, text, fn };
    if (timer) return;
    timer = setTimeout(() => {
      timer = null;
      const item = pending;
      item.fn(item.art, item.text);
    }, 70);
  };
})();

function setComposerBusy(busy) {
  sendBtn.disabled = busy;
  stopBtn.classList.toggle('hidden', !busy);
  $('#attach').disabled = busy;
  input.readOnly = busy;
}

async function sendCurrentQuestion() {
  let text = input.value.trim();

  if (attachedImage) {
    const imageFile = attachedImage;
    setComposerBusy(true);
    setProgress('analyze', 'Đang đọc ảnh…');
    try {
      const form = new FormData();
      form.append('file', imageFile, imageFile.name || 'image.png');
      form.append('hint', '');
      const resp = await fetch('/api/vision', { method: 'POST', body: form });
      const data = await resp.json();
      if (!resp.ok) throw new Error(data.detail || `HTTP ${resp.status}`);
      const ocr = (data.text || '').trim();
      if (ocr) text = [text, `Đề trong ảnh:\n${ocr}`].filter(Boolean).join('\n\n');
    } catch (error) {
      showToast('Không đọc được ảnh: ' + (error.message || 'lỗi'), 6000);
      setComposerBusy(false);
      hideProgress();
      return;
    } finally {
      attachedImage = null;
      imagePreview.classList.add('hidden');
      imagePreviewImg.src = '';
    }
  }

  if (!text.trim()) {
    setComposerBusy(false);
    hideProgress();
    return;
  }
  input.value = '';
  autoResize();
  await askQuestion(text);
}

async function askQuestion(question) {
  hideHeroIfPresent();
  appendUserMessage(question);
  const art = createAssistantPlaceholder();
  const answerEl = $('.answer', art);
  const controller = new AbortController();
  state.currentController = controller;
  state.currentAssistant = art;
  let raw = '';
  let finalPayload = null;
  let sources = [];
  let verification = null;

  setComposerBusy(true);
  setProgress('analyze', 'Đang phân tích đề…');

  const effectiveProvider = $('#opt-provider').value || state.settings.default_provider || null;
  const payload = {
    question,
    use_rag: $('#opt-rag').checked,
    providers: effectiveProvider || null,
    top_k: state.settings.top_k ? Number(state.settings.top_k) : null,
    max_tokens: state.settings.max_tokens ? Number(state.settings.max_tokens) : null,
    temperature: state.settings.temperature ? Number(state.settings.temperature) : null,
    reasoning_effort:
      state.settings.reasoning_effort && state.settings.reasoning_effort !== 'auto'
        ? state.settings.reasoning_effort
        : null,
  };

  try {
    const resp = await fetch('/api/ask/stream', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
      signal: controller.signal,
    });
    if (!resp.ok) {
      const body = await resp.text();
      throw new Error(body || `HTTP ${resp.status}`);
    }
    const reader = resp.body.getReader();
    const decoder = new TextDecoder();
    let buffer = '';

    const handleEvent = (evt) => {
      switch (evt.type) {
        case 'stage':
          if (evt.stage === 'classify') setProgress('analyze', `Độ khó: ${evt.difficulty === 'hard' ? 'khó' : 'dễ'}`);
          else if (evt.stage === 'generate') setProgress('generate', evt.provider ? `Đang gọi ${evt.provider}…` : 'Đang gọi model…');
          else if (evt.stage === 'verify') setProgress('verify', 'Đang kiểm chứng…');
          break;
        case 'sources':
          sources = evt.sources || [];
          setProgress('sources', `Đã tìm thấy ${sources.length} bài mẫu`);
          break;
        case 'delta':
          raw += evt.text || '';
          setProgress('generate', 'Đang sinh lời giải…');
          renderThrottle(art, raw, (target, text) => renderMarkdownInto($('.answer', target), text));
          break;
        case 'verification':
          verification = evt.verification || null;
          break;
        case 'fallback':
          showToast('Hết LLM — hiển thị bài mẫu.');
          break;
        case 'error':
          showToast('Lỗi: ' + (evt.error || 'không xác định'), 5000);
          break;
        case 'done':
          finalPayload = evt;
          finishAssistant(art, evt, raw, sources, verification, question);
          break;
      }
    };

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      let index;
      while ((index = buffer.indexOf('\n\n')) !== -1) {
        const chunk = buffer.slice(0, index);
        buffer = buffer.slice(index + 2);
        for (const line of chunk.split('\n')) {
          if (!line.startsWith('data:')) continue;
          try {
            handleEvent(JSON.parse(line.slice(5).trimStart()));
          } catch { /* bỏ qua frame lỗi */ }
        }
      }
    }
    // Nếu stream kết thúc mà chưa có done (ví dụ lỗi server): render phần đã có.
    if (!finalPayload) {
      renderMarkdownInto(answerEl, raw || '*(Không nhận được nội dung)*');
      $('.partial-note', art).classList.remove('hidden');
      $('.actions', art).classList.remove('hidden');
    }
  } catch (error) {
    if (error.name === 'AbortError') {
      renderMarkdownInto(answerEl, raw);
      $('.partial-note', art).classList.remove('hidden');
      showToast('Đã dừng.');
    } else {
      renderMarkdownInto(answerEl, raw || '');
      showToast('Lỗi: ' + (error.message || 'không xác định'), 5000);
    }
  } finally {
    setComposerBusy(false);
    hideProgress();
    state.currentController = null;
    loadProviders();
    loadHistoryList();
    input.focus();
  }
}

function finishAssistant(art, evt, raw, sources, verification, question) {
  renderMarkdownInto($('.answer', art), raw);
  const finalAnswer = evt.final_answer || '';
  if (finalAnswer) {
    const finalBox = $('.final-answer', art);
    $('.final-value', finalBox).textContent = finalAnswer;
    finalBox.classList.remove('hidden');
  }
  renderMeta(art, {
    verification: verification || evt.verification || null,
    difficulty: evt.difficulty,
    provider: evt.provider,
    model: evt.model,
    latency: evt.latency,
    used_rag: evt.used_rag,
  });
  wireActions(art, raw, question);
  renderSources(art, sources);
  $('.sources', art).classList.add('hidden');
  $('.actions', art).classList.remove('hidden');
  scrollChatToBottom();

  if ($('#opt-draw').checked) {
    generateFigure(art, question, raw).catch(() => {});
  }
  if ($('#opt-explain').checked) {
    generateExplanation(art, question, raw).catch(() => {});
  }
}

function hideHeroIfPresent() {
  const hero = $('.hero', chat);
  if (hero) hero.remove();
}

async function generateExplanation(art, question, answerText) {
  const box = $('.explanation', art);
  box.innerHTML = '<em>Đang viết giải thích…</em>';
  box.classList.remove('hidden');
  try {
    const resp = await fetch('/api/explain', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question, answer: answerText }),
    });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || `HTTP ${resp.status}`);
    box.innerHTML = DOMPurify.sanitize(
      md.render(autoWrapMath(data.text || '')),
      { USE_PROFILES: { html: true } }
    );
    if (window.renderMathInElement) {
      window.renderMathInElement(box, {
        delimiters: [
          { left: '$$', right: '$$', display: true },
          { left: '\\[', right: '\\]', display: true },
          { left: '$', right: '$', display: false },
          { left: '\\(', right: '\\)', display: false },
        ],
        throwOnError: false,
      });
    }
  } catch (error) {
    box.innerHTML = `<span class="partial-note">Không tạo được giải thích: ${escapeHtml(error.message)}</span>`;
  }
}

async function generateFigure(art, question, answerText) {
  const slot = $('.figure-slot', art);
  slot.innerHTML = '<em>Đang vẽ hình…</em>';
  slot.classList.remove('hidden');
  try {
    const resp = await fetch('/api/figure', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question, answer: answerText }),
    });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || `HTTP ${resp.status}`);
    const figure = data.figure || {};
    const url = figure.url || '';
    if (!url) throw new Error('Không trả về hình');
    slot.innerHTML = `<img src="${escapeHtml(url)}" alt="Hình vẽ minh hoạ">`;
  } catch (error) {
    slot.innerHTML = `<span class="partial-note">Không vẽ được hình: ${escapeHtml(error.message)}</span>`;
  }
}

/* ------------------------------------------------------------------ input handling */
function autoResize() {
  input.style.height = 'auto';
  input.style.height = Math.min(220, input.scrollHeight) + 'px';
}

input.addEventListener('input', autoResize);
composer.addEventListener('submit', (event) => {
  event.preventDefault();
  sendCurrentQuestion();
});
input.addEventListener('keydown', (event) => {
  if (event.key === 'Enter' && (event.ctrlKey || event.metaKey)) {
    event.preventDefault();
    sendCurrentQuestion();
  }
});
stopBtn.addEventListener('click', () => {
  if (state.currentController) state.currentController.abort();
});

/* ------------------------------------------------------------------ image attach */
const attachBtn = $('#attach');
const fileInput = $('#file-input');
const imagePreview = $('#image-preview');
const imagePreviewImg = $('#image-preview-img');
const imageClear = $('#image-clear');
let attachedImage = null;

attachBtn.addEventListener('click', () => fileInput.click());
fileInput.addEventListener('change', () => {
  const file = fileInput.files && fileInput.files[0];
  if (!file) return;
  attachedImage = file;
  imagePreviewImg.src = URL.createObjectURL(file);
  imagePreview.classList.remove('hidden');
  fileInput.value = '';
});
imageClear.addEventListener('click', () => {
  attachedImage = null;
  imagePreview.classList.add('hidden');
  imagePreviewImg.src = '';
});

/* ------------------------------------------------------------------ sidebar / theme / settings */
const sidebar = $('#sidebar');
const backdrop = $('#backdrop');
function toggleSidebar(open) {
  sidebar.classList.toggle('open', open);
  backdrop.hidden = !open;
}
$('#menu-toggle').addEventListener('click', () => toggleSidebar(!sidebar.classList.contains('open')));
backdrop.addEventListener('click', () => toggleSidebar(false));

$('#new-chat').addEventListener('click', () => {
  state.currentHistoryId = null;
  resetChat(true);
  input.focus();
});
$('#history-refresh').addEventListener('click', loadHistoryList);

const themeToggle = $('#theme-toggle');
function applyTheme(theme) {
  document.documentElement.dataset.theme = theme === 'dark' ? 'dark' : 'light';
  state.settings.theme = theme;
}
themeToggle.addEventListener('click', async () => {
  const next = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
  applyTheme(next);
  saveSettings({ theme: next });
});

const settingsModal = $('#settings-modal');
function openSettings() { settingsModal.classList.remove('hidden'); }
function closeSettings() { settingsModal.classList.add('hidden'); }
$('#settings-btn').addEventListener('click', openSettings);
$$('[data-close]', settingsModal).forEach((el) => el.addEventListener('click', () => { saveSettings(); closeSettings(); }));
$('#clear-history').addEventListener('click', async () => {
  if (!confirm('Xoá toàn bộ lịch sử?')) return;
  await fetch('/api/history', { method: 'DELETE' });
  showToast('Đã xoá lịch sử.');
  loadHistoryList();
});

function fillSettingsForm() {
  $('#set-theme').value = state.settings.theme || 'light';
  $('#set-top-k').value = state.settings.top_k || (state.config ? String(state.config.top_k) : '8');
  $('#set-max-tokens').value = state.settings.max_tokens || '3000';
  $('#set-temperature').value = state.settings.temperature || '0.2';
  $('#set-reasoning').value = state.settings.reasoning_effort || 'auto';
  $('#set-provider').value = state.settings.default_provider || '';
}
async function saveSettings(extra) {
  const payload = {
    theme: $('#set-theme').value,
    top_k: $('#set-top-k').value,
    max_tokens: $('#set-max-tokens').value,
    temperature: $('#set-temperature').value,
    reasoning_effort: $('#set-reasoning').value,
    default_provider: $('#set-provider').value,
    ...(extra || {}),
  };
  try {
    const res = await fetch('/api/settings', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ settings: payload }),
    });
    const data = await res.json();
    state.settings = { ...state.settings, ...(data.settings || {}) };
    applyTheme(state.settings.theme || 'light');
    renderConfigChip();
  } catch {
    showToast('Không lưu được cài đặt.');
  }
}
function renderConfigChip() {
  const provider = state.settings.default_provider || state.config?.provider || 'auto';
  const topK = state.settings.top_k || state.config?.top_k || '–';
  $('#cfg-chip').textContent = `top_k=${topK} · ${provider}`;
}

/* ------------------------------------------------------------------ init */
async function init() {
  resetChat(true);
  await Promise.all([loadHealth(), loadConfig(), loadProviders(), loadSettings()]);
  loadHistoryList();
  input.focus();
}
async function loadSettings() {
  try {
    const res = await fetch('/api/settings');
    const data = await res.json();
    state.settings = { ...state.settings, ...(data.settings || {}) };
    applyTheme(state.settings.theme || 'light');
    renderConfigChip();
  } catch { /* không sao */ }
  fillSettingsForm();
}

init();
