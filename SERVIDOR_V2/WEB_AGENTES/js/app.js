// Requires pixel-floor.js to be loaded first (defines AGENT_COLORS + deptColor).

if (localStorage.getItem('agente_api_url') === 'http://localhost:5001') {
  localStorage.removeItem('agente_api_url');
}
let API_BASE = localStorage.getItem('agente_api_url') || '/api';
const POLL_MS = 5000;

const S = {
  agents: [],
  agentTaskMap: {},
  pollTimer: null,
  booted: false,
  reportCache: [],
};

const F = {
  taskDept: '', taskAgent: '', taskStatus: '',
  repDept:  '', repAgent:  '',
};

async function apiFetch(method, path, body = null) {
  const opts = { method, headers: { 'Content-Type': 'application/json' } };
  if (body) opts.body = JSON.stringify(body);
  try {
    const res  = await fetch(API_BASE + path, opts);
    const data = await res.json().catch(() => ({}));
    setStatus(res.ok);
    return { ok: res.ok, status: res.status, data };
  } catch (e) {
    setStatus(false);
    return { ok: false, error: e.message, data: {} };
  }
}

function setStatus(online) {
  const dot  = document.getElementById('status-dot');
  const text = document.getElementById('status-text');
  if (!dot) return;
  dot.className  = 'status-dot ' + (online ? 'online' : 'offline');
  if (text) text.textContent = online ? 'CONECTADO' : 'OFFLINE';
}

async function poll() {
  const r = await apiFetch('GET', '/agents');
  if (!r.ok) return;
  S.agents = r.data.agentes || [];

  const prev = S.agentTaskMap;
  const next  = {};
  await Promise.all(
    S.agents.map(async (a) => {
      const tr = await apiFetch('GET', `/agent/${a.id}/tasks/pending`);
      next[a.id] = tr.ok ? (tr.data.tareas || []) : (prev[a.id] || []);
    })
  );
  S.agentTaskMap = next;
  window._updateFloorData(S.agents, S.agentTaskMap);
}

function startPolling() {
  poll();
  S.pollTimer = setInterval(poll, POLL_MS);
}

function setTheme(t) {
  document.documentElement.dataset.theme = t;
  localStorage.setItem('agente_theme', t);
  document.querySelectorAll('.theme-btn').forEach(b => {
    b.classList.toggle('active', b.dataset.t === t);
  });
}

const ROUTES = {
  '/':        pageDashboard,
  '/floor':   pageFloor,
  '/agents':  pageAgents,
  '/tasks':   pageTasks,
  '/reports': pageReports,
};

function getRoute() {
  const h = window.location.hash.replace('#', '') || '/';
  const seg = '/' + (h.split('/')[1] || '');
  return ROUTES[seg] ? seg : '/';
}

function navigate(path) { window.location.hash = path; }

function onRoute() {
  const path = getRoute();
  if (path !== '/floor') window._stopFullFloor();
  document.querySelectorAll('.nav-link').forEach(el => {
    el.classList.toggle('active', el.dataset.page === path);
  });
  const container = document.getElementById('page-container');
  container.innerHTML = '<div class="loading">▌ CARGANDO</div>';
  ROUTES[path](container);
}

