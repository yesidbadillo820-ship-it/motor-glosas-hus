/* Radicación ante entidades — R1: preparar, sin enviar nada (03-11-2026).

   Yesid, 03-11-2026, con una pantalla de Stitch: «una pagina para que se pueda
   radicar a las diferentes entidades asi nos toque ir haciendo paso a paso como
   lo hemos echo con dispensario y coosalud»; y «dale, arranca con la R1».

   Por entidad: lo abierto, lo LISTO para radicar, lo que vence primero, por
   dónde se radica (ficha de entidades, sin usuarios ni claves) y cómo va el
   libro de radicación. Al abrir una entidad: sus glosas, el paquete de PDF
   radicables de lo LISTO (/glosas/lote/pdf-zip, de a 50) y, solo donde hay
   robot o portal con persona, «Mandar al libro» (/radicacion/encolar:
   coordinación y, desde el 20-11-2026, el gestor con SUS facturas, PN-65).
   Nada de esto envía un correo ni abre un portal. El gestor ve aquí solo las
   facturas que el libro de recepción le asignó (lo filtra el motor).
   Datos: GET /radicacion/entidades y /radicacion/entidades/lote
   (app/services/radicacion_entidades.py). */
(function () {
  'use strict';
  var esc = V2.esc;
  var api = V2.api;

  var MODOS = {
    ROBOT: ['Portal con robot', 'El robot del PC lo radica desde el libro, con su piloto.'],
    PERSONA: ['Portal con persona', 'El portal pide captcha o token: lo radica una persona desde el libro.'],
    CORREO: ['Por correo', 'Se radica por correo con el paquete. Al abrir la entidad, el motor dice a quién, el asunto y el texto (el envío desde el motor es la R2).'],
    PORTAL: ['Portal sin robot', 'Se radica a mano en el portal de la entidad.'],
    FISICO: ['Físico', 'Se radica en físico.'],
    SIN_DEFINIR: ['Sin canal en la ficha', 'La ficha de entidades no dice por dónde: complétela en la Suite.'],
  };
  var TOPE_ZIP = 50; // lo que acepta /glosas/lote/pdf-zip por pedido

  function fecha(iso) {
    if (!iso) return '—';
    var d = new Date(iso);
    return isNaN(d) ? '—' : d.toLocaleDateString('es-CO', { day: '2-digit', month: '2-digit', year: 'numeric', timeZone: 'America/Bogota' });
  }

  // 17-11-2026 (las 15 facturas reales): la ficha sale por el NIT del pagador.
  // Si el motor no pudo distinguirla (c.por_confirmar), se dice antes de la
  // dirección y del correo, con el motivo: antes salían los de otra entidad
  // sin avisar (SALUD TOTAL con el correo de CAPITAL SALUD).
  function dudaHtml(c) {
    if (!c.por_confirmar) return '';
    return '<span class="rd-modo rd-modo-duda" title="' + esc(c.motivo || '') + '">Por confirmar</span> ';
  }

  function canalHtml(c) {
    var m = MODOS[c.modo] || MODOS.SIN_DEFINIR;
    var donde = [c.direccion, c.correo].filter(function (x) { return x; }).join(' · ');
    return dudaHtml(c) + '<span class="rd-modo rd-modo-' + esc(String(c.modo || '').toLowerCase()) + '" title="' + esc(m[1]) + '">' + esc(m[0]) + '</span>' +
      (c.ficha ? '<div class="v2-tenue rd-donde">Ficha: ' + esc(c.ficha) + '</div>' : '') +
      // 18-11-2026 (OT-13): lo que Cartera ya confirmó de esa ficha (PROTEGER es
      // la antigua CAJACOPI; en PPL manda el NIT). Va donde antes salía la duda.
      (c.nota ? '<div class="v2-tenue rd-donde rd-nota">' + esc(c.nota) + '</div>' : '') +
      (donde ? '<div class="v2-tenue rd-donde">' + esc(donde) + '</div>' : '');
  }

  // 25-11-2026 (FAMISANAR, P-160). Yesid: «famisanar es radicar ya y por correo… la
  // IA que nos tiene que decir respecto a esto». La pantalla decía «Por correo» y
  // nada más. Ahora dice a quién, el asunto con el GI, el texto con las facturas y
  // los valores de las calificadas LISTO, y los adjuntos
  // (app/data/correo_de_respuesta_de_glosas.json). El motor no envía nada.
  function lasFacturas(listas) {
    var f = [];
    listas.forEach(function (g) { if (g.factura && f.indexOf(g.factura) < 0) f.push(g.factura); });
    return f.length < 2 ? f.join('') : f.slice(0, -1).join(', ') + ' y ' + f[f.length - 1];
  }

  function conLosDatos(plantilla, gi, listas) {
    var glosado = 0;
    var aceptado = 0;
    listas.forEach(function (g) {
      // 26-11-2026: las cifras de la carátula del PDF de cada glosa (`papel`), las
      // mismas que dice el PDF del paquete; las de la ficha, solo si no vinieron.
      var p = g.papel || { glosado: g.valor, aceptado: g.aceptado };
      glosado += Number(p.glosado) || 0;
      aceptado += Number(p.aceptado) || 0;
    });
    // El molde es el mismo de «Marcar radicada» en la Bandeja (V2.correoConLosDatos).
    return V2.correoConLosDatos(plantilla, gi, lasFacturas(listas) || '[sin facturas calificadas LISTO]', glosado, aceptado);
  }

  function correoHtml(cr, listas) {
    if (!cr) return '';
    return '<section class="v2-caja rd-correo"><h3 class="v2-seccion-titulo">Así se manda el correo · ' + esc(cr.etapa || '') + '</h3>' +
      '<p class="v2-tenue">El motor no lo envía: cópielo en su correo. Lleva las ' + V2.num(listas.length) +
      ' glosa(s) calificadas LISTO de arriba. Sale de ' + esc(cr.fuente || 'el registro de decisiones') + '.</p>' +
      (listas.length ? '' : '<p class="rd-correo-aviso">⚠️ No hay calificadas LISTO: el texto queda sin facturas.</p>') +
      '<dl class="rd-correo-datos">' +
      '<dt>Desde</dt><dd>' + esc(cr.desde || '') + '</dd>' +
      '<dt>Para</dt><dd><span id="rd-correo-para">' + esc((cr.para || []).join('; ')) + '</span> ' +
      '<button type="button" class="v2-btn-fila" data-copiar="rd-correo-para">Copiar</button></dd>' +
      '<dt><label for="rd-correo-gi">GI</label></dt><dd><input id="rd-correo-gi" class="v2-input" placeholder="GI-__-____-2026" autocomplete="off"> ' +
      '<span class="v2-tenue">Va en el asunto y en el texto. Lo pone usted: el motor no lo inventa.</span></dd>' +
      '<dt>Asunto</dt><dd><span id="rd-correo-asunto"></span> <button type="button" class="v2-btn-fila" data-copiar="rd-correo-asunto">Copiar</button></dd>' +
      '<dt>Texto</dt><dd><pre id="rd-correo-texto" class="rd-correo-texto"></pre> <button type="button" class="v2-btn-fila" data-copiar="rd-correo-texto">Copiar</button></dd>' +
      '<dt>Adjuntos</dt><dd>' + esc(cr.adjuntos || '') + '</dd>' +
      '</dl></section>';
  }

  function prenderElCorreo(div, cr, listas) {
    if (!cr) return;
    var gi = div.querySelector('#rd-correo-gi');
    var pintar = function () {
      var v = (gi.value || '').trim().toUpperCase();
      div.querySelector('#rd-correo-asunto').textContent = conLosDatos(cr.asunto, v, listas);
      div.querySelector('#rd-correo-texto').textContent = conLosDatos(cr.texto, v, listas);
    };
    gi.oninput = pintar;
    pintar();
    div.querySelectorAll('[data-copiar]').forEach(function (b) {
      b.onclick = function () {
        var texto = div.querySelector('#' + b.getAttribute('data-copiar')).textContent;
        try {
          navigator.clipboard.writeText(texto).then(
            function () { V2.aviso('Copiado.', 'ok'); },
            function () { V2.aviso('El navegador no dejó copiar: seleccione el texto.', 'error'); }
          );
        } catch (e) {
          V2.aviso('El navegador no dejó copiar: seleccione el texto.', 'error');
        }
      };
    });
  }

  function libroHtml(l) {
    var claves = Object.keys(l || {});
    if (!claves.length) return '<span class="v2-tenue">—</span>';
    return claves.map(function (k) { return esc(k.toLowerCase().replace(/_/g, ' ')) + ': ' + V2.num(l[k]); }).join('<br>');
  }

  function mostrar(cont) {
    cont.innerHTML =
      V2.cabeza(
        // 09-11-2026 (PN-26): antes «Radicación ante entidades». Son respuestas a
        // glosas, no facturas nuevas: eso es «Radicar facturas nuevas».
        'Radicar respuestas por entidad',
        // 10-11-2026 (Yesid: «nombres distintos»): «Calificadas LISTO» aquí y
        // «Respondidas sin radicar» en «Robots en portales». No son lo mismo.
        'Por entidad: las respuestas calificadas LISTO, la que vence primero y por dónde se radica. ' +
          'Esta pantalla no envía nada: arma el paquete y manda al libro de radicación lo que tiene robot.',
        '<a class="btn-secondary" href="#/plazos">Radicación y plazos</a>'
      ) +
      '<div id="rd-entidades">' + V2.cargando('Contando lo abierto por entidad…') + '</div>' +
      '<div id="rd-lote"></div>';
    cargar(cont);
  }

  function cargar(cont) {
    var div = cont.querySelector('#rd-entidades');
    api('/radicacion/entidades')
      .then(function (d) {
        var filas = d.entidades || [];
        if (!filas.length) {
          div.innerHTML = V2.vacio('No hay glosas abiertas', 'Cuando lleguen glosas, aquí sale cada entidad con lo suyo.');
          return;
        }
        div.innerHTML =
          '<table class="v2-tabla v2-tabla-densa"><thead><tr><th>Entidad</th><th class="num">Calificadas LISTO</th><th class="num">Valor calificado LISTO</th>' +
          '<th class="num">Abiertas</th><th>Vence primero</th><th>Por dónde</th><th>En el libro</th><th></th></tr></thead><tbody>' +
          filas.map(function (e, i) {
            return '<tr><td>' + esc(e.entidad) + '</td><td class="num"><b>' + V2.num(e.listas) + '</b></td><td class="num">' + V2.cop(e.valor_listas) +
              '</td><td class="num">' + V2.num(e.abiertas) + '</td><td>' + fecha(e.vence_primero) + '</td><td>' + canalHtml(e.canal || {}) +
              '</td><td>' + libroHtml(e.en_el_libro) + '</td><td><button type="button" class="v2-btn-fila" data-entidad="' + i + '">Abrir</button></td></tr>';
          }).join('') +
          '</tbody></table>' +
          '<p class="v2-tenue fx-nota">El canal sale de la ficha de entidades de la Suite Cartera (RADICAR_FACTURAS_ENTIDADES.xlsx) y de la matriz de portales del libro. ' +
          'La ficha se busca por el NIT del pagador que trae DGH; «Por confirmar» quiere decir que el motor no pudo distinguirla y dice por qué. ' +
          '«Calificadas LISTO» es el veredicto guardado de la bandeja. No es lo mismo que «Respondidas sin radicar» de «Robots en portales»: ' +
          'el libro de radicación solo recibe las que ya están RESPONDIDAS.</p>';
        div.querySelectorAll('[data-entidad]').forEach(function (b) {
          b.onclick = function () { abrir(cont, filas[+b.getAttribute('data-entidad')]); };
        });
      })
      .catch(function (e) {
        V2.error(div, e, function () { cargar(cont); });
      });
  }

  function abrir(cont, ent) {
    var div = cont.querySelector('#rd-lote');
    div.innerHTML = V2.cargando('Leyendo las glosas de ' + esc(ent.entidad) + '…');
    div.scrollIntoView({ behavior: 'smooth', block: 'start' });
    api('/radicacion/entidades/lote?entidad=' + encodeURIComponent(ent.entidad))
      .then(function (d) {
        var gl = d.glosas || [];
        // Todas las calificadas LISTO que no están en el libro, aunque la tabla
        // muestre solo las primeras 500 (10-11-2026).
        var listas = Array.isArray(d.listas)
          ? d.listas
          : gl.filter(function (g) { return g.veredicto === 'LISTO' && !g.en_el_libro; });
        var c = d.canal || {};
        // 20-11-2026 (PN-65): el gestor también manda al libro lo suyo; el motor
        // rechaza, con su motivo, la factura que no le asignaron.
        var alLibro = (c.modo === 'ROBOT' || c.modo === 'PERSONA') && V2.puedeEditar();
        div.innerHTML =
          '<section class="v2-caja"><h2 class="v2-seccion-titulo">' + esc(ent.entidad) + '</h2>' +
          '<div>' + canalHtml(c) + '</div>' +
          '<ul class="rd-chequeo">' +
          '<li>' + (listas.length ? '✅' : '⬜') + ' ' + V2.num(listas.length) + ' glosa(s) calificadas LISTO que no están en el libro</li>' +
          (c.por_confirmar
            ? '<li>⚠️ Canal por confirmar. ' + esc(c.motivo || 'La ficha de entidades no distingue a esta entidad.') + '</li>'
            : '<li>' + (c.modo !== 'SIN_DEFINIR' ? '✅' : '⚠️') + ' Canal: ' + esc((MODOS[c.modo] || MODOS.SIN_DEFINIR)[1]) + '</li>') +
          '<li>⬜ El archivo de OBJECIONES para DGH se arma con su bot de cada entidad (R4).</li></ul>' +
          '<div class="rd-acciones">' +
          '<button type="button" class="btn-primary" id="rd-zip"' + (listas.length ? '' : ' disabled') + '>' + V2.icono('descargar') + 'Bajar el paquete de las calificadas LISTO (' + V2.num(listas.length) + ' PDF)</button> ' +
          (alLibro ? '<button type="button" class="btn-secondary" id="rd-libro"' + (listas.length ? '' : ' disabled') + '>Mandar las calificadas LISTO al libro</button>' : '') +
          '</div>' +
          '<table class="v2-tabla v2-tabla-densa"><thead><tr><th>Factura</th><th>Causal</th><th class="num">Valor</th><th>Vence</th><th>Escrito</th><th>Libro</th></tr></thead><tbody>' +
          gl.map(function (g) {
            return '<tr><td><a href="#/bandeja?glosa=' + g.id + '">' + esc(g.factura || '—') + '</a></td><td>' + esc(g.codigo || '—') + '</td><td class="num">' + V2.cop(g.valor) +
              '</td><td>' + fecha(g.vence) + '</td><td>' + (g.veredicto === 'LISTO' ? 'LISTO' : g.veredicto === 'NO_LISTO' ? 'NO LISTO' : 'Sin calificar') +
              '</td><td>' + esc(g.en_el_libro ? g.en_el_libro.toLowerCase().replace(/_/g, ' ') : '—') + '</td></tr>';
          }).join('') +
          '</tbody></table>' + (gl.length >= d.tope ? '<p class="v2-tenue fx-nota">Se muestran las primeras ' + V2.num(d.tope) + '.</p>' : '') +
          '</section>' +
          (c.modo === 'CORREO' ? correoHtml(c.correo_de_respuesta, listas) : '');
        V2.pintarIconos(div);
        if (c.modo === 'CORREO') prenderElCorreo(div, c.correo_de_respuesta, listas);
        var bz = div.querySelector('#rd-zip');
        if (bz) bz.onclick = function () { bajarPaquete(bz, ent.entidad, listas); };
        var bl = div.querySelector('#rd-libro');
        if (bl) bl.onclick = function () { alLibroDeRadicacion(bl, cont, ent, listas); };
      })
      .catch(function (e) {
        V2.error(div, e, function () { abrir(cont, ent); });
      });
  }

  // De a 50 por pedido (lo que acepta el servidor); cada parte es un ZIP.
  function bajarPaquete(boton, entidad, listas) {
    var partes = [];
    for (var i = 0; i < listas.length; i += TOPE_ZIP) partes.push(listas.slice(i, i + TOPE_ZIP));
    boton.disabled = true;
    var hecho = Promise.resolve();
    partes.forEach(function (parte, n) {
      hecho = hecho.then(function () {
        var ids = parte.map(function (g) { return g.id; }).join(',');
        return api('/glosas/lote/pdf-zip?ids=' + ids, { blob: true }).then(function (r) {
          var nombre = 'RADICAR_' + entidad.replace(/[^A-Za-z0-9]+/g, '_').slice(0, 40) + (partes.length > 1 ? '_parte' + (n + 1) : '') + '.zip';
          V2.bajar(r.blob, nombre);
        });
      });
    });
    hecho
      .catch(function (e) { V2.aviso(e.message, 'error'); })
      .then(function () { boton.disabled = false; });
  }

  function alLibroDeRadicacion(boton, cont, ent, listas) {
    if (!window.confirm('¿Mandar ' + listas.length + ' glosa(s) calificadas LISTO de ' + ent.entidad + ' al libro de radicación?\n\n' +
      'No se envía nada ahora: el robot del PC las toma con su piloto, y las de portal con captcha quedan para una persona.')) return;
    boton.disabled = true;
    api('/radicacion/encolar', { method: 'POST', body: { glosa_ids: listas.map(function (g) { return g.id; }) } })
      .then(function (r) {
        var rech = (r.rechazadas || []).length;
        V2.aviso('Al libro: ' + V2.num(r.encoladas || 0) + ' para el robot · ' + V2.num(r.humano_requerido || 0) + ' para una persona' +
          (r.ya_estaban ? ' · ' + V2.num(r.ya_estaban) + ' ya estaban' : '') +
          (rech ? ' · ' + V2.num(rech) + ' no pasaron los escudos: ' + esc((r.rechazadas[0] || {}).motivo || '') : ''), rech ? 'aviso' : 'exito');
        abrir(cont, ent);
      })
      .catch(function (e) { V2.aviso(e.message, 'error'); })
      .then(function () { boton.disabled = false; });
  }

  V2.pantalla('radicar-entidades', { titulo: 'Radicar respuestas por entidad', mostrar: mostrar });
})();
