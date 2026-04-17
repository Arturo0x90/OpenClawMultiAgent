// Unique colour per agent (cycled by index).
window.AGENT_COLORS = [
  '#4ade80',
  '#818cf8',
  '#fb923c',
  '#38bdf8',
  '#f87171',
  '#facc15',
  '#e879f9',
  '#34d399',
  '#a78bfa',
  '#f472b6',
];

// Distinct colours for departments (hashed by name).
window.DEPT_PALETTE = [
  '#4ade80', '#e879f9', '#fbbf24', '#38bdf8',
  '#f87171', '#a3e635', '#fb923c', '#818cf8',
  '#34d399', '#f472b6',
];

window.deptColor = function(deptName) {
  if (!deptName) return '#64748b';
  let hash = 0;
  for (const c of String(deptName)) hash = (hash * 31 + c.charCodeAt(0)) & 0x7fffffff;
  return window.DEPT_PALETTE[hash % window.DEPT_PALETTE.length];
};

// Sprite pixel codes: 0=transparent S=skin E=eye M=mouth B=body (agent colour) L=leg F=foot.
const SPRITE_IDLE = [
  [0, 0, 0,'S','S', 0, 0, 0],
  [0, 0,'S','S','S','S', 0, 0],
  [0, 0,'S','E','S','E', 0, 0],
  [0, 0,'S','S','S','S', 0, 0],
  [0, 0,'S','M','M','S', 0, 0],
  [0, 0, 0,'S','S', 0, 0, 0],
  [0,'B','B','B','B','B','B', 0],
  ['B','B','B','B','B','B','B','B'],
  ['B','B','B','B','B','B','B','B'],
  [0,'B','B','B','B','B','B', 0],
  [0, 0,'L', 0, 0,'L', 0, 0],
  [0, 0,'L', 0, 0,'L', 0, 0],
  [0,'F','F', 0, 0,'F','F', 0],
];

const SPRITE_TYPE = [
  [0, 0, 0,'S','S', 0, 0, 0],
  [0, 0,'S','S','S','S', 0, 0],
  [0, 0,'S','E','S','E', 0, 0],
  [0, 0,'S','S','S','S', 0, 0],
  [0, 0,'S','M','M','S', 0, 0],
  [0, 0, 0,'S','S', 0, 0, 0],
  [0,'B','B','B','B','B','B', 0],
  ['B','B','B','B','B','B','B','B'],
  ['B','B','B','B','B','B','B','B'],
  [0,'B','B','B','B','B','B', 0],
  [0, 0,'L', 0, 0,'L', 0, 0],
  [0,'L','L', 0, 0,'L','L', 0],
  [0,'F','F', 0, 0,'F','F', 0],
];

const DESK = [
  [0,'D','D','D','D','D','D','D','D','D','D','D','D', 0],
  ['D','D','P','P','P','P','P','P','P','P','P','P','D','D'],
  ['D','D','P','G','G','G','G','G','G','G','G','P','D','D'],
  ['D','D','D','D','D','D','D','D','D','D','D','D','D','D'],
  ['D','D','D','D','D','D','D','D','D','D','D','D','D','D'],
  [0, 0,'D', 0, 0, 0, 0, 0, 0, 0, 0,'D', 0, 0],
  [0, 0,'D', 0, 0, 0, 0, 0, 0, 0, 0,'D', 0, 0],
];

const MEETING_TABLE = [
  [0,'T','T','T','T','T','T','T','T','T','T','T','T','T','T','T','T', 0],
  ['T','T','T','T','T','T','T','T','T','T','T','T','T','T','T','T','T','T'],
  ['T','T','T','T','T','T','T','T','T','T','T','T','T','T','T','T','T','T'],
  ['T','T','T','T','T','T','T','T','T','T','T','T','T','T','T','T','T','T'],
  [0,'T','T','T','T','T','T','T','T','T','T','T','T','T','T','T','T', 0],
  [0, 0, 0, 0,'T', 0, 0, 0, 0, 0, 0, 0, 0,'T', 0, 0, 0, 0],
  [0, 0, 0, 0,'T', 0, 0, 0, 0, 0, 0, 0, 0,'T', 0, 0, 0, 0],
];