window.addEventListener('hashchange', onRoute);
window.addEventListener('load', async () => {
  setTheme(localStorage.getItem('agente_theme') || 'dark');
  document.getElementById('api-url-display').textContent = API_BASE.replace(/https?:\/\//, '');
  await poll();
  window._initPixelFloor(S.agents, S.agentTaskMap);
  startPolling();
  S.booted = true;
  onRoute();
});

function notify(msg, type = '') {
  const wrap = document.getElementById('notifications');
  if (!wrap) return;
  const el = document.createElement('div');
  el.className = 'notif' + (type ? ' ' + type : '');
  el.textContent = msg;
  wrap.appendChild(el);
  setTimeout(() => el.remove(), 3100);
}

function openModal(title, html) {
  document.getElementById('modal-title').textContent = title;
  document.getElementById('modal-body').innerHTML = html;
  document.getElementById('modal').classList.remove('hidden');
}
function closeModal() {
  document.getElementById('modal').classList.add('hidden');
}

function esc(s) {
  if (s == null) return '';
  return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}
function fmtDate(iso) {
  if (!iso) return '';
  try { return new Date(iso).toLocaleString('es-ES', { day:'2-digit', month:'2-digit', hour:'2-digit', minute:'2-digit' }); }
  catch { return iso; }
}
function agentColor(idx) { return window.AGENT_COLORS[idx % window.AGENT_COLORS.length]; }
function getDept(agent) { return agent?.departamento || null; }

function badgeStatus(st) {
  const map = {
    pending:     '<span class="badge badge-pending">PENDIENTE</span>',
    in_progress: '<span class="badge badge-progress">EN PROGRESO</span>',
    done:        '<span class="badge badge-done">DONE</span>',
  };
  return map[st] || `<span class="badge">${esc(st)}</span>`;
}

function deptBadgeHtml(dept, extraStyle = '') {
  if (!dept) return '';
  const c = window.deptColor(dept);
  return `<span class="badge" style="border-color:${c};color:${c};${extraStyle}">${esc(dept)}</span>`;
}

function crossDeptBadge(creatorName, assigneeAgent) {
  if (!creatorName || !assigneeAgent) return '';
  const creator = S.agents.find(a => a.name === creatorName);
  if (!creator || !creator.departamento || !assigneeAgent.departamento) return '';
  if (creator.departamento === assigneeAgent.departamento) return '';
  return `<span class="badge badge-crossdept" title="Llamada entre departamentos: ${esc(creator.departamento)} → ${esc(assigneeAgent.departamento)}">⇄ CROSS-DEPT</span>`;
}

function changeApiUrl() {
  const url = prompt('URL de la API (sin barra final):', API_BASE);
  if (!url) return;
  API_BASE = url.replace(/\/$/, '');
  localStorage.setItem('agente_api_url', API_BASE);
  document.getElementById('api-url-display').textContent = API_BASE.replace(/https?:\/\//, '');
  poll();
  notify('URL actualizada: ' + API_BASE);
}

async function pageDashboard(container) {
  await poll();
  const totalAgents = S.agents.length;
  let working = 0, pending = 0;
  Object.values(S.agentTaskMap).forEach(ts =>
    ts.forEach(t => { if (t.status==='in_progress') working++; else if (t.status==='pending') pending++; })
  );
  const depts = [...new Set(S.agents.map(a => a.departamento).filter(Boolean))];

  container.innerHTML = `
    <div class="page-header">
      <div>
        <div class="page-title">> CONTROL ROOM</div>
        <div class="page-sub">Multi-agente · polling cada ${POLL_MS/1000}s · ${depts.length} departamento(s)</div>
      </div>
      <button class="btn btn-primary" onclick="poll().then(()=>pageDashboard(document.getElementById('page-container')))">↻ REFRESH</button>
    </div>
    <div class="stats-grid">
      <div class="stat-card"><span class="stat-val">${totalAgents}</span><span class="stat-lbl">Agentes</span></div>
      <div class="stat-card"><span class="stat-val" style="color:var(--accent)">${working}</span><span class="stat-lbl">En Progreso</span></div>
      <div class="stat-card"><span class="stat-val" style="color:var(--warn)">${pending}</span><span class="stat-lbl">Pendientes</span></div>
      <div class="stat-card"><span class="stat-val" style="color:var(--secondary)">${depts.length || '—'}</span><span class="stat-lbl">Departamentos</span></div>
    </div>
    <div class="page-title" style="font-size:8px;margin-bottom:14px">> AGENTES</div>
    <div class="agents-grid">
      ${S.agents.length === 0
        ? '<div class="empty-state">SIN AGENTES<br><br>Crea el primero en AGENTES</div>'
        : S.agents.map((a, i) => {
            const tasks  = S.agentTaskMap[a.id] || [];
            const active = tasks.filter(t => t.status==='in_progress').length;
            const pend   = tasks.filter(t => t.status==='pending').length;
            const color  = agentColor(i);
            const dc     = a.departamento ? window.deptColor(a.departamento) : color;
            return `
              <div class="agent-card" style="border-left-color:${dc};cursor:pointer" onclick="navigate('/agents')">
                <div class="agent-card-top">
                  <div>
                    <div class="agent-name">${esc(a.name)}</div>
                    <div class="agent-id">ID: ${a.id}</div>
                    ${a.departamento ? `<div class="agent-dept-badge" style="border-color:${dc};color:${dc}">${esc(a.departamento)}</div>` : ''}
                  </div>
                  <div class="agent-color-box" style="background:${color};color:${color}"></div>
                </div>
                <div class="agent-desc">${esc(a.description||'Sin descripción')}</div>
                <div class="agent-stats">
                  <div class="agent-stat"><span class="agent-stat-val" style="color:var(--accent)">${active}</span><span class="agent-stat-lbl">activas</span></div>
                  <div class="agent-stat"><span class="agent-stat-val" style="color:var(--warn)">${pend}</span><span class="agent-stat-lbl">pendientes</span></div>
                </div>
              </div>`;
          }).join('')}
    </div>`;
}

function pageFloor(container) {
  container.innerHTML = `
    <div class="floor-wrap">
      <div class="page-header">
        <div>
          <div class="page-title">> LIVE FLOOR</div>
          <div class="page-sub">Animación en tiempo real · Haz clic en un agente para ver su tarea</div>
        </div>
      </div>
      <div class="floor-legend">
        <div class="legend-item"><div class="legend-swatch" style="border-color:var(--primary);background:color-mix(in srgb,var(--primary) 18%,transparent)"></div>TRABAJANDO</div>
        <div class="legend-item"><div class="legend-swatch" style="border-color:var(--warn);background:color-mix(in srgb,var(--warn) 12%,transparent)"></div>TAREA PENDIENTE</div>
        <div class="legend-item"><div class="legend-swatch" style="border-color:var(--text-muted);background:transparent"></div>INACTIVO</div>
        <div class="legend-item"><div class="legend-swatch" style="border-color:var(--secondary);background:color-mix(in srgb,var(--secondary) 15%,transparent)"></div>DELEGANDO</div>
      </div>
      <div class="floor-container" id="floor-container">
        <canvas id="floor-canvas"></canvas>
        <div class="floor-click-hint">CLIC EN AGENTE → INFO TAREA</div>
      </div>
    </div>`;
  setTimeout(() => {
    const wrap   = document.getElementById('floor-container');
    const canvas = document.getElementById('floor-canvas');
    if (!wrap || !canvas) return;
    canvas.width  = wrap.clientWidth  || 800;
    canvas.height = wrap.clientHeight || 500;
    window._initFullFloor(canvas, S.agents, S.agentTaskMap, (agentId) => showAgentModal(agentId));
  }, 60);
}

async function pageAgents(container) {
  await poll();
  const withStats = await Promise.all(
    S.agents.map(async (a, i) => {
      const r = await apiFetch('GET', `/agent/${a.id}`);
      return { ...a, stats: r.ok ? r.data.estadisticas : null, color: agentColor(i), tasks: S.agentTaskMap[a.id] || [] };
    })
  );

  const grouped = {};
  withStats.forEach(a => {
    const key = a.departamento || '__none__';
    if (!grouped[key]) grouped[key] = [];
    grouped[key].push(a);
  });

  const renderGroup = (key, agents) => {
    const isDeptGroup = key !== '__none__';
    const dc = isDeptGroup ? window.deptColor(key) : 'var(--text-muted)';
    return `
      ${isDeptGroup ? `<div class="dept-header" style="border-color:${dc}; background:color-mix(in srgb,${dc} 6%,transparent); margin-bottom:12px">
        <div class="dept-swatch" style="background:${dc}"></div>
        <span class="dept-header-name">${esc(key)}</span>
        <span class="dept-header-count">${agents.length} agente(s)</span>
      </div>` : ''}
      <div class="agents-grid" style="margin-bottom:20px">
        ${agents.map(a => renderAgentCard(a)).join('')}
      </div>`;
  };

  container.innerHTML = `
    <div class="page-header">
      <div>
        <div class="page-title">> AGENTES</div>
        <div class="page-sub">${withStats.length} agente(s) · ${Object.keys(grouped).filter(k=>k!=='__none__').length} departamento(s)</div>
      </div>
      <button class="btn btn-primary" onclick="togglePanel('create-agent-panel')">+ NUEVO AGENTE</button>
    </div>
    <div class="form-panel" id="create-agent-panel">
      <div class="form-panel-title">> REGISTRAR AGENTE</div>
      <div class="form-grid-3">
        <div class="form-group">
          <label class="form-label">Nombre *</label>
          <input class="form-input" id="na-name" type="text" placeholder="ej. Gamma">
        </div>
        <div class="form-group">
          <label class="form-label">Departamento</label>
          <input class="form-input" id="na-dept" type="text" placeholder="ej. Análisis" list="dept-list">
          <datalist id="dept-list">
            ${[...new Set(S.agents.map(a => a.departamento).filter(Boolean))].map(d => `<option value="${esc(d)}">`).join('')}
          </datalist>
        </div>
        <div class="form-group">
          <label class="form-label">ID (opcional)</label>
          <input class="form-input" id="na-id" type="number" placeholder="Auto-asignado">
        </div>
      </div>
      <div class="form-group">
        <label class="form-label">Descripción / Rol</label>
        <input class="form-input" id="na-desc" type="text" placeholder="ej. Analista de datos y reportes">
      </div>
      <div class="form-actions">
        <button class="btn btn-secondary" onclick="togglePanel('create-agent-panel')">CANCELAR</button>
        <button class="btn btn-primary" onclick="doCreateAgent()">CREAR</button>
      </div>
    </div>
    ${withStats.length === 0
      ? '<div class="empty-state">SIN AGENTES<br><br>Haz clic en "+ NUEVO AGENTE"</div>'
      : Object.entries(grouped).map(([k, ag]) => renderGroup(k, ag)).join('')}`;
}

function renderAgentCard(a) {
  const active = a.tasks.filter(t => t.status==='in_progress').length;
  const pend   = a.tasks.filter(t => t.status==='pending').length;
  const dc     = a.departamento ? window.deptColor(a.departamento) : a.color;
  return `
    <div class="agent-card" style="border-left-color:${dc}">
      <div class="agent-card-top">
        <div>
          <div class="agent-name">${esc(a.name)}</div>
          <div class="agent-id">ID: ${a.id}</div>
          ${a.departamento ? `<div class="agent-dept-badge" style="border-color:${dc};color:${dc}">${esc(a.departamento)}</div>` : ''}
        </div>
        <div class="agent-color-box" style="background:${a.color};color:${a.color}"></div>
      </div>
      <div class="agent-desc">${esc(a.description||'Sin descripción asignada')}</div>
      <div class="agent-stats">
        <div class="agent-stat"><span class="agent-stat-val" style="color:var(--primary)">${a.stats?.total_tareas??'—'}</span><span class="agent-stat-lbl">total</span></div>
        <div class="agent-stat"><span class="agent-stat-val" style="color:var(--accent)">${active}</span><span class="agent-stat-lbl">en progreso</span></div>
      </div>
      <hr class="div">
      <div class="agent-actions">
        <button class="btn btn-secondary btn-sm" onclick="openContactsModal(${a.id},'${esc(a.name)}')">CONTACTOS</button>
        <button class="btn btn-secondary btn-sm" onclick="showAgentTaskMap(${a.id})">◈ MAPA</button>
        <button class="btn btn-danger btn-sm" onclick="doDeleteAgent(${a.id},'${esc(a.name)}')">ELIMINAR</button>
      </div>
    </div>`;
}

async function doCreateAgent() {
  const name = document.getElementById('na-name')?.value?.trim();
  const desc = document.getElementById('na-desc')?.value?.trim();
  const dept = document.getElementById('na-dept')?.value?.trim();
  const idv  = document.getElementById('na-id')?.value?.trim();
  if (!name) { notify('El nombre es obligatorio', 'err'); return; }
  const body = { name };
  if (desc) body.description  = desc;
  if (dept) body.departamento = dept;
  if (idv)  body.id           = parseInt(idv);
  const r = await apiFetch('POST', '/agents', body);
  if (r.ok) {
    notify(`Agente '${name}' creado`);
    pageAgents(document.getElementById('page-container'));
  } else {
    notify(r.data?.error || 'Error al crear agente', 'err');
  }
}

async function doDeleteAgent(id, name) {
  if (!confirm(`¿Eliminar '${name}' (ID ${id})?\n\nSe eliminarán en cascada sus tareas y contactos.`)) return;
  const r = await apiFetch('DELETE', `/agent/${id}`);
  if (r.ok) {
    notify(`Agente '${name}' eliminado`);
    await poll();
    pageAgents(document.getElementById('page-container'));
  } else { notify(r.data?.error || 'Error al eliminar', 'err'); }
}

async function openContactsModal(agentId, agentName) {
  const r = await apiFetch('GET', `/agent/${agentId}/contacts`);
  const contacts = r.ok ? (r.data.contactos || []) : [];
  const others   = S.agents.filter(a => a.id !== agentId && !contacts.find(c => c.id === a.id));
  openModal(`CONTACTOS — ${agentName}`, `
    <div style="font-size:11px;color:var(--text-muted);margin-bottom:12px">
      <strong style="color:var(--text)">${esc(agentName)}</strong> puede delegar tareas a:
    </div>
    ${contacts.length === 0 ? '<div class="empty-state" style="padding:20px;font-size:6px">SIN CONTACTOS — No puede delegar</div>' : ''}
    ${contacts.map(c => {
      const cidx = S.agents.findIndex(a => a.id === c.id);
      const cc   = agentColor(cidx >= 0 ? cidx : 0);
      return `<div style="display:flex;align-items:center;justify-content:space-between;padding:9px 11px;border:1px solid var(--border);margin-bottom:6px">
        <div>
          <div style="font-family:var(--font-px);font-size:7px;color:var(--text-bright)">${esc(c.name)}</div>
          <div style="font-size:10px;color:var(--text-muted);margin-top:2px">${esc(c.description||'')} ${c.departamento ? deptBadgeHtml(c.departamento) : ''}</div>
        </div>
        <button class="btn btn-danger btn-sm" onclick="doRemoveContact(${agentId},'${esc(agentName)}',${c.id},'${esc(c.name)}')">QUITAR</button>
      </div>`;
    }).join('')}
    <hr class="div">
    <div style="font-family:var(--font-px);font-size:6px;color:var(--text-muted);margin-bottom:8px">AGREGAR CONTACTO</div>
    <div style="display:flex;gap:8px">
      <select class="form-select" id="cc-select" style="flex:1">
        <option value="">— Seleccionar agente —</option>
        ${others.map(a => `<option value="${a.id}">${esc(a.name)} (ID:${a.id}${a.departamento?' · '+a.departamento:''})</option>`).join('')}
      </select>
      <button class="btn btn-primary btn-sm" onclick="doAddContact(${agentId},'${esc(agentName)}')">+ AGREGAR</button>
    </div>`);
}

async function doAddContact(agentId, agentName) {
  const cid = parseInt(document.getElementById('cc-select')?.value);
  if (!cid) { notify('Selecciona un agente', 'warn'); return; }
  const r = await apiFetch('POST', `/agent/${agentId}/contact`, { contact_agent_id: cid });
  if (r.ok) { notify(r.data.mensaje || 'Contacto agregado'); closeModal(); openContactsModal(agentId, agentName); }
  else { notify(r.data?.error || 'Error', 'err'); }
}
async function doRemoveContact(agentId, agentName, contactId, contactName) {
  const r = await apiFetch('DELETE', `/agent/${agentId}/contact/${contactId}`);
  if (r.ok) { notify(`Contacto '${contactName}' eliminado`); closeModal(); openContactsModal(agentId, agentName); }
  else { notify(r.data?.error || 'Error', 'err'); }
}

function renderTaskRow(t) {
  const cd = t.agentDept ? window.deptColor(t.agentDept) : (t.agentColor || 'var(--primary)');
  const cx = crossDeptBadge(t.creador_nombre, t.agentObj || {});
  return `<tr>
    <td><span class="td-id">#${t.id}</span></td>
    <td><div class="td-desc" title="${esc(t.description)}">${esc(t.description)}</div></td>
    <td>
      <span class="badge" style="border-color:${cd};color:${cd}">${esc(t.agentName||t.asignado_nombre||'—')}</span>
      ${cx}
    </td>
    <td>${badgeStatus(t.status)}</td>
    <td><span class="tag">${(t.es_subtarea||t.parent_task_id) ? 'SUBTAREA' : 'RAÍZ'}</span></td>
    <td style="font-size:11px;color:var(--text-muted)">${esc(t.creador_nombre||'—')}</td>
    <td style="white-space:nowrap">
      <button class="btn btn-secondary btn-sm" onclick="showTaskModal(${t.id})">VER</button>
      <button class="btn btn-danger btn-sm" style="margin-left:4px" onclick="doDeleteTask(${t.id})">DEL</button>
    </td>
  </tr>`;
}

function renderDeptBlock(key, tasks) {
  const isDept = key !== '__none__';
  const dc = isDept ? window.deptColor(key) : 'var(--text-muted)';
  return `
    <div class="dept-section">
      ${isDept
        ? `<div class="dept-header" style="border-color:${dc}; background:color-mix(in srgb,${dc} 5%,transparent)">
            <div class="dept-swatch" style="background:${dc}"></div>
            <span class="dept-header-name">${esc(key)}</span>
            <span class="dept-header-count">${tasks.length} tarea(s)</span>
          </div>`
        : `<div class="dept-header" style="border-color:var(--text-muted)"><span style="color:var(--text-muted)">SIN DEPARTAMENTO</span><span class="dept-header-count">${tasks.length} tarea(s)</span></div>`}
      <div class="table-wrap">
        <table class="data-table">
          <thead><tr><th>ID</th><th>Descripción</th><th>Asignado</th><th>Estado</th><th>Tipo</th><th>Creador</th><th>Acciones</th></tr></thead>
          <tbody>${tasks.map(renderTaskRow).join('')}</tbody>
        </table>
      </div>
    </div>`;
}

async function pageTasks(container) {
  await poll();

  const allTasks = [];
  S.agents.forEach((a, i) => {
    (S.agentTaskMap[a.id] || []).forEach(t => {
      allTasks.push({ ...t, agentName: a.name, agentColor: agentColor(i), agentDept: a.departamento, agentObj: a });
    });
  });

  const grouped = {};
  allTasks.forEach(t => {
    const key = t.agentDept || '__none__';
    if (!grouped[key]) grouped[key] = [];
    grouped[key].push(t);
  });
  S._taskSnapshot = allTasks;

  container.innerHTML = `
    <div class="page-header">
      <div>
        <div class="page-title">> TAREAS</div>
        <div class="page-sub">${allTasks.length} tarea(s) activa(s) — agrupadas por departamento</div>
      </div>
      <button class="btn btn-primary" onclick="togglePanel('create-task-panel')">+ NUEVA TAREA</button>
    </div>
    <div class="form-panel" id="create-task-panel">
      <div class="form-panel-title">> CREAR TAREA</div>
      <div class="info-box">
        <strong>Regla de contactos:</strong> El creador solo puede asignar tareas a agentes en su lista de contactos.
        Si ⇄ CROSS-DEPT aparece en la tabla, es una tarea entre departamentos distintos.
      </div>
      <div class="form-grid-2">
        <div class="form-group">
          <label class="form-label">Creador *</label>
          <select class="form-select" id="tc-creator">
            <option value="">— Seleccionar —</option>
            ${S.agents.map(a => `<option value="${a.id}">${esc(a.name)} (ID:${a.id}${a.departamento?' · '+a.departamento:''})</option>`).join('')}
          </select>
        </div>
        <div class="form-group">
          <label class="form-label">Asignado a *</label>
          <select class="form-select" id="tc-assignee">
            <option value="">— Seleccionar —</option>
            ${S.agents.map(a => `<option value="${a.id}">${esc(a.name)} (ID:${a.id}${a.departamento?' · '+a.departamento:''})</option>`).join('')}
          </select>
        </div>
      </div>
      <div class="form-group">
        <label class="form-label">Descripción *</label>
        <textarea class="form-textarea" id="tc-desc" placeholder="Describe la tarea en detalle..."></textarea>
      </div>
      <div class="form-grid-2">
        <div class="form-group">
          <label class="form-label">Contexto inicial</label>
          <input class="form-input" id="tc-ctx" type="text" placeholder="Nota de contexto...">
        </div>
        <div class="form-group">
          <label class="form-label">ID Tarea Padre (subtarea)</label>
          <input class="form-input" id="tc-parent" type="number" placeholder="Vacío = tarea raíz">
        </div>
      </div>
      <div class="form-actions">
        <button class="btn btn-secondary" onclick="togglePanel('create-task-panel')">CANCELAR</button>
        <button class="btn btn-primary" onclick="doCreateTask()">CREAR TAREA</button>
      </div>
    </div>
    <div class="filter-bar">
      <div class="filter-group" style="flex:1;min-width:130px">
        <label class="filter-label">DEPARTAMENTO</label>
        <select class="filter-select" id="tf-dept" onchange="applyTaskFilters()">
          <option value="">Todos</option>
          ${[...new Set(S.agents.map(a => a.departamento).filter(Boolean))].map(d => `<option value="${esc(d)}">${esc(d)}</option>`).join('')}
        </select>
      </div>
      <div class="filter-group" style="flex:1;min-width:120px">
        <label class="filter-label">AGENTE</label>
        <select class="filter-select" id="tf-agent" onchange="applyTaskFilters()">
          <option value="">Todos</option>
          ${S.agents.map(a => `<option value="${a.id}">${esc(a.name)}</option>`).join('')}
        </select>
      </div>
      <div class="filter-group" style="flex:2;min-width:160px">
        <label class="filter-label">BUSCAR</label>
        <input class="filter-input" id="tf-text" placeholder="Buscar en descripción..." oninput="applyTaskFilters()">
      </div>
      <span class="filter-count" id="tf-count">${allTasks.length} tarea(s)</span>
    </div>
    <div id="task-list">
      ${allTasks.length === 0
        ? '<div class="empty-state">SIN TAREAS ACTIVAS<br><br>Todos los agentes están sin trabajo pendiente</div>'
        : Object.entries(grouped).map(([k, ts]) => renderDeptBlock(k, ts)).join('')}
    </div>
    <div class="hist-section">
      <div class="hist-section-title">> HISTORIAL (TAREAS COMPLETADAS)</div>
      <div id="hist-list">
        <button class="btn btn-secondary" onclick="loadTaskHistory()">↓ CARGAR HISTORIAL DE TAREAS COMPLETADAS</button>
      </div>
    </div>`;
}

async function doCreateTask() {
  const creatorId  = parseInt(document.getElementById('tc-creator')?.value);
  const assigneeId = parseInt(document.getElementById('tc-assignee')?.value);
  const desc       = document.getElementById('tc-desc')?.value?.trim();
  const ctx        = document.getElementById('tc-ctx')?.value?.trim();
  const parentId   = document.getElementById('tc-parent')?.value?.trim();
  if (!creatorId || !assigneeId || !desc) { notify('Creador, asignado y descripción son obligatorios', 'err'); return; }
  const body = { creator_agent_id: creatorId, assignee_agent_id: assigneeId, description: desc };
  if (ctx)      body.initial_context = ctx;
  if (parentId) body.parent_task_id  = parseInt(parentId);
  const r = await apiFetch('POST', '/tasks', body);
  if (r.ok) {
    notify(`Tarea #${r.data.task_id} creada`);
    togglePanel('create-task-panel');
    await poll();
    pageTasks(document.getElementById('page-container'));
  } else { notify(r.data?.error || 'Error al crear tarea', 'err'); }
}

async function doDeleteTask(id) {
  if (!confirm(`¿Eliminar tarea #${id} y sus subtareas en cascada?`)) return;
  const r = await apiFetch('DELETE', `/task/${id}`);
  if (r.ok) { notify(`Tarea #${id} eliminada`); await poll(); pageTasks(document.getElementById('page-container')); }
  else { notify(r.data?.error || 'Error', 'err'); }
}

function applyTaskFilters() {
  const dept    = document.getElementById('tf-dept')?.value || '';
  const agentId = document.getElementById('tf-agent')?.value ? parseInt(document.getElementById('tf-agent').value) : null;
  const text    = (document.getElementById('tf-text')?.value || '').trim().toLowerCase();

  const filtered = (S._taskSnapshot || []).filter(t => {
    if (dept    && t.agentDept !== dept)                          return false;
    if (agentId && t.agentObj?.id !== agentId)                    return false;
    if (text    && !t.description?.toLowerCase().includes(text))  return false;
    return true;
  });

  const listEl    = document.getElementById('task-list');
  const countEl   = document.getElementById('tf-count');
  if (countEl) countEl.textContent = `${filtered.length} tarea(s)`;
  if (!listEl) return;

  const grouped = {};
  filtered.forEach(t => {
    const key = t.agentDept || '__none__';
    if (!grouped[key]) grouped[key] = [];
    grouped[key].push(t);
  });
  listEl.innerHTML = filtered.length === 0
    ? '<div class="empty-state">SIN RESULTADOS PARA ESTE FILTRO</div>'
    : Object.entries(grouped).map(([k, ts]) => renderDeptBlock(k, ts)).join('');
}

async function loadTaskHistory() {
  const dept    = document.getElementById('tf-dept')?.value  || '';
  const agentId = document.getElementById('tf-agent')?.value || '';
  const histEl  = document.getElementById('hist-list');
  if (!histEl) return;
  histEl.innerHTML = '<div class="loading">▌ CARGANDO HISTORIAL</div>';

  let url = '/tasks?status=done&limit=100';
  if (dept)    url += `&departamento=${encodeURIComponent(dept)}`;
  if (agentId) url += `&agent_id=${encodeURIComponent(agentId)}`;

  const r = await apiFetch('GET', url);
  if (r.status === 404 || !r.ok) {
    histEl.innerHTML = `
      <div class="task-map-pending">
        ENDPOINT <code>GET /tasks</code> AÚN NO IMPLEMENTADO<br>
        <span style="font-size:5px">Ver SERVIDOR_V2/ENDPOINTS-V2.md</span>
      </div>`;
    notify('Endpoint GET /tasks pendiente de implementación', 'warn');
    return;
  }
  const tasks = r.data.tareas || r.data.tasks || [];
  if (tasks.length === 0) {
    histEl.innerHTML = '<div class="empty-state" style="padding:24px;font-size:6px">SIN TAREAS COMPLETADAS</div>';
    return;
  }
  const grouped = {};
  tasks.forEach(t => {
    const agent = S.agents.find(a => a.id === t.assignee_agent_id);
    const key   = agent?.departamento || '__none__';
    if (!grouped[key]) grouped[key] = [];
    const idx = S.agents.indexOf(agent);
    grouped[key].push({ ...t, agentName: agent?.name || '?', agentDept: agent?.departamento, agentObj: agent, agentColor: agentColor(idx >= 0 ? idx : 0) });
  });
  histEl.innerHTML = Object.entries(grouped).map(([k, ts]) => renderDeptBlock(k, ts)).join('');
}

async function showTaskModal(id) {
  const r = await apiFetch('GET', `/task/${id}`);
  if (!r.ok) { notify('No se encontró la tarea', 'err'); return; }
  const t   = r.data.tarea;
  const ctx = r.data.contexto_reciente || [];
  const sub = r.data.subtareas;

  const assignee = S.agents.find(a => a.name === r.data.asignado_nombre);
  const creator  = S.agents.find(a => a.name === r.data.creador_nombre);
  const isCross  = assignee?.departamento && creator?.departamento && assignee.departamento !== creator.departamento;

  openModal(`TAREA #${id}`, `
    <div class="info-row"><span class="info-lbl">ESTADO</span><span class="info-val">${badgeStatus(t.status)}</span></div>
    <div class="info-row">
      <span class="info-lbl">CREADOR</span>
      <span class="info-val" style="color:var(--text-bright)">
        ${esc(r.data.creador_nombre||'—')}
        ${creator?.departamento ? deptBadgeHtml(creator.departamento,'margin-left:6px') : ''}
      </span>
    </div>
    <div class="info-row">
      <span class="info-lbl">ASIGNADO A</span>
      <span class="info-val" style="color:var(--text-bright)">
        ${esc(r.data.asignado_nombre||'—')}
        ${assignee?.departamento ? deptBadgeHtml(assignee.departamento,'margin-left:6px') : ''}
        ${isCross ? '<span class="badge badge-crossdept" style="margin-left:6px">⇄ CROSS-DEPT</span>' : ''}
      </span>
    </div>
    <div class="info-row"><span class="info-lbl">TIPO</span><span class="info-val">${t.parent_task_id ? `Subtarea de #${t.parent_task_id}` : 'Tarea raíz (legacy)'}</span></div>
    <div class="info-row"><span class="info-lbl">ACCIONABLE</span><span class="info-val">${r.data.es_accionable_ahora ? '✓ SÍ' : '✗ No (bloqueada)'}</span></div>
    <div class="info-row" style="align-items:flex-start"><span class="info-lbl">DESCRIPCIÓN</span><span class="info-val">${esc(t.description)}</span></div>
    ${sub && sub.total > 0 ? `<div class="info-row"><span class="info-lbl">SUBTAREAS</span><span class="info-val">${sub.completadas}/${sub.total} completadas${sub.todas_completadas?' — <span style="color:var(--primary)">TODAS DONE</span>':''}</span></div>` : ''}
    <hr class="div">
    <div style="display:flex;gap:8px;margin-bottom:12px">
      <button class="btn btn-secondary btn-sm" onclick="loadTaskContext(${id})">▶ VER CONTEXTO COMPLETO</button>
    </div>
    ${ctx.length > 0 ? `
    <div style="font-family:var(--font-px);font-size:6px;color:var(--text-muted);margin-bottom:8px">CONTEXTO RECIENTE</div>
    <div class="ctx-timeline">
      ${ctx.map(c => `<div class="ctx-entry">
        <div class="ctx-agent">${esc(c.agente)}</div>
        <div class="ctx-time">${fmtDate(c.created_at)}</div>
        <div class="ctx-text">${esc(c.content)}</div>
      </div>`).join('')}
    </div>` : '<div style="font-size:11px;color:var(--text-muted)">Sin contexto reciente</div>'}
  `);
}

async function loadTaskContext(id) {
  const r = await apiFetch('GET', `/task/${id}/context`);
  if (!r.ok) { notify('No se pudo cargar el contexto', 'err'); return; }
  const entries = r.data.contexto || r.data.entradas || r.data || [];
  const arr = Array.isArray(entries) ? entries : [];
  openModal(`CONTEXTO COMPLETO — TAREA #${id}`, `
    <div style="font-size:11px;color:var(--text-muted);margin-bottom:14px">${arr.length} entrada(s) en el historial</div>
    ${arr.length === 0
      ? '<div class="empty-state" style="padding:20px;font-size:7px">SIN ENTRADAS DE CONTEXTO</div>'
      : `<div class="ctx-timeline">
          ${arr.map(c => `<div class="ctx-entry">
            <div class="ctx-agent">${esc(c.agente||c.agent_name||'?')}</div>
            <div class="ctx-time">${fmtDate(c.created_at)}</div>
            <div class="ctx-text">${esc(c.content)}</div>
          </div>`).join('')}
        </div>`}
    <hr class="div">
    <button class="btn btn-secondary btn-sm" onclick="showTaskModal(${id})">← VOLVER A TAREA</button>
  `);
}

function showAgentModal(agentId) {
  const agent = S.agents.find(a => a.id === agentId);
  if (!agent) return;
  const idx   = S.agents.findIndex(a => a.id === agentId);
  const color = agentColor(idx);
  const dc    = agent.departamento ? window.deptColor(agent.departamento) : color;
  const tasks = S.agentTaskMap[agentId] || [];

  openModal(`▮ ${agent.name.toUpperCase()}`, `
    <div class="info-row"><span class="info-lbl">ID</span><span class="info-val">${agent.id}</span></div>
    <div class="info-row"><span class="info-lbl">ROL</span><span class="info-val">${esc(agent.description||'Sin descripción')}</span></div>
    <div class="info-row"><span class="info-lbl">DEPARTAMENTO</span>
      <span class="info-val">${agent.departamento ? `<span style="color:${dc};font-family:var(--font-px);font-size:8px">${esc(agent.departamento)}</span>` : '<span style="color:var(--text-muted)">—</span>'}</span>
    </div>
    <div class="info-row"><span class="info-lbl">TAREAS</span><span class="info-val">${tasks.length} en cola</span></div>
    <hr class="div">
    ${tasks.length === 0
      ? '<div class="empty-state" style="padding:16px;font-size:7px">AGENTE INACTIVO<br><small style="font-size:6px">Sin tareas pendientes</small></div>'
      : tasks.map(t => `
          <div style="border:1px solid var(--border);border-left:2px solid ${t.status==='in_progress'?'var(--accent)':'var(--warn)'};padding:12px;margin-bottom:8px">
            <div style="display:flex;justify-content:space-between;align-items:flex-start;margin-bottom:6px">
              <span style="font-family:var(--font-px);font-size:7px;color:var(--primary)">TAREA #${t.id}</span>
              ${badgeStatus(t.status)}
            </div>
            <div style="font-size:12px;color:var(--text);line-height:1.5">${esc(t.description)}</div>
            ${t.creador_nombre ? `<div style="font-size:10px;color:var(--text-muted);margin-top:4px">← Delegada por: ${esc(t.creador_nombre)}</div>` : ''}
            <div style="margin-top:8px">
              <button class="btn btn-secondary btn-sm" onclick="showTaskModal(${t.id})">VER DETALLE</button>
            </div>
          </div>`).join('')}
    <hr class="div">
    <button class="btn btn-secondary btn-sm" onclick="showAgentTaskMap(${agentId})">◈ MAPA DE TAREAS</button>
  `);
}

async function pageReports(container) {
  container.innerHTML = `
    <div class="page-header">
      <div>
        <div class="page-title">> REPORTES</div>
        <div class="page-sub">Reportes finales de tareas raíz (legacy) completadas — organizados por departamento</div>
      </div>
      <button class="btn btn-primary" onclick="loadAllReports()">↻ CARGAR TODOS</button>
    </div>
    <div class="info-box" style="margin-bottom:20px">
      <strong>¿Qué es un reporte?</strong> Reflexión final escrita por el agente al completar una
      <span class="badge badge-legacy">TAREA RAÍZ</span>. Documenta la petición, las decisiones y el resultado.
      El botón <strong>↻ CARGAR TODOS</strong> requiere el endpoint <code>GET /reports</code> en el servidor.
    </div>
    <div class="filter-bar">
      <div class="filter-group" style="flex:1;min-width:130px">
        <label class="filter-label">DEPARTAMENTO</label>
        <select class="filter-select" id="rf-dept" onchange="applyReportFilters()">
          <option value="">Todos</option>
          ${[...new Set(S.agents.map(a => a.departamento).filter(Boolean))].map(d => `<option value="${esc(d)}">${esc(d)}</option>`).join('')}
        </select>
      </div>
      <div class="filter-group" style="flex:1;min-width:120px">
        <label class="filter-label">AGENTE</label>
        <select class="filter-select" id="rf-agent" onchange="applyReportFilters()">
          <option value="">Todos</option>
          ${S.agents.map(a => `<option value="${a.id}">${esc(a.name)}</option>`).join('')}
        </select>
      </div>
      <div class="filter-group" style="flex:2;min-width:150px">
        <label class="filter-label">BUSCAR TEXTO</label>
        <input class="filter-input" id="rf-text" placeholder="Buscar en contenido del reporte..." oninput="applyReportFilters()">
      </div>
      <div class="filter-group" style="min-width:110px">
        <label class="filter-label">ID TAREA</label>
        <div style="display:flex;gap:6px">
          <input class="filter-input" id="rep-id" type="number" placeholder="ej. 10" style="width:80px" onkeydown="if(event.key==='Enter')loadSingleReport()">
          <button class="btn btn-secondary btn-sm" onclick="loadSingleReport()">IR</button>
        </div>
      </div>
      <span class="filter-count" id="rf-count">—</span>
    </div>
    <div id="report-result">
      ${_renderCachedReports()}
    </div>`;
}

function _renderCachedReports() {
  if (S.reportCache.length === 0) {
    return '<div class="empty-state">HAGA CLIC EN "↻ CARGAR TODOS" O BUSQUE POR ID</div>';
  }
  const grouped = {};
  S.reportCache.forEach(rep => {
    const key = rep.agente_departamento || '__none__';
    if (!grouped[key]) grouped[key] = [];
    grouped[key].push(rep);
  });
  return Object.entries(grouped).map(([key, reps]) => {
    const isDept = key !== '__none__';
    const dc = isDept ? window.deptColor(key) : 'var(--text-muted)';
    return `
      <div class="reports-dept-group">
        <div class="reports-dept-title" style="border-color:${dc}; color:${dc}">
          ${isDept ? esc(key) : 'SIN DEPARTAMENTO'}
          <span class="count">${reps.length} reporte(s)</span>
        </div>
        ${reps.map(rep => renderReportCard(rep)).join('')}
      </div>`;
  }).join('');
}

function renderReportCard(rep) {
  return `
    <div class="report-card">
      <div style="display:flex;justify-content:space-between;align-items:flex-start;margin-bottom:10px">
        <div>
          <div class="report-id">TAREA #${rep.task_id}</div>
          ${rep.task_description ? `<div style="font-size:12px;color:var(--text);margin-top:4px">${esc(rep.task_description)}</div>` : ''}
        </div>
        <span class="badge badge-done">DONE</span>
      </div>
      <div class="report-meta">
        Escrito por: <strong style="color:var(--text)">${esc(rep.agente||'—')}</strong>
        ${rep.agente_departamento ? '· ' + deptBadgeHtml(rep.agente_departamento) : ''}
        · ${fmtDate(rep.created_at)}
      </div>
      <div class="report-body">${esc(rep.content)}</div>
    </div>`;
}

async function loadAllReports() {
  const res = document.getElementById('report-result');
  if (!res) return;
  res.innerHTML = '<div class="loading">▌ CARGANDO TODOS LOS REPORTES</div>';
  const r = await apiFetch('GET', '/reports');
  if (r.ok && r.data.reportes) {
    S.reportCache = r.data.reportes;
    const countEl = document.getElementById('rf-count');
    if (countEl) countEl.textContent = `${S.reportCache.length} reporte(s)`;
    res.innerHTML = _renderCachedReports();
    notify(`${r.data.total || r.data.reportes.length} reporte(s) cargados`);
  } else if (r.status === 404 || !r.ok) {
    res.innerHTML = `
      <div class="err-state" style="margin-bottom:16px">
        ENDPOINT <code>GET /reports</code> NO DISPONIBLE AÚN<br>
        <span style="font-size:6px;margin-top:8px;display:block">Ver SERVIDOR_V2/CAMBIOS_BBDD.md para implementarlo</span>
      </div>
      ${_renderCachedReports()}`;
    notify('Endpoint GET /reports no implementado — usa el buscador por ID', 'warn');
  } else {
    res.innerHTML = `<div class="err-state">Error: ${esc(r.data?.error || r.error || 'desconocido')}</div>`;
  }
}

async function loadSingleReport() {
  const id  = document.getElementById('rep-id')?.value?.trim();
  if (!id) { notify('Introduce un ID de tarea', 'warn'); return; }
  const res = document.getElementById('report-result');
  res.innerHTML = '<div class="loading">▌ BUSCANDO</div>';
  const [tr, rr] = await Promise.all([
    apiFetch('GET', `/task/${id}`),
    apiFetch('GET', `/task/${id}/report`),
  ]);
  if (!tr.ok) { res.innerHTML = `<div class="err-state">TAREA #${id} NO ENCONTRADA</div>`; return; }
  const t   = tr.data.tarea;
  const rep = rr.ok && rr.data.tiene_reporte ? rr.data.reporte : null;
  if (rep) {
    const assignee = S.agents.find(a => a.name === rr.data.reporte.agente);
    const entry = {
      task_id: t.id,
      task_description: t.description,
      agent_id: rep.agent_id,
      agente: rep.agente,
      agente_departamento: assignee?.departamento || null,
      content: rep.content,
      created_at: rep.created_at,
    };
    if (!S.reportCache.find(c => c.task_id === t.id)) S.reportCache.push(entry);
    res.innerHTML = renderReportCard(entry) + (S.reportCache.length > 1 ? `<hr class="div"><div class="reports-dept-title" style="border-color:var(--text-muted);color:var(--text-muted);font-size:7px">CACHÉ LOCAL (${S.reportCache.length})</div>` + S.reportCache.filter(c=>c.task_id!==t.id).map(renderReportCard).join('') : '');
  } else {
    const entry = {
      task_id: t.id,
      task_description: t.description,
      agente: tr.data.asignado_nombre || '—',
      agente_departamento: S.agents.find(a=>a.name===tr.data.asignado_nombre)?.departamento||null,
      content: null,
      created_at: null,
    };
    res.innerHTML = `<div class="report-card">
      <div class="report-id">TAREA #${t.id}</div>
      <div style="font-size:12px;color:var(--text);margin-bottom:12px">${esc(t.description)}</div>
      ${badgeStatus(t.status)}
      <div class="no-report-msg" style="margin-top:12px">
        ${t.status==='done' ? 'SIN REPORTE — La tarea fue completada pero no es legacy o no generó reporte.' : 'TAREA AÚN ACTIVA — El reporte aparecerá cuando el agente la complete.'}
      </div>
    </div>`;
  }
}

function applyReportFilters() {
  const dept    = document.getElementById('rf-dept')?.value  || '';
  const agentId = document.getElementById('rf-agent')?.value ? parseInt(document.getElementById('rf-agent').value) : null;
  const text    = (document.getElementById('rf-text')?.value || '').trim().toLowerCase();

  const filtered = S.reportCache.filter(r => {
    if (dept    && r.agente_departamento !== dept)          return false;
    if (agentId && r.agent_id !== agentId)                  return false;
    if (text    && !r.content?.toLowerCase().includes(text)
                && !r.task_description?.toLowerCase().includes(text)) return false;
    return true;
  });

  const resEl   = document.getElementById('report-result');
  const countEl = document.getElementById('rf-count');
  if (countEl) countEl.textContent = `${filtered.length} reporte(s)`;
  if (!resEl) return;
  if (filtered.length === 0) { resEl.innerHTML = '<div class="empty-state">SIN RESULTADOS PARA ESTE FILTRO</div>'; return; }

  const grouped = {};
  filtered.forEach(rep => {
    const key = rep.agente_departamento || '__none__';
    if (!grouped[key]) grouped[key] = [];
    grouped[key].push(rep);
  });
  resEl.innerHTML = Object.entries(grouped).map(([key, reps]) => {
    const isDept = key !== '__none__';
    const dc = isDept ? window.deptColor(key) : 'var(--text-muted)';
    return `
      <div class="reports-dept-group">
        <div class="reports-dept-title" style="border-color:${dc};color:${dc}">
          ${isDept ? esc(key) : 'SIN DEPARTAMENTO'}
          <span class="count">${reps.length} reporte(s)</span>
        </div>
        ${reps.map(rep => renderReportCard(rep)).join('')}
      </div>`;
  }).join('');
}

function togglePanel(id) { document.getElementById(id)?.classList.toggle('open'); }

async function showAgentTaskMap(agentId) {
  const agent = S.agents.find(a => a.id === agentId);
  if (!agent) return;
  const idx = S.agents.findIndex(a => a.id === agentId);
  const dc  = agent.departamento ? window.deptColor(agent.departamento) : agentColor(idx);

  openModal(`◈ MAPA — ${agent.name.toUpperCase()}`, '<div class="loading">▌ CARGANDO</div>');

  const r = await apiFetch('GET', `/agent/${agentId}/tasks/history?limit=20`);
  const activeTasks = S.agentTaskMap[agentId] || [];

  let histTasks  = [];
  let endpointOk = false;
  if (r.ok && (r.data.tareas || r.data.tasks)) {
    histTasks  = r.data.tareas || r.data.tasks || [];
    endpointOk = true;
  }

  const allForMap = endpointOk ? histTasks : activeTasks;
  const MAX       = 20;

  const renderNode = (t) => {
    const st  = t.status || 'pending';
    const sub = (t.parent_task_id || t.es_subtarea) ? `<div class="task-node-sub">↳ SUBTAREA de #${t.parent_task_id||'?'}</div>` : '';
    const date = t.completed_at ? fmtDate(t.completed_at) : (t.created_at ? fmtDate(t.created_at) : '');
    return `
      <div class="task-node ${st}" onclick="showTaskModal(${t.id})" title="${esc(t.description)}">
        <div class="task-node-corner"></div>
        <div class="task-node-id">#${t.id}</div>
        <div class="task-node-desc">${esc(t.description)}</div>
        ${sub}
        <div class="task-node-meta">
          ${badgeStatus(st)}
          <span style="font-size:9px;color:var(--text-muted)">${date}</span>
        </div>
      </div>`;
  };

  const pendingMsg = `
    <div class="task-map-pending">
      ENDPOINT <code>GET /agent/${agentId}/tasks/history</code> AÚN NO IMPLEMENTADO<br>
      <span style="font-size:5px">Ver SERVIDOR_V2/ENDPOINTS-V2.md · Mostrando solo tareas activas</span>
    </div>`;

  openModal(`◈ MAPA — ${agent.name.toUpperCase()}`, `
    <div style="margin-bottom:14px">
      <div class="info-row">
        <span class="info-lbl">AGENTE</span>
        <span class="info-val" style="color:${dc};font-family:var(--font-px);font-size:8px">${esc(agent.name)}</span>
      </div>
      ${agent.departamento ? `<div class="info-row"><span class="info-lbl">DEPT</span><span class="info-val">${deptBadgeHtml(agent.departamento)}</span></div>` : ''}
    </div>
    ${!endpointOk ? pendingMsg : ''}
    <div style="font-family:var(--font-px);font-size:6px;color:var(--text-muted);margin-bottom:10px">
      ${endpointOk ? `ÚLTIMAS ${Math.min(allForMap.length, MAX)} TAREAS` : `TAREAS ACTIVAS (${activeTasks.length})`}
    </div>
    ${allForMap.length === 0
      ? '<div class="empty-state" style="padding:20px;font-size:6px">SIN TAREAS</div>'
      : `<div class="task-map-grid">${allForMap.slice(0, MAX).map(renderNode).join('')}</div>`}
    <hr class="div">
    <button class="btn btn-secondary btn-sm" onclick="showAgentModal(${agentId})">← VOLVER AL AGENTE</button>
  `);
}
