// ROBOT CORREO HUS: ¿cada factura tiene notificación de glosa o devolución en el correo?
// Corre dentro de la cuenta glosasydevoluciones@hus.gov.co (Apps Script de una Hoja de Google).
// SOLO LEE: no borra, no mueve, no marca como leído y no envía nada.
// Lee las facturas de la columna A (A1 = FACTURA) y busca cada una igual que en la caja de
// búsqueda de Gmail (HUS329323, HUS0000329323 y "HUS 329323"), sin contar lo que envió el
// mismo buzón. Escribe el resultado al lado. Cada vuelta dura unos 4 minutos y la siguiente
// arranca sola al minuto, hasta terminar. Armado el 18-12-2026 (Motor de Glosas HUS).

const CUENTA = 'glosasydevoluciones@hus.gov.co';
const HOJA = 'FACTURAS', AVANCE = 'AVANCE';
const TANDA = 10, PAUSA = 400, DETALLE = 3, LIMITE = 270000, MAX_FALLOS = 5;
const API = 'https://gmail.googleapis.com/gmail/v1/users/me/';
const TITULOS = ['FACTURA', '¿TIENE CORREO?', 'CORREOS', 'TIPO (SEGÚN EL CORREO)', 'FECHA DEL MÁS RECIENTE',
  'DE', 'ASUNTO', 'DÓNDE APARECE LA FACTURA', 'ADJUNTOS', 'OTROS CORREOS', 'ABRIR EN GMAIL', 'REVISADA', 'INTENTOS'];
const P = () => PropertiesService.getScriptProperties();

function onOpen() {
  SpreadsheetApp.getUi().createMenu('Robot correo')
    .addItem('1. Piloto (10 facturas)', 'piloto')
    .addItem('2. Buscar todas', 'buscarTodas')
    .addItem('Detener', 'detener')
    .addToUi();
}

function piloto() { reiniciar_(); correr_(10, false); }
function buscarTodas() { reiniciar_(); P().deleteProperty('FALLOS'); correr_(1e9, true); }
function continuar() { correr_(1e9, true); }
function detener() {
  P().setProperty('DETENER', '1');
  quitarVueltas_();
  avance_('DETENIDO por el usuario. Para seguir: menú Robot correo > 2. Buscar todas.');
}
function reiniciar_() { P().deleteProperty('DETENER'); P().deleteProperty('SERVICIO'); }

