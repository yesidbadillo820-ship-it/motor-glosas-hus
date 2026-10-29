/* ═══════════════════════════════════════════════════════════════════
   /v2 — INICIO (29-10-2026, etapa 1 del plan)

   Tarjetas con cifras de verdad, cada una con su fuente al pasar el ratón
   (mandamiento 10). Nada de «porcentaje de éxito» de las maquetas: nadie lo
   mide (plan, sección 6).
   · Lo que vence: GET /alertas/vencimientos, con los días hábiles contados
     hoy (motor_vencimientos). El VIEWER no lo ve (AUDITOR o más).
   · Lo glosado en glosas abiertas: GET /glosas/stats/dashboard-completo
     (kpis_globales: abiertas y valor_pendiente, la suma del valor objetado de
     las que no están aceptadas, levantadas, archivadas ni conciliadas).
   · Lo suyo: GET /mi-dia/tablero (por responder, por revisar, por radicar).
   · Las mesas de esta semana: GET /agenda-conciliaciones (etapa 2).
   ═══════════════════════════════════════════════════════════════════ */
(function () {
  'use strict';
  var esc = V2.esc;

  function lunesDe(d) {
    var x = new Date(d.getFullYear(), d.getMonth(), d.getDate());
    var dia = (x.getDay() + 6) % 7; // lunes = 0
    x.setDate(x.getDate() - dia);
    return x;
  }

  function mostrar(cont) {
    cont.innerHTML =
      V2.cabeza(
        'Inicio',
        'Lo que vence, lo que tiene a cargo y las mesas de conciliación de esta semana. ' +
          'Pase el ratón por una cifra para ver de dónde sale.',
        '<a class="btn-primary" href="#/bandeja">Abrir la bandeja</a>'
      ) +
      '<div class="stat-grid" id="ini-tarjetas">' + V2.cargando('Leyendo las cifras…') + '</div>' +
      '<div class="v2-cal-lado" style="margin-top:18px">' +
      '<section><h2 class="v2-seccion-titulo">Lo más urgente</h2><div id="ini-urgente">' + V2.cargando() + '</div></section>' +
      '<section><h2 class="v2-seccion-titulo">Mesas de conciliación de esta semana</h2><div id="ini-mesas">' + V2.cargando() + '</div></section>' +
      '</div>';
    cargar(cont);
  }

  function cargar(cont) {
    var tarjetas = cont.querySelector('#ini-tarjetas');
    var hoy = new Date();
    var lunes = lunesDe(hoy);
    var domingo = new Date(lunes);
    domingo.setDate(lunes.getDate() + 6);

    var pedidos = [
      api('/alertas/vencimientos').catch(function (e) {
        return { _error: e };
      }),
      api('/glosas/stats/dashboard-completo').catch(function (e) {
        return { _error: e };
      }),
      api('/mi-dia/tablero?por_columna=5').catch(function (e) {
        return { _error: e };
      }),
      api('/agenda-conciliaciones?desde=' + V2.isoDe(lunes) + '&hasta=' + V2.isoDe(domingo)).catch(function (e) {
        return { _error: e };
      }),
    ];
    Promise.all(pedidos).then(function (r) {
      var venc = r[0], tablero = r[1], midia = r[2], agenda = r[3];
      var html = '';
      if (venc._error) {
        html += V2.tarjeta({
          etiqueta: 'Vencimientos',
          valor: '—',
          nota: esc(venc._error.estado === 403 ? 'Su rol no ve los vencimientos.' : venc._error.message),
          tono: 'gris',
        });
      } else {
        var c = venc.conteos || {};
        html += V2.tarjeta({
          etiqueta: 'Vencidas',
          valor: V2.num(c.VENCIDA),
          nota: 'Glosas abiertas con el plazo ya cumplido.',
          tono: c.VENCIDA ? 'rojo' : 'verde',
          fuente: 'GET /alertas/vencimientos · días hábiles contados hoy',
          enlace: '#/plazos',
          textoEnlace: 'Ver plazos',
        });
        html += V2.tarjeta({
          etiqueta: 'Vencen en 2 días hábiles o menos',
          valor: V2.num(c.CRITICA),
          nota: 'Hay que contestarlas ya.',
          tono: c.CRITICA ? 'ambar' : 'verde',
          fuente: 'GET /alertas/vencimientos · nivel CRÍTICA (umbral ' + esc((venc.umbrales || {}).critica) + ' días)',
        });
        html += V2.tarjeta({
          etiqueta: 'En riesgo (hasta ' + esc((venc.umbrales || {}).preventivo || 10) + ' días)',
          valor: V2.num(venc.total_en_riesgo),
          nota: V2.cop(venc.valor_en_riesgo) + ' objetados.',
          fuente: 'GET /alertas/vencimientos · suma del valor objetado de las glosas en riesgo',
        });
      }
      if (!tablero._error && tablero.kpis_globales) {
        var k = tablero.kpis_globales;
        html += V2.tarjeta({
          etiqueta: 'Glosas abiertas',
          valor: V2.num(k.abiertas),
          nota: V2.cop(k.valor_pendiente) + ' glosados en ellas.',
          fuente:
            'GET /glosas/stats/dashboard-completo · suma del valor objetado de las glosas que no están ' +
            'aceptadas, levantadas, archivadas ni conciliadas',
          tono: 'gris',
        });
      }
      if (!midia._error) {
        var porHacer =
          ((midia.responder || {}).cantidad || 0) + ((midia.revisar || {}).cantidad || 0) + ((midia.radicar || {}).cantidad || 0);
        html += V2.tarjeta({
          etiqueta: 'A su cargo',
          valor: V2.num(porHacer),
          nota:
            V2.num((midia.responder || {}).cantidad) + ' por responder · ' + V2.num((midia.revisar || {}).cantidad) +
            ' por revisar · ' + V2.num((midia.radicar || {}).cantidad) + ' por radicar',
          fuente: 'GET /mi-dia/tablero · sus glosas abiertas (o las de su equipo)',
          enlace: '#/bandeja',
          textoEnlace: 'Ir a la bandeja',
        });
      }
      var mesas = (!agenda._error && agenda.mesas) || [];
      var vivas = mesas.filter(function (m) {
        return m.estado !== 'CANCELADA';
      });
      html += V2.tarjeta({
        etiqueta: 'Mesas de conciliación esta semana',
        valor: agenda._error ? '—' : V2.num(vivas.length),
        nota: agenda._error ? esc(agenda._error.message) : 'Del ' + V2.fechaDia(V2.isoDe(lunes)) + ' al ' + V2.fechaDia(V2.isoDe(domingo)) + '.',
        fuente: 'GET /agenda-conciliaciones · el calendario de conciliaciones',
        enlace: '#/calendario',
        textoEnlace: 'Abrir el calendario',
      });
      tarjetas.innerHTML = html;

      pintarUrgente(cont.querySelector('#ini-urgente'), venc);
      pintarMesas(cont.querySelector('#ini-mesas'), agenda, vivas);
    });
  }

  function pintarUrgente(caja, venc) {
    if (venc._error) {
      caja.innerHTML = V2.vacio('Sin vencimientos para su rol', esc(venc._error.message));
      return;
    }
    var filas = (venc.glosas || []).slice(0, 10);
    if (!filas.length) {
      caja.innerHTML = V2.vacio('Nada en riesgo', 'Ninguna glosa abierta vence en los próximos días.');
      return;
    }
    var tono = { VENCIDA: 'rojo', CRITICA: 'ambar', ALTA: 'ambar', PREVENTIVO: 'azul' };
    var nombre = { VENCIDA: 'Vencida', CRITICA: 'Crítica', ALTA: 'Alta', PREVENTIVO: 'Preventiva' };
    caja.innerHTML =
      '<div class="tbl-wrap"><table class="v2-tabla"><thead><tr><th>Factura</th><th>Entidad</th><th>Código</th>' +
      '<th class="v2-num">Objetado</th><th>Días</th><th>Responsable</th></tr></thead><tbody>' +
      filas
        .map(function (g) {
          return (
            '<tr class="v2-fila-clic" data-glosa="' + esc(g.id) + '" tabindex="0">' +
            '<td class="v2-mono">' + esc(g.factura) + '</td><td>' + esc(g.eps) + '</td><td>' + esc(g.codigo_glosa || '—') + '</td>' +
            '<td class="v2-num">' + V2.cop(g.valor_objetado) + '</td>' +
            '<td>' + V2.etiqueta((nombre[g.urgencia] || g.urgencia) + ' · ' + g.dias_restantes, tono[g.urgencia] || 'gris') + '</td>' +
            '<td>' + esc(g.responsable || g.gestor || 'Sin asignar') + '</td></tr>'
          );
        })
        .join('') +
      '</tbody></table></div>';
    caja.querySelectorAll('tr[data-glosa]').forEach(function (tr) {
      function abrir() {
        V2.ir('#/bandeja?glosa=' + encodeURIComponent(tr.getAttribute('data-glosa')));
      }
      tr.onclick = abrir;
      tr.onkeydown = function (e) {
        if (e.key === 'Enter') abrir();
      };
    });
  }

  function pintarMesas(caja, agenda, vivas) {
    if (agenda._error) {
      V2.error(caja, agenda._error);
      return;
    }
    if (!vivas.length) {
      caja.innerHTML = V2.vacio(
        'No hay mesas esta semana',
        'Cuando salga una conciliación, anótela en el <a href="#/calendario">calendario</a> con su enlace.'
      );
      return;
    }
    caja.innerHTML =
      '<ul class="v2-lista-simple">' +
      vivas
        .map(function (m) {
          var enlace = V2.enlaceSeguro(m.enlace);
          return (
            '<li><b>' + V2.fechaDia(m.fecha) + (m.hora_inicio ? ' ' + esc(m.hora_inicio) : '') + '</b> ' +
            '<span>' + esc(m.entidad) + '</span> ' + V2.etiqueta(m.tipo_nombre || 'Sin tipo', 'azul') +
            (enlace ? ' <a class="btn-secondary btn-sm" href="' + esc(enlace) + '" target="_blank" rel="noopener noreferrer">Entrar a la reunión</a>' : '') +
            '</li>'
          );
        })
        .join('') +
      '</ul>';
  }

  var api = V2.api;
  V2.pantalla('inicio', { titulo: 'Inicio', mostrar: mostrar });
})();
