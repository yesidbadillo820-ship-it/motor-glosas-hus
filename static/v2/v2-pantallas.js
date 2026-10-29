/* ═══════════════════════════════════════════════════════════════════
   /v2 — LAS DEMÁS PANTALLAS (29-10-2026, etapa 4 del plan)

   Radicación y plazos, Pre-auditoría y RIPS, Validador RIPS e Informes, con
   el aspecto de las maquetas y SOLO con las rutas que el motor ya tiene: no
   hay lógica nueva aquí. Lo que estas pantallas no hacen todavía (auditar una
   factura, armar el oficio de devolución) se hace en su pantalla de siempre,
   con el enlace ↗.

   De las maquetas no se copia lo inventado (plan, sección 6): ni porcentajes
   de éxito que nadie mide, ni normas derogadas, ni botones que no hacen nada.
   ═══════════════════════════════════════════════════════════════════ */
(function () {
  'use strict';
  var esc = V2.esc;
  var api = V2.api;

  // Baja lo que trae `pedido` (una llamada a api(..., {blob: true})).
  function bajar(boton, pedido, nombre) {
    boton.disabled = true;
    return pedido
      .then(function (r) {
        V2.bajar(r.blob, r.nombre || nombre);
      })
      .catch(function (e) {
        V2.aviso(e.message, 'error');
      })
      .then(function () {
        boton.disabled = false;
      });
  }
  function seguro(promesa) {
    return promesa.catch(function (e) {
      return { _error: e };
    });
  }

  // ════════ Radicación y plazos ═══════════════════════════════════════
  var NIVELES = [
    ['VENCIDA', 'Vencidas', 'rojo'],
    ['CRITICA', 'Críticas', 'rojo'],
    ['ALTA', 'Altas', 'ambar'],
    ['PREVENTIVO', 'Preventivas', 'azul'],
  ];

  function plazos(cont) {
    cont.innerHTML =
      V2.cabeza(
        'Radicación y plazos',
        'Lo que se radicó en Y:, qué soportes se enviaron y en qué se convirtió: glosa, ratificación o devolución. ' +
          'Debajo, lo que vence y la cola del robot que radica en los portales.',
        '<a class="btn-secondary" href="/#vencimientos">Vencimientos en la página de siempre ↗</a>'
      ) +
      '<section class="v2-caja rd" id="rd" aria-labelledby="rd-t">' + V2.cargando('Leyendo el último informe de lo radicado…') + '</section>' +
      '<h2 class="v2-seccion-titulo">Lo que vence</h2>' +
      '<div class="stat-grid" id="pl-tarjetas">' + V2.cargando() + '</div>' +
      '<h2 class="v2-seccion-titulo">Glosas en riesgo</h2><div class="v2-filtros" id="pl-filtro"></div><div id="pl-tabla">' + V2.cargando() + '</div>' +
      '<h2 class="v2-seccion-titulo">Cola del robot de radicación</h2><div id="pl-cola">' + V2.cargando() + '</div>';
    radicado(cont.querySelector('#rd'));
    seguro(api('/alertas/vencimientos')).then(function (v) {
      var t = cont.querySelector('#pl-tarjetas');
      if (v._error) {
        V2.error(t, v._error);
        cont.querySelector('#pl-tabla').innerHTML = '';
        return;
      }
      var umb = v.umbrales || {};
      t.innerHTML =
        NIVELES.map(function (n) {
          return V2.tarjeta({
            etiqueta: n[1],
            valor: V2.num((v.conteos || {})[n[0]]),
            tono: (v.conteos || {})[n[0]] ? (n[2] === 'azul' ? '' : n[2]) : 'verde',
            nota: n[0] === 'VENCIDA' ? 'Con el plazo cumplido' : 'Hasta ' + esc(umb[n[0] === 'CRITICA' ? 'critica' : n[0] === 'ALTA' ? 'alta' : 'preventivo']) + ' días hábiles',
            fuente: 'GET /alertas/vencimientos · motor_vencimientos (días hábiles contados hoy)',
          });
        }).join('') +
        V2.tarjeta({ etiqueta: 'Valor en riesgo', valor: V2.cop(v.valor_en_riesgo), tono: 'gris', fuente: 'Suma del valor objetado de las glosas en riesgo' }) +
        V2.tarjeta({ etiqueta: 'Sin plazo', valor: V2.num(v.sin_plazo), tono: 'gris', nota: 'Sin fecha para contar el plazo' });
      var filtro = cont.querySelector('#pl-filtro');
      filtro.innerHTML =
        '<select class="v2-control" id="pl-nivel" aria-label="Nivel"><option value="">Todos los niveles</option>' +
        NIVELES.map(function (n) {
          return '<option value="' + n[0] + '">' + n[1] + '</option>';
        }).join('') +
        '</select><input class="v2-control" id="pl-q" placeholder="Entidad, factura o responsable" aria-label="Buscar"/>';
      function pintar() {
        var nivel = filtro.querySelector('#pl-nivel').value;
        var q = filtro.querySelector('#pl-q').value.trim().toUpperCase();
        var filas = (v.glosas || []).filter(function (g) {
          return (!nivel || g.urgencia === nivel) &&
            (!q || [g.factura, g.eps, g.responsable, g.gestor].join(' ').toUpperCase().indexOf(q) > -1);
        });
        var caja = cont.querySelector('#pl-tabla');
        if (!filas.length) {
          caja.innerHTML = V2.vacio('Nada en riesgo con esos filtros', '');
          return;
        }
        var tono = { VENCIDA: 'rojo', CRITICA: 'rojo', ALTA: 'ambar', PREVENTIVO: 'azul' };
        caja.innerHTML =
          '<div class="tbl-wrap" style="max-height:520px"><table class="v2-tabla"><thead><tr><th>Factura</th><th>Entidad</th><th>Código</th>' +
          '<th class="v2-num">Objetado</th><th>Días</th><th>Vence</th><th>Responsable</th><th>Estado</th></tr></thead><tbody>' +
          filas.slice(0, 300).map(function (g) {
            return (
              '<tr class="v2-fila-clic" data-glosa="' + esc(g.id) + '" tabindex="0"><td class="v2-mono">' + esc(g.factura) + '</td><td>' + esc(g.eps) +
              '</td><td>' + esc(g.codigo_glosa || '—') + '</td><td class="v2-num">' + V2.cop(g.valor_objetado) + '</td><td>' +
              V2.etiqueta(String(g.dias_restantes), tono[g.urgencia] || 'gris') + '</td><td>' + V2.fechaDia(g.fecha_vencimiento) + '</td><td>' +
              esc(g.responsable || g.gestor || 'Sin asignar') + '</td><td>' + esc(g.estado || '') + '</td></tr>'
            );
          }).join('') +
          '</tbody></table></div>' + (filas.length > 300 ? '<p class="v2-tenue">Se muestran 300 de ' + V2.num(filas.length) + '.</p>' : '');
        caja.querySelectorAll('tr[data-glosa]').forEach(function (tr) {
          tr.onclick = function () {
            V2.ir('#/bandeja?glosa=' + tr.getAttribute('data-glosa'));
          };
          tr.onkeydown = function (e) {
            if (e.key === 'Enter') tr.onclick();
          };
        });
      }
      filtro.querySelector('#pl-nivel').onchange = pintar;
      filtro.querySelector('#pl-q').oninput = pintar;
      pintar();
    });
    seguro(api('/radicacion/cola?limite=50')).then(function (c) {
      var caja = cont.querySelector('#pl-cola');
      if (c._error) {
        caja.innerHTML = '<p class="v2-tenue">' + esc(c._error.message) + '</p>';
        return;
      }
      var estados = Object.keys(c.por_estado || {});
      caja.innerHTML =
        '<div class="v2-leyenda" style="margin-bottom:10px">' +
        (estados.length ? estados.map(function (e) { return V2.etiqueta(e + ': ' + c.por_estado[e], e === 'FALLIDA' || e === 'HUMANO_REQUERIDO' ? 'rojo' : e === 'RADICADA' ? 'verde' : 'gris'); }).join(' ') : '<span class="v2-tenue">La cola está vacía.</span>') +
        '</div>' +
        ((c.filas || []).length
          ? '<div class="tbl-wrap"><table class="v2-tabla"><thead><tr><th>Glosa</th><th>Entidad</th><th>Portal</th><th>Estado</th><th>Intentos</th><th>Radicado</th><th>Último error</th></tr></thead><tbody>' +
            c.filas.map(function (f) {
              return '<tr><td>#' + esc(f.glosa_id) + '</td><td>' + esc(f.eps) + '</td><td>' + esc(f.portal) + '</td><td>' + esc(f.estado) + '</td><td>' + esc(f.intentos) +
                '</td><td>' + esc(f.radicado_numero || '—') + '</td><td class="v2-tenue">' + esc(f.ultimo_error || '') + '</td></tr>';
            }).join('') + '</tbody></table></div>'
          : '');
    });
  }

  // ── Lo radicado en Y: y en qué se convirtió (punto 3, 29-10-2026) ──
  // Yesid: «seria bueno es colocar esos datos y que se vea que se ha radicado
  // que soporte se han enviado y de eso que se convierte en glosas asi
  // llevamos un control muy bueno de calidad». Las cifras son las del
  // informe de lo radicado en Y: (app/services/informe_radicacion_y.py, las
  // mismas de la hoja RESUMEN de su Excel), guardadas al generarlo.
  var GRUPOS_RD = [
    ['por_entidad', 'Por entidad', 'Entidad'],
    ['por_quien', 'Por quién radicó', 'Quién radicó (carpeta)'],
    ['por_mes', 'Por mes', 'Mes de la carpeta'],
  ];
  function pct(parte, todo) {
    if (!todo) return '—';
    var v = (100 * parte) / todo;
    return (v > 0 && v < 0.1 ? '<0,1' : v.toFixed(1).replace('.', ',')) + ' %';
  }
  function radicado(caja) {
    if (!V2.puedeEditar()) {
      caja.innerHTML = '<div class="v2-caja-cuerpo">' + V2.vacio('Solo para gestores y coordinación', 'El informe de lo radicado en Y: lo ven los que trabajan las glosas.') + '</div>';
      return;
    }
    Promise.all([seguro(api('/radicacion-y/pantalla')), seguro(api('/radicacion-y/estado'))]).then(function (r) {
      pintarRadicado(caja, r[0], r[1]);
    });
  }
  function seguirElInforme(caja) {
    var vuelta = setInterval(function () {
      if (!caja.isConnected) {
        clearInterval(vuelta);
        return;
      }
      api('/radicacion-y/estado')
        .then(function (e) {
          var linea = caja.querySelector('#rd-avance');
          if (e.estado === 'GENERANDO') {
            if (linea) linea.textContent = e.avance || 'Trabajando…';
            return;
          }
          clearInterval(vuelta);
          if (e.estado === 'LISTO') V2.aviso('El informe de lo radicado quedó listo.', 'ok');
          radicado(caja);
        })
        .catch(function () {});
    }, 3000);
  }
  function pintarRadicado(caja, d, e) {
    var generando = e && e.estado === 'GENERANDO';
    var acciones =
      '<div class="v2-caja-herr">' +
      '<button type="button" class="btn-secondary btn-sm" id="rd-generar"' + (generando ? ' disabled' : '') +
      ' title="Recorre las carpetas de Y:: tarda varios minutos. Se puede seguir trabajando mientras tanto.">' + V2.icono('regenerar') +
      (d && d.hay ? 'Actualizar el informe' : 'Armar el informe') + '</button>' +
      (d && d.hay ? '<button type="button" class="btn-secondary btn-sm" id="rd-excel">' + V2.icono('descargar') + 'Bajar el Excel</button>' : '') +
      '</div>';
    var cabeza =
      '<div class="v2-caja-cabeza"><div class="v2-caja-titulo"><span data-icono="informes" class="v2-ico-azul"></span><div>' +
      '<h2 id="rd-t">Lo radicado en Y: y en qué se convirtió</h2>' +
      '<p>' + (d && d.hay
        ? 'Carpetas del ' + V2.fechaDia(d.periodo[0]) + ' al ' + V2.fechaDia(d.periodo[1]) + ' · glosas según ' + esc(d.fuente_glosas) +
          ' · informe del ' + esc(V2.fechaHora(d.generado_en))
        : 'Todavía no hay un informe guardado.') + '</p></div></div>' + acciones + '</div>' +
      (generando ? '<p class="rd-avance" role="status"><span class="v2-rueda" aria-hidden="true"></span><span id="rd-avance">' + esc(e.avance || 'Trabajando…') + '</span></p>' : '') +
      (e && e.estado === 'ERROR' ? '<p class="v2-error" style="margin:0 12px 12px">El último intento falló: ' + esc(e.error || '') + '</p>' : '') +
      (e && e.estado === 'INTERRUMPIDO' ? '<p class="v2-error" style="margin:0 12px 12px">' + esc(e.error || 'El informe se cortó.') + '</p>' : '');
    if (d && d._error) {
      caja.innerHTML = cabeza;
      V2.error(caja, d._error, function () { radicado(caja); });
    } else if (!d || !d.hay) {
      caja.innerHTML = cabeza + '<div class="v2-caja-cuerpo">' + V2.vacio('Arme el primer informe', 'Recorre las carpetas de Y: (tarda varios minutos) y cruza lo radicado con las glosas, ratificaciones y devoluciones.') + '</div>';
    } else {
      caja.innerHTML = cabeza + cuerpoRadicado(d);
      activarGrupos(caja, d);
    }
    var gen = caja.querySelector('#rd-generar');
    if (gen) gen.onclick = function () {
      gen.disabled = true;
      api('/radicacion-y/generar', { method: 'POST' })
        .then(function () {
          V2.aviso('Arrancó el informe: recorre las carpetas de Y: y tarda varios minutos. Puede seguir trabajando.', 'info');
          return seguro(api('/radicacion-y/estado'));
        })
        .then(function (est) {
          pintarRadicado(caja, d, est);
        })
        .catch(function (err) {
          gen.disabled = false;
          V2.aviso(err.message, 'error');
        });
    };
    var excel = caja.querySelector('#rd-excel');
    if (excel) excel.onclick = function () {
      bajar(excel, api('/radicacion-y/descargar', { blob: true }), 'INFORME_RADICACION_Y.xlsx');
    };
    if (generando) seguirElInforme(caja);
    V2.pintarIconos(caja);
  }
  function cuerpoRadicado(d) {
    var t = d.total;
    var pasos = [
      { k: 'Radicadas', n: t.facturas, plata: t.valor, nota: 'facturas en las carpetas de Y:', tono: 'azul' },
      { k: 'Glosadas', n: t.glosadas, plata: t.glosado, nota: pct(t.glosadas, t.facturas) + ' de las radicadas · glosado el ' + pct(t.glosado, t.valor) + ' del valor', tono: 'ambar' },
      { k: 'Ratificadas', n: t.ratificadas, plata: t.ratificado, nota: pct(t.ratificadas, t.glosadas) + ' de las glosadas', tono: 'morado' },
      { k: 'Devueltas', n: t.devueltas, plata: t.devuelto, nota: pct(t.devueltas, t.facturas) + ' de las radicadas', tono: 'rojo' },
    ];
    var q = d.calidad;
    function frase(x, como) {
      return x.facturas
        ? '<b>' + V2.num(x.facturas) + '</b> facturas ' + como + ': se glosó el <b>' + pct(x.glosadas, x.facturas) + '</b> y se devolvió el <b>' + pct(x.devueltas, x.facturas) + '</b>.'
        : 'Ninguna factura ' + como + '.';
    }
    return (
      '<ol class="rd-camino" aria-label="Lo radicado y qué pasó con ello">' +
      pasos.map(function (p) {
        return (
          '<li class="rd-paso rd-' + p.tono + '"><span class="rd-paso-k">' + p.k + '</span><b class="rd-paso-n">' + V2.num(p.n) + '</b>' +
          '<span class="v2-plata">' + V2.cop(p.plata) + '</span><small>' + p.nota + '</small></li>'
        );
      }).join('') +
      '</ol>' +
      '<div class="rd-dos">' +
      '<div class="rd-bloque"><h3>La calidad de lo radicado</h3>' +
      '<p>' + frase(q.con_problema, 'con soportes mal nombrados o sin el XML, el RIPS o el CUV en Y:') + '</p>' +
      '<p>' + frase(q.en_regla, 'con los soportes en regla') + '</p>' +
      '<p class="v2-tenue">Nombres de los soportes: Res. 2284/2023, Anexo Técnico 2. ' + V2.num(t.tarde) + ' facturas se radicaron después de 22 días hábiles (Res. 948/2026, art. 15).</p></div>' +
      '<div class="rd-bloque"><h3>Las causales que más llegan</h3>' +
      (d.codigos_glosa.length
        ? '<div class="rd-codigos">' + d.codigos_glosa.map(function (c) {
            return '<span class="rd-codigo"><span class="v2-codigo">' + esc(c.codigo) + '</span>' + V2.num(c.facturas) + '</span>';
          }).join('') + '</div>'
        : '<p class="v2-tenue">Sin códigos de glosa cargados en el motor para estas facturas.</p>') +
      (d.causales_devolucion.length
        ? '<p class="rd-sub">Devoluciones:</p><ul class="rd-lista">' + d.causales_devolucion.map(function (c) {
            return '<li><span>' + esc(c.causal) + '</span><b>' + V2.num(c.facturas) + '</b></li>';
          }).join('') + '</ul>'
        : '') +
      '</div></div>' +
      '<div class="rd-grupos"><div class="v2-cal-vistas" role="tablist" id="rd-pestanas">' +
      GRUPOS_RD.map(function (g, i) {
        return '<button type="button" role="tab" data-grupo="' + g[0] + '" aria-pressed="' + (i === 0) + '">' + g[1] + '</button>';
      }).join('') +
      '</div><div id="rd-tabla"></div></div>'
    );
  }
  function activarGrupos(caja, d) {
    function pintar(clave) {
      var g = GRUPOS_RD.filter(function (x) { return x[0] === clave; })[0];
      var filas = d[clave] || [];
      caja.querySelector('#rd-tabla').innerHTML =
        '<div class="tbl-wrap" style="max-height:440px"><table class="v2-tabla v2-tabla-densa"><thead><tr><th>' + g[2] + '</th>' +
        '<th class="v2-num">Radicadas</th><th class="v2-num">Valor radicado</th><th class="v2-num">Glosadas</th><th class="v2-num">% glosadas</th>' +
        '<th class="v2-num">Valor glosado</th><th class="v2-num">Ratificadas</th><th class="v2-num">Devueltas</th><th class="v2-num" title="Soportes mal nombrados (Anexo 2)">Mal nombrados</th></tr></thead><tbody>' +
        filas.map(function (m) {
          return (
            '<tr><td>' + esc(m.nombre) + '</td><td class="v2-num">' + V2.num(m.facturas) + '</td><td class="v2-num">' + V2.cop(m.valor) +
            '</td><td class="v2-num">' + V2.num(m.glosadas) + '</td><td class="v2-num">' + pct(m.glosadas, m.facturas) +
            '</td><td class="v2-num">' + V2.cop(m.glosado) + '</td><td class="v2-num">' + V2.num(m.ratificadas) +
            '</td><td class="v2-num">' + V2.num(m.devueltas) + '</td><td class="v2-num">' + V2.num(m.mal_nombrados) + '</td></tr>'
          );
        }).join('') +
        '</tbody></table></div>';
      caja.querySelectorAll('#rd-pestanas [data-grupo]').forEach(function (b) {
        b.setAttribute('aria-pressed', String(b.getAttribute('data-grupo') === clave));
      });
    }
    caja.querySelectorAll('#rd-pestanas [data-grupo]').forEach(function (b) {
      b.onclick = function () { pintar(b.getAttribute('data-grupo')); };
    });
    pintar('por_entidad');
  }

  // ════════ Pre-auditoría y RIPS ══════════════════════════════════════
  var SEMAFORO = [
    ['VERDE', 'En plazo', 'verde'],
    ['AMARILLO', 'Por vencer', 'ambar'],
    ['ROJO', 'Último día', 'rojo'],
    ['VENCIDO', 'Vencidos', 'rojo'],
    ['COMPLETADO', 'Completados', 'gris'],
  ];

  function preauditoria(cont) {
    cont.innerHTML =
      V2.cabeza(
        'Pre-auditoría y RIPS',
        'Los oficios recibidos con su semáforo de plazo, las facturas auditadas y devueltas, y las facturas que facturación no ha radicado.',
        '<a class="btn-primary" href="/preauditoria">Abrir la Pre-auditoría completa ↗</a>'
      ) +
      '<div class="stat-grid" id="pa-tarjetas">' + V2.cargando() + '</div>' +
      '<h2 class="v2-seccion-titulo">Semáforo de los oficios</h2><div class="stat-grid" id="pa-semaforo"></div>' +
      '<h2 class="v2-seccion-titulo">Oficios recibidos</h2><div class="v2-filtros"><select class="v2-control" id="pa-estado" aria-label="Semáforo">' +
      '<option value="">Todos</option>' + SEMAFORO.map(function (s) { return '<option value="' + s[0] + '">' + s[1] + '</option>'; }).join('') +
      '</select><input class="v2-control" id="pa-q" placeholder="Número de radicado" aria-label="Buscar oficio"/></div><div id="pa-oficios">' + V2.cargando() + '</div>' +
      '<h2 class="v2-seccion-titulo">Pre-auditoría de RIPS (últimos 90 días)</h2><div class="stat-grid" id="pa-rips">' + V2.cargando() + '</div>';

    Promise.all([
      seguro(api('/preauditoria/estadisticas')),
      seguro(api('/preauditoria/fuentes/pendientes-facturacion?page=1&per_page=1')),
    ]).then(function (r) {
      var e = r[0], p = r[1];
      var t = cont.querySelector('#pa-tarjetas');
      if (e._error) {
        V2.error(t, e._error);
        return;
      }
      t.innerHTML =
        V2.tarjeta({ etiqueta: 'Facturas en la pre-auditoría', valor: V2.num(e.total_facturas), nota: V2.cop(e.valor_total) + ' en total', fuente: 'GET /preauditoria/estadisticas' }) +
        V2.tarjeta({ etiqueta: 'Pendientes de auditar', valor: V2.num(e.pendientes), tono: e.pendientes ? 'ambar' : 'verde', fuente: 'GET /preauditoria/estadisticas' }) +
        V2.tarjeta({ etiqueta: 'Para radicar', valor: V2.num(e.radicar), tono: 'verde', fuente: 'GET /preauditoria/estadisticas' }) +
        V2.tarjeta({
          etiqueta: 'Devueltas',
          valor: V2.num(e.devueltas),
          nota: Math.round((e.tasa_devolucion || 0) * 100) + ' % de las auditadas',
          tono: 'rojo',
          fuente: 'GET /preauditoria/estadisticas · devueltas sobre auditadas',
        }) +
        (p._error
          ? ''
          : V2.tarjeta({
              etiqueta: 'Sin radicar por facturación',
              valor: V2.num(p.total),
              nota: V2.num(p.vencidas) + ' pasan de 12 días hábiles (' + V2.cop(p.valor_vencido) + ')',
              tono: p.vencidas ? 'rojo' : 'gris',
              fuente: 'GET /preauditoria/fuentes/pendientes-facturacion · alerta de 12 días hábiles',
            }));
      var s = e.semaforo_oficios || {};
      cont.querySelector('#pa-semaforo').innerHTML = SEMAFORO.map(function (x) {
        return V2.tarjeta({ etiqueta: x[1], valor: V2.num(s[x[0]]), tono: x[2], fuente: 'GET /preauditoria/estadisticas · semaforo_oficios' });
      }).join('');
    });

    function cargarOficios() {
      var caja = cont.querySelector('#pa-oficios');
      var estado = cont.querySelector('#pa-estado').value;
      var q = cont.querySelector('#pa-q').value.trim();
      caja.innerHTML = V2.cargando();
      api('/preauditoria/oficios?page=1&per_page=30' + (estado ? '&estado=' + estado : '') + (q ? '&q=' + encodeURIComponent(q) : ''))
        .then(function (d) {
          if (!(d.items || []).length) {
            caja.innerHTML = V2.vacio('No hay oficios con ese filtro', '');
            return;
          }
          var tono = { VERDE: 'verde', AMARILLO: 'ambar', ROJO: 'rojo', VENCIDO: 'rojo', COMPLETADO: 'gris' };
          caja.innerHTML =
            '<div class="tbl-wrap"><table class="v2-tabla"><thead><tr><th>Radicado</th><th>Recibido</th><th>Semáforo</th><th class="v2-num">Facturas</th>' +
            '<th class="v2-num">Pendientes</th><th class="v2-num">Radicar</th><th class="v2-num">Devueltas</th><th>Auditores</th></tr></thead><tbody>' +
            d.items.map(function (o) {
              var sem = o.semaforo || {};
              return (
                '<tr><td class="v2-mono">' + esc(o.numero_radicado) + (o.tiene_adres ? ' ' + V2.etiqueta('ADRES', 'morado') : '') + '</td><td>' + V2.fechaDia(o.fecha_recibido) + '</td><td>' +
                V2.etiqueta((sem.estado || '') + (sem.dias_habiles_restantes !== undefined && sem.dias_habiles_restantes !== null && sem.estado !== 'COMPLETADO' ? ' · ' + sem.dias_habiles_restantes + ' d' : ''), tono[sem.estado] || 'gris') +
                '</td><td class="v2-num">' + V2.num(o.total_facturas) + '</td><td class="v2-num">' + V2.num(o.pendientes) + '</td><td class="v2-num">' + V2.num(o.radicar) +
                '</td><td class="v2-num">' + V2.num(o.devueltas) + '</td><td>' + esc((o.auditores || []).join(', ')) + '</td></tr>'
              );
            }).join('') +
            '</tbody></table><div class="v2-paginas"><span>' + V2.num(d.total) + ' oficios</span><a href="/preauditoria">Ver todos en la Pre-auditoría ↗</a></div></div>';
        })
        .catch(function (e) {
          V2.error(caja, e, cargarOficios);
        });
    }
    cont.querySelector('#pa-estado').onchange = cargarOficios;
    var demora;
    cont.querySelector('#pa-q').oninput = function () {
      clearTimeout(demora);
      demora = setTimeout(cargarOficios, 300);
    };
    cargarOficios();

    seguro(api('/pre-auditoria/resumen')).then(function (r) {
      var caja = cont.querySelector('#pa-rips');
      if (r._error) {
        caja.innerHTML = '<p class="v2-tenue">' + esc(r._error.message) + '</p>';
        return;
      }
      var pe = r.por_estado || {};
      caja.innerHTML =
        V2.tarjeta({ etiqueta: 'Facturas evaluadas', valor: V2.num(r.evaluaciones), fuente: 'GET /pre-auditoria/resumen · últimos ' + esc(r.dias) + ' días' }) +
        V2.tarjeta({ etiqueta: 'Aprobadas', valor: V2.num(pe.APROBADO), tono: 'verde' }) +
        V2.tarjeta({ etiqueta: 'Con advertencia', valor: V2.num(pe.ADVERTENCIA), tono: 'ambar' }) +
        V2.tarjeta({ etiqueta: 'Bloqueadas', valor: V2.num(pe.BLOQUEO), tono: 'rojo', nota: V2.num(r.facturas_corregidas) + ' se corrigieron después' }) +
        V2.tarjeta({ etiqueta: 'Riesgo sin resolver', valor: V2.cop(r.riesgo_sin_resolver), tono: 'gris', fuente: 'GET /pre-auditoria/resumen' });
    });
  }

  // ════════ Validador RIPS ════════════════════════════════════════════
  function validador(cont) {
    cont.innerHTML =
      V2.cabeza(
        'Validador RIPS',
        'Revise un RIPS antes de radicar, con las reglas del motor, y valide las reclamaciones del ADRES (FURIPS).'
      ) +
      '<div class="v2-cal-lado">' +
      '<section class="v2-panel"><div class="v2-panel-cabeza"><h2>RIPS de una factura (Res. 2275 de 2023)</h2></div><div class="v2-panel-cuerpo">' +
      '<p class="v2-sub">Escoja el JSON del RIPS. El motor lo revisa con sus reglas y dice si se puede radicar, con advertencias o bloqueado, y por qué. ' +
      'Queda anotado en el libro de la pre-auditoría. Un RIPS no trae notas clínicas, así que no se llama a la IA.</p>' +
      '<label class="v2-campo">Archivo JSON del RIPS<input type="file" id="vr-archivo" accept=".json,application/json"/></label>' +
      '<div class="v2-ventana-pie" style="justify-content:flex-start"><button type="button" class="btn-primary" id="vr-revisar">Revisar el RIPS</button></div>' +
      '<div id="vr-resultado"></div></div></section>' +
      '<section class="v2-panel"><div class="v2-panel-cabeza"><h2>ADRES (FURIPS)</h2></div><div class="v2-panel-cuerpo">' +
      '<p class="v2-sub">Suba los archivos de la reclamación (.txt, .zip, .json, .xml o .pdf). La validación corre por detrás; al terminar se baja el Excel con el resultado.</p>' +
      '<label class="v2-campo">Archivos<input type="file" id="va-archivos" multiple accept=".txt,.zip,.json,.xml,.pdf"/></label>' +
      '<div class="v2-ventana-pie" style="justify-content:flex-start"><button type="button" class="btn-primary" id="va-validar">Validar</button></div>' +
      '<div id="va-estado"></div></div></section></div>';

    cont.querySelector('#vr-revisar').onclick = function () {
      var boton = this;
      var archivo = cont.querySelector('#vr-archivo').files[0];
      var caja = cont.querySelector('#vr-resultado');
      if (!archivo) {
        V2.aviso('Escoja primero el JSON del RIPS.', 'error');
        return;
      }
      if (archivo.size > 30 * 1024 * 1024) {
        V2.aviso('El archivo pasa de 30 MB: no parece un RIPS de una factura.', 'error');
        return;
      }
      caja.innerHTML = V2.cargando('Leyendo el RIPS…');
      archivo.text().then(function (texto) {
        var datos;
        try {
          datos = JSON.parse(texto.replace(/^﻿/, ''));
        } catch (e) {
          V2.error(caja, new V2.ErrorV2('El archivo no es un JSON válido.'));
          return;
        }
        boton.disabled = true;
        caja.innerHTML = V2.cargando('El motor está revisando el RIPS…');
        api('/pre-auditoria/evaluar', { method: 'POST', body: datos })
          .then(function (r) {
            pintarRevision(caja, r);
          })
          .catch(function (e) {
            V2.error(caja, e);
          })
          .then(function () {
            boton.disabled = false;
          });
      });
    };

    var sondeo = null;
    cont.querySelector('#va-validar').onclick = function () {
      var boton = this;
      var archivos = cont.querySelector('#va-archivos').files;
      var caja = cont.querySelector('#va-estado');
      if (!archivos.length) {
        V2.aviso('Escoja primero los archivos.', 'error');
        return;
      }
      var fd = new FormData();
      for (var i = 0; i < archivos.length; i++) fd.append('archivos', archivos[i]);
      boton.disabled = true;
      caja.innerHTML = V2.cargando('Subiendo los archivos…');
      api('/validador-adres/validar', { method: 'POST', body: fd })
        .then(function (r) {
          var id = r.trabajo_id;
          function mirar() {
            api('/validador-adres/estado/' + id)
              .then(function (e) {
                if (e.estado === 'LISTO') {
                  boton.disabled = false;
                  caja.innerHTML =
                    '<p>' + V2.etiqueta('Listo', 'verde') + ' ' + esc(e.mensaje || '') + ' · ' + V2.num(e.facturas) + ' facturas.</p>' +
                    '<button type="button" class="btn-primary" id="va-bajar">Bajar el Excel del resultado</button>';
                  caja.querySelector('#va-bajar').onclick = function () {
                    bajar(this, api('/validador-adres/excel/' + id, { blob: true }), 'VALIDACION_ADRES.xlsx');
                  };
                  return;
                }
                if (e.estado === 'ERROR') {
                  boton.disabled = false;
                  V2.error(caja, new V2.ErrorV2(e.mensaje || 'La validación falló.'));
                  return;
                }
                caja.innerHTML = V2.cargando((e.mensaje || 'Validando…') + (e.total ? ' (' + (e.progreso || 0) + ' de ' + e.total + ')' : ''));
                sondeo = setTimeout(mirar, 3000);
              })
              .catch(function (ex) {
                boton.disabled = false;
                V2.error(caja, ex);
              });
          }
          mirar();
        })
        .catch(function (e) {
          boton.disabled = false;
          V2.error(caja, e);
        });
    };
    // Mientras corre, la recarga por versión nueva espera (MP-14).
    if (window.SDS_VERSION) {
      SDS_VERSION.corriendo(function () {
        return document.querySelector('#va-estado .v2-estado-cargando') ? 'la validación del ADRES' : '';
      });
    }
    window.addEventListener('hashchange', function parar() {
      clearTimeout(sondeo);
      window.removeEventListener('hashchange', parar);
    });
  }

  function pintarRevision(caja, r) {
    var tono = { APROBADO: 'verde', ADVERTENCIA: 'ambar', BLOQUEO: 'rojo' }[r.status] || 'gris';
    var nombre = { APROBADO: 'Se puede radicar', ADVERTENCIA: 'Con advertencias', BLOQUEO: 'Bloqueado: corregir antes de radicar' }[r.status] || r.status;
    caja.innerHTML =
      '<div class="v2-veredicto" style="margin-top:12px">' + V2.etiqueta(nombre, tono) +
      ' <span class="v2-tenue">Factura ' + esc(r.factura || '—') + ' · ' + esc(r.eps || '') + ' · ' + V2.cop(r.valor_factura) + '</span></div>' +
      (r.valor_en_riesgo ? '<p>Valor en riesgo: <b>' + V2.cop(r.valor_en_riesgo) + '</b></p>' : '') +
      ((r.alertas || []).length
        ? '<div class="tbl-wrap" style="margin-top:8px"><table class="v2-tabla"><thead><tr><th>Código</th><th>Qué pasa</th><th>Severidad</th><th class="v2-num">En riesgo</th></tr></thead><tbody>' +
          r.alertas.map(function (a) {
            return '<tr><td>' + esc(a.codigo_glosa || '') + '</td><td><b>' + esc(a.titulo || '') + '</b><div class="v2-tenue">' + esc(a.detalle || '') + '</div></td><td>' +
              V2.etiqueta(a.severidad || '', a.severidad === 'BLOQUEO' || a.severidad === 'ALTA' ? 'rojo' : 'ambar') + '</td><td class="v2-num">' + V2.cop(a.valor_en_riesgo) + '</td></tr>';
          }).join('') + '</tbody></table></div>'
        : '<p class="v2-tenue">Sin alertas.</p>') +
      ((r.omisiones || []).length ? '<p class="v2-tenue">No se revisó: ' + r.omisiones.map(esc).join('; ') + '</p>' : '');
  }

  // ════════ Informes ══════════════════════════════════════════════════
  // [título, para qué sirve, cómo se pide, nombre del archivo].
  var DESCARGAS = [
    ['Excel radicable de las glosas', 'Las glosas con su respuesta, en el formato radicable.',
      function () { return api('/glosas/exportar-xlsx', { blob: true }); }, 'GLOSAS_RADICABLE.xlsx'],
    ['Formato DGH (26 columnas)', 'Las glosas respondidas y levantadas, con la estructura exacta de Dinámica Gerencial.',
      function () { return api('/exportar/dgh', { blob: true }); }, 'FORMATO_DGH.xlsx'],
    ['Consolidado de la pre-auditoría', 'Las facturas auditadas, con causas, detalle, gestor y entidad.',
      function () { return api('/preauditoria/consolidado/export.xlsx', { blob: true }); }, 'CONSOLIDADO_PREAUDITORIA.xlsx'],
    ['Informe de la pre-auditoría', 'Resumen, por auditor, por oficio, devoluciones e historial.',
      function () { return api('/preauditoria/estadisticas/informe.xlsx', { blob: true }); }, 'INFORME_PREAUDITORIA.xlsx'],
    ['Lo radicado en Y:', 'El último informe de lo que hay en el servidor de radicación (se arma en la página de siempre).',
      function () { return api('/radicacion-y/descargar', { blob: true }); }, 'RADICADO_EN_Y.xlsx'],
    ['Calendario de conciliaciones', 'Las mesas del año, una hoja por mes, con la forma del cronograma.',
      function () { return api('/agenda-conciliaciones/exportar.xlsx?anio=' + new Date().getFullYear(), { blob: true }); },
      'CALENDARIO_CONCILIACIONES.xlsx'],
  ];

  function informes(cont) {
    var hoy = new Date();
    cont.innerHTML =
      V2.cabeza('Informes', 'Las cifras del mes y los informes que el motor ya sabe armar, para bajarlos.') +
      '<div class="stat-grid" id="in-tarjetas">' + V2.cargando() + '</div>' +
      '<h2 class="v2-seccion-titulo">Bajar</h2><div class="stat-grid" id="in-descargas"></div>' +
      '<h2 class="v2-seccion-titulo">Informe ejecutivo del mes</h2><div class="v2-filtros">' +
      '<select class="v2-control" id="in-mes" aria-label="Mes">' +
      V2.MESES.map(function (m, i) {
        return '<option value="' + (i + 1) + '"' + (i === hoy.getMonth() ? ' selected' : '') + '>' + m + '</option>';
      }).join('') +
      '</select><input class="v2-control" id="in-anio" type="number" min="2024" max="2100" value="' + hoy.getFullYear() + '" aria-label="Año"/>' +
      '<button type="button" class="btn-primary" id="in-ejecutivo">Abrir el informe ejecutivo</button></div>';

    seguro(api('/glosas/stats/mes-actual')).then(function (m) {
      var t = cont.querySelector('#in-tarjetas');
      if (m._error) {
        V2.error(t, m._error);
        return;
      }
      t.innerHTML =
        V2.tarjeta({ etiqueta: 'Glosas que llegaron este mes', valor: V2.num(m.creadas), fuente: 'GET /glosas/stats/mes-actual' }) +
        V2.tarjeta({ etiqueta: 'Cerradas este mes', valor: V2.num(m.cerradas), tono: 'verde', fuente: 'GET /glosas/stats/mes-actual' }) +
        V2.tarjeta({ etiqueta: 'Levantadas', valor: V2.num(m.levantadas), tono: 'verde', nota: 'Tasa de levantamiento: ' + esc(m.tasa_levantamiento_pct) + ' %', fuente: 'GET /glosas/stats/mes-actual · levantadas sobre cerradas' }) +
        V2.tarjeta({ etiqueta: 'Glosado este mes', valor: V2.cop(m.valor_objetado_mes), tono: 'gris', fuente: 'GET /glosas/stats/mes-actual' }) +
        V2.tarjeta({ etiqueta: 'Recuperado este mes', valor: V2.cop(m.valor_recuperado_mes), tono: 'verde', fuente: 'GET /glosas/stats/mes-actual' });
    });
    var caja = cont.querySelector('#in-descargas');
    caja.innerHTML = DESCARGAS.map(function (d, i) {
      return (
        '<div class="stat-card v2-tarjeta v2-tono-gris"><div class="stat-card-label">' + esc(d[0]) + '</div>' +
        '<div class="v2-tarjeta-nota">' + esc(d[1]) + '</div>' +
        '<button type="button" class="btn-secondary btn-sm" data-descarga="' + i + '" style="margin-top:6px;align-self:flex-start">Bajar</button></div>'
      );
    }).join('');
    caja.querySelectorAll('[data-descarga]').forEach(function (b) {
      b.onclick = function () {
        var d = DESCARGAS[+b.getAttribute('data-descarga')];
        bajar(b, d[2](), d[3]);
      };
    });
    cont.querySelector('#in-ejecutivo').onclick = function () {
      var b = this;
      var mes = cont.querySelector('#in-mes').value;
      var anio = cont.querySelector('#in-anio').value;
      b.disabled = true;
      // El informe es una página para imprimir: se abre en otra pestaña.
      var ventana = window.open('', '_blank');
      api('/informes/ejecutivo-mensual?year=' + encodeURIComponent(anio) + '&month=' + encodeURIComponent(mes), { blob: true })
        .then(function (r) {
          var url = URL.createObjectURL(r.blob);
          if (ventana) ventana.location.href = url;
          else V2.bajar(r.blob, 'INFORME_EJECUTIVO_' + anio + '_' + mes + '.html');
          setTimeout(function () {
            URL.revokeObjectURL(url);
          }, 120000);
        })
        .catch(function (e) {
          if (ventana) ventana.close();
          V2.aviso(e.message, 'error');
        })
        .then(function () {
          b.disabled = false;
        });
    };
  }

  V2.pantalla('plazos', { titulo: 'Radicación y plazos', mostrar: plazos });
  V2.pantalla('preauditoria', { titulo: 'Pre-auditoría y RIPS', mostrar: preauditoria });
  V2.pantalla('validador', { titulo: 'Validador RIPS', mostrar: validador });
  V2.pantalla('informes', { titulo: 'Informes', mostrar: informes });
})();
