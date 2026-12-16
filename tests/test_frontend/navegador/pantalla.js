// Mide la pantalla del motor de prueba con un navegador de verdad (06-10-2026).
//
// Uso: node pantalla.js <url-base> <archivo-de-la-clave>
// Escribe en la salida un JSON con lo que vio. Si no hay Playwright o no hay
// navegador, escribe {"sin_navegador": "<por qué>"} y la prueba se salta.
//
// Lo que mide, para el gestor y para el coordinador:
//   - si la pantalla arranca en modo oscuro,
//   - los recorridos de bienvenida y los avisos de error que salen al entrar,
//   - el contraste de cada texto del resultado de una glosa, en claro y en
//     oscuro (fórmula de las pautas WCAG; mínimo 4,5 a 1, o 3 a 1 en letra
//     grande),
//   - los botones flotantes que quedan encima del resultado,
//   - el texto visible de la pantalla, para revisar el idioma.

const fs = require('fs');

let playwright;
try {
  playwright = require('playwright');
} catch (e) {
  console.log(JSON.stringify({ sin_navegador: 'no está el paquete playwright' }));
  process.exit(0);
}

const BASE = process.argv[2];
const CLAVE = fs.readFileSync(process.argv[3], 'utf8').trim();
const espera = (ms) => new Promise((ok) => setTimeout(ok, ms));

const GLOSA =
  'TA0201 DIFERENCIA EN EL VALOR DE LA CONSULTA. LA TARIFA FACTURADA NO CORRESPONDE A ' +
  'LA PACTADA EN EL CONTRATO. VALOR OBJETADO: $ 85.000. CUPS 890202 CONSULTA DE PRIMERA ' +
  'VEZ POR MEDICINA ESPECIALIZADA.';

// Corre dentro de la página: contraste de cada texto visible de las zonas pedidas.
function medirContraste(zonas) {
  const rgba = (c) => {
    const m = String(c).match(/rgba?\(([^)]+)\)/);
    if (!m) return null;
    const p = m[1].split(',').map((x) => parseFloat(x));
    return { r: p[0], g: p[1], b: p[2], a: p.length > 3 ? p[3] : 1 };
  };
  const lum = (c) => {
    const f = (v) => {
      v /= 255;
      return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4);
    };
    return 0.2126 * f(c.r) + 0.7152 * f(c.g) + 0.0722 * f(c.b);
  };
  const mezclar = (arriba, abajo) => ({
    r: arriba.r * arriba.a + abajo.r * (1 - arriba.a),
    g: arriba.g * arriba.a + abajo.g * (1 - arriba.a),
    b: arriba.b * arriba.a + abajo.b * (1 - arriba.a),
    a: 1,
  });
  // El fondo de verdad: las capas semitransparentes se mezclan hasta la primera
  // opaca. Un degradado o una imagen no se puede calcular: ese texto se salta.
  const fondo = (el) => {
    const capas = [];
    for (let n = el; n; n = n.parentElement) {
      const cs = getComputedStyle(n);
      if (cs.backgroundImage && cs.backgroundImage !== 'none') return null;
      const c = rgba(cs.backgroundColor);
      if (c && c.a > 0) {
        capas.push(c);
        if (c.a >= 1) break;
      }
    }
    let base = { r: 255, g: 255, b: 255, a: 1 };
    for (let i = capas.length - 1; i >= 0; i--) base = mezclar(capas[i], base);
    return base;
  };
  const ratio = (a, b) => {
    const l1 = lum(a);
    const l2 = lum(b);
    return (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
  };
  const fallas = [];
  let medidos = 0;
  let saltados = 0;
  for (const sel of zonas) {
    for (const zona of document.querySelectorAll(sel)) {
      const w = document.createTreeWalker(zona, NodeFilter.SHOW_TEXT);
      let n;
      while ((n = w.nextNode())) {
        const texto = n.nodeValue.trim();
        if (!/[A-Za-zÁÉÍÓÚÑáéíóúñ0-9]/.test(texto)) continue;
        const el = n.parentElement;
        if (!el || el.closest('[disabled], [aria-hidden="true"]')) continue;
        const r = el.getBoundingClientRect();
        const cs = getComputedStyle(el);
        if (!r.width || !r.height || cs.visibility === 'hidden' || cs.display === 'none') continue;
        let opaco = 1;
        for (let p = el; p; p = p.parentElement) opaco *= parseFloat(getComputedStyle(p).opacity || '1');
        if (opaco < 0.1) continue;
        const f = fondo(el);
        if (!f) {
          saltados++;
          continue;
        }
        let c = rgba(cs.color);
        if (!c) continue;
        c = mezclar({ ...c, a: c.a * opaco }, f);
        const tam = parseFloat(cs.fontSize);
        const negrita = parseInt(cs.fontWeight, 10) >= 700;
        const grande = tam >= 24 || (tam >= 18.66 && negrita);
        const minimo = grande ? 3 : 4.5;
        const valor = ratio(c, f);
        medidos++;
        if (valor < minimo) {
          fallas.push({
            zona: sel,
            texto: texto.slice(0, 80),
            contraste: Math.round(valor * 100) / 100,
            minimo,
            letra: `rgb(${Math.round(c.r)},${Math.round(c.g)},${Math.round(c.b)})`,
            fondo: `rgb(${Math.round(f.r)},${Math.round(f.g)},${Math.round(f.b)})`,
          });
        }
      }
    }
  }
  return { fallas, medidos, saltados };
}

