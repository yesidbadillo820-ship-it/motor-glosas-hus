/* Versión viva del capítulo 1 de «La Guerra del Dios Creador» (07-10-2026).
 * Lector de libro: en PC, doble página (la 1 sola a la derecha, luego 2-3 … 12-13 y la 14 sola a la
 * izquierda); en el celular, una página a la vez. Cada página se arma en vivo desde datos.json
 * (la maqueta del piloto convertida por construir.py), por capas:
 *   1. la imagen de cada viñeta, recortada a su marco con el foco y el zoom de la maqueta; respira
 *      muy despacio (escala 1,03 a 1,045) y se desplaza un poco con el ratón (paralaje < 1 %);
 *   2. la vida de cada escena: luz fría de los círculos (p3, p10), humo (p1), polvo del libro (p10),
 *      calima sobre las dunas (p13), las figuras que avanzan y la arena (p14);
 *   3. la tinta en SVG: marcos, onomatopeyas, globos y cartelas, con el texto como texto real.
 * Globos, cartelas y onomatopeyas entran en orden de lectura. Cada onomatopeya entra con golpe
 * (escala, sacudida de su viñeta) y su sonido sale en el mismo instante: el sonido se pide primero y
 * la imagen se muestra con el retraso de salida que informa el propio navegador.
 * Sonido procedural (sfx.js, Web Audio): apagado hasta que el lector lo active. Sin voces. */
