/* ═══════════════════════════════════════════════════════════════════
   /v2 — «RADICAR RESPUESTAS A GLOSAS» COMO ASISTENTE POR TAREAS
   (20-11-2026, PN-65 y PN-66)

   Yesid, con la pantalla de un gestor: «Quiero una interfaz orientada a
   tareas». El gestor tiene que saber qué tiene pendiente y qué hacer primero,
   qué respuestas están listas, cuáles faltan por radicar y cuáles quedaron
   radicadas, qué falló y cómo arreglarlo sin palabras técnicas, y en qué
   estado real está el robot. Del letrero de antes («Ningún PC está escuchando
   la cola… abra C:\…\AGENTE_BOTS.cmd») dijo que es «demasiado técnico para el
   usuario operativo»: lo técnico queda aparte, y solo coordinación lo ve.

   Qué se ve, en orden:
     1. Cómo está el servicio y cada robot, en palabras (estados reales).
     2. Lo que hay que hacer, primero lo urgente: mirar el portal (lo que puede
        quedar radicado dos veces), lo que falló, lo que es a mano, lo que falta
        mandar a radicación y lo que espera al robot.
     3. Lo ya radicado y los Excel subidos.

   Nada nuevo por debajo: todo sale de GET /radicacion/asistente
   (app/services/radicacion_asistente.py) y las acciones son las rutas de
   siempre: /radicacion/encolar, /radicacion/{id}/verificar y
   /bots/{robot}/ejecutar. El gestor ve y toca solo sus facturas: eso lo
   cuida el motor, no esta pantalla.
   ═══════════════════════════════════════════════════════════════════ */
