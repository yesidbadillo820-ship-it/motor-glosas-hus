/*
 * Estado de las reclamaciones en el SIA de la ADRES — lo que se lee de la página.
 *
 * Un solo archivo para dos usos:
 *
 *  1. El bot (tools/estado_reclamaciones_adres.py) lo carga en la pestaña del
 *     SIA y llama a window.__estadoAdres.leer(), .marcarSiguiente(), etc.
 *     Antes de cargarlo pone window.__estadoAdresBot = true, para que no
 *     arranque el recorrido de la consola.
 *
 *  2. PLAN B, sin instalar nada: en Chrome, con la consulta del SIA abierta
 *     («Consulte el estado de su reclamación», ya en la página 1), F12 →
 *     pestaña «Console» → pegar TODO este archivo → Enter. Recorre las
 *     páginas solo y al final descarga un CSV. Si se corta, escriba
 *     __estadoAdres.descargar() para bajar lo que lleva.
 *
 * No se escribe nada en el portal: solo se lee la tabla y se pulsa
 * «siguiente» o el número de la página.
 *
 * Nadie ha visto todavía por dentro la página real de la consulta: por eso
 * no se busca un botón con nombre fijo, sino la tabla con más renglones, su
 * paginador y el botón de «siguiente» por su texto, su título o su
 * aria-label. Funciona con tablas HTML y con las rejillas de Angular
 * (role="row"/"cell").
 */
