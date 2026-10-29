/* ═══════════════════════════════════════════════════════════════════
   /v2 — BANDEJA DE GLOSAS (29-10-2026, etapa 3 del plan)

   Yesid, 29-10-2026: «no es solo rediseño visual […] esto es un esquema
   totalmente diferente mas completo ya que trae hasta el nombre del usuario
   el tipo de procedimiento y hasta el pdf de soporte para volver a subirlo a
   la entidad». Y: «saca el concepto arma y de una vez deja el soporte listo
   para ver y descargar».

   · A la izquierda, la lista: factura y radicado, entidad y NIT, paciente,
     servicio y código, valor, días y si el escrito está listo.
   · A la derecha, la ficha: el veredicto del motor con sus motivos, el caso,
     los valores (lo facturado solo si se leyó), lo que glosa la entidad entre
     comillas, el escrito con sus normas, los PDF de la factura en Y: para
     verlos y bajarlos con su nombre de la Res. 2284 (abiertos en la página
     que cita el escrito) y lo que ya se le envió a la entidad.
   · Nada aquí llama a la IA: se muestra lo que el motor ya escribió.
   Rutas: /bandeja-glosas (app/api/routers/bandeja_glosas.py) y, para los
   PDF de Y:, /soportes-auto/archivo (con sus candados desde el 03-09).
   ═══════════════════════════════════════════════════════════════════ */