(function () {
  'use strict';
  const NS = 'http://www.w3.org/2000/svg';
  const RM = matchMedia('(prefers-reduced-motion: reduce)');
  const $ = id => document.getElementById(id);
  const clamp = (v, a, b) => (v < a ? a : v > b ? b : v);
  const lsGet = k => { try { return localStorage.getItem(k); } catch (e) { return null; } };
  const lsSet = (k, v) => { try { localStorage.setItem(k, v); } catch (e) { /* sin almacenamiento */ } };
  const pct = v => (v * 100).toFixed(4) + '%';
  function rnd(n) { const x = Math.sin(n * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); }
  function hash(s) { let h = 7; for (const ch of s) h = (h * 31 + ch.codePointAt(0)) % 100003; return h; }

  const S = {
    motion: !RM.matches, sound: false, modo: null, pliego: 0, visitas: {}, nivel: 0,
    zoom: { z: 1, x: 0, y: 0 }, listo: false, fx: 0,
  };
  { const m = lsGet('viva-mov'); if (m !== null) S.motion = m === '1'; }
  let D = null, PLIEGOS = [], snd = null;
  const PAGS = {};
  const LOG = [];
  const esc = $('escenario'), libro = $('libro'), estado = $('estado');

  const sv = (tag, attrs, parent) => { const e = document.createElementNS(NS, tag); for (const k in attrs) e.setAttribute(k, attrs[k]); if (parent) parent.appendChild(e); return e; };
  const h = (tag, cls, parent) => { const e = document.createElement(tag); if (cls) e.className = cls; if (parent) parent.appendChild(e); return e; };
  const colocar = (el, r) => Object.assign(el.style, { left: pct(r[0]), top: pct(r[1]), width: pct(r[2]), height: pct(r[3]) });

  // ------------------------------------------------------------------ armado de una página
  function crearPagina(p) {
    const W = D.pagina.ancho, H = D.pagina.alto;
    const art = h('article', 'pagina');
    art.dataset.n = p.n;
    art.setAttribute('aria-label', `Página ${p.n} de ${D.paginas.length}`);
    const pg = { def: p, el: art, vin: {}, items: [], fx: [], cargada: null };
    const crear = v => { const V = crearVineta(v, pg); art.appendChild(V.el); pg.vin[v.id] = V; };
    p.vinetas.filter(v => v.capa !== 'sobre').forEach(crear);
    const a = sv('svg', { class: 'tinta tinta-a', viewBox: `0 0 ${W} ${H}`, preserveAspectRatio: 'none', 'aria-hidden': 'true' }, art);
    bordes(a, p.bordes.normal);
    p.calles.forEach(d => sv('path', { d, class: 'calle' }, a));
    p.vinetas.filter(v => v.capa === 'sobre').forEach(crear);
    const b = sv('svg', { class: 'tinta tinta-b', viewBox: `0 0 ${W} ${H}`, preserveAspectRatio: 'none', 'aria-hidden': 'true' }, art);
    const defs = sv('defs', {}, b);
    bordes(b, p.bordes.sobre);
    const gS = sv('g', {}, b), gN = sv('g', {}, b), gB = sv('g', {}, b), gT = sv('g', {}, b), gC = sv('g', {}, b);

    // onomatopeyas (debajo de los globos, como en la página impresa)
    p.sfx.forEach(s => {
      const T = D.trazos[s.trazo];
      const g = sv('g', { class: 'it sfx e-' + s.impacto, 'data-k': s.id }, gS);
      const gin = sv('g', { class: 'sfx-in' }, g);
      const gt = sv('g', { transform: `translate(${s.cx},${s.cy}) rotate(${s.rot}) scale(${s.sc}) translate(${-T.w / 2},${-T.h / 2})` }, gin);
      const u = v => ((v * 1.654) / s.sc).toFixed(2);
      const P = (d, at) => sv('path', Object.assign({ d, 'stroke-linejoin': 'round' }, at), gt);
      if (s.estilo === 'blanco') {
        P(T.d, { fill: '#111', stroke: '#111', 'stroke-width': u(9) }); P(T.d, { fill: '#f4f2ee' }); if (T.k) P(T.k, { fill: '#111', 'fill-opacity': '.85' });
      } else if (s.estilo === 'luz') {
        P(T.d, { fill: '#0c0d12', stroke: '#0c0d12', 'stroke-width': u(6) }); P(T.d, { fill: '#eef3ff' }); if (T.k) P(T.k, { fill: '#0c0d12', 'fill-opacity': '.55' });
      } else if (s.estilo === 'tinta') {
        P(T.d, { fill: '#111', stroke: '#f2efe8', 'stroke-width': u(4) }); P(T.d, { fill: '#111' });
      } else {
        P(T.d, { fill: '#111', stroke: '#111', 'stroke-width': u(18) }); P(T.d, { fill: 'none', stroke: '#fff', 'stroke-width': u(11) }); P(T.d, { fill: '#111' }); if (T.k) P(T.k, { fill: '#fff', 'fill-opacity': '.9' });
      }
      const alto = T.h * s.sc;
      pg.items.push({ key: s.id, tipo: 'sfx', vineta: s.vineta, def: s, els: [g], y: s.cy - alto / 2, n: pg.items.length });
    });

    // globos: primero todo el negro, luego todo el blanco, luego el texto (así se unen los globos partidos)
    p.globos.forEach((G, gi) => {
      const k = G.id;
      const n = sv('g', { class: 'it', 'data-k': k }, gN);
      G.negro.forEach(x => sv('path', Object.assign({ d: x.d, fill: '#111' }, x.sw ? { stroke: '#111', 'stroke-width': x.sw, 'stroke-linejoin': 'round' } : {}), n));
      G.burbujas.forEach(([cx, cy, r]) => sv('circle', { cx, cy, r, fill: '#111', stroke: '#111', 'stroke-width': G.bsw }, n));
      const w = sv('g', { class: 'it', 'data-k': k }, gB);
      G.blanco.forEach(d => sv('path', { d, fill: '#fff' }, w));
      G.burbujas.forEach(([cx, cy, r]) => sv('circle', { cx, cy, r, fill: '#fff' }, w));
      G.linea.forEach((L, li) => {
        const at = { d: L.d, fill: 'none', stroke: '#111', 'stroke-width': L.w, 'stroke-dasharray': L.dash.join(' '), 'stroke-linecap': 'butt' };
        if (L.fuera_de) {
          const id = `cl${p.n}-${gi}-${li}`, [cx, cy, rx, ry] = L.fuera_de;
          const cp = sv('clipPath', { id }, defs);
          sv('path', { 'clip-rule': 'evenodd', d: `M-100,-100H${W + 100}V${H + 100}H-100Z M${cx - rx},${cy}a${rx},${ry} 0 1 0 ${2 * rx},0a${rx},${ry} 0 1 0 ${-2 * rx},0Z` }, cp);
          at['clip-path'] = `url(#${id})`;
        }
        sv('path', at, w);
      });
      const t = sv('g', { class: 'it', 'data-k': k }, gT);
      const mur = G.fuente.indexOf('400') >= 0;
      G.lineas.forEach(L => {
        const tx = sv('text', { class: 'gtxt' + (mur ? ' m' : ''), x: L.x, y: L.y, 'font-size': G.fs, textLength: L.w, lengthAdjust: 'spacingAndGlyphs' }, t);
        tx.textContent = L.t;
      });
      pg.items.push({ key: k, tipo: 'globo', vineta: G.vineta, orden: G.orden, def: G, els: [n, w, t], y: G.caja[1], n: pg.items.length });
    });

    // cartelas (caja crema, o de pergamino con doble filete para lo que lee Nerea)
    p.cartelas.forEach(c => {
      const g = sv('g', { class: 'it', 'data-k': c.id }, gC);
      const [x, y, w, hh] = c.caja;
      const lect = c.estilo === 'lectura';
      sv('rect', { x: x + 1.75, y: y + 1.75, width: w - 3.5, height: hh - 3.5, fill: lect ? '#efe6cf' : '#f6f1e3', stroke: '#111', 'stroke-width': 3.5 }, g);
      if (lect) sv('rect', { x: x + 7.75, y: y + 7.75, width: w - 15.5, height: hh - 15.5, fill: 'none', stroke: '#111', 'stroke-width': 1.5 }, g);
      c.lineas.forEach(L => {
        const tx = sv('text', { class: 'ctxt', x: L.x, y: L.y, 'font-size': c.fs, 'text-anchor': c.ancla, textLength: L.w, lengthAdjust: 'spacingAndGlyphs' }, g);
        tx.textContent = L.t;
      });
      pg.items.push({ key: c.id, tipo: 'cartela', vineta: c.vineta, orden: c.orden, def: c, els: [g], y: c.caja[1], n: pg.items.length });
    });

    // título del capítulo (página 1)
    if (p.titulo) {
      const g = sv('g', { class: 'it', 'data-k': p.titulo.id }, gC);
      p.titulo.lineas.forEach(L => {
        const tx = sv('text', { class: 'ttxt' + (L.fuente.indexOf('italic') >= 0 ? ' i' : ''), x: L.x, y: L.y, 'font-size': L.fs, 'stroke-width': 2 * L.filete, textLength: L.w, lengthAdjust: 'spacingAndGlyphs' }, g);
        tx.textContent = L.t;
      });
      pg.items.push({ key: p.titulo.id, tipo: 'titulo', vineta: p.titulo.vineta, def: p.titulo, els: [g], y: p.titulo.caja[1], n: pg.items.length });
    }
    if (p.folio) { const f = sv('text', { class: 'ftxt', x: p.folio.x, y: p.folio.y, 'font-size': p.folio.fs }, b); f.textContent = p.folio.t; }

    // transcripción en orden de lectura, para lectores de pantalla
    const sr = h('div', 'sr', art);
    const ol = h('ol', '', sr);
    p.transcripcion.forEach(tr => {
      const li = h('li', '', ol);
      li.textContent = (tr.que_muestra ? tr.que_muestra + ' ' : '') + tr.textos.join(' ');
    });
    pg.seq = secuencia(pg);
    return pg;
  }

  function bordes(svg, segs) {
    const w = D.pagina.borde;
    segs.forEach(([x1, y1, x2, y2]) => sv('line', { x1, y1, x2, y2, class: 'borde', 'stroke-width': w }, svg));
  }

  function crearVineta(v, pg) {
    const W = D.pagina.ancho, H = D.pagina.alto, [bx, by, bw, bh] = v.caja;
    const div = h('div', 'vineta' + (v.capa === 'sobre' ? ' sobre' : ''));
    div.dataset.id = v.id;
    div.setAttribute('aria-hidden', 'true');
    colocar(div, [bx / W, by / H, bw / W, bh / H]);
    if (!v.rect) div.style.clipPath = 'polygon(' + v.marco.map(([x, y]) => `${(((x - bx) / bw) * 100).toFixed(3)}% ${(((y - by) / bh) * 100).toFixed(3)}%`).join(',') + ')';
    const k = hash(v.id);
    div.style.setProperty('--rdur', (11 + rnd(k) * 5).toFixed(2) + 's');
    div.style.setProperty('--rfase', (-rnd(k + 1) * 10).toFixed(2) + 's');
    div.style.setProperty('--prof', v.capa === 'sobre' ? '-1.3' : v.vida && v.vida.plano === 'splash' ? '0.7' : '1');
    const sac = h('div', 'sacude', div), emp = h('div', 'empuje', sac), lie = h('div', 'lienzo', emp);
    const [wx, wy, ww, wh] = v.ventana;
    const full = [-wx / ww, -wy / wh, 1 / ww, 1 / wh];
    const mapR = r => [(r[0] - wx) / ww, (r[1] - wy) / wh, r[2] / ww, r[3] / wh];
    const mapP = q => [(q[0] - wx) / ww, (q[1] - wy) / wh];
    const img = h('img', 'arte', lie);
    img.alt = ''; img.decoding = 'async'; img.draggable = false;
    colocar(img, full);
    const V = { def: v, el: div, sac, emp, lie, img, pg, urls: [[img, v.img]], mapR, mapP };
    for (const ef of v.efectos || []) {
      if (ef.tipo === 'luz') {
        const l = h('img', 'luz', lie);
        l.alt = ''; l.decoding = 'async'; l.draggable = false;
        colocar(l, full);
        l.style.setProperty('--lmin', ef.min); l.style.setProperty('--lmax', ef.max);
        l.style.setProperty('--lper', ef.periodo + 's'); l.style.setProperty('--lfase', (-rnd(k + 5) * ef.periodo).toFixed(2) + 's');
        V.urls.push([l, ef.src]);
      } else if (ef.tipo === 'apagado') {
        // p10.3: los círculos se apagan uno a uno. Dos lienzos encima del dibujo: la sombra que oscurece
        // cada círculo apagado y, sobre ella, la luz de los que siguen encendidos (mezcla «screen»).
        const cs = h('canvas', 'apagado-sombra', lie), cl = h('canvas', 'apagado-luz', lie);
        colocar(cs, full); colocar(cl, full);
        const luz = new Image(); luz.decoding = 'async';
        V.urls.push([luz, ef.src]);   // se carga con las demás imágenes de la página
        pg.fx.push({ tipo: 'apagado', ef, V, cs, cl, xs: cs.getContext('2d'), xl: cl.getContext('2d'), luz, fase: rnd(k + 7) * ef.periodo, sprites: null });
      } else if (ef.tipo === 'calima') {
        const c = h('canvas', 'calima', lie);
        colocar(c, mapR(ef.banda));
        pg.fx.push({ tipo: 'calima', ef, V, c, x: c.getContext('2d'), boost0: -1e9 });
      } else if (ef.tipo === 'humo' || ef.tipo === 'polvo' || ef.tipo === 'arena') {
        if (!V.pc) { V.pc = h('canvas', 'particulas', div); V.px = V.pc.getContext('2d'); V.parts = []; pg.fx.push({ tipo: 'particulas', V }); }
        V.parts.push(...Array.from({ length: ef.n }, () => ({ ef, viva: false })));
      } else if (ef.tipo === 'destello') {
        colocar(h('div', 'destello', lie), mapR(ef.zona));
      } else if (ef.tipo === 'avance') {
        emp.classList.add('avance');
        const o = mapP(ef.origen);
        emp.style.transformOrigin = `${pct(o[0])} ${pct(o[1])}`;
        emp.style.setProperty('--aesc', ef.escala); emp.style.setProperty('--adur', ef.dur + 's');
      }
    }
    if (pg.def.sfx.some(s => s.vineta === v.id && s.impacto === 'latido')) h('div', 'pulso', sac);
    return V;
  }

  // ------------------------------------------------------------------ orden de lectura
  // Por viñeta, en el orden de la maqueta: los textos en su «orden»; cada onomatopeya entra justo
  // antes del primer texto que está más abajo que ella. El título de la página 1 entra al final.
  const PASO = { luz: 700, latido: 700, filo: 560, zumbido: 760, paso: 440, suave: 280 };
  function secuencia(pg) {
    const out = [];
    let t = 0;
    for (const v of pg.def.vinetas) {
      const mios = pg.items.filter(i => i.vineta === v.id && i.tipo !== 'titulo');
      const textos = mios.filter(i => i.tipo !== 'sfx').sort((a, b) => a.orden - b.orden);
      const sfx = mios.filter(i => i.tipo === 'sfx');
      const lugar = s => { const j = textos.findIndex(tx => tx.y > s.y); return j < 0 ? textos.length : j; };
      const seq = [];
      textos.forEach((tx, j) => { sfx.filter(s => lugar(s) === j).forEach(s => seq.push(s)); seq.push(tx); });
      sfx.filter(s => lugar(s) === textos.length).forEach(s => seq.push(s));
      for (const it of seq) { out.push({ off: t, it }); t += it.tipo === 'sfx' ? PASO[it.def.impacto] || 400 : 380; }
      if (seq.length) t += 160;
    }
    const tit = pg.items.find(i => i.tipo === 'titulo');
    if (tit) { out.push({ off: t + 150, it: tit }); t += 700; }
    return { out, dur: t };
  }

  // ------------------------------------------------------------------ cola: lo agendado sale dentro del bucle de cuadros
  let Q = [];
  function ver(it, conGolpe) {
    it.els.forEach(e => e.classList.add('ver'));
    if (it.tipo !== 'sfx') return;
    LOG.push({ ev: 'visual', k: it.key, t: performance.now() });
    if (conGolpe && S.motion) golpe(it);
  }
  function reiniciarClase(el, c) { el.classList.remove(c); void el.offsetWidth; el.classList.add(c); }
  function golpe(it) {
    const s = it.def, pg = it.pg, V = pg.vin[s.vineta];
    if (!V) return;
    const tipo = s.impacto;
    if (['luz', 'latido', 'filo', 'zumbido', 'paso'].indexOf(tipo) >= 0) {
      if (tipo === 'latido') V.el.classList.toggle('fuerte', !!s.fuerte);
      reiniciarClase(V.el, 'golpe-' + tipo);
      clearTimeout(V.golpeT);
      V.golpeT = setTimeout(() => V.el.classList.remove('golpe-' + tipo), 1700);
    }
    if (tipo === 'latido') reiniciarClase(it.els[0], 'temblor');
    if (tipo === 'zumbido') pg.fx.forEach(f => { if (f.tipo === 'calima' && f.V === V) f.boost0 = performance.now(); });
  }
  // ---- grabaciones reales (CC0) que escogió el autor: se decodifican al activar el sonido y salen por
  // la misma cadena del motor (E.out -> compresor -> limitador); el viento grabado reemplaza al ambiente
  // «desierto» del motor y se baja un momento bajo cada golpe, como hace el motor con el suyo.
  const GRAB = { buf: {}, listo: null, viento: null };
  const HIST = [];
  function decodificar(c, url) {
    return fetch(url).then(r => { if (!r.ok) throw new Error('respuesta ' + r.status); return r.arrayBuffer(); })
      .then(ab => new Promise((res, rej) => c.decodeAudioData(ab, res, rej)))
      .then(b => { GRAB.buf[url] = b; }, () => { /* sin esta grabación: suena la del motor */ });
  }
  function cargarGrabaciones(c) {
    const urls = new Set();
    D.paginas.forEach(p => p.sfx.forEach(x => { if (x.grabacion) urls.add(x.grabacion.archivo); }));
    if (D.ambiente) urls.add(D.ambiente.archivo);
    return Promise.all([...urls].map(u => decodificar(c, u)));
  }
  function iniciarViento() {
    const E = snd.motor, A = D.ambiente, b = A && GRAB.buf[A.archivo];
    if (!b) { snd.escena({ scene: 'desierto', weather: 'arena' }); return; }   // respaldo: el viento del motor
    const c = E.c, t = c.currentTime, g = c.createGain(), src = c.createBufferSource();
    src.buffer = b; src.loop = true;
    g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(A.ganancia, t + 2.5);
    src.connect(g); g.connect(E.out); src.start(t);
    GRAB.viento = { g, v: A.ganancia };
  }
  function bajarViento(t, dur) {
    const V = GRAB.viento;
    if (!V) return;
    const p = V.g.gain;
    p.cancelScheduledValues(t); p.setValueAtTime(p.value, t);
    p.linearRampToValueAtTime(V.v * 0.45, t + 0.03); p.setTargetAtTime(V.v, t + dur * 0.6, 0.4);
  }
  function tocarGrabacion(gr, t) {
    const E = snd.motor, c = E.c, b = GRAB.buf[gr.archivo];
    const g = c.createGain(), src = c.createBufferSource();
    g.gain.value = gr.ganancia; src.buffer = b;
    src.connect(g); g.connect(E.out); src.start(t);
    src.onended = () => g.disconnect();
    bajarViento(t, b.duration);
  }
  function sonar(it, visita) {
    if (!S.sound || !snd || !it.def.sonido) return 0;
    const c = snd.motor && snd.motor.c, gr = it.def.grabacion;
    if (gr && c && GRAB.buf[gr.archivo]) {
      tocarGrabacion(gr, c.currentTime + 0.03);          // 30 ms adelante, igual que sfx.js
      HIST.push(it.def.sonido[0] + '/grabacion');
    } else {
      const d = snd.sfx(it.def.sonido[0], it.def.sonido[1], it.key + '#' + visita);
      const h = snd.historial[snd.historial.length - 1];
      if (d && h) HIST.push(h[0] + '/' + h[1]);
      if (d && c) bajarViento(c.currentTime, d);
    }
    const lat = c ? (c.baseLatency || 0) + (c.outputLatency || 0) : 0;
    LOG.push({ ev: 'sonido', k: it.key, t: performance.now(), ctx: c ? c.currentTime : null, lat });
    // el sonido se agenda 30 ms adelante (sfx.js) y sale con el retraso que informa el aparato; la imagen
    // espera lo mismo, menos ~24 ms: el cuadro en que se agrega la clase se pinta un cuadro después
    // (~16 ms) y la cola se revisa una vez por cuadro (~8 ms de media).
    return clamp(30 + lat * 1000 - 24, 0, 160);
  }
  function procesarCola(now) {
    if (!Q.length) return;
    const quedan = [];
    for (const q of Q) {
      if (q.at > now) { quedan.push(q); continue; }
      if (q.accion === 'ver') ver(q.it, true);
      else if (q.accion === 'golpe') {
        const espera = sonar(q.it, q.visita);
        if (espera > 0 && S.motion) quedan.push({ at: now + espera, accion: 'ver', it: q.it });
        else ver(q.it, true);
      } else if (q.accion === 'solo-sonido') sonar(q.it, q.visita);
    }
    Q = quedan;
  }

  // ------------------------------------------------------------------ partículas y calima (canvas 2D, pocas, ~30 cuadros/s)
  function sprite(r, g, b, blando) {
    const c = document.createElement('canvas'); c.width = c.height = 32; const x = c.getContext('2d');
    const gr = x.createRadialGradient(16, 16, 0, 16, 16, 16);
    gr.addColorStop(0, `rgba(${r},${g},${b},1)`); gr.addColorStop(blando ? 0.3 : 0.45, `rgba(${r},${g},${b},${blando ? 0.5 : 0.85})`); gr.addColorStop(1, `rgba(${r},${g},${b},0)`);
    x.fillStyle = gr; x.fillRect(0, 0, 32, 32); return c;
  }
  const SPR = { claro: sprite(242, 240, 234), oscuro: sprite(18, 18, 20), humo: sprite(236, 239, 246, true), arena: sprite(230, 226, 214, true) };
  function nacer(p, V, inicial) {
    const ef = p.ef, R = Math.random;
    p.viva = true; p.t = 0; p.fase = R() * 6.28;
    if (ef.tipo === 'polvo') {
      const z = V.mapR(ef.zona);
      p.x = z[0] + R() * z[2]; p.y = z[1] + R() * z[3];
      p.vx = (R() - 0.5) * 0.012; p.vy = 0.02 + R() * 0.035; p.dur = 3.5 + R() * 3.5;
      p.r = 0.003 + R() * 0.0035; p.spr = R() < 0.65 ? 'claro' : 'oscuro'; p.a = 0.55 + R() * 0.4;
    } else if (ef.tipo === 'humo') {
      const o = V.mapP(ef.origen), top = V.mapP([0, ef.hasta])[1];
      p.x = o[0] + (R() - 0.5) * (ef.ancho / V.def.ventana[2]); p.y = o[1] - R() * 0.02;
      p.vx = (R() - 0.5) * 0.012; p.vy = -(0.016 + R() * 0.014); p.dur = (o[1] - top) / -p.vy;
      p.r = 0.012 + R() * 0.01; p.spr = 'humo'; p.a = 0.06 + R() * 0.08;
    } else {
      const z = V.mapR(ef.zona);
      p.x = inicial ? z[0] + R() * z[2] : z[0] - 0.04; p.y = z[1] + R() * z[3];
      p.vx = 0.1 + R() * 0.12; p.vy = (R() - 0.5) * 0.008; p.dur = 2 + R() * 2.5;
      p.r = 0.003 + R() * 0.003; p.spr = 'arena'; p.a = 0.12 + R() * 0.16;
    }
    if (inicial) { p.t = R() * p.dur; p.x += p.vx * p.t; p.y += p.vy * p.t; }
  }
  function medirCanvas(pg) {
    const dpr = Math.min(window.devicePixelRatio || 1, S.nivel >= 1 ? 1 : 2);
    pg.fx.forEach(f => {
      const lienzos = f.tipo === 'calima' ? [f.c] : f.tipo === 'apagado' ? [f.cs, f.cl] : [f.V.pc];
      for (const c of lienzos) {
        const w = Math.max(2, Math.round(c.clientWidth * dpr)), hh = Math.max(2, Math.round(c.clientHeight * dpr));
        if (c.width !== w || c.height !== hh) { c.width = w; c.height = hh; }
      }
      if (f.tipo === 'calima') f.x.imageSmoothingQuality = 'high';
    });
  }
  function dibujarParticulas(f, dt, t) {
    const V = f.V, c = V.pc, x = V.px, W = c.width, H = c.height;
    x.clearRect(0, 0, W, H);
    const mitad = S.nivel >= 1;
    let i = 0;
    for (const p of V.parts) {
      i++; if (mitad && (i & 1)) continue;
      if (!p.viva) nacer(p, V, true);
      p.t += dt;
      if (p.t > p.dur) { nacer(p, V, false); continue; }
      p.x += (p.vx + Math.sin(t * 0.9 + p.fase) * 0.004) * dt; p.y += p.vy * dt;
      const u = p.t / p.dur, fade = Math.min(1, u * 4) * Math.min(1, (1 - u) * 3);
      let r = p.r * W;
      if (p.ef.tipo === 'humo') r *= 1 + u * 2.2;
      const a = p.a * fade * (p.ef.tipo === 'polvo' ? 0.75 + 0.25 * Math.sin(t * 5 + p.fase) : 1);
      if (a < 0.01) continue;
      x.globalAlpha = Math.min(1, a);
      if (p.ef.tipo === 'arena') x.drawImage(SPR.arena, p.x * W - r * 5, p.y * H - r * 0.4, r * 10, r * 0.8);
      else x.drawImage(SPR[p.spr], p.x * W - r, p.y * H - r, r * 2, r * 2);
    }
    x.globalAlpha = 1;
  }
  function dibujarCalima(f, t, now) {
    const img = f.V.img, c = f.c, x = f.x;
    if (!img.complete || !img.naturalWidth) return;
    const W = c.width, H = c.height, ef = f.ef, iw = img.naturalWidth, ih = img.naturalHeight;
    const sx = ef.banda[0] * iw, sy = ef.banda[1] * ih, sw = ef.banda[2] * iw, sh = ef.banda[3] * ih;
    const boost = 1 + 2.4 * Math.exp(-Math.max(0, now - f.boost0) / 1100);
    const amp = ef.amp * W * boost;
    const filas = Math.max(8, Math.round(H / (S.nivel >= 1 ? 3 : 2)));
    x.clearRect(0, 0, W, H);
    for (let i = 0; i < filas; i++) {
      const v = (i + 0.5) / filas, env = Math.pow(Math.sin(Math.PI * v), 1.6);
      const dx = (Math.sin(v * 41 + t * 2.4) * 0.6 + Math.sin(v * 15 - t * 1.3) * 0.4) * amp * env;
      x.drawImage(img, sx, sy + (i / filas) * sh, sw, sh / filas + 0.5, dx, (i / filas) * H, W, H / filas + 0.6);
    }
  }

  // p10.3: cada círculo, en su turno, titila, pierde la luz y se oscurece; mientras no le toca, respira.
  // La luz de cada círculo se recorta una vez de la máscara (sprites) y se vuelve a recortar si cambia el tamaño.
  const suave = u => u * u * (3 - 2 * u);
  function spritesApagado(f, W, H) {
    return f.ef.circulos.map(([cx, cy, r]) => {
      const R = Math.ceil(r * W * 1.35), x = Math.round(cx * W) - R, y = Math.round(cy * H) - R;
      const c = document.createElement('canvas'); c.width = c.height = 2 * R;
      const g = c.getContext('2d');
      g.beginPath(); g.arc(R, R, R, 0, 2 * Math.PI); g.clip();
      g.drawImage(f.luz, -x * (f.luz.naturalWidth / W), -y * (f.luz.naturalHeight / H), 2 * R * (f.luz.naturalWidth / W), 2 * R * (f.luz.naturalHeight / H), 0, 0, 2 * R, 2 * R);
      return { c, x, y, R };
    });
  }
  function dibujarApagado(f, now) {
    const { ef, xs, xl, cl, luz } = f, W = cl.width, H = cl.height;
    xs.clearRect(0, 0, W, H); xl.clearRect(0, 0, W, H);
    if (!luz.complete || !luz.naturalWidth) return;
    if (!f.sprites || f.sprites.W !== W) { f.sprites = spritesApagado(f, W, H); f.sprites.W = W; }
    const pg = f.V.pg, seg = now / 1000;
    const t = pg.atras ? 1e9 : pg.tAct ? (now - pg.tAct) / 1000 : 0;   // al volver atrás la página queda como se dejó: apagada
    const resp = ef.min + (ef.max - ef.min) * (0.5 - 0.5 * Math.cos((2 * Math.PI * (seg + f.fase)) / ef.periodo));
    ef.circulos.forEach(([cx, cy, r], i) => {
      const ti = ef.inicio + i * ef.paso + (rnd(i + 31) - 0.5) * ef.paso * 0.5;
      const k = clamp((t - ti) / ef.dur, 0, 1), sk = suave(k);
      const titila = k > 0 && k < 0.45 ? 0.35 + 0.65 * Math.abs(Math.sin(k * 46 + i * 1.7)) : 1;
      const a = resp * (1 - sk) * titila;
      const sp = f.sprites[i];
      if (a > 0.005) { xl.globalAlpha = Math.min(1, a * 1.6); xl.drawImage(sp.c, sp.x, sp.y); }
      if (sk > 0.005) {
        const X = cx * W, Y = cy * H, R = r * W * 1.25;
        const g = xs.createRadialGradient(X, Y, 0, X, Y, R);
        g.addColorStop(0, 'rgba(6,6,9,0.9)'); g.addColorStop(0.72, 'rgba(6,6,9,0.82)'); g.addColorStop(1, 'rgba(6,6,9,0)');
        xs.globalAlpha = sk; xs.fillStyle = g; xs.beginPath(); xs.arc(X, Y, R, 0, 2 * Math.PI); xs.fill();
      }
    });
    xl.globalAlpha = 1; xs.globalAlpha = 1;
  }

  // ------------------------------------------------------------------ bucle de cuadros
  let raf = 0, last = 0, fxAcc = 0, ema = 16, lento = 0;
  const T0 = performance.now();
  function visibles() { return (PLIEGOS[S.pliego] || []).filter(Boolean).map(n => PAGS[n]).filter(Boolean); }
  function kick() { if (!raf && !document.hidden) raf = requestAnimationFrame(frame); }
  function frame(now) {
    raf = 0;
    const dt = last ? Math.min(0.1, (now - last) / 1000) : 0.016; last = now;
    procesarCola(now);
    const vis = visibles();
    const hayFx = S.motion && S.listo && vis.some(pg => pg.fx.length);
    if (hayFx) {
      ema += (dt * 1000 - ema) * 0.05;
      fxAcc += dt;
      const paso = S.nivel >= 1 ? 0.05 : 0.033;
      if (fxAcc >= paso) {
        const t = (now - T0) / 1000, d = fxAcc; fxAcc = 0;
        for (const pg of vis) for (const f of pg.fx) { if (f.tipo === 'calima') dibujarCalima(f, t, now); else if (f.tipo === 'apagado') dibujarApagado(f, now); else dibujarParticulas(f, d, t); }
        S.fx++;
      }
      // si el equipo no da, primero menos partículas y menos cuadros (la luz y el respiro son del compositor)
      if (ema > 34 && now - T0 > 4000) { lento += dt; if (lento > 2 && S.nivel < 2) { S.nivel++; lento = 0; ema = 20; vis.forEach(medirCanvas); } } else lento = 0;
    }
    if (Q.length || hayFx) kick();
  }
  document.addEventListener('visibilitychange', () => { last = 0; if (!document.hidden) kick(); });

  // ------------------------------------------------------------------ imágenes
  function cargarImagenes(pg) {
    if (pg.cargada) return pg.cargada;
    const lista = [];
    Object.values(pg.vin).forEach(V => V.urls.forEach(([im, u]) => { if (!im.getAttribute('src')) im.src = u; lista.push(im); }));
    pg.cargada = Promise.all(lista.map(im => (im.decode ? im.decode().catch(() => null) : Promise.resolve())));
    return pg.cargada;
  }
  function pagina(n) { if (!PAGS[n]) PAGS[n] = crearPagina(D.paginas[n - 1]); return PAGS[n]; }

  // ------------------------------------------------------------------ libro: pliegos, medidas y paso de página
  function pliegos(modo) {
    const n = D.paginas.length;
    if (modo === 'doble') { const out = [[null, 1]]; for (let k = 2; k <= n; k += 2) out.push([k, k + 1 <= n ? k + 1 : null]); return out; }
    return D.paginas.map(p => [p.n]);
  }
  function medir() {
    const r = esc.getBoundingClientRect();
    const aw = Math.max(120, r.width - 32), ah = Math.max(160, r.height - 28), ratio = D.pagina.ancho / D.pagina.alto;
    const modo = innerWidth >= 900 && aw / ah >= 1.05 ? 'doble' : 'simple';
    const pw = Math.floor(modo === 'doble' ? Math.min(ah * ratio, aw / 2) : Math.min(aw, ah * ratio));
    document.documentElement.style.setProperty('--pw', pw + 'px');
    document.documentElement.style.setProperty('--proporcion', D.pagina.ancho + ' / ' + D.pagina.alto);
    if (modo !== S.modo) {
      const primera = S.modo ? (PLIEGOS[S.pliego] || []).filter(Boolean)[0] || 1 : null;
      S.modo = modo; PLIEGOS = pliegos(modo);
      libro.classList.toggle('doble', modo === 'doble');
      if (primera) { S.pliego = PLIEGOS.findIndex(pl => pl.includes(primera)); pintar(-1, false); }
    }
    visibles().forEach(medirCanvas);
  }
  let saliendo = 0;
  function ir(idx, dir) {
    idx = clamp(idx, 0, PLIEGOS.length - 1);
    if (idx === S.pliego && S.listo) return;
    S.pliego = idx;
    zoom(1);
    if (S.motion && S.listo) {
      clearTimeout(saliendo);
      libro.classList.remove('entra', 'atras');
      libro.classList.add('sale');
      saliendo = setTimeout(() => { libro.classList.remove('sale'); pintar(dir, true); }, 140);
    } else pintar(dir, true);
  }
  function pintar(dir, animarEntrada) {
    const pl = PLIEGOS[S.pliego];
    Object.values(PAGS).forEach(pg => pg.el.classList.remove('activa'));
    libro.textContent = '';
    const slots = S.modo === 'doble' ? [['ranura izq', pl[0]], ['ranura der', pl[1]]] : [['ranura', pl[0]]];
    const vis = [];
    slots.forEach(([cls, n]) => { const r = h('div', cls, libro); if (n) { const pg = pagina(n); r.appendChild(pg.el); pg.el.classList.add('activa'); vis.push(pg); } });
    vis.forEach(pg => { cargarImagenes(pg); medirCanvas(pg); });
    if (animarEntrada && S.motion) { libro.classList.remove('entra', 'atras'); void libro.offsetWidth; libro.classList.add('entra'); if (dir < 0) libro.classList.add('atras'); }
    // lo que sigue se carga mientras se lee
    [S.pliego + 1, S.pliego - 1, S.pliego + 2].forEach(i => (PLIEGOS[i] || []).filter(Boolean).forEach(n => cargarImagenes(pagina(n))));
    animarPliego(vis, dir);
    actualizarBarra();
    try { history.replaceState(null, '', '#p' + vis[0].def.n); } catch (e) { /* sin historial */ }
    kick();
  }
  function animarPliego(vis, dir) {
    Q = [];
    const now = performance.now();
    let base = now + (S.motion ? 300 : 120);
    vis.forEach(pg => {
      const visita = (S.visitas[pg.def.n] = (S.visitas[pg.def.n] || 0) + 1);
      pg.tAct = base; pg.atras = dir < 0;            // reloj de la vida que avanza con la página (p10.3: los círculos se apagan)
      pg.items.forEach(it => { it.pg = pg; it.els.forEach(e => e.classList.remove('ver', 'temblor')); });
      Object.values(pg.vin).forEach(V => V.el.classList.remove('golpe-luz', 'golpe-latido', 'golpe-filo', 'golpe-zumbido', 'golpe-paso', 'fuerte'));
      if (dir < 0) { pg.items.forEach(it => ver(it, false)); return; }     // al volver atrás: la página tal cual, sin golpes ni sonido
      if (!S.motion) {
        // movimiento reducido: todo el texto a la vista de una vez; los golpes solo suenan, en orden de lectura
        pg.items.forEach(it => ver(it, false));
        pg.seq.out.forEach(({ off, it }) => { if (it.tipo === 'sfx' && it.def.sonido) Q.push({ at: base + off, accion: 'solo-sonido', it, visita }); });
      } else {
        pg.seq.out.forEach(({ off, it }) => Q.push({ at: base + off, accion: it.tipo === 'sfx' ? 'golpe' : 'ver', it, visita }));
      }
      base += pg.seq.dur + 260;
    });
  }
  function terminarTodo() { Q.forEach(q => { if (q.accion !== 'solo-sonido') ver(q.it, false); }); Q = []; }

  function actualizarBarra() {
    const pl = PLIEGOS[S.pliego].filter(Boolean), n = D.paginas.length, corto = innerWidth < 720;
    const f = $('folio');
    f.textContent = pl.length === 2 ? `Páginas ${pl[0]} y ${pl[1]} de ${n}` : corto ? `Pág. ${pl[0]} de ${n}` : `Página ${pl[0]} de ${n}`;
    $('progreso').style.width = (pl[pl.length - 1] / n) * 100 + '%';
    $('b-ant').disabled = S.pliego === 0;
    $('b-sig').disabled = S.pliego === PLIEGOS.length - 1;
  }
  const sig = () => ir(S.pliego + 1, 1), ant = () => ir(S.pliego - 1, -1);

  // ------------------------------------------------------------------ lupa: ampliar para leer en el teléfono
  function limites(z, x, y) {
    const er = esc.getBoundingClientRect(), L = libro.offsetLeft, T = libro.offsetTop, Wl = libro.offsetWidth, Hl = libro.offsetHeight;
    const fx = (tam, total, off, v) => (tam * z > total ? clamp(v, total - off - tam * z, -off) : (total - tam * z) / 2 - off);
    return [fx(Wl, er.width, L, x), fx(Hl, er.height, T, y)];
  }
  function zoom(z, x, y) {
    if (z <= 1.02) { S.zoom = { z: 1, x: 0, y: 0 }; libro.style.transform = ''; libro.classList.remove('zoom'); $('b-lupa').setAttribute('aria-pressed', 'false'); return; }
    const [cx, cy] = limites(z, x, y);
    S.zoom = { z, x: cx, y: cy };
    libro.style.transform = `translate(${cx}px,${cy}px) scale(${z})`;
    libro.classList.add('zoom');
    $('b-lupa').setAttribute('aria-pressed', 'true');
  }
  function zoomEn(z, px, py) {
    // px, py: punto del escenario que queda quieto
    const Z = S.zoom, L = libro.offsetLeft, T = libro.offsetTop;
    const lx = (px - L - Z.x) / Z.z, ly = (py - T - Z.y) / Z.z;
    zoom(z, px - L - lx * z, py - T - ly * z);
  }
  $('b-lupa').addEventListener('click', () => {
    if (S.zoom.z > 1) { zoom(1); aviso('Página entera.'); return; }
    const er = esc.getBoundingClientRect();
    zoomEn(2.2, er.width / 2, er.height * 0.3);
    aviso('Ampliada: arrastra para moverte. Vuelve a tocar la lupa para ver la página entera.', 4200);
  });

  // ------------------------------------------------------------------ gestos: tocar, deslizar, pellizcar
  const ptrs = new Map();
  let gesto = null;
  const local = e => { const r = esc.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; };
  esc.addEventListener('pointerdown', e => {
    if (!S.listo || (e.pointerType === 'mouse' && e.button !== 0)) return;
    try { esc.setPointerCapture(e.pointerId); } catch (er) { /* nada */ }
    ptrs.set(e.pointerId, local(e));
    if (ptrs.size === 1) gesto = { tipo: 'uno', p0: local(e), t0: performance.now(), z0: { ...S.zoom }, movido: false };
    else if (ptrs.size === 2) {
      const [a, b] = [...ptrs.values()];
      gesto = { tipo: 'pinza', d0: Math.hypot(a[0] - b[0], a[1] - b[1]) || 1, z0: { ...S.zoom }, m0: [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2] };
    }
  });
  esc.addEventListener('pointermove', e => {
    if (!ptrs.has(e.pointerId) || !gesto) return;
    ptrs.set(e.pointerId, local(e));
    if (gesto.tipo === 'uno') {
      const p = local(e), dx = p[0] - gesto.p0[0], dy = p[1] - gesto.p0[1];
      if (Math.hypot(dx, dy) > 9) gesto.movido = true;
      if (S.zoom.z > 1) zoom(S.zoom.z, gesto.z0.x + dx, gesto.z0.y + dy);
    } else if (gesto.tipo === 'pinza' && ptrs.size >= 2) {
      const [a, b] = [...ptrs.values()], d = Math.hypot(a[0] - b[0], a[1] - b[1]);
      const z = clamp((gesto.z0.z * d) / gesto.d0, 1, 3.5), m = [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2];
      const L = libro.offsetLeft, T = libro.offsetTop;
      const lx = (gesto.m0[0] - L - gesto.z0.x) / gesto.z0.z, ly = (gesto.m0[1] - T - gesto.z0.y) / gesto.z0.z;
      zoom(z, m[0] - L - lx * z, m[1] - T - ly * z);
    }
  });
  function soltar(e) {
    if (!ptrs.has(e.pointerId)) return;
    const p = local(e);
    ptrs.delete(e.pointerId);
    if (gesto && gesto.tipo === 'uno' && e.type === 'pointerup') {
      const dx = p[0] - gesto.p0[0], dy = p[1] - gesto.p0[1], dt = performance.now() - gesto.t0;
      if (S.zoom.z <= 1) {
        if (!gesto.movido && dt < 500) tocar(e, p);
        else if (Math.abs(dx) > 45 && Math.abs(dx) > Math.abs(dy) * 1.3) (dx < 0 ? sig : ant)();
      }
    }
    if (ptrs.size === 0) { if (gesto && gesto.tipo === 'pinza' && S.zoom.z < 1.06) zoom(1); gesto = null; }
    else if (ptrs.size === 1) { const [q] = [...ptrs.values()]; gesto = { tipo: 'uno', p0: q, t0: performance.now(), z0: { ...S.zoom }, movido: true }; }
  }
  esc.addEventListener('pointerup', soltar);
  esc.addEventListener('pointercancel', soltar);
  function tocar(e, p) {
    if (S.modo === 'doble') {
      const iz = libro.querySelector('.ranura.izq'), de = libro.querySelector('.ranura.der');
      const dentro = el => { if (!el || !el.firstChild) return false; const r = el.getBoundingClientRect(); return e.clientX >= r.left && e.clientX <= r.right && e.clientY >= r.top && e.clientY <= r.bottom; };
      if (dentro(iz)) return ant();
      if (dentro(de)) return sig();
      return p[0] < esc.clientWidth / 2 ? ant() : sig();
    }
    return p[0] < esc.clientWidth * 0.35 ? ant() : sig();
  }

  // paralaje con el ratón (el compositor lo suaviza con una transición CSS)
  let pmT = 0, pm = [0, 0];
  addEventListener('pointermove', e => {
    if (e.pointerType !== 'mouse') return;
    pm = [(e.clientX / innerWidth) * 2 - 1, (e.clientY / innerHeight) * 2 - 1];
    if (!pmT) pmT = requestAnimationFrame(() => { pmT = 0; libro.style.setProperty('--mx', pm[0].toFixed(3)); libro.style.setProperty('--my', pm[1].toFixed(3)); });
  }, { passive: true });
  document.addEventListener('mouseleave', () => { libro.style.setProperty('--mx', 0); libro.style.setProperty('--my', 0); });

  // teclado
  addEventListener('keydown', e => {
    if (!S.listo || e.altKey || e.ctrlKey || e.metaKey) return;
    const enBoton = document.activeElement && document.activeElement.tagName === 'BUTTON';
    if (e.key === 'ArrowRight' || e.key === 'PageDown' || (e.key === ' ' && !enBoton)) { e.preventDefault(); sig(); }
    else if (e.key === 'ArrowLeft' || e.key === 'PageUp') { e.preventDefault(); ant(); }
    else if (e.key === 'Home') { e.preventDefault(); ir(0, -1); }
    else if (e.key === 'End') { e.preventDefault(); ir(PLIEGOS.length - 1, 1); }
    else if (e.key === 'Escape' && S.zoom.z > 1) zoom(1);
  });
  $('b-sig').addEventListener('click', sig);
  $('b-ant').addEventListener('click', ant);

  // ------------------------------------------------------------------ sonido (apagado hasta que el lector lo active) y movimiento
  // familias de sonido escogidas a mano en construir.py (el ¡GRAAAAH! suena como golpe sordo)
  function mapaSonido() {
    const m = {};
    D.paginas.forEach(p => p.sfx.forEach(s => { if (s.familia && s.sonido) m[s.sonido[0]] = { familia: s.familia, golpes: 1 }; }));
    return m;
  }
  function alternarSonido() {
    if (!S.sound) {
      if (!window.GuerraSFX) { aviso('No se pudo cargar el sonido.'); return; }
      if (!snd) snd = GuerraSFX.vivo({ ambiente: 0.5, vibrar: false, mapa: mapaSonido() });
      const st = snd.activar();
      if (st === 'sin-audio') { aviso('Este navegador no deja reproducir sonido.'); return; }
      S.sound = true;
      snd.volumen('sfx', 1); snd.volumen('amb', 0.5);
      if (!GRAB.listo) GRAB.listo = cargarGrabaciones(snd.motor.c).then(iniciarViento);
      aviso('Sonido activado: viento del desierto y golpes. Sin voces.');
    } else {
      S.sound = false;
      if (snd) snd.silenciar();
      aviso('Sonido apagado.');
    }
    sync();
  }
  function alternarMov() {
    S.motion = !S.motion;
    lsSet('viva-mov', S.motion ? '1' : '0');
    if (!S.motion) terminarTodo();
    sync();
    visibles().forEach(medirCanvas);
    aviso(S.motion ? 'Movimiento activado.' : 'Movimiento reducido: sin respiro, paralaje, partículas ni sacudidas.');
    kick();
  }
  function sync() {
    const b = $('b-sonido');
    b.setAttribute('aria-pressed', String(S.sound));
    $('sonido-estado').textContent = S.sound ? 'sí' : 'no';
    $('b-mov').setAttribute('aria-pressed', String(S.motion));
    document.documentElement.classList.toggle('quieto', !S.motion);
  }
  $('b-sonido').addEventListener('click', alternarSonido);
  $('b-mov').addEventListener('click', alternarMov);
  if (RM.addEventListener) RM.addEventListener('change', e => { if (lsGet('viva-mov') === null) { S.motion = !e.matches; if (!S.motion) terminarTodo(); sync(); } });

  let avisoT = 0;
  function aviso(msg, ms) { const a = $('aviso'); a.textContent = msg; a.classList.add('ver'); clearTimeout(avisoT); avisoT = setTimeout(() => a.classList.remove('ver'), ms || 3200); }

  let rzT = 0;
  addEventListener('resize', () => { clearTimeout(rzT); rzT = setTimeout(() => { if (!D) return; zoom(1); medir(); actualizarBarra(); }, 120); });

  // ------------------------------------------------------------------ arranque
  function fallo(err) {
    estado.innerHTML = '';
    const t = h('p', 'estado-t', estado); t.textContent = 'No se pudieron cargar las páginas.';
    const d = h('p', 'estado-d', estado);
    d.textContent = 'Falta el archivo datos.json junto a esta página (' + (err && err.message ? err.message : 'error de red') + '). Si abriste el archivo desde el disco, usa capitulo1-vivo.html, que trae todo adentro.';
  }
  function cargar() {
    if (window.__DATOS__) return Promise.resolve(window.__DATOS__);
    return fetch('datos.json').then(r => { if (!r.ok) throw new Error('respuesta ' + r.status); return r.json(); });
  }
  sync();
  cargar().then(datos => {
    D = datos;
    const m = /^#p(\d{1,2})$/.exec(location.hash || '');
    const inicial = m ? clamp(+m[1], 1, D.paginas.length) : 1;
    libro.hidden = false;
    medir();
    S.pliego = Math.max(0, PLIEGOS.findIndex(pl => pl.includes(inicial)));
    const primeras = PLIEGOS[S.pliego].filter(Boolean).map(pagina);
    const fuentes = document.fonts ? Promise.all(["700 32px 'Kalam GDC'", "400 32px 'Kalam GDC'", "italic 500 31px 'EB Garamond GDC'", "500 34px 'EB Garamond GDC'"].map(f => document.fonts.load(f, 'ÁÉÑ'))) : Promise.resolve();
    const espera = new Promise(r => setTimeout(r, 3500));
    return Promise.race([Promise.all([fuentes, ...primeras.map(cargarImagenes)]), espera]).then(() => {
      estado.hidden = true;
      S.listo = true;
      pintar(1, false);
      aviso('El sonido está apagado: actívalo con el botón «Sonido». Pasa la página con las flechas, un clic o deslizando.', 4800);
    });
  }).catch(fallo);

  // ayuda para las pruebas automáticas (no cambia la lectura)
  window.__viva = {
    S, LOG, Q: () => Q, irA: n => { const i = PLIEGOS.findIndex(pl => pl.includes(n)); ir(i, i >= S.pliego ? 1 : -1); },
    terminar: terminarTodo, pagina: n => PAGS[n], get datos() { return D; }, get nivel() { return S.nivel; }, get ema() { return ema; },
    _snd: () => snd,
    _grab: () => GRAB,
    get audio() { return snd ? { estado: snd.estado, golpes: HIST.slice(), viento: GRAB.viento ? 'grabacion' : 'motor', grabaciones: Object.keys(GRAB.buf).length } : { estado: 'apagado', golpes: [] }; },
  };
})();
