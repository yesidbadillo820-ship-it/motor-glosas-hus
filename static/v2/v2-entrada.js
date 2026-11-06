/* Subir Excel (la entrada única) y el Buzón — 06-11-2026.

   Yesid, 06-11-2026: «EL AUDITOR SUBE EL EXCEL. EL MOTOR HACE EL TRABAJO. EL
   BUZÓN ME ENTREGA LOS PROBLEMAS. YO DECIDO QUÉ REQUIERE AUTORIZACIÓN Y QUÉ
   MEJORA IMPLEMENTAR.» Y: «No quiero más pantallas saturadas de botones».

   #/entrada  — se sube el libro GLOSAS_Y_DEVOLUCIONES de Cartera
                (POST /entrada-unica/procesos). El motor lo revisa aparte y la
                pantalla pregunta cómo va (GET /entrada-unica/procesos/{id}),
                diciendo que sigue vivo. Al terminar: lo que encontró, por
                entidad y por incidencia, lo que sigue y el historial.
                «Importar a la bandeja» es una autorización: usa la importación
                de recepción de siempre (POST /glosas/importar-recepcion), que
                pone a la IA a responder y manda correos, y queda anotado quién
                la autorizó (POST …/decisiones).
   #/buzon    — la coordinación: las incidencias agrupadas por causa raíz,
                qué las arregla (el archivo, una persona o el código), y su
                seguimiento hasta VERIFICADA (GET/PUT /buzon, POST
                /buzon/{id}/tarea).

   Lógica: app/services/entrada_unica.py, procesos_entrada.py y buzon.py. */