function shadeHex(hex, amount) {
  const n = parseInt(hex.replace('#',''), 16);
  const r = Math.min(255, Math.max(0, (n >> 16) + amount));
  const g = Math.min(255, Math.max(0, ((n >> 8) & 0xff) + amount));
  const b = Math.min(255, Math.max(0, (n & 0xff) + amount));
  return `rgb(${r},${g},${b})`;
}

class PixelFloor {
  constructor(canvasEl, isMini = false) {
    this.canvas = canvasEl;
    this.ctx    = canvasEl.getContext('2d');
    this.isMini = isMini;
    this.S      = isMini ? 3 : 4;
    this.DESK_W = 14;
    this.DESK_H = 7;
    this.MT_W   = 18;
    this.MT_H   = 7;
    this.SPR_W  = 8;
    this.SPR_H  = 13;
    this.COLS   = isMini ? 8 : 3;
    this.PAD_X  = isMini ? 6 : 20;
    this.PAD_Y  = isMini ? 5 : 18;
    this.GAP_X  = isMini ? 8 : 36;
    this.GAP_Y  = isMini ? 6 : 50;

    this.agents       = [];
    this.agentTaskMap = {};
    this.agentStates  = {};
    this.deptLayouts  = {};
    this.particles    = [];
    this.clickCb      = null;
    this._raf         = null;
    this._lastTime    = 0;

    canvasEl.addEventListener('click', e => this._onClick(e));
  }

  update(agents, agentTaskMap) {
    const prev      = this.agentTaskMap;
    this.agents     = agents;
    this.agentTaskMap = agentTaskMap;

    this._calcLayout(agents);

    agents.forEach((agent, idx) => {
      const color  = window.AGENT_COLORS[idx % window.AGENT_COLORS.length];
      const tasks  = agentTaskMap[agent.id] || [];
      const status = tasks.some(t => t.status === 'in_progress') ? 'working' :
                     tasks.some(t => t.status === 'pending')     ? 'pending'  : 'idle';

      if (!this.agentStates[agent.id]) {
        this.agentStates[agent.id] = {
          color, status, idx,
          idleT: Math.random() * Math.PI * 2,
          typingT: 0, typingF: 0,
          bounceT: -1, sparkleT: -1,
          _hitX: 0, _hitY: 0,
        };
      } else {
        const st = this.agentStates[agent.id];
        st.color = color;
        st.idx   = idx;

        const prevTasks = prev[agent.id] || [];
        if (tasks.length > prevTasks.length) {
          st.bounceT  = 0;
          st.sparkleT = 0;
        }

        // Delegation animation: new task in another agent's queue where this agent is the creator.
        agents.forEach((other) => {
          if (other.id === agent.id) return;
          const prevOther = prev[other.id] || [];
          const currOther = agentTaskMap[other.id] || [];
          const newForOther = currOther.filter(t => !prevOther.find(p => p.id === t.id) && t.creador_nombre === agent.name);
          if (newForOther.length > 0) this._addParticle(idx, agents.findIndex(a => a.id === other.id), color);
        });

        st.status = status;
      }
    });
  }

  start() {
    if (this._raf) return;
    const loop = ts => {
      const dt = Math.min(ts - this._lastTime, 60);
      this._lastTime = ts;
      this._tick(dt);
      this._render();
      this._raf = requestAnimationFrame(loop);
    };
    this._raf = requestAnimationFrame(loop);
  }

  stop() {
    if (this._raf) { cancelAnimationFrame(this._raf); this._raf = null; }
  }

  onAgentClick(cb) { this.clickCb = cb; }