(function () {
  'use strict';

  function limpio(t) {
    return String(t == null ? '' : t).replace(/\s+/g, ' ').trim();
  }

  function visible(el) {
    if (!el || !el.getClientRects || !el.getClientRects().length) return false;
    var cs = window.getComputedStyle(el);
    return cs.visibility !== 'hidden' && cs.display !== 'none' && cs.opacity !== '0';
  }

  // ── La tabla ─────────────────────────────────────────────────────────

  function filasDeTabla(tabla) {
    // Solo las filas de ESTA tabla, no las de una tabla metida dentro.
    var filas = [];
    var secciones = [tabla].concat(Array.prototype.slice.call(tabla.children).filter(function (c) {
      return /^(THEAD|TBODY|TFOOT)$/.test(c.tagName);
    }));
    secciones.forEach(function (s) {
      Array.prototype.slice.call(s.children).forEach(function (c) {
        if (c.tagName === 'TR') filas.push(c);
      });
    });
    return filas;
  }

  function celdas(tr) {
    return Array.prototype.slice.call(tr.children).filter(function (c) {
      return c.tagName === 'TD' || c.tagName === 'TH';
    });
  }

  function leerTablaHtml(tabla) {
    var trs = filasDeTabla(tabla).filter(visible);
    if (!trs.length) return null;
    var enc = [];
    var cuerpo = [];
    trs.forEach(function (tr) {
      var cs = celdas(tr);
      var esEncabezado = (tr.parentElement && tr.parentElement.tagName === 'THEAD') ||
        (cs.length && cs.every(function (c) { return c.tagName === 'TH'; }) && !cuerpo.length);
      if (esEncabezado) {
        if (!enc.length) enc = cs.map(function (c) { return limpio(c.innerText); });
      } else {
        cuerpo.push(cs.map(function (c) { return limpio(c.innerText); }));
      }
    });
    return { encabezados: enc, filas: cuerpo };
  }

  function leerRejillaAria(rejilla) {
    var filas = Array.prototype.slice.call(rejilla.querySelectorAll('[role="row"]')).filter(visible);
    if (!filas.length) return null;
    var enc = [];
    var cuerpo = [];
    filas.forEach(function (f) {
      var cab = f.querySelectorAll('[role="columnheader"]');
      if (cab.length && !enc.length) {
        enc = Array.prototype.slice.call(cab).map(function (c) { return limpio(c.innerText); });
        return;
      }
      var cs = f.querySelectorAll('[role="cell"], [role="gridcell"]');
      if (cs.length) cuerpo.push(Array.prototype.slice.call(cs).map(function (c) { return limpio(c.innerText); }));
    });
    return { encabezados: enc, filas: cuerpo };
  }

  // Un renglón que solo dice «No hay registros» no es un dato.
  function esMensaje(fila, columnas) {
    var llenas = fila.filter(function (c) { return c; });
    return columnas > 1 && llenas.length <= 1 && fila.length <= 1;
  }

  function laTabla() {
    var candidatas = [];
    Array.prototype.slice.call(document.querySelectorAll('table')).forEach(function (t) {
      if (!visible(t)) return;
      var r = leerTablaHtml(t);
      if (r) candidatas.push({ el: t, datos: r });
    });
    Array.prototype.slice.call(document.querySelectorAll('[role="table"], [role="grid"]')).forEach(function (t) {
      if (!visible(t) || t.tagName === 'TABLE') return;
      var r = leerRejillaAria(t);
      if (r) candidatas.push({ el: t, datos: r });
    });
    var mejor = null;
    candidatas.forEach(function (c) {
      var n = c.datos.encabezados.length || (c.datos.filas[0] || []).length;
      c.datos.filas = c.datos.filas.filter(function (f) { return !esMensaje(f, n); });
      var peso = c.datos.filas.length * 100 + n;
      if (!mejor || peso > mejor.peso) mejor = { el: c.el, datos: c.datos, peso: peso };
    });
    return mejor;
  }

  // ── El paginador ─────────────────────────────────────────────────────

  var SEL_PAGINADOR = 'nav[aria-label*="agin" i], .pagination, [class*="paginat" i], [class*="paginad" i], ' +
    'mat-paginator, p-paginator, ngb-pagination, pagination-controls, [role="navigation"]';
  var CLICABLE = 'button, a, [role="button"], li, span[tabindex], div[tabindex]';

  function paginador(tabla) {
    var todos = Array.prototype.slice.call(document.querySelectorAll(SEL_PAGINADOR)).filter(visible);
    // Si hay varios, el que esté después de la tabla y más cerca de ella.
    if (!todos.length) return document.body;
    if (!tabla) return todos[0];
    var abajo = tabla.getBoundingClientRect().bottom;
    todos.sort(function (a, b) {
      return Math.abs(a.getBoundingClientRect().top - abajo) - Math.abs(b.getBoundingClientRect().top - abajo);
    });
    // Que no sea un ancestro enorme que contenga la tabla entera.
    var propio = todos.filter(function (p) { return !p.contains(tabla); });
    return propio[0] || todos[0];
  }

  function deshabilitado(el) {
    if (el.disabled || el.getAttribute('aria-disabled') === 'true') return true;
    var li = el.closest('li');
    var clases = (el.className && el.className.baseVal !== undefined ? el.className.baseVal : el.className) || '';
    var clasesLi = li ? (li.className || '') : '';
    return /disabled|deshabilit/i.test(clases) || /disabled|deshabilit/i.test(clasesLi);
  }

  function rotulo(el) {
    return limpio([el.getAttribute('aria-label'), el.getAttribute('title'), el.innerText].join(' '));
  }

  function elSiguiente(caja, tabla) {
    var cand = Array.prototype.slice.call(caja.querySelectorAll(CLICABLE)).filter(visible).filter(fuera(tabla));
    // De más seguro a menos: «siguiente» dicho con palabras, después las
    // flechas. «»» y «último» casi siempre son «ir al final»: nunca se usan
    // si hay otra opción.
    var reglas = [
      function (el) { return /siguiente|next|pr[oó]xim/i.test(el.getAttribute('aria-label') || '') ||
        /siguiente|next|pr[oó]xim/i.test(el.getAttribute('title') || ''); },
      function (el) { return /^(siguiente|sig\.?|next)\b/i.test(limpio(el.innerText)); },
      function (el) { return /^(›|>|❯|→|⟩)$/.test(limpio(el.innerText)); },
    ];
    for (var i = 0; i < reglas.length; i++) {
      var hallados = cand.filter(function (el) {
        return reglas[i](el) && !/[uú]ltim|last|final/i.test(rotulo(el));
      });
      // Si un <li> y su <a> cumplen los dos, se pulsa el de adentro.
      hallados = hallados.filter(function (el) {
        return !hallados.some(function (otro) { return otro !== el && el.contains(otro); });
      });
      if (hallados.length) return hallados[0];
    }
    var dobles = cand.filter(function (el) { return /^(»|>>)$/.test(limpio(el.innerText)); });
    return dobles.length === 1 ? dobles[0] : null;
  }

  // Lo que está DENTRO de la tabla nunca es el paginador: un número de
  // solicitud con enlace no es un número de página.
  function fuera(tabla) {
    return function (el) { return !(tabla && tabla.contains(el)); };
  }

  function textoFuera(caja, tabla) {
    var t = limpio(caja.innerText);
    if (tabla && caja.contains(tabla)) t = t.replace(limpio(tabla.innerText), ' ');
    return t;
  }

  function numerosVisibles(caja, tabla) {
    var vistos = {};
    Array.prototype.slice.call(caja.querySelectorAll(CLICABLE)).filter(visible).filter(fuera(tabla)).forEach(function (el) {
      var t = limpio(el.innerText);
      if (!/^\d{1,5}$/.test(t)) return;
      // El de adentro: el <a> y no su <li>.
      if (el.querySelector && Array.prototype.slice.call(el.querySelectorAll(CLICABLE)).some(function (h) {
        return limpio(h.innerText) === t;
      })) return;
      if (!vistos[t]) vistos[t] = el;
    });
    return vistos;
  }

  function activa(caja, tabla) {
    var sel = '[aria-current="page"], [aria-current="true"], .active, .selected, .current, .p-highlight, ' +
      '[class*="active" i], [class*="actual" i], [class*="current" i]';
    var marcas = Array.prototype.slice.call(caja.querySelectorAll(sel)).filter(visible).filter(fuera(tabla))
      .filter(function (el) { return !/inactiv/i.test(String(el.className || '')); });
    for (var i = 0; i < marcas.length; i++) {
      var t = limpio(marcas[i].innerText);
      if (/^\d{1,5}$/.test(t)) return parseInt(t, 10);
    }
    var texto = textoFuera(caja, tabla);
    var m = texto.match(/p[aá]gina\s*(\d{1,5})\s*(?:de|\/)\s*(\d{1,5})/i);
    if (m) return parseInt(m[1], 10);
    return null;
  }

  function totales(caja, tabla) {
    var texto = textoFuera(caja, tabla);
    var out = { total_paginas: null, total_registros: null };
    var m = texto.match(/p[aá]gina\s*\d{1,5}\s*(?:de|\/)\s*(\d{1,5})/i);
    if (m) out.total_paginas = parseInt(m[1], 10);
    var r = texto.match(/(\d[\d.,]*)\s*[-–]\s*(\d[\d.,]*)\s*(?:de|of)\s*(\d[\d.,]*)/i);
    if (r) out.total_registros = parseInt(r[3].replace(/[.,]/g, ''), 10);
    var r2 = texto.match(/(?:total|registros)\D{0,15}(\d[\d.,]*)/i);
    if (out.total_registros === null && r2) out.total_registros = parseInt(r2[1].replace(/[.,]/g, ''), 10);
    if (out.total_paginas === null) {
      var nums = Object.keys(numerosVisibles(caja, tabla)).map(Number);
      if (nums.length) out.total_paginas = Math.max.apply(null, nums);
    }
    return out;
  }

  // ── Lo que el bot pide ───────────────────────────────────────────────

  function firma(filas) {
    // Corta y estable: alcanza para saber si la tabla cambió de página.
    var s = JSON.stringify(filas);
    var h = 0;
    for (var i = 0; i < s.length; i++) h = (h * 31 + s.charCodeAt(i)) | 0;
    return filas.length + ':' + h;
  }

  function hayLogin() {
    return Array.prototype.slice.call(document.querySelectorAll('input[type="password"]')).some(visible);
  }

  function cargando() {
    return Array.prototype.slice.call(document.querySelectorAll(
      '.spinner, [class*="spinner" i], [class*="loading" i], [class*="cargando" i], ' +
      'mat-progress-spinner, mat-spinner, .p-progress-spinner, [aria-busy="true"], .blockUI'
    )).some(visible);
  }

  function leer() {
    var t = laTabla();
    var el = t && t.el;
    var caja = paginador(el);
    var sig = elSiguiente(caja, el);
    var tot = totales(caja, el);
    return {
      url: location.href,
      login: hayLogin(),
      cargando: cargando(),
      tabla: t ? t.datos : null,
      firma: t ? firma(t.datos.filas) : null,
      pagina_activa: activa(caja, el),
      total_paginas: tot.total_paginas,
      total_registros: tot.total_registros,
      hay_siguiente: !!(sig && !deshabilitado(sig)),
      paginas_visibles: Object.keys(numerosVisibles(caja, el)).map(Number).sort(function (a, b) { return a - b; }),
      texto_consulta: /consulte el estado de su reclamaci/i.test(document.body.innerText || ''),
    };
  }

  function quitarMarcas() {
    Array.prototype.slice.call(document.querySelectorAll('[data-bot-adres]')).forEach(function (el) {
      el.removeAttribute('data-bot-adres');
    });
  }

  // Marca el botón para que el bot lo pulse con un clic de verdad.
  function marcarSiguiente() {
    quitarMarcas();
    var t = laTabla();
    var sig = elSiguiente(paginador(t && t.el), t && t.el);
    if (!sig || deshabilitado(sig)) return false;
    sig.setAttribute('data-bot-adres', 'siguiente');
    return true;
  }

  function marcarPagina(n) {
    quitarMarcas();
    var t = laTabla();
    var el = numerosVisibles(paginador(t && t.el), t && t.el)[String(n)];
    if (!el) return false;
    el.setAttribute('data-bot-adres', 'pagina');
    return true;
  }

  // El enlace o la tarjeta «Consulte el estado de su reclamación» de la portada.
  function marcarConsulta() {
    quitarMarcas();
    var cand = Array.prototype.slice.call(document.querySelectorAll('a, button, [role="button"], [role="link"], h2, h3, h4, div'))
      .filter(visible)
      .filter(function (el) { return /consulte el estado de su reclamaci/i.test(limpio(el.innerText)); });
    // El más pequeño que lo contenga: el enlace y no la página entera.
    cand.sort(function (a, b) { return limpio(a.innerText).length - limpio(b.innerText).length; });
    if (!cand.length) return false;
    var el = cand[0].closest('a, button, [role="button"], [role="link"]') || cand[0];
    el.setAttribute('data-bot-adres', 'consulta');
    return true;
  }

  // ── Plan B: el recorrido entero desde la consola ─────────────────────

  var acumulado = { encabezados: [], filas: [], paginas: 0 };

  function csv() {
    var esc = function (v) { v = String(v == null ? '' : v); return /[";\n]/.test(v) ? '"' + v.replace(/"/g, '""') + '"' : v; };
    var lineas = [acumulado.encabezados.concat(['Página']).map(esc).join(';')];
    acumulado.filas.forEach(function (f) { lineas.push(f.map(esc).join(';')); });
    return '﻿' + lineas.join('\r\n');
  }

  function descargar() {
    var a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([csv()], { type: 'text/csv;charset=utf-8' }));
    var d = new Date();
    var dos = function (n) { return String(n).padStart(2, '0'); };
    a.download = 'ESTADO_RECLAMACIONES_ADRES_' + d.getFullYear() + dos(d.getMonth() + 1) + dos(d.getDate()) + '.csv';
    document.body.appendChild(a);
    a.click();
    a.remove();
    return acumulado.filas.length + ' renglones de ' + acumulado.paginas + ' páginas';
  }

  function esperar(ms) { return new Promise(function (r) { setTimeout(r, ms); }); }

  async function recorrer() {
    var vistas = {};
    var antes = leer();
    if (!antes.tabla) { console.warn('No veo la tabla de la consulta. Ábrala y vuelva a pegar esto.'); return; }
    acumulado.encabezados = antes.tabla.encabezados;
    var pagina = antes.pagina_activa || 1;
    for (;;) {
      var hoy = leer();
      vistas[hoy.firma] = true;
      hoy.tabla.filas.forEach(function (f) { acumulado.filas.push(f.concat([pagina])); });
      acumulado.paginas++;
      console.log('Página ' + pagina + (hoy.total_paginas ? ' de ' + hoy.total_paginas : '') + ' · ' + acumulado.filas.length + ' renglones');
      if (!marcarSiguiente()) break;
      document.querySelector('[data-bot-adres="siguiente"]').click();
      var nueva = null;
      for (var i = 0; i < 120; i++) {  // hasta 60 s por página
        await esperar(500);
        var r = leer();
        if (r.login) { console.warn('Se cerró la sesión. Descargue lo que va con __estadoAdres.descargar()'); return descargar(); }
        if (r.tabla && r.firma !== hoy.firma && !vistas[r.firma] && !r.cargando) {
          await esperar(700);
          var otra = leer();
          if (otra.firma === r.firma) { nueva = otra; break; }
        }
      }
      if (!nueva) { console.warn('La página ' + (pagina + 1) + ' no cargó en 60 s. Descargo lo que va.'); break; }
      pagina = nueva.pagina_activa || pagina + 1;
    }
    console.log('Listo: ' + descargar());
  }

  window.__estadoAdres = {
    leer: leer,
    marcarSiguiente: marcarSiguiente,
    marcarPagina: marcarPagina,
    marcarConsulta: marcarConsulta,
    recorrer: recorrer,
    descargar: descargar,
  };
  if (!window.__estadoAdresBot) recorrer();
})();
