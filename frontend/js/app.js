'use strict';

// Configure marked
marked.setOptions({
  breaks: true,
  gfm: true,
  highlight: (code, lang) => {
    if (lang && hljs.getLanguage(lang)) {
      return hljs.highlight(code, { language: lang }).value;
    }
    return hljs.highlightAuto(code).value;
  },
});

// ── State ───────────────────────────────────────────────────────────────────
const state = {
  jobId: null,
  pollTimer: null,
  markdown: '',
};

// ── DOM refs ─────────────────────────────────────────────────────────────────
const screens = {
  upload: document.getElementById('upload-screen'),
  progress: document.getElementById('progress-screen'),
  result: document.getElementById('result-screen'),
  error: document.getElementById('error-screen'),
};

const dropZone    = document.getElementById('drop-zone');
const fileInput   = document.getElementById('file-input');
const vlmCheckbox = document.getElementById('vlm-checkbox');
const vlmBadge    = document.getElementById('vlm-badge');
const progressBar = document.getElementById('progress-bar');
const progressBarWrap = document.getElementById('progress-bar-wrap');
const progressLabel = document.getElementById('progress-label');
const vlmHint     = document.getElementById('vlm-hint');
const vlmCount    = document.getElementById('vlm-count');
const mdEditor    = document.getElementById('md-editor');
const mdPreview   = document.getElementById('md-preview');
const btnCopy     = document.getElementById('btn-copy');
const btnDownload = document.getElementById('btn-download');
const btnNew      = document.getElementById('btn-new');
const btnRetry    = document.getElementById('btn-retry');
const errorMsg    = document.getElementById('error-msg');
const maxSizeEl   = document.getElementById('max-size');
const tabBtns     = document.querySelectorAll('.tab-btn');
const paneLeft    = document.querySelector('.pane-left');
const paneRight   = document.querySelector('.pane-right');

// ── Init ─────────────────────────────────────────────────────────────────────
async function init() {
  try {
    const res = await fetch('/health');
    const data = await res.json();
    if (data.vlm_available) {
      vlmBadge.textContent = 'Disponível';
      vlmBadge.classList.add('available');
      vlmCheckbox.checked = true;
    }
  } catch (_) { /* server may not be ready */ }
}

// ── Screen helpers ────────────────────────────────────────────────────────────
function showScreen(name) {
  Object.entries(screens).forEach(([k, el]) => {
    el.hidden = k !== name;
  });
}

// ── Upload / drag-and-drop ───────────────────────────────────────────────────
dropZone.addEventListener('click', () => fileInput.click());
dropZone.addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === ' ') fileInput.click(); });

dropZone.addEventListener('dragover', e => {
  e.preventDefault();
  dropZone.classList.add('drag-over');
});
dropZone.addEventListener('dragleave', () => dropZone.classList.remove('drag-over'));
dropZone.addEventListener('drop', e => {
  e.preventDefault();
  dropZone.classList.remove('drag-over');
  const file = e.dataTransfer?.files[0];
  if (file) handleFile(file);
});

fileInput.addEventListener('change', () => {
  const file = fileInput.files[0];
  if (file) handleFile(file);
});

// ── Conversion flow ──────────────────────────────────────────────────────────
async function handleFile(file) {
  if (!file.name.toLowerCase().endsWith('.pdf')) {
    alert('Por favor, selecione um arquivo PDF.');
    return;
  }

  showScreen('progress');
  setProgress(0, 'Enviando arquivo…');
  stopPolling();

  const formData = new FormData();
  formData.append('file', file);
  formData.append('use_vlm_fallback', vlmCheckbox.checked ? 'true' : 'false');

  let jobId;
  try {
    const res = await fetch('/api/convert', { method: 'POST', body: formData });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: res.statusText }));
      throw new Error(err.detail || `HTTP ${res.status}`);
    }
    const data = await res.json();
    jobId = data.job_id;
    state.jobId = jobId;
  } catch (err) {
    showError(err.message);
    return;
  }

  startPolling(jobId);
}

function startPolling(jobId) {
  stopPolling();
  state.pollTimer = setInterval(() => pollStatus(jobId), 1500);
}