  _calcLayout(agents) {
    if (this.isMini) {
      this._agentPositions = {};
      agents.forEach((a, i) => {
        const S = this.S;
        const dw = this.DESK_W * S + this.GAP_X;
        this._agentPositions[a.id] = {
          deskX: this.PAD_X + i * dw,
          deskY: this.PAD_Y + this.SPR_H * S,
          deptColor: a.departamento ? window.deptColor(a.departamento) : '#444',
        };
      });
      return;
    }

    const groups = {};
    agents.forEach((a, idx) => {
      const dept = a.departamento || '__none__';
      if (!groups[dept]) groups[dept] = [];
      groups[dept].push({ agent: a, idx });
    });

    const S       = this.S;
    const deskW   = this.DESK_W * S;
    const deskH   = this.DESK_H * S;
    const sprH    = this.SPR_H * S;
    const mtW     = this.MT_W * S;
    const mtH     = this.MT_H * S;
    const slotW   = deskW + this.GAP_X;
    const rowH    = sprH + deskH + this.GAP_Y;

    this._agentPositions = {};
    this.deptLayouts     = {};

    let curY = this.PAD_Y;

    Object.entries(groups).forEach(([dept, items]) => {
      const dc = dept === '__none__' ? '#3a3a5a' : window.deptColor(dept);

      // Meeting table only makes sense when the department has 2+ agents.
      const hasMT   = !this.isMini && items.length >= 2;
      const mtSlots = hasMT ? 1 : 0;

      // Layout: left half of agents | meeting table | right half of agents.
      const halfL = Math.floor(items.length / 2);
      const halfR = items.length - halfL;
      const totalCols = halfL + mtSlots + halfR;

      const groupW = totalCols * slotW - this.GAP_X;
      const labelH = 22;

      this.deptLayouts[dept] = { x: this.PAD_X, y: curY, w: groupW + this.PAD_X, h: rowH, color: dc, name: dept };

      let col = 0;
      items.slice(0, halfL).forEach(({ agent }) => {
        this._agentPositions[agent.id] = {
          deskX: this.PAD_X + col * slotW,
          deskY: curY + labelH + sprH,
          deptColor: dc,
        };
        col++;
      });

      if (hasMT) {
        const mtX = this.PAD_X + col * slotW - Math.floor((mtW - deskW) / 2);
        const mtY = curY + labelH + sprH;
        this.deptLayouts[dept].mtX = mtX;
        this.deptLayouts[dept].mtY = mtY;
        col++;
      }

      items.slice(halfL).forEach(({ agent }) => {
        this._agentPositions[agent.id] = {
          deskX: this.PAD_X + col * slotW,
          deskY: curY + labelH + sprH,
          deptColor: dc,
        };
        col++;
      });

      curY += labelH + rowH;
    });
  }

  _getPos(agentId) {
    return this._agentPositions?.[agentId] || { deskX: 0, deskY: 40, deptColor: '#333' };
  }

  _tick(dt) {
    Object.values(this.agentStates).forEach(s => {
      s.idleT += dt * 0.0018;
      if (s.status === 'working') {
        s.typingT += dt;
        if (s.typingT > 280) { s.typingT = 0; s.typingF = (s.typingF + 1) % 3; }
      }
      if (s.bounceT >= 0) { s.bounceT += dt * 0.014; if (s.bounceT > Math.PI * 2) s.bounceT = -1; }
      if (s.sparkleT >= 0) { s.sparkleT += dt * 0.02; if (s.sparkleT > 1) s.sparkleT = -1; }
    });
    this.particles = this.particles.filter(p => { p.t += dt * 0.0015; return p.t < 1; });
  }