(function () {
  'use strict';
  var esc = V2.esc;
  var api = V2.api;

  var VEREDICTO = {
    LISTO: ['Listo para radicar', 'verde'],
    NO_LISTO: ['No listo', 'rojo'],
    SIN_CALIFICAR: ['Sin calificar', 'gris'],
    ESCRITO_CAMBIO: ['El escrito cambió', 'ambar'],
  };
  // Coordinación abre con todas; el gestor, con las suyas (P-149).
  var filtros = { alcance: null, vista: 'abiertas', entidad: '', veredicto: '', q: '', pagina: 1 };
  var urlVisor = null;

  function etiquetaDias(d) {
    if (d === null || d === undefined) return V2.etiqueta('Sin plazo', 'gris');
    if (d < 0) return V2.etiqueta('Vencida hace ' + -d + ' d', 'rojo');
    if (d <= 2) return V2.etiqueta(d + ' d', 'rojo');
    if (d <= 5) return V2.etiqueta(d + ' d', 'ambar');
    return V2.etiqueta(d + ' d', 'azul');
  }
  function etiquetaVeredicto(v) {
    var x = VEREDICTO[v] || VEREDICTO.SIN_CALIFICAR;
    return V2.etiqueta(x[0], x[1]);
  }
  function fijarDireccion(glosaId) {
    var p = new URLSearchParams();
    if (filtros.q) p.set('q', filtros.q);
    if (glosaId) p.set('glosa', glosaId);
    var nueva = '#/bandeja' + (p.toString() ? '?' + p.toString() : '');
    if (location.hash !== nueva) history.replaceState(null, '', nueva);
  }

  // ── La pantalla ─────────────────────────────────────────────────────
  function mostrar(cont, params) {
    filtros.q = params.get('q') || '';
    // Desde Inicio: «Listas para radicar», «Ver los no listos» y la entidad
    // escogida en la barra de arriba.
    if (params.has('veredicto')) filtros.veredicto = params.get('veredicto');
    if (params.has('entidad') || V2.entidad()) filtros.entidad = params.get('entidad') || V2.entidad();
    filtros.pagina = 1;
    if (!filtros.alcance) filtros.alcance = V2.esCoordinacion() ? 'todas' : 'mias';
    var glosaInicial = params.get('glosa');
    cont.innerHTML =
      V2.cabeza(
        'Bandeja de glosas',
        'Escoja una glosa: a la derecha sale todo lo del caso, el escrito del motor y los PDF de la factura para verlos ' +
          'y bajarlos con su nombre, listos para subir al portal de la entidad.',
        '<a class="btn-secondary" href="/#analizar">Analizar una glosa nueva ↗</a>'
      ) +
      '<div class="v2-filtros">' +
      '<span class="v2-cal-vistas" id="bj-alcance" role="group" aria-label="De quién"></span>' +
      '<select class="v2-control" id="bj-vista" aria-label="Qué glosas"><option value="abiertas">Abiertas (lo del día)</option>' +
      '<option value="cerradas">Cerradas</option><option value="todas">Todas</option></select>' +
      '<select class="v2-control" id="bj-veredicto" aria-label="Veredicto"><option value="">Listas y no listas</option>' +
      '<option value="LISTO">Listas para radicar</option><option value="NO_LISTO">No listas</option><option value="SIN">Sin calificar</option></select>' +
      '<input class="v2-control" id="bj-entidad" placeholder="Entidad" aria-label="Filtrar por entidad"/>' +
      '<input class="v2-control" id="bj-q" type="search" placeholder="Factura, radicado o paciente" aria-label="Buscar" value="' + esc(filtros.q) + '"/>' +
      '</div>' +
      '<div class="v2-bandeja"><section aria-label="Lista de glosas"><div id="bj-lista">' + V2.cargando('Trayendo las glosas…') + '</div></section>' +
      '<section class="v2-ficha" id="bj-ficha" aria-label="Ficha de la glosa" aria-live="polite">' +
      V2.vacio('Escoja una glosa', 'Haga clic en una glosa de la lista para ver su ficha completa.') +
      '</section></div>';

    cont.querySelector('#bj-vista').value = filtros.vista;
    cont.querySelector('#bj-veredicto').value = filtros.veredicto;
    cont.querySelector('#bj-entidad').value = filtros.entidad;
    var demora;
    function cambio() {
      clearTimeout(demora);
      demora = setTimeout(function () {
        filtros.vista = cont.querySelector('#bj-vista').value;
        filtros.veredicto = cont.querySelector('#bj-veredicto').value;
        filtros.entidad = cont.querySelector('#bj-entidad').value.trim();
        filtros.q = cont.querySelector('#bj-q').value.trim();
        filtros.pagina = 1;
        fijarDireccion(null);
        cargarLista(cont);
      }, 300);
    }
    ['bj-vista', 'bj-veredicto'].forEach(function (id) {
      cont.querySelector('#' + id).addEventListener('change', cambio);
    });
    ['bj-entidad', 'bj-q'].forEach(function (id) {
      cont.querySelector('#' + id).addEventListener('input', cambio);
    });
    cargarLista(cont, glosaInicial);
    if (glosaInicial) abrirFicha(cont, glosaInicial);
  }

  function cargarLista(cont, elegida) {
    var caja = cont.querySelector('#bj-lista');
    caja.innerHTML = V2.cargando('Trayendo las glosas…');
    var q =
      '/bandeja-glosas?alcance=' + filtros.alcance + '&vista=' + filtros.vista + '&pagina=' + filtros.pagina +
      '&por_pagina=30' +
      (filtros.veredicto ? '&veredicto=' + filtros.veredicto : '') +
      (filtros.entidad ? '&entidad=' + encodeURIComponent(filtros.entidad) : '') +
      (filtros.q ? '&q=' + encodeURIComponent(filtros.q) : '');
    api(q)
      .then(function (d) {
        pintarAlcance(cont, d);
        pintarLista(cont, caja, d, elegida);
      })
      .catch(function (e) {
        V2.error(caja, e, function () {
          cargarLista(cont, elegida);
        });
      });
  }

  function pintarAlcance(cont, d) {
    var caja = cont.querySelector('#bj-alcance');
    if (!d.puede_ver_todas || V2.sesion.rol === 'VIEWER') {
      caja.innerHTML = '';
      caja.classList.add('oculto');
      return;
    }
    caja.classList.remove('oculto');
    caja.innerHTML =
      '<button type="button" data-alcance="mias" aria-pressed="' + (d.alcance === 'mias') + '">Las mías</button>' +
      '<button type="button" data-alcance="todas" aria-pressed="' + (d.alcance === 'todas') + '">Todas</button>';
    caja.querySelectorAll('button').forEach(function (b) {
      b.onclick = function () {
        filtros.alcance = b.getAttribute('data-alcance');
        filtros.pagina = 1;
        cargarLista(cont);
      };
    });
  }

  function pintarLista(cont, caja, d, elegida) {
    if (!d.items.length) {
      caja.innerHTML = V2.vacio(
        filtros.q || filtros.entidad || filtros.veredicto ? 'Nada con esos filtros' : 'No tiene glosas ' + (filtros.vista === 'abiertas' ? 'abiertas' : 'aquí'),
        filtros.q ? 'Revise el número de la factura o quite los filtros.' : 'Cuando lleguen glosas a su nombre, salen aquí.'
      );
      return;
    }
    var paginas = Math.max(1, Math.ceil(d.total / d.por_pagina));
    caja.innerHTML =
      '<div class="tbl-wrap"><table class="v2-tabla"><thead><tr><th>Factura</th><th>Entidad</th><th>Paciente</th><th>Servicio</th>' +
      '<th class="v2-num">Glosado</th><th>Plazo</th><th>Escrito</th></tr></thead><tbody>' +
      d.items
        .map(function (g) {
          return (
            '<tr class="v2-fila-clic' + (String(g.id) === String(elegida) ? ' v2-elegida' : '') + '" data-glosa="' + g.id + '" tabindex="0">' +
            '<td><div class="v2-mono"><b>' + esc(g.factura || '—') + '</b></div>' +
            '<div class="v2-tenue">' + esc(g.radicado ? 'Rad. ' + g.radicado : g.consecutivo_dgh ? 'DGH ' + g.consecutivo_dgh : 'Glosa #' + g.id) + '</div></td>' +
            '<td>' + esc(g.entidad) + (g.nit ? '<div class="v2-tenue">NIT ' + esc(g.nit) + '</div>' : '') + '</td>' +
            '<td><div class="v2-recorte" title="' + esc(g.paciente || '') + '">' + esc(g.paciente || '—') + '</div></td>' +
            '<td>' + (g.codigo ? V2.etiqueta(g.codigo, 'azul') + ' ' : '') + (g.conceptos > 1 ? '<span class="v2-tenue">+' + (g.conceptos - 1) + '</span>' : '') +
            '<div class="v2-recorte" title="' + esc([g.cups, g.servicio].filter(Boolean).join(' · ')) + '">' + esc([g.cups, g.servicio].filter(Boolean).join(' · ') || '—') + '</div></td>' +
            '<td class="v2-num">' + V2.cop(g.valor_objetado) + '</td>' +
            '<td>' + etiquetaDias(g.dias) + '</td>' +
            '<td>' + etiquetaVeredicto(g.veredicto) + '</td></tr>'
          );
        })
        .join('') +
      '</tbody></table>' +
      '<div class="v2-paginas"><span>' + V2.num(d.total) + ' glosas · página ' + d.pagina + ' de ' + paginas + '</span><span>' +
      '<button type="button" class="btn-secondary btn-sm" id="bj-ant"' + (d.pagina <= 1 ? ' disabled' : '') + '>‹ Anterior</button> ' +
      '<button type="button" class="btn-secondary btn-sm" id="bj-sig"' + (d.pagina >= paginas ? ' disabled' : '') + '>Siguiente ›</button>' +
      '</span></div></div>';
    caja.querySelectorAll('tr[data-glosa]').forEach(function (tr) {
      function abrir() {
        caja.querySelectorAll('tr.v2-elegida').forEach(function (x) {
          x.classList.remove('v2-elegida');
        });
        tr.classList.add('v2-elegida');
        abrirFicha(cont, tr.getAttribute('data-glosa'));
      }
      tr.onclick = abrir;
      tr.onkeydown = function (e) {
        if (e.key === 'Enter') abrir();
      };
    });
    caja.querySelector('#bj-ant').onclick = function () {
      filtros.pagina -= 1;
      cargarLista(cont);
    };
    caja.querySelector('#bj-sig').onclick = function () {
      filtros.pagina += 1;
      cargarLista(cont);
    };
  }

  // ── La ficha ────────────────────────────────────────────────────────
  function dato(nombre, valor, nota) {
    return (
      '<div><dt>' + esc(nombre) + '</dt><dd>' + (valor === null || valor === undefined || valor === '' ? '—' : valor) +
      (nota ? '<div class="v2-tenue">' + nota + '</div>' : '') + '</dd></div>'
    );
  }

  function abrirFicha(cont, glosaId) {
    var caja = cont.querySelector('#bj-ficha');
    fijarDireccion(glosaId);
    cerrarVisor();
    caja.innerHTML = '<div class="v2-panel">' + V2.cargando('Abriendo la ficha…') + '</div>';
    api('/bandeja-glosas/' + glosaId)
      .then(function (f) {
        pintarFicha(caja, f);
      })
      .catch(function (e) {
        V2.error(caja, e, function () {
          abrirFicha(cont, glosaId);
        });
      });
  }

  function pintarFicha(caja, f) {
    var c = f.caso, v = f.valores, ver = f.veredicto;
    var verd = VEREDICTO[ver.estado] || VEREDICTO.SIN_CALIFICAR;
    var motivosHtml = '';
    if (ver.estado === 'NO_LISTO' && ver.motivos.length) {
      motivosHtml = '<ul class="v2-motivos">' + ver.motivos.map(function (m) { return '<li>' + esc(m) + '</li>'; }).join('') + '</ul>';
    } else if (ver.estado === 'LISTO' && ver.faltan.length) {
      motivosHtml = '<p class="v2-tenue" style="margin:8px 0 0">Antes de radicar, complete:</p><ul class="v2-motivos">' +
        ver.faltan.map(function (m) { return '<li>' + esc(m) + '</li>'; }).join('') + '</ul>';
    } else if (ver.estado === 'ESCRITO_CAMBIO') {
      motivosHtml = '<p class="v2-tenue" style="margin:8px 0 0">El escrito de hoy no es el que el motor calificó (' +
        esc(VEREDICTO[ver.veredicto_anterior] ? VEREDICTO[ver.veredicto_anterior][0].toLowerCase() : '') +
        '). Vuelva a analizarlo para saber si está listo.</p>';
    } else if (ver.estado === 'SIN_CALIFICAR') {
      motivosHtml = '<p class="v2-tenue" style="margin:8px 0 0">Esta glosa se analizó antes de que el motor guardara su veredicto, o no se ha analizado. Analícela para saberlo.</p>';
    }
    var conceptos = f.conceptos
      .map(function (k) {
        return (
          '<li style="display:block"><div>' + (k.codigo ? V2.etiqueta(k.codigo, 'azul') + ' ' : '') + '<b>' + esc(k.nombre || '') + '</b>' +
          ' <span class="v2-tenue">' + V2.cop(k.valor_objetado) + '</span></div>' +
          '<div>' + esc([k.cups, k.servicio].filter(Boolean).join(' · ') || 'Sin servicio identificado') + '</div>' +
          (k.motivo_entidad ? '<blockquote class="v2-cita">«' + esc(k.motivo_entidad) + '»</blockquote>' : '<div class="v2-tenue">La entidad no escribió un motivo para este concepto.</div>') +
          '</li>'
        );
      })
      .join('');
    caja.innerHTML =
      '<div class="v2-panel"><div class="v2-panel-cabeza"><div><h2>Factura ' + esc(c.factura || '—') + '</h2>' +
      '<div class="v2-tenue">Glosa #' + f.id + (c.etapa ? ' · ' + esc(c.etapa) : '') + (c.estado ? ' · ' + esc(c.estado) : '') + '</div></div>' +
      '<div class="v2-acciones">' +
      '<button type="button" class="btn-secondary btn-sm" id="fx-copiar">Copiar el escrito</button>' +
      '<button type="button" class="btn-secondary btn-sm" id="fx-pdf">Bajar el escrito en PDF</button>' +
      '<a class="btn-secondary btn-sm" href="/#mis-glosas">Mis glosas ↗</a></div></div>' +
      '<div class="v2-panel-cuerpo">' +
      '<div class="v2-sec"><h3 class="v2-sec-titulo">El escrito, según el motor</h3><div class="v2-veredicto">' + V2.etiqueta(verd[0], verd[1]) +
      (ver.confianza !== null && ver.confianza !== undefined ? ' <span class="v2-tenue">Confianza ' + Math.round(ver.confianza) + ' %' + (ver.confianza_nivel ? ' (' + esc(ver.confianza_nivel) + ')' : '') + '</span>' : '') +
      (ver.calificado_en ? ' <span class="v2-tenue">· calificado el ' + V2.fechaHora(ver.calificado_en) + '</span>' : '') + '</div>' + motivosHtml + '</div>' +

      '<div class="v2-sec"><h3 class="v2-sec-titulo">El caso</h3><dl class="v2-datos">' +
      dato('Paciente', esc(c.paciente || ''), c.paciente_completo ? '<button type="button" class="btn-secondary btn-sm" id="fx-documento" style="margin-top:4px">Ver el documento (RIPS)</button><span id="fx-doc"></span>' : 'Solo lo ve su gestor y coordinación.') +
      dato('Entidad', esc(c.entidad), c.nit ? 'NIT ' + esc(c.nit) : '') +
      dato('Radicado', esc(c.radicado || '')) +
      dato('Consecutivo DGH', esc(c.consecutivo_dgh || '')) +
      dato('Fecha de la glosa', c.fecha_glosa ? V2.fechaDia(c.fecha_glosa) : '', c.fuente_fecha_glosa ? esc(c.fuente_fecha_glosa) : '') +
      dato('Radicación de la factura', c.fecha_radicacion_factura ? V2.fechaDia(c.fecha_radicacion_factura) : '') +
      dato('Plazo', etiquetaDias(c.dias), 'Días hábiles contados hoy') +
      dato('Responsable', esc(c.responsable || 'Sin asignar')) +
      dato('Código de respuesta', esc(c.codigo_respuesta || '')) +
      '</dl></div>' +

      '<div class="v2-sec"><h3 class="v2-sec-titulo">Los valores</h3><dl class="v2-datos">' +
      dato('Facturado', v.facturado !== null && v.facturado !== undefined ? V2.cop(v.facturado) : 'Sin dato', v.fuente_facturado ? esc(v.fuente_facturado) : 'La hoja de recepción no lo trajo; no se supone.') +
      dato('Glosado', V2.cop(v.objetado)) +
      dato('Aceptado', V2.cop(v.aceptado)) +
      dato('En disputa', '<b>' + V2.cop(v.en_disputa) + '</b>') +
      (v.recuperado ? dato('Recuperado', V2.cop(v.recuperado)) : '') +
      '</dl></div>' +

      '<div class="v2-sec"><h3 class="v2-sec-titulo">Lo que glosa la entidad</h3><ul class="v2-lista-simple">' + conceptos + '</ul></div>' +

      '<div class="v2-sec"><h3 class="v2-sec-titulo">El escrito</h3>' +
      (f.escrito.normas.length ? '<div class="v2-leyenda" style="margin:0 0 8px">' + f.escrito.normas.map(function (n) { return V2.etiqueta(n, 'morado'); }).join(' ') + '</div>' : '') +
      (f.escrito.html ? '<iframe class="v2-escrito" id="fx-escrito" title="El escrito de respuesta" sandbox=""></iframe>' : V2.vacio('Todavía no hay escrito', 'Analice la glosa para que el motor lo arme.')) +
      '</div>' +

      '<div class="v2-sec"><h3 class="v2-sec-titulo">Los soportes de la factura (servidor de radicación, Y:)</h3>' +
      '<div id="fx-citas"></div><div id="fx-soportes">' + V2.cargando('Buscando los PDF de la factura…') + '</div>' +
      '<div id="fx-visor-caja"></div></div>' +

      (V2.puedeEditar()
        ? '<div class="v2-sec"><h3 class="v2-sec-titulo">Lo que ya se le envió a la entidad (Z:)</h3><div id="fx-enviadas">' +
          '<button type="button" class="btn-secondary btn-sm" id="fx-buscar-enviadas">Buscar lo ya enviado</button></div></div>'
        : '') +
      '</div></div>';

    if (f.escrito.html) {
      caja.querySelector('#fx-escrito').srcdoc =
        '<!DOCTYPE html><html lang="es" translate="no"><head><meta charset="utf-8"><meta name="google" content="notranslate">' +
        '<style>body{font-family:Arial,Helvetica,sans-serif;font-size:13px;line-height:1.5;color:#212B36;background:#fff;margin:14px}</style></head><body>' +
        f.escrito.html + '</body></html>';
    }
    caja.querySelector('#fx-copiar').onclick = function () {
      try {
        navigator.clipboard.writeText(f.escrito.texto || '').then(function () {
          V2.aviso('Escrito copiado.', 'ok');
        });
      } catch (e) {
        V2.aviso('No se pudo copiar el escrito.', 'error');
      }
    };
    caja.querySelector('#fx-pdf').onclick = function () {
      var b = this;
      b.disabled = true;
      api('/glosas/' + f.id + '/dictamen.pdf', { blob: true })
        .then(function (r) {
          V2.bajar(r.blob, r.nombre || 'ESCRITO_' + (c.factura || f.id) + '.pdf');
        })
        .catch(function (e) {
          V2.aviso(e.message, 'error');
        })
        .then(function () {
          b.disabled = false;
        });
    };
    var botonDoc = caja.querySelector('#fx-documento');
    if (botonDoc) {
      botonDoc.onclick = function () {
        botonDoc.disabled = true;
        var salida = caja.querySelector('#fx-doc');
        api('/bandeja-glosas/' + f.id + '/documento')
          .then(function (d) {
            botonDoc.remove();
            salida.innerHTML = d.documento
              ? '<b>' + esc(d.documento) + '</b> <span class="v2-tenue">(del RIPS ' + esc(d.fuente || '') + ')</span>'
              : '<span class="v2-tenue">' + esc(d.problema || 'Sin dato') + '</span>';
          })
          .catch(function (e) {
            botonDoc.disabled = false;
            salida.innerHTML = '<span class="v2-tenue">' + esc(e.message) + '</span>';
          });
      };
    }
    var botonEnv = caja.querySelector('#fx-buscar-enviadas');
    if (botonEnv) botonEnv.onclick = function () { buscarEnviadas(caja, f); };
    pintarCitas(caja, f);
    cargarSoportes(caja, f);
  }

  // Lo que el escrito cita (MP-13): el archivo y la página, o lo que falta.
  function pintarCitas(caja, f) {
    var sc = f.veredicto.soportes_citados;
    var div = caja.querySelector('#fx-citas');
    if (!sc || !sc.citas || !sc.citas.length) return;
    div.innerHTML =
      '<p class="v2-tenue" style="margin:0 0 6px">Lo que el escrito cita:</p><ul class="v2-lista-simple">' +
      sc.citas
        .map(function (k) {
          if (k.hallado) {
            return (
              '<li>' + V2.etiqueta('Citado', 'verde') + ' <b>' + esc(k.documento) + '</b> en <span class="v2-mono">' + esc(k.archivo) +
              '</span>, página ' + esc(k.pagina) +
              ' <button type="button" class="btn-secondary btn-sm" data-ver-archivo="' + esc(k.archivo) + '" data-pagina="' + esc(k.pagina) + '">Abrir en esa página</button></li>'
            );
          }
          return (
            '<li>' + V2.etiqueta('Para revisar', 'ambar') + ' <b>' + esc(k.documento) + '</b>: no se halló en los PDF radicados' +
            (k.pista && k.pista.archivo ? ' (puede estar en ' + esc(k.pista.archivo) + ', páginas ' + esc((k.pista.paginas || []).join(', ')) + ')' : '') + '</li>'
          );
        })
        .join('') +
      '</ul>';
  }

  function cargarSoportes(caja, f) {
    var div = caja.querySelector('#fx-soportes');
    api('/bandeja-glosas/' + f.id + '/soportes')
      .then(function (d) {
        if (!d.soportes.length) {
          div.innerHTML = '<p class="v2-tenue">' + esc(d.motivo || 'No hay soportes.') + '</p>';
          return;
        }
        div.innerHTML =
          '<ul class="v2-lista-simple">' +
          d.soportes
            .map(function (s) {
              return (
                '<li><span class="v2-mono" style="flex:1;min-width:180px">' + esc(s.nombre) + '</span>' +
                (s.tipo_codigo ? V2.etiqueta(s.tipo_codigo, 'gris') : '') +
                ' <span class="v2-tenue">' + V2.num(s.kb) + ' KB</span>' +
                ' <button type="button" class="btn-secondary btn-sm" data-ver-archivo="' + esc(s.nombre) + '">Ver</button>' +
                ' <button type="button" class="btn-secondary btn-sm" data-bajar-archivo="' + esc(s.nombre) + '">Bajar</button></li>'
              );
            })
            .join('') +
          '</ul>' +
          (d.construyendo ? '<p class="v2-tenue">El índice de soportes se está actualizando: puede faltar algún archivo nuevo.</p>' : '');
        activarSoportes(caja, f);
      })
      .catch(function (e) {
        V2.error(div, e, function () {
          cargarSoportes(caja, f);
        });
      });
    activarSoportes(caja, f);
  }

  function activarSoportes(caja, f) {
    caja.querySelectorAll('[data-ver-archivo]').forEach(function (b) {
      b.onclick = function () {
        verSoporte(caja, f, b.getAttribute('data-ver-archivo'), b.getAttribute('data-pagina'));
      };
    });
    caja.querySelectorAll('[data-bajar-archivo]').forEach(function (b) {
      b.onclick = function () {
        var nombre = b.getAttribute('data-bajar-archivo');
        b.disabled = true;
        api('/soportes-auto/archivo?factura=' + encodeURIComponent(f.caso.factura) + '&nombre=' + encodeURIComponent(nombre), { blob: true })
          .then(function (r) {
            // Con su nombre de la Res. 2284 (EPI_…, HEV_…): el que piden los portales.
            V2.bajar(r.blob, nombre);
          })
          .catch(function (e) {
            V2.aviso(e.message, 'error');
          })
          .then(function () {
            b.disabled = false;
          });
      };
    });
  }

  function cerrarVisor() {
    if (urlVisor) {
      URL.revokeObjectURL(urlVisor);
      urlVisor = null;
    }
  }

  function verSoporte(caja, f, nombre, pagina) {
    var visor = caja.querySelector('#fx-visor-caja');
    visor.innerHTML = V2.cargando('Abriendo ' + nombre + '…');
    api('/soportes-auto/archivo?factura=' + encodeURIComponent(f.caso.factura) + '&nombre=' + encodeURIComponent(nombre), { blob: true })
      .then(function (r) {
        cerrarVisor();
        urlVisor = URL.createObjectURL(r.blob);
        var esPdf = /\.pdf$/i.test(nombre) || (r.blob.type || '').indexOf('pdf') > -1;
        visor.innerHTML =
          '<div class="v2-ventana-pie" style="justify-content:space-between;margin:10px 0 6px"><b class="v2-mono">' + esc(nombre) +
          (pagina ? ' · página ' + esc(pagina) : '') + '</b><span><button type="button" class="btn-secondary btn-sm" id="fx-visor-bajar">Bajar</button> ' +
          '<button type="button" class="btn-secondary btn-sm" id="fx-visor-cerrar">Cerrar</button></span></div>' +
          (esPdf
            ? '<iframe class="v2-visor" title="' + esc(nombre) + '"></iframe>'
            : '<p class="v2-tenue">Este archivo no se puede ver aquí: bájelo.</p>');
        var marco = visor.querySelector('iframe');
        if (marco) marco.src = urlVisor + (pagina ? '#page=' + encodeURIComponent(pagina) : '');
        visor.querySelector('#fx-visor-bajar').onclick = function () {
          V2.bajar(r.blob, nombre);
        };
        visor.querySelector('#fx-visor-cerrar').onclick = function () {
          cerrarVisor();
          visor.innerHTML = '';
        };
        visor.scrollIntoView({ behavior: 'smooth', block: 'start' });
      })
      .catch(function (e) {
        V2.error(visor, e);
      });
  }

  function buscarEnviadas(caja, f) {
    var div = caja.querySelector('#fx-enviadas');
    div.innerHTML = V2.cargando('Buscando en las carpetas de las respuestas enviadas…');
    api('/bandeja-glosas/' + f.id + '/respuestas-enviadas')
      .then(function (d) {
        var archivos = d.archivos || [];
        if (!archivos.length) {
          div.innerHTML = '<p class="v2-tenue">' + esc(d.detalle || 'No hay nada enviado de esta factura.') + '</p>';
          return;
        }
        div.innerHTML =
          (d.consecutivos && d.consecutivos.length ? '<p class="v2-tenue">Consecutivo: ' + esc(d.consecutivos.join(', ')) + '</p>' : '') +
          '<ul class="v2-lista-simple">' +
          archivos
            .map(function (a) {
              return (
                '<li><span class="v2-mono" style="flex:1">' + esc(a.nombre) + '</span><span class="v2-tenue">' + esc(a.mes) + ' ' + esc(a.anio) +
                '</span> <button type="button" class="btn-secondary btn-sm" data-enviado="' + esc(a.id) + '" data-nombre="' + esc(a.nombre) + '">Bajar</button></li>'
              );
            })
            .join('') +
          '</ul>';
        div.querySelectorAll('[data-enviado]').forEach(function (b) {
          b.onclick = function () {
            b.disabled = true;
            api('/bandeja-glosas/' + f.id + '/respuesta-enviada?archivo=' + encodeURIComponent(b.getAttribute('data-enviado')), { blob: true })
              .then(function (r) {
                V2.bajar(r.blob, b.getAttribute('data-nombre'));
              })
              .catch(function (e) {
                V2.aviso(e.message, 'error');
              })
              .then(function () {
                b.disabled = false;
              });
          };
        });
      })
      .catch(function (e) {
        V2.error(div, e);
      });
  }

  V2.pantalla('bandeja', { titulo: 'Bandeja de glosas', mostrar: mostrar });
})();