function correr_(maximo, seguir) {
  const lock = LockService.getScriptLock();
  if (!lock.tryLock(3000)) { avance_('Ya hay una vuelta corriendo: espere a que termine.'); return; }
  const t0 = Date.now();
  try {
    const perfil = pedir_([API + 'profile'])[0] || {};
    const yo = String(perfil.emailAddress || '').toLowerCase();
    if (yo !== CUENTA) {
      quitarVueltas_();
      avance_('DETENIDO: la hoja entró con «' + (yo || perfil.mensaje || perfil.error || 'ninguna cuenta') +
        '» y debe ser ' + CUENTA + '. Abra la hoja con esa cuenta.');
      return;
    }
    const hoja = hojaFacturas_(SpreadsheetApp.getActive());
    if (!hoja) { quitarVueltas_(); avance_('DETENIDO: no encontré la hoja de las facturas.'); return; }
    // Si pegaron las facturas sin el título, se abre un renglón arriba para no pisar la primera.
    if (/^HUS/i.test(String(hoja.getRange(1, 1).getValue()).trim())) hoja.insertRowBefore(1);
    hoja.getRange(1, 1, 1, TITULOS.length).setValues([TITULOS]).setFontWeight('bold');
    const n = hoja.getLastRow() - 1;
    if (n < 1) { quitarVueltas_(); avance_('DETENIDO: la columna A no tiene facturas.'); return; }
    hoja.getRange(2, 5, n, 1).setNumberFormat('dd/mm/yyyy hh:mm');
    hoja.getRange(2, 12, n, 1).setNumberFormat('dd/mm/yyyy hh:mm');
    const pend = [];
    hoja.getRange(2, 1, n, TITULOS.length).getValues().forEach((r, i) => {
      const f = String(r[0]).trim().toUpperCase();
      if (f && r[1] === '') pend.push({ fila: i + 2, f, intentos: Number(r[12]) || 0 });
    });
    let hechas = 0, aviso = Date.now();
    for (let k = 0; k < pend.length && hechas < maximo; k += TANDA) {
      if (Date.now() - t0 > LIMITE || P().getProperty('DETENER')) break;
      const tanda = pend.slice(k, k + Math.min(TANDA, maximo - hechas));
      escribir_(hoja, tanda, buscar_(tanda));
      hechas += tanda.length;
      if (Date.now() - aviso > 30000) {
        aviso = Date.now();
        SpreadsheetApp.flush();
        avance_('BUSCANDO… sigue sola; puede cerrar la pestaña.');
      }
    }
    SpreadsheetApp.flush();
    P().deleteProperty('FALLOS');
    const quedan = hoja.getRange(2, 1, n, 2).getValues().filter(r => String(r[0]).trim() && r[1] === '').length;
    if (!seguir) {
      quitarVueltas_();
      avance_('PILOTO TERMINADO: compare las primeras facturas con Gmail. Para todas: Robot correo > 2. Buscar todas.');
    } else if (P().getProperty('DETENER')) {
      quitarVueltas_();
      avance_('DETENIDO por el usuario. Para seguir: menú Robot correo > 2. Buscar todas.');
    } else if (quedan) {
      programar_();
      avance_('BUSCANDO: faltan ' + quedan + '. La siguiente vuelta arranca sola en un minuto.');
    } else {
      quitarVueltas_();
      avance_('TERMINADO. Para bajarlo: Archivo > Descargar > Microsoft Excel (.xlsx).');
    }
  } catch (e) {
    const fallos = Number(P().getProperty('FALLOS') || 0) + 1;
    P().setProperty('FALLOS', String(fallos));
    if (seguir && fallos < MAX_FALLOS) {
      programar_();
      avance_('FALLÓ una vuelta (' + e + '). Se reintenta sola en un minuto.');
    } else {
      quitarVueltas_();
      avance_('DETENIDO después de ' + fallos + ' fallos: ' + e + '. Mándele este mensaje a Claude.');
    }
  } finally {
    lock.releaseLock();
  }
}

function hojaFacturas_(ss) {
  return ss.getSheetByName(HOJA) || ss.getSheets().filter(s => s.getName() !== AVANCE)[0] || null;
}

function numero_(f) { const m = /^HUS0*([1-9]\d*)$/.exec(f); return m ? m[1] : ''; }

function consulta_(n) {
  return '(HUS' + n + ' OR HUS' + n.padStart(10, '0') + ' OR "HUS ' + n + '") -from:me';
}

function enlace_(n) {
  return 'https://mail.google.com/mail/u/0/#search/' + encodeURIComponent(consulta_(n)).replace(/%20/g, '+');
}

function buscar_(tanda) {
  const listas = pedir_(tanda.map(t => {
    const n = numero_(t.f);
    return n ? API + 'messages?maxResults=50&q=' + encodeURIComponent(consulta_(n)) : null;
  }));
  const ids = [];
  listas.forEach((l, i) => { if (l && l.messages) l.messages.slice(0, DETALLE).forEach(m => ids.push({ i, id: m.id })); });
  const correos = pedir_(ids.map(x => API + 'messages/' + x.id + '?format=full'));
  const deCada = tanda.map(() => []);
  ids.forEach((x, j) => deCada[x.i].push(correos[j]));
  return tanda.map((t, i) => fila_(t, listas[i], deCada[i]));
}

function fila_(t, lista, correos) {
  const r = new Array(TITULOS.length - 1).fill('');
  const n = numero_(t.f);
  r[10] = new Date();
  if (!n) { r[0] = 'NO ES UNA FACTURA'; return r; }
  r[9] = enlace_(n);
  if (!lista || lista.error) {
    r[11] = t.intentos + 1;
    if (r[11] < 3) { r[0] = ''; r[9] = ''; r[10] = ''; return r; }
    r[0] = 'ERROR';
    r[2] = 'Gmail respondió ' + (lista ? lista.error + ' ' + (lista.mensaje || '') : 'nada');
    return r;
  }
  const msgs = lista.messages || [];
  if (!msgs.length) { r[0] = 'NO'; r[1] = 0; return r; }
  r[0] = 'SÍ';
  r[1] = lista.nextPageToken ? 'más de 50' : msgs.length;
  const leidos = correos.map(c => leer_(c, n));
  const buenos = leidos.filter(x => !x.error).sort((x, y) => y.fecha - x.fecha);
  if (!buenos.length) { r[2] = 'no se pudo abrir el correo (' + (leidos[0] || {}).error + ')'; return r; }
  const a = buenos[0];
  r[2] = [...new Set(buenos.map(x => x.tipo))].join(' / ');
  r[3] = a.fecha; r[4] = a.de; r[5] = a.asunto; r[6] = a.donde; r[7] = a.adjuntos;
  const mas = lista.nextPageToken ? ' (y más)' : msgs.length > DETALLE ? ' (y ' + (msgs.length - DETALLE) + ' más)' : '';
  r[8] = buenos.slice(1).map(x => fecha_(x.fecha) + ' — ' + x.asunto).join(' | ') + mas;
  return r;
}