  _render() {
    const ctx = this.ctx;
    const W   = this.canvas.width;
    const H   = this.canvas.height;

    ctx.fillStyle = '#06060f';
    ctx.fillRect(0, 0, W, H);
    this._drawGrid(W, H);

    if (!this.isMini) {
      Object.values(this.deptLayouts).forEach(dl => this._drawDeptBg(dl));
    }

    this.agents.forEach((agent, idx) => {
      const pos = this._getPos(agent.id);
      const st  = this.agentStates[agent.id];
      if (!pos) return;

      this._drawDesk(pos.deskX, pos.deskY, st?.status || 'idle', pos.deptColor);

      const S  = this.S;
      const ax = pos.deskX + Math.floor((this.DESK_W * S - this.SPR_W * S) / 2);
      const ay_base = pos.deskY - this.SPR_H * S - S;

      if (st) {
        const bounceY = st.bounceT >= 0 ? Math.round(-Math.abs(Math.sin(st.bounceT)) * 4 * S) : 0;
        const bobY    = Math.round(Math.sin(st.idleT) * S * 0.5);
        const fy      = ay_base + bounceY + bobY;

        this._drawAgent(ax, fy, st.color, st.status, st.typingF);
        this._drawStatusDot(ax + this.SPR_W * S / 2, fy - S * 2, st.status);
        if (st.sparkleT >= 0) this._drawSparkle(ax + this.SPR_W * S / 2, fy + this.SPR_H * S / 2, st.sparkleT, st.color);

        st._hitX = ax;
        st._hitY = ay_base;
      }

      if (!this.isMini && st) {
        ctx.save();
        ctx.font = `${this.S * 2}px "Press Start 2P", monospace`;
        ctx.fillStyle = st.color;
        ctx.globalAlpha = .7;
        ctx.fillText(agent.name.slice(0, 6), pos.deskX, pos.deskY + this.DESK_H * this.S + this.S * 3);
        ctx.restore();
      }
    });

    if (!this.isMini) {
      Object.values(this.deptLayouts).forEach(dl => {
        if (dl.mtX !== undefined) this._drawMeetingTable(dl.mtX, dl.mtY, dl.color);
      });
    }

    this.particles.forEach(p => this._drawParticle(p));
  }

  _drawGrid(W, H) {
    const ctx = this.ctx;
    const gs  = 8 * this.S;
    ctx.strokeStyle = 'rgba(100,116,139,0.04)';
    ctx.lineWidth   = 1;
    for (let x = 0; x < W; x += gs) { ctx.beginPath(); ctx.moveTo(x,0); ctx.lineTo(x,H); ctx.stroke(); }
    for (let y = 0; y < H; y += gs) { ctx.beginPath(); ctx.moveTo(0,y); ctx.lineTo(W,y); ctx.stroke(); }
  }

  _drawDeptBg(dl) {
    if (dl.name === '__none__') return;
    const ctx = this.ctx;
    const S   = this.S;
    ctx.save();
    ctx.fillStyle   = dl.color;
    ctx.globalAlpha = 0.05;
    ctx.fillRect(dl.x - 8, dl.y - 2, dl.w + 16, dl.h);
    ctx.globalAlpha = 0.25;
    ctx.strokeStyle = dl.color;
    ctx.lineWidth   = 1;
    ctx.strokeRect(dl.x - 8, dl.y - 2, dl.w + 16, dl.h);
    ctx.globalAlpha = 1;

    ctx.font        = `${S * 2}px "Press Start 2P", monospace`;
    ctx.fillStyle   = dl.color;
    ctx.globalAlpha = 0.85;
    ctx.fillText(dl.name.slice(0, 12).toUpperCase(), dl.x - 6, dl.y + S * 3);
    ctx.restore();
  }

  _drawDesk(x, y, status, deptColor) {
    const ctx = this.ctx;
    const S   = this.S;
    const deskBase  = '#16163a';
    const deskEdge  = '#20204a';
    const screenOff = '#0a0a1a';
    const screenOn  = status === 'working' ? '#003322' : status === 'pending' ? '#1a0e00' : screenOff;
    const glowCol   = status === 'working' ? '#4ade80' : status === 'pending' ? '#fbbf24' : null;
    const cm        = { D: deskBase, P: deskEdge, G: screenOn };

    DESK.forEach((row, ry) => {
      row.forEach((c, cx) => {
        if (!c || c === 0) return;
        ctx.fillStyle = cm[c] || deskBase;
        ctx.fillRect(x + cx * S, y + ry * S, S, S);
      });
    });

    if (deptColor) {
      ctx.fillStyle   = deptColor;
      ctx.globalAlpha = 0.35;
      ctx.fillRect(x, y, S, this.DESK_H * S);
      ctx.globalAlpha = 1;
    }

    if (glowCol) {
      ctx.save();
      ctx.shadowColor  = glowCol;
      ctx.shadowBlur   = status === 'working' ? 10 : 6;
      ctx.fillStyle    = status === 'working' ? 'rgba(74,222,128,.16)' : 'rgba(251,191,36,.12)';
      ctx.fillRect(x + 3 * S, y + S, 8 * S, 2 * S);
      ctx.restore();
      if (status === 'working' && Math.floor(Date.now() / 500) % 2 === 0) {
        ctx.fillStyle = '#4ade80';
        ctx.fillRect(x + 9 * S, y + S + Math.floor(S * .4), S, Math.ceil(S * .6));
      }
    }
  }