// Las letras vienen de internet (fonts.googleapis.com); sin red, se usan las
// del sistema: la prueba les da una hoja vacía. La librería de gráficos ya NO
// se le simula: desde el 06-10 (etapa 8) la sirve el propio motor, y si algún
// día la pantalla vuelve a pedirla a internet, este contenedor sin red lo nota
// («No se pudo cargar: el tablero» al entrar).
async function sinInternet(contexto) {
  await contexto.route('**/fonts.googleapis.com/**', (r) => r.fulfill({ contentType: 'text/css', body: '' }));
  await contexto.route('**/fonts.gstatic.com/**', (r) => r.abort());
}

async function entrar(contexto, email) {
  await sinInternet(contexto);
  const page = await contexto.newPage();
  // La de siempre sola (sin marco): desde el 30-10-2026 (PN-20) solo abre con ?embebida=1.
  await page.goto(BASE + '/clasica?embebida=1', { waitUntil: 'domcontentloaded' });
  await page.waitForSelector('#login-email', { timeout: 120000 });
  await page.fill('#login-email', email);
  await page.fill('#login-pass', CLAVE);
  await page.evaluate(() => doLogin());
  await page.waitForSelector('#app.show', { timeout: 120000 });
  return page;
}

// Lo que sale solo al entrar, en los primeros 7 segundos.
async function loQueSaleAlEntrar(page) {
  const errores = new Set();
  const recorridos = new Set();
  for (let i = 0; i < 34; i++) {
    const vistos = await page.evaluate(() => {
      const visible = (el) => !!el && el.getClientRects().length > 0 && getComputedStyle(el).visibility !== 'hidden';
      const errores = Array.from(document.querySelectorAll('#toasts .toast.error .toast-title'))
        .filter(visible)
        .map((t) => t.textContent.trim());
      const recorridos = [];
      if (visible(document.getElementById('onb-card'))) recorridos.push('bienvenida');
      if (Array.from(document.querySelectorAll('.pa-tour-tip')).some(visible)) recorridos.push('analizar');
      const novedades = document.getElementById('qhdn-modal');
      if (novedades && getComputedStyle(novedades).display !== 'none') recorridos.push('novedades');
      return { errores, recorridos };
    });
    vistos.errores.forEach((e) => errores.add(e));
    vistos.recorridos.forEach((r) => recorridos.add(r));
    await espera(300);
  }
  return { errores: [...errores], recorridos: [...recorridos] };
}

async function cerrarLoQueEstorba(page) {
  await page.evaluate(() => {
    try { if (typeof cerrarOnboarding === 'function') cerrarOnboarding(); } catch (e) {}
    try { if (typeof paTourTerminar === 'function') paTourTerminar(false); } catch (e) {}
    document.querySelectorAll('#toasts > *').forEach((t) => t.remove());
  });
}

async function analizarUnaGlosa(page) {
  await page.waitForFunction(
    () => Array.from((document.getElementById('eps-sel') || { options: [] }).options).some((x) => /FAMISANAR/i.test(x.text)),
    null,
    { timeout: 120000 }
  );
  await page.evaluate((glosa) => {
    try { paCambiarModo('form'); } catch (e) {}
    const sel = document.getElementById('eps-sel');
    const o = Array.from(sel.options).find((x) => /FAMISANAR/i.test(x.text));
    if (o) {
      sel.value = o.value;
      sel.dispatchEvent(new Event('change', { bubbles: true }));
    }
    document.getElementById('f-factura').value = 'HUS0000999901';
    document.getElementById('f-glosa').value = glosa;
    // PN-51 (19-11-2026): sin la fecha de recepción, «Analizar» no lanza.
    document.getElementById('f-rec').value = '2026-11-03';
    analizar();
  }, GLOSA);
  await page.waitForFunction(
    () => /LEVANTAMIENTO/.test((document.getElementById('result-area') || {}).innerText || ''),
    null,
    { timeout: 300000 }
  );
  await espera(2500);
  await cerrarLoQueEstorba(page);
}