(function () {
  'use strict';
  var esc = V2.esc;
  var api = V2.api;

  var TONO = {
    DISPONIBLE: ['verde', 'Disponible'],
    EJECUTANDO: ['azul', 'Trabajando'],
    ESPERANDO: ['ambar', 'Con tareas en turno'],
    ERROR: ['rojo', 'Error en la última ejecución'],
    DESCONECTADO: ['rojo', 'Sin conexión'],
  };
  var reloj = null;

  function etiquetaDe(estado) {
    var t = TONO[estado] || ['gris', estado];
    return V2.etiqueta(t[1], t[0]);
  }

  function hace(segundos) {
    if (segundos === null || segundos === undefined) return '';
    if (segundos < 90) return 'hace un momento';
    var min = Math.round(segundos / 60);
    if (min < 60) return 'hace ' + min + ' min';
    var h = Math.round(min / 60);
    return h < 48 ? 'hace ' + h + ' h' : 'hace ' + Math.round(h / 24) + ' días';
  }

  function mostrar(cont) {
    cont.innerHTML =
      V2.cabeza(
        'Radicar respuestas a glosas',
        'Lo que falta para que sus respuestas queden radicadas en cada entidad, en el orden en que conviene hacerlo.',
        '<button type="button" class="btn-secondary" id="rt-actualizar">' + V2.icono('regenerar') + 'Actualizar</button>'
      ) +
      '<div id="rt-cuerpo">' + V2.cargando('Mirando sus respuestas y el estado del robot…') + '</div>';
    V2.pintarIconos(cont);
    cont.querySelector('#rt-actualizar').onclick = function () {
      cargar(cont);
    };
    cargar(cont);
  }

  function seguir(cont, d) {
    clearTimeout(reloj);
    var ocupado = d && ['EJECUTANDO', 'ESPERANDO'].indexOf(d.servicio.estado) > -1;
    reloj = setTimeout(function () {
      // Solo si la pantalla sigue abierta y a la vista.
      if (!document.body.contains(cont) || location.hash.indexOf('#/radicar-tareas') !== 0) return;
      if (document.hidden) return seguir(cont, d);
      cargar(cont, true);
    }, (ocupado ? 10 : 60) * 1000);
  }

  function cargar(cont, callado) {
    var cuerpo = cont.querySelector('#rt-cuerpo');
    if (!cuerpo) return;
    if (!callado) cuerpo.innerHTML = V2.cargando('Mirando sus respuestas y el estado del robot…');
    api('/radicacion/asistente')
      .then(function (d) {
        pintar(cont, cuerpo, d);
        seguir(cont, d);
      })
      .catch(function (e) {
        if (callado) return seguir(cont, null);
        V2.error(cuerpo, e, function () {
          cargar(cont);
        });
      });
  }

  // ── 1. El servicio y los robots ─────────────────────────────────────
  function servicioHtml(d) {
    var s = d.servicio;
    var t = TONO[s.estado] || ['gris', s.titulo];
    var robots = d.robots
      .map(function (r) {
        var u = r.ultima_ejecucion;
        return (
          '<tr><td><b>' + esc(r.nombre) + '</b></td><td>' + etiquetaDe(r.estado) + '</td>' +
          '<td>' + esc(r.mensaje) + '</td>' +
          '<td class="num">' + V2.num(r.en_cola_suyas) + '</td>' +
          '<td>' + (u ? esc(u.resultado) + ' · ' + esc(V2.fechaHora(u.cuando)) + (u.suya ? '' : ' <span class="v2-tenue">(de otra persona)</span>') : '<span class="v2-tenue">Todavía no ha corrido</span>') + '</td></tr>'
        );
      })
      .join('');
    return (
      '<section class="v2-caja rt-servicio rt-tono-' + t[0] + '" aria-live="polite">' +
      '<div class="rt-servicio-cabeza"><h2 class="v2-seccion-titulo">Servicio de radicación automática</h2>' + etiquetaDe(s.estado) + '</div>' +
      '<p class="rt-servicio-texto">' + esc(s.mensaje) + '</p>' +
      (s.ultima_senal_hace_seg !== null && s.ultima_senal_hace_seg !== undefined
        ? '<p class="v2-tenue">Última señal del servicio: ' + esc(hace(s.ultima_senal_hace_seg)) + '.</p>'
        : '') +
      (d.quien.ve_lo_tecnico ? '' : (s.estado === 'DESCONECTADO' ? '<p class="v2-tenue">Si sigue así, avísele a coordinación.</p>' : '')) +
      '<table class="v2-tabla v2-tabla-densa"><caption class="v2-oculto">Estado de cada robot</caption><thead><tr>' +
      '<th scope="col">Robot</th><th scope="col">Estado</th><th scope="col">Qué quiere decir</th>' +
      '<th scope="col" class="num">' + (d.quien.solo_lo_suyo ? 'Suyas en la cola' : 'En la cola') + '</th><th scope="col">Última ejecución</th></tr></thead><tbody>' +
      robots + '</tbody></table>' +
      (d.tecnico ? tecnicoHtml(d.tecnico) : '') +
      '</section>'
    );
  }

  function tecnicoHtml(t) {
    var equipos = (t.equipos || [])
      .map(function (e) {
        return '<li>' + esc(e.equipo) + ': ' + (e.conectado ? 'conectado' : 'sin señal') + ' (' + esc(hace(e.segundos_desde)) + ')' +
          (e.version_vieja ? ' · versión anterior: cerrar su ventana y abrirla de nuevo' : '') +
          (e.ocupado ? ' · ahora: ' + esc(e.ocupado) : '') + '</li>';
      })
      .join('');
    return (
      '<details class="rt-tecnico"><summary>Detalles técnicos (para soporte)</summary>' +
      '<ul>' + (equipos || '<li>Ningún PC ha conectado el agente.</li>') + '</ul>' +
      '<p>' + esc(t.como_encenderlo) + '</p>' +
      (!t.habilitado ? '<p>' + esc(t.sin_llave) + '</p>' : '') +
      (t.rechazo_reciente ? '<p>Hay un agente intentando entrar con una llave que el motor no reconoce (' + esc(hace(t.rechazo_reciente.segundos_desde)) + '): cerrar su ventana y abrirla de nuevo.</p>' : '') +
      (t.llave_de_ejemplo ? '<p>La llave del agente es la de ejemplo: cambiarla en el .env del motor y en el agente.</p>' : '') +
      '</details>'
    );
  }

  // ── 2. Lo que hay que hacer ─────────────────────────────────────────
  function factura(x) {
    return '<a href="#/bandeja?glosa=' + encodeURIComponent(x.glosa_id) + '">' + esc(x.factura || '#' + x.glosa_id) + '</a>';
  }

  function tarea(n, clase, titulo, explicacion, cuerpo) {
    return (
      '<section class="v2-caja rt-tarea rt-' + clase + '"><h2 class="v2-seccion-titulo"><span class="rt-n">' + n + '</span>' +
      titulo + '</h2><p class="rt-explica">' + explicacion + '</p>' + cuerpo + '</section>'
    );
  }

  function tablaLibro(filas, columnaExtra, acciones) {
    return (
      '<div class="rt-tabla-caja"><table class="v2-tabla v2-tabla-densa"><thead><tr><th scope="col">Factura</th><th scope="col">Entidad</th>' +
      (columnaExtra ? '<th scope="col">' + esc(columnaExtra[0]) + '</th>' : '') +
      '<th scope="col">Desde</th><th scope="col"></th></tr></thead><tbody>' +
      filas
        .map(function (x) {
          return (
            '<tr><td>' + factura(x) + '</td><td>' + esc(x.eps || x.portal_nombre) + '</td>' +
            (columnaExtra ? '<td class="rt-motivo">' + columnaExtra[1](x) + '</td>' : '') +
            '<td>' + esc(V2.fechaHora(x.desde)) + '</td><td class="rt-acciones">' + acciones(x) + '</td></tr>'
          );
        })
        .join('') +
      '</tbody></table></div>'
    );
  }

  function tareasHtml(d) {
    var t = d.tareas;
    var partes = [];
    var n = 0;
    if (t.revisar_en_portal.length) {
      partes.push(
        tarea(++n, 'urgente', 'Mire el portal: ' + V2.num(t.revisar_en_portal.length) + ' respuesta(s) sin confirmar',
          'El robot pulsó «radicar» pero no alcanzó a leer el comprobante. Entre al portal de la entidad, busque la factura y diga si quedó. ' +
            'Hasta que usted lo diga, nadie la vuelve a enviar: así no se radica dos veces.',
          tablaLibro(t.revisar_en_portal, null, function (x) {
            return '<button type="button" class="v2-btn-fila" data-si="' + x.id + '">Sí quedó</button> ' +
              '<button type="button" class="v2-btn-fila" data-no="' + x.id + '">No quedó</button>';
          }))
      );
    }
    if (t.corregir.length) {
      partes.push(
        tarea(++n, 'error', 'No se pudieron radicar: ' + V2.num(t.corregir.length),
          'No se alcanzó a enviar nada. Lea qué pasó, corrija lo que diga y vuelva a enviarla: no se duplica.',
          tablaLibro(t.corregir, ['Qué pasó', function (x) { return esc(x.error_en_claro || 'Sin detalle.') + (x.detalle_tecnico ? '<div class="v2-tenue rt-tec">' + esc(x.detalle_tecnico) + '</div>' : ''); }], function (x) {
            return '<button type="button" class="v2-btn-fila" data-reenviar="' + x.glosa_id + '">Volver a enviar</button>';
          }))
      );
    }
    if (t.radicar_a_mano.length) {
      partes.push(
        tarea(++n, 'mano', 'Para radicar a mano: ' + V2.num(t.radicar_a_mano.length),
          'Estas entidades no tienen robot (o piden captcha). Radíquela por su canal —el portal, el correo o en físico; «Por entidad» dice cuál— ' +
            'y anote aquí el número de radicado.',
          tablaLibro(t.radicar_a_mano, null, function (x) {
            return '<button type="button" class="v2-btn-fila" data-mano="' + x.id + '">Ya la radiqué</button>';
          }) + '<p class="v2-tenue"><a href="#/radicar-entidades">Ver por dónde se radica en cada entidad</a></p>')
      );
    }
    if (t.enviar.length) {
      var porPortal = t.enviar_por_portal || {};
      partes.push(
        tarea(++n, 'enviar', 'Respuestas listas para enviar a radicación: ' + V2.num(d.resumen.listas_para_enviar),
          'Ya tienen su escrito y todavía no están en la cola. Marque las que quiere enviar. Las de entidades con robot las radica el robot; ' +
            'las demás quedan para radicar a mano. Antes de enviarlas, confirme que ninguna se radicó ya a mano.',
          '<div class="rt-barra"><button type="button" class="btn-secondary" id="rt-marcar">Marcar todas</button>' +
            '<button type="button" class="btn-primary" id="rt-enviar" disabled>Enviar a radicación</button></div>' +
            '<div class="rt-tabla-caja"><table class="v2-tabla v2-tabla-densa"><thead><tr><th scope="col"><span class="v2-oculto">Marcar</span></th>' +
            '<th scope="col">Factura</th><th scope="col">Entidad</th><th scope="col">Cómo se radica</th><th scope="col">Glosa</th>' +
            '<th scope="col" class="num">Valor glosado</th><th scope="col">Escrito del</th></tr></thead><tbody>' +
            t.enviar
              .map(function (g) {
                return '<tr><td><input type="checkbox" class="rt-sel" value="' + g.glosa_id + '" aria-label="Enviar la factura ' + esc(g.factura) + '"></td>' +
                  '<td>' + factura(g) + '</td><td>' + esc(g.eps) + '</td>' +
                  '<td>' + (g.automatizable ? V2.etiqueta('Robot', 'verde') : V2.etiqueta('A mano', 'ambar')) + '</td>' +
                  '<td>' + esc(g.codigo_glosa || '—') + '</td><td class="num">' + V2.cop(g.valor_objetado) + '</td>' +
                  '<td>' + esc(V2.fechaHora(g.dictamen_del)) + '</td></tr>';
              })
              .join('') +
            '</tbody></table></div>' +
            (d.resumen.listas_para_enviar > t.enviar.length ? '<p class="v2-tenue">Se muestran las ' + V2.num(t.enviar.length) + ' más recientes.</p>' : '') +
            '<p class="v2-tenue">Por entidad: ' + Object.keys(porPortal).map(function (k) { return esc(k.replace(/_/g, ' ')) + ' ' + V2.num(porPortal[k]); }).join(' · ') + '</p>' +
            '<div id="rt-resultado" aria-live="polite"></div>')
      );
    }
    var conCola = d.robots.filter(function (r) { return r.en_cola_suyas > 0; });
    if (conCola.length) {
      partes.push(
        tarea(++n, 'cola', 'En la cola, esperando al robot: ' + V2.num(d.resumen.en_cola),
          'Pida al robot que las radique. Primero una de piloto: revísela en el portal y después pida las demás. ' +
            (d.servicio.estado === 'DESCONECTADO' ? 'Si el servicio está sin conexión, el pedido queda en turno y nada se pierde.' : ''),
          conCola
            .map(function (r) {
              return (
                '<div class="rt-robot"><b>' + esc(r.nombre) + '</b> · ' + V2.num(r.en_cola_suyas) + ' en la cola · ' + etiquetaDe(r.estado) +
                '<div class="rt-barra">' +
                '<button type="button" class="btn-primary" data-piloto="' + esc(r.portal) + '"' + (r.puede_radicar ? '' : ' disabled') + '>Radicar 1 de piloto</button>' +
                '<label class="rt-ok"><input type="checkbox" data-ok="' + esc(r.portal) + '"> Ya revisé en el portal que la de piloto quedó bien</label>' +
                '<button type="button" class="btn-secondary" data-todas="' + esc(r.portal) + '" data-n="' + r.en_cola_suyas + '"' + (r.puede_radicar ? '' : ' disabled') + '>Radicar las ' + V2.num(r.en_cola_suyas) + '</button>' +
                '</div>' + (r.corriendo_suya ? '<p class="v2-tenue">El robot ya está radicando lo suyo.</p>' : '') + '</div>'
              );
            })
            .join('') +
            '<details class="rt-cuales"><summary>Ver cuáles están en la cola (' + V2.num(t.en_cola.length) + ')</summary>' +
            tablaLibro(t.en_cola, ['Estado', function (x) { return esc(x.estado_en_claro); }], function () { return ''; }) +
            '</details>')
      );
    }
    partes.push(
      tarea(++n, 'excel', '¿Sus respuestas están en un Excel?',
        'Si las respuestas de COOSALUD o del Dispensario están en el Excel consolidado, súbalo en «Robots en portales», en «Subir Excel de respuestas al portal». ' +
          'Ahí también se hace primero el piloto de una factura. El motor solo deja subir sus facturas.',
        '<a class="btn-secondary" href="#/radicar">Ir a subir el Excel</a>')
    );
    var pendiente = t.revisar_en_portal.length + t.corregir.length + t.radicar_a_mano.length + t.enviar.length + conCola.length;
    return (
      (pendiente
        ? ''
        : V2.vacio('Todo al día', d.quien.solo_lo_suyo
            ? 'No tiene respuestas por radicar en sus facturas asignadas. Si le falta alguna, revise en «Mis glosas» que esté asignada a usted.'
            : 'No hay respuestas por radicar.')) +
      partes.join('')
    );
  }

  // ── 3. Lo ya radicado ───────────────────────────────────────────────
  function historialHtml(d) {
    var h = d.historial;
    return (
      '<section class="v2-caja"><h2 class="v2-seccion-titulo">Lo ya radicado</h2>' +
      (h.radicadas.length
        ? '<div class="rt-tabla-caja"><table class="v2-tabla v2-tabla-densa"><thead><tr><th scope="col">Factura</th><th scope="col">Entidad</th>' +
          '<th scope="col">N.° de radicado</th><th scope="col">Radicada el</th></tr></thead><tbody>' +
          h.radicadas
            .map(function (x) {
              return '<tr><td>' + factura(x) + '</td><td>' + esc(x.eps) + '</td><td>' + esc(x.radicado_numero || '—') + '</td><td>' + esc(V2.fechaHora(x.radicado_en)) + '</td></tr>';
            })
            .join('') + '</tbody></table></div>'
        : '<p class="v2-tenue">Todavía no hay respuestas radicadas desde el libro de radicación.</p>') +
      (h.lotes.length
        ? '<h3 class="rt-sub">Excel de respuestas subidos</h3><div class="rt-tabla-caja"><table class="v2-tabla v2-tabla-densa"><thead><tr><th scope="col">Archivo</th>' +
          '<th scope="col">Entidad</th><th scope="col">Estado</th><th scope="col" class="num">Facturas</th><th scope="col">Subido</th></tr></thead><tbody>' +
          h.lotes
            .map(function (l) {
              return '<tr><td>' + esc(l.archivo) + (l.piloto ? ' <span class="v2-tenue">(piloto: ' + esc(l.piloto) + ')</span>' : '') + '</td><td>' + esc(l.pagador) +
                '</td><td>' + esc(String(l.estado || '').toLowerCase().replace(/_/g, ' ')) + '</td><td class="num">' + V2.num(l.facturas) + '</td><td>' + esc(V2.fechaHora(l.subido_en)) + '</td></tr>';
            })
            .join('') + '</tbody></table></div>'
        : '') +
      '</section>'
    );
  }

  function pintar(cont, cuerpo, d) {
    var r = d.resumen;
    cuerpo.innerHTML =
      '<p class="rt-quien">' +
      (d.quien.solo_lo_suyo
        ? 'Aquí están solo las facturas que el libro de recepción le asignó a usted: <b>' + V2.num(r.facturas_asignadas) + '</b>.'
        : 'Está viendo todas las facturas (<b>' + V2.num(r.facturas_asignadas) + '</b>).') +
      '</p>' +
      '<div class="rt-cifras">' +
      cifra('Por mirar en el portal', r.por_revisar, r.por_revisar ? 'rojo' : '') +
      cifra('No se pudieron radicar', r.con_error, r.con_error ? 'rojo' : '') +
      cifra('Para radicar a mano', r.a_mano, r.a_mano ? 'ambar' : '') +
      cifra('Listas para enviar', r.listas_para_enviar, '') +
      cifra('En la cola del robot', r.en_cola, '') +
      cifra('Radicadas', r.radicadas, 'verde') +
      '</div>' +
      servicioHtml(d) +
      tareasHtml(d) +
      historialHtml(d) +
      '<p class="v2-tenue fx-nota">Actualizado ' + esc(V2.fechaHora(d.generado_en)) + '. La pantalla se pone al día sola mientras el robot trabaja.</p>';
    conectar(cont, cuerpo, d);
  }

  function cifra(texto, valor, tono) {
    return '<div class="rt-cifra' + (tono ? ' rt-tono-' + tono : '') + '"><b>' + V2.num(valor) + '</b><span>' + esc(texto) + '</span></div>';
  }

  // ── Las acciones (las rutas de siempre) ─────────────────────────────
  function conectar(cont, cuerpo, d) {
    function recargar() {
      cargar(cont, true);
    }
    cuerpo.querySelectorAll('[data-si]').forEach(function (b) {
      b.onclick = function () {
        pedirRadicado('¿Quedó radicada?', 'Usted miró el portal y la respuesta SÍ está allá. Escriba el número de radicado que muestra el portal.', function (numero) {
          verificar(b, +b.getAttribute('data-si'), true, numero, recargar);
        });
      };
    });
    cuerpo.querySelectorAll('[data-no]').forEach(function (b) {
      b.onclick = function () {
        if (!window.confirm('Usted miró el portal y la respuesta NO está. Vuelve a la cola para que el robot la intente otra vez.\n\n¿Confirma?')) return;
        verificar(b, +b.getAttribute('data-no'), false, '', recargar);
      };
    });
    cuerpo.querySelectorAll('[data-mano]').forEach(function (b) {
      b.onclick = function () {
        pedirRadicado('Ya la radiqué a mano', 'Escriba el número de radicado que le dio la entidad (portal, correo o sello).', function (numero) {
          verificar(b, +b.getAttribute('data-mano'), true, numero, recargar);
        });
      };
    });
    cuerpo.querySelectorAll('[data-reenviar]').forEach(function (b) {
      b.onclick = function () {
        enviar(b, [+b.getAttribute('data-reenviar')], recargar);
      };
    });
    var sel = cuerpo.querySelectorAll('.rt-sel');
    var botonEnviar = cuerpo.querySelector('#rt-enviar');
    function contar() {
      var n = cuerpo.querySelectorAll('.rt-sel:checked').length;
      botonEnviar.textContent = n ? 'Enviar ' + V2.num(n) + ' a radicación' : 'Enviar a radicación';
      botonEnviar.disabled = !n;
    }
    sel.forEach(function (c) {
      c.onchange = contar;
    });
    var marcar = cuerpo.querySelector('#rt-marcar');
    if (marcar) {
      marcar.onclick = function () {
        var todas = Array.prototype.every.call(sel, function (c) { return c.checked; });
        sel.forEach(function (c) { c.checked = !todas; });
        marcar.textContent = todas ? 'Marcar todas' : 'Desmarcar';
        contar();
      };
    }
    if (botonEnviar) {
      botonEnviar.onclick = function () {
        var ids = Array.prototype.map.call(cuerpo.querySelectorAll('.rt-sel:checked'), function (c) { return +c.value; });
        if (!ids.length) return;
        if (!window.confirm('¿Enviar ' + ids.length + ' respuesta(s) a radicación?\n\nConfirme que NINGUNA se radicó ya a mano en el portal: radicar dos veces le hace daño al hospital.\n\nTodavía no se sube nada: el robot radica cuando usted se lo pida, primero una de piloto.')) return;
        enviar(botonEnviar, ids, recargar, cuerpo.querySelector('#rt-resultado'), d);
      };
    }
    cuerpo.querySelectorAll('[data-piloto]').forEach(function (b) {
      b.onclick = function () {
        var r = robotDe(d, b.getAttribute('data-piloto'));
        if (!window.confirm('Radicar UNA respuesta de piloto en ' + r.nombre + '.\n\nEl robot entra al portal, la radica y se detiene. Después usted la revisa en el portal antes de pedir las demás.\n\n¿Seguir?')) return;
        lanzar(b, r, { limite: '1' }, d, recargar);
      };
    });
    cuerpo.querySelectorAll('[data-todas]').forEach(function (b) {
      b.onclick = function () {
        var r = robotDe(d, b.getAttribute('data-todas'));
        var ok = cuerpo.querySelector('[data-ok="' + r.portal + '"]');
        if (!ok || !ok.checked) {
          V2.aviso('Primero el piloto: marque la casilla solo después de revisar en el portal que la de piloto quedó bien.', 'aviso');
          return;
        }
        var n = +b.getAttribute('data-n');
        if (!window.confirm('¿Radicar hasta ' + n + ' respuesta(s) en ' + r.nombre + '?\n\nEl robot entra al portal y radica cada una, guardando el comprobante.')) return;
        lanzar(b, r, { limite: String(n), piloto_ok: '1' }, d, recargar);
      };
    });
  }

  function robotDe(d, portal) {
    return d.robots.filter(function (r) { return r.portal === portal; })[0];
  }

  function pedirRadicado(titulo, texto, alAceptar) {
    var v = V2.ventana(titulo,
      '<p>' + esc(texto) + '</p><label class="rt-campo">N.° de radicado <input type="text" id="rt-radicado" maxlength="120" autocomplete="off"></label>' +
      '<p class="v2-tenue">Si no lo tiene a la vista, puede dejarlo vacío: queda «verificado a mano», con su nombre y la hora.</p>' +
      '<div class="rt-barra"><button type="button" class="btn-primary" id="rt-aceptar">Confirmar</button></div>');
    v.cuerpo.querySelector('#rt-aceptar').onclick = function () {
      var numero = v.cuerpo.querySelector('#rt-radicado').value.trim();
      v.cerrar();
      alAceptar(numero);
    };
  }

  function verificar(boton, id, quedo, numero, despues) {
    boton.disabled = true;
    api('/radicacion/' + id + '/verificar', { method: 'POST', body: { quedo_radicada: quedo, radicado_numero: numero } })
      .then(function () {
        V2.aviso(quedo ? 'Quedó como radicada en la entidad.' : 'Volvió a la cola para intentarlo otra vez.', 'exito');
        despues();
      })
      .catch(function (e) {
        boton.disabled = false;
        V2.aviso(e.message, 'error');
      });
  }

  function enviar(boton, ids, despues, caja, d) {
    boton.disabled = true;
    api('/radicacion/encolar', { method: 'POST', body: { glosa_ids: ids } })
      .then(function (r) {
        var rech = r.rechazadas || [];
        var texto = V2.num(r.encoladas || 0) + ' para el robot · ' + V2.num(r.humano_requerido || 0) + ' para radicar a mano' +
          (r.ya_estaban ? ' · ' + V2.num(r.ya_estaban) + ' ya estaban en la cola' : '') +
          (rech.length ? ' · ' + V2.num(rech.length) + ' no se pudieron enviar' : '');
        V2.aviso(texto, rech.length ? 'aviso' : 'exito');
        if (caja && rech.length) {
          var porId = {};
          ((d && d.tareas.enviar) || []).forEach(function (g) { porId[g.glosa_id] = g; });
          caja.innerHTML = '<div class="rt-rechazos"><b>Estas no se pudieron enviar, y por qué:</b><ul>' +
            rech.map(function (x) {
              var g = porId[x.glosa_id] || {};
              return '<li>' + esc(g.factura || ('#' + x.glosa_id)) + ': ' + esc(x.motivo) + ' <a href="#/bandeja?glosa=' + x.glosa_id + '">Abrir la glosa</a></li>';
            }).join('') + '</ul></div>';
          setTimeout(despues, 8000);
          return;
        }
        despues();
      })
      .catch(function (e) {
        boton.disabled = false;
        V2.aviso(e.message, 'error');
      });
  }

  function lanzar(boton, r, parametros, d, despues) {
    boton.disabled = true;
    api('/bots/' + encodeURIComponent(r.bot_id) + '/ejecutar', { method: 'POST', body: { parametros: parametros } })
      .then(function () {
        V2.aviso(d.servicio.estado === 'DESCONECTADO'
          ? 'Su pedido quedó en turno. ' + 'El servicio está sin conexión: empieza solo cuando vuelva, sin que tenga que hacer nada más.'
          : 'El robot lo toma en segundos. El avance se ve aquí.', d.servicio.estado === 'DESCONECTADO' ? 'aviso' : 'exito', 9000);
        despues();
      })
      .catch(function (e) {
        boton.disabled = false;
        V2.aviso(e.message, 'error');
      });
  }

  V2.pantalla('radicar-tareas', { titulo: 'Radicar respuestas a glosas', mostrar: mostrar });
})();
