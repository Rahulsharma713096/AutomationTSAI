/**
 * AutomationTSAI - Web UI Frontend
 * Handles all interactivity, API calls, and state management.
 */

(function () {
  'use strict';

  // ─── State ─────────────────────────────────
  const state = {
    configured: false,
    urlSet: false,
    tasksSet: false,
    scanned: false,
    scriptsGenerated: false,
    tasks: [],
    scripts: [],
  };

  // ─── DOM Helpers ───────────────────────────
  const $ = (sel) => document.querySelector(sel);
  const $$ = (sel) => document.querySelectorAll(sel);

  // ─── Toast ─────────────────────────────────
  function showToast(message, type = 'info') {
    const toast = $('#toast');
    toast.textContent = message;
    toast.className = `toast ${type}`;
    toast.classList.add('show');
    clearTimeout(toast._hideTimer);
    toast._hideTimer = setTimeout(() => toast.classList.remove('show'), 3500);
  }

  // ─── Log ───────────────────────────────────
  function addLog(message) {
    const container = $('#logContainer');
    const time = new Date().toLocaleTimeString();
    const entry = document.createElement('div');
    entry.className = 'log-entry';
    entry.innerHTML = `<span class="log-time">[${time}]</span> ${message}`;
    container.appendChild(entry);
    container.scrollTop = container.scrollHeight;
  }

  // ─── API Helper ────────────────────────────
  async function api(url, options = {}) {
    const config = {
      headers: { 'Content-Type': 'application/json', ...options.headers },
      ...options,
    };
    if (config.body && typeof config.body === 'object' && !(config.body instanceof FormData)) {
      config.body = JSON.stringify(config.body);
    }
    try {
      const res = await fetch(url, config);
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || `Request failed (${res.status})`);
      return data;
    } catch (err) {
      if (err.message !== 'Failed to fetch') showToast(err.message, 'error');
      throw err;
    }
  }

  // ─── Step Management ───────────────────────
  const stepOrder = ['step1', 'step2', 'step3', 'step4', 'step5'];

  function activateStep(id) {
    stepOrder.forEach((s) => {
      const el = document.getElementById(s);
      el.classList.remove('active', 'completed');
    });
    const el = document.getElementById(id);
    el.classList.remove('disabled');
    el.classList.add('active');
  }

  function completeStep(id) {
    const el = document.getElementById(id);
    el.classList.remove('active');
    el.classList.add('completed');
    // Unlock next step
    const idx = stepOrder.indexOf(id);
    if (idx >= 0 && idx < stepOrder.length - 1) {
      const next = document.getElementById(stepOrder[idx + 1]);
      next.classList.remove('disabled');
    }
  }

  function setStepStatus(id, status) {
    const el = document.getElementById(id);
    const statusEl = el.querySelector('.step-status');
    statusEl.textContent = status;
  }

  // ─── Status Cards ──────────────────────────
  async function loadStatus() {
    const grid = $('#statusGrid');
    try {
      const data = await api('/api/status');

      const cards = {
        python: { label: 'Python', value: `✓ ${data.python}`, cls: 'status-ok' },
        venv: { label: 'Virtual Env', value: data.venv_active ? '✓ Active' : '⚠ None', cls: data.venv_active ? 'status-ok' : 'status-warn' },
        ollama: {
          label: 'Ollama',
          value: data.ollama.running
            ? `✓ Running (${data.ollama.model_count} models)`
            : '✗ Not detected',
          cls: data.ollama.running ? 'status-ok' : 'status-err',
        },
        playwright: {
          label: 'Playwright',
          value: data.playwright ? '✓ Browsers ready' : '✗ Not installed',
          cls: data.playwright ? 'status-ok' : 'status-err',
        },
      };

      grid.innerHTML = Object.values(cards)
        .map(
          (c) =>
            `<div class="status-card"><div class="status-label">${c.label}</div><div class="status-value ${c.cls}"><span class="status-indicator ${c.cls.replace('status-', '')}"></span>${c.value}</div></div>`
        )
        .join('');

      // Model lists
      const ml = $('#modelLists');
      let html = '';
      if (data.ollama.models && data.ollama.models.length > 0) {
        html += `<div class="model-list-card"><h4>🖥️ Local Models</h4><ul>${data.ollama.models.map((m) => `<li>${m}</li>`).join('')}</ul></div>`;
      }
      if (data.internet_models && data.internet_models.length > 0) {
        html += `<div class="model-list-card"><h4>🌐 Internet / API Models</h4><ul>${data.internet_models.map((m) => `<li>${m}</li>`).join('')}</ul></div>`;
      }
      ml.innerHTML = html;

      // Populate model select
      populateModelSelect(data);

      addLog('Environment status loaded');
    } catch (err) {
      grid.innerHTML = '<p class="text-muted">Failed to load status. Is the server running?</p>';
    }
  }

  function populateModelSelect(data) {
    const sel = $('#modelSelect');
    sel.innerHTML = '';

    const source = document.querySelector('input[name="source"]:checked');
    if (source.value === 'local') {
      if (data.ollama.models && data.ollama.models.length > 0) {
        data.ollama.models.forEach((m) => {
          const opt = document.createElement('option');
          opt.value = m;
          opt.textContent = m;
          sel.appendChild(opt);
        });
      } else {
        sel.innerHTML = '<option value="">— No local models —</option>';
      }
    } else {
      if (data.internet_models && data.internet_models.length > 0) {
        data.internet_models.forEach((m) => {
          const opt = document.createElement('option');
          opt.value = m;
          opt.textContent = m;
          sel.appendChild(opt);
        });
      } else {
        sel.innerHTML = '<option value="">— No internet models —</option>';
      }
    }
  }

  // ─── Step 1: Model Selection ───────────────
  function setupStep1() {
    const radios = $$('.radio-card input[name="source"]');
    radios.forEach((r) => {
      r.addEventListener('change', () => {
        $$('.radio-card[data-value="local"], .radio-card[data-value="internet"]').forEach((c) =>
          c.classList.remove('selected')
        );
        document.querySelector(`.radio-card[data-value="${r.value}"]`).classList.add('selected');
        loadStatus(); // Refresh model list for new source
      });
    });

    // Select default
    document.querySelector('.radio-card[data-value="local"]').classList.add('selected');

    $('#confirmModelBtn').addEventListener('click', async () => {
      const source = document.querySelector('input[name="source"]:checked').value;
      const model = $('#modelSelect').value;
      if (!model) {
        showToast('Please select a model', 'error');
        return;
      }
      try {
        await api('/api/configure', {
          method: 'POST',
          body: { provider: source === 'local' ? 'ollama' : 'gemini', model_name: model },
        });
        state.configured = true;
        setStepStatus('step1', '✅ Done');
        completeStep('step1');
        activateStep('step2');
        addLog(`Configured: ${source} / ${model}`);
        showToast(`Model set to ${model}`, 'success');
      } catch (err) {
        showToast(err.message, 'error');
      }
    });
  }

  // ─── Step 2: URL Input ─────────────────────
  function setupStep2() {
    $('#confirmUrlBtn').addEventListener('click', async () => {
      const url = $('#siteUrl').value.trim();
      if (!url) {
        showToast('Please enter a URL', 'error');
        return;
      }
      try {
        await api('/api/url', { method: 'POST', body: { url } });
        state.urlSet = true;
        setStepStatus('step2', '✅ Done');
        completeStep('step2');
        activateStep('step3');
        addLog(`URL set: ${url}`);
        showToast('URL confirmed', 'success');
      } catch (err) {
        showToast(err.message, 'error');
      }
    });

    $('#siteUrl').addEventListener('keydown', (e) => {
      if (e.key === 'Enter') $('#confirmUrlBtn').click();
    });
  }

  // ─── Step 3: Test Cases ────────────────────
  function setupStep3() {
    const modeRadios = $$('.radio-card input[name="input_mode"]');
    modeRadios.forEach((r) => {
      r.addEventListener('change', () => {
        $$('.radio-card[data-value="manual"], .radio-card[data-value="file"]').forEach((c) =>
          c.classList.remove('selected')
        );
        document.querySelector(`.radio-card[data-value="${r.value}"]`).classList.add('selected');
        $('#manualInput').style.display = r.value === 'manual' ? 'block' : 'none';
        $('#fileInput').style.display = r.value === 'file' ? 'block' : 'none';
      });
    });
    document.querySelector('.radio-card[data-value="manual"]').classList.add('selected');

    // File drop
    const fileDrop = $('#fileDrop');
    const fileInput = $('#fileUpload');
    fileDrop.addEventListener('click', () => fileInput.click());
    fileDrop.addEventListener('dragover', (e) => { e.preventDefault(); fileDrop.classList.add('dragover'); });
    fileDrop.addEventListener('dragleave', () => fileDrop.classList.remove('dragover'));
    fileDrop.addEventListener('drop', (e) => {
      e.preventDefault();
      fileDrop.classList.remove('dragover');
      if (e.dataTransfer.files.length > 0) fileInput.files = e.dataTransfer.files;
    });
    fileInput.addEventListener('change', () => {
      if (fileInput.files.length > 0) {
        $('#fileInfo').style.display = 'block';
        $('#fileInfo').textContent = `📄 ${fileInput.files[0].name} (${(fileInput.files[0].size / 1024).toFixed(1)} KB)`;
      }
    });

    $('#confirmTasksBtn').addEventListener('click', async () => {
      const mode = document.querySelector('input[name="input_mode"]:checked').value;

      try {
        if (mode === 'manual') {
          const text = $('#taskInput').value.trim();
          if (!text) {
            showToast('Please enter at least one task', 'error');
            return;
          }
          const tasks = text.split('\n').map((t) => t.trim()).filter((t) => t);
          if (tasks.length === 0) {
            showToast('Please enter at least one task', 'error');
            return;
          }
          await api('/api/tasks', { method: 'POST', body: { tasks } });
          state.tasks = tasks;
          addLog(`Set ${tasks.length} manual tasks`);
        } else {
          const file = fileInput.files[0];
          if (!file) {
            showToast('Please select a file', 'error');
            return;
          }
          const formData = new FormData();
          formData.append('file', file);
          const data = await fetch('/api/upload', { method: 'POST', body: formData }).then((r) => r.json());
          if (data.task_count > 0) {
            state.tasks = data.tasks;
            addLog(`Uploaded ${data.task_count} test cases from ${file.name}`);
          } else {
            showToast('No test cases found in file', 'error');
            return;
          }
        }

        state.tasksSet = true;
        setStepStatus('step3', `✅ ${state.tasks.length} tasks`);
        completeStep('step3');
        activateStep('step4');
        showToast(`${state.tasks.length} tasks confirmed`, 'success');
      } catch (err) {
        showToast(err.message, 'error');
      }
    });
  }

  // ─── Step 4: Scan & Generate ───────────────
  function setupStep4() {
    $('#scanAndGenerateBtn').addEventListener('click', async () => {
      const btn = $('#scanAndGenerateBtn');
      btn.disabled = true;
      btn.innerHTML = '<span class="icon">⏳</span> Scanning...';

      $('#scanProgress').style.display = 'block';
      $('#generatedScripts').style.display = 'none';

      try {
        // Step 4a: Scan
        setStepStatus('step4', '🔍 Scanning...');
        $('#scanStatusText').textContent = 'Launching browser and scanning site...';
        updateProgress(25);
        await api('/api/scan', { method: 'POST' });
        addLog('Site scanned successfully');
        updateProgress(50);
        $('#scanStatusText').textContent = 'Site scanned. Generating scripts...';

        // Step 4b: Generate
        const genData = await api('/api/generate', { method: 'POST' });
        state.scripts = genData.results || [];
        updateProgress(100);
        $('#scanStatusText').textContent = `Generated ${state.scripts.length} script(s)`;
        addLog(`Generated ${state.scripts.length} scripts`);

        // Show generated scripts
        showGeneratedScripts(state.scripts);

        state.scriptsGenerated = true;
        setStepStatus('step4', `✅ ${state.scripts.length} scripts`);
        completeStep('step4');
        activateStep('step5');
        // Initialize script tabs now that step5 is active
        initScriptTabs();
        showToast('Scripts generated! Review them in Step 5.', 'success');
      } catch (err) {
        updateProgress(0);
        $('#scanStatusText').textContent = `Error: ${err.message}`;
        showToast(err.message, 'error');
        addLog(`Error: ${err.message}`);
      } finally {
        btn.disabled = false;
        btn.innerHTML = '<span class="icon">🚀</span> Scan Site & Generate Scripts';
      }
    });
  }

  function updateProgress(pct) {
    const fill = $('#scanProgressFill');
    fill.style.width = `${pct}%`;
  }

  function showGeneratedScripts(scripts) {
    const container = $('#generatedScripts');
    container.style.display = 'block';
    container.innerHTML = `<h4 style="margin-bottom:8px">✅ ${scripts.length} Script(s) Generated</h4>`;
    scripts.forEach((s, idx) => {
      const div = document.createElement('div');
      div.style.cssText = 'background:var(--bg-primary);border:1px solid var(--border);border-radius:8px;padding:10px;margin-bottom:8px';
      div.innerHTML = `
        <div style="font-weight:600;font-size:0.85rem;margin-bottom:6px">📄 ${s.task_id}: ${s.task_desc}</div>
        <div style="font-size:0.78rem;color:var(--text-secondary)">Saved to: ${s.file_path}</div>
      `;
      container.appendChild(div);
    });
  }

  // ─── Step 5: Review & Execute ──────────────
  function setupStep5() {
    // setup is done inline in the scan/generate handler
  }

  function initScriptTabs() {
    const scripts = state.scripts;
    const tabHeaders = $('#scriptTabHeaders');
    const tabContents = $('#scriptTabContents');
    const results = $('#runResults');
    $('#scriptTabs').style.display = 'block';
    results.style.display = 'none';

    tabHeaders.innerHTML = scripts
      .map((s, i) => `<div class="tab ${i === 0 ? 'active' : ''}" data-tab="${i}">📄 ${s.task_id}</div>`)
      .join('');

    tabContents.innerHTML = scripts
      .map(
        (s, i) => `
      <div class="tab-content ${i === 0 ? 'active' : ''}" data-tab-content="${i}">
        <div style="margin-bottom:10px">
          <strong>${s.task_desc}</strong>
        </div>
        <div class="code-block">${escapeHtml(s.script)}</div>
        <div style="margin-top:12px;display:flex;gap:8px;flex-wrap:wrap">
          <button class="btn btn-success btn-sm run-script-btn" data-task-id="${s.task_id}" data-task-desc="${s.task_desc}" data-file-path="${s.file_path}">
            <span class="icon">▶</span> Run Script
          </button>
          <button class="btn btn-ghost btn-sm edit-script-btn" data-task-id="${s.task_id}">
            <span class="icon">✏️</span> Edit
          </button>
        </div>
        <div class="script-result" id="result-${s.task_id}"></div>
      </div>
    `
      )
      .join('');

    // Tab switching
    tabHeaders.addEventListener('click', (e) => {
      const tab = e.target.closest('.tab');
      if (!tab) return;
      $$('.tab').forEach((t) => t.classList.remove('active'));
      $$('.tab-content').forEach((t) => t.classList.remove('active'));
      tab.classList.add('active');
      document.querySelector(`.tab-content[data-tab-content="${tab.dataset.tab}"]`).classList.add('active');
    });

    // Run buttons
    $$('.run-script-btn').forEach((btn) => {
      btn.addEventListener('click', async () => {
        const taskId = btn.dataset.taskId;
        const taskDesc = btn.dataset.taskDesc;
        const filePath = btn.dataset.filePath;
        await runScript(taskId, taskDesc, filePath, btn);
      });
    });

    // Edit buttons
    $$('.edit-script-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        const taskId = btn.dataset.taskId;
        const codeBlock = btn.closest('.tab-content').querySelector('.code-block');
        const currentCode = codeBlock.textContent;
        const textarea = document.createElement('textarea');
        textarea.className = 'textarea';
        textarea.style.cssText = 'font-family:JetBrains Mono,monospace;font-size:0.78rem;min-height:200px';
        textarea.value = currentCode;
        codeBlock.replaceWith(textarea);

        // Change button to save
        btn.innerHTML = '<span class="icon">💾</span> Save';
        btn.className = 'btn btn-primary btn-sm save-script-btn';
        btn.dataset.originalTaskId = taskId;
        btn.onclick = null;
        btn.addEventListener('click', async () => {
          const newScript = textarea.value;
          try {
            await api('/api/save-script', {
              method: 'POST',
              body: { task_id: taskId, script: newScript },
            });
            const newCodeBlock = document.createElement('div');
            newCodeBlock.className = 'code-block';
            newCodeBlock.textContent = newScript;
            textarea.replaceWith(newCodeBlock);
            btn.innerHTML = '<span class="icon">✏️</span> Edit';
            btn.className = 'btn btn-ghost btn-sm edit-script-btn';
            showToast('Script saved', 'success');
            addLog(`Modified script ${taskId} saved`);
          } catch (err) {
            showToast(err.message, 'error');
          }
        });
      });
    });
  }

  async function runScript(taskId, taskDesc, filePath, btn) {
    btn.disabled = true;
    btn.innerHTML = '<span class="icon">⏳</span> Running...';
    setStepStatus('step5', '▶ Running...');

    const resultDiv = document.getElementById(`result-${taskId}`);
    resultDiv.innerHTML = '<p class="text-muted">Running script...</p>';

    try {
      const data = await api('/api/run', {
        method: 'POST',
        body: { task_id: taskId, task_desc: taskDesc, file_path: filePath },
      });

      const passed = data.success;
      resultDiv.innerHTML = `
        <div class="result-card ${passed ? 'passed' : 'failed'}">
          <div class="result-header">
            <span class="result-badge ${passed ? 'passed' : 'failed'}">${passed ? '✓ PASSED' : '✗ FAILED'}</span>
            <span style="font-size:0.78rem;color:var(--text-secondary)">${taskId}</span>
          </div>
          <div class="result-body">${escapeHtml(data.output || data.error || 'No output')}</div>
          ${data.report_path ? `<a href="#" class="report-link" data-report="${data.report_path}">📄 View Report</a>` : ''}
        </div>
      `;
      setStepStatus('step5', passed ? '✅ Passed' : '❌ Failed');
      addLog(`Task ${taskId}: ${passed ? 'PASSED' : 'FAILED'}`);
      showToast(`Task ${taskId}: ${passed ? 'PASSED' : 'FAILED'}`, passed ? 'success' : 'error');
    } catch (err) {
      resultDiv.innerHTML = `<div class="result-card failed"><div class="result-header"><span class="result-badge failed">✗ ERROR</span></div><div class="result-body">${escapeHtml(err.message)}</div></div>`;
      setStepStatus('step5', '❌ Error');
      addLog(`Task ${taskId} error: ${err.message}`);
    } finally {
      btn.disabled = false;
      btn.innerHTML = '<span class="icon">▶</span> Run Script';
    }
  }

  // ─── Reports ───────────────────────────────
  async function loadReports() {
    try {
      const data = await api('/api/reports');
      const container = $('#reportsList');
      if (data.reports.length === 0) {
        container.innerHTML = '<p class="text-muted">No reports yet. Run some tests first.</p>';
        return;
      }
      container.innerHTML = data.reports
        .map(
          (r) => `
        <div class="report-item" data-report="${r.path}">
          <div class="report-name">📄 ${r.name}</div>
          <div class="report-preview">${escapeHtml(r.preview)}</div>
        </div>
      `
        )
        .join('');
      container.querySelectorAll('.report-item').forEach((el) => {
        el.addEventListener('click', () => showReportDetail(el.dataset.report));
      });
    } catch (err) {
      addLog(`Failed to load reports: ${err.message}`);
    }
  }

  async function showReportDetail(path) {
    const name = path.split('/').pop();
    try {
      const data = await api(`/api/report/${name}`);
      const overlay = document.createElement('div');
      overlay.className = 'report-overlay';
      const modal = document.createElement('div');
      modal.className = 'report-modal';
      modal.innerHTML = `
        <div class="report-modal-header">
          <h3>📄 ${escapeHtml(data.name)}</h3>
          <button class="report-modal-close">✕ Close</button>
        </div>
        <div class="report-modal-body">${escapeHtml(data.content)}</div>
      `;
      overlay.appendChild(modal);
      document.body.appendChild(overlay);
      modal.querySelector('.report-modal-close').addEventListener('click', () => overlay.remove());
      overlay.addEventListener('click', (e) => { if (e.target === overlay) overlay.remove(); });
      document.addEventListener('keydown', function escHandler(e) { if (e.key === 'Escape') { overlay.remove(); document.removeEventListener('keydown', escHandler); } });
      addLog(`Viewed report: ${data.name}`);
    } catch (err) {
      showToast('Failed to load report', 'error');
      addLog(`Report load error: ${err.message}`);
    }
  }

  // ─── Reset ─────────────────────────────────
  function setupReset() {
    $('#resetBtn').addEventListener('click', async () => {
      if (!confirm('Reset all state? This will clear your current workflow.')) return;
      try {
        await api('/api/reset', { method: 'POST' });
        location.reload();
      } catch (err) {
        showToast(err.message, 'error');
      }
    });
  }

  // ─── Helper: Escape HTML ───────────────────
  function escapeHtml(str) {
    if (!str) return '';
    return str
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#039;');
  }

  // ─── Init ──────────────────────────────────
  async function init() {
    setupStep1();
    setupStep2();
    setupStep3();
    setupStep4();
    setupStep5();
    setupReset();

    // Load status
    await loadStatus();
    await loadReports();

    // Refresh handler
    $('#refreshStatusBtn').addEventListener('click', loadStatus);

    // Auto-refresh status every 30s
    setInterval(loadStatus, 30000);
    setInterval(loadReports, 10000);

    addLog('Web UI initialized');
    activateStep('step1');
    showToast('AutomationTSAI ready', 'info');
  }

  document.addEventListener('DOMContentLoaded', init);
})();
