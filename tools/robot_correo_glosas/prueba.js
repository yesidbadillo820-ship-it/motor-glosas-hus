// Prueba sintética del robot del correo: simula la Hoja de Google, Gmail y los disparadores.
// Uso: node tools/robot_correo_glosas/prueba.js tools/robot_correo_glosas/Codigo.gs
'use strict';
const fs = require('fs'), vm = require('vm'), assert = require('assert');
const CODIGO = fs.readFileSync(process.argv[2], 'utf8');
const b64url = s => Buffer.from(s, 'utf8').toString('base64url');
const DIA = Date.UTC(2025, 6, 6, 15, 0, 0);

function mundo(op = {}) {
  const w = { t: Date.UTC(2026, 11, 18, 16, 0, 0), sueños: [], llamadas: 0, disparadores: [], props: {}, logs: [],
    cuenta: op.cuenta || 'glosasydevoluciones@hus.gov.co', latencia: op.latencia || 300, fallas: op.fallas || {},
    sinAPI: !!op.sinAPI, lanzar: op.lanzar || null, lanzarSiempre: !!op.lanzarSiempre, correos: op.correos || [],
    corridas: [] };
  class FDate extends Date {
    constructor(...a) { if (a.length === 0) super(w.t); else super(...a); }
    static now() { return w.t; }
  }
  class Rango {
    constructor(h, f, c, nf, nc) { Object.assign(this, { h, f, c, nf, nc }); }
    getValues() {
      const out = [];
      for (let i = 0; i < this.nf; i++) {
        const fila = this.h.d[this.f - 1 + i] || [], r = [];
        for (let j = 0; j < this.nc; j++) { const v = fila[this.c - 1 + j]; r.push(v === undefined ? '' : v); }
        out.push(r);
      }
      return out;
    }
    getValue() { return this.getValues()[0][0]; }
    setValues(v) {
      assert.strictEqual(v.length, this.nf, 'alto del rango');
      for (let i = 0; i < this.nf; i++) {
        assert.strictEqual(v[i].length, this.nc, 'ancho del rango');
        const fila = (this.h.d[this.f - 1 + i] = this.h.d[this.f - 1 + i] || []);
        for (let j = 0; j < this.nc; j++) fila[this.c - 1 + j] = v[i][j];
      }
      return this;
    }
    setFontWeight() { return this; }
    setNumberFormat() { return this; }
  }
  class Hoja {
    constructor(nombre, d) { this.nombre = nombre; this.d = d || []; }
    getName() { return this.nombre; }
    getLastRow() { let k = this.d.length; while (k && (this.d[k - 1] || []).every(v => v === '' || v === undefined)) k--; return k; }
    getRange(f, c, nf, nc) { return new Rango(this, f, c, nf || 1, nc || 1); }
    insertRowBefore(f) { this.d.splice(f - 1, 0, []); }
  }
  const hojas = [new Hoja(op.nombreHoja || 'Hoja 1', (op.filas || []).map(x => [x]))];
  const ss = {
    getSheetByName: n => hojas.find(h => h.nombre === n) || null,
    getSheets: () => hojas.slice(),
    insertSheet: n => { const h = new Hoja(n); hojas.push(h); return h; },
    toast: () => {},
  };
  // Gmail simulado: busca como Gmail (palabra completa en asunto, texto, nombres y contenido de adjuntos).
  const lista = q => {
    const terms = /\((.*)\)/.exec(q)[1].split(' OR ').map(s => s.replace(/"/g, ''));
    const sinMios = q.includes('-from:me');
    const res = w.correos.filter(m => !(sinMios && m.mio)).filter(m => {
      const todo = [m.asunto, m.texto, m.adjuntos.join(' '), m.contenido || ''].join(' ');
      return terms.some(t => new RegExp('(^|[^A-Za-z0-9])' + t.replace(' ', '\\s+') + '([^A-Za-z0-9]|$)', 'i').test(todo));
    }).sort((a, b) => b.fecha - a.fecha);
    const o = { resultSizeEstimate: res.length };
    if (res.length) o.messages = res.slice(0, 50).map(m => ({ id: m.id, threadId: m.id }));
    if (res.length > 50) o.nextPageToken = 'sig';
    return o;
  };
  const completo = (m, bytes) => {
    const enc = s => (bytes ? Array.from(Buffer.from(s, 'utf8')) : b64url(s));
    return { id: m.id, threadId: m.id, snippet: m.texto.slice(0, 80), internalDate: String(m.fecha),
      payload: { mimeType: 'multipart/mixed', filename: '', headers: [{ name: 'From', value: m.de }, { name: 'Subject', value: m.asunto }],
        parts: [{ mimeType: 'multipart/alternative', filename: '', parts: [
          { mimeType: 'text/plain', filename: '', body: { data: enc(m.texto) } },
          { mimeType: 'text/html', filename: '', body: { data: enc('<div>' + m.texto + '</div>') } }] },
        ...m.adjuntos.map(a => ({ mimeType: 'application/pdf', filename: a, body: { attachmentId: 'A1', size: 9 } }))] } };
  };
  const responder = url => {
    if (w.sinAPI) return [403, JSON.stringify({ error: { code: 403, message: 'Gmail API has not been used in project 1 before or it is disabled.', errors: [{ reason: 'accessNotConfigured' }] } })];
    for (const k of Object.keys(w.fallas)) {
      if (url.includes(k)) {
        const cola = w.fallas[k];
        const c = cola.length > 1 ? cola.shift() : cola[0];
        if (c !== 200) return [c, '{"error":{"code":' + c + ',"message":"rateLimitExceeded o caída"}}'];
      }
    }
    if (url.endsWith('/profile')) return [200, JSON.stringify({ emailAddress: w.cuenta })];
    let m = /messages\?maxResults=50&q=(.*)$/.exec(url);
    if (m) return [200, JSON.stringify(lista(decodeURIComponent(m[1])))];
    m = /messages\/([^?]+)\?format=full$/.exec(url);
    if (m) { const c = w.correos.find(x => x.id === m[1]); return c ? [200, JSON.stringify(completo(c))] : [404, 'no']; }
    return [400, 'mala url'];
  };
  const ctx = {
    console: { log: s => w.logs.push(s) }, Date: FDate,
    SpreadsheetApp: { getActive: () => ss, flush: () => {}, getUi: () => { const m = { addItem: () => m, addToUi: () => {} }; return { createMenu: () => m }; } },
    PropertiesService: { getScriptProperties: () => ({ getProperty: k => (k in w.props ? w.props[k] : null), setProperty: (k, v) => { w.props[k] = v; }, deleteProperty: k => { delete w.props[k]; } }) },
    LockService: { getScriptLock: () => ({ tryLock: () => (w.lock ? false : (w.lock = true)), releaseLock: () => { w.lock = false; } }) },
    Utilities: { sleep: ms => { w.sueños.push(ms); w.t += ms; }, base64DecodeWebSafe: s => Array.from(Buffer.from(s, 'base64url')),
      newBlob: b => ({ getDataAsString: () => Buffer.from(b).toString('utf8') }),
      formatDate: d => { const x = new Date(d.getTime() - 5 * 3600e3); return [x.getUTCDate(), x.getUTCMonth() + 1].map(v => String(v).padStart(2, '0')).join('/') + '/' + x.getUTCFullYear(); } },
    ScriptApp: { getOAuthToken: () => 'tok',
      newTrigger: fn => ({ timeBased: () => ({ after: ms => ({ create: () => { w.disparadores.push({ fn, ms, getHandlerFunction: () => fn }); } }) }) }),
      getProjectTriggers: () => w.disparadores.slice(), deleteTrigger: t => { w.disparadores = w.disparadores.filter(x => x !== t); } },
    UrlFetchApp: { fetchAll: reqs => {
      w.llamadas += reqs.length;
      if (w.lanzar) { const e = w.lanzar; if (!w.lanzarSiempre) w.lanzar = null; throw new Error(e); }
      w.t += w.latencia;
      return reqs.map(r => {
        assert.ok(r.muteHttpExceptions && r.headers.Authorization === 'Bearer tok');
        const [c, txt] = responder(r.url);
        return { getResponseCode: () => c, getContentText: () => txt };
      });
    } },
    Gmail: { Users: { getProfile: () => ({ emailAddress: w.cuenta }),
      Messages: { list: (me, o) => lista(o.q), get: (me, id) => completo(w.correos.find(x => x.id === id), true) } } },
  };
  vm.createContext(ctx);
  vm.runInContext(CODIGO, ctx);
  w.ctx = ctx; w.hojas = hojas;
  w.correr = fn => { const t = w.t; ctx[fn](); w.corridas.push(w.t - t); assert.ok(!w.lock, 'candado suelto'); };
  w.disparar = () => { let n = 0; while (w.disparadores.length) { assert.ok(++n < 200, 'demasiadas vueltas'); const d = w.disparadores.shift(); w.t += d.ms; w.correr(d.fn); } return n; };
  w.fila = f => { const h = hojas[0]; const r = h.d.find(x => x && x[0] === f); assert.ok(r, 'no está ' + f); return r; };
  w.avance = () => { const a = hojas.find(h => h.nombre === 'AVANCE'); return a ? a.d[0][1] : ''; };
  return w;
}

const C = (id, dias, asunto, texto, adjuntos, extra = {}) =>
  Object.assign({ id, fecha: DIA + dias * 864e5, de: 'Notificaciones Glosas <notificaciones@eps.example>', asunto, texto, adjuntos }, extra);
const CORREOS = [
  C('m1', 0, 'Reporte Glosas y Devoluciones – Cartagena de Indias, 06 de julio de 2025', 'Respetado (a) Doctor (a): EMPRESA SOCIAL DEL ESTADO HOSPITAL UNIVERSITARIO DE SANTANDER', ['DEVOLUCION HUS329323.pdf', 'HUS328310.xlsx']),
  C('m2', 1, 'Notificación', 'Se notifica glosa de la factura HUS 400001 por valor de $ 120.000', []),
  C('m3', 2, 'Reporte Glosas y Devoluciones', 'Ver anexos', ['reporte.pdf'], { contenido: 'HUS400002 valor' }),
  C('m4', 3, 'RE: respuesta HUS400004', 'Respuesta del hospital a la glosa', [], { mio: true }),
  C('m5a', 10, 'Glosa HUS400005 primera', 'glosa', []), C('m5b', 20, 'Glosa HUS400005 segunda', 'glosa', []),
  C('m5c', 30, 'Devolución HUS400005 tercera', 'devolucion', []), C('m5d', 40, 'Glosa HUS400005 cuarta', 'glosa', []),
  C('m5e', 50, 'Glosa HUS400005 quinta', 'glosa', []),
  C('m6', 5, 'Objeción factura HUS0000400006', 'Objeción por soportes', []),
  C('m7', 6, 'Aviso', 'Factura HUS400007 devuelta: devolución por RIPS', []),
  C('m9', 7, 'Factura HUS4000091 glosada', 'glosa total', [], { contenido: 'HUS400009 en el anexo' }),
  C('m10', 8, 'Comunicado', 'Buenos días, adjunto factura HUS400010', []),
  C('m12', 9, 'NOTIFICACION DEVOLUCIONES', 'Área de glosas y devoluciones: se devuelve la factura HUS400012', []),
];
const FILAS = ['FACTURA', 'HUS329323', 'HUS400001', 'HUS400002', 'HUS400003', 'HUS400004', 'HUS400005', 'HUS400006',
  'HUS400007', 'HUS400008', 'ABC123', 'HUS000000', 'HUS400009', 'HUS400010', 'hus400011 ', 'HUS400012'];
let ok = 0;
const prueba = (nombre, fn) => { fn(); ok++; console.log('OK  ' + nombre); };

prueba('piloto: 10 facturas, sin vuelta siguiente, reintento por 429 y la clasificación', () => {
  const w = mundo({ filas: FILAS, correos: CORREOS, fallas: { 'HUS400007': [429, 200], 'HUS400008': [500] } });
  w.correr('piloto');
  assert.deepStrictEqual(w.disparadores, []);
  assert.match(w.avance(), /^PILOTO TERMINADO/);
  const h = w.hojas[0];
  assert.strictEqual(h.d[0][1], '¿TIENE CORREO?');
  let r = w.fila('HUS329323');
  assert.deepStrictEqual([r[1], r[2], r[3]], ['SÍ', 1, 'DEVOLUCIÓN']);
  assert.match(r[7], /adjunto: DEVOLUCION HUS329323\.pdf/);
  assert.match(r[8], /HUS328310\.xlsx/);
  assert.match(r[10], /^https:\/\/mail\.google\.com\/mail\/u\/0\/#search\/\(HUS329323\+OR\+HUS0000329323\+OR\+%22HUS\+329323%22\)\+-from%3Ame$/);
  r = w.fila('HUS400001'); assert.deepStrictEqual([r[1], r[3], r[7]], ['SÍ', 'GLOSA', 'texto del correo']);
  r = w.fila('HUS400002'); assert.strictEqual(r[3], 'GLOSA Y DEVOLUCIÓN (el correo no dice cuál)'); assert.match(r[7], /Gmail la halló por dentro/);
  r = w.fila('HUS400003'); assert.deepStrictEqual([r[1], r[2]], ['NO', 0]);
  r = w.fila('HUS400004'); assert.deepStrictEqual([r[1], r[2]], ['NO', 0], 'lo que envió el buzón no cuenta');
  r = w.fila('HUS400005');
  assert.deepStrictEqual([r[1], r[2], r[3], r[6]], ['SÍ', 5, 'GLOSA / DEVOLUCIÓN', 'Glosa HUS400005 quinta']);
  assert.strictEqual(r[9], '15/08/2025 — Glosa HUS400005 cuarta | 05/08/2025 — Devolución HUS400005 tercera (y 2 más)');
  r = w.fila('HUS400006'); assert.deepStrictEqual([r[3], r[7]], ['GLOSA', 'asunto']);
  r = w.fila('HUS400007'); assert.deepStrictEqual([r[1], r[3]], ['SÍ', 'DEVOLUCIÓN']);
  assert.ok(w.sueños.includes(1000), 'esperó antes de reintentar');
  r = w.fila('HUS400008'); assert.deepStrictEqual([r[1], r[12]], ['', 1], 'queda pendiente con 1 intento');
  r = w.fila('ABC123'); assert.strictEqual(r[1], 'NO ES UNA FACTURA');
  r = w.fila('HUS400009'); assert.ok(!r[1], 'fuera del piloto');
});

prueba('buscar todas: sigue sola, el 500 permanente queda ERROR al tercer intento y termina', () => {
  const w = mundo({ filas: FILAS, correos: CORREOS, fallas: { 'HUS400008': [500] } });
  w.correr('piloto');
  w.correr('buscarTodas');
  assert.strictEqual(w.disparadores.length, 1, 'programó la siguiente vuelta');
  assert.match(w.avance(), /^BUSCANDO: faltan 1\./);
  assert.strictEqual(w.disparar(), 1);
  assert.match(w.avance(), /^TERMINADO/);
  let r = w.fila('HUS400008'); assert.deepStrictEqual([r[1], r[12]], ['ERROR', 3]); assert.match(r[3], /Gmail respondió 500/);
  r = w.fila('HUS000000'); assert.strictEqual(r[1], 'NO ES UNA FACTURA');
  r = w.fila('HUS400009'); assert.strictEqual(r[1], 'SÍ'); assert.match(r[7], /^no está en el asunto/, 'HUS4000091 no es la HUS400009');
  r = w.fila('HUS400010'); assert.strictEqual(r[3], 'NO DICE GLOSA NI DEVOLUCIÓN');
  r = w.fila('HUS400012'); assert.strictEqual(r[3], 'DEVOLUCIÓN', 'si el texto nombra las dos, decide el asunto');
  r = w.fila('hus400011 '); assert.deepStrictEqual([r[1], r[2]], ['NO', 0], 'minúsculas y espacio se limpian');
  const a = w.hojas.find(h => h.nombre === 'AVANCE').d;
  assert.deepStrictEqual(a.slice(2, 8).map(x => x[1]), [15, 15, 1, 9, 3, 3]);
  assert.ok(w.hojas[0].d.slice(1).every(x => x[1] !== ''), 'todas revisadas');
});

prueba('cuenta equivocada: no escribe nada y se detiene', () => {
  const w = mundo({ filas: FILAS, correos: CORREOS, cuenta: 'otra.persona@gmail.com' });
  w.correr('buscarTodas');
  assert.match(w.avance(), /^DETENIDO: la hoja entró con «otra\.persona@gmail\.com»/);
  assert.ok(w.hojas[0].d.every(x => x.length === 1), 'no escribió');
  assert.deepStrictEqual(w.disparadores, []);
});

prueba('lista larga y lenta: corta antes de los 6 minutos y retoma donde quedó', () => {
  const filas = ['FACTURA'];
  for (let i = 0; i < 300; i++) filas.push('HUS' + (500000 + i));
  const correos = [];
  for (let i = 0; i < 300; i += 3) correos.push(C('x' + i, i, 'Glosa HUS' + (500000 + i), 'glosa', []));
  const w = mundo({ filas, correos, latencia: 9000 });
  w.correr('buscarTodas');
  const vueltas = w.disparar();
  assert.ok(vueltas >= 1 && w.corridas.length >= 2, 'necesitó varias vueltas: ' + w.corridas.length);
  assert.ok(Math.max(...w.corridas) < 340000, 'una vuelta duró ' + Math.max(...w.corridas) + ' ms');
  assert.match(w.avance(), /^TERMINADO/);
  const d = w.hojas[0].d.slice(1);
  assert.strictEqual(d.filter(x => x[1] === 'SÍ').length, 100);
  assert.strictEqual(d.filter(x => x[1] === 'NO').length, 200);
});

prueba('sin la API por internet (403): sigue con el servicio de Gmail y lee el texto en bytes', () => {
  const w = mundo({ filas: FILAS, correos: CORREOS, sinAPI: true });
  w.correr('buscarTodas');
  w.disparar();
  assert.strictEqual(w.props.SERVICIO, '1');
  assert.match(w.avance(), /^TERMINADO/);
  assert.deepStrictEqual(w.fila('HUS400001').slice(1, 4), ['SÍ', 1, 'GLOSA']);
  assert.strictEqual(w.fila('HUS400008')[1], 'NO');
  assert.strictEqual(w.fila('HUS329323')[3], 'DEVOLUCIÓN');
});

prueba('cupo diario de UrlFetch agotado: cambia al servicio de Gmail sin perder la vuelta', () => {
  const w = mundo({ filas: FILAS, correos: CORREOS, lanzar: 'Exception: Service invoked too many times for one day: urlfetch.' });
  w.correr('buscarTodas');
  w.disparar();
  assert.match(w.avance(), /^TERMINADO/);
  assert.strictEqual(w.fila('HUS400005')[2], 5);
});

prueba('pegaron sin el título: no pisa la primera factura', () => {
  const w = mundo({ filas: ['HUS329323', 'HUS400003'], correos: CORREOS });
  w.correr('piloto');
  const d = w.hojas[0].d;
  assert.strictEqual(d[0][0], 'FACTURA');
  assert.deepStrictEqual([d[1][0], d[1][1], d[2][0], d[2][1]], ['HUS329323', 'SÍ', 'HUS400003', 'NO']);
});

prueba('detener: quita la vuelta programada y una vuelta tardía no sigue', () => {
  const filas = ['FACTURA'];
  for (let i = 0; i < 600; i++) filas.push('HUS' + (600000 + i));
  const w = mundo({ filas, correos: [], latencia: 9000 });
  w.correr('buscarTodas');
  assert.strictEqual(w.disparadores.length, 1);
  w.correr('detener');
  assert.deepStrictEqual(w.disparadores, []);
  w.correr('continuar');
  assert.match(w.avance(), /^DETENIDO por el usuario/);
  assert.deepStrictEqual(w.disparadores, []);
  w.correr('buscarTodas'); w.disparar();
  assert.match(w.avance(), /^TERMINADO/);
});

prueba('fallas seguidas: reintenta sola y para a la quinta', () => {
  const w = mundo({ filas: FILAS, correos: CORREOS, lanzar: 'Exception: Timeout', lanzarSiempre: true });
  w.correr('buscarTodas');
  assert.strictEqual(w.disparar(), 4);
  assert.match(w.avance(), /^DETENIDO después de 5 fallos: Error: Exception: Timeout/);
  assert.deepStrictEqual(w.disparadores, []);
});

prueba('ritmo: nunca más de 10 pedidos juntos ni más de 30 por segundo (Gmail permite 50)', () => {
  const filas = ['FACTURA'];
  for (let i = 0; i < 60; i++) filas.push('HUS' + (700000 + i));
  const correos = [];
  for (let i = 0; i < 60; i++) for (let k = 0; k < 4; k++) correos.push(C('y' + i + '_' + k, k, 'Glosa HUS' + (700000 + i), 'glosa', []));
  const w = mundo({ filas, correos, latencia: 50 });
  const orig = w.ctx.UrlFetchApp.fetchAll;
  const marcas = [];
  w.ctx.UrlFetchApp.fetchAll = reqs => { assert.ok(reqs.length <= 10); marcas.push([w.t, reqs.length]); return orig(reqs); };
  w.correr('buscarTodas');
  for (let i = 0; i < marcas.length; i++) {
    let n = 0;
    for (let j = i; j < marcas.length && marcas[j][0] - marcas[i][0] < 1000; j++) n += marcas[j][1];
    assert.ok(n <= 30, 'en un segundo fueron ' + n);
  }
  assert.match(w.avance(), /^TERMINADO/);
});

console.log('\nVERDE: ' + ok + ' pruebas');
