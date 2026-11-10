/* ═══════════════════════════════════════════════════════════════════
   /v2 — LAS DEMÁS PANTALLAS (29-10-2026, etapa 4 del plan)

   Radicación y plazos, Pre-auditoría y RIPS, Validador RIPS e Informes, con
   el aspecto de las maquetas y con las rutas del motor: no hay lógica de
   negocio aquí. Informes tiene su ruta propia desde el 29-10-2026
   (GET /informes/gestion, app/services/informe_gestion.py). Lo que estas pantallas no hacen todavía (auditar una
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

  // 04-11-2026: el plazo vivo ya baja de 0 (antes se topaba ahí y «Vencidas»
  // salía siempre en 0). Negativo = vencida hace esos días hábiles.
  function diasQueQuedan(d) {
    if (d === null || d === undefined) return '—';
    if (d < 0) return 'Vencida hace ' + -d;
    return d === 0 ? 'Vence hoy' : String(d);
  }

  // ── Qué cuenta «en riesgo» y hasta cuándo hay plazo (10-11-2026) ─────
  // Salió en la prueba en vivo de esta pantalla. «Glosas en riesgo» (6.070)
  // eran más que las «Glosas abiertas» del Inicio (5.497) y nada decía por
  // qué: aquí corre también el plazo de las respondidas sin radicar y el de
  // las ratificadas. Y la columna «Vence» mostraba el VENCE guardado del
  // libro de Cartera, vacío en casi todas, que no siempre es el del plazo
  // que cuenta la columna «Días». Ahora el motor manda `por_estado` y la
  // fecha de su misma cuenta; el VENCE de Cartera sigue saliendo como dato.
  function estadoDeLaFila(g) {
    return String(g.estado || '').trim().toUpperCase() || 'SIN ESTADO';
  }
  function queCuentaEnRiesgo(v, elegido) {
    var por = v.por_estado || {};
    var estados = Object.keys(por);
    var total = v.total_en_riesgo || 0;
    if (!total || !estados.length) return '';
    var umbral = (v.umbrales || {}).preventivo;
    var plazo = umbral === undefined || umbral === null
      ? 'están por vencer'
      : 'tienen ' + esc(umbral) + ' días hábiles o menos para contestar';
    var hayDeLasOtras = estados.some(function (e) {
      return e === 'RESPONDIDA' || e === 'RATIFICADA';
    });
    return (
      '<p class="pl-cuenta-texto"><b>' + V2.num(total) + (total === 1 ? ' glosa en riesgo' : ' glosas en riesgo') +
      '</b>: las que ya vencieron o ' + plazo + '. Por estado (oprima uno para ver solo esas en la tabla):</p>' +
      '<div class="pl-estados" role="group" aria-label="Glosas en riesgo, por estado">' +
      estados.map(function (e) {
        return (
          '<button type="button" class="pl-estado" data-estado="' + esc(e) + '" aria-pressed="' + (e === elegido) + '">' +
          esc(e.replace(/_/g, ' ')) + ' <b>' + V2.num(por[e]) + '</b></button>'
        );
      }).join('') +
      '</div>' +
      (hayDeLasOtras
        ? '<p class="v2-tenue pl-cuenta-nota">Son más que las «Glosas abiertas» del Inicio: aquí corre también el plazo de las ' +
          'respondidas que no se han radicado en la entidad y el de las ratificadas.</p>'
        : '')
    );
  }
  function celdaVence(g, plazoDias) {
    var vence = V2.fechaDia(g.fecha_vencimiento);
    var cartera = String(g.vence_cartera || '').slice(0, 10);
    if (!cartera || cartera === String(g.fecha_vencimiento || '').slice(0, 10)) return vence;
    var regla = plazoDias ? plazoDias + ' días hábiles desde la recepción' : 'los días hábiles desde la recepción';
    return (
      vence + '<small class="pl-cartera" title="El VENCE que traía el libro de Cartera. La fecha de la tabla es la del plazo que cuenta el motor: ' +
      esc(regla) + '.">Cartera: ' + V2.fechaDia(cartera) + '</small>'
    );
  }

  function plazos(cont) {
    cont.innerHTML =
      V2.cabeza(
        'Radicación y plazos',
        'Lo que se radicó en Y:, qué soportes se enviaron y en qué se convirtió: glosa, ratificación o devolución. ' +
          'Debajo, lo que vence y la cola del robot que radica en los portales.',
        '<a class="btn-secondary" href="#/vencimientos">Vencimientos</a> <a class="btn-secondary" href="#/radicar-entidades">Radicar por entidad</a>'
      ) +
      '<section class="v2-caja rd" id="rd" aria-labelledby="rd-t">' + V2.cargando('Leyendo el último informe de lo radicado…') + '</section>' +
      '<h2 class="v2-seccion-titulo">Lo que vence</h2>' +
      '<div class="stat-grid" id="pl-tarjetas">' + V2.cargando() + '</div>' +
      '<div class="pl-cuenta" id="pl-cuenta"></div>' +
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
      var estadoElegido = '';
      var cuenta = cont.querySelector('#pl-cuenta');
      function pintarCuenta() {
        cuenta.innerHTML = queCuentaEnRiesgo(v, estadoElegido);
        cuenta.querySelectorAll('[data-estado]').forEach(function (b) {
          b.onclick = function () {
            var e = b.getAttribute('data-estado');
            estadoElegido = estadoElegido === e ? '' : e;
            pintarCuenta();
            pintar();
          };
        });
      }
      function pintar() {
        var nivel = filtro.querySelector('#pl-nivel').value;
        var q = filtro.querySelector('#pl-q').value.trim().toUpperCase();
        var filas = (v.glosas || []).filter(function (g) {
          return (!nivel || g.urgencia === nivel) &&
            (!estadoElegido || estadoDeLaFila(g) === estadoElegido) &&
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
              V2.etiqueta(diasQueQuedan(g.dias_restantes), tono[g.urgencia] || 'gris') + '</td><td>' + celdaVence(g, v.plazo_dias_habiles) + '</td><td>' +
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
      pintarCuenta();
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
  // 04-11-2026: se llamaba «pct», igual que la de Informes (más abajo), y esa
  // la tapaba: «23212 % de las radicadas» en vez de «22,7 %».
  function pctDe(parte, todo) {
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
      { k: 'Glosadas', n: t.glosadas, plata: t.glosado, nota: pctDe(t.glosadas, t.facturas) + ' de las radicadas · glosado el ' + pctDe(t.glosado, t.valor) + ' del valor', tono: 'ambar' },
      { k: 'Ratificadas', n: t.ratificadas, plata: t.ratificado, nota: pctDe(t.ratificadas, t.glosadas) + ' de las glosadas', tono: 'morado' },
      { k: 'Devueltas', n: t.devueltas, plata: t.devuelto, nota: pctDe(t.devueltas, t.facturas) + ' de las radicadas', tono: 'rojo' },
    ];
    var q = d.calidad;
    function frase(x, como) {
      return x.facturas
        ? '<b>' + V2.num(x.facturas) + '</b> facturas ' + como + ': se glosó el <b>' + pctDe(x.glosadas, x.facturas) + '</b> y se devolvió el <b>' + pctDe(x.devueltas, x.facturas) + '</b>.'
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
      evidenciaDeLoRadicado(d.evidencia) +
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
        ? '<p class="rd-sub">Devoluciones (Res. 2284, Anexo Técnico No. 3):</p><ul class="rd-lista">' + d.causales_devolucion.map(function (c) {
            return '<li><span>' + esc(c.causal) + '</span><b>' + V2.num(c.facturas) + '</b></li>';
          }).join('') + '</ul>'
        : '') +
      devolucionesDeGlosa(d.devoluciones_con_causal_de_glosa) +
      '</div></div>' +
      recorridoCompleto(d.recorrido) +
      pendienteDeRadicar(d.pendientes) +
      '<div class="rd-grupos"><div class="v2-cal-vistas" role="tablist" id="rd-pestanas">' +
      GRUPOS_RD.map(function (g, i) {
        return '<button type="button" role="tab" data-grupo="' + g[0] + '" aria-pressed="' + (i === 0) + '">' + g[1] + '</button>';
      }).join('') +
      '</div><div id="rd-tabla"></div></div>'
    );
  }
  // 09-11-2026, Yesid (RF-13): «me diga si ya todo esta radicado si todo tiene
  // su soporte de que se subio a la plataforma». La evidencia son «pantallazos,
  // pdf y imagenes». Cuenta envíos que dicen «OK», no facturas: la evidencia va
  // una vez por envío (informe_radicacion_y.py, `_envios_por_evidencia`; la
  // regla, en evidencia_radicacion.py). Sin rutas ni facturas: van en el Excel.
  function evidenciaDeLoRadicado(x) {
    var cab = '<div class="rd-bloque rd-pendiente"><h3>La evidencia de que se subió</h3>';
    if (!x) {
      return cab + '<p class="v2-tenue">Este informe se armó antes de que el motor buscara la evidencia: presione «Actualizar el informe».</p></div>';
    }
    if (!x.revisada) {
      return cab + '<p class="v2-tenue">En este informe no se revisaron las carpetas: la evidencia no se buscó.</p></div>';
    }
    var n = x.envios_con_ok;
    var pasos = [
      ['Con evidencia', x.con_evidencia, 'pantallazo, certificado, acta o correo', 'azul'],
      ['Sin nada', x.sin_evidencia, pctDe(x.sin_evidencia, n) + ' de los envíos con «OK»', 'rojo'],
      ['Por aclarar', x.por_aclarar, 'traen un archivo que no dice qué es', 'ambar'],
      ['Solo con ERROR', x.solo_error, 'puede que la carga haya fallado', 'morado'],
    ];
    function tabla(filas, titulo) {
      if (!filas || !filas.length) return '';
      return '<div class="tbl-wrap" style="max-height:300px"><table class="v2-tabla v2-tabla-densa"><thead><tr><th>' + titulo + '</th>' +
        '<th class="v2-num">Sin nada</th><th class="v2-num">Por aclarar</th><th class="v2-num">Solo ERROR</th></tr></thead><tbody>' +
        filas.map(function (e) {
          return '<tr><td>' + esc(e.nombre) + '</td><td class="v2-num">' + V2.num(e.sin_evidencia) + '</td><td class="v2-num">' +
            V2.num(e.por_aclarar) + '</td><td class="v2-num">' + V2.num(e.solo_error) + '</td></tr>';
        }).join('') + '</tbody></table></div>';
    }
    return cab +
      '<p><b>' + V2.num(n) + '</b> envíos dicen «OK». De ellos, ' + pctDe(x.con_evidencia, n) + ' traen la evidencia de que se subieron.</p>' +
      '<ol class="rd-camino rd-clases" aria-label="La evidencia de que se subió">' +
      pasos.map(function (p) {
        return '<li class="rd-paso rd-' + p[3] + '"><span class="rd-paso-k">' + p[0] + '</span><b class="rd-paso-n">' + V2.num(p[1]) + '</b><small>' + p[2] + '</small></li>';
      }).join('') + '</ol>' +
      tabla(x.por_entidad, 'Entidad (envíos sin evidencia clara)') +
      tabla(x.por_quien, 'Quién radicó') +
      '<p class="v2-tenue">' + (x.con_error_adentro === 1 ? 'Un envío tiene' : V2.num(x.con_error_adentro) + ' envíos tienen') + ' algún pantallazo de ERROR adentro. ' +
      'Un soporte de la factura con otro nombre (FURIPS.pdf, HISTORIA CLINICA.pdf) no cuenta como evidencia. ' +
      'Envío por envío, con su carpeta y el archivo que decide, en las hojas ENVIOS_SIN_EVIDENCIA y ENVIOS_CON_ERROR del Excel.</p></div>';
  }
  // 04-11-2026, Yesid (RF-01): «unifica el recorrido completo de la factura
  // (expedida, en Y:, radicada, glosada/devuelta/ratificada)». Las facturas
  // expedidas de net22 y en qué paso va cada una (informe_radicacion_y.py,
  // `_recorrido`).
  function recorridoCompleto(r) {
    var cab = '<div class="rd-bloque rd-pendiente"><h3>El recorrido de las facturas expedidas (net22)</h3>';
    if (!r) {
      return cab + '<p class="v2-tenue">Este informe se armó antes de que el motor leyera net22: presione «Actualizar el informe».</p></div>';
    }
    if (!r.leida) {
      return cab + '<p class="v2-tenue">No se leyó net22: ' + esc(r.motivo || '') + '</p></div>';
    }
    var pasos = [
      ['Expedidas', r.expedidas, 'en net22 (' + esc((r.meses || []).join(', ')) + ')'],
      ['Llegaron a Y:', r.llegaron_a_y, pctDe(r.llegaron_a_y, r.expedidas) + ' de las expedidas'],
      ['Radicadas', r.radicadas, pctDe(r.radicadas, r.expedidas) + ' de las expedidas'],
      ['Pendientes en Y:', r.pendientes, 'en la carpeta de Facturación, sin radicar'],
      ['Sin llegar a Y:', r.sin_llegar, 'Facturación no ha dejado los soportes'],
    ];
    return cab +
      '<ol class="rd-camino" aria-label="El recorrido de las facturas expedidas">' +
      pasos.map(function (p) {
        return '<li class="rd-paso rd-azul"><span class="rd-paso-k">' + p[0] + '</span><b class="rd-paso-n">' + V2.num(p[1]) + '</b><small>' + p[2] + '</small></li>';
      }).join('') + '</ol>' +
      '<p>De las expedidas: <b>' + V2.num(r.glosadas) + '</b> glosadas · <b>' + V2.num(r.ratificadas) + '</b> ratificadas · <b>' +
      V2.num(r.devueltas) + '</b> devueltas. Valor expedido (XML): <b>' + V2.cop(r.valor) + '</b>.</p>' +
      (r.faltan_en_net22 && r.faltan_en_net22.length
        ? '<p class="v2-tenue">Les falta en net22: ' + r.faltan_en_net22.map(function (f) {
            return esc(f.que) + ' (' + V2.num(f.facturas) + ')';
          }).join(' · ') + '.</p>'
        : '') +
      '<div class="tbl-wrap" style="max-height:360px"><table class="v2-tabla v2-tabla-densa"><thead><tr><th>Entidad (por NIT)</th>' +
      '<th class="v2-num">Expedidas</th><th class="v2-num">Llegaron a Y:</th><th class="v2-num">Radicadas</th><th class="v2-num">Pendientes</th>' +
      '<th class="v2-num">Sin llegar</th><th class="v2-num">Glosadas</th><th class="v2-num">Devueltas</th></tr></thead><tbody>' +
      r.por_entidad.map(function (e) {
        return '<tr><td>' + esc(e.nombre) + '</td><td class="v2-num">' + V2.num(e.expedidas) + '</td><td class="v2-num">' + V2.num(e.llegaron_a_y) +
          '</td><td class="v2-num">' + V2.num(e.radicadas) + '</td><td class="v2-num">' + V2.num(e.pendientes) + '</td><td class="v2-num">' +
          V2.num(e.sin_llegar) + '</td><td class="v2-num">' + V2.num(e.glosadas) + '</td><td class="v2-num">' + V2.num(e.devueltas) + '</td></tr>';
      }).join('') +
      '</tbody></table></div>' +
      '<p class="v2-tenue">La entidad sale del XML de cada factura y se cruza por NIT con la ficha de entidades. Factura por factura, en la hoja RECORRIDO del Excel.</p></div>';
  }
  // 04-11-2026: por el Anexo Técnico No. 3 de la Res. 2284 las causales de
  // devolución son taxativas; una «devolución» con causal de glosa va aparte.
  function devolucionesDeGlosa(x) {
    if (!x || !x.facturas) return '';
    return '<p class="v2-tenue">' + V2.num(x.facturas) + ' devolución(es) traen una causal de glosa (' +
      x.codigos.map(function (c) { return esc(c.codigo); }).join(', ') +
      '): por la Res. 2284 (Anexo Técnico No. 3) las causales de devolución son solo DE16, DE44, DE50 y DE56.</p>';
  }
  // 04-11-2026, Yesid: «la idea es que se lean las rutas para ver lo que están
  // pendientes como se tipificaron como esta». Lo que está en la carpeta de
  // Facturación sin radicar, con su veredicto (informe_radicacion_y.py,
  // `estado_de_radicacion` y `veredicto_antes_de_radicar`).
  function pendienteDeRadicar(p) {
    var cab = '<div class="rd-bloque rd-pendiente"><h3>Pendiente de radicar</h3>';
    if (!p) {
      return cab + '<p class="v2-tenue">Este informe se armó antes de que el motor separara lo pendiente: presione «Actualizar el informe».</p></div>';
    }
    var cuerpo = p.facturas
      ? '<p><b>' + V2.num(p.facturas) + '</b> facturas en la carpeta de Facturación sin radicar' +
        (p.valor ? ' por <b>' + V2.cop(p.valor) + '</b>' : '') + '. <b>' + V2.num(p.listas) + '</b> listas para radicar' +
        (p.fuera_de_plazo ? ' · <b>' + V2.num(p.fuera_de_plazo) + '</b> pasaron 22 días hábiles desde la factura (la entidad las puede devolver por DE56)' : '') +
        (p.con_faltantes ? ' · <b>' + V2.num(p.con_faltantes) + '</b> sin el XML, el RIPS o el CUV' : '') +
        (p.mal_nombradas ? ' · <b>' + V2.num(p.mal_nombradas) + '</b> con nombres que no cumplen el Anexo Técnico 2' : '') + '.</p>' +
        '<div class="tbl-wrap" style="max-height:360px"><table class="v2-tabla v2-tabla-densa"><thead><tr><th>Entidad</th>' +
        '<th class="v2-num">Pendientes</th><th class="v2-num">Listas</th><th class="v2-num">Valor</th>' +
        '<th class="v2-num" title="Días hábiles desde la factura de la más vieja">Más vieja (días)</th><th class="v2-num">Sin XML/RIPS/CUV</th></tr></thead><tbody>' +
        p.por_entidad.map(function (e) {
          return '<tr><td>' + esc(e.nombre) + '</td><td class="v2-num">' + V2.num(e.facturas) + '</td><td class="v2-num">' + V2.num(e.listas) +
            '</td><td class="v2-num">' + V2.cop(e.valor) + '</td><td class="v2-num">' + (e.mas_dias === null ? '—' : V2.num(e.mas_dias)) +
            '</td><td class="v2-num">' + V2.num(e.con_faltantes) + '</td></tr>';
        }).join('') +
        '</tbody></table></div>'
      : '<p class="v2-tenue">No hay facturas pendientes en la carpeta de Facturación.</p>';
    return cab + cuerpo +
      (p.fuera_de_las_carpetas ? '<p class="v2-tenue">' + V2.num(p.fuera_de_las_carpetas) + ' facturas están fuera de las carpetas de mes (por ejemplo «Con inconvenientes») y el DGH no las tiene radicadas.</p>' : '') +
      '<p class="v2-tenue">Pendiente: solo está en la carpeta de Facturación, su envío no dice «OK» y el DGH no tiene la fecha de radicación. ' +
      'Factura por factura, con el veredicto antes de radicar, en la hoja PENDIENTES del Excel.</p></div>';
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
            '</td><td class="v2-num">' + V2.num(m.glosadas) + '</td><td class="v2-num">' + pctDe(m.glosadas, m.facturas) +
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
  // 29-10-2026: con la forma de su maqueta de Stitch. Las cifras salen de
  // GET /informes/gestion (app/services/informe_gestion.py), y cada una dice
  // de qué dato sale (mandamiento 10). De la maqueta no se copió lo que el
  // motor no guarda: la historia de los «no listo» corregidos, la
  // especialidad de cada auditor ni los semáforos de días (nadie los fijó).

  // Los informes que ya se podían bajar (PN-04: no se quitan botones).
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

  var PERIODOS = [
    ['mes', 'Este mes'],
    ['trimestre', 'Últimos 3 meses'],
    ['anio', 'Este año'],
    ['todo', 'Todo'],
    ['fechas', 'Escoger fechas'],
  ];
  // Las familias de la Res. 2284 de 2023, con el nombre del catálogo.
  var CAUSALES = [
    ['TA', 'Tarifas'], ['SO', 'Soportes'], ['AU', 'Autorización'], ['FA', 'Facturación'],
    ['CO', 'Cobertura'], ['CL', 'Calidad / pertinencia'], ['SA', 'Seguimiento a los acuerdos'],
  ];
  var ESTADOS = [['sin_contestar', 'Sin contestar'], ['contestadas', 'Contestadas'], ['ratificadas', 'Ratificadas']];
  var COMO_SE_CUENTA = [
    ['Período', 'la fecha de llegada de la glosa; si no la tiene, cuándo se cargó al motor.'],
    ['Glosado', 'la suma de lo objetado (valor_objetado).'],
    ['Contestado', 'lo glosado en las glosas respondidas (RESPONDIDA, LEVANTADA, ACEPTADA, RATIFICADA o CONCILIADA) o marcadas radicadas.'],
    ['A tiempo', 'de las contestadas con fecha de radicado, las que se respondieron antes de vencer, con la misma cuenta de días hábiles de Vencimientos.'],
    ['Aceptado', 'lo que el hospital aceptó (valor_aceptado).'],
    ['Recuperado', 'lo que la entidad levantó (valor_recuperado).'],
    ['Efectividad', 'recuperado sobre recuperado más aceptado, en pesos.'],
  ];
  var FUENTE = 'GET /informes/gestion';

  // Los filtros se recuerdan mientras la pestaña esté abierta: cambiar la
  // entidad de arriba vuelve a pintar la pantalla y no se pierden.
  function filtrosGuardados() {
    try {
      var f = JSON.parse(sessionStorage.getItem('v2_informes') || 'null');
      if (f && typeof f === 'object') return f;
    } catch (e) {}
    return { periodo: 'trimestre', desde: '', hasta: '', gestor: '', familia: '', estado: '' };
  }
  function guardarFiltros(f) {
    try {
      sessionStorage.setItem('v2_informes', JSON.stringify(f));
    } catch (e) {}
  }
  function rango(f) {
    var hoy = new Date();
    if (f.periodo === 'mes') return { desde: V2.isoDe(new Date(hoy.getFullYear(), hoy.getMonth(), 1)), hasta: V2.isoDe(hoy) };
    if (f.periodo === 'trimestre') return { desde: V2.isoDe(new Date(hoy.getFullYear(), hoy.getMonth() - 2, 1)), hasta: V2.isoDe(hoy) };
    if (f.periodo === 'anio') return { desde: V2.isoDe(new Date(hoy.getFullYear(), 0, 1)), hasta: V2.isoDe(hoy) };
    if (f.periodo === 'fechas') return { desde: f.desde || '', hasta: f.hasta || '' };
    return { desde: '', hasta: '' };
  }
  function consulta(f) {
    var r = rango(f);
    var partes = [];
    function poner(k, v) {
      if (v) partes.push(k + '=' + encodeURIComponent(v));
    }
    poner('desde', r.desde);
    poner('hasta', r.hasta);
    poner('entidad', V2.entidad());
    if (V2.esCoordinacion()) poner('gestor', f.gestor);
    poner('familia', f.familia);
    poner('estado', f.estado);
    return partes.join('&');
  }
  function opciones(lista, elegida, vacia) {
    return (vacia ? '<option value="">' + esc(vacia) + '</option>' : '') +
      lista.map(function (o) {
        return '<option value="' + esc(o[0]) + '"' + (o[0] === elegida ? ' selected' : '') + '>' + esc(o[1]) + '</option>';
      }).join('');
  }
  function pct(v) {
    return v === null || v === undefined ? '—' : String(v).replace('.', ',') + ' %';
  }
  // «↑ 12,8 % más que …» con el color de si subir es bueno; las palabras
  // dicen lo mismo que el color.
  function cambio(actual, antes, subirEsBueno, periodo) {
    if (!antes) return '';
    var d = ((actual - antes) / antes) * 100;
    if (!isFinite(d)) return '';
    var r = Math.round(Math.abs(d) * 10) / 10;
    if (r === 0) return '<span class="inf-cambio">Igual que ' + esc(periodo) + '</span>';
    var sube = d > 0;
    var tono = subirEsBueno === null ? '' : sube === subirEsBueno ? ' inf-cambio-bien' : ' inf-cambio-mal';
    return '<span class="inf-cambio' + tono + '">' + (sube ? '↑ ' : '↓ ') + String(r).replace('.', ',') + ' % ' +
      (sube ? 'más' : 'menos') + ' que ' + esc(periodo) + '</span>';
  }

  var gestoresVistos = {};

  function informes(cont) {
    var f = filtrosGuardados();
    var hoy = new Date();
    var r = rango(f);
    cont.innerHTML =
      V2.cabeza(
        'Informes de gestión',
        'Lo glosado, lo contestado, lo aceptado y lo recuperado, por entidad, por causal y por gestor. Pase el mouse sobre una cifra para ver de qué dato sale.',
        '<button type="button" class="btn-secondary" id="inf-imprimir">' + V2.icono('pdf') + ' Imprimir</button>' +
          '<button type="button" class="btn-primary" id="inf-excel">' + V2.icono('descargar') + ' Bajar en Excel</button>',
        'Informes y analítica'
      ) +
      '<section class="v2-panel inf-filtros" aria-label="Filtros del informe"><div class="v2-panel-cabeza"><h2>Filtros</h2>' +
      '<div class="inf-filtros-der"><span class="inf-conteo" id="inf-conteo"></span>' +
      '<button type="button" class="btn-secondary btn-sm" id="inf-limpiar">Restablecer filtros</button></div></div>' +
      '<div class="v2-panel-cuerpo inf-filtros-fila">' +
      '<label class="v2-campo">Período<select class="v2-control" id="inf-periodo">' + opciones(PERIODOS, f.periodo) + '</select></label>' +
      '<label class="v2-campo inf-fecha"' + (f.periodo === 'fechas' ? '' : ' hidden') + '>Desde<input class="v2-control" type="date" id="inf-desde" value="' + esc(r.desde) + '"/></label>' +
      '<label class="v2-campo inf-fecha"' + (f.periodo === 'fechas' ? '' : ' hidden') + '>Hasta<input class="v2-control" type="date" id="inf-hasta" value="' + esc(r.hasta) + '"/></label>' +
      '<label class="v2-campo">Entidad<select class="v2-control" id="inf-entidad"></select></label>' +
      (V2.esCoordinacion() ? '<label class="v2-campo">Gestor<select class="v2-control" id="inf-gestor"></select></label>' : '') +
      '<label class="v2-campo">Causal (Res. 2284)<select class="v2-control" id="inf-familia">' + opciones(CAUSALES.map(function (c) {
        return [c[0], c[0] + ' · ' + c[1]];
      }), f.familia, 'Todas las causales') + '</select></label>' +
      '<label class="v2-campo">Estado<select class="v2-control" id="inf-estado">' + opciones(ESTADOS, f.estado, 'Todos los estados') + '</select></label>' +
      '</div></section>' +
      '<div id="inf-cuerpo">' + V2.cargando('Contando las glosas…') + '</div>' +
      '<h2 class="v2-seccion-titulo">Otros informes para bajar</h2><div class="stat-grid" id="in-descargas"></div>' +
      '<h2 class="v2-seccion-titulo">Informe ejecutivo del mes</h2><div class="v2-filtros">' +
      '<select class="v2-control" id="in-mes" aria-label="Mes">' +
      V2.MESES.map(function (m, i) {
        return '<option value="' + (i + 1) + '"' + (i === hoy.getMonth() ? ' selected' : '') + '>' + m + '</option>';
      }).join('') +
      '</select><input class="v2-control" id="in-anio" type="number" min="2024" max="2100" value="' + hoy.getFullYear() + '" aria-label="Año"/>' +
      '<button type="button" class="btn-primary" id="in-ejecutivo">Abrir el informe ejecutivo</button></div>' +
      '<p class="v2-tenue">El informe ejecutivo cuenta lo recuperado como glosado menos aceptado; por eso sus cifras no son las mismas de arriba.</p>';
    V2.pintarIconos(cont);

    // La entidad es la misma de la barra de arriba: cambiarla aquí la cambia allá.
    var arriba = document.getElementById('v2-entidad');
    var selEnt = cont.querySelector('#inf-entidad');
    selEnt.innerHTML = arriba ? arriba.innerHTML : '<option value="">Todas las entidades</option>';
    selEnt.value = V2.entidad();
    selEnt.onchange = function () {
      if (!arriba) return;
      arriba.value = selEnt.value;
      arriba.dispatchEvent(new Event('change'));
    };

    var ultimo = null;
    function cargar() {
      guardarFiltros(f);
      var cuerpo = cont.querySelector('#inf-cuerpo');
      // Mientras vuelve a contar, lo de antes se queda, más tenue.
      if (ultimo) cuerpo.classList.add('inf-recargando');
      else cuerpo.innerHTML = V2.cargando('Contando las glosas…');
      api('/informes/gestion?' + consulta(f))
        .then(function (d) {
          ultimo = d;
          cuerpo.classList.remove('inf-recargando');
          pintar(cont, cuerpo, d, f);
        })
        .catch(function (e) {
          cuerpo.classList.remove('inf-recargando');
          V2.error(cuerpo, e, cargar);
        });
    }
    function cambiar(clave, valor) {
      f[clave] = valor;
      cargar();
    }
    cont.querySelector('#inf-periodo').onchange = function () {
      f.periodo = this.value;
      cont.querySelectorAll('.inf-fecha').forEach(function (x) {
        x.hidden = f.periodo !== 'fechas';
      });
      if (f.periodo === 'fechas') {
        var rr = rango({ periodo: 'trimestre' });
        f.desde = f.desde || rr.desde;
        f.hasta = f.hasta || rr.hasta;
        cont.querySelector('#inf-desde').value = f.desde;
        cont.querySelector('#inf-hasta').value = f.hasta;
      }
      cargar();
    };
    cont.querySelector('#inf-desde').onchange = function () {
      cambiar('desde', this.value);
    };
    cont.querySelector('#inf-hasta').onchange = function () {
      cambiar('hasta', this.value);
    };
    cont.querySelector('#inf-familia').onchange = function () {
      cambiar('familia', this.value);
    };
    cont.querySelector('#inf-estado').onchange = function () {
      cambiar('estado', this.value);
    };
    var selGestor = cont.querySelector('#inf-gestor');
    if (selGestor) {
      llenarGestores(selGestor, f.gestor);
      selGestor.onchange = function () {
        cambiar('gestor', this.value);
      };
    }
    cont.querySelector('#inf-limpiar').onclick = function () {
      guardarFiltros({ periodo: 'trimestre', desde: '', hasta: '', gestor: '', familia: '', estado: '' });
      if (V2.entidad() && arriba) {
        arriba.value = '';
        arriba.dispatchEvent(new Event('change'));
      } else {
        V2.recargarPantalla();
      }
    };
    cont.querySelector('#inf-excel').onclick = function () {
      bajar(this, api('/informes/gestion.xlsx?' + consulta(f), { blob: true }), 'INFORME_DE_GESTION.xlsx');
    };
    cont.querySelector('#inf-imprimir').onclick = function () {
      window.print();
    };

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

    // La gráfica de la línea se vuelve a dibujar si cambia el ancho.
    var espera = null;
    function alCambiarElAncho() {
      clearTimeout(espera);
      espera = setTimeout(function () {
        var g = cont.querySelector('#inf-linea');
        if (g && ultimo) lineaDelTiempo(g, ultimo.en_el_tiempo);
      }, 150);
    }
    window.addEventListener('resize', alCambiarElAncho);
    window.addEventListener('hashchange', function parar() {
      window.removeEventListener('resize', alCambiarElAncho);
      window.removeEventListener('hashchange', parar);
    });
    cargar();
  }

  function llenarGestores(sel, elegido) {
    var lista = Object.keys(gestoresVistos)
      .map(function (c) {
        return [c, gestoresVistos[c]];
      })
      .sort(function (a, b) {
        return a[1].localeCompare(b[1]);
      });
    if (elegido && !gestoresVistos[elegido]) lista.unshift([elegido, elegido]);
    sel.innerHTML = opciones(lista, elegido, 'Todos los gestores');
  }

  function pintar(cont, cuerpo, d, f) {
    var t = d.totales;
    var antes = d.anterior;
    var periodoAntes = antes ? 'los ' + V2.num(diasEntre(antes.desde, antes.hasta)) + ' días anteriores' : '';
    (d.por_gestor || []).forEach(function (g) {
      if (g.correo) gestoresVistos[g.correo] = g.gestor;
    });
    var selGestor = cont.querySelector('#inf-gestor');
    if (selGestor) llenarGestores(selGestor, f.gestor);
    // La lista de entidades de arriba puede llegar después de abrir la pantalla.
    var arriba = document.getElementById('v2-entidad');
    var selEnt = cont.querySelector('#inf-entidad');
    if (arriba && selEnt && selEnt.options.length !== arriba.options.length) {
      selEnt.innerHTML = arriba.innerHTML;
      selEnt.value = V2.entidad();
    }
    cont.querySelector('#inf-conteo').textContent =
      V2.num(t.glosas) + (t.glosas === 1 ? ' glosa' : ' glosas') + ' · ' + V2.num(t.facturas) + (t.facturas === 1 ? ' factura' : ' facturas') +
      (d.alcance === 'mias' ? ' · solo las suyas' : '');

    if (!t.glosas) {
      cuerpo.innerHTML = V2.vacio(
        'No hay glosas con estos filtros',
        'Pruebe con un período más largo o con «Restablecer filtros».'
      );
      return;
    }
    var aTiempo = t.contestadas_con_fecha
      ? V2.num(t.a_tiempo) + ' de ' + V2.num(t.contestadas_con_fecha) + ' con fecha de radicado, a tiempo' +
        (t.dias_habiles_promedio !== null ? ' · ' + String(t.dias_habiles_promedio).replace('.', ',') + ' días hábiles en promedio' : '')
      : 'Ninguna tiene fecha de radicado: no se pueden contar los días';
    cuerpo.innerHTML =
      '<div class="stat-grid stat-grid-4 inf-tarjetas">' +
      V2.tarjeta({
        etiqueta: 'Valor glosado', icono: 'bandeja', valor: V2.cop(t.glosado), tono: 'gris',
        nota: V2.num(t.glosas) + ' glosas en ' + V2.num(t.facturas) + ' facturas',
        pie: antes ? cambio(t.glosado, antes.glosado, null, periodoAntes) : '',
        fuente: FUENTE + ' · suma de valor_objetado',
      }) +
      V2.tarjeta({
        etiqueta: 'Valor contestado', icono: 'enviar', valor: V2.cop(t.valor_contestado),
        nota: V2.num(t.contestadas) + ' contestadas · ' + esc(aTiempo) +
          (t.ratificadas ? '<br/>' + V2.num(t.ratificadas) + ' ratificadas por ' + V2.cop(t.valor_ratificado) : ''),
        pie: antes ? cambio(t.valor_contestado, antes.valor_contestado, true, periodoAntes) : '',
        fuente: FUENTE + ' · glosas RESPONDIDA, LEVANTADA, ACEPTADA, RATIFICADA o CONCILIADA, o marcadas radicadas',
      }) +
      V2.tarjeta({
        etiqueta: 'Aceptado por el hospital', icono: 'alerta', valor: V2.cop(t.aceptado), tono: 'ambar',
        nota: 'En ' + V2.num(t.glosas_con_aceptado) + (t.glosas_con_aceptado === 1 ? ' glosa' : ' glosas'),
        pie: antes ? cambio(t.aceptado, antes.aceptado, false, periodoAntes) : '',
        fuente: FUENTE + ' · suma de valor_aceptado',
      }) +
      V2.tarjeta({
        etiqueta: 'Valor recuperado', icono: 'ok', valor: V2.cop(t.recuperado), tono: 'verde',
        nota: 'Efectividad ' + pct(t.efectividad_pct) + ' · en ' + V2.num(t.glosas_con_recuperado) +
          (t.glosas_con_recuperado === 1 ? ' glosa' : ' glosas'),
        pie: antes ? cambio(t.recuperado, antes.recuperado, true, periodoAntes) : '',
        fuente: FUENTE + ' · suma de valor_recuperado; efectividad = recuperado ÷ (recuperado + aceptado)',
      }) +
      '</div>' +
      '<div class="inf-medio">' +
      '<section class="v2-panel"><div class="v2-panel-cabeza"><div><h2>Por entidad</h2>' +
      '<p class="v2-sub">Lo glosado por cada entidad y en qué terminó.</p></div>' +
      '<div class="v2-leyenda-barras"><span><i class="b-recuperado"></i>Recuperado</span><span><i class="b-aceptado"></i>Aceptado</span>' +
      '<span><i class="b-sin-anotar"></i>Ni recuperado ni aceptado</span></div></div>' +
      '<div id="inf-entidades"></div></section>' +
      '<section class="v2-panel"><div class="v2-panel-cabeza"><div><h2>Causales de la glosa</h2>' +
      '<p class="v2-sub">Qué parte de lo glosado es de cada familia (Res. 2284 de 2023).</p></div></div>' +
      '<div id="inf-causales"></div></section></div>' +
      '<section class="v2-panel inf-tiempo"><div class="v2-panel-cabeza"><div><h2>Recibidas y contestadas, por ' + (d.en_el_tiempo.paso === 'mes' ? 'mes' : 'semana') + '</h2>' +
      '<p class="v2-sub">Contestadas cuenta solo las que tienen fecha de radicado.</p></div>' +
      '<div class="inf-leyenda-linea"><span><i class="inf-clave inf-clave-rec"></i>Recibidas</span><span><i class="inf-clave inf-clave-con"></i>Contestadas</span></div></div>' +
      '<div class="v2-panel-cuerpo"><div class="inf-linea" id="inf-linea"></div>' +
      '<details class="inf-tabla-vista"><summary>Ver como tabla</summary><div class="tbl-wrap" id="inf-linea-tabla"></div></details></div></section>' +
      (d.por_gestor ? '<section class="v2-panel inf-gestores"><div class="v2-panel-cabeza"><div><h2>Por gestor</h2>' +
        '<p class="v2-sub">Lo que tiene cada gestor en el período. Solo lo ve coordinación.</p></div></div><div id="inf-gestores"></div></section>' : '') +
      '<details class="v2-panel inf-como"><summary>Cómo se cuenta cada cifra</summary><dl>' +
      COMO_SE_CUENTA.map(function (c) {
        return '<dt>' + esc(c[0]) + '</dt><dd>' + esc(c[1]) + '</dd>';
      }).join('') +
      '</dl></details>' +
      '<div class="v2-pie-datos"><span>Corte: ' + esc(V2.fechaHora(new Date().toISOString())) +
      (d.desde || d.hasta ? ' · del ' + esc(d.desde ? V2.fechaDia(d.desde) : 'comienzo') + ' al ' + esc(d.hasta ? V2.fechaDia(d.hasta) : 'hoy') : ' · todo lo guardado') +
      '</span><span>Fuente: ' + FUENTE + '</span></div>';
    V2.pintarIconos(cuerpo);
    porEntidad(cuerpo.querySelector('#inf-entidades'), d);
    porCausal(cuerpo.querySelector('#inf-causales'), d.por_causal);
    lineaDelTiempo(cuerpo.querySelector('#inf-linea'), d.en_el_tiempo);
    tablaDelTiempo(cuerpo.querySelector('#inf-linea-tabla'), d.en_el_tiempo);
    if (d.por_gestor) porGestor(cuerpo.querySelector('#inf-gestores'), d.por_gestor);
  }

  function diasEntre(desde, hasta) {
    var a = new Date(desde + 'T00:00:00');
    var b = new Date(hasta + 'T00:00:00');
    return Math.round((b - a) / 86400000) + 1;
  }

  function porEntidad(caja, d) {
    var ents = d.por_entidad;
    function trozo(clase, valor, total, nombre) {
      if (!valor || !total) return '';
      var ancho = Math.max(0.5, (100 * valor) / total);
      return '<span class="' + clase + '" style="width:' + ancho.toFixed(2) + '%" title="' + esc(nombre + ': ' + V2.cop(valor)) + '"></span>';
    }
    caja.innerHTML =
      '<div class="v2-barras">' +
      ents.map(function (e) {
        var resto = Math.max(0, e.glosado - e.recuperado - e.aceptado);
        return (
          '<div><div class="v2-barra-cabeza"><div><span class="v2-barra-nombre">' + esc(e.entidad) + '</span> ' +
          '<span class="v2-tenue v2-mono">(' + V2.num(e.glosas) + (e.glosas === 1 ? ' glosa' : ' glosas') + ')</span></div>' +
          '<div class="v2-barra-cifras"><span class="v2-plata">' + V2.cop(e.glosado) + '</span>' +
          '<span class="v2-mono v2-tenue">' + V2.cop(e.recuperado) + ' recuperado · ' + V2.cop(e.aceptado) + ' aceptado</span></div></div>' +
          '<div class="v2-barra" role="img" aria-label="' +
          esc(e.entidad + ': glosado ' + V2.cop(e.glosado) + ', recuperado ' + V2.cop(e.recuperado) + ', aceptado ' + V2.cop(e.aceptado) +
            ', ni recuperado ni aceptado ' + V2.cop(resto)) + '">' +
          trozo('b-recuperado', e.recuperado, e.glosado, 'Recuperado') +
          trozo('b-aceptado', e.aceptado, e.glosado, 'Aceptado por el hospital') +
          trozo('b-sin-anotar', resto, e.glosado, 'Ni recuperado ni aceptado') +
          '</div></div>'
        );
      }).join('') +
      '</div>' +
      (d.total_entidades > ents.length
        ? '<p class="v2-tenue inf-nota">Se ven las ' + ents.length + ' con más glosado de ' + d.total_entidades + '. El Excel las trae todas.</p>'
        : '');
  }

  function porCausal(caja, causales) {
    var mayor = causales.reduce(function (m, c) {
      return Math.max(m, c.glosado);
    }, 0);
    caja.innerHTML =
      '<ul class="inf-causales">' +
      causales.map(function (c) {
        var ancho = mayor ? Math.max(0.5, (100 * c.glosado) / mayor) : 0;
        var nombre = (c.familia ? c.familia + ' · ' : '') + c.nombre;
        return (
          '<li><div class="inf-causal-cabeza"><span class="inf-causal-nombre">' + esc(nombre) + '</span>' +
          '<span class="inf-causal-cifras"><b>' + pct(c.pct) + '</b> <span class="v2-tenue v2-mono">' + V2.cop(c.glosado) + ' · ' +
          V2.num(c.glosas) + (c.glosas === 1 ? ' glosa' : ' glosas') + '</span></span></div>' +
          '<div class="inf-causal-pista"><span style="width:' + ancho.toFixed(2) + '%" title="' +
          esc(nombre + ': ' + V2.cop(c.glosado) + ' (' + pct(c.pct) + ')') + '"></span></div></li>'
        );
      }).join('') +
      '</ul>';
  }

  // Dos líneas (recibidas y contestadas) en un solo eje, con la raya que
  // sigue al mouse y la lectura de las dos cifras. Con el teclado: flechas.
  function lineaDelTiempo(caja, tiempo) {
    var pts = tiempo.puntos || [];
    if (!pts.length) {
      caja.innerHTML = V2.vacio('Sin fechas para dibujar', 'Las glosas de estos filtros no tienen fecha de llegada.');
      return;
    }
    var W = Math.max(300, caja.clientWidth || 760);
    var H = 230;
    var m = { izq: 40, der: 14, arr: 12, aba: 26 };
    var maximo = 0;
    pts.forEach(function (p) {
      maximo = Math.max(maximo, p.recibidas, p.contestadas);
    });
    var paso = pasoLimpio(Math.max(1, maximo) / 4);
    var tope = Math.max(paso, Math.ceil(maximo / paso) * paso);
    function x(i) {
      return pts.length === 1 ? (m.izq + W - m.der) / 2 : m.izq + (i * (W - m.izq - m.der)) / (pts.length - 1);
    }
    function y(v) {
      return m.arr + (H - m.arr - m.aba) * (1 - v / tope);
    }
    function camino(clave) {
      return pts.map(function (p, i) {
        return (i ? 'L' : 'M') + x(i).toFixed(1) + ' ' + y(p[clave]).toFixed(1);
      }).join(' ');
    }
    var lineas = '';
    for (var v = 0; v <= tope; v += paso) {
      lineas += '<line class="inf-rejilla" x1="' + m.izq + '" x2="' + (W - m.der) + '" y1="' + y(v).toFixed(1) + '" y2="' + y(v).toFixed(1) + '"/>' +
        '<text class="inf-eje" x="' + (m.izq - 8) + '" y="' + (y(v) + 4).toFixed(1) + '" text-anchor="end">' + V2.num(v) + '</text>';
    }
    var cada = Math.max(1, Math.ceil(pts.length / Math.max(2, Math.floor((W - m.izq - m.der) / 70))));
    var etiquetas = pts.map(function (p, i) {
      if (i % cada && i !== pts.length - 1) return '';
      if (i !== pts.length - 1 && pts.length - 1 - i < cada) return '';
      return '<text class="inf-eje" x="' + x(i).toFixed(1) + '" y="' + (H - 6) + '" text-anchor="middle">' + esc(p.etiqueta) + '</text>';
    }).join('');
    var u = pts.length - 1;
    caja.innerHTML =
      '<svg class="inf-svg" width="' + W + '" height="' + H + '" viewBox="0 0 ' + W + ' ' + H + '" tabindex="0" role="img" aria-label="' +
      esc('Recibidas y contestadas por ' + tiempo.paso + ', ' + pts.length + ' puntos. Use las flechas para leer cada uno; la tabla está debajo.') + '">' +
      lineas + etiquetas +
      '<path class="inf-l inf-l-rec" d="' + camino('recibidas') + '"/>' +
      '<path class="inf-l inf-l-con" d="' + camino('contestadas') + '"/>' +
      '<circle class="inf-punto inf-p-rec" r="4" cx="' + x(u).toFixed(1) + '" cy="' + y(pts[u].recibidas).toFixed(1) + '"/>' +
      '<circle class="inf-punto inf-p-con" r="4" cx="' + x(u).toFixed(1) + '" cy="' + y(pts[u].contestadas).toFixed(1) + '"/>' +
      // En un SVG el atributo «hidden» no esconde nada: se usa display.
      '<line class="inf-mira" id="inf-mira" y1="' + m.arr + '" y2="' + (H - m.aba) + '" style="display:none"/>' +
      '<circle class="inf-punto inf-p-rec" id="inf-mira-rec" r="4" style="display:none"/>' +
      '<circle class="inf-punto inf-p-con" id="inf-mira-con" r="4" style="display:none"/>' +
      '<rect class="inf-captura" x="' + m.izq + '" y="0" width="' + (W - m.izq - m.der) + '" height="' + H + '"/>' +
      '</svg><div class="inf-lectura" id="inf-lectura" hidden></div>';
    var svg = caja.querySelector('svg');
    var mira = caja.querySelector('#inf-mira');
    var mRec = caja.querySelector('#inf-mira-rec');
    var mCon = caja.querySelector('#inf-mira-con');
    var lectura = caja.querySelector('#inf-lectura');
    var actual = -1;
    function fila(clase, valor, nombre) {
      var div = document.createElement('div');
      div.className = 'inf-lectura-fila';
      var i = document.createElement('i');
      i.className = 'inf-clave ' + clase;
      var b = document.createElement('b');
      b.textContent = V2.num(valor);
      var s = document.createElement('span');
      s.textContent = nombre;
      div.appendChild(i);
      div.appendChild(b);
      div.appendChild(s);
      return div;
    }
    function mostrar(i) {
      actual = Math.max(0, Math.min(u, i));
      var p = pts[actual];
      var cx = x(actual);
      mira.setAttribute('x1', cx);
      mira.setAttribute('x2', cx);
      mRec.setAttribute('cx', cx);
      mRec.setAttribute('cy', y(p.recibidas));
      mCon.setAttribute('cx', cx);
      mCon.setAttribute('cy', y(p.contestadas));
      mira.style.display = mRec.style.display = mCon.style.display = '';
      lectura.textContent = '';
      var titulo = document.createElement('div');
      titulo.className = 'inf-lectura-titulo';
      titulo.textContent = (tiempo.paso === 'mes' ? '' : 'Semana del ') + p.etiqueta;
      lectura.appendChild(titulo);
      lectura.appendChild(fila('inf-clave-rec', p.recibidas, 'recibidas'));
      lectura.appendChild(fila('inf-clave-con', p.contestadas, 'contestadas'));
      lectura.hidden = false;
      var izq = cx + 12;
      if (izq + lectura.offsetWidth > W) izq = cx - 12 - lectura.offsetWidth;
      lectura.style.left = Math.max(0, izq) + 'px';
    }
    function esconder() {
      mira.style.display = mRec.style.display = mCon.style.display = 'none';
      lectura.hidden = true;
    }
    svg.addEventListener('pointermove', function (e) {
      var caj = svg.getBoundingClientRect();
      var px = ((e.clientX - caj.left) * W) / caj.width;
      var i = pts.length === 1 ? 0 : Math.round(((px - m.izq) * (pts.length - 1)) / (W - m.izq - m.der));
      mostrar(i);
    });
    svg.addEventListener('pointerleave', esconder);
    svg.addEventListener('blur', esconder);
    svg.addEventListener('focus', function () {
      mostrar(actual < 0 ? u : actual);
    });
    svg.addEventListener('keydown', function (e) {
      if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') {
        e.preventDefault();
        mostrar((actual < 0 ? u : actual) + (e.key === 'ArrowLeft' ? -1 : 1));
      } else if (e.key === 'Escape') {
        esconder();
      }
    });
  }

  // 1, 2 o 5 por una potencia de diez: los números del eje quedan redondos.
  function pasoLimpio(bruto) {
    var p = Math.pow(10, Math.floor(Math.log10(bruto)));
    var n = bruto / p;
    return (n <= 1 ? 1 : n <= 2 ? 2 : n <= 5 ? 5 : 10) * p;
  }

  function tablaDelTiempo(caja, tiempo) {
    caja.innerHTML =
      '<table class="v2-tabla v2-tabla-densa"><thead><tr><th>' + (tiempo.paso === 'mes' ? 'Mes' : 'Semana del') +
      '</th><th class="v2-num">Recibidas</th><th class="v2-num">Contestadas</th></tr></thead><tbody>' +
      (tiempo.puntos || []).map(function (p) {
        return '<tr><td>' + esc(p.etiqueta) + '</td><td class="v2-num">' + V2.num(p.recibidas) + '</td><td class="v2-num">' +
          V2.num(p.contestadas) + '</td></tr>';
      }).join('') +
      '</tbody></table>';
  }

  function porGestor(caja, gestores) {
    if (!gestores.length) {
      caja.innerHTML = V2.vacio('Sin gestores en este período');
      return;
    }
    caja.innerHTML =
      '<div class="tbl-wrap"><table class="v2-tabla v2-tabla-densa"><thead><tr>' +
      '<th>Gestor</th><th class="v2-num">Glosas</th><th class="v2-num">Contestadas</th><th class="v2-num">A tiempo</th>' +
      '<th class="v2-num" title="Días hábiles de la llegada de la glosa al radicado, en promedio">Días hábiles</th>' +
      '<th class="v2-num" title="El último veredicto del motor sobre el escrito">Listos / no listos</th>' +
      '<th class="v2-num">Glosado</th><th class="v2-num">Recuperado</th>' +
      '<th class="v2-num" title="Recuperado ÷ (recuperado + aceptado)">Efectividad</th></tr></thead><tbody>' +
      gestores.map(function (g) {
        return (
          '<tr><td><b>' + esc(g.gestor) + '</b>' + (g.correo ? '<div class="v2-tenue v2-mono">' + esc(g.correo) + '</div>' : '') + '</td>' +
          '<td class="v2-num">' + V2.num(g.glosas) + '<div class="v2-tenue">' + V2.num(g.facturas) + ' fact.</div></td>' +
          '<td class="v2-num">' + V2.num(g.contestadas) + '</td>' +
          '<td class="v2-num">' + (g.contestadas_con_fecha ? V2.num(g.a_tiempo) + ' de ' + V2.num(g.contestadas_con_fecha) : '—') + '</td>' +
          '<td class="v2-num">' + (g.dias_habiles_promedio === null ? '—' : String(g.dias_habiles_promedio).replace('.', ',')) + '</td>' +
          '<td class="v2-num">' + V2.num(g.listos) + ' / ' + V2.num(g.no_listos) + '</td>' +
          '<td class="v2-num v2-plata">' + V2.cop(g.glosado) + '</td>' +
          '<td class="v2-num v2-plata">' + V2.cop(g.recuperado) + '</td>' +
          '<td class="v2-num">' + pct(g.efectividad_pct) + '</td></tr>'
        );
      }).join('') +
      '</tbody></table></div>';
  }

  V2.pantalla('plazos', { titulo: 'Radicación y plazos', mostrar: plazos });
  V2.pantalla('validador', { titulo: 'Validador RIPS', mostrar: validador });
  V2.pantalla('informes', { titulo: 'Informes', mostrar: informes });
})();