// Etapa 3 (06-10-2026): cómo queda el resultado en tres capas.
async function medirCapas(page) {
  return page.evaluate(() => {
    const zona = document.getElementById('result-area');
    const y0 = zona.getBoundingClientRect().top;
    const arriba = (sel) => {
      const el = zona.querySelector(sel);
      return el ? Math.round(el.getBoundingClientRect().top - y0) : null;
    };
    const visibleSinBajar = (texto) => {
      const b = Array.from(zona.querySelectorAll('button')).find((x) => x.textContent.includes(texto));
      if (!b) return false;
      const r = b.getBoundingClientRect();
      return r.width > 0 && r.top >= 0 && r.bottom <= innerHeight;
    };
    const texto = zona.textContent || '';
    // 12-11-2026: «Guardar como Gold» salió de esta lista. Aquí se entra como
    // gestor, y desde ese día la plantilla Gold la guarda coordinación (PN-33).
    const piezas = [
      'LO QUE USTED VA A AUDITAR', 'LOS SOPORTES DE ESTA GLOSA', 'INDICADOR DE RIESGO',
      'Desglose de confianza', 'PILOTO AUTOMÁTICO', 'Auditor Forense', 'Validar', 'Refinar con IA',
      'Versiones', 'Nueva glosa', 'Imprimir / PDF radicable', 'Copiar texto',
    ];
    // «Marcar respondida» depende del veredicto (decisión de Yesid, 06-10):
    // con el escrito «NO LISTO PARA RADICAR» no se ofrece.
    const franja = zona.querySelector('.res-veredicto');
    const estado = franja && /res-veredicto-(bloqueado|listo|revisar)/.exec(franja.className);
    const pestanas = Array.from(zona.querySelectorAll('.res-pestana')).map((b) => ({
      texto: b.textContent.trim(),
      elegida: b.getAttribute('aria-selected') === 'true',
    }));
    // La caja con barra propia que contiene el resultado.
    let caja = zona;
    while (caja && caja !== document.body) {
      const cs = getComputedStyle(caja);
      if (/(auto|scroll)/.test(cs.overflowY) && caja.scrollHeight > caja.clientHeight) break;
      caja = caja.parentElement;
    }
    const alto = zona.scrollHeight;
    const datos = {
      veredicto_y: arriba('.res-veredicto'),
      escrito_y: arriba('.res-dictamen'),
      alto_total: alto,
      imprimir_sin_bajar: visibleSinBajar('Imprimir / PDF radicable'),
      copiar_sin_bajar: visibleSinBajar('Copiar texto'),
      motivos: zona.querySelectorAll('.res-veredicto-motivos li').length,
      pestanas,
      piezas_que_faltan: piezas.filter((t) => !texto.toUpperCase().includes(t.toUpperCase())),
      veredicto: estado ? estado[1] : null,
      ofrece_marcar_respondida: !!zona.querySelector('#btn-indiv-respondida'),
    };
    // Al bajar hasta el final, la franja sigue a la vista.
    if (caja && caja !== document.body) caja.scrollTop = caja.scrollHeight;
    else window.scrollTo(0, document.body.scrollHeight);
    const v = zona.querySelector('.res-veredicto');
    const r = v ? v.getBoundingClientRect() : null;
    datos.franja_fija = !!(r && r.top >= 0 && r.top < 220 && r.bottom > 0);
    if (caja && caja !== document.body) caja.scrollTop = 0;
    else window.scrollTo(0, 0);
    return datos;
  });
}

// Etapa 4 (06-10-2026): mientras analiza, un solo indicador; si falla, una
// tarjeta fija con el motivo y «Volver a intentar».
async function medirEspera(page) {
  await page.route('**/analizar/resultado/**', async (route) => {
    await espera(4000);
    await route.continue().catch(() => {});
  });
  await page.evaluate(() => { document.getElementById('f-factura').value = 'HUS0000999902'; });
  await page.click('#btn-analizar');
  await espera(1500);
  const primero = await page.evaluate(() => {
    const visible = (el) => !!el && el.getClientRects().length > 0
      && getComputedStyle(el).visibility !== 'hidden' && getComputedStyle(el).display !== 'none';
    const indicadores = [];
    const telon = document.getElementById('loading');
    if (telon && telon.classList.contains('show') && visible(telon)) indicadores.push('telón');
    if (visible(document.getElementById('pa-pipeline'))) indicadores.push('agentes');
    const flotantes = Array.from(document.querySelectorAll('body > div')).filter((el) =>
      getComputedStyle(el).position === 'fixed' && /Trabajando en|Analizando la glosa/.test(el.textContent || '') && visible(el));
    if (flotantes.length) indicadores.push('panel flotante');
    const enResultado = document.querySelector('#result-area .res-espera');
    if (visible(enResultado)) indicadores.push('espera en el resultado');
    const reloj = enResultado ? enResultado.querySelector('.res-espera-reloj') : null;
    return { indicadores, reloj: reloj ? reloj.textContent : null };
  });
  await espera(2200);
  const reloj2 = await page.evaluate(() => {
    const el = document.querySelector('#result-area .res-espera-reloj');
    return el ? el.textContent : null;
  });
  await page.waitForFunction(
    () => /LEVANTAMIENTO/.test((document.getElementById('result-area') || {}).innerText || ''),
    null,
    { timeout: 300000 }
  );
  await page.unroute('**/analizar/resultado/**');
  await espera(1500);
  await cerrarLoQueEstorba(page);
  return { indicadores: primero.indicadores, reloj_avanza: !!(primero.reloj && reloj2 && primero.reloj !== reloj2) };
}