  _drawMeetingTable(x, y, color) {
    const ctx  = this.ctx;
    const S    = this.S;
    const base = color ? shadeHex(color, -80) : '#111130';
    const top  = color ? shadeHex(color, -50) : '#1a1a50';
    const cm   = { T: base };

    const offsetY = -Math.floor(S * 1.5);
    MEETING_TABLE.forEach((row, ry) => {
      row.forEach((c, cx) => {
        if (!c || c === 0) return;
        ctx.fillStyle = cm[c];
        ctx.fillRect(x + cx * S, y + ry * S + offsetY, S, S);
      });
    });

    ctx.save();
    ctx.fillStyle   = color || '#333';
    ctx.globalAlpha = 0.25;
    ctx.fillRect(x + S, y + S + offsetY, (this.MT_W - 2) * S, 3 * S);
    ctx.globalAlpha = 1;
    ctx.restore();
  }

  _drawAgent(x, y, color, status, typingF) {
    const ctx  = this.ctx;
    const S    = this.S;
    const skin = '#f5c87a';
    const eye  = '#1a0a00';
    const mth  = '#c45050';
    const leg  = shadeHex(color, -60);
    const foot = '#0e0e1a';
    const cmap = { S: skin, E: eye, M: mth, B: color, L: leg, F: foot };

    const sprite = (status === 'working' && typingF % 2 === 1) ? SPRITE_TYPE : SPRITE_IDLE;
    sprite.forEach((row, ry) =>
      row.forEach((c, cx) => {
        if (!c || c === 0) return;
        ctx.fillStyle = cmap[c] || color;
        ctx.fillRect(x + cx * S, y + ry * S, S, S);
      })
    );

    if (status === 'working') {
      const ph = typingF % 2;
      ctx.fillStyle = color;
      ctx.fillRect(x - S,       y + (7 + ph) * S,     S * 2, S);
      ctx.fillRect(x + 7 * S,   y + (7 + (1-ph)) * S, S * 2, S);
    }
  }

  _drawStatusDot(cx, y, status) {
    if (status === 'idle') return;
    const ctx   = this.ctx;
    const S     = this.S;
    const color = status === 'working' ? '#4ade80' : '#fbbf24';
    if (Math.sin(Date.now() * 0.005) <= 0) return;
    ctx.save();
    ctx.fillStyle   = color;
    ctx.shadowColor = color;
    ctx.shadowBlur  = 5;
    ctx.fillRect(cx - S / 2, y, S, S);
    ctx.restore();
  }

  _drawSparkle(cx, cy, t, color) {
    const ctx = this.ctx;
    const S   = this.S;
    const pts = [[-2,-2],[2,-2],[-2,2],[2,2],[0,-3],[0,3],[-3,0],[3,0]];
    ctx.save();
    ctx.fillStyle   = color;
    ctx.globalAlpha = Math.max(0, 1 - t);
    pts.forEach(([dx, dy]) => ctx.fillRect(
      cx + dx * S * (1 + t * 2) - S/2,
      cy + dy * S * (1 + t * 2) - S/2, S, S
    ));
    ctx.restore();
  }