function leer_(c, n) {
  if (!c || c.error) return { error: c ? c.error : 'sin respuesta' };
  const h = {};
  ((c.payload || {}).headers || []).forEach(x => { h[x.name.toLowerCase()] = x.value; });
  const adjuntos = [], partes = [c.payload || {}];
  let texto = '';
  while (partes.length) {
    const p = partes.pop();
    (p.parts || []).forEach(q => partes.push(q));
    if (p.filename) adjuntos.push(p.filename);
    else if (p.body && p.body.data && /^text\//i.test(p.mimeType || '')) texto += ' ' + decodificar_(p.body.data);
  }
  texto = (texto.replace(/<[^>]+>/g, ' ').replace(/&nbsp;/gi, ' ') + ' ' + (c.snippet || '')).replace(/\s+/g, ' ');
  const re = new RegExp('HUS\\s*0*' + n + '(?!\\d)', 'i');
  const asunto = h.subject || '';
  const conFactura = adjuntos.filter(x => re.test(x));
  const donde = [];
  if (re.test(asunto)) donde.push('asunto');
  const m = texto.match(re);
  if (m) donde.push('texto del correo');
  conFactura.forEach(x => donde.push('adjunto: ' + x));
  const cerca = m ? texto.substr(Math.max(0, m.index - 300), 600) : '';
  // Manda lo más cercano a la factura que diga solo una de las dos: el nombre del adjunto, el
  // texto junto a la factura, el asunto y por último el cuerpo. (18-12: 89 de 91 «no dice
  // cuál» tenían un asunto como «NOTIFICACION DEVOLUCIONES».)
  const opciones = [clase_(conFactura.join(' ')), clase_(cerca), clase_(asunto), clase_(texto.slice(0, 5000))];
  const tipo = opciones.find(x => x && x !== AMBAS) || opciones.find(x => x) || 'NO DICE GLOSA NI DEVOLUCIÓN';
  return {
    fecha: new Date(Number(c.internalDate)), de: h.from || '', asunto, tipo,
    donde: donde.join('; ') || 'no está en el asunto, el texto ni el nombre de los adjuntos: Gmail la halló por dentro (seguramente en un adjunto)',
    adjuntos: adjuntos.join('; ').slice(0, 500),
  };
}

const AMBAS = 'GLOSA Y DEVOLUCIÓN (el correo no dice cuál)';

function clase_(s) {
  const g = /GLOSA|OBJECI/i.test(s), d = /DEVOLU/i.test(s);
  return g && d ? AMBAS : g ? 'GLOSA' : d ? 'DEVOLUCIÓN' : '';
}

function decodificar_(d) {
  try {
    const b = Array.isArray(d) ? d : Utilities.base64DecodeWebSafe(d);
    return Utilities.newBlob(b).getDataAsString('UTF-8');
  } catch (e) { return ''; }
}

function fecha_(d) { return Utilities.formatDate(d, 'America/Bogota', 'dd/MM/yyyy'); }

// Pide a Gmail de a TANDA pedidos a la vez, sin pasar del límite de Gmail, y repite lo que
// Gmail no contestó por estar ocupado. Si la cuenta no deja usar la API por internet, usa el
// servicio de Gmail de Apps Script (más lento, pero sirve igual).
function pedir_(urls) {
  const out = new Array(urls.length);
  for (let k = 0; k < urls.length; k += TANDA) {
    const t = Date.now();
    let falta = [];
    for (let i = k; i < Math.min(k + TANDA, urls.length); i++) if (urls[i]) falta.push(i);
    for (let intento = 0; intento < 5 && falta.length; intento++) {
      if (intento) Utilities.sleep(1000 * Math.pow(2, intento - 1));
      if (P().getProperty('SERVICIO')) { falta.forEach(i => { out[i] = servicio_(urls[i]); }); falta = []; break; }
      let resp;
      try {
        resp = UrlFetchApp.fetchAll(falta.map(i => ({
          url: urls[i], muteHttpExceptions: true, headers: { Authorization: 'Bearer ' + ScriptApp.getOAuthToken() },
        })));
      } catch (e) {
        if (/too many times|demasiadas veces/i.test(String(e))) { P().setProperty('SERVICIO', '1'); intento--; continue; }
        throw e;
      }
      const otra = [];
      resp.forEach((x, j) => {
        const i = falta[j], c = x.getResponseCode(), txt = x.getContentText();
        if (c === 200) out[i] = JSON.parse(txt);
        else if (c === 403 && /accessNotConfigured|SERVICE_DISABLED|has not been used/i.test(txt)) {
          P().setProperty('SERVICIO', '1'); otra.push(i);
        } else if (c === 429 || c >= 500 || (c === 403 && /rateLimit/i.test(txt))) { out[i] = { error: c }; otra.push(i); }
        else out[i] = { error: c, mensaje: txt.slice(0, 150) };
      });
      falta = otra;
    }
    const dt = Date.now() - t;
    if (dt < PAUSA) Utilities.sleep(PAUSA - dt);
  }
  return out;
}

function servicio_(url) {
  try {
    if (/\/profile$/.test(url)) return Gmail.Users.getProfile('me');
    let m = url.match(/messages\?maxResults=(\d+)&q=(.*)$/);
    if (m) return Gmail.Users.Messages.list('me', { maxResults: Number(m[1]), q: decodeURIComponent(m[2]) });
    m = url.match(/messages\/([^?]+)\?format=full$/);
    if (m) return Gmail.Users.Messages.get('me', m[1], { format: 'full' });
    return { error: 'pedido desconocido' };
  } catch (e) {
    return { error: 'servicio', mensaje: String(e).slice(0, 150) };
  }
}

function escribir_(hoja, tanda, filas) {
  let i = 0;
  while (i < tanda.length) {
    let j = i;
    while (j + 1 < tanda.length && tanda[j + 1].fila === tanda[j].fila + 1) j++;
    hoja.getRange(tanda[i].fila, 2, j - i + 1, TITULOS.length - 1).setValues(filas.slice(i, j + 1));
    i = j + 1;
  }
}

function programar_() { quitarVueltas_(); ScriptApp.newTrigger('continuar').timeBased().after(60 * 1000).create(); }

function quitarVueltas_() {
  ScriptApp.getProjectTriggers().forEach(t => { if (t.getHandlerFunction() === 'continuar') ScriptApp.deleteTrigger(t); });
}

function avance_(estado) {
  const ss = SpreadsheetApp.getActive();
  const a = ss.getSheetByName(AVANCE) || ss.insertSheet(AVANCE);
  const h = hojaFacturas_(ss);
  let total = 0, si = 0, no = 0, otro = 0;
  if (h && h.getLastRow() > 1) {
    h.getRange(2, 1, h.getLastRow() - 1, 2).getValues().forEach(r => {
      if (!String(r[0]).trim()) return;
      total++;
      if (r[1] === 'SÍ') si++; else if (r[1] === 'NO') no++; else if (r[1] !== '') otro++;
    });
  }
  const van = si + no + otro;
  a.getRange(1, 1, 9, 2).setValues([
    ['ESTADO', estado], ['ÚLTIMA ACTUALIZACIÓN', new Date()], ['FACTURAS', total], ['REVISADAS', van],
    ['AVANCE', total ? van / total : 0], ['CON CORREO', si], ['SIN CORREO', no],
    ['ERROR O NO ES FACTURA', otro], ['CUENTA', CUENTA]]);
  a.getRange(2, 2).setNumberFormat('dd/mm/yyyy hh:mm:ss');
  a.getRange(5, 2).setNumberFormat('0.0%');
  a.getRange(1, 1, 9, 1).setFontWeight('bold');
  try { ss.toast(estado, 'Robot correo', 8); } catch (e) { /* en una vuelta automática no hay pantalla */ }
  console.log(estado);
}