async function medirError(page) {
  await page.route('**/analizar/async', (route) =>
    route.fulfill({ status: 500, contentType: 'application/json', body: JSON.stringify({ detail: 'falla de prueba del motor' }) })
  );
  await page.evaluate(() => { document.getElementById('f-factura').value = 'HUS0000999903'; });
  await page.click('#btn-analizar');
  await espera(1500);
  const tarjeta = await page.evaluate(() => {
    const c = document.querySelector('#result-area .res-error');
    if (!c) return null;
    return {
      texto: c.textContent,
      boton: !!Array.from(c.querySelectorAll('button')).find((b) => /Volver a intentar/.test(b.textContent)),
    };
  });
  await espera(8000);
  const sigue = await page.evaluate(() => !!document.querySelector('#result-area .res-error'));
  await page.unroute('**/analizar/async');
  return { tarjeta, sigue_a_los_8_s: sigue };
}

// Etapa 7 (06-10): «Analizar todos» como tablero. Una factura de tres
// conceptos (la lista la contesta la prueba); el segundo falla a propósito y
// después se sigue con los que faltan. Se mide lo que se ve en el tablero,
// la espera de la derecha y que no salga un aviso por concepto.
const CONCEPTOS_DEL_LOTE = [
  { id: 990001, concepto_id: null, codigo_glosa: 'TA0201', cups: '890202', servicio: 'CONSULTA DE PRIMERA VEZ POR MEDICINA GENERAL', valor_objetado: 85000, observacion_eps: 'DIFERENCIA EN EL VALOR DE LA CONSULTA FRENTE A LA TARIFA PACTADA', eps: 'FAMISANAR EPS' },
  { id: 990002, concepto_id: null, codigo_glosa: 'TA0301', cups: '903809', servicio: 'HEMOGRAMA IV', valor_objetado: 19600, observacion_eps: 'MAYOR VALOR COBRADO EN EL LABORATORIO CLINICO', eps: 'FAMISANAR EPS' },
  { id: 990003, concepto_id: null, codigo_glosa: 'SO0101', cups: '871121', servicio: 'RADIOGRAFIA DE TORAX', valor_objetado: 55000, observacion_eps: 'NO SE ADJUNTA EL SOPORTE DE LA LECTURA DEL ESTUDIO', eps: 'FAMISANAR EPS' },
];

async function medirLote(page) {
  const tablero = () =>
    page.evaluate(() => ({
      titulo: (document.querySelector('#lote-progreso .lote-progreso-titulo') || {}).textContent || null,
      estados: Array.from(document.querySelectorAll('#f-factura-conceptos .concepto-row')).map(
        (f) => (f.querySelector('.lote-estado') || {}).textContent || ''
      ),
      // 16-12-2026: «Detener» y «Seguir» todavía llevan onclick (el #1534 no
      // los pasó a data-pa-accion); se buscan de las dos formas.
      detener: !!document.querySelector('#lote-progreso button[onclick="detenerLote()"], #lote-progreso button[data-pa-accion="detener-lote"]'),
      seguir: (document.querySelector('#lote-progreso button[onclick="seguirLote()"], #lote-progreso button[data-pa-accion="seguir-lote"]') || {}).textContent || null,
      analizar_todos_deshabilitado: !!(document.querySelector('#f-factura-conceptos button[data-pa-accion="responder-todos-conceptos"]') || {}).disabled,
      espera_lote: (document.querySelector('#result-area .res-espera-lote') || {}).textContent || null,
    }));
  const avisos = [];
  const anotarAvisos = () =>
    page.evaluate(() => Array.from(document.querySelectorAll('#toasts .toast-title')).map((t) => t.textContent.trim()));
  const terminado = () =>
    page.waitForFunction(
      () => /Lote terminado/.test((document.querySelector('#lote-progreso .lote-progreso-titulo') || {}).textContent || ''),
      null,
      { timeout: 300000 }
    );
  await page.route('**/glosas/por-factura**', (r) =>
    r.fulfill({ contentType: 'application/json', body: JSON.stringify({ glosas: CONCEPTOS_DEL_LOTE, eps: 'FAMISANAR EPS', tercero_nombre: 'FAMISANAR EPS' }) })
  );
  await page.route('**/glosas/duplicados**', (r) =>
    r.fulfill({ contentType: 'application/json', body: JSON.stringify({ total: 0, duplicados: [] }) })
  );
  const falla = (route) =>
    /TA0301/.test(route.request().postData() || '')
      ? route.fulfill({ status: 500, contentType: 'application/json', body: JSON.stringify({ detail: 'falla de prueba del concepto 2' }) })
      : route.continue();
  const lento = async (route) => {
    await espera(3000);
    await route.continue().catch(() => {});
  };
  const aceptar = (d) => d.accept();
  page.on('dialog', aceptar);
  await page.evaluate(() => {
    document.querySelectorAll('#toasts > *').forEach((t) => t.remove());
    document.getElementById('f-factura').value = 'HUS0000999950';
    buscarConceptosFactura('HUS0000999950');
  });
  await page.waitForFunction(() => document.querySelectorAll('#f-factura-conceptos .concepto-row').length === 3, null, { timeout: 60000 });
  await page.route('**/analizar/async', falla);
  await page.route('**/analizar/resultado/**', lento);
  await page.click('#f-factura-conceptos button[data-pa-accion="responder-todos-conceptos"]');
  await espera(1800);
  const durante = await tablero();
  await page.unroute('**/analizar/resultado/**', lento);
  const vigilar = setInterval(() => { anotarAvisos().then((a) => avisos.push(...a)).catch(() => {}); }, 400);
  await terminado();
  await espera(600);
  const con_falla = await tablero();
  await page.unroute('**/analizar/async', falla);
  await page.click('#lote-progreso button[onclick="seguirLote()"]');
  await espera(800);
  await terminado();
  await espera(600);
  clearInterval(vigilar);
  const al_seguir = await tablero();
  al_seguir.acordeon = await page.evaluate(() =>
    Array.from(document.querySelectorAll('#result-area details[data-lote-idx] > summary')).map((s) =>
      s.textContent.replace(/\s+/g, ' ').trim().split(' · ').slice(0, 2).join(' · ')
    )
  );
  al_seguir.encabezado = await page.evaluate(() => (document.querySelector('#result-area .batch-results-wrap h3') || {}).textContent || '');
  al_seguir.numeros = await page.evaluate(() => (window._lote_resultados || []).map((r) => r.n));
  page.off('dialog', aceptar);
  return { durante, con_falla, al_seguir, avisos_por_concepto: [...new Set(avisos)].filter((a) => /Análisis completado|Error en el análisis|Analizando \d/.test(a)) };
}

