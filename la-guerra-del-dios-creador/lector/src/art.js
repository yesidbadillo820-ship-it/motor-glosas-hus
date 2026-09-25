/* Motor de arte procedural en tinta — La Guerra del Dios Creador.
   Todo se dibuja en canvas: tramas de puntos, siluetas en tinta, efectos
   de manga. Determinista: la misma viñeta siempre produce el mismo dibujo. */
(function (global) {
  'use strict';
  const TAU = Math.PI * 2;

  // ---------------------------------------------------------------- azar
  function hashStr(s) {
    let h = 2166136261 >>> 0;
    for (let i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 16777619); }
    return h >>> 0;
  }
  function makeRng(seed) {
    let a = hashStr(String(seed));
    const r = () => {
      a |= 0; a = (a + 0x6d2b79f5) | 0;
      let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
    r.range = (x, y) => x + (y - x) * r();
    r.int = (x, y) => Math.floor(x + (y - x + 1) * r());
    r.pick = arr => arr[Math.floor(r() * arr.length)];
    r.chance = p => r() < p;
    return r;
  }
  const clamp = (v, a, b) => (v < a ? a : v > b ? b : v);
  const lerp = (a, b, t) => a + (b - a) * t;
  const smooth = t => t * t * (3 - 2 * t);

  function noise1(rng, n) {
    const pts = [];
    for (let i = 0; i <= n + 1; i++) pts.push(rng());
    return x => {
      const t = clamp(x, 0, 1) * n, i = Math.floor(t), f = t - i;
      return lerp(pts[i], pts[i + 1], smooth(f));
    };
  }
  function fbm1(rng, oct) {
    const ns = [];
    for (let o = 0; o < (oct || 4); o++) ns.push(noise1(rng, 3 * (1 << o)));
    return x => {
      let v = 0, amp = 1, tot = 0;
      for (const n of ns) { v += n(x) * amp; tot += amp; amp *= 0.5; }
      return v / tot;
    };
  }

  // ------------------------------------------------------------ primitivas
  function fill(g, c, x, y, w, h) { g.fillStyle = c; g.fillRect(x, y, w, h); }

  // Trama de puntos (screentone). fn(x, y) en píxeles -> 0..1 (1 = lleno).
  // píxeles de lienzo por píxel CSS del lienzo que se está pintando (trama fina en pantallas grandes)
  let DPX = 1;
  function setDensity(canvas) { const cw = canvas.clientWidth || 0; DPX = cw > 0 ? Math.max(1, canvas.width / cw) : 1; }

  function tone(g, x0, y0, W, H, fn, o) {
    o = o || {};
    const s = o.s || Math.max(3, Math.min(4.6 * DPX, Math.min(W, H) / 64));
    const ang = ((o.angle == null ? 45 : o.angle) * Math.PI) / 180;
    const ca = Math.cos(ang), sa = Math.sin(ang);
    const cx = x0 + W / 2, cy = y0 + H / 2;
    const half = Math.hypot(W, H) / 2 + s;
    g.fillStyle = o.color;
    g.beginPath();
    for (let v = -half; v <= half; v += s) {
      for (let u = -half; u <= half; u += s) {
        const x = cx + u * ca - v * sa, y = cy + u * sa + v * ca;
        if (x < x0 - s || y < y0 - s || x > x0 + W + s || y > y0 + H + s) continue;
        let t = fn(x, y);
        if (!(t > 0.02)) continue;
        if (t > 1) t = 1;
        const r = s * 0.5 * Math.sqrt(t) * 1.1;
        g.moveTo(x + r, y);
        g.arc(x, y, r, 0, TAU);
      }
    }
    g.fill();
  }

  // Rayado paralelo dentro del clip actual.
  function hatch(g, x0, y0, W, H, angle, gap, lw, color) {
    const a = (angle * Math.PI) / 180, ca = Math.cos(a), sa = Math.sin(a);
    const cx = x0 + W / 2, cy = y0 + H / 2, half = Math.hypot(W, H) / 2;
    g.strokeStyle = color; g.lineWidth = lw; g.beginPath();
    for (let d = -half; d <= half; d += gap) {
      g.moveTo(cx - ca * half - sa * d, cy - sa * half + ca * d);
      g.lineTo(cx + ca * half - sa * d, cy + sa * half + ca * d);
    }
    g.stroke();
  }

  // Trazo de pincel: un segmento que se afina en las puntas.
  function brush(g, x1, y1, x2, y2, w, color) {
    const dx = x2 - x1, dy = y2 - y1, len = Math.hypot(dx, dy) || 1;
    const nx = (-dy / len) * w * 0.5, ny = (dx / len) * w * 0.5;
    const mx = (x1 + x2) / 2, my = (y1 + y2) / 2;
    g.fillStyle = color; g.beginPath();
    g.moveTo(x1, y1);
    g.quadraticCurveTo(mx + nx, my + ny, x2, y2);
    g.quadraticCurveTo(mx - nx, my - ny, x1, y1);
    g.fill();
  }

  function ridgePath(g, W, baseY, amp, rng, detail, jag) {
    const f = fbm1(rng, detail || 5);
    const steps = 90;
    g.moveTo(-2, baseY);
    for (let i = 0; i <= steps; i++) {
      const x = (i / steps) * (W + 4) - 2;
      let y = baseY - f(i / steps) * amp;
      if (jag) y -= (rng() - 0.5) * jag;
      g.lineTo(x, y);
    }
  }

  function silhouetteRidge(g, W, H, baseY, amp, rng, color, o) {
    o = o || {};
    g.beginPath();
    ridgePath(g, W, baseY, amp, rng, o.detail, o.jag);
    g.lineTo(W + 2, H + 2); g.lineTo(-2, H + 2); g.closePath();
    g.fillStyle = color; g.fill();
  }

  // Grietas ramificadas (random walk).
  function crackLines(g, x, y, len, ang, rng, lw, color, depth) {
    g.strokeStyle = color; g.lineCap = 'round';
    const walk = (x, y, len, ang, lw, d) => {
      let px = x, py = y;
      const n = Math.max(3, Math.floor(len / 14));
      g.lineWidth = lw; g.beginPath(); g.moveTo(px, py);
      for (let i = 0; i < n; i++) {
        ang += rng.range(-0.55, 0.55);
        px += Math.cos(ang) * len / n; py += Math.sin(ang) * len / n;
        g.lineTo(px, py);
        if (d > 0 && rng.chance(0.22)) {
          g.stroke();
          walk(px, py, len * 0.45, ang + rng.range(-1.1, 1.1), lw * 0.6, d - 1);
          g.lineWidth = lw; g.beginPath(); g.moveTo(px, py);
        }
      }
      g.stroke();
    };
    walk(x, y, len, ang, lw, depth == null ? 2 : depth);
  }

  // ------------------------------------------------------------ elementos
  function sky(g, W, H, hy, time, P, rng, o) {
    o = o || {};
    if (time === 'noche' || time === 'interior') {
      fill(g, P.ink, 0, 0, W, H);
      if (time === 'noche') {
        tone(g, 0, 0, W, hy + 4, (x, y) => Math.pow(clamp(y / hy, 0, 1), 2.2) * 0.34, { color: P.paper });
      }
    } else if (time === 'amanecer' || time === 'atardecer') {
      fill(g, P.paper, 0, 0, W, H);
      tone(g, 0, 0, W, hy, (x, y) => lerp(0.66, 0.02, smooth(clamp(y / hy, 0, 1))), { color: P.ink });
      const sx = W * (time === 'amanecer' ? 0.72 : 0.28), sr = Math.min(W, H) * 0.09;
      g.save(); g.globalAlpha = 0.9; g.fillStyle = P.paper;
      g.beginPath(); g.arc(sx, hy - sr * 0.35, sr, 0, TAU); g.fill(); g.restore();
      g.strokeStyle = P.ink; g.lineWidth = Math.max(1, W / 400);
      for (let i = 0; i < 5; i++) {
        const cy = hy * rng.range(0.25, 0.85), cx = rng.range(0, W), cw = rng.range(W * 0.15, W * 0.45);
        brush(g, cx - cw / 2, cy, cx + cw / 2, cy + rng.range(-3, 3), Math.max(2, H / 120), P.paper);
      }
      if (o.accent) {
        g.save(); g.globalAlpha = 0.28; g.fillStyle = P.accent;
        g.fillRect(0, hy * 0.72, W, hy * 0.28); g.restore();
      }
    } else {
      fill(g, P.paper, 0, 0, W, H);
      tone(g, 0, 0, W, hy, (x, y) => lerp(0.26, 0.0, clamp(y / hy, 0, 1)), { color: P.ink });
    }
  }

  function groundTone(g, W, H, hy, P, t0, t1, o) {
    tone(g, 0, hy, W, H - hy, (x, y) => lerp(t0, t1, clamp((y - hy) / (H - hy), 0, 1)), Object.assign({ color: P.ink }, o || {}));
  }

  function cracks(g, W, H, hy, P, rng, n) {
    for (let i = 0; i < n; i++) {
      const x = rng.range(0, W), y = rng.range(hy + (H - hy) * 0.2, H);
      crackLines(g, x, y, rng.range(W * 0.05, W * 0.18), rng.range(0, TAU), rng, Math.max(1, W / 500), P.ink, 1);
    }
  }

  function dunes(g, W, H, hy, P, rng, layers, dark) {
    for (let l = 0; l < layers; l++) {
      const base = hy + (H - hy) * (l / layers) * 0.9 + (H - hy) * 0.05;
      const f = fbm1(rng, 3);
      const amp = (H - hy) * rng.range(0.10, 0.22);
      g.beginPath(); g.moveTo(-2, H + 2);
      const pts = [];
      for (let i = 0; i <= 60; i++) { const x = (i / 60) * (W + 4) - 2; const y = base - f(i / 60) * amp; pts.push([x, y]); g.lineTo(x, y); }
      g.lineTo(W + 2, H + 2); g.closePath();
      g.fillStyle = dark ? P.ink : P.paper; g.fill();
      g.save(); g.clip();
      const shade = dark ? 0 : 0.14 + l * 0.08;
      if (!dark) tone(g, 0, base - amp, W, H - base + amp, (x, y) => shade + ((y - (base - amp)) / (H - base + amp)) * 0.22, { color: P.ink });
      else tone(g, 0, base - amp, W, H - base + amp, (x, y) => 0.08 + l * 0.05, { color: P.paper });
      g.restore();
      g.strokeStyle = dark ? P.paper : P.ink; g.lineWidth = Math.max(1, W / 450);
      g.beginPath(); pts.forEach(([x, y], i) => (i ? g.lineTo(x, y) : g.moveTo(x, y))); g.stroke();
    }
  }

  function monolith(g, x, baseY, w, h, P, rng, lit) {
    const lean = rng.range(-0.08, 0.08) * w;
    g.beginPath();
    g.moveTo(x - w / 2, baseY);
    g.lineTo(x - w / 2 + lean + w * 0.08, baseY - h);
    g.lineTo(x + w / 2 + lean - w * 0.1, baseY - h * rng.range(0.92, 1));
    g.lineTo(x + w / 2, baseY);
    g.closePath();
    g.fillStyle = P.ink; g.fill();
    if (lit) {
      g.save(); g.clip();
      g.strokeStyle = P.paper; g.lineWidth = Math.max(1, w / 9);
      g.beginPath(); g.moveTo(x - w / 2 + w * 0.12, baseY); g.lineTo(x - w / 2 + lean + w * 0.2, baseY - h); g.stroke();
      g.restore();
    }
  }

  function stoneRing(g, W, H, cx, cy, rx, ry, P, rng, o) {
    o = o || {};
    const n = o.n || 20;
    const stones = [];
    for (let i = 0; i < n; i++) {
      const a = (i / n) * TAU + rng.range(-0.05, 0.05);
      stones.push({ a, x: cx + Math.cos(a) * rx, y: cy + Math.sin(a) * ry, depth: Math.sin(a) });
    }
    stones.sort((p, q) => p.depth - q.depth);
    // anillo del suelo
    g.strokeStyle = o.dark ? P.paper : P.ink; g.lineWidth = Math.max(1, W / 380);
    g.globalAlpha = 0.55; g.beginPath(); g.ellipse(cx, cy, rx * 1.04, ry * 1.04, 0, 0, TAU); g.stroke(); g.globalAlpha = 1;
    // círculos rituales
    if (o.circles) {
      for (let i = 0; i < 20; i++) {
        const a = (i / 20) * TAU, rr = 0.62;
        const x = cx + Math.cos(a) * rx * rr, y = cy + Math.sin(a) * ry * rr;
        const cr = rx * 0.07;
        g.save();
        if (o.glow) { g.shadowColor = o.glowColor || P.paper; g.shadowBlur = cr * 1.4; }
        g.strokeStyle = P.paper; g.lineWidth = Math.max(1, W / 420);
        g.beginPath(); g.ellipse(x, y, cr, cr * (ry / rx), 0, 0, TAU); g.stroke();
        g.restore();
      }
    }
    for (const s of stones) {
      const persp = lerp(0.62, 1, (s.depth + 1) / 2);
      monolith(g, s.x, s.y, rx * 0.075 * persp, ry * rng.range(1.0, 1.5) * persp, P, rng, o.dark);
    }
  }

  function smokeColumns(g, W, H, xs, baseY, topY, P, rng) {
    for (const x of xs) {
      const w = W * rng.range(0.012, 0.022);
      const grd = g.createLinearGradient(0, topY, 0, baseY);
      grd.addColorStop(0, 'rgba(255,255,255,0)');
      grd.addColorStop(0.4, 'rgba(245,243,236,0.55)');
      grd.addColorStop(1, 'rgba(245,243,236,0.9)');
      g.fillStyle = grd;
      g.beginPath();
      const sway = rng.range(-W * 0.01, W * 0.01);
      g.moveTo(x - w, baseY);
      g.bezierCurveTo(x - w * 0.6 + sway, lerp(baseY, topY, 0.4), x - w * 1.4 - sway, lerp(baseY, topY, 0.7), x - w * 0.8, topY);
      g.lineTo(x + w * 0.8, topY);
      g.bezierCurveTo(x + w * 1.4 - sway, lerp(baseY, topY, 0.7), x + w * 0.6 + sway, lerp(baseY, topY, 0.4), x + w, baseY);
      g.closePath(); g.fill();
    }
  }

  function flame(g, x, y, s, P, accent) {
    g.save();
    const grd = g.createRadialGradient(x, y - s, 0, x, y - s, s * 5);
    grd.addColorStop(0, accent ? hexA(P.accent, 0.55) : 'rgba(245,243,236,0.5)');
    grd.addColorStop(1, 'rgba(0,0,0,0)');
    g.fillStyle = grd; g.fillRect(x - s * 5, y - s * 6, s * 10, s * 10);
    g.fillStyle = P.paper;
    g.beginPath();
    g.moveTo(x - s * 0.6, y);
    g.quadraticCurveTo(x - s * 0.8, y - s * 1.2, x, y - s * 2.4);
    g.quadraticCurveTo(x + s * 0.8, y - s * 1.2, x + s * 0.6, y);
    g.closePath(); g.fill();
    g.restore();
  }

  function column(g, x, baseY, w, h, P, o) {
    o = o || {};
    const c = o.color || P.paper, ink = o.ink || P.ink;
    g.fillStyle = c;
    g.fillRect(x - w * 0.62, baseY - w * 0.28, w * 1.24, w * 0.28);
    g.fillRect(x - w / 2, baseY - h + w * 0.3, w, h - w * 0.58);
    g.fillRect(x - w * 0.7, baseY - h, w * 1.4, w * 0.3);
    g.strokeStyle = ink; g.lineWidth = Math.max(1, w / 14);
    g.strokeRect(x - w * 0.62, baseY - w * 0.28, w * 1.24, w * 0.28);
    g.strokeRect(x - w / 2, baseY - h + w * 0.3, w, h - w * 0.58);
    g.strokeRect(x - w * 0.7, baseY - h, w * 1.4, w * 0.3);
    const flutes = 4;
    for (let i = 1; i < flutes; i++) {
      const fx = x - w / 2 + (w / flutes) * i;
      g.beginPath(); g.moveTo(fx, baseY - h + w * 0.34); g.lineTo(fx, baseY - w * 0.32); g.stroke();
    }
    if (o.shade) {
      g.save(); g.beginPath(); g.rect(x, baseY - h + w * 0.3, w / 2, h - w * 0.58); g.clip();
      tone(g, x, baseY - h, w / 2, h, () => o.shade, { color: ink, s: Math.max(2.5, w / 6) });
      g.restore();
    }
    if (o.broken) {
      g.fillStyle = o.bg || P.paper;
      g.beginPath(); g.moveTo(x - w, baseY - h * o.broken); g.lineTo(x + w * 0.2, baseY - h * (o.broken + 0.08)); g.lineTo(x + w, baseY - h * (o.broken - 0.05)); g.lineTo(x + w, baseY - h - w); g.lineTo(x - w, baseY - h - w); g.closePath(); g.fill();
    }
  }

  function cloud(g, cx, cy, w, h, P, rng, dark) {
    const n = 7;
    g.save();
    g.beginPath();
    for (let i = 0; i < n; i++) {
      const px = cx + (i / (n - 1) - 0.5) * w;
      const ph = h * (0.5 + Math.sin((i / (n - 1)) * Math.PI) * 0.5) * rng.range(0.8, 1.1);
      g.moveTo(px + ph * 0.55, cy);
      g.arc(px, cy - ph * 0.2, ph * 0.55, 0, TAU);
    }
    g.rect(cx - w / 2, cy - h * 0.1, w, h * 0.35);
    g.fillStyle = dark ? P.ink : P.paper; g.fill();
    g.clip();
    tone(g, cx - w / 2 - h, cy - h, w + 2 * h, h * 1.6, (x, y) => clamp((y - (cy - h * 0.6)) / (h * 1.1), 0, 1) * 0.55, { color: dark ? P.paper : P.ink });
    g.restore();
  }

  function pine(g, x, baseY, h, P, color) {
    const w = h * 0.34;
    g.fillStyle = color || P.ink; g.beginPath();
    const tiers = 4;
    for (let t = 0; t < tiers; t++) {
      const ty = baseY - h * (t / tiers) * 0.85, tw = w * (1 - t / tiers * 0.7);
      g.moveTo(x - tw, ty); g.lineTo(x, ty - h * 0.42); g.lineTo(x + tw, ty);
    }
    g.fill();
    g.fillRect(x - w * 0.06, baseY - h * 0.02, w * 0.12, h * 0.1);
  }

  function stake(g, x, baseY, h, P, rng, color) {
    const lean = rng.range(-0.12, 0.12) * h;
    brush(g, x, baseY, x + lean, baseY - h, Math.max(2, h * 0.035), color || P.ink);
    g.fillStyle = color || P.ink;
    g.beginPath(); g.moveTo(x + lean - h * 0.012, baseY - h * 0.94); g.lineTo(x + lean, baseY - h * 1.04); g.lineTo(x + lean + h * 0.012, baseY - h * 0.94); g.fill();
  }

  function bareTree(g, x, baseY, h, P, rng, color) {
    const c = color || P.ink;
    const branch = (x, y, len, ang, w, d) => {
      const x2 = x + Math.cos(ang) * len, y2 = y + Math.sin(ang) * len;
      brush(g, x, y, x2, y2, w, c);
      if (d > 0) {
        branch(x2, y2, len * 0.68, ang - rng.range(0.25, 0.6), w * 0.62, d - 1);
        branch(x2, y2, len * 0.64, ang + rng.range(0.25, 0.6), w * 0.62, d - 1);
      }
    };
    branch(x, baseY, h * 0.42, -Math.PI / 2 + rng.range(-0.1, 0.1), h * 0.06, 4);
  }

  function waves(g, W, H, top, P, rng, o) {
    o = o || {};
    const rows = o.rows || 9;
    for (let r = 0; r < rows; r++) {
      const y = lerp(top, H, Math.pow(r / rows, 1.4));
      const amp = lerp(H * 0.004, H * (o.storm ? 0.06 : 0.018), r / rows);
      const len = lerp(W * 0.05, W * 0.2, r / rows);
      g.strokeStyle = o.dark ? P.paper : P.ink; g.lineWidth = lerp(0.6, Math.max(1.4, W / 260), r / rows);
      g.beginPath();
      let x = -rng.range(0, len);
      g.moveTo(x, y);
      while (x < W + len) {
        const nx = x + len;
        g.quadraticCurveTo(x + len / 2, y - amp * rng.range(0.6, 1.4), nx, y);
        x = nx;
      }
      g.stroke();
      if (o.storm && r > rows / 2) {
        for (let i = 0; i < 3; i++) {
          const cx = rng.range(0, W), ch = amp * 3;
          g.fillStyle = o.dark ? P.paper : P.ink;
          g.beginPath(); g.moveTo(cx - ch, y); g.quadraticCurveTo(cx, y - ch * 1.8, cx + ch * 1.2, y - ch * 0.6); g.quadraticCurveTo(cx + ch * 0.3, y - ch * 0.8, cx - ch, y); g.fill();
        }
      }
    }
  }

  function ship(g, x, y, s, P, rng, dark) {
    const ink = dark ? P.paper : P.ink;
    g.fillStyle = ink;
    g.beginPath();
    g.moveTo(x - s, y); g.quadraticCurveTo(x, y + s * 0.35, x + s, y);
    g.lineTo(x + s * 0.8, y - s * 0.25); g.lineTo(x - s * 0.85, y - s * 0.25); g.closePath(); g.fill();
    // caparazón de tortuga
    g.beginPath(); g.ellipse(x, y - s * 0.28, s * 0.72, s * 0.22, 0, Math.PI, TAU); g.fill();
    g.strokeStyle = dark ? P.ink : P.paper; g.lineWidth = Math.max(1, s / 18);
    for (let i = -2; i <= 2; i++) { g.beginPath(); g.moveTo(x + i * s * 0.22, y - s * 0.46); g.lineTo(x + i * s * 0.26, y - s * 0.28); g.stroke(); }
    g.strokeStyle = ink; g.lineWidth = Math.max(1, s / 24);
    for (let i = 0; i < 6; i++) { const ox = x - s * 0.7 + i * s * 0.28; g.beginPath(); g.moveTo(ox, y - s * 0.05); g.lineTo(ox - s * 0.12, y + s * 0.2); g.stroke(); }
  }

  function sailShip(g, x, y, s, P, dark) {
    const ink = dark ? P.paper : P.ink;
    g.fillStyle = ink;
    g.beginPath(); g.moveTo(x - s, y); g.lineTo(x + s, y); g.lineTo(x + s * 0.7, y + s * 0.25); g.lineTo(x - s * 0.75, y + s * 0.25); g.closePath(); g.fill();
    g.fillRect(x - s * 0.03, y - s * 1.3, s * 0.06, s * 1.3);
    g.beginPath(); g.moveTo(x + s * 0.05, y - s * 1.2); g.quadraticCurveTo(x + s * 0.9, y - s * 0.7, x + s * 0.05, y - s * 0.15); g.closePath(); g.fill();
  }

  function tent(g, x, baseY, w, h, P, lit) {
    g.fillStyle = P.ink;
    g.beginPath(); g.moveTo(x - w / 2, baseY); g.lineTo(x, baseY - h); g.lineTo(x + w / 2, baseY); g.closePath(); g.fill();
    if (lit) { g.fillStyle = P.paper; g.beginPath(); g.moveTo(x - w * 0.08, baseY); g.lineTo(x, baseY - h * 0.4); g.lineTo(x + w * 0.08, baseY); g.fill(); }
  }

  function wallLine(g, W, baseY, h, P, rng, o) {
    o = o || {};
    const c = o.color || P.ink;
    g.fillStyle = c;
    g.fillRect(-2, baseY - h, W + 4, h + 2);
    const mw = h * 0.35;
    for (let x = -mw; x < W + mw; x += mw * 2) g.fillRect(x, baseY - h - mw * 0.7, mw, mw * 0.7);
    if (o.towers) {
      for (let i = 0; i < o.towers; i++) {
        const tx = W * (i + 0.5) / o.towers + rng.range(-W * 0.05, W * 0.05), tw = h * 0.9, th = h * 1.9;
        g.fillRect(tx - tw / 2, baseY - th, tw, th);
        for (let k = -1; k <= 1; k += 2) g.fillRect(tx + k * tw * 0.28 - tw * 0.12, baseY - th - tw * 0.3, tw * 0.24, tw * 0.3);
        if (o.banners) { g.fillRect(tx - 1, baseY - th - tw * 1.2, 2, tw * 0.9); g.beginPath(); g.moveTo(tx + 1, baseY - th - tw * 1.2); g.lineTo(tx + tw * 0.7, baseY - th - tw * 1.05); g.lineTo(tx + 1, baseY - th - tw * 0.9); g.fill(); }
      }
    }
    if (o.lines) {
      g.strokeStyle = o.lineColor || P.paper; g.lineWidth = 0.7; g.globalAlpha = 0.35;
      for (let yy = baseY - h + 6; yy < baseY; yy += h / 6) { g.beginPath(); g.moveTo(0, yy); g.lineTo(W, yy); g.stroke(); }
      g.globalAlpha = 1;
    }
  }

  function house(g, x, baseY, w, h, P, lit) {
    g.fillStyle = P.ink;
    g.fillRect(x - w / 2, baseY - h, w, h);
    g.beginPath(); g.moveTo(x - w * 0.62, baseY - h); g.lineTo(x, baseY - h - w * 0.5); g.lineTo(x + w * 0.62, baseY - h); g.closePath(); g.fill();
    if (lit) { g.fillStyle = P.paper; g.fillRect(x - w * 0.12, baseY - h * 0.62, w * 0.2, h * 0.24); }
  }

  function chain(g, x1, y1, x2, y2, sag, P, color) {
    const c = color || P.ink;
    g.strokeStyle = c; g.lineWidth = Math.max(1.2, Math.hypot(x2 - x1, y2 - y1) / 160);
    const n = 22;
    for (let i = 0; i < n; i++) {
      const t = i / n, t2 = (i + 1) / n;
      const px = lerp(x1, x2, t), py = lerp(y1, y2, t) + Math.sin(t * Math.PI) * sag;
      const qx = lerp(x1, x2, t2), qy = lerp(y1, y2, t2) + Math.sin(t2 * Math.PI) * sag;
      g.beginPath(); g.ellipse((px + qx) / 2, (py + qy) / 2, Math.hypot(qx - px, qy - py) * 0.62, Math.max(1.5, g.lineWidth * 1.8), Math.atan2(qy - py, qx - px) + (i % 2 ? 0 : 0), 0, TAU); g.stroke();
    }
  }

  // ------------------------------------------------------ figuras humanas
  // Rasgos de silueta por personaje: arma, tocado, escala.
  const LOOK = {
    alejandro_magno: { w: 'sword', head: 'mane', cloak: 1 },
    juana_de_arco: { w: 'banner', head: 'short', cloak: 0 },
    miyamoto_musashi: { w: 'twoSwords', head: 'topknot', cloak: 0.4 },
    boudica: { w: 'spear', head: 'wild', shield: 'oval', cloak: 0.7 },
    anibal_barca: { w: 'sword', head: 'short', cloak: 0.8 },
    gengis_kan: { w: 'bow', head: 'furhat', cloak: 0.6 },
    espartaco: { w: 'sword', head: 'short', chains: 1 },
    leonidas_i: { w: 'spear', head: 'crest', shield: 'round' },
    artemisia_i: { w: 'sword', head: 'bun', cloak: 0.9 },
    shaka_zulu: { w: 'spear', head: 'ring', shield: 'long' },
    ricardo_i: { w: 'longsword', head: 'short', shield: 'kite', cloak: 0.8 },
    khalid_ibn_al_walid: { w: 'lance', head: 'turban', cloak: 0.9 },
    yi_sunsin: { w: 'sword', head: 'gat', cloak: 0.6 },
    vlad_iii: { w: 'sword', head: 'cap', cloak: 1 },
    nakano_takeko: { w: 'naginata', head: 'ponytail', cloak: 0.3 },
    subotai: { w: 'none', head: 'furhat', cloak: 1, heavy: 1 },
    sargon_de_acad: { w: 'axe', head: 'bun', cloak: 0.9 },
    catalina_de_erauso: { w: 'rapier', head: 'widehat', cloak: 0.5 },
    simo_hayha: { w: 'rifle', head: 'hood', cloak: 0.6, small: 1 },
    pachacutec: { w: 'mace', head: 'spools', cloak: 0.9 },
    archivista_nerea: { w: 'book', head: 'bun', cloak: 0.8, small: 1 },
    tobias: { w: 'torch', head: 'short', cloak: 0.2 },
    yuko_nakano: { w: 'naginata', head: 'ponytail', cloak: 0.3 },
    zeus_general: { w: 'scepter', head: 'laurel', cloak: 1, god: 1 },
    amaterasu_general: { w: 'mirror', head: 'longhair', cloak: 1.2, god: 1 },
    susanoo_general: { w: 'sword', head: 'wild', cloak: 0.5, god: 1 },
    perun_general: { w: 'axe', head: 'mane', cloak: 1, god: 1 },
    quetzalcoatl_general: { w: 'none', head: 'feathers', cloak: 1.3, god: 1 },
    loki_general: { w: 'none', head: 'hood', cloak: 0.9 },
    erlang_shen_general: { w: 'trident', head: 'crest', cloak: 0.8, god: 1 },
    hades_general: { w: 'bident', head: 'crown', cloak: 1.4, god: 1 },
    ogun_general: { w: 'machete', head: 'bald', cloak: 0, god: 1, heavy: 1 },
    ishtar_general: { w: 'none', head: 'horns', cloak: 1, god: 1 },
    tumatauenga_general: { w: 'club', head: 'topknot', cloak: 0.2, god: 1, heavy: 1 },
    indra_general: { w: 'vajra', head: 'crown', cloak: 0.9, god: 1 },
    sekhmet_general: { w: 'claws', head: 'lion', cloak: 0.3, god: 1 },
    huitzilopochtli_general: { w: 'spear', head: 'feathers', shield: 'round', cloak: 0.4, god: 1 },
    anubis_general: { w: 'scales', head: 'jackal', cloak: 0.3, god: 1 },
    morrigan_general: { w: 'none', head: 'longhair', cloak: 1.3, god: 1, crows: 1 },
    shiva_general: { w: 'trident', head: 'topknot', cloak: 0.2, god: 1 },
    viracocha_general: { w: 'staff', head: 'longhair', cloak: 1.1, god: 1 },
    odin_general: { w: 'spear', head: 'widehat', cloak: 1.2, god: 1, crows: 1 },
    lugh_general: { w: 'spear', head: 'wild', cloak: 0.8, god: 1 },
    _axiom: { w: 'none', head: 'longhair', cloak: 1.1 },
  };

  // Vestimenta: robe 1 = túnica/hakama hasta el tobillo, 0.5 = abrigo a la rodilla.
  const ROBE = {
    khalid_ibn_al_walid: 1, archivista_nerea: 1, amaterasu_general: 1, hades_general: 1, viracocha_general: 1,
    morrigan_general: 1, ishtar_general: 1, zeus_general: 1, nakano_takeko: 1, yuko_nakano: 1, miyamoto_musashi: 1,
    artemisia_i: 1, quetzalcoatl_general: 1, indra_general: 0.5, gengis_kan: 0.5, subotai: 0.5, yi_sunsin: 0.5,
    pachacutec: 0.5, simo_hayha: 0.5, catalina_de_erauso: 0.5, vlad_iii: 0.5, loki_general: 0.5, odin_general: 0.5,
    sargon_de_acad: 0.5, anibal_barca: 0, juana_de_arco: 0, _axiom: 1,
  };
  const POLE = new Set(['spear', 'lance', 'naginata', 'banner', 'scepter', 'trident', 'bident', 'staff']);

  // Trazo cónico entre articulaciones (miembros).
  function limb(g, pts, ws) {
    g.beginPath(); g.arc(pts[0][0], pts[0][1], ws[0] / 2, 0, TAU); g.fill();
    for (let i = 0; i < pts.length - 1; i++) {
      const [x1, y1] = pts[i], [x2, y2] = pts[i + 1];
      const a = Math.atan2(y2 - y1, x2 - x1) + Math.PI / 2;
      const c = Math.cos(a), s = Math.sin(a), w1 = ws[i] / 2, w2 = ws[i + 1] / 2;
      g.beginPath();
      g.moveTo(x1 + c * w1, y1 + s * w1); g.lineTo(x2 + c * w2, y2 + s * w2);
      g.lineTo(x2 - c * w2, y2 - s * w2); g.lineTo(x1 - c * w1, y1 - s * w1);
      g.closePath(); g.fill();
      g.beginPath(); g.arc(x2, y2, w2, 0, TAU); g.fill();
    }
  }

  // Figura con los pies en (x, y) y altura h: silueta anatómica (~7,5 cabezas),
  // capa al viento, pose (stand | stride | kneel) y contraluz opcional.
  function figure(g, token, x, y, h, color, rng, o) {
    o = o || {};
    if (o.outline) { // borde blanco de separación (白フチ) para que la silueta no se funda con el fondo
      const k = Math.max(1.2, h * 0.007);
      g.save(); g.globalAlpha = o.outlineAlpha == null ? 0.95 : o.outlineAlpha;
      for (const [dx, dy] of [[k, 0], [-k, 0], [0, k], [0, -k], [k * 0.7, k * 0.7], [-k * 0.7, -k * 0.7], [k * 0.7, -k * 0.7], [-k * 0.7, k * 0.7]]) drawFigure(g, token, x + dx, y + dy, h, o.outline, o);
      g.restore();
    }
    if (o.rim) {
      const k = Math.max(1, h * 0.011), lx = o.lightX == null ? -1 : o.lightX;
      g.save(); g.globalAlpha = o.rimAlpha == null ? 0.9 : o.rimAlpha;
      drawFigure(g, token, x + lx * k, y - k * 0.7, h, o.rim, o);
      g.restore();
    }
    drawFigure(g, token, x, y, h, color, o);
    if (o.eye && h > 60) {
      const L = LOOK[token] || {};
      const dir = o.flip ? -1 : 1, s = o.pose === 'kneel' ? h * 0.2 : 0;
      g.save(); g.fillStyle = o.eye; g.shadowColor = o.eye; g.shadowBlur = h * 0.03;
      g.beginPath(); g.ellipse(x + dir * h * 0.03, y - h * 0.918 + s, h * 0.009, h * 0.0035, -dir * 0.15, 0, TAU); g.fill();
      if (!L.oneEye && token !== 'odin_general') { g.beginPath(); g.ellipse(x + dir * h * 0.004, y - h * 0.918 + s, h * 0.006, h * 0.003, 0, 0, TAU); g.fill(); }
      g.restore();
    }
  }

  function drawFigure(g, token, x, y, h, c, o) {
    const L = LOOK[token] || { w: 'none', head: 'short', cloak: 0.6 };
    const lr = makeRng('fig' + (token || 'x') + (o.seed || ''));
    const dir = o.flip ? -1 : 1;
    const pose = o.pose || 'stand';
    const kneel = pose === 'kneel', stride = pose === 'stride';
    const bw = L.heavy ? 1.25 : L.small ? 0.92 : 1;
    const s = kneel ? h * 0.2 : 0;
    const X = f => x + dir * f * h, Y = f => y - f * h;
    const robe = ROBE[token] || 0;
    const cl = L.cloak == null ? 0.6 : L.cloak;
    const wind = (o.wind == null ? 0.55 : o.wind) * (stride ? 1.5 : 1);
    g.fillStyle = c; g.strokeStyle = c; g.lineCap = 'round'; g.lineJoin = 'round';

    // capa (detrás del cuerpo)
    if (cl > 0.05) {
      const top = Y(0.8) + s;
      const len = 0.22 + 0.58 * Math.min(cl, 1.4) / 1.4;
      const hemY = Math.min(y - h * 0.01, top + h * len);
      const back = 0.1 + 0.16 * cl + 0.14 * wind;
      const lift = h * 0.1 * wind * (hemY - top) / h;
      g.beginPath();
      g.moveTo(X(0.09 * bw), top);
      g.quadraticCurveTo(X(0.12 * bw), top + (hemY - top) * 0.5, X(0.05), hemY);
      const n = 7;
      for (let i = 1; i <= n; i++) {
        const t = i / n;
        const hx = lerp(0.05, -back, t), hy = hemY - lift * t - (i % 2 ? h * 0.018 * cl : 0) + lr.range(-1, 1) * h * 0.006;
        g.lineTo(X(hx), hy);
      }
      g.quadraticCurveTo(X(-back * 0.75), top + (hemY - top) * 0.35, X(-0.11 * bw), top + h * 0.01);
      g.closePath(); g.fill();
    }

    // piernas
    const legW = h * 0.08 * bw, footW = h * 0.042;
    let legs;
    if (kneel) {
      legs = [
        [[X(0.04), Y(0.3)], [X(0.19), Y(0.29)], [X(0.18), Y(0.03)]],
        [[X(-0.03), Y(0.28)], [X(-0.02), Y(0.035)], [X(-0.2), Y(0.03)]],
      ];
    } else if (stride) {
      legs = [
        [[X(0.045), Y(0.48)], [X(0.13), Y(0.27)], [X(0.2), Y(0.035)]],
        [[X(-0.045), Y(0.48)], [X(-0.08), Y(0.25)], [X(-0.19), Y(0.04)]],
      ];
    } else {
      legs = [
        [[X(0.042), Y(0.48)], [X(0.058), Y(0.26)], [X(0.066), Y(0.035)]],
        [[X(-0.042), Y(0.48)], [X(-0.062), Y(0.26)], [X(-0.072), Y(0.035)]],
      ];
    }
    for (const lg of legs) {
      limb(g, lg, [legW, legW * 0.72, legW * 0.5]);
      const [ax, ay] = lg[2];
      g.beginPath(); g.ellipse(ax + dir * footW * 0.45, ay + h * 0.012, footW * 0.75, h * 0.016, 0, 0, TAU); g.fill();
    }

    // falda / túnica / abrigo
    const hipY = Y(0.47) + s;
    if (robe >= 1 && !kneel) {
      const fl = stride ? 0.24 : 0.15;
      g.beginPath();
      g.moveTo(X(-0.085 * bw), hipY - h * 0.08);
      g.lineTo(X(0.085 * bw), hipY - h * 0.08);
      g.quadraticCurveTo(X(0.12), Y(0.25), X(fl), Y(0.02));
      for (let i = 1; i <= 6; i++) g.lineTo(X(lerp(fl, -fl - 0.03 * wind, i / 6)), Y(0.02 + (i % 2 ? 0.012 : 0) + 0.02 * wind * i / 6));
      g.quadraticCurveTo(X(-0.12), Y(0.25), X(-0.085 * bw), hipY - h * 0.08);
      g.fill();
    } else if (robe > 0 || robe >= 1) {
      g.beginPath();
      g.moveTo(X(-0.088 * bw), hipY - h * 0.06);
      g.lineTo(X(0.088 * bw), hipY - h * 0.06);
      g.lineTo(X(0.13 * bw), hipY + h * 0.22);
      for (let i = 1; i <= 5; i++) g.lineTo(X(lerp(0.13, -0.14 - 0.03 * wind, i / 5) * bw), hipY + h * (0.22 + (i % 2 ? 0.015 : 0)));
      g.fill();
    } else if (!L.god || L.heavy) {
      // faldellín corto (pteruges, túnica)
      g.beginPath();
      g.moveTo(X(-0.09 * bw), hipY - h * 0.05);
      g.lineTo(X(0.09 * bw), hipY - h * 0.05);
      g.lineTo(X(0.115 * bw), hipY + h * 0.1);
      for (let i = 1; i <= 7; i++) g.lineTo(X(lerp(0.115, -0.12, i / 7) * bw), hipY + h * (0.1 - (i % 2 ? 0.02 : 0)));
      g.fill();
    }

    // torso
    const sh = Y(0.795) + s;
    g.beginPath();
    g.moveTo(X(-0.024), sh - h * 0.03);
    g.quadraticCurveTo(X(-0.07 * bw), sh - h * 0.012, X(-0.118 * bw), sh + h * 0.008);
    g.quadraticCurveTo(X(-0.14 * bw), sh + h * 0.04, X(-0.112 * bw), sh + h * 0.1);
    g.quadraticCurveTo(X(-0.098 * bw), sh + h * 0.18, X(-0.078 * bw), sh + h * 0.24);
    g.lineTo(X(-0.092 * bw), hipY + h * 0.02);
    g.lineTo(X(0.092 * bw), hipY + h * 0.02);
    g.lineTo(X(0.082 * bw), sh + h * 0.24);
    g.quadraticCurveTo(X(0.108 * bw), sh + h * 0.16, X(0.118 * bw), sh + h * 0.1);
    g.quadraticCurveTo(X(0.142 * bw), sh + h * 0.04, X(0.118 * bw), sh + h * 0.008);
    g.quadraticCurveTo(X(0.07 * bw), sh - h * 0.012, X(0.024), sh - h * 0.03);
    g.closePath(); g.fill();
    // cuello
    g.fillRect(x - h * 0.022, Y(0.88) + s, h * 0.044, h * 0.09);

    // brazos
    const armW = h * 0.05 * bw;
    const shB = [X(-0.105 * bw), sh + h * 0.02], shF = [X(0.105 * bw), sh + h * 0.02];
    limb(g, [shB, [X(-0.14 * bw), sh + h * 0.17], [X(-0.13 * bw), sh + h * 0.31]], [armW, armW * 0.8, armW * 0.62]);
    let hand, elbow;
    const raised = stride && !POLE.has(L.w) && L.w !== 'none' && L.w !== 'bow' && L.w !== 'rifle' && L.w !== 'book';
    if (raised) { elbow = [X(0.17), sh - h * 0.06]; hand = [X(0.1), sh - h * 0.2]; }
    else if (POLE.has(L.w)) { elbow = [X(0.17 * bw), sh + h * 0.14]; hand = [X(0.2 * bw), sh + h * 0.12]; }
    else if (L.w === 'rifle' || L.w === 'bow') { elbow = [X(0.17), sh + h * 0.12]; hand = [X(0.22), sh + h * 0.06]; }
    else { elbow = [X(0.15 * bw), sh + h * 0.16]; hand = [X(0.16 * bw), sh + h * 0.3]; }
    limb(g, [shF, elbow, hand], [armW, armW * 0.8, armW * 0.62]);

    // cabeza
    const hx = X(0.006), hy = Y(0.918) + s;
    g.beginPath(); g.ellipse(hx, hy, h * 0.045, h * 0.056, 0, 0, TAU); g.fill();
    // mandíbula hacia delante
    g.beginPath(); g.moveTo(X(0.0), hy + h * 0.045); g.quadraticCurveTo(X(0.05), hy + h * 0.05, X(0.05), hy + h * 0.005); g.lineTo(X(0.0), hy - h * 0.01); g.fill();
    headgear(g, L.head, hx, hy, h * 0.05, c, dir);

    // arma y escudo
    weapon(g, L.w, x, y, h, c, dir, hand, { kneel, raised, backHand: [X(-0.13 * bw), sh + h * 0.31] });
    const shX = X(-0.15 * bw), shY = sh + h * 0.24;
    if (L.shield === 'round') { g.beginPath(); g.arc(shX, shY, h * 0.15, 0, TAU); g.fill(); }
    if (L.shield === 'oval') { g.beginPath(); g.ellipse(shX, shY, h * 0.085, h * 0.17, 0, 0, TAU); g.fill(); }
    if (L.shield === 'long') { g.beginPath(); g.ellipse(shX, shY + h * 0.05, h * 0.09, h * 0.26, 0, 0, TAU); g.fill(); }
    if (L.shield === 'kite') { g.beginPath(); g.moveTo(shX - h * 0.09, shY - h * 0.14); g.quadraticCurveTo(shX, shY - h * 0.17, shX + h * 0.09, shY - h * 0.14); g.lineTo(shX, shY + h * 0.24); g.closePath(); g.fill(); }
    if (L.chains && o.detail) {
      g.lineWidth = Math.max(1, h / 110);
      const [wx, wy] = hand;
      g.beginPath(); g.moveTo(wx, wy); g.quadraticCurveTo(wx + dir * h * 0.05, wy + h * 0.14, wx - dir * h * 0.02, wy + h * 0.22); g.stroke();
      g.beginPath(); g.moveTo(X(-0.13 * bw), sh + h * 0.31); g.quadraticCurveTo(X(-0.2), sh + h * 0.45, X(-0.16), sh + h * 0.55); g.stroke();
    }
    if (L.crows && o.detail) {
      for (let i = 0; i < 2; i++) {
        const cx = X(-0.2 + i * 0.35), cy = Y(1.12 + i * 0.08) + s, cw = h * 0.07;
        g.beginPath(); g.moveTo(cx - cw, cy - cw * 0.3); g.quadraticCurveTo(cx - cw * 0.4, cy - cw * 0.1, cx, cy + cw * 0.15);
        g.quadraticCurveTo(cx + cw * 0.4, cy - cw * 0.1, cx + cw, cy - cw * 0.3); g.quadraticCurveTo(cx + cw * 0.4, cy + cw * 0.1, cx, cy + cw * 0.32);
        g.quadraticCurveTo(cx - cw * 0.4, cy + cw * 0.1, cx - cw, cy - cw * 0.3); g.fill();
      }
    }
  }

  function headgear(g, kind, x, y, r, c, dir) {
    g.fillStyle = c; g.strokeStyle = c;
    switch (kind) {
      case 'topknot': g.beginPath(); g.arc(x - dir * r * 0.2, y - r * 1.15, r * 0.45, 0, TAU); g.fill(); break;
      case 'ponytail': g.beginPath(); g.moveTo(x - dir * r * 0.6, y - r * 0.5); g.quadraticCurveTo(x - dir * r * 2.4, y + r * 0.2, x - dir * r * 1.9, y + r * 2.4); g.lineTo(x - dir * r * 1.4, y + r * 2.2); g.quadraticCurveTo(x - dir * r * 1.7, y, x - dir * r * 0.4, y - r * 0.2); g.fill(); break;
      case 'mane': case 'wild': case 'longhair': {
        const len = kind === 'longhair' ? 3.2 : kind === 'wild' ? 1.8 : 1.4;
        g.beginPath(); g.moveTo(x - r * 1.1, y - r * 0.2);
        g.quadraticCurveTo(x - r * 1.4, y + r * len, x - r * 0.9, y + r * (len + 0.3));
        g.lineTo(x + r * 0.9, y + r * (len + 0.3));
        g.quadraticCurveTo(x + r * 1.4, y + r * len, x + r * 1.1, y - r * 0.2);
        g.arc(x, y - r * 0.1, r * 1.12, 0, Math.PI, true);
        g.fill();
        if (kind === 'wild') for (let i = 0; i < 6; i++) { const a = -Math.PI * (0.1 + i * 0.16); brush(g, x + Math.cos(a) * r, y + Math.sin(a) * r, x + Math.cos(a) * r * 1.9, y + Math.sin(a) * r * 1.9, r * 0.3, c); }
        break;
      }
      case 'crest': {
        g.beginPath(); g.arc(x, y - r * 0.15, r * 1.1, Math.PI * 1.02, Math.PI * 1.98); g.lineTo(x + r * 1.02, y + r * 0.55); g.lineTo(x + r * 0.62, y + r * 0.55); g.lineTo(x + r * 0.7, y - r * 0.1); g.lineTo(x - r * 0.7, y - r * 0.1); g.lineTo(x - r * 0.62, y + r * 0.55); g.lineTo(x - r * 1.02, y + r * 0.55); g.closePath(); g.fill();
        g.beginPath(); g.moveTo(x + dir * r * 1.05, y - r * 0.55); g.quadraticCurveTo(x + dir * r * 0.2, y - r * 2.35, x - dir * r * 1.55, y - r * 0.85); g.quadraticCurveTo(x - dir * r * 0.1, y - r * 1.45, x + dir * r * 0.75, y - r * 0.85); g.closePath(); g.fill();
        break;
      }
      case 'furhat': g.beginPath(); g.ellipse(x, y - r * 0.7, r * 1.35, r * 0.8, 0, 0, TAU); g.fill(); break;
      case 'turban': g.beginPath(); g.ellipse(x, y - r * 0.6, r * 1.25, r * 0.95, 0, 0, TAU); g.fill(); g.beginPath(); g.moveTo(x - r * 0.2, y - r * 1.4); g.lineTo(x, y - r * 2.1); g.lineTo(x + r * 0.2, y - r * 1.4); g.fill(); break;
      case 'gat': g.beginPath(); g.ellipse(x, y - r * 0.6, r * 2.1, r * 0.28, 0, 0, TAU); g.fill(); g.fillRect(x - r * 0.7, y - r * 1.5, r * 1.4, r * 0.9); break;
      case 'widehat': g.beginPath(); g.ellipse(x, y - r * 0.55, r * 2.2, r * 0.42, -0.08, 0, TAU); g.fill(); g.beginPath(); g.ellipse(x, y - r * 0.95, r * 1.0, r * 0.7, 0, 0, TAU); g.fill(); break;
      case 'cap': g.beginPath(); g.ellipse(x, y - r * 0.75, r * 1.2, r * 0.7, 0, 0, TAU); g.fill(); brush(g, x + r * 0.6, y - r * 1.2, x + r * 1.7, y - r * 2.4, r * 0.35, c); break;
      case 'bun': g.beginPath(); g.arc(x + dir * r * 0.4, y - r * 1.0, r * 0.55, 0, TAU); g.fill(); break;
      case 'ring': g.lineWidth = r * 0.35; g.beginPath(); g.ellipse(x, y - r * 0.85, r * 0.9, r * 0.35, 0, 0, TAU); g.stroke(); break;
      case 'hood': g.beginPath(); g.moveTo(x - r * 1.35, y + r * 1.2); g.quadraticCurveTo(x - r * 1.6, y - r * 1.9, x + r * 0.2, y - r * 1.6); g.quadraticCurveTo(x + r * 1.6, y - r * 1.2, x + r * 1.35, y + r * 1.2); g.fill(); break;
      case 'spools': g.beginPath(); g.arc(x - r * 1.05, y + r * 0.1, r * 0.4, 0, TAU); g.arc(x + r * 1.05, y + r * 0.1, r * 0.4, 0, TAU); g.fill(); g.fillRect(x - r * 1.05, y - r * 1.05, r * 2.1, r * 0.55); break;
      case 'laurel': g.beginPath(); g.arc(x, y - r * 0.2, r * 1.06, Math.PI, TAU); g.fill(); for (let i = 0; i < 9; i++) { const a = Math.PI * (1.18 + i * 0.08); g.beginPath(); g.ellipse(x + Math.cos(a) * r * 1.12, y - r * 0.2 + Math.sin(a) * r * 1.12, r * 0.2, r * 0.08, a + Math.PI / 2 + 0.5, 0, TAU); g.fill(); } break;
      case 'crown': g.beginPath(); g.moveTo(x - r, y - r * 0.6); for (let i = 0; i <= 4; i++) { g.lineTo(x - r + (i * r) / 2, y - r * (i % 2 ? 1.1 : 1.9)); } g.lineTo(x + r, y - r * 0.6); g.fill(); break;
      case 'horns': brush(g, x - r * 0.6, y - r * 0.8, x - r * 1.6, y - r * 2.4, r * 0.4, c); brush(g, x + r * 0.6, y - r * 0.8, x + r * 1.6, y - r * 2.4, r * 0.4, c); break;
      case 'feathers': for (let i = 0; i < 7; i++) { const a = -Math.PI * (0.12 + i * 0.127); brush(g, x + Math.cos(a) * r * 0.8, y + Math.sin(a) * r * 0.8, x + Math.cos(a) * r * 3.1, y + Math.sin(a) * r * 3.1, r * 0.55, c); } break;
      case 'jackal': g.beginPath(); g.moveTo(x - r * 0.7, y - r * 0.5); g.lineTo(x - r * 0.55, y - r * 2.4); g.lineTo(x - r * 0.1, y - r * 0.8); g.lineTo(x + r * 0.3, y - r * 2.3); g.lineTo(x + r * 0.7, y - r * 0.4); g.fill(); g.beginPath(); g.moveTo(x + dir * r * 0.5, y - r * 0.1); g.lineTo(x + dir * r * 1.55, y + r * 0.45); g.lineTo(x + dir * r * 0.4, y + r * 0.8); g.fill(); break;
      case 'lion': {
        g.beginPath();
        for (let i = 0; i <= 18; i++) { const a = (i / 18) * TAU; const rr = r * (i % 2 ? 1.35 : 1.75); g.lineTo(x - dir * r * 0.3 + Math.cos(a) * rr, y + r * 0.2 + Math.sin(a) * rr * 1.1); }
        g.fill();
        g.beginPath(); g.moveTo(x + dir * r * 0.5, y - r * 0.3); g.lineTo(x + dir * r * 1.45, y + r * 0.1); g.lineTo(x + dir * r * 1.3, y + r * 0.55); g.lineTo(x + dir * r * 0.4, y + r * 0.85); g.fill();
        for (const e of [-0.55, 0.15]) { g.beginPath(); g.moveTo(x + e * r - r * 0.25, y - r * 1.3); g.lineTo(x + e * r, y - r * 1.95); g.lineTo(x + e * r + r * 0.25, y - r * 1.3); g.fill(); }
        break;
      }
      case 'bald': break;
      default: g.beginPath(); g.arc(x, y - r * 0.25, r * 1.05, Math.PI, TAU); g.fill();
    }
  }

  function weapon(g, kind, x, y, h, c, dir, hand, o) {
    o = o || {};
    const lw = Math.max(1.2, h / 75);
    g.strokeStyle = c; g.fillStyle = c; g.lineWidth = lw; g.lineCap = 'round';
    const [hx, hy] = hand;
    const line = (x1, y1, x2, y2, w) => { g.lineWidth = w || lw; g.beginPath(); g.moveTo(x1, y1); g.lineTo(x2, y2); g.stroke(); };
    const blade = (bx, by, ang, len, w, guard, curve) => {
      const ca = Math.cos(ang), sa = Math.sin(ang), px = -sa, py = ca;
      line(bx - ca * h * 0.06, by - sa * h * 0.06, bx, by, w * 1.3);
      if (guard) line(bx + px * h * guard, by + py * h * guard, bx - px * h * guard, by - py * h * guard, w * 1.1);
      const tx = bx + ca * len, ty = by + sa * len, cv = (curve || 0) * len;
      g.beginPath();
      g.moveTo(bx + px * w, by + py * w);
      g.quadraticCurveTo(bx + ca * len * 0.5 + px * (w + cv), by + sa * len * 0.5 + py * (w + cv), tx, ty);
      g.quadraticCurveTo(bx + ca * len * 0.5 + px * (cv - w * 0.6), by + sa * len * 0.5 + py * (cv - w * 0.6), bx - px * w, by - py * w);
      g.closePath(); g.fill();
    };
    const lowered = Math.atan2(0.32, dir * 0.24), raisedA = Math.atan2(-0.42, -dir * 0.18);
    const swordA = o.raised ? raisedA : lowered;
    const pole = (lean) => { const bx = hx - dir * h * 0.02, tx = hx + dir * h * (lean || 0.03); line(bx, y + h * 0.01, tx, y - h * 1.28, lw * 1.1); return [tx, y - h * 1.28]; };
    const bh = o.backHand;
    switch (kind) {
      case 'spear': case 'lance': {
        const [tx, ty] = pole();
        g.beginPath(); g.moveTo(tx - h * 0.022, ty + h * 0.02); g.quadraticCurveTo(tx - h * 0.02, ty - h * 0.05, tx, ty - h * 0.11); g.quadraticCurveTo(tx + h * 0.02, ty - h * 0.05, tx + h * 0.022, ty + h * 0.02); g.closePath(); g.fill();
        break;
      }
      case 'naginata': {
        const [tx, ty] = pole(0.04);
        g.beginPath(); g.moveTo(tx - h * 0.012, ty + h * 0.01); g.quadraticCurveTo(tx + dir * h * 0.06, ty - h * 0.08, tx + dir * h * 0.02, ty - h * 0.19); g.quadraticCurveTo(tx + dir * h * 0.01, ty - h * 0.07, tx + h * 0.012, ty + h * 0.01); g.fill();
        break;
      }
      case 'banner': {
        const [tx, ty] = pole(0.0);
        g.beginPath(); g.moveTo(tx, ty + h * 0.02);
        g.bezierCurveTo(tx - dir * h * 0.15, ty - h * 0.04, tx - dir * h * 0.3, ty + h * 0.06, tx - dir * h * 0.5, ty + h * 0.01);
        g.lineTo(tx - dir * h * 0.44, ty + h * 0.15); g.lineTo(tx - dir * h * 0.5, ty + h * 0.29);
        g.bezierCurveTo(tx - dir * h * 0.3, ty + h * 0.33, tx - dir * h * 0.15, ty + h * 0.24, tx, ty + h * 0.3);
        g.closePath(); g.fill();
        break;
      }
      case 'sword': blade(hx, hy, swordA, h * 0.42, h * 0.013, 0.035); break;
      case 'machete': blade(hx, hy, swordA, h * 0.36, h * 0.024, 0.02, 0.06); break;
      case 'longsword': blade(hx, hy, o.raised ? raisedA : Math.atan2(0.4, dir * 0.12), h * 0.56, h * 0.014, 0.05); break;
      case 'twoSwords':
        blade(hx, hy, swordA, h * 0.46, h * 0.011, 0.018, -0.05);
        if (bh) blade(bh[0], bh[1], Math.atan2(0.3, -dir * 0.2), h * 0.34, h * 0.01, 0.015, 0.05);
        break;
      case 'rapier': blade(hx, hy, o.raised ? raisedA : Math.atan2(0.18, dir * 0.4), h * 0.52, h * 0.006, 0.03); break;
      case 'bow': g.lineWidth = lw * 1.3; g.beginPath(); g.arc(hx - dir * h * 0.12, hy, h * 0.28, -Math.PI * 0.42, Math.PI * 0.42); g.stroke(); g.lineWidth = Math.max(0.6, lw * 0.35); g.beginPath(); g.moveTo(hx - dir * h * 0.12 + Math.cos(Math.PI * 0.42) * h * 0.28, hy - Math.sin(Math.PI * 0.42) * h * 0.28); g.lineTo(hx - dir * h * 0.12 + Math.cos(Math.PI * 0.42) * h * 0.28, hy + Math.sin(Math.PI * 0.42) * h * 0.28); g.stroke(); break;
      case 'axe': {
        const tx = hx + dir * h * 0.04, ty = hy - h * 0.46;
        line(hx, hy + h * 0.1, tx, ty, lw * 1.3);
        g.beginPath(); g.moveTo(tx, ty + h * 0.02); g.quadraticCurveTo(tx + dir * h * 0.14, ty - h * 0.03, tx + dir * h * 0.15, ty + h * 0.08); g.quadraticCurveTo(tx + dir * h * 0.1, ty + h * 0.12, tx, ty + h * 0.1); g.closePath(); g.fill();
        break;
      }
      case 'scepter': { const [tx, ty] = pole(0.0); g.beginPath(); g.arc(tx, ty - h * 0.03, h * 0.04, 0, TAU); g.fill(); for (let i = 0; i < 3; i++) line(tx - h * 0.05, ty + h * (0.03 + i * 0.03), tx + h * 0.05, ty + h * (0.03 + i * 0.03), lw * 0.8); break; }
      case 'trident': case 'bident': {
        const [tx, ty] = pole(0.02);
        const k = kind === 'trident' ? [-1, 0, 1] : [-1, 1];
        line(tx - h * 0.055, ty, tx + h * 0.055, ty, lw * 1.2);
        for (const i of k) { line(tx + i * h * 0.055, ty, tx + i * h * 0.055, ty - h * 0.13); g.beginPath(); g.moveTo(tx + i * h * 0.055 - h * 0.012, ty - h * 0.11); g.lineTo(tx + i * h * 0.055, ty - h * 0.16); g.lineTo(tx + i * h * 0.055 + h * 0.012, ty - h * 0.11); g.fill(); }
        break;
      }
      case 'staff': { const [tx, ty] = pole(0.02); g.lineWidth = lw * 1.2; g.beginPath(); g.arc(tx, ty - h * 0.02, h * 0.06, 0, TAU); g.stroke(); for (let i = 0; i < 8; i++) { const a = i * TAU / 8; line(tx + Math.cos(a) * h * 0.07, ty - h * 0.02 + Math.sin(a) * h * 0.07, tx + Math.cos(a) * h * 0.1, ty - h * 0.02 + Math.sin(a) * h * 0.1, lw * 0.8); } break; }
      case 'rifle': line(hx - dir * h * 0.28, hy + h * 0.06, hx + dir * h * 0.3, hy - h * 0.1, lw * 1.4); line(hx - dir * h * 0.28, hy + h * 0.06, hx - dir * h * 0.2, hy + h * 0.1, lw * 2.4); break;
      case 'mace': case 'club': line(hx, hy - h * 0.02, hx + dir * h * 0.08, hy + h * 0.3, lw * (kind === 'club' ? 2.4 : 1.4)); g.beginPath(); g.arc(hx + dir * h * 0.085, hy + h * 0.31, h * (kind === 'club' ? 0.035 : 0.05), 0, TAU); g.fill(); break;
      case 'vajra': line(hx, hy + h * 0.02, hx + dir * h * 0.02, hy - h * 0.2, lw * 2.2); for (const e of [-1, 1]) { g.beginPath(); g.ellipse(hx + dir * h * 0.02 * (e < 0 ? 1 : 0), hy + (e < 0 ? -h * 0.2 : h * 0.02), h * 0.028, h * 0.045, 0, 0, TAU); g.fill(); } break;
      case 'mirror': g.beginPath(); g.arc(hx + dir * h * 0.04, hy - h * 0.1, h * 0.09, 0, TAU); g.fill(); break;
      case 'scales': line(hx - h * 0.16, hy - h * 0.2, hx + h * 0.16, hy - h * 0.2); line(hx, hy, hx, hy - h * 0.23); for (const e of [-1, 1]) { line(hx + e * h * 0.16, hy - h * 0.2, hx + e * h * 0.16, hy - h * 0.1, lw * 0.6); g.beginPath(); g.arc(hx + e * h * 0.16, hy - h * 0.09, h * 0.045, 0, Math.PI); g.fill(); } break;
      case 'torch': line(hx, hy + h * 0.05, hx + dir * h * 0.05, hy - h * 0.25, lw * 1.5); g.beginPath(); g.moveTo(hx + dir * h * 0.05 - h * 0.025, hy - h * 0.25); g.quadraticCurveTo(hx + dir * h * 0.05, hy - h * 0.4, hx + dir * h * 0.05 + h * 0.025, hy - h * 0.25); g.fill(); break;
      case 'book': g.save(); g.translate(hx, hy); g.rotate(-dir * 0.3); g.fillRect(-h * 0.05, -h * 0.07, h * 0.1, h * 0.12); g.restore(); break;
      case 'claws': for (let i = -1; i <= 1; i++) line(hx, hy, hx + dir * h * 0.09, hy + h * 0.07 + i * h * 0.025, lw * 0.8); break;
      default: break;
    }
  }

  // Perfil de cabeza (mirando a la derecha, centro en 0,0, unidad = radio).
  const PROFILE = [[-0.42, 1.32], [-0.78, 0.6], [-0.9, -0.08], [-0.66, -0.76], [-0.08, -1.02], [0.46, -0.86], [0.68, -0.46],
    [0.74, -0.16], [0.67, -0.03], [0.74, 0.08], [0.95, 0.33], [0.76, 0.4], [0.79, 0.5], [0.72, 0.56], [0.77, 0.63],
    [0.68, 0.73], [0.72, 0.86], [0.46, 1.0], [0.3, 1.1], [0.32, 1.32]];
  const SHARP = new Set([10, 11]); // punta y base de la nariz

  function profilePath(g, cx, cy, r, dir) {
    const pt = i => [cx + dir * PROFILE[i][0] * r, cy + PROFILE[i][1] * r];
    g.beginPath();
    let [px, py] = pt(0); g.moveTo(px, py);
    for (let i = 1; i < PROFILE.length; i++) {
      const [x, y] = pt(i);
      if (SHARP.has(i) || i === PROFILE.length - 1) g.lineTo(x, y);
      else { const [nx, ny] = pt(i + 1); g.quadraticCurveTo(x, y, (x + nx) / 2, (y + ny) / 2); }
    }
    g.closePath();
  }

  // Busto en contraluz para primeros planos sin ilustración: perfil manga.
  function bust(g, token, W, H, P, rng, o) {
    o = o || {};
    const L = LOOK[token] || { head: 'short' };
    const side = o.side || 'center';
    const dir = side === 'right' ? -1 : 1;
    const cx = W * (side === 'left' ? 0.4 : side === 'right' ? 0.6 : o.big ? 0.44 : 0.47);
    const r = o.big ? Math.min(W * 0.24, H * 0.24) : Math.min(W * 0.17, H * 0.165);
    const cy = H - r * (o.big ? 2.05 : 2.35);
    const bw = L.heavy ? 1.2 : 1;
    const draw = (col, ox, oy) => {
      g.fillStyle = col; g.strokeStyle = col;
      const x = cx + ox, y = cy + oy;
      // capa / hombros
      g.beginPath();
      g.moveTo(x - dir * r * 2.9 * bw, H + 4);
      g.quadraticCurveTo(x - dir * r * 2.6 * bw, y + r * 1.9, x - dir * r * 1.2, y + r * 1.55);
      g.quadraticCurveTo(x - dir * r * 0.5, y + r * 1.3, x - dir * r * 0.3, y + r * 1.0);
      g.lineTo(x + dir * r * 0.34, y + r * 1.05);
      g.quadraticCurveTo(x + dir * r * 0.6, y + r * 1.5, x + dir * r * 1.4, y + r * 1.75);
      g.quadraticCurveTo(x + dir * r * 2.4 * bw, y + r * 2.05, x + dir * r * 2.6 * bw, H + 4);
      g.closePath(); g.fill();
      if ((L.cloak || 0) > 0.5) {
        g.beginPath(); g.moveTo(x - dir * r * 1.5, y + r * 1.45); g.quadraticCurveTo(x - dir * r * 2.4, y + r * 1.3, x - dir * r * 3.4, y + r * 2.1);
        g.lineTo(x - dir * r * 3.3, H + 4); g.lineTo(x - dir * r * 2.2, H + 4); g.closePath(); g.fill();
      }
      profilePath(g, x, y, r, dir); g.fill();
      headgear(g, L.head, x - dir * r * 0.05, y - r * 0.05, r * 0.92, col, dir);
    };
    if (o.rim) { g.save(); g.globalAlpha = 0.95; draw(o.rim, dir * r * 0.05, -r * 0.035); g.restore(); }
    draw(o.color, 0, 0);
    if (o.eye) {
      g.save(); g.fillStyle = o.eye; g.shadowColor = o.eye; g.shadowBlur = r * 0.35;
      g.beginPath(); g.ellipse(cx + dir * r * 0.5, cy - r * 0.08, r * 0.14, r * 0.045, -dir * 0.12, 0, TAU); g.fill();
      g.restore();
    }
  }

  // ------------------------------------------------------ los Doce Hermanos
  // Axiomas de la realidad: silueta de concepto, nunca anatomía fiable.
  const HERMANOS = new Set(['khaos', 'terminus', 'mnemosyne', 'aletheia', 'ozymandias', 'kyklos', 'kenoma', 'gestalt', 'ananke', 'echos', 'morphos', 'nous']);
  function offscreen(W, H) {
    if (typeof document !== 'undefined') { const c = document.createElement('canvas'); c.width = W; c.height = H; return c; }
    return new OffscreenCanvas(W, H);
  }
  function axiomMask(W, H, x, y, h, color, o) {
    const c = offscreen(W, H), q = c.getContext('2d');
    drawFigure(q, '_axiom', x, y, h, color, Object.assign({ wind: 0.2 }, o || {}));
    return c;
  }
  function hermano(g, token, x, y, h, W, H, P, r, dark) {
    const ink = dark ? P.paper : P.ink;
    const inkA = a => (dark ? hexA(P.paper, a) : hexA(P.ink, a));
    g.save();
    switch (token) {
      case 'khaos': {
        for (let i = 0; i < 7; i++) {
          const m = axiomMask(W, H, x + r.range(-1, 1) * h * 0.08, y, h * r.range(0.85, 1.12), inkA(0.28), { flip: r.chance(0.5), pose: r.pick(['stand', 'stride']) });
          g.globalAlpha = 0.85; g.drawImage(m, 0, 0);
        }
        g.strokeStyle = inkA(0.6); g.lineWidth = Math.max(1, h / 300);
        for (let i = 0; i < 40; i++) { const a = r.range(0, TAU), rr = r.range(0.1, 0.5) * h; g.beginPath(); g.moveTo(x + Math.cos(a) * rr, y - h * 0.55 + Math.sin(a) * rr); g.lineTo(x + Math.cos(a + r.range(-1, 1)) * rr * 1.3, y - h * 0.55 + Math.sin(a + r.range(-1, 1)) * rr * 1.3); g.stroke(); }
        break;
      }
      case 'terminus': {
        g.strokeStyle = ink; g.lineWidth = Math.max(1.5, h / 160);
        for (let k = 0; k < 9; k++) { const s = 1 - k * 0.1; g.strokeRect(x - h * 0.22 * s, y - h * s, h * 0.44 * s, h * s); }
        g.fillStyle = ink; g.fillRect(x - h * 0.01, y - h * 0.1, h * 0.02, h * 0.1);
        g.globalAlpha = 0.5; g.lineWidth = 1;
        for (let k = 0; k < 6; k++) { g.beginPath(); g.moveTo(0, y - h * (0.1 + k * 0.16)); g.lineTo(W, y - h * (0.1 + k * 0.16)); g.stroke(); }
        break;
      }
      case 'mnemosyne': {
        for (let i = 0; i < 16; i++) {
          const fx = x + r.range(-0.9, 0.9) * h, fy = y - r.range(0.2, 1.15) * h, fw = r.range(0.08, 0.18) * h, fh = fw * r.range(0.7, 1.3);
          g.save(); g.translate(fx, fy); g.rotate(r.range(-0.2, 0.2));
          g.fillStyle = dark ? '#1c1a18' : P.paper; g.fillRect(-fw / 2, -fh / 2, fw, fh);
          g.strokeStyle = inkA(0.8); g.lineWidth = Math.max(1, h / 300); g.strokeRect(-fw / 2, -fh / 2, fw, fh);
          if (r.chance(0.6)) { g.globalAlpha = 0.6; hatch(g, -fw / 2 + 2, -fh / 2 + 2, fw - 4, fh * r.range(0.3, 0.9), r.range(0, 3), 3, 0.7, ink); }
          g.restore();
        }
        figure(g, '_axiom', x, y, h, dark ? '#050505' : P.ink, r, { wind: 0.1, outline: dark ? P.paper : null, outlineAlpha: 0.45 });
        break;
      }
      case 'aletheia': {
        const m = axiomMask(W, H, x, y, h, '#000');
        const ring = offscreen(W, H), q = ring.getContext('2d');
        const k = Math.max(1.5, h / 180);
        for (const [dx, dy] of [[k, 0], [-k, 0], [0, k], [0, -k], [k, k], [-k, -k], [k, -k], [-k, k]]) q.drawImage(m, dx, dy);
        q.globalCompositeOperation = 'destination-out'; q.drawImage(m, 0, 0);
        q.globalCompositeOperation = 'source-in'; q.fillStyle = ink; q.fillRect(0, 0, W, H);
        g.drawImage(ring, 0, 0);
        break;
      }
      case 'ozymandias': {
        g.fillStyle = dark ? '#050505' : P.ink;
        g.fillRect(x - h * 0.3, y - h * 0.06, h * 0.6, h * 0.08);
        drawFigure(g, '_axiom', x, y - h * 0.06, h * 0.94, dark ? '#050505' : P.ink, { wind: 0 });
        g.fillStyle = inkA(0.8);
        for (let i = 0; i < 160; i++) { g.beginPath(); g.arc(r.range(0, W), r.range(0, H), r.range(0.5, 2.2), 0, TAU); g.fill(); }
        break;
      }
      case 'kyklos': {
        g.strokeStyle = inkA(0.35); g.lineWidth = 1;
        for (let k = 1; k <= 3; k++) {
          const rr = h * 0.28 * k; g.beginPath(); g.arc(x, y - h * 0.5, rr, 0, TAU); g.stroke();
          const n = 4 + k * 3;
          for (let i = 0; i < n; i++) { const a = (i / n) * TAU + k; drawFigure(g, '_axiom', x + Math.cos(a) * rr, y - h * 0.5 + Math.sin(a) * rr + h * 0.06 * (1.2 - k * 0.25), h * (0.34 - k * 0.07), inkA(0.9 - k * 0.2), { wind: 0.1 }); }
        }
        drawFigure(g, '_axiom', x, y - h * 0.18, h * 0.5, dark ? '#050505' : P.ink, { wind: 0.1 });
        break;
      }
      case 'kenoma': {
        const m = axiomMask(W, H, x, y, h, P.paper);
        g.shadowColor = dark ? P.paper : '#ffffff'; g.shadowBlur = h * 0.04;
        g.drawImage(m, 0, 0); g.shadowBlur = 0; g.drawImage(m, 0, 0);
        break;
      }
      case 'gestalt': {
        for (let i = 0; i < 9; i++) { g.globalAlpha = dark ? 0.16 : 0.3; drawFigure(g, '_axiom', x + (i - 4) * h * 0.06, y + Math.abs(i - 4) * h * 0.01, h * (1 - Math.abs(i - 4) * 0.04), dark ? P.paper : P.ink, { flip: i % 2 === 0, wind: 0.2 + i * 0.05 }); }
        break;
      }
      case 'echos': {
        for (let i = 5; i >= 0; i--) { g.globalAlpha = (1 - i * 0.16) * (dark ? 0.55 : 1); drawFigure(g, '_axiom', x - i * h * 0.16, y, h * (1 - i * 0.05), dark ? P.paper : P.ink, { wind: 0.2 }); }
        break;
      }
      case 'morphos': {
        const forms = ['_axiom', 'anubis_general', 'sekhmet_general', 'ishtar_general', 'loki_general'];
        forms.forEach((t, i) => { g.globalAlpha = 0.34; drawFigure(g, t, x + (i - 2) * h * 0.03, y, h * (0.92 + i * 0.03), dark ? '#050505' : P.ink, { flip: i % 2 === 1 }); });
        break;
      }
      case 'nous': {
        figure(g, '_axiom', x, y, h, dark ? '#050505' : P.ink, r, { wind: 0.1, outline: dark ? P.paper : null, outlineAlpha: 0.45 });
        const hx = x, hy = y - h * 0.92;
        g.fillStyle = dark ? '#050505' : P.ink; g.beginPath(); g.arc(hx, hy, h * 0.09, 0, TAU); g.fill();
        g.strokeStyle = ink; g.lineWidth = Math.max(1, h / 260);
        for (let k = 1; k <= 4; k++) { g.beginPath(); g.arc(hx, hy, h * 0.09 * (1 + k * 0.45), 0, TAU); g.stroke(); }
        for (let i = 0; i < 24; i++) { const a = (i / 24) * TAU; g.beginPath(); g.moveTo(hx + Math.cos(a) * h * 0.12, hy + Math.sin(a) * h * 0.12); g.lineTo(hx + Math.cos(a) * h * 0.3, hy + Math.sin(a) * h * 0.3); g.stroke(); }
        break;
      }
      case 'ananke': default: {
        g.strokeStyle = inkA(0.55); g.lineWidth = Math.max(0.8, h / 400);
        const hy = y - h * 0.5;
        for (let i = 0; i < 36; i++) { const ex = r.chance(0.5) ? r.pick([0, W]) : r.range(0, W), ey = ex === 0 || ex === W ? r.range(0, H) : r.pick([0, H]); g.beginPath(); g.moveTo(ex, ey); g.quadraticCurveTo((ex + x) / 2, (ey + hy) / 2 + r.range(-30, 30), x + r.range(-0.1, 0.1) * h, hy + r.range(-0.3, 0.2) * h); g.stroke(); }
        figure(g, '_axiom', x, y, h, dark ? '#050505' : P.ink, r, { wind: 0, outline: dark ? P.paper : null, outlineAlpha: 0.45 });
      }
    }
    g.restore();
  }

  // Multitudes / ejércitos a distancia.
  function crowd(g, W, H, baseY, P, rng, o) {
    o = o || {};
    const color = o.color || P.ink;
    const rows = o.rows || 3;
    for (let r = 0; r < rows; r++) {
      const y = baseY + r * H * 0.03;
      const s = H * (o.size || 0.045) * (1 + r * 0.35);
      const n = Math.floor(W / (s * (o.spacing || 0.55)));
      for (let i = 0; i < n; i++) {
        const x = (i + rng.range(-0.3, 0.3)) * s * (o.spacing || 0.55) + (r % 2) * s * 0.27;
        g.fillStyle = color;
        g.beginPath(); g.arc(x, y - s * 0.86, s * 0.12, 0, TAU); g.fill();
        g.beginPath(); g.moveTo(x - s * 0.16, y - s * 0.74); g.lineTo(x + s * 0.16, y - s * 0.74); g.lineTo(x + s * 0.2, y); g.lineTo(x - s * 0.2, y); g.fill();
        if (o.spears && rng.chance(0.7)) { g.fillRect(x + s * 0.18, y - s * 1.35, Math.max(1, s * 0.04), s * 1.35); }
        if (o.shields && rng.chance(0.8)) { g.beginPath(); g.ellipse(x - s * 0.08, y - s * 0.42, s * 0.2, s * 0.26, 0, 0, TAU); g.fill(); }
      }
    }
  }

  function horsemen(g, x, y, s, P, color) {
    g.fillStyle = color || P.ink;
    g.beginPath(); g.ellipse(x, y - s * 0.55, s * 0.5, s * 0.22, 0, 0, TAU); g.fill();
    for (const lx of [-0.35, -0.2, 0.2, 0.35]) g.fillRect(x + lx * s, y - s * 0.5, Math.max(1, s * 0.06), s * 0.5);
    g.beginPath(); g.moveTo(x + s * 0.4, y - s * 0.62); g.lineTo(x + s * 0.72, y - s * 0.95); g.lineTo(x + s * 0.78, y - s * 0.85); g.lineTo(x + s * 0.48, y - s * 0.5); g.fill();
    g.beginPath(); g.arc(x - s * 0.02, y - s * 1.1, s * 0.11, 0, TAU); g.fill();
    g.fillRect(x - s * 0.1, y - s * 1.0, s * 0.2, s * 0.35);
  }

  // Figuras fantasma translúcidas (tras la Llave 9).
  function ghosts(g, W, H, baseY, P, rng, n) {
    g.save(); g.globalAlpha = 0.22;
    for (let i = 0; i < n; i++) {
      const x = rng.range(W * 0.05, W * 0.95), h = rng.range(H * 0.18, H * 0.3);
      figure(g, null, x, baseY + rng.range(0, H * 0.05), h, P.paper, rng);
    }
    g.restore();
  }

  function floatingRocks(g, W, H, P, rng, n, color) {
    for (let i = 0; i < n; i++) {
      const x = rng.range(0, W), y = rng.range(H * 0.1, H * 0.55), s = rng.range(W * 0.015, W * 0.05);
      g.fillStyle = color || P.ink;
      g.beginPath(); g.moveTo(x - s, y); g.lineTo(x - s * 0.4, y - s * 0.5); g.lineTo(x + s * 0.7, y - s * 0.3); g.lineTo(x + s, y + s * 0.2); g.lineTo(x, y + s * 0.9); g.closePath(); g.fill();
    }
  }

  // ------------------------------------------------------------ efectos
  function speedLines(g, W, H, P, rng, o) {
    o = o || {};
    const ang = o.angle == null ? rng.range(-0.25, 0.25) : o.angle;
    const ca = Math.cos(ang), sa = Math.sin(ang);
    const n = o.n || Math.floor(W / 7);
    const color = o.color || P.ink;
    g.save(); g.globalAlpha = o.alpha || 0.85;
    for (let i = 0; i < n; i++) {
      const off = rng.range(-H * 0.7, H * 0.7);
      const len = rng.range(W * 0.25, W * 0.9);
      const start = rng.range(-W * 0.2, W * 0.9);
      const x1 = W / 2 + ca * (start - W / 2) - sa * off, y1 = H / 2 + sa * (start - W / 2) + ca * off;
      brush(g, x1, y1, x1 + ca * len, y1 + sa * len, rng.range(0.5, 2.6) * Math.max(1, W / 500), color);
    }
    g.restore();
  }

  function focusLines(g, W, H, P, rng, o) {
    o = o || {};
    const cx = W * (o.cx == null ? 0.5 : o.cx), cy = H * (o.cy == null ? 0.5 : o.cy);
    const inner = Math.min(W, H) * (o.inner || 0.3);
    const outer = Math.hypot(W, H);
    const n = o.n || 150;
    g.fillStyle = o.color || P.ink;
    g.beginPath();
    for (let i = 0; i < n; i++) {
      const a = (i / n) * TAU + rng.range(-0.02, 0.02);
      const r0 = inner * rng.range(0.9, 1.6);
      const wdt = rng.range(0.004, 0.018);
      g.moveTo(cx + Math.cos(a) * r0, cy + Math.sin(a) * r0);
      g.lineTo(cx + Math.cos(a - wdt) * outer, cy + Math.sin(a - wdt) * outer);
      g.lineTo(cx + Math.cos(a + wdt) * outer, cy + Math.sin(a + wdt) * outer);
      g.closePath();
    }
    g.fill();
  }

  // Destello de impacto: estallido blanco con líneas de choque en negativo.
  function flash(g, W, H, P, rng, o) {
    o = o || {};
    const cx = W * (o.cx || 0.5), cy = H * (o.cy || 0.46);
    const R = Math.hypot(W, H) * 0.62;
    g.save();
    const gr = g.createRadialGradient(cx, cy, 0, cx, cy, R * 0.6);
    gr.addColorStop(0, 'rgba(255,253,247,1)'); gr.addColorStop(0.28, 'rgba(255,253,247,0.92)'); gr.addColorStop(1, 'rgba(255,253,247,0)');
    g.fillStyle = gr; g.fillRect(0, 0, W, H);
    g.fillStyle = P.ink;
    for (let i = 0; i < 150; i++) {
      const a = rng.range(0, TAU), r0 = R * rng.range(0.16, 0.34), w = R * rng.range(0.002, 0.011);
      const px = -Math.sin(a) * w, py = Math.cos(a) * w;
      g.globalAlpha = rng.range(0.55, 0.95);
      g.beginPath(); g.moveTo(cx + Math.cos(a) * R + px, cy + Math.sin(a) * R + py); g.lineTo(cx + Math.cos(a) * r0, cy + Math.sin(a) * r0); g.lineTo(cx + Math.cos(a) * R - px, cy + Math.sin(a) * R - py); g.fill();
    }
    g.globalAlpha = 1;
    if (o.accent) { g.strokeStyle = hexA(P.accent, 0.55); g.lineWidth = Math.max(2, W / 160); g.beginPath(); g.arc(cx, cy, R * 0.12, 0, TAU); g.stroke(); g.lineWidth /= 2; g.beginPath(); g.arc(cx, cy, R * 0.2, 0, TAU); g.stroke(); }
    g.restore();
  }


  function lightning(g, x, y, len, P, rng, o) {
    o = o || {};
    const pts = [[x, y]];
    let cx = x, cy = y;
    const segs = 11;
    for (let i = 0; i < segs; i++) { cx += rng.range(-len * 0.08, len * 0.08); cy += len / segs; pts.push([cx, cy]); }
    const path = () => { g.beginPath(); pts.forEach(([px, py], i) => (i ? g.lineTo(px, py) : g.moveTo(px, py))); };
    g.save(); g.lineCap = 'round'; g.lineJoin = 'round';
    if (o.glow) { g.shadowColor = o.glow; g.shadowBlur = len * 0.08; }
    g.strokeStyle = o.core || P.paper; g.lineWidth = Math.max(2, len / 90); path(); g.stroke();
    g.restore();
    if (o.branch !== false) {
      for (let i = 2; i < pts.length - 2; i += 3) if (rng.chance(0.6)) lightning(g, pts[i][0], pts[i][1], len * 0.3, P, rng, Object.assign({}, o, { branch: false }));
    }
  }

  function divineRays(g, W, H, P, rng, o) {
    o = o || {};
    const sx = W * (o.sx == null ? 0.5 : o.sx), sy = o.sy == null ? -H * 0.1 : o.sy * H;
    g.save(); g.globalCompositeOperation = 'lighter';
    for (let i = 0; i < 12; i++) {
      const a = Math.PI / 2 + rng.range(-0.9, 0.9), wd = rng.range(0.02, 0.07);
      g.fillStyle = `rgba(255,252,240,${rng.range(0.06, 0.16)})`;
      g.beginPath(); g.moveTo(sx, sy);
      g.lineTo(sx + Math.cos(a - wd) * H * 2, sy + Math.sin(a - wd) * H * 2);
      g.lineTo(sx + Math.cos(a + wd) * H * 2, sy + Math.sin(a + wd) * H * 2);
      g.closePath(); g.fill();
    }
    g.restore();
  }

  function glow(g, x, y, r, color, alpha) {
    const grd = g.createRadialGradient(x, y, 0, x, y, r);
    grd.addColorStop(0, color); grd.addColorStop(1, 'rgba(0,0,0,0)');
    g.save(); g.globalAlpha = alpha == null ? 1 : alpha; g.fillStyle = grd; g.fillRect(x - r, y - r, r * 2, r * 2); g.restore();
  }

  function sparkles(g, W, H, P, rng, n, color) {
    g.fillStyle = color || P.paper;
    for (let i = 0; i < n; i++) {
      const x = rng.range(0, W), y = rng.range(0, H), s = rng.range(1, Math.max(2, W / 150));
      g.beginPath(); g.moveTo(x, y - s * 2); g.lineTo(x + s * 0.4, y); g.lineTo(x, y + s * 2); g.lineTo(x - s * 0.4, y); g.closePath(); g.fill();
      g.beginPath(); g.moveTo(x - s * 2, y); g.lineTo(x, y + s * 0.4); g.lineTo(x + s * 2, y); g.lineTo(x, y - s * 0.4); g.closePath(); g.fill();
    }
  }

  function inkSplatter(g, W, H, P, rng, o) {
    o = o || {};
    const cx = W * (o.cx || rng.range(0.3, 0.7)), cy = H * (o.cy || rng.range(0.3, 0.7));
    const color = o.color || P.ink;
    g.fillStyle = color;
    const R = Math.min(W, H) * 0.12;
    g.beginPath();
    for (let i = 0; i <= 24; i++) { const a = (i / 24) * TAU, r = R * rng.range(0.55, 1.1); i ? g.lineTo(cx + Math.cos(a) * r, cy + Math.sin(a) * r) : g.moveTo(cx + Math.cos(a) * r, cy + Math.sin(a) * r); }
    g.fill();
    for (let i = 0; i < 26; i++) {
      const a = rng.range(0, TAU), d = R * rng.range(1.1, 3.2), s = R * rng.range(0.03, 0.14);
      g.beginPath(); g.arc(cx + Math.cos(a) * d, cy + Math.sin(a) * d, s, 0, TAU); g.fill();
      if (rng.chance(0.4)) brush(g, cx + Math.cos(a) * R * 0.8, cy + Math.sin(a) * R * 0.8, cx + Math.cos(a) * d, cy + Math.sin(a) * d, s * 1.2, color);
    }
  }

  function distort(g, canvas, W, H, rng, strength) {
    const slices = 10;
    for (let i = 0; i < slices; i++) {
      if (!rng.chance(0.5)) continue;
      const y = rng.range(0, H), h = rng.range(H * 0.004, H * 0.02), dx = rng.range(-1, 1) * W * 0.018 * strength;
      try { g.drawImage(canvas, 0, y, W, h, dx, y, W, h); } catch (e) { /* lienzo sin datos */ }
    }
  }

  // ------------------------------------------------------------- clima
  function weatherFx(g, W, H, kind, P, rng, dark) {
    const ink = dark ? P.paper : P.ink;
    const u = Math.max(1, W / 450);
    switch (kind) {
      case 'lluvia': case 'tormenta': {
        g.save(); g.globalAlpha = dark ? 0.5 : 0.45; g.strokeStyle = ink; g.lineWidth = 0.8 * u;
        g.beginPath();
        for (let i = 0; i < W / 3; i++) { const x = rng.range(-W * 0.1, W * 1.1), y = rng.range(-H * 0.1, H), l = rng.range(H * 0.04, H * 0.1); g.moveTo(x, y); g.lineTo(x - l * 0.22, y + l); }
        g.stroke(); g.restore();
        break;
      }
      case 'nieve': {
        g.fillStyle = P.paper;
        for (let i = 0; i < W / 3.5; i++) { const x = rng.range(0, W), y = rng.range(0, H), r = rng.range(0.6, 2.8) * u; g.beginPath(); g.arc(x, y, r, 0, TAU); g.fill(); }
        if (!dark) { g.strokeStyle = P.ink; g.lineWidth = 0.4 * u; for (let i = 0; i < W / 14; i++) { const x = rng.range(0, W), y = rng.range(0, H), r = rng.range(1.2, 2.6) * u; g.beginPath(); g.arc(x, y, r, 0, TAU); g.stroke(); } }
        break;
      }
      case 'ceniza': {
        g.fillStyle = ink; g.save(); g.globalAlpha = 0.55;
        for (let i = 0; i < W / 5; i++) { const x = rng.range(0, W), y = rng.range(0, H), s = rng.range(0.6, 2.2) * u; g.fillRect(x, y, s * 1.6, s); }
        g.restore();
        break;
      }
      case 'arena': {
        g.save(); g.globalAlpha = 0.4; g.strokeStyle = ink; g.lineWidth = 0.7 * u;
        g.beginPath();
        for (let i = 0; i < W / 6; i++) { const x = rng.range(-W * 0.2, W), y = rng.range(0, H), l = rng.range(W * 0.05, W * 0.2); g.moveTo(x, y); g.lineTo(x + l, y + l * 0.05); }
        g.stroke(); g.restore();
        break;
      }
      case 'brasas': {
        for (let i = 0; i < W / 12; i++) { const x = rng.range(0, W), y = rng.range(0, H), r = rng.range(0.8, 2.4) * u; glow(g, x, y, r * 4, hexA(P.accent, 0.6), 0.7); g.fillStyle = P.paper; g.beginPath(); g.arc(x, y, r * 0.6, 0, TAU); g.fill(); }
        break;
      }
      case 'niebla': case 'humo': {
        for (let i = 0; i < 6; i++) {
          const y = rng.range(H * 0.3, H), h = rng.range(H * 0.08, H * 0.2);
          const grd = g.createLinearGradient(0, y - h, 0, y + h);
          const c = dark ? '220,220,215' : '245,243,236';
          grd.addColorStop(0, `rgba(${c},0)`); grd.addColorStop(0.5, `rgba(${c},${kind === 'humo' ? 0.35 : 0.5})`); grd.addColorStop(1, `rgba(${c},0)`);
          g.fillStyle = grd; g.fillRect(0, y - h, W, h * 2);
        }
        break;
      }
      default: break;
    }
  }

  function hexA(hex, a) {
    const h = String(hex).replace('#', '');
    if (h.length !== 6) return `rgba(200,40,40,${a})`;
    const n = parseInt(h, 16);
    return `rgba(${(n >> 16) & 255},${(n >> 8) & 255},${n & 255},${a})`;
  }

  // ------------------------------------------------------------- escenas
  function horizonFor(shot, rng) {
    const base = { splash: 0.6, ancho: 0.64, vertical: 0.74, normal: 0.62, primer_plano: 0.8, detalle: 0.72 }[shot] || 0.62;
    return base + rng.range(-0.03, 0.03);
  }

  const SCENES = {};

  SCENES.fortaleza_noche = (g, W, H, p, r, E) => {
    const P = E.P, hy = H * horizonFor(p.shot, r);
    sky(g, W, H, hy, 'noche', P, r);
    silhouetteRidge(g, W, H, hy, H * 0.06, r, '#1c1a18', { detail: 3 });
    tone(g, 0, hy, W, H - hy, (x, y) => 0.12 + ((y - hy) / (H - hy)) * 0.12, { color: P.paper });
    const cx = W * r.range(0.42, 0.58), cy = lerp(hy, H, 0.42), rx = W * (p.shot === 'ancho' || p.shot === 'splash' ? 0.42 : 0.5), ry = (H - hy) * 0.32;
    stoneRing(g, W, H, cx, cy, rx, ry, P, r, { dark: true, circles: true, glow: p.intensity >= 3, glowColor: E.accentOn ? P.accent : P.paper });
    if (p.intensity >= 3 || E.ritual) smokeColumns(g, W, H, Array.from({ length: 7 }, () => r.range(W * 0.12, W * 0.88)), cy, 0, P, r);
    for (let i = 0; i < 5; i++) flame(g, cx + r.range(-rx * 0.9, rx * 0.9), cy + r.range(-ry * 0.4, ry * 0.8), H * 0.012, P, E.accentOn);
  };

  SCENES.fortaleza_dia = (g, W, H, p, r, E) => {
    const P = E.P, hy = H * horizonFor(p.shot, r);
    sky(g, W, H, hy, p.time === 'noche' ? 'amanecer' : p.time, P, r, { accent: E.accentOn });
    silhouetteRidge(g, W, H, hy, H * 0.05, r, P.ink, { detail: 3 });
    fill(g, P.paper, 0, hy, W, H - hy);
    groundTone(g, W, H, hy, P, 0.08, 0.28);
    cracks(g, W, H, hy, P, r, 6);
    const cx = W * 0.5, cy = lerp(hy, H, 0.4), rx = W * 0.44, ry = (H - hy) * 0.3;
    stoneRing(g, W, H, cx, cy, rx, ry, P, r, { circles: false });
    for (let i = 0; i < 8; i++) tent(g, cx + r.range(-rx * 0.8, rx * 0.8), cy + r.range(-ry * 0.2, ry * 0.7), W * 0.04, H * 0.035, P, false);
  };

  SCENES.campamento_noche = (g, W, H, p, r, E) => {
    const P = E.P, hy = H * horizonFor(p.shot, r);
    fill(g, P.ink, 0, 0, W, H);
    const fx = W * r.range(0.42, 0.58), fy = lerp(hy, H, 0.55);
    glow(g, fx, fy, Math.min(W, H) * 0.6, E.accentOn ? hexA(P.accent, 0.45) : 'rgba(245,243,236,0.35)');
    tone(g, 0, 0, W, H, (x, y) => clamp(0.55 - Math.hypot(x - fx, (y - fy) * 1.4) / Math.max(W, H), 0, 0.5), { color: P.paper });
    for (let i = 0; i < 4; i++) tent(g, r.range(0, W), hy + r.range(0, H * 0.06), W * 0.12, H * 0.13, P, i % 2 === 0);
    const n = 9;
    for (let i = 0; i < n; i++) {
      const a = Math.PI * (0.05 + (i / (n - 1)) * 0.9);
      const x = fx + Math.cos(a + Math.PI) * W * 0.3, y = fy + Math.sin(a) * H * 0.06 + H * 0.02;
      const s = H * 0.13 * (0.8 + Math.sin(a) * 0.3);
      g.fillStyle = '#050505';
      g.beginPath(); g.arc(x, y - s * 0.8, s * 0.13, 0, TAU); g.fill();
      g.beginPath(); g.moveTo(x - s * 0.24, y); g.quadraticCurveTo(x, y - s * 0.95, x + s * 0.24, y); g.fill();
    }
    flame(g, fx, fy, H * 0.05, P, E.accentOn);
    weatherFx(g, W, H, 'brasas', P, r, true);
  };

  SCENES.consejo_mapa = (g, W, H, p, r, E) => {
    const P = E.P;
    fill(g, P.ink, 0, 0, W, H);
    const ty = H * 0.55;
    glow(g, W * 0.5, ty, Math.max(W, H) * 0.7, 'rgba(245,243,236,0.28)');
    g.fillStyle = '#d9d5cb';
    g.beginPath(); g.moveTo(W * 0.18, ty); g.lineTo(W * 0.82, ty); g.lineTo(W * 1.05, H * 0.98); g.lineTo(-W * 0.05, H * 0.98); g.closePath(); g.fill();
    g.save(); g.clip();
    tone(g, 0, ty, W, H - ty, (x, y) => 0.12 + ((y - ty) / (H - ty)) * 0.25, { color: P.ink });
    g.strokeStyle = P.ink; g.lineWidth = Math.max(1, W / 360);
    for (let i = 0; i < 5; i++) { g.beginPath(); ridgePath(g, W, lerp(ty, H, r.range(0.2, 0.9)), H * 0.05, r, 4); g.stroke(); }
    for (let i = 0; i < 6; i++) crackLines(g, r.range(W * 0.2, W * 0.8), r.range(ty, H), W * 0.12, r.range(0, TAU), r, 1, P.ink, 0);
    g.restore();
    for (let i = 0; i < 3; i++) flame(g, r.range(W * 0.05, W * 0.95), r.range(H * 0.12, H * 0.3), H * 0.02, P, E.accentOn);
    // marcas de territorios sobre la losa: el mapa de piedra
    g.strokeStyle = hexA(P.ink, 0.75); g.lineWidth = Math.max(1.2, W / 300);
    for (let i = 0; i < 10; i++) {
      const mx = lerp(W * 0.26, W * 0.74, r()), my = lerp(ty + (H - ty) * 0.15, H * 0.9, r()), k = W * 0.012;
      g.beginPath(); g.moveTo(mx - k, my - k); g.lineTo(mx + k, my + k); g.moveTo(mx + k, my - k); g.lineTo(mx - k, my + k); g.stroke();
    }
    // consejeros en el borde del encuadre, de hombros para arriba y mirando la mesa
    for (const side of [-1, 1]) figure(g, null, side < 0 ? W * 0.05 : W * 0.95, H * 1.32, H * 0.95, '#050505', r, { flip: side > 0, wind: 0 });
  };

  function desertBase(g, W, H, p, r, E, crimson) {
    const P = E.P, hy = H * horizonFor(p.shot, r);
    sky(g, W, H, hy, p.time, P, r, { accent: E.accentOn });
    const dark = p.time === 'noche';
    dunes(g, W, H, hy, P, r, 3, dark);
    if (crimson) {
      g.save(); g.globalCompositeOperation = 'multiply';
      g.fillStyle = hexA(P.accent, 0.55); g.fillRect(0, hy - H * 0.05, W, H);
      g.restore();
    }
    if (!dark) cracks(g, W, H, hy, P, r, 3);
    return hy;
  }

  SCENES.desierto = (g, W, H, p, r, E) => { desertBase(g, W, H, p, r, E, false); };

  SCENES.desierto_carmesi = (g, W, H, p, r, E) => {
    const P = E.P;
    const hy = desertBase(g, W, H, p, r, E, true);
    if (p.weather === 'arena' || p.intensity >= 4) {
      const cx = W * r.range(0.3, 0.7);
      g.save(); g.globalAlpha = 0.85;
      for (let i = 0; i < 40; i++) {
        const t = i / 40, y = lerp(hy + H * 0.05, 0, t), w = lerp(W * 0.05, W * 0.22, t);
        g.strokeStyle = i % 2 ? hexA(P.accent, 0.8) : P.ink; g.lineWidth = Math.max(1, W / 300);
        g.beginPath(); g.ellipse(cx + Math.sin(t * 9) * W * 0.03, y, w, H * 0.012, 0, 0, TAU); g.stroke();
      }
      g.restore();
    }
  };

  SCENES.velo_eden = (g, W, H, p, r, E) => {
    const P = E.P, hy = H * horizonFor(p.shot, r);
    sky(g, W, H, hy, 'noche', P, r);
    // cortina de aurora
    for (let i = 0; i < W / 3; i++) {
      const x = (i / (W / 3)) * W + r.range(-2, 2);
      const top = hy - H * (0.35 + 0.25 * Math.sin(x / W * 7 + r() * 0.4)) * r.range(0.8, 1.1);
      const grd = g.createLinearGradient(0, top, 0, hy);
      const a = r.range(0.05, 0.28);
      grd.addColorStop(0, 'rgba(245,243,236,0)');
      grd.addColorStop(0.7, `rgba(245,243,236,${a})`);
      grd.addColorStop(1, E.accentOn ? hexA(P.accent, a + 0.1) : `rgba(245,243,236,${a + 0.15})`);
      g.fillStyle = grd; g.fillRect(x, top, r.range(1, 4), hy - top);
    }
    if (p.shot === 'vertical' || p.shot === 'splash') {
      const ix = W * 0.5, iy = H * 0.14, iw = W * 0.34;
      g.fillStyle = '#d8d4ca';
      g.beginPath(); g.moveTo(ix - iw, iy); g.lineTo(ix + iw, iy); g.lineTo(ix + iw * 0.3, iy + H * 0.12); g.lineTo(ix, iy + H * 0.18); g.lineTo(ix - iw * 0.4, iy + H * 0.1); g.closePath(); g.fill();
      for (let i = -3; i <= 3; i++) column(g, ix + i * iw * 0.24, iy, iw * 0.04, H * 0.06, P, { color: '#d8d4ca' });
    }
    fill(g, '#141210', 0, hy, W, H - hy);
    tone(g, 0, hy, W, H - hy, (x, y) => 0.1 + (1 - (y - hy) / (H - hy)) * 0.15, { color: P.paper });
  };

  SCENES.olimpo_salon = (g, W, H, p, r, E) => {
    const P = E.P;
    fill(g, P.paper, 0, 0, W, H);
    const vx = W * 0.5, vy = H * 0.42;
    tone(g, 0, 0, W, H, (x, y) => clamp(Math.hypot(x - vx, y - vy) / Math.max(W, H) * 0.9, 0, 0.6), { color: P.ink });
    g.strokeStyle = P.ink; g.lineWidth = Math.max(1, W / 500);
    for (let i = -8; i <= 8; i++) { g.beginPath(); g.moveTo(vx, vy); g.lineTo(vx + i * W * 0.25, H); g.stroke(); }
    for (let k = 1; k <= 7; k++) { const y = lerp(vy, H, Math.pow(k / 7, 1.7)); g.beginPath(); g.moveTo(0, y); g.lineTo(W, y); g.stroke(); }
    for (let k = 7; k >= 0; k--) {
      const t = Math.pow(k / 7, 1.3), s = lerp(0.12, 1, t);
      for (const side of [-1, 1]) {
        const x = vx + side * lerp(W * 0.06, W * 0.52, t);
        column(g, x, lerp(vy + H * 0.04, H * 1.02, t), W * 0.06 * s, lerp(H * 0.14, H * 1.05, t), P, { shade: 0.28 });
      }
    }
    // trono
    g.fillStyle = P.ink;
    g.fillRect(vx - W * 0.03, vy - H * 0.05, W * 0.06, H * 0.08);
    g.fillRect(vx - W * 0.045, vy + H * 0.02, W * 0.09, H * 0.012);
    divineRays(g, W, H, P, r, { sx: 0.5, sy: -0.05 });
  };

  SCENES.olimpo_cielo = (g, W, H, p, r, E) => {
    const P = E.P;
    fill(g, P.paper, 0, 0, W, H);
    tone(g, 0, 0, W, H, (x, y) => 0.08 + (1 - y / H) * 0.32, { color: P.ink });
    // la isla flota alta: su base nunca baja a la altura de las cabezas
    const ix = W * r.range(0.35, 0.65), iy = H * 0.15, iw = W * 0.38;
    g.fillStyle = P.ink;
    g.beginPath(); g.moveTo(ix - iw, iy); g.lineTo(ix + iw, iy);
    g.lineTo(ix + iw * 0.5, iy + H * 0.06); g.lineTo(ix + iw * 0.15, iy + H * 0.15); g.lineTo(ix - iw * 0.2, iy + H * 0.1); g.lineTo(ix - iw * 0.6, iy + H * 0.05); g.closePath(); g.fill();
    for (let i = -4; i <= 4; i++) column(g, ix + i * iw * 0.2, iy, iw * 0.05, H * 0.1, P, { shade: 0.2 });
    for (let i = 0; i < 6; i++) cloud(g, r.range(0, W), r.range(H * 0.55, H * 1.0), r.range(W * 0.3, W * 0.6), r.range(H * 0.1, H * 0.18), P, r, false);
    if (p.effect === 'relampago' || p.intensity >= 4) lightning(g, r.range(W * 0.2, W * 0.8), iy + H * 0.05, H * 0.5, P, r, { core: P.paper, glow: E.accentOn ? P.accent : '#ffffff' });
  };

  SCENES.cupula_salon = (g, W, H, p, r, E) => {
    const P = E.P;
    fill(g, P.ink, 0, 0, W, H);
    const cy = H * 0.72;
    tone(g, 0, 0, W, H, (x, y) => clamp(0.35 - Math.abs(y - H * 0.45) / H * 0.6, 0, 0.35), { color: P.paper });
    for (let i = 0; i < 9; i++) {
      const x = (i + 0.5) / 9 * W, h = H * r.range(0.7, 1.0);
      g.fillStyle = '#1a1816'; g.fillRect(x - W * 0.025, H - h, W * 0.05, h);
    }
    g.strokeStyle = P.paper; g.globalAlpha = 0.5; g.lineWidth = Math.max(1, W / 500);
    for (let k = 1; k <= 5; k++) { g.beginPath(); g.ellipse(W * 0.5, cy, W * 0.1 * k, H * 0.025 * k, 0, 0, TAU); g.stroke(); }
    g.globalAlpha = 1;
    const seats = 6;
    for (let i = 0; i < seats; i++) {
      const a = Math.PI * (1.08 + (i / (seats - 1)) * 0.84), x = W * 0.5 + Math.cos(a) * W * 0.36, y = cy + Math.sin(a) * H * 0.1;
      g.fillStyle = '#2a2724'; g.fillRect(x - W * 0.025, y - H * 0.1, W * 0.05, H * 0.1);
    }
    weatherFx(g, W, H, 'niebla', P, r, true);
  };

  SCENES.mar_estrecho = (g, W, H, p, r, E) => {
    const P = E.P, hy = H * horizonFor(p.shot, r) * 0.9;
    sky(g, W, H, hy, p.time, P, r, { accent: E.accentOn });
    const dark = p.time === 'noche';
    fill(g, dark ? P.ink : P.paper, 0, hy, W, H - hy);
    tone(g, 0, hy, W, H - hy, (x, y) => (dark ? 0.1 : 0.12) + ((y - hy) / (H - hy)) * 0.2, { color: dark ? P.paper : P.ink });
    waves(g, W, H, hy, P, r, { dark });
    for (const side of [-1, 1]) {
      const x0 = side < 0 ? 0 : W, cw = W * r.range(0.16, 0.26);
      g.fillStyle = P.ink;
      g.beginPath(); g.moveTo(x0, hy - H * 0.22);
      g.lineTo(x0 - side * cw * 0.6, hy - H * 0.16); g.lineTo(x0 - side * cw, hy + H * 0.02); g.lineTo(x0 - side * cw * 0.7, H); g.lineTo(x0, H); g.closePath(); g.fill();
    }
    const n = p.intensity >= 3 ? 6 : 3;
    for (let i = 0; i < n; i++) ship(g, r.range(W * 0.25, W * 0.75), lerp(hy, H, r.range(0.1, 0.5)), W * r.range(0.035, 0.07), P, r, dark);
    // corrientes
    g.strokeStyle = dark ? P.paper : P.ink; g.lineWidth = Math.max(1, W / 420);
    for (let i = 0; i < 4; i++) { const cx = r.range(W * 0.3, W * 0.7), cy = lerp(hy, H, r.range(0.4, 0.9)); g.beginPath(); for (let t = 0; t < 14; t += 0.2) { const rr = t * W * 0.006; g.lineTo(cx + Math.cos(t) * rr, cy + Math.sin(t) * rr * 0.35); } g.stroke(); }
  };

  SCENES.mar_tormenta = (g, W, H, p, r, E) => {
    const P = E.P, hy = H * horizonFor(p.shot, r) * 0.85;
    fill(g, P.ink, 0, 0, W, H);
    tone(g, 0, 0, W, hy, (x, y) => 0.15 + Math.abs(Math.sin(x / W * 5 + y / H * 3)) * 0.12, { color: P.paper });
    for (let i = 0; i < 4; i++) cloud(g, r.range(0, W), r.range(H * 0.05, hy * 0.6), W * 0.5, H * 0.14, P, r, true);
    waves(g, W, H, hy, P, r, { dark: true, storm: true, rows: 11 });
    g.fillStyle = '#050505';
    g.beginPath(); g.moveTo(W, hy - H * 0.3); g.lineTo(W * 0.72, hy - H * 0.26); g.lineTo(W * 0.62, hy + H * 0.1); g.lineTo(W * 0.66, H); g.lineTo(W, H); g.closePath(); g.fill();
    if (p.effect === 'relampago' || p.intensity >= 4) lightning(g, r.range(W * 0.1, W * 0.5), 0, hy, P, r, { glow: E.accentOn ? P.accent : '#ffffff' });
    weatherFx(g, W, H, 'lluvia', P, r, true);
  };

  SCENES.caverna = (g, W, H, p, r, E) => {
    const P = E.P;
    fill(g, P.ink, 0, 0, W, H);
    const ox = W * r.range(0.4, 0.6), oy = H * 0.45, ow = W * 0.28, oh = H * 0.42;
    glow(g, ox, oy, Math.max(W, H) * 0.55, 'rgba(245,243,236,0.35)');
    g.fillStyle = '#e8e5de';
    g.beginPath();
    for (let i = 0; i <= 40; i++) { const a = (i / 40) * TAU, rr = 1 + (r() - 0.5) * 0.25; const x = ox + Math.cos(a) * ow * rr, y = oy + Math.sin(a) * oh * rr; i ? g.lineTo(x, y) : g.moveTo(x, y); }
    g.fill();
    g.save(); g.clip();
    tone(g, ox - ow * 1.2, oy - oh * 1.2, ow * 2.4, oh * 2.4, (x, y) => clamp(Math.hypot((x - ox) / ow, (y - oy) / oh) - 0.4, 0, 1) * 0.7, { color: P.ink });
    g.restore();
    g.fillStyle = P.ink;
    for (let i = 0; i < 14; i++) { const x = r.range(0, W), h = r.range(H * 0.05, H * 0.22); g.beginPath(); g.moveTo(x - W * 0.02, 0); g.lineTo(x, h); g.lineTo(x + W * 0.02, 0); g.fill(); }
    g.strokeStyle = P.paper; g.globalAlpha = 0.5; g.lineWidth = Math.max(1, W / 450);
    for (let i = 0; i < 8; i++) { const x = r.range(0, W), y = r.range(H * 0.6, H); g.beginPath(); g.moveTo(x, y); g.lineTo(x + W * 0.02, y - H * 0.06); g.lineTo(x + W * 0.035, y); g.stroke(); }
    g.globalAlpha = 1;
  };

  SCENES.cielo_obsidiana = (g, W, H, p, r, E) => {
    const P = E.P;
    fill(g, P.ink, 0, 0, W, H);
    for (let i = 0; i < 26; i++) {
      const x = r.range(0, W), y = r.range(0, H * 0.8), s = r.range(W * 0.05, W * 0.16);
      g.fillStyle = `rgba(245,243,236,${r.range(0.04, 0.16)})`;
      g.beginPath(); g.moveTo(x, y - s); g.lineTo(x + s * 0.6, y + s * 0.2); g.lineTo(x - s * 0.5, y + s * 0.4); g.closePath(); g.fill();
    }
    g.strokeStyle = E.accentOn ? P.accent : '#bfbab0'; g.lineWidth = Math.max(3, W / 60); g.lineCap = 'round';
    g.beginPath();
    for (let t = 0; t <= 1; t += 0.02) { const x = lerp(W * 0.05, W * 0.95, t), y = H * 0.35 + Math.sin(t * 9) * H * 0.1; t ? g.lineTo(x, y) : g.moveTo(x, y); }
    g.stroke();
    g.strokeStyle = '#8f8a80'; g.lineWidth = Math.max(1, W / 350);
    for (let t = 0; t <= 1; t += 0.03) { const x = lerp(W * 0.05, W * 0.95, t), y = H * 0.35 + Math.sin(t * 9) * H * 0.1; g.beginPath(); g.moveTo(x, y); g.lineTo(x - W * 0.03, y - H * 0.06); g.stroke(); }
    const bx = W * 0.5, by = H;
    g.fillStyle = '#0a0908';
    for (let k = 0; k < 5; k++) { const w = W * (0.5 - k * 0.08), h = H * 0.05; g.fillRect(bx - w / 2, by - h * (k + 1), w, h); }
  };

  SCENES.desfiladero = (g, W, H, p, r, E) => {
    const P = E.P;
    sky(g, W, H, H * 0.5, p.time === 'noche' ? 'noche' : 'dia', P, r);
    for (const side of [-1, 1]) {
      g.fillStyle = P.ink; g.beginPath();
      const x0 = side < 0 ? -2 : W + 2;
      g.moveTo(x0, -2);
      for (let i = 0; i <= 20; i++) { const y = (i / 20) * H, x = W * 0.5 + side * W * (0.12 + 0.06 * Math.sin(i * 0.9) + r.range(0, 0.05)) + side * (y / H) * W * 0.02; g.lineTo(x, y); }
      g.lineTo(x0, H + 2); g.closePath(); g.fill();
      g.save(); g.clip();
      g.globalAlpha = 0.35; hatch(g, side < 0 ? 0 : W * 0.5, 0, W * 0.5, H, side < 0 ? 70 : 110, Math.max(4, W / 70), Math.max(0.8, W / 700), P.paper);
      g.restore();
    }
    fill(g, '#2a2724', W * 0.3, H * 0.86, W * 0.4, H * 0.14);
    if ((p.characters || []).includes('ejercito_humano') || p.intensity >= 3) crowd(g, W, H, H * 0.9, P, r, { rows: 2, size: 0.06, shields: true, spears: true, color: '#0a0908' });
  };

  SCENES.forja = (g, W, H, p, r, E) => {
    const P = E.P, hy = H * 0.66;
    fill(g, P.ink, 0, 0, W, H);
    glow(g, W * 0.5, hy, Math.max(W, H) * 0.7, hexA(P.accent, 0.55));
    silhouetteRidge(g, W, H, hy, H * 0.4, r, '#0a0908', { detail: 4, jag: H * 0.02 });
    for (let i = 0; i < 3; i++) { const x = r.range(W * 0.2, W * 0.8); g.strokeStyle = hexA(P.accent, 0.9); g.lineWidth = Math.max(2, W / 150); g.beginPath(); g.moveTo(x, hy - H * 0.3); g.bezierCurveTo(x + W * 0.02, hy - H * 0.15, x - W * 0.04, hy, x, H); g.stroke(); }
    g.fillStyle = '#050505';
    g.beginPath(); g.moveTo(W * 0.3, H); g.lineTo(W * 0.34, H * 0.84); g.lineTo(W * 0.26, H * 0.8); g.lineTo(W * 0.72, H * 0.8); g.lineTo(W * 0.66, H * 0.84); g.lineTo(W * 0.7, H); g.closePath(); g.fill();
    weatherFx(g, W, H, 'brasas', P, r, true);
    weatherFx(g, W, H, 'humo', P, r, true);
  };

  SCENES.llanura_quemada = (g, W, H, p, r, E) => {
    const P = E.P, hy = H * horizonFor(p.shot, r);
    fill(g, P.paper, 0, 0, W, H);
    tone(g, 0, 0, W, hy, (x, y) => 0.55 + Math.sin(x / W * 4 + y / H * 6) * 0.12, { color: P.ink });
    for (let i = 0; i < 3; i++) cloud(g, r.range(0, W), r.range(H * 0.05, hy * 0.5), W * 0.6, H * 0.12, P, r, true);
    fill(g, '#2b2825', 0, hy, W, H - hy);
    tone(g, 0, hy, W, H - hy, (x, y) => 0.1 + ((y - hy) / (H - hy)) * 0.1, { color: P.paper });
    for (let i = 0; i < 16; i++) { const x = r.range(0, W), y = lerp(hy, H, r.range(0.05, 1)), h = lerp(H * 0.02, H * 0.14, (y - hy) / (H - hy)); g.fillStyle = '#060606'; g.beginPath(); g.moveTo(x - h * 0.2, y); g.lineTo(x - h * 0.12, y - h); g.lineTo(x, y - h * 0.7); g.lineTo(x + h * 0.1, y - h * 1.1); g.lineTo(x + h * 0.2, y); g.fill(); }
    if (p.effect === 'relampago' || p.weather === 'tormenta' || p.intensity >= 4) {
      for (let i = 0; i < 3; i++) { const x = r.range(W * 0.1, W * 0.9); g.save(); g.shadowColor = E.accentOn ? P.accent : '#fff'; g.shadowBlur = W * 0.02; g.fillStyle = P.paper; g.fillRect(x, 0, Math.max(2, W / 200), hy); g.restore(); }
    }
    weatherFx(g, W, H, 'ceniza', P, r, false);
  };

  SCENES.bosque_estacas = (g, W, H, p, r, E) => {
    const P = E.P, hy = H * horizonFor(p.shot, r);
    fill(g, '#d9d6ce', 0, 0, W, H);
    tone(g, 0, 0, W, H, (x, y) => 0.18 + (y / H) * 0.12, { color: P.ink });
    for (let layer = 0; layer < 3; layer++) {
      const col = ['#8e8a82', '#4a4743', P.ink][layer];
      const n = [22, 14, 8][layer];
      for (let i = 0; i < n; i++) {
        const x = r.range(0, W), base = lerp(hy, H, layer * 0.3 + r.range(0, 0.15)), h = lerp(H * 0.2, H * 0.7, layer / 2) * r.range(0.8, 1.2);
        if (r.chance(0.3)) bareTree(g, x, base, h, P, r, col); else stake(g, x, base, h, P, r, col);
      }
      weatherFx(g, W, H, 'niebla', P, r, false);
    }
  };

  SCENES.bosque_nevado = (g, W, H, p, r, E) => {
    const P = E.P, hy = H * horizonFor(p.shot, r);
    fill(g, P.paper, 0, 0, W, H);
    tone(g, 0, 0, W, hy, (x, y) => 0.2 + (y / hy) * 0.1, { color: P.ink });
    for (let layer = 0; layer < 3; layer++) {
      const col = ['#a09c94', '#56534e', P.ink][layer];
      const n = [18, 11, 6][layer];
      for (let i = 0; i < n; i++) pine(g, r.range(-W * 0.05, W * 1.05), lerp(hy, H * 0.95, layer * 0.35 + r.range(0, 0.1)), lerp(H * 0.2, H * 0.55, layer / 2) * r.range(0.8, 1.15), P, col);
    }
    fill(g, P.paper, 0, H * 0.9, W, H * 0.1);
    weatherFx(g, W, H, 'nieve', P, r, false);
  };

  SCENES.paso_nevado = (g, W, H, p, r, E) => {
    const P = E.P, hy = H * horizonFor(p.shot, r);
    fill(g, P.paper, 0, 0, W, H);
    tone(g, 0, 0, W, hy, (x, y) => 0.3 - (y / hy) * 0.15, { color: P.ink });
    for (const side of [-1, 1]) {
      g.beginPath();
      const x0 = side < 0 ? -2 : W + 2;
      g.moveTo(x0, H * 0.05);
      for (let i = 0; i <= 12; i++) { const t = i / 12; g.lineTo(lerp(x0, W * 0.5 + side * W * 0.1, t) + r.range(-W * 0.02, W * 0.02), lerp(H * 0.08, hy, t) + r.range(-H * 0.02, H * 0.02)); }
      g.lineTo(W * 0.5 + side * W * 0.1, H); g.lineTo(x0, H); g.closePath();
      g.fillStyle = P.ink; g.fill();
      g.save(); g.clip();
      g.fillStyle = P.paper;
      for (let i = 0; i < 18; i++) { const x = r.range(0, W), y = r.range(H * 0.05, H); g.beginPath(); g.moveTo(x, y); g.lineTo(x + W * 0.06 * side, y + H * 0.02); g.lineTo(x - W * 0.02 * side, y + H * 0.03); g.fill(); }
      g.restore();
    }
    fill(g, P.paper, 0, hy, W, H - hy);
    tone(g, 0, hy, W, H - hy, (x, y) => 0.06 + ((y - hy) / (H - hy)) * 0.14, { color: P.ink });
    weatherFx(g, W, H, 'nieve', P, r, false);
  };

  SCENES.inframundo = (g, W, H, p, r, E) => {
    const P = E.P;
    fill(g, P.ink, 0, 0, W, H);
    tone(g, 0, 0, W, H, (x, y) => 0.06 + Math.abs(Math.sin(y / H * 12 + x / W)) * 0.06, { color: P.paper });
    for (let i = 0; i < 7; i++) { const x = (i + 0.5) / 7 * W + r.range(-W * 0.03, W * 0.03), w = W * 0.05; g.fillStyle = '#161412'; g.fillRect(x - w / 2, 0, w, H * 0.78); }
    for (let i = 0; i < 4; i++) { const dx = r.range(W * 0.1, W * 0.9), dy = r.range(H * 0.2, H * 0.5); g.fillStyle = '#050505'; g.fillRect(dx - W * 0.05, dy, W * 0.1, H * 0.2); g.fillStyle = 'rgba(245,243,236,0.5)'; g.fillRect(dx + W * 0.01, dy, Math.max(1, W / 250), H * 0.2); }
    for (let i = 0; i < 5; i++) { const x1 = r.range(0, W), x2 = x1 + r.range(W * 0.2, W * 0.5); chain(g, x1, r.range(0, H * 0.2), x2, r.range(0, H * 0.2), H * r.range(0.1, 0.25), P, '#6d6962'); }
    const ry = H * 0.8;
    for (let k = 0; k < 6; k++) { g.strokeStyle = `rgba(245,243,236,${0.08 + k * 0.03})`; g.lineWidth = Math.max(1, W / 300); g.beginPath(); for (let x = 0; x <= W; x += W / 40) { const y = ry + k * H * 0.03 + Math.sin(x / W * 10 + k) * H * 0.008; x ? g.lineTo(x, y) : g.moveTo(x, y); } g.stroke(); }
    for (let i = 0; i < 10; i++) glow(g, r.range(0, W), r.range(H * 0.3, H * 0.9), W * 0.03, 'rgba(245,243,236,0.5)');
  };

  SCENES.campo_batalla = (g, W, H, p, r, E) => {
    const P = E.P, hy = H * horizonFor(p.shot, r);
    sky(g, W, H, hy, p.time, P, r, { accent: E.accentOn });
    const dark = p.time === 'noche';
    silhouetteRidge(g, W, H, hy, H * 0.05, r, dark ? '#1c1a18' : '#8f8b83', { detail: 3 });
    fill(g, dark ? P.ink : P.paper, 0, hy, W, H - hy);
    groundTone(g, W, H, hy, P, dark ? 0.08 : 0.12, dark ? 0.2 : 0.32, dark ? { color: P.paper } : null);
    const c = dark ? '#050505' : P.ink;
    crowd(g, W, H, hy + H * 0.04, P, r, { rows: 2, size: 0.035, spears: true, color: dark ? '#3c3935' : '#55524d' });
    crowd(g, W, H, lerp(hy, H, 0.55), P, r, { rows: 2, size: 0.06, spears: true, shields: true, color: c });
    weatherFx(g, W, H, p.weather === 'ninguno' ? 'arena' : p.weather, P, r, dark);
  };

  SCENES.estepa = (g, W, H, p, r, E) => {
    const P = E.P, hy = H * horizonFor(p.shot, r);
    sky(g, W, H, hy, p.time, P, r, { accent: E.accentOn });
    silhouetteRidge(g, W, H, hy, H * 0.04, r, '#9a968e', { detail: 2 });
    fill(g, P.paper, 0, hy, W, H - hy);
    groundTone(g, W, H, hy, P, 0.06, 0.2);
    g.strokeStyle = P.ink; g.lineWidth = Math.max(0.7, W / 700);
    for (let i = 0; i < W / 3; i++) { const x = r.range(0, W), y = lerp(hy, H, r()), h = lerp(H * 0.004, H * 0.03, (y - hy) / (H - hy)); g.beginPath(); g.moveTo(x, y); g.lineTo(x + r.range(-h, h) * 0.4, y - h); g.stroke(); }
    const cols = 5;
    for (let c = 0; c < cols; c++) {
      const x0 = r.range(W * 0.05, W * 0.9), y0 = lerp(hy, H, r.range(0.05, 0.3));
      g.save(); g.globalAlpha = 0.5; weatherFx(g, W, H, 'arena', P, r, false); g.restore();
      for (let i = 0; i < 4; i++) horsemen(g, x0 + i * W * 0.018, y0, H * 0.035, P, P.ink);
    }
  };

  SCENES.murallas = (g, W, H, p, r, E) => {
    const P = E.P, hy = H * horizonFor(p.shot, r);
    const overexposed = E.chapter === 12 && !E.dimmed;
    if (overexposed) { fill(g, P.paper, 0, 0, W, H); divineRays(g, W, H, P, r, { sx: 0.7, sy: -0.05 }); }
    else sky(g, W, H, hy, p.time, P, r, { accent: E.accentOn });
    wallLine(g, W, hy + H * 0.08, H * 0.16, P, r, { towers: 3, banners: true, lines: true, color: overexposed ? '#4a4743' : P.ink });
    fill(g, overexposed ? '#e2dfd7' : '#2b2825', 0, hy + H * 0.08, W, H);
    if (!overexposed) tone(g, 0, hy + H * 0.08, W, H, (x, y) => 0.1, { color: P.paper });
    if (overexposed) { g.save(); g.globalCompositeOperation = 'screen'; g.fillStyle = 'rgba(255,250,230,0.35)'; g.fillRect(0, 0, W, H); g.restore(); }
  };

  SCENES.aldea = (g, W, H, p, r, E) => {
    const P = E.P, hy = H * horizonFor(p.shot, r);
    sky(g, W, H, hy, p.time, P, r, { accent: E.accentOn });
    fill(g, p.time === 'noche' ? P.ink : P.paper, 0, hy, W, H - hy);
    groundTone(g, W, H, hy, P, 0.1, 0.25, p.time === 'noche' ? { color: P.paper } : null);
    for (let i = 0; i < 7; i++) house(g, r.range(0, W), lerp(hy, H, r.range(0.05, 0.4)), W * r.range(0.07, 0.12), H * r.range(0.06, 0.1), P, p.time === 'noche' && r.chance(0.6));
    weatherFx(g, W, H, p.weather, P, r, p.time === 'noche');
  };

  SCENES.ruinas = (g, W, H, p, r, E) => {
    const P = E.P, hy = H * horizonFor(p.shot, r);
    sky(g, W, H, hy, p.time, P, r, { accent: E.accentOn });
    const dark = p.time === 'noche';
    fill(g, dark ? P.ink : P.paper, 0, hy, W, H - hy);
    groundTone(g, W, H, hy, P, 0.12, 0.3, dark ? { color: P.paper } : null);
    for (let i = 0; i < 6; i++) column(g, r.range(W * 0.05, W * 0.95), lerp(hy, H, r.range(0.1, 0.4)), W * r.range(0.04, 0.07), H * r.range(0.2, 0.45), P, { shade: 0.3, broken: r.range(0.35, 0.8), bg: dark ? P.ink : P.paper });
    g.fillStyle = dark ? '#3c3935' : P.ink;
    for (let i = 0; i < 16; i++) { const x = r.range(0, W), y = lerp(hy, H, r.range(0.3, 1)), s = r.range(W * 0.01, W * 0.04); g.beginPath(); g.moveTo(x - s, y); g.lineTo(x - s * 0.3, y - s * 0.6); g.lineTo(x + s * 0.8, y - s * 0.4); g.lineTo(x + s, y); g.fill(); }
  };

  SCENES.vacio = (g, W, H, p, r, E) => {
    const P = E.P;
    fill(g, '#000000', 0, 0, W, H);
    g.strokeStyle = 'rgba(245,243,236,0.06)'; g.lineWidth = Math.max(1, W / 500);
    const cx = W * 0.5, cy = H * 0.55;
    for (let k = 1; k < 14; k++) { g.beginPath(); g.ellipse(cx, cy, W * 0.06 * k, H * 0.03 * k, 0, 0, TAU); g.stroke(); }
    tone(g, 0, 0, W, H, (x, y) => (r() < 0.5 ? 0.04 : 0), { color: P.paper, s: Math.max(3, W / 90) });
  };

  SCENES.mapa_mundo = (g, W, H, p, r, E) => {
    const P = E.P;
    fill(g, '#e9e5da', 0, 0, W, H);
    tone(g, 0, 0, W, H, (x, y) => clamp(Math.hypot(x - W / 2, y - H / 2) / Math.max(W, H) - 0.25, 0, 0.4), { color: P.ink });
    g.strokeStyle = 'rgba(13,12,11,0.25)'; g.lineWidth = Math.max(0.7, W / 700);
    for (let i = 1; i < 8; i++) { g.beginPath(); g.moveTo((i / 8) * W, 0); g.lineTo((i / 8) * W, H); g.stroke(); g.beginPath(); g.moveTo(0, (i / 8) * H); g.lineTo(W, (i / 8) * H); g.stroke(); }
    for (let k = 0; k < 4; k++) {
      const cx = r.range(W * 0.2, W * 0.8), cy = r.range(H * 0.2, H * 0.8), R = Math.min(W, H) * r.range(0.15, 0.3);
      const f = fbm1(r, 5);
      g.beginPath();
      for (let i = 0; i <= 80; i++) { const a = (i / 80) * TAU, rr = R * (0.6 + f(i / 80) * 0.7); const x = cx + Math.cos(a) * rr, y = cy + Math.sin(a) * rr * 0.75; i ? g.lineTo(x, y) : g.moveTo(x, y); }
      g.closePath(); g.fillStyle = '#d2cdbf'; g.fill(); g.strokeStyle = P.ink; g.lineWidth = Math.max(1.2, W / 350); g.stroke();
      g.save(); g.clip(); g.globalAlpha = 0.4; hatch(g, cx - R, cy - R, R * 2, R * 2, 45, Math.max(3, W / 120), 0.6, P.ink); g.restore();
    }
    g.strokeStyle = P.ink; g.lineWidth = Math.max(1, W / 400);
    const rx = W * 0.88, ry = H * 0.14, rr = Math.min(W, H) * 0.07;
    g.beginPath(); g.arc(rx, ry, rr, 0, TAU); g.stroke();
    for (let i = 0; i < 4; i++) { const a = i * Math.PI / 2; g.beginPath(); g.moveTo(rx, ry); g.lineTo(rx + Math.cos(a) * rr * 1.4, ry + Math.sin(a) * rr * 1.4); g.stroke(); }
  };

  const MOOD_ABSTRACT = {
    calma: (g, W, H, P, r) => { fill(g, P.paper, 0, 0, W, H); tone(g, 0, 0, W, H, (x, y) => 0.1 + (y / H) * 0.25, { color: P.ink }); },
    tension: (g, W, H, P, r) => { fill(g, P.paper, 0, 0, W, H); g.globalAlpha = 0.85; hatch(g, 0, 0, W, H, 62, Math.max(4, W / 60), Math.max(1, W / 380), P.ink); g.globalAlpha = 1; },
    accion: (g, W, H, P, r) => { fill(g, P.paper, 0, 0, W, H); speedLines(g, W, H, P, r, { n: Math.floor(W / 4) }); },
    impacto: (g, W, H, P, r) => { fill(g, P.paper, 0, 0, W, H); focusLines(g, W, H, P, r, { inner: 0.22, n: 220 }); },
    duelo: (g, W, H, P, r) => { fill(g, P.ink, 0, 0, W, H); g.globalAlpha = 0.35; for (let i = 0; i < W / 5; i++) { const x = r.range(0, W); brush(g, x, r.range(0, H * 0.4), x + r.range(-3, 3), r.range(H * 0.5, H), r.range(0.5, 2), P.paper); } g.globalAlpha = 1; },
    misterio: (g, W, H, P, r) => { fill(g, P.ink, 0, 0, W, H); tone(g, 0, 0, W, H, (x, y) => clamp(0.4 - Math.hypot(x - W / 2, y - H / 2) / Math.max(W, H), 0, 0.4), { color: P.paper }); },
    terror: (g, W, H, P, r) => { fill(g, P.ink, 0, 0, W, H); g.strokeStyle = P.paper; for (let i = 0; i < 26; i++) { g.lineWidth = r.range(0.5, 2); g.beginPath(); let x = r.range(0, W), y = 0; g.moveTo(x, y); while (y < H) { x += r.range(-W * 0.04, W * 0.04); y += H * r.range(0.04, 0.1); g.lineTo(x, y); } g.stroke(); } },
    triunfo: (g, W, H, P, r) => { fill(g, P.paper, 0, 0, W, H); g.fillStyle = P.ink; const cx = W / 2, cy = H * 1.1; for (let i = 0; i < 40; i++) { const a = Math.PI + (i / 40) * Math.PI, w = 0.018; g.beginPath(); g.moveTo(cx, cy); g.lineTo(cx + Math.cos(a - w) * H * 2, cy + Math.sin(a - w) * H * 2); g.lineTo(cx + Math.cos(a + w) * H * 2, cy + Math.sin(a + w) * H * 2); g.fill(); } },
  };
  SCENES.abstracto = (g, W, H, p, r, E) => { (MOOD_ABSTRACT[p.mood] || MOOD_ABSTRACT.calma)(g, W, H, E.P, r); };

  // ------------------------------------------------------ objetos (detalle)
  const OBJECTS = [
    { re: /tablilla|arcilla|ankh/i, draw: (g, W, H, P, r) => { const w = W * 0.42, h = H * 0.5, x = W / 2, y = H / 2; g.save(); g.translate(x, y); g.rotate(-0.08); g.fillStyle = '#cbc5b6'; g.beginPath(); g.moveTo(-w / 2, -h / 2); g.lineTo(w / 2, -h / 2 + 6); g.lineTo(w / 2 - 8, h / 2); g.lineTo(-w / 2 + 5, h / 2 - 4); g.closePath(); g.fill(); g.strokeStyle = P.ink; g.lineWidth = 2; g.stroke(); g.lineWidth = 1.2; for (let i = 0; i < 7; i++) { g.beginPath(); for (let k = 0; k < 8; k++) { const px = -w * 0.4 + k * w * 0.1, py = -h * 0.35 + i * h * 0.1; g.moveTo(px, py); g.lineTo(px + 4, py + 3); g.moveTo(px + 2, py); g.lineTo(px + 2, py + 5); } g.stroke(); } g.lineWidth = w * 0.035; g.beginPath(); g.ellipse(0, h * 0.14, w * 0.07, h * 0.08, 0, 0, TAU); g.moveTo(0, h * 0.22); g.lineTo(0, h * 0.4); g.moveTo(-w * 0.1, h * 0.27); g.lineTo(w * 0.1, h * 0.27); g.stroke(); g.strokeStyle = P.paper; g.lineWidth = 3; g.beginPath(); g.moveTo(-w * 0.02, h * 0.05); g.lineTo(w * 0.03, h * 0.2); g.lineTo(-w * 0.01, h * 0.42); g.stroke(); g.restore(); } },
    { re: /anillo|sello real/i, draw: (g, W, H, P) => { const R = Math.min(W, H) * 0.2; g.strokeStyle = P.ink; g.lineWidth = R * 0.28; g.beginPath(); g.arc(W / 2, H / 2, R, 0, TAU); g.stroke(); g.fillStyle = P.ink; g.beginPath(); g.ellipse(W / 2, H / 2 - R * 1.1, R * 0.45, R * 0.32, 0, 0, TAU); g.fill(); g.strokeStyle = P.paper; g.lineWidth = 2; g.beginPath(); for (let i = 0; i < 8; i++) { const a = (i / 8) * TAU; g.moveTo(W / 2, H / 2 - R * 1.1); g.lineTo(W / 2 + Math.cos(a) * R * 0.3, H / 2 - R * 1.1 + Math.sin(a) * R * 0.22); } g.stroke(); } },
    { re: /espejo/i, draw: (g, W, H, P) => { const R = Math.min(W, H) * 0.3; g.fillStyle = '#cfcac0'; g.beginPath(); g.arc(W / 2, H / 2, R, 0, TAU); g.fill(); g.lineWidth = R * 0.1; g.strokeStyle = P.ink; g.stroke(); tone(g, W / 2 - R, H / 2 - R, R * 2, R * 2, (x, y) => (Math.hypot(x - W / 2, y - H / 2) < R ? 0.25 : 0), { color: P.ink }); } },
    { re: /fragmento|cristal/i, draw: (g, W, H, P, r) => { const cx = W / 2, cy = H / 2, s = Math.min(W, H) * 0.28; g.fillStyle = '#e8e4da'; g.beginPath(); g.moveTo(cx, cy - s); g.lineTo(cx + s * 0.45, cy - s * 0.1); g.lineTo(cx + s * 0.2, cy + s); g.lineTo(cx - s * 0.4, cy + s * 0.3); g.closePath(); g.fill(); g.strokeStyle = P.ink; g.lineWidth = 2; g.stroke(); g.beginPath(); g.moveTo(cx, cy - s); g.lineTo(cx - s * 0.05, cy + s * 0.3); g.lineTo(cx + s * 0.2, cy + s); g.stroke(); sparkles(g, W, H, P, r, 8, P.paper); } },
    { re: /balanza/i, draw: (g, W, H, P) => { const cx = W / 2, cy = H * 0.35, s = Math.min(W, H) * 0.3; g.strokeStyle = P.ink; g.lineWidth = s * 0.05; g.beginPath(); g.moveTo(cx, cy); g.lineTo(cx, cy + s * 1.3); g.moveTo(cx - s, cy); g.lineTo(cx + s, cy); g.stroke(); for (const k of [-1, 1]) { g.beginPath(); g.moveTo(cx + k * s, cy); g.lineTo(cx + k * s - s * 0.3, cy + s * 0.6); g.moveTo(cx + k * s, cy); g.lineTo(cx + k * s + s * 0.3, cy + s * 0.6); g.stroke(); g.fillStyle = P.ink; g.beginPath(); g.ellipse(cx + k * s, cy + s * 0.62, s * 0.34, s * 0.08, 0, 0, Math.PI); g.fill(); } } },
    { re: /diario|libro|cuaderno|reporte/i, draw: (g, W, H, P) => { const cx = W / 2, cy = H / 2, w = W * 0.3, h = H * 0.34; g.fillStyle = '#e9e5da'; g.strokeStyle = P.ink; g.lineWidth = 2; for (const k of [-1, 1]) { g.beginPath(); g.moveTo(cx, cy - h / 2); g.quadraticCurveTo(cx + k * w * 0.5, cy - h / 2 - 8, cx + k * w, cy - h / 2); g.lineTo(cx + k * w, cy + h / 2); g.quadraticCurveTo(cx + k * w * 0.5, cy + h / 2 - 8, cx, cy + h / 2); g.closePath(); g.fill(); g.stroke(); } g.lineWidth = 1; for (let i = 0; i < 8; i++) { const y = cy - h * 0.35 + i * h * 0.09; g.beginPath(); g.moveTo(cx + w * 0.12, y); g.lineTo(cx + w * 0.85, y); g.stroke(); } } },
    { re: /herida|sangr|vendaje/i, draw: (g, W, H, P, r) => { fill(g, '#d8d3c8', 0, 0, W, H); tone(g, 0, 0, W, H, () => 0.22, { color: P.ink }); inkSplatter(g, W, H, P, r, { cx: 0.5, cy: 0.5, color: hexA(P.accent, 0.9) }); } },
    { re: /escudo|lanza|espada|naginata|arma|hoja/i, draw: (g, W, H, P) => { g.save(); g.translate(W / 2, H / 2); g.rotate(-0.6); const L = Math.max(W, H) * 0.7; g.fillStyle = '#d6d2c8'; g.beginPath(); g.moveTo(-L / 2, -L * 0.02); g.lineTo(L * 0.42, -L * 0.03); g.lineTo(L / 2, 0); g.lineTo(L * 0.42, L * 0.03); g.lineTo(-L / 2, L * 0.02); g.closePath(); g.fill(); g.strokeStyle = P.ink; g.lineWidth = 2; g.stroke(); g.fillStyle = P.ink; g.fillRect(-L / 2 - L * 0.12, -L * 0.018, L * 0.12, L * 0.036); g.fillRect(-L / 2, -L * 0.06, L * 0.02, L * 0.12); g.restore(); } },
  ];

  function detailObject(g, W, H, text, P, r) {
    const obj = OBJECTS.find(o => o.re.test(text || ''));
    if (!obj) return false;
    fill(g, P.paper, 0, 0, W, H);
    focusLines(g, W, H, P, r, { inner: 0.36, n: 110 });
    obj.draw(g, W, H, P, r);
    return true;
  }

  // ------------------------------------------------------ viñeta completa
  const GODS = new Set(Object.keys(LOOK).filter(k => LOOK[k].god));

  function paintPanel(canvas, meta, env) {
    setDensity(canvas);
    const g = canvas.getContext('2d');
    const W = canvas.width, H = canvas.height;
    const p = Object.assign({ scene: 'abstracto', time: 'dia', weather: 'ninguno', shot: 'normal', effect: 'ninguno', intensity: 2, characters: [], focus: '', mood: 'calma', palette: 'claro', accent: false }, meta);
    const P = { ink: env.ink || '#0d0c0b', paper: env.paper || '#f3f1ea', accent: env.accent || '#b3242a' };
    const r = makeRng(env.seed || 'x');
    const E = { P, accentOn: !!p.accent, chapter: env.chapter, dimmed: env.dimmed, ritual: env.ritual };
    g.save();
    g.clearRect(0, 0, W, H);

    let painted = false;
    if (p.shot === 'detalle') painted = detailObject(g, W, H, env.text, P, r);
    if (!painted) {
      const fn = SCENES[p.scene] || SCENES.abstracto;
      if (p.shot === 'primer_plano' && p.scene !== 'abstracto') {
        // fondo simplificado para primeros planos
        fn(g, W, H, Object.assign({}, p, { shot: 'primer_plano', intensity: Math.min(p.intensity, 2) }), r, E);
        g.save(); g.globalAlpha = 0.55; fill(g, p.palette === 'oscuro' || p.time === 'noche' || p.time === 'interior' ? P.ink : P.paper, 0, 0, W, H); g.restore();
      } else {
        fn(g, W, H, p, r, E);
      }
    }

    const dark = isDarkScene(p);
    const figColor = dark ? '#050505' : P.ink;

    // mundo roto
    if (env.ws) {
      const outdoor = !['cupula_salon', 'olimpo_salon', 'consejo_mapa', 'inframundo', 'caverna', 'vacio', 'abstracto', 'mapa_mundo'].includes(p.scene);
      if (env.ws.gravity && outdoor && p.shot !== 'primer_plano' && p.shot !== 'detalle' && makeRng('grav' + env.seed).chance(0.45)) floatingRocks(g, W, H, P, r, 3, dark ? '#2a2724' : '#5a5650');
      if (env.ws.ghosts && outdoor && ['campo_batalla', 'paso_nevado', 'desfiladero', 'fortaleza_noche', 'fortaleza_dia'].includes(p.scene)) ghosts(g, W, H, H * 0.92, P, r, 5);
    }

    // clima de fondo (niebla, humo, ceniza) detrás de las figuras
    const selfWeather = ['campamento_noche', 'forja', 'llanura_quemada', 'bosque_nevado', 'paso_nevado', 'mar_tormenta', 'bosque_estacas', 'cupula_salon', 'campo_batalla', 'aldea'];
    const backWeather = ['niebla', 'humo', 'ceniza'].includes(p.weather);
    if (backWeather && !selfWeather.includes(p.scene) && !painted) weatherFx(g, W, H, p.weather, P, r, dark);

    // efectos de fondo (detrás de multitudes y figuras): líneas de acción, destello, rayos, luz
    {
      const fx = p.effect;
      if (fx === 'lineas_velocidad') speedLines(g, W, H, P, r, { color: dark ? P.paper : P.ink, alpha: 0.75 });
      else if (fx === 'lineas_foco') focusLines(g, W, H, P, r, { color: dark ? P.paper : P.ink, inner: 0.3, n: 140 });
      else if (fx === 'destello') flash(g, W, H, P, r, { accent: E.accentOn, cx: env.fxAt && env.fxAt.x, cy: env.fxAt && env.fxAt.y });
      else if (fx === 'relampago') lightning(g, r.range(W * 0.2, W * 0.8), 0, H * 0.8, P, r, { glow: E.accentOn ? P.accent : '#ffffff' });
      else if (fx === 'luz_divina') divineRays(g, W, H, P, r, {});
      else if (fx === 'aura_fria') glow(g, W * 0.5, H * 0.55, Math.min(W, H) * 0.5, 'rgba(235,245,255,0.75)');
    }

    // multitudes: en escenas oscuras llevan contraluz para no perderse en el fondo
    const crowdLit = (baseY, o) => {
      const key = 'crowd' + (env.seed || '') + baseY.toFixed(0);
      if (dark) { g.save(); g.globalAlpha = 0.55; crowd(g, W, H, baseY - Math.max(1.5, 1.5 * DPX), P, makeRng(key), Object.assign({}, o, { color: P.paper })); g.restore(); }
      crowd(g, W, H, baseY, P, makeRng(key), o);
    };
    const chars = p.characters || [];
    if (!painted && p.shot !== 'primer_plano') {
      if (chars.includes('cambiantes')) {
        // la misma figura repetida: nueve rostros idénticos que avanzan
        for (let i = 0; i < 9; i++) {
          const depth = i % 3, x = W * (0.07 + i * 0.107), fh = H * (0.3 + depth * 0.05), fy = H * (0.9 + depth * 0.03);
          figure(g, null, x, fy, fh, figColor, r, { flip: i % 2 === 1, wind: 0.15, outline: P.paper, outlineAlpha: dark ? 0.5 : 0.9, seed: 'cambiante' });
          g.strokeStyle = P.paper; g.lineWidth = Math.max(1, fh / 90); g.lineCap = 'round';
          g.beginPath(); g.arc(x, fy - fh * 0.9, fh * 0.022, 0.25, Math.PI - 0.25); g.stroke();
        }
      }
      if (chars.includes('ejercito_divino') && !['desfiladero', 'campo_batalla', 'mar_estrecho', 'mar_tormenta'].includes(p.scene)) crowdLit(H * 0.97, { rows: 2, size: 0.07, spears: true, shields: true, color: figColor });
      if (chars.includes('ejercito_humano') && !['desfiladero', 'campo_batalla', 'mar_estrecho', 'mar_tormenta'].includes(p.scene)) crowdLit(H * 0.99, { rows: 1, size: 0.08, spears: true, color: figColor });
      if (chars.includes('muertos')) ghosts(g, W, H, H * 0.95, P, r, 6);
      if (chars.includes('civiles') || chars.includes('multitud')) crowdLit(H * 0.99, { rows: 1, size: 0.07, color: figColor, spacing: 0.9 });
    }

    // figura principal en silueta (si no hay ilustración)
    const focus = p.focus;
    if (!painted && focus === 'apeiron') { paintEye(canvas, 1, { accent: P.accent }); g.restore(); return { dark: true }; }
    if (!painted && p.shot !== 'detalle') {
      const hs = chars.filter(t => HERMANOS.has(t));
      const main = HERMANOS.has(focus) ? focus : null;
      hs.filter(t => t !== main).slice(0, 3).forEach((t, i) => hermano(g, t, W * (0.14 + i * 0.24 + (main ? 0 : 0.2)), H * 0.97, H * (main ? 0.42 : 0.6), W, H, P, r, dark));
      if (main) hermano(g, main, W * (env.focusX != null ? env.focusX : 0.62), H * 0.98, H * (p.shot === 'primer_plano' ? 0.95 : 0.7), W, H, P, r, dark);
    }
    if (!painted && focus && !LOOK[focus] && !HERMANOS.has(focus) && focus !== 'apeiron' && p.shot === 'primer_plano') {
      bust(g, focus, W, H, P, r, { color: dark ? '#050505' : P.ink, rim: E.accentOn ? P.accent : (dark ? P.paper : null), side: env.focusX != null && env.focusX > 0.55 ? 'right' : 'left' });
    }
    if (!painted && focus && !env.hasArt && LOOK[focus]) {
      if (p.shot === 'primer_plano') {
        bust(g, focus, W, H, P, r, { color: dark ? '#050505' : P.ink, rim: E.accentOn ? P.accent : (dark ? P.paper : null), side: env.focusX != null ? (env.focusX < 0.45 ? 'left' : env.focusX > 0.55 ? 'right' : 'center') : r.pick(['left', 'center', 'right']), eye: GODS.has(focus) || E.accentOn ? (E.accentOn ? P.accent : '#f5f1e6') : null });
      } else if (p.scene !== 'mapa_mundo' && p.scene !== 'vacio') {
        const god = GODS.has(focus);
        const scale = { splash: 0.5, ancho: 0.42, vertical: 0.62, normal: 0.52 }[p.shot] || 0.5;
        const h = H * scale * (god ? 1.35 : 1) * (LOOK[focus].small ? 0.85 : 1);
        const pickX = r.pick([0.3, 0.68, 0.5]);
        const x = W * (env.focusX != null ? env.focusX : pickX);
        const y = H * (god ? 0.99 : 0.96);
        if (god) glow(g, x, y - h * 0.6, h * 0.8, E.accentOn ? hexA(P.accent, 0.4) : 'rgba(245,243,236,0.25)');
        const pose = p.mood === 'accion' || p.mood === 'impacto' ? 'stride' : (p.mood === 'duelo' && p.intensity >= 3 && !god ? 'kneel' : 'stand');
        const rimC = E.accentOn ? P.accent : (dark ? P.paper : P.paper);
        figure(g, focus, x, y, h, figColor, r, { flip: x > W * 0.55, detail: true, pose, outline: P.paper, outlineAlpha: dark ? 0.55 : 0.95, rim: rimC, rimAlpha: dark || E.accentOn ? 0.9 : 0.7, lightX: x > W * 0.55 ? 1 : -1, eye: god ? (E.accentOn ? P.accent : '#f5f1e6') : null, wind: p.weather === 'tormenta' || p.weather === 'arena' ? 1 : 0.55 });
        const others = chars.filter(t => t !== focus && LOOK[t]).slice(0, 3);
        const slots = x < W * 0.4 ? [0.64, 0.84, 0.5] : x > W * 0.6 ? [0.34, 0.14, 0.5] : [0.16, 0.84, 0.31];
        others.forEach((t, i) => {
          const ox = W * slots[i];
          figure(g, t, ox, y + H * 0.01, h * 0.78 * (GODS.has(t) ? 1.3 : 1), figColor, r, { flip: ox > W / 2, outline: P.paper, outlineAlpha: dark ? 0.4 : 0.9, rim: dark ? P.paper : null, rimAlpha: 0.5, lightX: ox > W / 2 ? 1 : -1 });
        });
      }
    }

    // mundo: el Sol Oscuro (Llave 5) tiñe todo cielo abierto de rojo apagado
    if (env.dimmed && !painted && !['cupula_salon', 'olimpo_salon', 'consejo_mapa', 'inframundo', 'caverna', 'vacio', 'abstracto', 'mapa_mundo', 'forja'].includes(p.scene)) {
      g.save(); g.globalCompositeOperation = 'multiply';
      const sg = g.createLinearGradient(0, 0, 0, H);
      sg.addColorStop(0, 'rgba(120,24,20,0.55)'); sg.addColorStop(0.55, 'rgba(150,60,50,0.25)'); sg.addColorStop(1, 'rgba(255,255,255,0)');
      g.fillStyle = sg; g.fillRect(0, 0, W, H); g.restore();
    }

    // figura genérica cuando la viñeta habla de alguien sin silueta propia
    if (!painted && !(p.focus && (LOOK[p.focus] || HERMANOS.has(p.focus))) && !chars.some(t => LOOK[t]) && !['detalle', 'primer_plano'].includes(p.shot) && !['mapa_mundo', 'vacio'].includes(p.scene) && /vigía|oficial|mensajero|guerrero|soldado|centinela|explorador|jinete|sacerdote|arquero/i.test(env.text || '')) {
      const gx = W * (env.focusX != null ? env.focusX : 0.3);
      figure(g, null, gx, H * 0.97, H * 0.46, figColor, r, { flip: gx > W * 0.55, outline: P.paper, outlineAlpha: dark ? 0.5 : 0.9, rim: dark ? P.paper : null, rimAlpha: 0.6 });
    }

    // efectos de primer plano (encima de las figuras): impacto, grietas, sangre, distorsión
    const fx = p.effect;
    if (fx === 'grietas') { for (let i = 0; i < 4; i++) crackLines(g, r.range(0, W), r.range(0, H), Math.max(W, H) * 0.35, r.range(0, TAU), r, Math.max(1.5, W / 260), dark ? P.paper : P.ink, 2); }
    else if (fx === 'aura_fria') sparkles(g, W, H, P, r, 14, '#ffffff');
    else if (fx === 'distorsion') distort(g, canvas, W, H, r, 1);
    else if (fx === 'tinta_salpicada') inkSplatter(g, W, H, P, r, { cx: env.fxAt && env.fxAt.x, cy: env.fxAt && env.fxAt.y, color: E.accentOn ? hexA(P.accent, 0.95) : (dark ? P.paper : P.ink) });

    // clima (si la escena no lo dibujó ya)
    if (p.weather && p.weather !== 'ninguno' && !backWeather && !selfWeather.includes(p.scene) && !painted) weatherFx(g, W, H, p.weather, P, r, dark);

    // mundo: ecos temporales (Llave 8)
    if (env.ws && env.ws.echo && !painted && p.shot !== 'detalle' && makeRng('eco' + env.seed).chance(0.3)) { g.save(); g.globalAlpha = 0.11; try { g.drawImage(canvas, W * 0.012, -H * 0.008); } catch (e) { /* nada */ } g.restore(); }

    // viñeteado
    const vg = g.createRadialGradient(W / 2, H / 2, Math.min(W, H) * 0.35, W / 2, H / 2, Math.hypot(W, H) * 0.62);
    vg.addColorStop(0, 'rgba(0,0,0,0)'); vg.addColorStop(1, dark ? 'rgba(0,0,0,0.55)' : 'rgba(0,0,0,0.16)');
    g.fillStyle = vg; g.fillRect(0, 0, W, H);
    g.restore();
    return { dark };
  }

  function isDarkScene(p) {
    if (['vacio', 'inframundo', 'cupula_salon', 'consejo_mapa', 'caverna', 'cielo_obsidiana', 'forja', 'campamento_noche', 'mar_tormenta', 'velo_eden', 'fortaleza_noche'].includes(p.scene)) return true;
    if (p.scene === 'abstracto') return ['duelo', 'misterio', 'terror'].includes(p.mood);
    if (['bosque_nevado', 'paso_nevado', 'olimpo_salon', 'olimpo_cielo', 'mapa_mundo', 'bosque_estacas', 'llanura_quemada'].includes(p.scene)) return false;
    return p.time === 'noche' || p.time === 'interior';
  }

  // El ojo de Apeiron: animación del capítulo final.
  function paintEye(canvas, t, env) {
    setDensity(canvas);
    const g = canvas.getContext('2d'), W = canvas.width, H = canvas.height;
    const P = { ink: '#000', paper: '#f3f1ea', accent: env.accent || '#ff4d4d' };
    const r = makeRng('apeiron');
    fill(g, '#000', 0, 0, W, H);
    const cx = W / 2, cy = H * (env.cy || 0.5), ew = W * 0.46, eh = H * (env.cy ? 0.24 : 0.32);
    const open = smooth(clamp(t, 0, 1));
    g.strokeStyle = 'rgba(245,243,236,0.05)'; g.lineWidth = Math.max(1, W / 600);
    for (let k = 1; k < 16; k++) { g.beginPath(); g.ellipse(cx, cy, ew * 0.2 * k, eh * 0.2 * k, 0, 0, TAU); g.stroke(); }
    if (open <= 0.001) { g.strokeStyle = 'rgba(245,243,236,0.25)'; g.lineWidth = Math.max(1, W / 400); g.beginPath(); g.moveTo(cx - ew, cy); g.quadraticCurveTo(cx, cy + eh * 0.12, cx + ew, cy); g.stroke(); return; }
    g.save();
    g.beginPath();
    g.moveTo(cx - ew, cy);
    g.bezierCurveTo(cx - ew * 0.45, cy - eh * open * 1.25, cx + ew * 0.45, cy - eh * open * 1.25, cx + ew, cy);
    g.bezierCurveTo(cx + ew * 0.45, cy + eh * open * 1.1, cx - ew * 0.45, cy + eh * open * 1.1, cx - ew, cy);
    g.closePath();
    g.fillStyle = '#0c0b0a'; g.fill();
    g.clip();
    const ir = eh * 0.95;
    const grd = g.createRadialGradient(cx, cy, ir * 0.1, cx, cy, ir);
    grd.addColorStop(0, '#000'); grd.addColorStop(0.35, '#1b1917'); grd.addColorStop(0.8, '#4a4540'); grd.addColorStop(1, '#0c0b0a');
    g.fillStyle = grd; g.beginPath(); g.arc(cx, cy, ir, 0, TAU); g.fill();
    g.strokeStyle = 'rgba(245,243,236,0.35)';
    for (let i = 0; i < 180; i++) { const a = (i / 180) * TAU + r.range(-0.01, 0.01); const r0 = ir * r.range(0.22, 0.4), r1 = ir * r.range(0.7, 0.98); g.lineWidth = r.range(0.4, 1.4); g.beginPath(); g.moveTo(cx + Math.cos(a) * r0, cy + Math.sin(a) * r0); g.lineTo(cx + Math.cos(a + r.range(-0.08, 0.08)) * r1, cy + Math.sin(a) * r1); g.stroke(); }
    // pupila no humana: grieta vertical con anillos
    g.fillStyle = '#000';
    g.beginPath(); g.ellipse(cx, cy, ir * 0.12, ir * 0.58 * open, 0, 0, TAU); g.fill();
    g.strokeStyle = hexA(P.accent, 0.55 * open); g.lineWidth = Math.max(1, W / 500);
    for (let k = 1; k < 4; k++) { g.beginPath(); g.ellipse(cx, cy, ir * (0.12 + k * 0.08), ir * (0.58 + k * 0.08) * open, 0, 0, TAU); g.stroke(); }
    g.restore();
    g.strokeStyle = 'rgba(245,243,236,0.7)'; g.lineWidth = Math.max(1.2, W / 350);
    g.beginPath(); g.moveTo(cx - ew, cy); g.bezierCurveTo(cx - ew * 0.45, cy - eh * open * 1.25, cx + ew * 0.45, cy - eh * open * 1.25, cx + ew, cy); g.stroke();
    // figura humana diminuta para la escala
    figure(g, 'alejandro_magno', W * 0.5, H * (env.figY || 0.97), Math.max(H * 0.06, 30 * DPX), 'rgba(245,243,236,0.9)', r);
  }

  // Retrato para fichas y memoriales: busto grande en contraluz.
  function paintPortrait(canvas, token, env) {
    setDensity(canvas);
    const g = canvas.getContext('2d'), W = canvas.width, H = canvas.height;
    const P = { ink: '#0d0c0b', paper: '#f3efe4', accent: env.accent || '#b3242a' };
    const r = makeRng('retrato' + token);
    g.fillStyle = '#0d0c0b'; g.fillRect(0, 0, W, H);
    tone(g, 0, 0, W, H, (x, y) => 0.18 * (1 - Math.hypot(x / W - 0.5, y / H - 0.35) * 1.4), { s: Math.max(4, W / 70), color: 'rgba(243,239,228,0.55)' });
    glow(g, W * 0.5, H * 0.4, Math.max(W, H) * 0.5, hexA(P.accent, env.dim ? 0.18 : 0.32));
    if (HERMANOS.has(token)) { hermano(g, token, W * 0.5, H * 0.98, H * 0.8, W, H, P, r, true); return; }
    const god = !!(LOOK[token] && LOOK[token].god);
    bust(g, token, W, H, P, r, { color: '#050505', rim: env.dim ? '#8d8577' : P.accent, side: 'center', big: true, eye: god && !env.dim ? P.accent : null });
  }

  global.GuerraArt = { paintPanel, paintEye, paintPortrait, makeRng, LOOK, SCENES: Object.keys(SCENES), isDarkScene, figure, bust, hexA };
})(typeof window !== 'undefined' ? window : globalThis);