function stopPolling() {
  if (state.pollTimer) {
    clearInterval(state.pollTimer);
    state.pollTimer = null;
  }
}

async function pollStatus(jobId) {
  try {
    const res = await fetch(`/api/status/${jobId}`);
    if (!res.ok) return;
    const data = await res.json();

    if (data.total_pages > 0) {
      const pct = data.progress_pct;
      const label = `Processando página ${data.current_page} de ${data.total_pages}…`;
      setProgress(pct, label);

      if (data.pages_via_vlm > 0) {
        vlmHint.hidden = false;
        vlmCount.textContent = data.pages_via_vlm;
      }
      progressBarWrap.setAttribute('aria-valuenow', pct);
    } else {
      setProgress(data.progress_pct, 'Analisando documento…');
    }

    if (data.status === 'done') {
      stopPolling();
      await loadResult(jobId, data.pages_via_vlm);
    } else if (data.status === 'error') {
      stopPolling();
      showError(data.error || 'Erro desconhecido');
    }
  } catch (_) { /* transient error, keep polling */ }
}

async function loadResult(jobId, pagesViaVlm) {
  try {
    const res = await fetch(`/api/result/${jobId}`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const markdown = await res.text();
    state.markdown = markdown;
    renderResult(markdown, pagesViaVlm);
  } catch (err) {
    showError(err.message);
  }
}

function renderResult(markdown, pagesViaVlm) {
  mdEditor.value = markdown;
  mdPreview.innerHTML = marked.parse(markdown);
  mdPreview.querySelectorAll('pre code').forEach(el => hljs.highlightElement(el));
  showScreen('result');
}

// ── Progress helpers ──────────────────────────────────────────────────────────
function setProgress(pct, label) {
  progressBar.style.width = `${pct}%`;
  if (label) progressLabel.textContent = label;
}

// ── Result actions ────────────────────────────────────────────────────────────
mdEditor.addEventListener('input', () => {
  mdPreview.innerHTML = marked.parse(mdEditor.value);
  mdPreview.querySelectorAll('pre code').forEach(el => hljs.highlightElement(el));
});

btnCopy.addEventListener('click', async () => {
  try {
    await navigator.clipboard.writeText(mdEditor.value);
    btnCopy.textContent = 'Copiado!';
    setTimeout(() => { btnCopy.textContent = 'Copiar Markdown'; }, 2000);
  } catch (_) {
    mdEditor.select();
    document.execCommand('copy');
  }
});

btnDownload.addEventListener('click', () => {
  const blob = new Blob([mdEditor.value], { type: 'text/markdown;charset=utf-8' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `${state.jobId || 'documento'}.md`;
  a.click();
  URL.revokeObjectURL(url);
});

btnNew.addEventListener('click', resetToUpload);
btnRetry.addEventListener('click', resetToUpload);

function resetToUpload() {
  stopPolling();
  state.jobId = null;
  state.markdown = '';
  fileInput.value = '';
  vlmHint.hidden = true;
  vlmCount.textContent = '0';
  progressBarWrap.setAttribute('aria-valuenow', 0);
  showScreen('upload');
}

// ── Error ──────────────────────────────────────────────────────────────────────
function showError(msg) {
  errorMsg.textContent = msg;
  showScreen('error');
}

// ── Mobile tab switching ───────────────────────────────────────────────────────
tabBtns.forEach(btn => {
  btn.addEventListener('click', () => {
    tabBtns.forEach(b => { b.classList.remove('active'); b.setAttribute('aria-selected', 'false'); });
    btn.classList.add('active');
    btn.setAttribute('aria-selected', 'true');
    const target = btn.dataset.pane;
    paneLeft.classList.toggle('active', target === 'markdown');
    paneRight.classList.toggle('active', target === 'preview');
  });
});

function activateDefaultTab() {
  paneRight.classList.add('active');
  paneLeft.classList.remove('active');
  tabBtns.forEach(b => {
    const isPreview = b.dataset.pane === 'preview';
    b.classList.toggle('active', isPreview);
    b.setAttribute('aria-selected', isPreview ? 'true' : 'false');
  });
}

// ── Boot ──────────────────────────────────────────────────────────────────────
activateDefaultTab();
init();