// Etapa 9 (06-10): el celular y el teclado. El gestor, en una pantalla de
// 390 px: que la página no se corra de lado, que el formulario y el resultado
// vayan uno debajo del otro, que los botones del formulario sean del tamaño de
// un dedo, y que «Etapa» se pueda elegir con el teclado.
async function medirCelular(navegador) {
  const contexto = await navegador.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true });
  const page = await entrar(contexto, 'gestor@prueba.local');
  await espera(2500);
  await cerrarLoQueEstorba(page);
  await page.evaluate(() => { try { paCambiarModo('form'); } catch (e) {} });
  await espera(500);
  const datos = await page.evaluate(() => {
    const form = document.querySelector('#p-analizar > .sidebar').getBoundingClientRect();
    const res = document.getElementById('result-area').getBoundingClientRect();
    const chicos = Array.from(document.querySelectorAll('#p-analizar .sidebar button, #p-analizar .sidebar select, #p-analizar .sidebar input'))
      .filter((el) => el.offsetParent !== null && !['checkbox', 'radio', 'hidden', 'file'].includes(el.type))
      .filter((el) => el.getBoundingClientRect().height < 40)
      .map((el) => (el.id || el.textContent.trim().slice(0, 20) || el.tagName) + ' ' + Math.round(el.getBoundingClientRect().height) + 'px');
    return {
      ancho_pagina: document.documentElement.scrollWidth,
      ancho_ventana: innerWidth,
      formulario: { x: Math.round(form.x), ancho: Math.round(form.width), abajo: Math.round(form.bottom) },
      resultado: { x: Math.round(res.x), ancho: Math.round(res.width), arriba: Math.round(res.top) },
      botones_chicos: chicos,
    };
  });
  await page.focus('.etapa-btn[data-v="INICIAL"]');
  await page.keyboard.press('Tab');
  await page.keyboard.press('Enter');
  datos.teclado = await page.evaluate(() => ({
    etapa: document.getElementById('etapa-v').value,
    marcado: document.querySelector('.etapa-btn[data-v="RATIFICACION"]').getAttribute('aria-pressed'),
  }));
  datos.liquidador = await medirLiquidadorCelular(page);
  await contexto.close();
  return datos;
}