  _addParticle(fromIdx, toIdx, color) {
    if (fromIdx < 0 || toIdx < 0) return;
    const fp = this._getPos(this.agents[fromIdx]?.id);
    const tp = this._getPos(this.agents[toIdx]?.id);
    if (!fp || !tp) return;
    const S = this.S;
    this.particles.push({
      x0: fp.deskX + this.DESK_W * S / 2, y0: fp.deskY,
      x1: tp.deskX + this.DESK_W * S / 2, y1: tp.deskY,
      color, t: 0,
    });
  }

  _drawParticle(p) {
    const ctx = this.ctx;
    const S   = this.S;
    const t   = p.t;
    const x   = p.x0 + (p.x1 - p.x0) * t;
    const y   = p.y0 + (p.y1 - p.y0) * t - Math.sin(t * Math.PI) * 28;
    const a   = 1 - Math.pow(2 * t - 1, 4);
    ctx.save();
    ctx.globalAlpha  = a;
    ctx.fillStyle    = p.color;
    ctx.shadowColor  = p.color;
    ctx.shadowBlur   = 4;
    ctx.fillRect(x - S, y - S, S * 2, S * 2);
    ctx.fillStyle = '#fff';
    ctx.fillRect(x,       y - S * 2, S, S);
    ctx.fillRect(x - S,   y - S * 3, S * 3, S);
    ctx.restore();
  }

  _onClick(e) {
    if (!this.clickCb) return;
    const rect = this.canvas.getBoundingClientRect();
    const mx = e.clientX - rect.left;
    const my = e.clientY - rect.top;
    const S  = this.S;
    this.agents.forEach(agent => {
      const st = this.agentStates[agent.id];
      if (!st || st._hitX === undefined) return;
      if (mx >= st._hitX && mx <= st._hitX + this.SPR_W * S &&
          my >= st._hitY && my <= st._hitY + this.SPR_H * S) {
        this.clickCb(agent.id);
      }
    });
  }
}

function drawLogoPx(canvasEl) {
  const ctx = canvasEl.getContext('2d');
  const S   = 4;
  const px  = [
    [0,1,1,1,1,1,0],
    [1,2,2,2,2,2,1],
    [1,2,3,2,3,2,1],
    [1,2,2,2,2,2,1],
    [1,2,3,3,3,2,1],
    [1,2,2,2,2,2,1],
    [0,1,1,1,1,1,0],
  ];
  const cm = { 1:'#16a34a', 2:'#052e16', 3:'#4ade80' };
  px.forEach((row, ry) => row.forEach((c, cx) => {
    if (!c) return;
    ctx.fillStyle = cm[c];
    ctx.fillRect(cx * S, ry * S, S, S);
  }));
}

window._initPixelFloor = function(agents, agentTaskMap) {
  const logoCanvas = document.getElementById('logo-canvas');
  if (logoCanvas) drawLogoPx(logoCanvas);

  const miniCanvas = document.getElementById('mini-floor-canvas');
  if (!miniCanvas) return;
  const bar = document.getElementById('mini-floor-bar');
  miniCanvas.width = Math.max(160, (bar ? bar.clientWidth - 170 : 400));
  if (!window._miniFloor) {
    window._miniFloor = new PixelFloor(miniCanvas, true);
    window._miniFloor.start();
  }
  window._miniFloor.update(agents, agentTaskMap);
};

window._updateFloorData = function(agents, agentTaskMap) {
  if (window._miniFloor) window._miniFloor.update(agents, agentTaskMap);
  if (window._fullFloor) window._fullFloor.update(agents, agentTaskMap);
};

window._initFullFloor = function(canvasEl, agents, agentTaskMap, clickCb) {
  if (window._fullFloor) window._fullFloor.stop();
  window._fullFloor = new PixelFloor(canvasEl, false);
  window._fullFloor.onAgentClick(clickCb);
  window._fullFloor.update(agents, agentTaskMap);
  window._fullFloor.start();
};

window._stopFullFloor = function() {
  if (window._fullFloor) { window._fullFloor.stop(); window._fullFloor = null; }
};