(function () {
  'use strict';
  var esc = V2.esc;
  var api = V2.api;

  var QUIEN = { ARCHIVO: 'El archivo', HUMANA: 'Una persona', CODIGO: 'El motor (código)' };
  var TONO_GRAVEDAD = { ALTA: 'rojo', MEDIA: 'ambar', BAJA: 'gris' };
  var TONO_CATEGORIA = { ARCHIVO: 'azul', HUMANA: 'morado', CODIGO: 'teal' };
  var NOMBRE_ESTADO = {
    EN_CURSO: 'Revisando',
    TERMINADO: 'Terminado',
    ERROR: 'Con error',
    INTERRUMPIDO: 'Interrumpido',
    ABIERTA: 'Abierta',
    EN_REVISION: 'En revisión',
    RESUELTA: 'Resuelta',
    DESCARTADA: 'Descartada',
    VERIFICADA: 'Verificada',
  };
  var TONO_ESTADO = {
    EN_CURSO: 'azul',
    TERMINADO: 'verde',
    ERROR: 'rojo',
    INTERRUMPIDO: 'ambar',
    ABIERTA: 'rojo',
    EN_REVISION: 'ambar',
    RESUELTA: 'azul',
    DESCARTADA: 'gris',
    VERIFICADA: 'verde',
  };
  var CANAL = {
    ROBOT: 'Robot en el portal',
    CORREO: 'Correo',
    PORTAL: 'Portal, a mano',
    PERSONA: 'Portal, a mano',
    FISICO: 'Físico',
    SIN_DEFINIR: 'Sin definir',
  };
  // El archivo que se subió, mientras la pantalla siga abierta: con él se hace
  // «Importar a la bandeja» sin volver a escogerlo.
  var subido = { proceso: null, archivo: null };
  var sondeo = null;

  function tag(texto, tono) {
    return '<span class="v2-tag v2-tag-' + (tono || 'gris') + '">' + esc(texto) + '</span>';
  }
  function estadoTag(e) {
    return tag(NOMBRE_ESTADO[e] || e || '—', TONO_ESTADO[e]);
  }
  function fechaHora(iso) {
    return iso ? V2.fechaHora(iso) : '—';
  }
  function tamano(bytes) {
    if (!bytes) return '';
    return bytes > 1048576 ? (bytes / 1048576).toFixed(1).replace('.', ',') + ' MB' : Math.round(bytes / 1024) + ' KB';
  }

  // ── Subir Excel ─────────────────────────────────────────────────────

  function mostrarEntrada(cont, params) {
    detenerSondeo();
    if (!V2.puedeEditar()) {
      cont.innerHTML =
        V2.cabeza('Subir Excel', '', '', 'Entrada única') +
        V2.vacio('Esta pantalla es para quien trabaja las glosas', 'Su usuario es de consulta: puede ver la bandeja y los informes.');
      return;
    }
    cont.innerHTML =
      V2.cabeza(
        'Subir Excel',
        'Suba el libro <b>GLOSAS_Y_DEVOLUCIONES</b> que manda Cartera. El motor lo revisa solo: reconoce las hojas, cruza la ' +
          'lista de Cartera con los conceptos de DGH, revisa los plazos y los valores, le dice qué encontró y qué sigue, y deja los ' +
          'problemas en el buzón. <b>No envía nada ni carga nada sin su autorización.</b>',
        V2.esCoordinacion() ? '<a class="btn-secondary" href="#/buzon">Ver el buzón</a>' : '',
        'Entrada única'
      ) +
      '<section class="v2-caja eu-carga" aria-labelledby="eu-carga-t"><h2 class="v2-seccion-titulo" id="eu-carga-t">El libro de Cartera</h2>' +
      '<label class="eu-zona" for="eu-archivo" id="eu-zona">' +
      '<span class="eu-zona-ico" data-icono="subir" aria-hidden="true"></span>' +
      '<span class="eu-zona-t">Arrastre aquí el libro, o haga clic para escogerlo</span>' +
      '<span class="eu-zona-p">Excel (.xlsx), como lo manda Cartera: hojas INICIAL, RATIFICADA, DEVOLUCIONES, I, R y D.</span>' +
      '<input type="file" id="eu-archivo" accept=".xlsx,.xlsm" class="eu-oculto"/></label>' +
      '<div id="eu-avance" aria-live="polite"></div></section>' +
      '<div id="eu-resultado"></div>' +
      '<section class="v2-caja eu-bloque" aria-labelledby="eu-hist-t"><h2 class="v2-seccion-titulo" id="eu-hist-t">Procesos anteriores</h2>' +
      '<div id="eu-procesos">' + V2.cargando('Buscando los procesos…') + '</div></section>';
    V2.pintarIconos(cont);
    var zona = cont.querySelector('#eu-zona');
    var input = cont.querySelector('#eu-archivo');
    input.onchange = function () {
      if (input.files && input.files[0]) subir(cont, input.files[0]);
      input.value = '';
    };
    ['dragenter', 'dragover'].forEach(function (ev) {
      zona.addEventListener(ev, function (e) {
        e.preventDefault();
        zona.classList.add('eu-zona-encima');
      });
    });
    ['dragleave', 'drop'].forEach(function (ev) {
      zona.addEventListener(ev, function (e) {
        e.preventDefault();
        zona.classList.remove('eu-zona-encima');
      });
    });
    zona.addEventListener('drop', function (e) {
      var f = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0];
      if (f) subir(cont, f);
    });
    cargarProcesos(cont);
    var id = params && params.get('proceso');
    if (id) seguir(cont, Number(id));
  }

  function subir(cont, archivo) {
    var avance = cont.querySelector('#eu-avance');
    if (!/\.(xlsx|xlsm)$/i.test(archivo.name)) {
      avance.innerHTML = '<div class="v2-estado v2-estado-error" role="alert">«' + esc(archivo.name) +
        '» no es un Excel (.xlsx). Suba el libro como lo manda Cartera.</div>';
      return;
    }
    avance.innerHTML = V2.cargando('Subiendo «' + archivo.name + '» (' + tamano(archivo.size) + ')…');
    var fd = new FormData();
    fd.append('archivo', archivo);
    api('/entrada-unica/procesos', { method: 'POST', body: fd })
      .then(function (p) {
        subido = { proceso: p.id, archivo: archivo };
        history.replaceState(null, '', '#/entrada?proceso=' + p.id);
        seguir(cont, p.id);
      })
      .catch(function (e) {
        avance.innerHTML = '<div class="v2-estado v2-estado-error" role="alert"><b>No se pudo subir.</b> ' + esc(e.message) + '</div>';
      });
  }

  function detenerSondeo() {
    if (sondeo) clearTimeout(sondeo);
    sondeo = null;
  }

  // Pregunta cómo va cada 1,5 s y dice cuánto lleva (mandamiento 6: un bot que
  // tarda avisa que sigue vivo).
  function seguir(cont, id) {
    detenerSondeo();
    var avance = cont.querySelector('#eu-avance');
    var desde = Date.now();
    function una() {
      if (!document.body.contains(avance)) return detenerSondeo();
      api('/entrada-unica/procesos/' + id)
        .then(function (d) {
          if (d.estado === 'EN_CURSO') {
            var s = Math.round((Date.now() - desde) / 1000);
            avance.innerHTML = V2.cargando(
              'Revisando el libro (proceso ' + d.codigo + ', ' + s + ' s). ' + (d.paso_actual || '') + ' Puede seguir trabajando: el resultado queda guardado.'
            );
            sondeo = setTimeout(una, 1500);
            return;
          }
          avance.innerHTML = '';
          pintarResultado(cont, d);
          cargarProcesos(cont);
          V2.actualizarInsignias && V2.actualizarInsignias();
        })
        .catch(function (e) {
          V2.error(avance, e, function () {
            seguir(cont, id);
          });
        });
    }
    una();
  }

  function cargarProcesos(cont) {
    var caja = cont.querySelector('#eu-procesos');
    if (!caja) return;
    api('/entrada-unica/procesos?limite=15')
      .then(function (r) {
        var lista = r.procesos || [];
        if (!lista.length) {
          caja.innerHTML = V2.vacio('Todavía no se ha subido ningún libro', 'El primero que suba queda aquí, con su resultado y su historial.');
          return;
        }
        caja.innerHTML =
          '<div class="tbl-wrap"><table class="v2-tabla v2-tabla-densa"><thead><tr>' +
          '<th>Proceso</th><th>Archivo</th><th>Subido por</th><th>Fecha</th><th>Estado</th><th class="num">Facturas</th><th class="num">Incidencias</th>' +
          '</tr></thead><tbody>' +
          lista
            .map(function (p) {
              var r = p.resumen || {};
              return (
                '<tr class="v2-fila-clic" data-proceso="' + p.id + '" tabindex="0" title="Ver el resultado">' +
                '<td><span class="v2-codigo">' + esc(p.codigo) + '</span></td>' +
                '<td>' + esc(p.archivo_nombre) + '</td>' +
                '<td>' + esc(p.usuario_nombre || p.usuario_email) + '</td>' +
                '<td>' + esc(fechaHora(p.creado_en)) + '</td>' +
                '<td>' + estadoTag(p.estado) + '</td>' +
                '<td class="num">' + (r.facturas == null ? '—' : V2.num(r.facturas)) + '</td>' +
                '<td class="num">' + V2.num(p.incidencias || 0) + '</td></tr>'
              );
            })
            .join('') +
          '</tbody></table></div>';
        caja.querySelectorAll('[data-proceso]').forEach(function (tr) {
          var abrir = function () {
            var id = Number(tr.getAttribute('data-proceso'));
            history.replaceState(null, '', '#/entrada?proceso=' + id);
            seguir(cont, id);
            cont.querySelector('#eu-resultado').scrollIntoView({ behavior: 'smooth', block: 'start' });
          };
          tr.onclick = abrir;
          tr.onkeydown = function (e) {
            if (e.key === 'Enter') abrir();
          };
        });
      })
      .catch(function (e) {
        V2.error(caja, e, function () {
          cargarProcesos(cont);
        });
      });
  }

  function pasosHtml(d) {
    var hechos = {};
    (d.historial || []).forEach(function (e) {
      hechos[e.accion] = true;
    });
    var r = d.resultado || {};
    var pasos = [
      { t: 'Recibido', ok: hechos.RECIBIDO, d: tamano(d.archivo_bytes) },
      { t: 'Reconocido', ok: hechos.PASO, d: r.tipo_archivo === 'LIBRO_CARTERA' ? 'Libro de Cartera' : r.tipo_archivo || '' },
      { t: 'Revisado', ok: hechos.REGLAS, d: (r.reglas_aplicadas || []).filter(function (x) { return x.corrio; }).length + ' reglas' },
      { t: 'Al buzón', ok: hechos.INCIDENCIAS, d: (r.incidencias || []).length + ' incidencias' },
      { t: 'Reporte', ok: d.estado === 'TERMINADO', d: 'En Excel' },
    ];
    return (
      '<ol class="rd-camino eu-pasos" aria-label="Lo que hizo el motor">' +
      pasos
        .map(function (p) {
          return (
            '<li class="rd-paso ' + (p.ok ? 'rd-azul' : 'rf-paso-luego') + '"><span class="rd-paso-k">' + (p.ok ? '✓ ' : '') + esc(p.t) +
            '</span><small>' + esc(p.d || '') + '</small></li>'
          );
        })
        .join('') +
      '</ol>'
    );
  }

  function pintarResultado(cont, d) {
    var caja = cont.querySelector('#eu-resultado');
    var r = d.resultado || {};
    var res = r.resumen || {};
    var venc = res.vencimientos || {};
    var cabeza =
      '<div class="v2-caja-cabeza"><div class="v2-caja-titulo"><span data-icono="informes" aria-hidden="true"></span><div><h2>' +
      esc(d.codigo) + ' ' + estadoTag(d.estado) + '</h2><p>«' + esc(d.archivo_nombre) + '» · ' + esc(tamano(d.archivo_bytes)) + ' · subido por ' +
      esc(d.usuario_nombre || d.usuario_email) + ' el ' + esc(fechaHora(d.creado_en)) +
      (d.duracion_s != null ? ' · revisado en ' + String(d.duracion_s).replace('.', ',') + ' s' : '') + '</p></div></div>' +
      '<div class="v2-caja-herr">' +
      (d.estado === 'TERMINADO' ? '<button type="button" class="btn-secondary" id="eu-reporte">' + V2.icono('descargar') + ' Reporte en Excel</button>' : '') +
      '</div></div>';
    if (d.estado === 'ERROR' || d.estado === 'INTERRUMPIDO') {
      caja.innerHTML =
        '<section class="v2-caja eu-bloque">' + cabeza + '<div class="v2-caja-cuerpo"><div class="v2-estado v2-estado-error" role="alert">' +
        esc(d.estado === 'INTERRUMPIDO'
          ? 'La revisión se interrumpió (el motor se reinició mientras trabajaba). Vuelva a subir el libro: no se perdió nada más.'
          : d.error || 'La revisión no terminó.') +
        '</div>' + historialHtml(d) + '</div></section>';
      V2.pintarIconos(caja);
      return;
    }
    var falta = (r.falta || []).map(function (f) {
      return '<li><b>' + esc(f.dato) + '.</b> ' + esc(f.porque) + '</li>';
    }).join('');
    var avisos = (r.avisos || []).map(function (a) {
      return '<li>' + esc(a) + '</li>';
    }).join('');
    caja.innerHTML =
      '<section class="v2-caja eu-bloque" aria-label="El resultado del proceso">' + cabeza +
      '<div class="v2-caja-cuerpo">' + pasosHtml(d) +
      (falta ? '<div class="eu-falta" role="alert"><b>Falta un dato para revisar todo:</b><ul>' + falta + '</ul></div>' : '') +
      (r.tipo_archivo === 'LIBRO_CARTERA'
        ? '<div class="stat-grid eu-cifras">' +
          V2.tarjeta({ etiqueta: 'Facturas', valor: V2.num(res.facturas || 0), plata: res.valor_en_la_lista || 0, nota: V2.num(res.glosas_en_la_lista || 0) + ' glosas · ' + V2.num(res.conceptos_de_dgh || 0) + ' conceptos de DGH', icono: 'bandeja', tono: 'azul', fuente: 'la lista de Cartera (INICIAL y RATIFICADA) y las hojas I y R del libro' }) +
          V2.tarjeta({ etiqueta: 'Vencidas', valor: V2.num(venc.vencidas || 0), nota: 'sin trabajar en el motor', icono: 'alerta', tono: (venc.vencidas ? 'rojo' : 'gris'), fuente: 'la columna VENCE de la lista de Cartera, contra la fecha de hoy' }) +
          V2.tarjeta({ etiqueta: 'Vencen hoy', valor: V2.num(venc.vencen_hoy || 0), nota: 'último día hábil', icono: 'reloj', tono: (venc.vencen_hoy ? 'rojo' : 'gris'), fuente: 'la columna VENCE de la lista de Cartera' }) +
          V2.tarjeta({ etiqueta: 'Margen crítico', valor: V2.num(venc.por_vencer || 0), nota: 'a ' + (res.umbral_critico_dias || 3) + ' días hábiles o menos', icono: 'reloj', tono: (venc.por_vencer ? 'ambar' : 'gris'), fuente: 'PN-24: el umbral de la tabla del área' }) +
          V2.tarjeta({ etiqueta: 'Incidencias', valor: V2.num((r.incidencias || []).length), nota: V2.num(r.hallazgos_total || 0) + ' casos, agrupados por causa', icono: 'buzon', tono: 'azul', fuente: 'las reglas de la entrada única (app/services/entrada_unica.py)' }) +
          '</div>'
        : '') +
      (avisos ? '<ul class="eu-avisos v2-tenue">' + avisos + '</ul>' : '') +
      incidenciasHtml(r) + entidadesHtml(r) + accionesHtml(d) + historialHtml(d) +
      '</div></section>';
    V2.pintarIconos(caja);
    var rep = caja.querySelector('#eu-reporte');
    if (rep) {
      rep.onclick = function () {
        rep.disabled = true;
        api('/entrada-unica/procesos/' + d.id + '/reporte', { blob: true })
          .then(function (b) {
            V2.bajar(b.blob, b.nombre || 'REPORTE ' + d.codigo + '.xlsx');
          })
          .catch(function (e) {
            V2.aviso(e.message, 'error');
          })
          .then(function () {
            rep.disabled = false;
          });
      };
    }
    var imp = caja.querySelector('#eu-importar');
    if (imp) {
      imp.onclick = function () {
        importarABandeja(cont, d);
      };
    }
    caja.querySelectorAll('[data-incidencia]').forEach(function (tr) {
      tr.onclick = function () {
        V2.ir('#/buzon?id=' + tr.getAttribute('data-incidencia'));
      };
    });
  }

  function incidenciasHtml(r) {
    var lista = r.incidencias || [];
    if (r.tipo_archivo !== 'LIBRO_CARTERA') return '';
    if (!lista.length) {
      return '<h3 class="eu-sub">Lo que encontró</h3>' + V2.vacio('Ninguna regla encontró problemas', 'Las ' + (r.reglas_aplicadas || []).length + ' reglas corrieron y el libro salió limpio.');
    }
    var coord = V2.esCoordinacion();
    return (
      '<h3 class="eu-sub">Lo que encontró <span class="v2-tenue">— una fila por causa; cada una quedó en el buzón</span></h3>' +
      '<div class="tbl-wrap"><table class="v2-tabla v2-tabla-densa eu-incidencias"><thead><tr>' +
      '<th>Gravedad</th><th>Incidencia</th><th>Quién la arregla</th><th class="num">Casos</th><th>Qué hacer</th><th>En el buzón</th>' +
      '</tr></thead><tbody>' +
      lista
        .map(function (i) {
          return (
            '<tr' + (coord ? ' class="v2-fila-clic" data-incidencia="' + i.id + '" title="Abrirla en el buzón"' : '') + '>' +
            '<td>' + tag(i.gravedad, TONO_GRAVEDAD[i.gravedad]) + '</td>' +
            '<td><b>' + esc(i.titulo) + '</b>' + (i.entidades > 1 ? '<br><span class="v2-tenue">' + V2.num(i.entidades) + ' entidades</span>' : '') + '</td>' +
            '<td>' + tag(QUIEN[i.categoria] || i.categoria, TONO_CATEGORIA[i.categoria]) + '</td>' +
            '<td class="num">' + V2.num(i.ocurrencias) + '</td>' +
            '<td class="eu-texto">' + esc(i.recomendacion) + '</td>' +
            '<td>' + estadoTag(i.estado_en_el_buzon) + '</td></tr>'
          );
        })
        .join('') +
      '</tbody></table></div>'
    );
  }

  function entidadesHtml(r) {
    var lista = r.entidades || [];
    if (!lista.length) return '';
    return (
      '<h3 class="eu-sub">Por entidad: qué hay y qué sigue</h3>' +
      '<div class="tbl-wrap"><table class="v2-tabla v2-tabla-densa"><thead><tr>' +
      '<th>Entidad</th><th class="num">Facturas</th><th class="num">Valor</th><th>Plazos</th><th>Canal</th><th>Responder a la entidad</th>' +
      '</tr></thead><tbody>' +
      lista
        .map(function (e) {
          var c = e.canal || {};
          var sigue = (e.pasos || []).filter(function (p) { return p.paso === 'Responder a la entidad'; })[0];
          var plazos = [];
          if (e.vencidas) plazos.push('<span class="v2-plazo v2-plazo-rojo">' + e.vencidas + ' vencida' + (e.vencidas === 1 ? '' : 's') + '</span>');
          if (e.vencen_hoy) plazos.push('<span class="v2-plazo v2-plazo-rojo">' + e.vencen_hoy + ' hoy</span>');
          if (e.por_vencer) plazos.push('<span class="v2-plazo v2-plazo-ambar">' + e.por_vencer + (e.por_vencer === 1 ? ' crítica' : ' críticas') + '</span>');
          return (
            '<tr><td><b>' + esc(e.entidad) + '</b></td>' +
            '<td class="num">' + V2.num(e.facturas) + '</td>' +
            '<td class="num">' + V2.cop(e.valor) + '</td>' +
            '<td>' + (plazos.join(' ') || '<span class="v2-tenue">en plazo</span>') + '</td>' +
            '<td>' + (c.por_confirmar
              ? tag('Por confirmar', 'ambar')
              : c.bot
                ? tag('Robot en el portal', 'azul')
                : tag(CANAL[c.modo] || c.modo || '—', c.modo === 'SIN_DEFINIR' ? 'ambar' : 'azul')) + '</td>' +
            '<td class="eu-texto">' + esc(sigue ? sigue.como : '') + '</td></tr>'
          );
        })
        .join('') +
      '</tbody></table></div>'
    );
  }

  function accionesHtml(d) {
    var r = d.resultado || {};
    if (r.tipo_archivo !== 'LIBRO_CARTERA') return '';
    var importada = (d.historial || []).filter(function (e) { return e.accion === 'AUTORIZACION'; });
    var tengoArchivo = subido.proceso === d.id && subido.archivo;
    var demasiado = tengoArchivo && subido.archivo.size > 15000000;
    return (
      '<h3 class="eu-sub">Lo que espera su autorización</h3>' +
      '<div class="eu-acciones">' +
      '<div class="eu-accion"><div><b>Cargar las glosas a la bandeja</b><p>Usa la importación de recepción de siempre. Al terminar, la IA prepara las ' +
      'respuestas (tiene costo) y a cada gestor le llega su Excel por correo. Queda anotado quién lo autorizó.</p>' +
      (importada.length
        ? '<p class="eu-hecho">✓ ' + esc(importada[importada.length - 1].detalle) + '</p>'
        : '') + '</div>' +
      (importada.length
        ? ''
        : tengoArchivo && !demasiado
          ? '<button type="button" class="btn-primary" id="eu-importar">Importar a la bandeja…</button>'
          : '<span class="v2-tenue">' + (demasiado ? 'El libro pasa de 15 MB, el tope de la importación.' : 'Para importarlo, vuelva a subir el libro en esta pantalla.') + '</span>') +
      '</div>' +
      '<div class="eu-accion"><div><b>Responder a cada entidad</b><p>Lo de cada entidad está en la tabla de arriba: el canal y el robot que le corresponde. ' +
      'Los envíos se autorizan factura por factura en la tarjeta de cada robot, en «Automatización».</p></div>' +
      '<a class="btn-secondary" href="#/automatizacion">Automatización</a></div>' +
      '</div>'
    );
  }

  function historialHtml(d) {
    var h = d.historial || [];
    if (!h.length) return '';
    return (
      '<details class="eu-historial"><summary>Historial del proceso (' + h.length + ' pasos): quién, qué y cuándo</summary><ol>' +
      h
        .map(function (e) {
          return '<li><span class="v2-tenue">' + esc(fechaHora(e.en)) + '</span> <b>' + esc(e.accion) + '</b> — ' + esc(e.detalle) +
            ' <span class="v2-tenue">(' + esc(e.usuario || '') + ')</span></li>';
        })
        .join('') +
      '</ol></details>'
    );
  }

  function importarABandeja(cont, d) {
    var r = d.resultado || {};
    var res = r.resumen || {};
    var v = V2.ventana(
      'Autorizar: cargar a la bandeja',
      '<form class="fx-form"><p>Va a cargar <b>' + V2.num(res.glosas_en_la_lista || 0) + ' glosas</b> de «' + esc(d.archivo_nombre) +
        '» a la bandeja, con la importación de recepción de siempre.</p>' +
        '<ul class="rf-motivos"><li>La IA prepara las respuestas de las glosas nuevas: <b>tiene costo</b>.</li>' +
        '<li>A cada gestor le llega por correo su Excel con las glosas.</li>' +
        '<li>Lo que ya está trabajado en el motor no se pisa.</li></ul>' +
        '<label class="v2-campo">Nota (opcional)<input name="nota" maxlength="300" autocomplete="off" placeholder="Por ejemplo: libro del 26-10"/></label>' +
        '<div class="v2-error oculto" role="alert"></div>' +
        '<div class="v2-ventana-pie"><button type="button" class="btn-secondary" data-cancelar>Cancelar</button>' +
        '<button type="submit" class="btn-primary">Sí, lo autorizo</button></div></form>'
    );
    var form = v.cuerpo.querySelector('form');
    var err = form.querySelector('.v2-error');
    form.querySelector('[data-cancelar]').onclick = v.cerrar;
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      var b = form.querySelector('[type="submit"]');
      b.disabled = true;
      err.classList.add('oculto');
      var fd = new FormData();
      fd.append('archivo', subido.archivo);
      api('/glosas/importar-recepcion', { method: 'POST', body: fd })
        .then(function (imp) {
          return api('/entrada-unica/procesos/' + d.id + '/decisiones', {
            method: 'POST',
            body: { accion: 'IMPORTAR_BANDEJA', nota: form.nota.value.trim(), datos: { recepcion_import_id: imp.recepcion_import_id } },
          });
        })
        .then(function (nuevo) {
          v.cerrar();
          V2.aviso('Autorizado. La importación quedó en curso; su avance está en «Importar recepción».', 'ok', 8000);
          pintarResultado(cont, nuevo);
        })
        .catch(function (ex) {
          err.textContent = (ex && ex.message) || String(ex);
          err.classList.remove('oculto');
          b.disabled = false;
        });
    });
  }

  // ── Buzón ───────────────────────────────────────────────────────────

  var filtrosBuzon = { estado: 'ABIERTOS', categoria: '', gravedad: '', origen: '', tareas: false };

  function mostrarBuzon(cont, params) {
    detenerSondeo();
    if (!V2.esCoordinacion()) {
      cont.innerHTML = V2.cabeza('Buzón', '', '', 'Centro de control') +
        V2.vacio('El buzón lo trabaja la coordinación', 'Lo que encuentra el motor en su proceso lo ve en «Subir Excel».');
      return;
    }
    cont.innerHTML =
      V2.cabeza(
        'Buzón',
        'Lo que encontraron los bots y lo que reportó el equipo, <b>una fila por causa raíz</b>. Cada una dice quién la arregla: ' +
          'el archivo (el dato vino mal), una persona (decide o completa) o el motor (hay que cambiar el código). Lo resuelto se ' +
          'verifica solo: si un proceso posterior ya no lo encuentra, pasa a «Verificada»; si vuelve, se reabre.',
        '<a class="btn-secondary" href="#/entrada">Subir Excel</a>',
        'Centro de control'
      ) +
      '<div id="bz-cifras">' + V2.cargando('Leyendo el buzón…') + '</div>' +
      '<section class="v2-caja eu-bloque"><div class="v2-filtros" id="bz-filtros">' +
      '<select class="v2-control" id="bz-estado" aria-label="Estado">' +
      [['ABIERTOS', 'Abiertas y en revisión'], ['', 'Todas'], ['RESUELTA', 'Resueltas'], ['VERIFICADA', 'Verificadas'], ['DESCARTADA', 'Descartadas']]
        .map(function (o) { return '<option value="' + o[0] + '"' + (filtrosBuzon.estado === o[0] ? ' selected' : '') + '>' + o[1] + '</option>'; }).join('') +
      '</select><select class="v2-control" id="bz-categoria" aria-label="Quién la arregla"><option value="">Quién la arregla: todos</option>' +
      ['ARCHIVO', 'HUMANA', 'CODIGO'].map(function (c) { return '<option value="' + c + '"' + (filtrosBuzon.categoria === c ? ' selected' : '') + '>' + QUIEN[c] + '</option>'; }).join('') +
      '</select><select class="v2-control" id="bz-gravedad" aria-label="Gravedad"><option value="">Gravedad: todas</option>' +
      ['ALTA', 'MEDIA', 'BAJA'].map(function (g) { return '<option' + (filtrosBuzon.gravedad === g ? ' selected' : '') + '>' + g + '</option>'; }).join('') +
      '</select><select class="v2-control" id="bz-origen" aria-label="Origen"><option value="">De bots y de personas</option>' +
      '<option value="BOT"' + (filtrosBuzon.origen === 'BOT' ? ' selected' : '') + '>Solo de los bots</option>' +
      '<option value="HUMANO"' + (filtrosBuzon.origen === 'HUMANO' ? ' selected' : '') + '>Solo del equipo</option></select>' +
      '<label class="eu-check"><input type="checkbox" id="bz-tareas"' + (filtrosBuzon.tareas ? ' checked' : '') + '/> Solo tareas de mejora</label>' +
      '</div><div id="bz-lista"></div></section>';
    ['estado', 'categoria', 'gravedad', 'origen'].forEach(function (k) {
      cont.querySelector('#bz-' + k).onchange = function (e) {
        filtrosBuzon[k] = e.target.value;
        cargarBuzon(cont);
      };
    });
    cont.querySelector('#bz-tareas').onchange = function (e) {
      filtrosBuzon.tareas = e.target.checked;
      cargarBuzon(cont);
    };
    cargarBuzon(cont, params && params.get('id') ? Number(params.get('id')) : null);
  }

  function cargarBuzon(cont, abrirId) {
    var lista = cont.querySelector('#bz-lista');
    lista.innerHTML = V2.cargando('Leyendo el buzón…');
    var q = '?estado=' + encodeURIComponent(abrirId ? '' : filtrosBuzon.estado) +
      '&categoria=' + encodeURIComponent(filtrosBuzon.categoria) + '&gravedad=' + encodeURIComponent(filtrosBuzon.gravedad) +
      '&origen=' + encodeURIComponent(filtrosBuzon.origen) + (filtrosBuzon.tareas ? '&solo_tareas=true' : '');
    api('/buzon' + q)
      .then(function (r) {
        pintarCifras(cont, r.resumen);
        var items = r.items || [];
        if (!items.length) {
          lista.innerHTML = V2.vacio('No hay nada con esos filtros', filtrosBuzon.estado === 'ABIERTOS' ? 'El buzón está al día.' : 'Pruebe con otro filtro.');
          return;
        }
        lista.innerHTML = '<div class="bz-lista">' + items.map(tarjetaIncidencia).join('') + '</div>';
        V2.pintarIconos(lista);
        lista.querySelectorAll('[data-accion]').forEach(function (b) {
          b.onclick = function () {
            accion(cont, Number(b.getAttribute('data-id')), b.getAttribute('data-accion'));
          };
        });
        lista.querySelectorAll('details[data-casos]').forEach(function (det) {
          det.addEventListener('toggle', function () {
            if (det.open && !det.getAttribute('data-cargado')) cargarCasos(det);
          });
        });
        if (abrirId) {
          var el = lista.querySelector('[data-incidencia-id="' + abrirId + '"]');
          if (el) {
            el.classList.add('bz-elegida');
            el.scrollIntoView({ behavior: 'smooth', block: 'center' });
            var det = el.querySelector('details[data-casos]');
            if (det) det.open = true;
          }
        }
      })
      .catch(function (e) {
        V2.error(lista, e, function () {
          cargarBuzon(cont, abrirId);
        });
      });
  }

  function pintarCifras(cont, s) {
    var caja = cont.querySelector('#bz-cifras');
    if (!s) return;
    var c = s.abiertas_por_categoria || {};
    caja.innerHTML =
      '<div class="stat-grid eu-cifras">' +
      V2.tarjeta({ etiqueta: 'Abiertas', valor: V2.num(s.abiertas), nota: V2.num((s.abiertas_por_gravedad || {}).ALTA || 0) + ' de gravedad alta', icono: 'buzon', tono: s.abiertas ? 'rojo' : 'verde' }) +
      V2.tarjeta({ etiqueta: 'Del archivo', valor: V2.num(c.ARCHIVO || 0), nota: 'el dato vino mal', icono: 'nota', tono: 'azul' }) +
      V2.tarjeta({ etiqueta: 'Para una persona', valor: V2.num(c.HUMANA || 0), nota: 'decidir o completar', icono: 'usuario', tono: 'ambar' }) +
      V2.tarjeta({ etiqueta: 'Para el código', valor: V2.num(c.CODIGO || 0), nota: V2.num(s.tareas_abiertas || 0) + ' ya son tarea de mejora', icono: 'configuracion', tono: 'azul' }) +
      V2.tarjeta({ etiqueta: 'Verificadas', valor: V2.num(s.verificadas || 0), nota: 'resueltas y comprobadas', icono: 'ok', tono: 'verde' }) +
      '</div>';
    V2.pintarIconos(caja);
  }

  function tarjetaIncidencia(i) {
    var det = i.detalle || {};
    var entidades = (det.entidades || []).slice(0, 8).map(function (e) {
      return '<span class="v2-chip v2-chip-azul">' + esc(e.entidad) + ' · ' + V2.num(e.ocurrencias) + '</span>';
    }).join(' ');
    var abierta = i.estado === 'ABIERTA' || i.estado === 'EN_REVISION';
    var botones = [];
    if (i.estado === 'ABIERTA') botones.push(['EN_REVISION', 'En revisión']);
    if (abierta) botones.push(['RESUELTA', 'Resuelta…']);
    if (abierta && !i.es_tarea && i.origen === 'BOT') botones.push(['TAREA', 'Volverla tarea de mejora…']);
    if (i.estado === 'RESUELTA') botones.push(['VERIFICADA', 'Verificada…']);
    if (abierta) botones.push(['DESCARTADA', 'Descartar…']);
    return (
      '<article class="bz-item bz-' + esc((i.gravedad || 'BAJA').toLowerCase()) + '" data-incidencia-id="' + i.id + '">' +
      '<div class="bz-cabeza">' +
      (i.gravedad ? tag(i.gravedad, TONO_GRAVEDAD[i.gravedad]) : '') +
      (i.categoria ? tag(QUIEN[i.categoria] || i.categoria, TONO_CATEGORIA[i.categoria]) : tag(i.tipo || 'Del equipo', 'gris')) +
      estadoTag(i.estado) + (i.es_tarea ? tag('Tarea de mejora', 'teal') : '') +
      '<span class="v2-tenue bz-quien">' + esc(i.origen === 'BOT' ? 'Lo detectó: ' + (i.bot || 'un bot') + (i.regla ? ' · regla ' + i.regla : '') : 'Lo reportó: ' + (i.autor_nombre || i.autor_email || '')) +
      ' · ' + esc(fechaHora(i.ultima_vez || i.creado_en)) + '</span></div>' +
      '<h3 class="bz-titulo">' + esc(i.titulo) + (i.ocurrencias > 1 ? ' <span class="v2-tenue">— ' + V2.num(i.ocurrencias) + ' casos</span>' : '') + '</h3>' +
      '<p class="bz-desc">' + esc(i.descripcion) + '</p>' +
      (i.recomendacion ? '<p class="bz-reco"><b>Qué hacer:</b> ' + esc(i.recomendacion) + '</p>' : '') +
      (entidades ? '<div class="bz-entidades">' + entidades + '</div>' : '') +
      (i.origen === 'BOT' ? '<details data-casos="' + i.id + '"><summary>Ver los casos y su evidencia</summary><div class="bz-casos">' + V2.cargando('Leyendo los casos…') + '</div></details>' : '') +
      (i.nota_admin ? '<details><summary>Seguimiento</summary><pre class="bz-nota">' + esc(i.nota_admin) + '</pre></details>' : '') +
      '<div class="bz-acciones">' +
      (i.proceso_id ? '<a class="btn-secondary" href="#/entrada?proceso=' + i.proceso_id + '">Ver el proceso</a>' : '') +
      botones.map(function (b) {
        return '<button type="button" class="' + (b[0] === 'RESUELTA' ? 'btn-primary' : 'btn-secondary') + '" data-accion="' + b[0] + '" data-id="' + i.id + '">' + esc(b[1]) + '</button>';
      }).join('') +
      '</div></article>'
    );
  }

  function cargarCasos(det) {
    var id = det.getAttribute('data-casos');
    var caja = det.querySelector('.bz-casos');
    api('/buzon/' + id)
      .then(function (i) {
        det.setAttribute('data-cargado', '1');
        var d = i.detalle || {};
        var casos = d.ocurrencias || [];
        caja.innerHTML =
          '<div class="tbl-wrap" style="max-height:420px"><table class="v2-tabla v2-tabla-densa"><thead><tr>' +
          '<th>Entidad</th><th>Factura</th><th class="num">Valor</th><th>Qué pasa</th><th>Dónde (evidencia)</th></tr></thead><tbody>' +
          casos.map(function (o) {
            return '<tr><td>' + esc(o.entidad) + '</td><td>' + esc(o.factura || '—') + (o.consecutivo ? '<br><span class="v2-tenue">cons. ' + esc(o.consecutivo) + '</span>' : '') +
              '</td><td class="num">' + (o.valor ? V2.cop(o.valor) : '—') + '</td><td class="eu-texto">' + esc(o.detalle) + '</td><td class="eu-texto v2-tenue">' + esc(o.evidencia) + '</td></tr>';
          }).join('') +
          '</tbody></table></div>' +
          (d.no_cabe ? '<p class="v2-tenue">Y ' + V2.num(d.no_cabe) + ' caso(s) más: están en el reporte en Excel del proceso.</p>' : '');
      })
      .catch(function (e) {
        V2.error(caja, e);
      });
  }

  function accion(cont, id, que) {
    var conNota = que === 'RESUELTA' || que === 'DESCARTADA' || que === 'VERIFICADA' || que === 'TAREA';
    if (!conNota) {
      api('/buzon/' + id, { method: 'PUT', body: { estado: que, nota: '' } })
        .then(function () {
          V2.aviso('Quedó en revisión.', 'ok');
          cargarBuzon(cont);
          V2.actualizarInsignias && V2.actualizarInsignias();
        })
        .catch(function (e) {
          V2.aviso(e.message, 'error');
        });
      return;
    }
    var titulos = {
      RESUELTA: ['Marcar como resuelta', 'Qué se hizo (por ejemplo: «Cartera registró los conceptos» o «PR #1096»). Si vuelve a aparecer, se reabre sola.', 'Marcar resuelta'],
      DESCARTADA: ['Descartar', 'Por qué no hay que hacer nada. Si sigue apareciendo, queda anotado.', 'Descartar'],
      VERIFICADA: ['Marcar como verificada', 'Cómo se comprobó. El motor también la verifica solo cuando un proceso ya no la encuentra.', 'Marcar verificada'],
      TAREA: ['Volverla tarea de mejora', 'Qué hay que cambiar en el motor. La tarea sigue el mismo camino: resuelta y verificada.', 'Crear la tarea'],
    }[que];
    var v = V2.ventana(
      titulos[0],
      '<form class="fx-form"><label class="v2-campo">' + esc(titulos[1]) + '<textarea name="nota" maxlength="1000"' + (que === 'TAREA' ? '' : ' required minlength="4"') + '></textarea></label>' +
        '<div class="v2-error oculto" role="alert"></div><div class="v2-ventana-pie"><button type="button" class="btn-secondary" data-cancelar>Cancelar</button>' +
        '<button type="submit" class="btn-primary">' + esc(titulos[2]) + '</button></div></form>'
    );
    var form = v.cuerpo.querySelector('form');
    var err = form.querySelector('.v2-error');
    form.querySelector('[data-cancelar]').onclick = v.cerrar;
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      var b = form.querySelector('[type="submit"]');
      b.disabled = true;
      var nota = form.nota.value.trim();
      var p = que === 'TAREA'
        ? api('/buzon/' + id + '/tarea', { method: 'POST', body: { nota: nota } })
        : api('/buzon/' + id, { method: 'PUT', body: { estado: que, nota: nota } });
      p.then(function () {
        v.cerrar();
        V2.aviso('Listo: quedó anotado con su nombre y la hora.', 'ok');
        cargarBuzon(cont);
        V2.actualizarInsignias && V2.actualizarInsignias();
      }).catch(function (ex) {
        err.textContent = (ex && ex.message) || String(ex);
        err.classList.remove('oculto');
        b.disabled = false;
      });
    });
  }

  V2.pantalla('entrada', { titulo: 'Subir Excel', mostrar: mostrarEntrada });
  V2.pantalla('buzon', { titulo: 'Buzón', mostrar: mostrarBuzon });
})();