// 27-10-2026 (ronda 2). El liquidador en el celular: el botón «Buscar y liquidar»
// quedaba a 872 px (debajo de la pantalla de 844), después de modalidad, porcentaje
// y año; y la primera cifra de la fila quedaba en x = 541, fuera de la caja de la
// tabla (de 36 a 354): había que deslizarla de lado para ver un solo valor.
async function medirLiquidadorCelular(page) {
  await page.evaluate(() => sidebarTab(null, 'consulta-normativa'));
  await page
    .waitForFunction(() => window._LIQ_FICHA || document.querySelector('#liq-ficha-estado .liq-error'), null, {
      timeout: 20000,
    })
    .catch(() => {});
  const entrada = await page.evaluate(() => {
    const q = document.getElementById('liq-q').getBoundingClientRect();
    const b = document.getElementById('liq-buscar').getBoundingClientRect();
    return {
      campo_abajo: Math.round(q.bottom),
      boton_arriba: Math.round(b.top),
      boton_a_la_vista: b.top >= 0 && b.bottom <= innerHeight,
    };
  });
  await page.evaluate(() => {
    document.getElementById('liq-q').value = '39145';
    document.getElementById('liq-anio').value = '2025';
    document.getElementById('liq-modalidad').value = 'AMBOS';
    document.getElementById('liq-pct').value = '-5';
    liquidarTarifa();
  });
  await page
    .waitForFunction(() => document.querySelector('#liq-resultados table, #liq-resultados .liq-error'), null, {
      timeout: 20000,
    })
    .catch(() => {});
  const fila = await page.evaluate(cifrasALaVista, '#liq-resultados');
  // 28-10-2026 (ronda 3): el modo «Grupo quirúrgico» y «Tarifas más consultadas» también.
  // Antes la primera cifra quedaba en x = 419 (grupo) y en x = 444 (frecuentes), con la
  // caja de 36 a 354: había que deslizar la tabla para ver un valor.
  await page.evaluate(() => {
    document.querySelector('input[name="liq-modo"][value="grupo"]').checked = true;
    liqCambiarModo();
    document.getElementById('liq-grupo').value = '7';
    document.getElementById('liq-anio').value = '2025';
    document.getElementById('liq-pct').value = '-16';
    liquidarGrupo();
  });
  await page
    .waitForFunction(() => document.querySelector('#liq-grupo-resultados table, #liq-grupo-resultados .liq-error'), null, {
      timeout: 20000,
    })
    .catch(() => {});
  const grupo = await page.evaluate(cifrasALaVista, '#liq-grupo-resultados');
  const frecuentes = await page.evaluate(cifrasALaVista, '#liq-frecuentes-cuerpo');
  return { ...entrada, ...fila, grupo, frecuentes };
}

// ¿Se ve al menos una cifra de la primera fila con cifras sin deslizar la tabla de lado?
function cifrasALaVista(sel) {
  const caja = document.querySelector(sel + ' .liq-tabla');
  if (!caja) return { hay_tabla: false };
  const c = caja.getBoundingClientRect();
  const tr = Array.from(caja.querySelectorAll(':scope > table > tbody > tr')).find((x) =>
    Array.from(x.querySelectorAll('b')).some((b) => /\$\s?\d/.test(b.textContent)),
  );
  const cifras = tr ? Array.from(tr.querySelectorAll('b')).filter((x) => /\$\s?\d/.test(x.textContent)) : [];
  const a_la_vista = cifras.filter((x) => {
    const r = x.getBoundingClientRect();
    // Una caja escondida mide 0: eso no es «a la vista».
    return r.width > 0 && r.left >= Math.max(c.left, 0) - 1 && r.right <= Math.min(c.right, innerWidth) + 1;
  });
  return {
    hay_tabla: true,
    cifras: cifras.length,
    cifras_a_la_vista: a_la_vista.length,
    primera_x: cifras[0] ? Math.round(cifras[0].getBoundingClientRect().left) : null,
    caja: [Math.round(c.left), Math.round(c.right)],
    desliza_de_lado: caja.scrollWidth > caja.clientWidth + 1,
    ancho_pagina: document.documentElement.scrollWidth,
  };
}

// Etapa 9: la «detección automática» tiene que volver después de un
// resultado (antes el primer resultado la borraba para toda la sesión).
async function medirDeteccionDespues(page) {
  await page.fill('#f-glosa', 'TA0201 DIFERENCIA EN EL VALOR DE LA CONSULTA. VALOR OBJETADO $ 85.000. CUPS 890202.');
  try {
    await page.waitForFunction(() => {
      const p = document.getElementById('pa-preview-vivo');
      return !!p && p.classList.contains('active') && p.offsetParent !== null;
    }, null, { timeout: 30000 });
    return true;
  } catch (e) {
    return false;
  }
}

// Etapa 9: la etiqueta que nombra un solo campo va enlazada a él (al tocarla
// se llega al campo y el lector de pantalla la lee). Las que quedan sueltas
// son títulos de un grupo de campos.
function medirEtiquetas() {
  const CAMPO = 'input:not([type=hidden]),select,textarea';
  const todas = Array.from(document.querySelectorAll('label'));
  const sueltas = todas
    .filter((l) => !l.htmlFor && !l.querySelector(CAMPO))
    .map((l) => {
      const siguiente = l.nextElementSibling;
      return {
        texto: l.textContent.trim().slice(0, 40),
        campo_al_lado: !!(siguiente && siguiente.matches(CAMPO)),
        campos_en_su_caja: l.parentElement ? l.parentElement.querySelectorAll(CAMPO).length : 0,
      };
    });
  return {
    total: todas.length,
    enlazadas: todas.filter((l) => l.htmlFor).length,
    sueltas,
    for_sin_campo: todas.filter((l) => l.htmlFor && !document.getElementById(l.htmlFor)).map((l) => l.htmlFor),
  };
}

async function ponerModo(page, oscuro) {
  await page.evaluate((oscuro) => {
    if (document.body.classList.contains('dark') !== oscuro) toggleDark();
  }, oscuro);
  await espera(600);
}

// Etapa 6, segunda parte (decisión de Yesid, 06-10: «6 arriba, el resto
// plegado»): qué se ve del menú, si «Más herramientas» abre y cierra, y si
// buscar y borrar deja todo como estaba.
async function medirElMenu(page) {
  const visibles = () =>
    page.evaluate(() =>
      Array.from(document.querySelectorAll('.sn-item'))
        .filter((b) => b.offsetParent !== null)
        .map((b) => (b.querySelector('.sn-item-label') || b).textContent.trim())
    );
  const datos = {};
  datos.se_ve = await visibles();
  datos.mas = await page.evaluate(() => {
    const t = document.getElementById('sn-mas-toggle');
    return t ? { n: (t.querySelector('.sn-mas-n') || {}).textContent, abierto: t.getAttribute('aria-expanded') } : null;
  });
  if (datos.mas) {
    await page.click('#sn-mas-toggle');
    await espera(300);
    datos.abierto = await visibles();
    await page.click('#sn-mas-toggle');
    await espera(300);
    datos.cerrado_otra_vez = await visibles();
  }
  await page.fill('#sn-search-input', 'adres');
  await espera(300);
  datos.buscando_adres = await visibles();
  await page.fill('#sn-search-input', 'a');
  await espera(300);
  await page.fill('#sn-search-input', '');
  await espera(300);
  datos.tras_buscar_y_borrar = await visibles();
  return datos;
}

// Etapa 6 (06-10): abre, uno por uno, los botones del menú que este cargo
// ve, y anota los repetidos y los que contestan «sin permiso» (401/403) o
// sacan un aviso de error. Los que llevan a otra página no se abren.
async function recorrerMenu(page) {
  const malas = [];
  const alResponder = (r) => {
    if ([401, 403].includes(r.status())) malas.push(r.status() + ' ' + new URL(r.url()).pathname);
  };
  page.on('response', alResponder);
  // En el menú del gestor, lo de «Más herramientas» también se abre.
  await page.evaluate(() => {
    if (document.getElementById('sn-mas-lista')) snAbrirMas(true, true);
  });
  const botones = await page.evaluate(() =>
    Array.from(document.querySelectorAll('.sn-item'))
      .filter((b) => b.offsetParent !== null)
      .map((b) => ({
        texto: (b.querySelector('.sn-item-label') || b).textContent.trim(),
        afuera: /window\.location/.test(b.getAttribute('onclick') || ''),
      }))
  );
  const nombres = botones.map((b) => b.texto);
  const repetidos = nombres.filter((t, i) => nombres.findIndex((x) => x.toLowerCase() === t.toLowerCase()) !== i);
  const sinPermiso = [];
  for (const b of botones) {
    if (b.afuera) continue;
    malas.length = 0;
    await page.evaluate((txt) => {
      document.querySelectorAll('#toasts > *').forEach((t) => t.remove());
      const el = Array.from(document.querySelectorAll('.sn-item')).find(
        (x) => x.offsetParent !== null && (x.querySelector('.sn-item-label') || x).textContent.trim() === txt
      );
      if (el) el.click();
    }, b.texto);
    await espera(1500);
    const avisos = await page.evaluate(() =>
      Array.from(document.querySelectorAll('#toasts .toast.error, #toasts .toast-error')).map((t) =>
        t.textContent.replace(/\s+/g, ' ').trim().slice(0, 120)
      )
    );
    if (malas.length || avisos.length) sinPermiso.push({ boton: b.texto, respuestas: [...new Set(malas)], avisos });
  }
  page.off('response', alResponder);
  return { botones: nombres, repetidos, sin_permiso: sinPermiso };
}

// 27-10-2026. El liquidador de tarifas rehecho: que la ficha cargue y que todo se
// lea en claro y en oscuro (la tarjeta tenía un fondo claro escrito a mano que en
// oscuro dejaba letra clara sobre fondo claro). Se abren los plegables.
async function medirLiquidador(page) {
  await page.evaluate(() => sidebarTab(null, 'consulta-normativa'));
  await page
    .waitForFunction(() => window._LIQ_FICHA || document.querySelector('#liq-datos-clave .liq-error'), null, {
      timeout: 20000,
    })
    .catch(() => {});
  // 27-10-2026 (revisión): la calculadora se tiene que ver al entrar, sin bajar.
  const calculadora = await page.evaluate(() => {
    const q = document.getElementById('liq-q').getBoundingClientRect();
    return { y: Math.round(q.top), a_la_vista: q.top >= 0 && q.bottom <= innerHeight };
  });
  await page.evaluate(() => {
    document.querySelectorAll('#p-consulta-normativa details').forEach((d) => (d.open = true));
  });
  const cargo = await page.evaluate(() => !!window._LIQ_FICHA);
  const filas = await page.evaluate(() => document.querySelectorAll('#liq-frecuentes-cuerpo tbody tr').length);
  const zonas = ['#p-consulta-normativa'];
  // 27-10-2026 (revisión): se mide también con resultados en la tabla. Antes se
  // medía con #liq-resultados vacío y la etiqueta «SOAT 2026» (4,29 a 1) no se veía.
  // Año 2025 y −5 %: salen el sello «Impreso distinto de la cuenta» (39145) y el desglose
  // de la cirugía (471102).
  const claro = { medidos: 0, fallas: [] };
  const oscuro = { medidos: 0, fallas: [] };
  let busqueda_filas = 0;
  for (const q of ['39145', '471102']) {
    await page.evaluate((q) => {
      document.getElementById('liq-q').value = q;
      document.getElementById('liq-anio').value = '2025';
      document.getElementById('liq-modalidad').value = 'AMBOS';
      document.getElementById('liq-pct').value = '-5';
      liquidarTarifa();
    }, q);
    await page
      .waitForFunction(() => document.querySelector('#liq-resultados table, #liq-resultados .liq-error, #liq-resultados .liq-ojo'), null, {
        timeout: 20000,
      })
      .catch(() => {});
    busqueda_filas += await page.evaluate(() => document.querySelectorAll('#liq-resultados tbody tr').length);
    for (const [oscuroSi, acum] of [[false, claro], [true, oscuro]]) {
      await ponerModo(page, oscuroSi);
      const m = await page.evaluate(medirContraste, zonas);
      acum.medidos += m.medidos;
      acum.fallas.push(...m.fallas);
    }
    await ponerModo(page, false);
  }
  return { cargo, filas, claro, oscuro, calculadora, busqueda_filas };
}

// Elementos fijos (flotantes) que quedan encima del resultado.
async function flotantesSobreElResultado(page) {
  return page.evaluate(() => {
    const zona = document.getElementById('result-area');
    if (!zona) return [];
    const z = zona.getBoundingClientRect();
    const visibles = Array.from(document.querySelectorAll('body *')).filter((el) => {
      const cs = getComputedStyle(el);
      if (cs.position !== 'fixed' || cs.display === 'none' || cs.visibility === 'hidden') return false;
      const r = el.getBoundingClientRect();
      if (!r.width || !r.height || r.width > 200 || r.height > 200) return false;
      return r.left < z.right && r.right > z.left && r.top < Math.min(z.bottom, innerHeight) && r.bottom > z.top;
    });
    return visibles.map((el) => el.id || el.className || el.tagName);
  });
}

(async () => {
  let navegador;
  try {
    navegador = await playwright.chromium.launch();
  } catch (e) {
    console.log(JSON.stringify({ sin_navegador: 'no se pudo abrir Chromium: ' + String(e.message || e).slice(0, 200) }));
    return;
  }
  const informe = {};
  try {
    for (const [quien, email] of [
      ['gestor', 'gestor@prueba.local'],
      ['coordinador', 'coordinador@prueba.local'],
    ]) {
      const contexto = await navegador.newContext({ viewport: { width: 1440, height: 900 } });
      const page = await entrar(contexto, email);
      const datos = {};
      datos.arranca_oscuro = await page.evaluate(() => document.body.classList.contains('dark'));
      const alEntrar = await loQueSaleAlEntrar(page);
      datos.errores_al_entrar = alEntrar.errores;
      datos.recorridos_al_entrar = alEntrar.recorridos;
      datos.texto_al_entrar = await page.evaluate(() => document.body.innerText);
      if (quien === 'gestor') {
        datos.etiquetas = await page.evaluate(medirEtiquetas);
        await cerrarLoQueEstorba(page);
        await analizarUnaGlosa(page);
        const zonas = ['#result-area'];
        await ponerModo(page, false);
        datos.capas = await medirCapas(page);
        datos.contraste_claro = await page.evaluate(medirContraste, zonas);
        datos.flotantes_sobre_el_resultado = await flotantesSobreElResultado(page);
        datos.texto_visible = await page.evaluate(() => document.body.innerText);
        await ponerModo(page, true);
        datos.contraste_oscuro = await page.evaluate(medirContraste, zonas);
        await ponerModo(page, false);
        datos.espera = await medirEspera(page);
        datos.error = await medirError(page);
        datos.deteccion_despues = await medirDeteccionDespues(page);
        datos.lote = await medirLote(page);
        datos.contraste_lote = await page.evaluate(medirContraste, ['#f-factura-conceptos']);
        await cerrarLoQueEstorba(page);
        datos.liquidador = await medirLiquidador(page);
      }
      // Al final, porque cada botón cambia de pantalla.
      await cerrarLoQueEstorba(page);
      datos.el_menu = await medirElMenu(page);
      datos.menu = await recorrerMenu(page);
      informe[quien] = datos;
      await contexto.close();
    }
    informe.celular = await medirCelular(navegador);
  } finally {
    await navegador.close();
  }
  console.log(JSON.stringify(informe));
})().catch((e) => {
  console.error(e);
  process.exit(1);
});
