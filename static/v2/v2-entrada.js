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
                MUTUAL SER, factura por factura (entrega 2, 06-11-2026): cada
                factura con su estado en el portal (GET …/envios), la revisión
                previa de las escogidas (POST …/revision-previa, solo lee el
                portal) y el envío de UNA factura con la casilla «Autorizo»
                (POST …/enviar). El robot corre en el PC; la pantalla pregunta
                cómo va mientras haya un trabajo abierto.
                01-12-2026 (Yesid: «dale, arranque con la 1 y la 2»): «Cómo va
                cada entidad, hoy», contado en la base al abrir el proceso
                (GET …/avance), y el Excel de lo enviado a las entidades
                (GET /entrada-unica/control-de-envios.xlsx): todo, con el botón
                de arriba, o solo lo de un libro.
                01-12-2026 (Yesid: «SI SE PODRIA COLOCAR ESE EXPORT CON LOS OID
                EN EL MOTOR»): «⬇ MASIVO para el Ing.», el ZIP del trámite de
                objeciones que el Ing. Nelson sube a DGH, con lo listo de un libro
                (POST …/masivo-del-ing) o con un export de SEGUIMIENTO que se sube
                aparte (POST /entrada-unica/masivo-del-ing).
                03-12-2026 (CO-32, Yesid: «que todo esto no sea aparte que se
                integre bien con lo que ya tenemos hoy en el motor»): la misma
                casilla recibe el ZIP de COOSALUD como sale del portal VCO. El
                motor lo arma por detrás (app/services/paquete_coosalud.py) y la
                pantalla muestra el paquete: cifras, la planilla de VCO
                verificada, los plazos, las listas, la radicación de Cartera de
                donde salió (CO-04), los archivos y «Volver a armar».
   #/buzon    — la coordinación: las incidencias agrupadas por causa raíz,
                qué las arregla (el archivo, una persona o el código), y su
                seguimiento hasta VERIFICADA (GET/PUT /buzon, POST
                /buzon/{id}/tarea).

   Lógica: app/services/entrada_unica.py, procesos_entrada.py, envios_factura.py,
   buzon.py, avance_del_libro.py, control_de_envios.py y masivo_del_ing.py. */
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
  var sondeoEnvios = null;
  // Lo que se escribió la última vez en este equipo (solo una comodidad).
  function recordado(llave) {
    try {
      return localStorage.getItem(llave) || '';
    } catch (e) {
      return '';
    }
  }
  function recordar(llave, valor) {
    try {
      localStorage.setItem(llave, valor);
    } catch (e) {}
  }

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
          'problemas en el buzón. También recibe el <b>ZIP de COOSALUD</b> como sale del portal VCO: lo organiza, lo consolida y ' +
          'arma la planilla de VCO. <b>No envía nada ni carga nada sin su autorización.</b>',
        V2.esCoordinacion()
          ? '<button type="button" class="btn-secondary" id="eu-control" title="Todo lo enviado a las entidades: entidad, factura, valor, GI, canal, fecha, radicado y evidencia">' +
            V2.icono('descargar') + ' Control de envíos</button> ' +
            '<button type="button" class="btn-secondary" id="eu-masivo-export" title="El MASIVO para el Ing. Nelson con un export de SEGUIMIENTO de DGH, para las glosas que no entraron por «Subir Excel»">' +
            V2.icono('descargar') + ' MASIVO con un export</button> <a class="btn-secondary" href="#/buzon">Ver el buzón</a>'
          : '',
        'Entrada única'
      ) +
      '<section class="v2-caja eu-carga" aria-labelledby="eu-carga-t"><h2 class="v2-seccion-titulo" id="eu-carga-t">El libro de Cartera o el paquete de COOSALUD</h2>' +
      '<label class="eu-zona" for="eu-archivo" id="eu-zona">' +
      '<span class="eu-zona-ico" data-icono="subir" aria-hidden="true"></span>' +
      '<span class="eu-zona-t">Arrastre aquí el libro o el ZIP de COOSALUD, o haga clic para escogerlo</span>' +
      '<span class="eu-zona-p">El libro en Excel (.xlsx), como lo manda Cartera: hojas INICIAL, RATIFICADA, DEVOLUCIONES, I, R y D. ' +
      'O el ZIP de COOSALUD (.zip) tal como lo baja del portal VCO, con sus zips adentro.</span>' +
      '<input type="file" id="eu-archivo" accept=".xlsx,.xlsm,.zip" class="eu-oculto"/></label>' +
      '<div id="eu-avance" aria-live="polite"></div></section>' +
      '<div id="eu-resultado"></div>' +
      '<section class="v2-caja eu-bloque" aria-labelledby="eu-hist-t"><h2 class="v2-seccion-titulo" id="eu-hist-t">Procesos anteriores</h2>' +
      '<div id="eu-procesos">' + V2.cargando('Buscando los procesos…') + '</div></section>';
    V2.pintarIconos(cont);
    var control = cont.querySelector('#eu-control');
    if (control) control.onclick = function () { bajarControl(control, '', 'CONTROL_DE_ENVIOS.xlsx'); };
    var masivoExport = cont.querySelector('#eu-masivo-export');
    if (masivoExport) masivoExport.onclick = function () { ventanaMasivo(null); };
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
    if (!/\.(xlsx|xlsm|zip)$/i.test(archivo.name)) {
      avance.innerHTML = '<div class="v2-estado v2-estado-error" role="alert">«' + esc(archivo.name) +
        '» no es un Excel (.xlsx) ni un ZIP. Suba el libro como lo manda Cartera, o el ZIP de COOSALUD como sale de VCO.</div>';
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
    if (sondeoEnvios) clearTimeout(sondeoEnvios);
    sondeoEnvios = null;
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
              (esPaquete(d) ? 'Armando el paquete de COOSALUD (proceso ' : 'Revisando el libro (proceso ') +
                d.codigo + ', ' + s + ' s). ' + (d.paso_actual || '') + ' Puede seguir trabajando: el resultado queda guardado.'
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

  // ── Los procesos anteriores ─────────────────────────────────────────
  //
  // 17-11-2026 (Yesid, con el mismo libro subido cuatro veces: «quiero aca
  // colocar la opcion de poder quitar lo que se ha subido y que los gestores no
  // puedan ver esta opcion porque como se ve un gestor subio tres veces la misma
  // informacion»). Coordinación y administración pueden QUITAR un proceso de la
  // lista: no se borra, queda en «Quitados» con quién, cuándo y por qué, y se
  // puede devolver. El gestor no ve el botón ni los quitados (el motor tampoco
  // lo deja: POST /entrada-unica/procesos/{id}/quitar pide coordinación).
  // Además, el libro que ya se había subido lo dice en su renglón.
  var viendoQuitados = false;

  // Puro: el renglón de un proceso. `op`: {puedeQuitar, quitados}.
  function procesoFilaHtml(p, op) {
    var r = p.resumen || {};
    var repetido = p.mismo_libro_que
      ? '<div class="v2-tenue eu-repetido">Mismo libro que ' + esc(p.mismo_libro_que.codigo) + '</div>'
      : '';
    var inicio =
      '<td><span class="v2-codigo">' + esc(p.codigo) + '</span></td>' +
      '<td class="eu-archivo">' + esc(p.archivo_nombre) + (esPaquete(p) ? ' ' + tag('Paquete COOSALUD', 'azul') : '') + repetido + '</td>' +
      '<td>' + esc(p.usuario_nombre || p.usuario_email) + '</td>' +
      '<td>' + esc(fechaHora(p.creado_en)) + '</td>';
    if (op.quitados) {
      return (
        '<tr>' + inicio +
        '<td>' + esc(p.quitado_por || '—') + '<div class="v2-tenue">' + esc(fechaHora(p.quitado_en)) + '</div></td>' +
        '<td class="eu-texto">' + esc(p.quitado_motivo || 'Sin motivo escrito') + '</td>' +
        '<td class="eu-col-boton">' + (op.puedeQuitar ? '<button type="button" class="v2-btn-fila" data-devolver="' + p.id + '">Devolver</button>' : '') + '</td></tr>'
      );
    }
    var corre = p.estado === 'EN_CURSO';
    return (
      '<tr class="v2-fila-clic" data-proceso="' + p.id + '" tabindex="0" title="Ver el resultado">' + inicio +
      '<td>' + estadoTag(p.estado) + '</td>' +
      '<td class="num">' + (r.facturas == null ? '—' : V2.num(r.facturas)) + '</td>' +
      '<td class="num">' + V2.num(p.incidencias || 0) + '</td>' +
      (op.puedeQuitar
        ? '<td class="eu-col-boton"><button type="button" class="v2-btn-fila" data-quitar="' + p.id + '"' +
          (corre ? ' disabled title="Todavía está revisando el libro"' : ' title="Quitarlo de esta lista (no se borra)"') + '>Quitar</button></td>'
        : '') +
      '</tr>'
    );
  }

  // Puro: la tabla de los procesos, o la de los quitados.
  function procesosTablaHtml(lista, op) {
    var cabeza = op.quitados
      ? '<th>Proceso</th><th>Archivo</th><th>Subido por</th><th>Fecha</th><th>Lo quitó</th><th>Motivo</th><th></th>'
      : '<th>Proceso</th><th>Archivo</th><th>Subido por</th><th>Fecha</th><th>Estado</th><th class="num">Facturas</th><th class="num">Incidencias</th>' +
        (op.puedeQuitar ? '<th></th>' : '');
    return (
      '<div class="tbl-wrap"><table class="v2-tabla v2-tabla-densa"><thead><tr>' + cabeza + '</tr></thead><tbody>' +
      lista.map(function (p) { return procesoFilaHtml(p, op); }).join('') +
      '</tbody></table></div>'
    );
  }

  // Puro: lo de abajo de la tabla. Solo quien puede quitar ve los quitados.
  function procesosPieHtml(op) {
    if (!op.puedeQuitar) return '';
    if (op.quitados) {
      return '<p class="v2-tenue fx-nota">Estos procesos se quitaron de la lista. No se borraron: su resultado y su historial siguen guardados. ' +
        '<button type="button" class="v2-btn-fila" id="eu-ver-quitados">Volver a los procesos</button></p>';
    }
    var n = Number(op.cuantosQuitados || 0);
    return n
      ? '<p class="v2-tenue fx-nota"><button type="button" class="v2-btn-fila" id="eu-ver-quitados">Ver ' +
        (n === 1 ? 'el proceso quitado' : 'los ' + V2.num(n) + ' procesos quitados') + '</button></p>'
      : '';
  }

  // Puro: el aviso del resultado cuando el libro ya se había subido.
  function avisoMismoLibroHtml(d, puedeQuitar) {
    var m = d && d.mismo_libro_que;
    if (!m) return '';
    return (
      '<div class="v2-estado v2-estado-aviso" role="status"><b>Este mismo libro ya se había subido.</b> Es el del proceso ' +
      esc(m.codigo) + ', del ' + esc(fechaHora(m.creado_en)) + (m.usuario_nombre ? ', subido por ' + esc(m.usuario_nombre) : '') +
      '. El resultado es el mismo y el buzón no se duplica. ' +
      (d.quitado_en
        ? ''
        : puedeQuitar
          ? 'Si este sobra, quítelo en «Procesos anteriores».'
          : 'Si lo subió por error, avísele a coordinación para que lo quite de la lista.') +
      '</div>'
    );
  }

  // Puro: el aviso del resultado cuando el proceso ya se quitó de la lista.
  function avisoQuitadoHtml(d) {
    if (!d || !d.quitado_en) return '';
    var motivo = String(d.quitado_motivo || '').replace(/[.\s]+$/, '');
    return (
      '<div class="v2-estado v2-estado-aviso" role="status"><b>Este proceso se quitó de la lista.</b> Lo quitó ' +
      esc(d.quitado_por || '—') + ' (' + esc(fechaHora(d.quitado_en)) + ')' + (motivo ? '. Motivo: ' + esc(motivo) : '') + '.</div>'
    );
  }

  function cargarProcesos(cont) {
    var caja = cont.querySelector('#eu-procesos');
    if (!caja) return;
    api('/entrada-unica/procesos?limite=15' + (viendoQuitados ? '&quitados=true' : ''))
      .then(function (r) {
        var lista = r.procesos || [];
        var op = { puedeQuitar: !!r.puede_quitar, quitados: viendoQuitados, cuantosQuitados: r.quitados };
        var titulo = cont.querySelector('#eu-hist-t');
        if (titulo) titulo.textContent = viendoQuitados ? 'Procesos quitados' : 'Procesos anteriores';
        if (!lista.length) {
          caja.innerHTML =
            (viendoQuitados
              ? V2.vacio('No hay procesos quitados', 'Los que coordinación quite de la lista quedan aquí, y se pueden devolver.')
              : V2.vacio('Todavía no se ha subido ningún libro', 'El primero que suba queda aquí, con su resultado y su historial.')) +
            procesosPieHtml(op);
        } else {
          caja.innerHTML = procesosTablaHtml(lista, op) + procesosPieHtml(op);
        }
        var porId = {};
        lista.forEach(function (p) { porId[p.id] = p; });
        caja.querySelectorAll('[data-proceso]').forEach(function (tr) {
          var abrir = function () {
            var id = Number(tr.getAttribute('data-proceso'));
            history.replaceState(null, '', '#/entrada?proceso=' + id);
            seguir(cont, id);
            cont.querySelector('#eu-resultado').scrollIntoView({ behavior: 'smooth', block: 'start' });
          };
          tr.onclick = abrir;
          tr.onkeydown = function (e) {
            if (e.key === 'Enter' && e.target === tr) abrir();
          };
        });
        caja.querySelectorAll('[data-quitar]').forEach(function (b) {
          b.onclick = function (e) {
            e.stopPropagation(); // el clic del renglón abre el proceso
            quitarProceso(cont, porId[Number(b.getAttribute('data-quitar'))]);
          };
        });
        caja.querySelectorAll('[data-devolver]').forEach(function (b) {
          b.onclick = function () { devolverProceso(cont, b, porId[Number(b.getAttribute('data-devolver'))]); };
        });
        var ver = caja.querySelector('#eu-ver-quitados');
        if (ver) ver.onclick = function () { viendoQuitados = !viendoQuitados; cargarProcesos(cont); };
      })
      .catch(function (e) {
        V2.error(caja, e, function () {
          cargarProcesos(cont);
        });
      });
  }

  // Quitar pregunta antes y dice qué pasa y qué no. El motivo es opcional; si el
  // libro es repetido, ya viene escrito.
  function quitarProceso(cont, p) {
    if (!p) return;
    var v = V2.ventana(
      'Quitar el proceso ' + p.codigo,
      '<form class="fx-form"><p>El proceso <b>' + esc(p.codigo) + '</b> («' + esc(p.archivo_nombre) + '», subido por ' +
        esc(p.usuario_nombre || p.usuario_email) + ') sale de esta lista para todos.</p>' +
        '<ul class="rf-motivos"><li><b>No se borra:</b> queda en «procesos quitados», con quién lo quitó y por qué, y se puede devolver.</li>' +
        '<li>No toca las glosas de la bandeja ni las incidencias del buzón.</li></ul>' +
        '<label class="v2-campo">Motivo (opcional)<input name="motivo" maxlength="300" autocomplete="off" value="' +
        (p.mismo_libro_que ? 'Se subió repetido: es el mismo libro del ' + esc(p.mismo_libro_que.codigo) : '') + '"/></label>' +
        '<div class="v2-error oculto" role="alert"></div>' +
        '<div class="v2-ventana-pie"><button type="button" class="btn-secondary" data-cancelar>Cancelar</button>' +
        '<button type="submit" class="btn-primary">Quitar de la lista</button></div></form>'
    );
    var form = v.cuerpo.querySelector('form');
    var err = form.querySelector('.v2-error');
    form.querySelector('[data-cancelar]').onclick = v.cerrar;
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      var b = form.querySelector('[type="submit"]');
      b.disabled = true;
      err.classList.add('oculto');
      api('/entrada-unica/procesos/' + p.id + '/quitar', { method: 'POST', body: { motivo: form.motivo.value.trim() || null } })
        .then(function () {
          v.cerrar();
          V2.aviso('El proceso ' + p.codigo + ' salió de la lista. Sigue en «procesos quitados».', 'ok', 7000);
          // Si era el que estaba abierto abajo, se cierra: ya no está en la lista.
          if (subido.proceso === p.id || /[?&]proceso=(\d+)/.test(location.hash) && Number(RegExp.$1) === p.id) {
            detenerSondeo();
            var res = cont.querySelector('#eu-resultado');
            if (res) res.innerHTML = '';
            history.replaceState(null, '', '#/entrada');
          }
          cargarProcesos(cont);
        })
        .catch(function (ex) {
          err.textContent = (ex && ex.message) || String(ex);
          err.classList.remove('oculto');
          b.disabled = false;
        });
    });
  }

  function devolverProceso(cont, boton, p) {
    if (!p) return;
    boton.disabled = true;
    api('/entrada-unica/procesos/' + p.id + '/devolver', { method: 'POST', body: {} })
      .then(function (r) {
        V2.aviso('El proceso ' + p.codigo + ' volvió a la lista.', 'ok');
        if (!r.quitados) viendoQuitados = false;
        cargarProcesos(cont);
      })
      .catch(function (ex) {
        boton.disabled = false;
        V2.aviso((ex && ex.message) || String(ex), 'error', 8000);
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

  // De dónde salen las cifras de plazo: la regla única de Vencimientos (10-11-2026,
  // PN-22 y PN-24). No van al buzón (P-177): se trabajan en Vencimientos.
  var PLAZO_FUENTE =
    '15 días hábiles desde la recepción de cada glosa, contra la fecha de hoy (la regla de Vencimientos); ' +
    'sin fecha de recepción, el VENCE de Cartera. No van al buzón: se trabajan en Vencimientos';

  // Los casos de las incidencias que van al buzón. `hallazgos_total` cuenta
  // también los de plazo, que desde P-177 no van (10-11-2026: la tarjeta decía
  // «2 incidencias, 136 casos» cuando esas dos tenían 46).
  function casosAlBuzon(r) {
    return (r.incidencias || []).reduce(function (n, i) {
      return n + (i.ocurrencias || 0);
    }, 0);
  }

  function pintarResultado(cont, d) {
    if (esPaquete(d)) return pintarPaquete(cont, d);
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
      '<div class="v2-caja-cuerpo">' + avisoMismoLibroHtml(d, V2.esCoordinacion()) + avisoQuitadoHtml(d) +
      pasosHtml(d) +
      (falta ? '<div class="eu-falta" role="alert"><b>Falta un dato para revisar todo:</b><ul>' + falta + '</ul></div>' : '') +
      (r.tipo_archivo === 'LIBRO_CARTERA'
        ? '<div class="stat-grid eu-cifras">' +
          V2.tarjeta({ etiqueta: 'Facturas', valor: V2.num(res.facturas || 0), plata: res.valor_en_la_lista || 0, nota: V2.num(res.glosas_en_la_lista || 0) + ' glosas · ' + V2.num(res.conceptos_de_dgh || 0) + ' conceptos de DGH', icono: 'bandeja', tono: 'azul', fuente: 'la lista de Cartera (INICIAL y RATIFICADA) y las hojas I y R del libro' }) +
          V2.tarjeta({ etiqueta: 'Vencidas', valor: V2.num(venc.vencidas || 0), nota: 'sin trabajar en el motor', icono: 'alerta', tono: (venc.vencidas ? 'rojo' : 'gris'), fuente: PLAZO_FUENTE, enlace: '#/vencimientos', textoEnlace: 'Vencimientos' }) +
          V2.tarjeta({ etiqueta: 'Vencen hoy', valor: V2.num(venc.vencen_hoy || 0), nota: 'último día hábil', icono: 'reloj', tono: (venc.vencen_hoy ? 'rojo' : 'gris'), fuente: PLAZO_FUENTE, enlace: '#/vencimientos', textoEnlace: 'Vencimientos' }) +
          V2.tarjeta({ etiqueta: 'Margen crítico', valor: V2.num(venc.por_vencer || 0), nota: 'a ' + (res.umbral_critico_dias || 3) + ' días hábiles o menos', icono: 'reloj', tono: (venc.por_vencer ? 'ambar' : 'gris'), fuente: PLAZO_FUENTE + '; el umbral es el de la tabla del área (PN-24)', enlace: '#/vencimientos', textoEnlace: 'Vencimientos' }) +
          V2.tarjeta({ etiqueta: 'Incidencias', valor: V2.num((r.incidencias || []).length), nota: V2.num(casosAlBuzon(r)) + ' casos, agrupados por causa', icono: 'buzon', tono: 'azul', fuente: 'las reglas de la entrada única (app/services/entrada_unica.py); los casos de plazo no cuentan aquí: no van al buzón' }) +
          '</div>'
        : '') +
      (avisos ? '<ul class="eu-avisos v2-tenue">' + avisos + '</ul>' : '') +
      incidenciasHtml(r) + entidadesHtml(r) +
      (cuentaComoVa(d) ? '<div id="eu-comova" aria-live="polite">' + V2.cargando('Contando en el motor cómo va cada entidad…') + '</div>' : '') +
      (tieneRobotPorFactura(r) ? '<div id="eu-envios" aria-live="polite">' + V2.cargando('Buscando cómo va cada factura en su portal…') + '</div>' : '') +
      accionesHtml(d) + historialHtml(d) +
      '</div></section>';
    V2.pintarIconos(caja);
    if (cuentaComoVa(d)) cargarComoVa(cont, d);
    if (tieneRobotPorFactura(r)) cargarEnvios(cont, d);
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

  // ── Cómo va cada entidad (01-12-2026) ───────────────────────────────
  //
  // Yesid: «dale, arranque con la 1 y la 2». La 1: la tabla «Por entidad» decía
  // qué sigue, pero no cómo va. El motor cuenta en la base, en el momento, en qué
  // va cada glosa del libro (GET …/avance, `app/services/avance_del_libro.py`), y
  // cada entidad abre la Bandeja con solo esa entidad.

  // La pestaña de la Bandeja que abre cada número (la de «Listas» y la de «No listas»).
  var PESTANA_DEL_GRUPO = { listo: 'listas', no_listo: 'nolistas' };

  // Solo un libro de Cartera que ya terminó de revisarse tiene qué contar.
  function cuentaComoVa(d) {
    return d.estado === 'TERMINADO' && (d.resultado || {}).tipo_archivo === 'LIBRO_CARTERA';
  }

  function enlaceBandeja(entidad, pestana) {
    return '#/bandeja?pestana=' + encodeURIComponent(pestana || 'abiertas') + '&alcance=todas&entidad=' + encodeURIComponent(entidad);
  }

  // Puro: una celda de la cuenta. El valor del libro va en la ayuda del número.
  function celdaComoVa(e, g, conEnlace) {
    var n = (e.cuentas || {})[g.clave] || 0;
    if (!n) return '<td class="num"><span class="eu-cero">—</span></td>';
    var ayuda = esc(g.nombre + ': ' + V2.cop((e.valores || {})[g.clave] || 0) + ' del libro. ' + g.explicacion);
    var pestana = PESTANA_DEL_GRUPO[g.clave];
    return (
      '<td class="num">' +
      (conEnlace && pestana
        ? '<a href="' + enlaceBandeja(e.entidad, pestana) + '" title="' + ayuda + ' Abre la Bandeja en esa pestaña.">' + V2.num(n) + '</a>'
        : '<span title="' + ayuda + '">' + V2.num(n) + '</span>') +
      '</td>'
    );
  }

  // Puro: «Cómo va cada entidad, hoy». Los grupos sin ninguna glosa en el libro no
  // sacan columna, y se dice cuáles son.
  function comoVaHtml(a) {
    var cuando = a && a.contado_en ? ' el ' + esc(fechaHora(a.contado_en)) : '';
    var titulo = '<h3 class="eu-sub">Cómo va cada entidad, hoy <span class="v2-tenue">— contado en el motor' + cuando + '</span></h3>';
    if (!a || !a.disponible) {
      return titulo + '<div class="v2-estado v2-estado-aviso" role="status">' + esc((a && a.motivo) || 'No se pudo contar cómo va cada entidad.') + '</div>';
    }
    var lista = a.entidades || [];
    if (!lista.length) return titulo + V2.vacio('Este libro no trae glosas', 'No hay nada que contar.');
    var total = a.total || { entidad: 'TOTAL', glosas: 0, cuentas: {}, valores: {} };
    var grupos = (a.grupos || []).filter(function (g) { return (total.cuentas || {})[g.clave]; });
    var sinNinguna = (a.grupos || []).filter(function (g) { return !(total.cuentas || {})[g.clave]; });
    var cabeza =
      '<th>Entidad</th><th class="num">Glosas</th>' +
      grupos.map(function (g) { return '<th class="num" title="' + esc(g.explicacion) + '">' + esc(g.nombre) + '</th>'; }).join('') +
      '<th></th>';
    var filas = lista
      .map(function (e) {
        var conEnlace = e.entidad && e.entidad !== 'SIN ENTIDAD';
        return (
          '<tr><td><b>' + esc(e.entidad) + '</b></td>' +
          '<td class="num" title="' + esc(V2.cop(e.valor || 0) + ' en el libro') + '">' + V2.num(e.glosas || 0) + '</td>' +
          grupos.map(function (g) { return celdaComoVa(e, g, conEnlace); }).join('') +
          '<td>' + (conEnlace ? '<a class="v2-btn-fila" href="' + enlaceBandeja(e.entidad) + '" title="La Bandeja con solo esta entidad">Bandeja</a>' : '') + '</td></tr>'
        );
      })
      .join('');
    var pieTabla =
      '<tr class="eu-total"><td>Total del libro</td><td class="num">' + V2.num(total.glosas || 0) + '</td>' +
      grupos.map(function (g) { return celdaComoVa(total, g, false); }).join('') + '<td></td></tr>';
    var enMotor = Number(a.en_el_motor || 0);
    var nota =
      (enMotor
        ? V2.num(enMotor) + ' de ' + V2.num(total.glosas || 0) + ' glosas del libro están en el motor.'
        : 'Ninguna glosa de este libro está todavía en el motor: falta «Importar a la bandeja».') +
      (sinNinguna.length ? ' Sin glosas en: ' + esc(sinNinguna.map(function (g) { return g.nombre; }).join(', ')) + '.' : '') +
      ' La Bandeja muestra todas las glosas de la entidad, no solo las de este libro.';
    return (
      titulo +
      '<div class="tbl-wrap"><table class="v2-tabla v2-tabla-densa eu-comova"><thead><tr>' + cabeza + '</tr></thead><tbody>' +
      filas + pieTabla + '</tbody></table></div>' +
      '<div class="eu-comova-pie"><span>' + nota + '</span>' +
      '<button type="button" class="v2-btn-fila" id="eu-comova-otra">Volver a contar</button>' +
      (V2.esCoordinacion()
        ? '<button type="button" class="v2-btn-fila" id="eu-control-libro" title="Lo que ya se envió de las facturas de este libro: GI, canal, fecha, radicado y evidencia">' +
          V2.icono('descargar') + ' Lo enviado de este libro</button>' +
          '<button type="button" class="v2-btn-fila" id="eu-masivo-libro" title="El archivo del trámite de objeciones que el Ing. Nelson sube a DGH, con lo listo de este libro">' +
          V2.icono('descargar') + ' MASIVO para el Ing.</button>'
        : '') +
      '</div>'
    );
  }

  function cargarComoVa(cont, d) {
    var caja = cont.querySelector('#eu-comova');
    if (!caja) return;
    caja.innerHTML = V2.cargando('Contando en el motor cómo va cada entidad…');
    api('/entrada-unica/procesos/' + d.id + '/avance')
      .then(function (a) {
        if (!document.body.contains(caja)) return;
        caja.innerHTML = comoVaHtml(a);
        V2.pintarIconos(caja);
        var otra = caja.querySelector('#eu-comova-otra');
        if (otra) otra.onclick = function () { cargarComoVa(cont, d); };
        var bajar = caja.querySelector('#eu-control-libro');
        if (bajar) {
          bajar.onclick = function () {
            bajarControl(bajar, '?proceso=' + d.id, 'CONTROL_DE_ENVIOS_' + d.codigo + '.xlsx');
          };
        }
        var masivo = caja.querySelector('#eu-masivo-libro');
        if (masivo) masivo.onclick = function () { ventanaMasivo(d); };
      })
      .catch(function (e) {
        V2.error(caja, e, function () { cargarComoVa(cont, d); });
      });
  }

  // El Excel de lo enviado (GET /entrada-unica/control-de-envios.xlsx,
  // `app/services/control_de_envios.py`): todo, o solo lo de un libro.
  function bajarControl(boton, consulta, nombre) {
    var antes = boton.innerHTML;
    boton.disabled = true;
    boton.textContent = 'Armando el Excel…';
    api('/entrada-unica/control-de-envios.xlsx' + (consulta || ''), { blob: true })
      .then(function (b) {
        V2.bajar(b.blob, b.nombre || nombre || 'CONTROL_DE_ENVIOS.xlsx');
      })
      .catch(function (e) {
        V2.aviso((e && e.message) || String(e), 'error', 8000);
      })
      .then(function () {
        boton.disabled = false;
        boton.innerHTML = antes;
      });
  }

  // ── El MASIVO para el Ing. Nelson (01-12-2026) ──────────────────────
  //
  // Yesid: «SI SE PODRIA COLOCAR ESE EXPORT CON LOS OID EN EL MOTOR», y luego «dale,
  // hágalo primero». Con lo listo de un libro (POST …/masivo-del-ing) o con un export de
  // SEGUIMIENTO que se sube aparte (POST /entrada-unica/masivo-del-ing), el motor arma el
  // ZIP: un MASIVO por entidad (CO-26 a CO-30), su correo, el REVISAR y el LEAME
  // (`app/services/masivo_del_ing.py`). No envía nada.

  // Puro: lo que dice el aviso al bajar el ZIP, con lo que el motor manda en las cabeceras.
  function resumenMasivo(cabecera) {
    function n(k) {
      return Number(cabecera('X-Masivo-' + k) || 0);
    }
    var facturas = n('Facturas');
    var partes = [];
    if (facturas) {
      partes.push(
        'MASIVO listo: ' + V2.num(facturas) + (facturas === 1 ? ' factura' : ' facturas') + ' (' + V2.num(n('Renglones')) +
          ' ítems) en ' + V2.num(n('Archivos')) + ' archivo(s) de ' + V2.num(n('Entidades')) + ' entidad(es), con el correo para el Ing. Nelson.'
      );
    } else {
      partes.push('Ninguna factura tiene listos todos sus renglones: no hay MASIVO para mandar.');
    }
    if (n('Por-Revisar')) {
      partes.push(
        V2.num(n('Por-Revisar')) + ' renglones de ' + V2.num(n('Facturas-Por-Revisar')) +
          ' facturas quedaron en el REVISAR del ZIP, cada uno con su motivo.'
      );
    }
    if (n('Ya-Salieron')) partes.push(V2.num(n('Ya-Salieron')) + ' facturas ya habían salido en un MASIVO anterior y no van otra vez.');
    if (n('Quejas')) partes.push('OJO: la comprobación del archivo encontró algo. Lea el LEAME antes de mandarlo.');
    return { texto: partes.join(' '), tipo: n('Quejas') ? 'error' : facturas ? 'ok' : 'aviso' };
  }

  // Puro: los MASIVO que ya salieron de este libro (`resultado.masivos_del_ing`).
  function masivosAnterioresHtml(lista) {
    if (!lista || !lista.length) return '';
    return (
      '<p class="v2-tenue">Ya salieron de este libro: ' +
      lista
        .map(function (x) {
          return esc(fechaHora(x.en)) + (x.por ? ' (' + esc(x.por) + ')' : '') + ', ' + V2.num(x.facturas || 0) + ' facturas';
        })
        .join('; ') +
      '. Esas facturas no van otra vez.</p>'
    );
  }

  // `d`: el proceso del libro; null para subir un export de SEGUIMIENTO aparte.
  function ventanaMasivo(d) {
    var anteriores = d ? (d.resultado || {}).masivos_del_ing || [] : [];
    var v = V2.ventana(
      'MASIVO para el Ing. Nelson',
      '<form class="fx-form">' +
        (d
          ? '<p>El archivo del trámite de objeciones que el Ing. Nelson sube a DGH, con lo que el motor tiene <b>listo</b> de «' +
            esc(d.archivo_nombre) + '»: las hojas I y R tal cual, con la respuesta de cada Oid, el código y el valor aceptado en 0.</p>'
          : '<p>Para las glosas que no entraron por «Subir Excel»: suba el export de <b>SEGUIMIENTO</b> de DGH, con ' +
            'ListadoConceptos.Oid. El motor le pone a cada renglón la respuesta que tiene para ese Oid.</p>' +
            '<label class="v2-campo">Export de SEGUIMIENTO (.xlsx)<input type="file" name="archivo" accept=".xlsx,.xlsm" required/></label>') +
        '<label class="v2-campo">Fecha de cargue<input type="date" name="fecha" value="' + V2.hoyISO() + '" required/></label>' +
        masivosAnterioresHtml(anteriores) +
        (anteriores.length
          ? '<label class="eu-check"><input type="checkbox" name="incluir"/><span>Incluir también las que ya salieron (por ejemplo, si el cargue falló y hay que mandarlo otra vez).</span></label>'
          : '') +
        '<ul class="rf-motivos"><li>Una factura va solo si todos sus renglones están listos. Lo demás queda en el REVISAR, con su motivo.</li>' +
        '<li>Un MASIVO por entidad, de máximo 400 facturas, con su correo.</li>' +
        '<li>No envía nada. Antes de mandarlo, saque las facturas que las médicas ya trabajaron en DGH.</li></ul>' +
        '<div class="v2-error oculto" role="alert"></div>' +
        '<div class="v2-ventana-pie"><button type="button" class="btn-secondary" data-cancelar>Cancelar</button>' +
        '<button type="submit" class="btn-primary">' + V2.icono('descargar') + ' Bajar el MASIVO</button></div></form>'
    );
    var form = v.cuerpo.querySelector('form');
    var err = form.querySelector('.v2-error');
    form.querySelector('[data-cancelar]').onclick = v.cerrar;
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      var b = form.querySelector('[type="submit"]');
      var antes = b.innerHTML;
      b.disabled = true;
      b.textContent = 'Armando el MASIVO…';
      err.classList.add('oculto');
      var pedido;
      if (d) {
        pedido = api('/entrada-unica/procesos/' + d.id + '/masivo-del-ing', {
          method: 'POST',
          blob: true,
          body: { fecha_cargue: form.fecha.value || null, incluir_ya_salieron: !!(form.incluir && form.incluir.checked) },
        });
      } else {
        var fd = new FormData();
        fd.append('archivo', form.archivo.files[0]);
        if (form.fecha.value) fd.append('fecha_cargue', form.fecha.value);
        pedido = api('/entrada-unica/masivo-del-ing', { method: 'POST', body: fd, blob: true });
      }
      pedido
        .then(function (r) {
          V2.bajar(r.blob, r.nombre || 'MASIVO ING.zip');
          var res = resumenMasivo(r.cabecera);
          V2.aviso(res.texto, res.tipo, 15000);
          v.cerrar();
          if (d) releerMasivosAnteriores(d);
        })
        .catch(function (ex) {
          err.textContent = (ex && ex.message) || String(ex);
          err.classList.remove('oculto');
          b.disabled = false;
          b.innerHTML = antes;
        });
    });
  }

  // Lo que ya salió queda en el proceso: se vuelve a leer para la próxima ventana.
  function releerMasivosAnteriores(d) {
    api('/entrada-unica/procesos/' + d.id)
      .then(function (nd) {
        d.resultado = nd.resultado;
        d.historial = nd.historial;
      })
      .catch(function () {}); // adorno: sin esto, la próxima ventana no lista el último; el motor igual no lo repite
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
      (tieneRobotPorFactura(r)
        ? 'MUTUAL SER se revisa y se envía aquí mismo, factura por factura (arriba). Las demás, en la tarjeta de su robot, en «Automatización».'
        : 'Los envíos se autorizan factura por factura en la tarjeta de cada robot, en «Automatización».') +
      '</p></div>' +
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

  // ── El paquete de COOSALUD (03-12-2026, CO-32) ─────────────────────
  //
  // Yesid: «quiero que todo eso que hacemos por fuera el motor lo haga
  // directamente» y «que todo esto no sea aparte que se integre bien con lo que
  // ya tenemos hoy en el motor». El ZIP de VCO entra por esta misma casilla y el
  // motor lo arma por detrás (app/services/paquete_coosalud.py): consolidados,
  // planilla de VCO verificada, plazos, listas, piloto, SOPORTES y el Excel de
  // CALIDAD. La radicación sale de los libros de Cartera (CO-04), nunca de VCO.
  var PAQUETE = 'PAQUETE_COOSALUD';

  function esPaquete(d) {
    return !!d && d.tipo_archivo === PAQUETE;
  }

  function filasHtml(cabeza, filas) {
    return (
      '<div class="tbl-wrap"><table class="v2-tabla v2-tabla-densa"><thead><tr>' + cabeza + '</tr></thead><tbody>' +
      filas.join('') + '</tbody></table></div>'
    );
  }

  // Puro: los pasos de un paquete.
  function pasosPaqueteHtml(d) {
    var r = d.resultado || {};
    var ver = r.verificacion || {};
    var rad = r.radicacion || {};
    var obj = r.objeciones || {};
    var mas = r.masivo || {};
    var gi = r.gi || {};
    var hecho = d.estado === 'TERMINADO';
    var pasos = [
      { t: 'Recibido', ok: true, d: tamano(d.archivo_bytes) },
      { t: 'Consolidado', ok: hecho, d: hecho ? V2.num((r.lotes || []).length) + ' lote(s) de 300' : '' },
      { t: 'Radicación de Cartera', ok: hecho && !!rad.con, d: hecho ? V2.num(rad.con || 0) + ' de ' + V2.num(r.facturas || 0) + ' facturas' : '' },
      { t: 'Planilla de VCO', ok: hecho && !!ver.verde, d: hecho ? (rad.planilla ? (ver.verde ? 'Verificada: VERDE' : 'ROJO') : 'No salió') : '' },
      { t: 'Entrega', ok: hecho, d: hecho ? V2.num((r.archivos || []).length) + ' archivos' : '' },
      { t: 'OBJECIONES para DGH', ok: hecho && obj.estado === 'LISTO' && !!obj.verde, d: hecho ? pasoObjeciones(obj) : '' },
      { t: 'MASIVO para el Ing.', ok: hecho && mas.estado === 'LISTO' && !!mas.verde, d: hecho ? pasoMasivo(mas) : '' },
      { t: 'GI y su carpeta', ok: hecho && !!gi.resultado && !giEnCurso(r), d: hecho ? pasoGi(gi) : '' },
    ];
    return (
      '<ol class="rd-camino eu-pasos" aria-label="Lo que hizo el motor con el paquete">' +
      pasos.map(function (p) {
        return '<li class="rd-paso ' + (p.ok ? 'rd-azul' : 'rf-paso-luego') + '"><span class="rd-paso-k">' + (p.ok ? '✓ ' : '') + esc(p.t) +
          '</span><small>' + esc(p.d || '') + '</small></li>';
      }).join('') +
      '</ol>'
    );
  }

  var NOMBRE_LOTE = {
    EN_COLA: 'En la cola',
    EN_PROCESO: 'El robot está en él',
    COMPLETADO: 'Terminado',
    COMPLETADO_CON_PENDIENTES: 'Terminado con pendientes',
    ERROR: 'Con error',
  };
  var TONO_LOTE = { EN_COLA: 'azul', EN_PROCESO: 'azul', COMPLETADO: 'verde', COMPLETADO_CON_PENDIENTES: 'ambar', ERROR: 'rojo' };

  function loteActivo(r) {
    return (r.lotes_vco_vivos || []).filter(function (l) { return l.estado === 'EN_COLA' || l.estado === 'EN_PROCESO'; })[0] || null;
  }

  // Puro: «Contestar en VCO» (Parte 2 de CO-32). Por la cola de Lotes de siempre:
  // primero el piloto de una factura (CO-10) y, revisado en el portal, el resto.
  function vcoHtml(r) {
    var rad = r.radicacion || {};
    var ver = r.verificacion || {};
    var lotes = r.lotes_vco_vivos || [];
    var activo = loteActivo(r);
    var piloto = lotes.filter(function (l) { return l.piloto; }).slice(-1)[0];
    var resto = lotes.filter(function (l) { return !l.piloto; }).slice(-1)[0];
    var accion;
    if (!rad.planilla || !ver.verde) {
      accion = '<p class="v2-tenue">Se manda cuando la planilla de VCO esté en VERDE.</p>';
    } else if (activo) {
      accion = '<p role="status">El robot del PC tiene el lote <b>#' + esc(activo.id) + '</b> (' + esc(NOMBRE_LOTE[activo.estado] || activo.estado) +
        '). Esta parte se actualiza sola; puede seguir trabajando.</p>';
    } else if (!piloto || (piloto.estado === 'ERROR' && !resto)) {
      accion = '<button type="button" class="btn-primary" id="eu-paq-vco">' + V2.icono('enviar') + ' Mandar el piloto a VCO' +
        (r.piloto ? ' (' + esc(r.piloto.factura) + ')' : '') + '</button>' +
        '<p class="v2-tenue">El robot del PC contesta solo esa factura y toma el pantallazo del cierre. Mírela en el portal antes de mandar el resto (CO-10).</p>';
    } else if (!resto) {
      accion = '<label class="eu-check"><input type="checkbox" id="eu-paq-vco-revise"/> Ya revisé en el portal la factura piloto ' + esc(piloto.piloto) + '</label> ' +
        '<button type="button" class="btn-primary" id="eu-paq-vco-resto" disabled>' + V2.icono('enviar') + ' Mandar el resto a VCO</button>';
    } else {
      accion = '<p class="v2-tenue">El resto ya salió (lote #' + esc(resto.id) + '). Lo que quede pendiente se ve, factura por factura, en ' +
        '<a href="#/radicar">Radicar respuestas en portales</a>.</p>';
    }
    var filas = lotes.map(function (l) {
      return '<tr><td>#' + esc(l.id) + '</td><td>' + (l.piloto ? 'Piloto: ' + esc(l.piloto) : 'El resto') + '</td><td>' +
        tag(NOMBRE_LOTE[l.estado] || l.estado, TONO_LOTE[l.estado]) + '</td><td class="num">' + V2.num(l.listas) + ' de ' + V2.num(l.facturas) +
        '</td><td class="num">' + V2.num(l.con_novedad) + '</td></tr>';
    });
    return (
      '<section aria-labelledby="eu-paq-vco-t"><h3 class="eu-sub" id="eu-paq-vco-t">Contestar en VCO <small class="v2-tenue">por la cola de Lotes, con el robot del PC</small></h3>' +
      (filas.length ? filasHtml('<th>Lote</th><th>Qué lleva</th><th>Cómo va</th><th class="num">Contestadas</th><th class="num">Con novedad</th>', filas) : '') +
      '<div class="eu-botones">' + accion + '</div></section>'
    );
  }

  // ── OBJECIONES para DGH desde el paquete (Parte 3 de CO-32) ──────────
  //
  // Con la base de DGH de las facturas del paquete (CO-16: sin base no se sube),
  // que busca el robot del PC o se sube aquí, un OBJECIONES por lote de 300 con el
  // verificador (CO-24): el de un lote en ROJO no se descarga. Si DGH devuelve
  // errores, se sube su Excel y sale otra vez el lote COMPLETO (DGH-01).
  var NOMBRE_TRABAJO = {
    PENDIENTE: 'En la cola del PC',
    RECLAMADO: 'El robot la está buscando',
    TERMINADO: 'Terminó',
    ERROR: 'Con error',
    CANCELADO: 'Cancelado',
  };

  function pasoObjeciones(o) {
    if (o.estado === 'ARMANDO') return 'Armando…';
    if (o.estado === 'ERROR') return 'No salieron';
    if (o.estado === 'LISTO') return o.verde ? 'VERDE' : 'ROJO';
    return o.base_actual ? 'Falta armarlos' : 'Falta la base de DGH';
  }

  function buscandoBase(o) {
    var t = o.trabajo_base;
    return !!t && (t.estado === 'PENDIENTE' || t.estado === 'RECLAMADO');
  }

  function objecionesEnCurso(r) {
    var o = r.objeciones || {};
    return o.estado === 'ARMANDO' || buscandoBase(o);
  }

  function nombreDeRuta(ruta) {
    return String(ruta || '').split('/').pop();
  }

  function bajarObj(ruta, texto) {
    return '<button type="button" class="v2-btn-fila" data-obj-archivo="' + esc(ruta) + '">' + V2.icono('descargar') + ' ' + esc(texto) + '</button>';
  }

  // Puro: lo que se subió de DGH y la orden del auditor.
  function erroresDghHtml(o) {
    var lotes = (o.lotes || []).map(function (l) { return '<option>' + esc(l.nombre) + '</option>'; }).join('');
    var orden = o.orden_sacar_no_seleccionables;
    var previos = (o.errores_dgh || []).map(function (e) {
      var partes = [];
      if (e.no_asociados) partes.push(V2.num(e.no_asociados) + ' servicio(s) que la cuenta no tiene');
      if (e.no_seleccionables) partes.push(V2.num(e.no_seleccionables) + ' no seleccionable(s)');
      if (e.ya_objetadas) partes.push(V2.num(e.ya_objetadas) + ' ya objetada(s)');
      if (e.de_valor) partes.push(V2.num(e.de_valor) + ' de valor');
      if (e.otros) partes.push(V2.num(e.otros) + ' de otro tipo');
      return '<li>' + esc(e.archivo) + ' (' + esc(e.lote) + '): ' + esc(partes.join(' · ') || 'sin errores reconocidos') + '</li>';
    }).join('');
    return (
      '<details class="eu-historial" id="eu-obj-errores"><summary>DGH devolvió errores, o hay facturas ya objetadas</summary>' +
      '<form id="eu-obj-errores-form" class="eu-form">' +
      '<label>Lote que se cargó <select name="lote">' + lotes + '</select></label>' +
      '<label>Excel de errores que devolvió DGH <input type="file" name="errores" accept=".xlsx" required/></label>' +
      (orden
        ? '<p class="v2-tenue">Orden de sacar las «no seleccionables»: la dio ' + esc(orden.por) + ' (DGH-01, DGH-14).</p>'
        : '<label class="eu-check"><input type="checkbox" name="sacar"/> Sacar del archivo las facturas que DGH contestó «no se encontraron ' +
          'servicios seleccionables», para digitarlas a mano en DGH (DGH-01, DGH-14)</label>') +
      '<p class="v2-tenue">El motor arma otra vez el archivo COMPLETO, que se sube entero (DGH-01). El servicio que DGH dice que la ' +
      'cuenta no tiene se completa en otro renglón de la factura (CO-24), y la factura que DGH dice que ya está objetada sale sola.</p>' +
      '<button type="submit" class="btn-primary">' + V2.icono('regenerar') + ' Volver a armar con los errores</button></form>' +
      '<form id="eu-obj-ya-form" class="eu-form">' +
      '<label>Facturas que ya están objetadas en DGH (TXT, una por renglón) <input type="file" name="ya" accept=".txt" required/></label>' +
      '<p class="v2-tenue">No se repiten: DGH rechaza el cargue entero si va una ya objetada (CO-22).' +
      (o.ya_objetadas_total ? ' Este paquete ya tiene ' + V2.num(o.ya_objetadas_total) + '.' : '') + '</p>' +
      '<button type="submit" class="btn-secondary">' + V2.icono('regenerar') + ' Volver a armar sin ellas</button></form>' +
      (previos ? '<p class="v2-tenue">Errores de DGH que ya se subieron:</p><ul class="eu-avisos v2-tenue">' + previos + '</ul>' : '') +
      '</details>'
    );
  }

  // Puro: «OBJECIONES para DGH» del paquete.
  function objecionesHtml(r) {
    var o = r.objeciones || {};
    var base = o.base_actual;
    var t = o.trabajo_base;
    var buscando = buscandoBase(o);
    var lineas = [];
    lineas.push(
      base
        ? '<p>Base de DGH: <b>' + esc(base.nombre) + '</b> (' + esc(tamano(base.bytes)) + ').</p>'
        : '<p>Para los OBJECIONES hace falta la base de DGH de las ' + V2.num(r.facturas || 0) +
          ' facturas del paquete: sin base no se arma (CO-16). El robot del PC la busca en Descargas, el Escritorio y Documentos, o se sube aquí.</p>'
    );
    if (t) {
      lineas.push(
        '<p role="status" class="v2-tenue">Robot del PC, trabajo #' + esc(t.id) + ': <b>' + esc(NOMBRE_TRABAJO[t.estado] || t.estado) + '</b>' +
          (t.progreso && buscando ? ' · ' + esc(t.progreso) : '') +
          (t.estado === 'ERROR' && t.error ? ' · ' + esc(t.error) : '') +
          (buscando ? '. Cuando la suba, los OBJECIONES se arman solos.' : '') + '</p>'
      );
    }
    var acciones;
    if (o.estado === 'ARMANDO') {
      acciones = '<p role="status"><b>Armando los OBJECIONES…</b> ' + esc(o.paso || '') + ' Esta parte se actualiza sola.</p>';
    } else {
      acciones =
        '<button type="button" class="btn-secondary" id="eu-obj-buscar"' + (buscando ? ' disabled' : '') + '>' + V2.icono('buscar') + ' Buscar la base en el PC</button> ' +
        '<button type="button" class="btn-secondary" id="eu-obj-subir">' + V2.icono('subir') + ' Subir la base</button>' +
        (base
          ? ' <button type="button" class="btn-primary" id="eu-obj-armar">' + V2.icono('regenerar') +
            ((o.lotes || []).length ? ' Volver a armar los OBJECIONES' : ' Armar los OBJECIONES') + '</button>'
          : '');
    }
    var cuerpo = '';
    if (o.estado === 'ERROR') {
      cuerpo += '<div class="eu-falta" role="alert"><b>No salieron los OBJECIONES.</b> ' + esc(o.error || '') + '</div>';
    }
    if (o.estado === 'LISTO' && (o.lotes || []).length) {
      var filas = o.lotes.map(function (l) {
        var confirmar = [
          l.completados ? V2.num(l.completados) + ' completados' : '',
          l.reubicados ? V2.num(l.reubicados) + ' reubicados' : '',
          l.ajustados ? V2.num(l.ajustados) + ' con valor ajustado' : '',
        ].filter(Boolean).join(' · ');
        return '<tr><td><b>' + esc(l.nombre) + '</b></td><td class="num">' + V2.num(l.facturas) + ' de ' + V2.num(l.facturas_lote) +
          '</td><td class="num">' + V2.num(l.filas) + '</td><td class="num">' + V2.cop(l.valor) + '</td><td>' +
          (l.objeciones ? tag(l.verde ? 'VERDE' : 'ROJO', l.verde ? 'verde' : 'rojo') : tag('Sin archivo', 'gris')) +
          '</td><td class="eu-texto">' + esc(confirmar || '—') + '</td><td>' +
          (l.objeciones && l.verde ? bajarObj(l.objeciones, 'OBJECIONES') + ' ' : '') +
          (l.revisar ? bajarObj(l.revisar, 'REVISAR') : '') + '</td></tr>';
      });
      cuerpo += filasHtml(
        '<th>Lote</th><th class="num">Facturas</th><th class="num">Renglones</th><th class="num">Valor</th><th>Verificador</th>' +
          '<th>Confirmar en el REVISAR (CO-19)</th><th>Bajar</th>',
        filas
      );
      o.lotes.filter(function (l) { return l.objeciones && !l.verde; }).forEach(function (l) {
        cuerpo += '<div class="eu-falta" role="alert"><b>El ' + esc(l.nombre) + ' dio ROJO: no se sube a DGH (CO-24).</b><ul class="eu-avisos">' +
          (l.lineas || []).map(function (x) { return '<li>' + esc(x) + '</li>'; }).join('') + '</ul></div>';
      });
      var f = o.faltan || {};
      if (f.facturas) {
        cuerpo += '<div class="eu-falta" role="alert"><b>' + V2.num(f.facturas) + ' factura(s) no están en la base de DGH</b> (' + V2.cop(f.valor) +
          '): quedan fuera del OBJECIONES (CO-21). Baje de DGH la base de la ' + esc(f.desde) + ' a la ' + esc(f.hasta) +
          ' y vuelva a buscarla, o súbala. ' + (f.txt ? bajarObj(f.txt, 'La lista') : '') + '</div>';
      }
      if ((o.no_seleccionables || []).length && !o.sacar_no_seleccionables) {
        cuerpo += '<div class="eu-falta" role="alert"><b>DGH contestó «no se encontraron servicios seleccionables»</b> en ' +
          esc(o.no_seleccionables.join(', ')) + '. Siguen en el archivo y el verificador da ROJO: sacarlas, para digitarlas a mano en DGH, ' +
          'lo ordena usted (DGH-01, DGH-14), con la casilla de abajo.</div>';
      }
      cuerpo += '<div class="eu-botones"><button type="button" class="btn-secondary" id="eu-obj-zip">' + V2.icono('descargar') +
        ' Bajar los OBJECIONES</button> ' + bajarObj(o.leeme || 'LEEME OBJECIONES.txt', 'LEEME') + '</div>' +
        '<p class="v2-tenue fx-nota">Cada lote se sube a DGH por separado y completo (DGH-02). Antes de subir, confirme en el REVISAR ' +
        'los renglones completados, reubicados y con valor ajustado: esos sí van en el archivo (CO-19).</p>' +
        erroresDghHtml(o);
    }
    return (
      '<section aria-labelledby="eu-paq-obj-t"><h3 class="eu-sub" id="eu-paq-obj-t">OBJECIONES para DGH <small class="v2-tenue">' +
      'uno por lote de 300, cruzado con la base de DGH y revisado por el verificador</small></h3>' +
      lineas.join('') + '<div class="eu-botones">' + acciones + '</div>' + cuerpo + '</section>'
    );
  }

  // ── El MASIVO para el Ing. desde el paquete (Parte 4 de CO-32) ──────
  //
  // Con el export de SEGUIMIENTO de DGH (con ListadoConceptos.Oid), bajado después
  // del cargue de los OBJECIONES: la respuesta de cada concepto sale de la misma
  // regla de la planilla de VCO y de la misma radicación de Cartera (CO-25); valor
  // aceptado 0 (CO-28); la calidad a tiempo va sin respuesta médica (CO-29); de a
  // 400 facturas (CO-27). El correo para el Ing. sale listo para copiar (CO-30).
  var NOMBRE_GRUPO = {
    sin_analizar: 'sin analizar',
    sin_calificar: 'sin calificar',
    no_listo: 'NO LISTO',
    listo: 'LISTO sin radicar',
    respondida: 'respondidas',
    radicada: 'radicadas',
    cerrada: 'cerradas',
  };

  function pasoMasivo(m) {
    if (m.estado === 'ARMANDO') return 'Armando…';
    if (m.estado === 'ERROR') return 'No salió';
    if (m.estado === 'LISTO') return m.verde ? 'VERDE' : 'ROJO';
    return m.export_actual ? 'Falta armarlo' : 'Falta el export de SEGUIMIENTO';
  }

  function masivoEnCurso(r) {
    return (r.masivo || {}).estado === 'ARMANDO';
  }

  function bajarMas(ruta, texto) {
    return '<button type="button" class="v2-btn-fila" data-mas-archivo="' + esc(ruta) + '">' + V2.icono('descargar') + ' ' + esc(texto) + '</button>';
  }

  // Puro: «MASIVO para el Ing.» del paquete.
  function masivoHtml(r) {
    var m = r.masivo || {};
    var exp = m.export_actual;
    var cabeza =
      '<p>Cuando los OBJECIONES ya entraron a DGH, baje de DGH el export de SEGUIMIENTO (con ListadoConceptos.Oid) y súbalo aquí. ' +
      'Cada concepto lleva la respuesta de la planilla de VCO, con la misma radicación de Cartera (CO-25), valor aceptado 0 (CO-28) ' +
      'y de a 400 facturas por archivo (CO-27).</p>';
    if (m.con_radicacion === false) {
      cabeza += '<div class="eu-falta" role="alert"><b>Este paquete no tiene guardada su radicación de Cartera.</b> Oprima ' +
        '«Volver a armar» y después arme el MASIVO.</div>';
    }
    var form;
    if (m.estado === 'ARMANDO') {
      form = '<p role="status"><b>Armando el MASIVO…</b> ' + esc(m.paso || '') + ' Esta parte se actualiza sola.</p>';
    } else {
      form =
        '<form id="eu-mas-form" class="eu-form">' +
        '<label>Export de SEGUIMIENTO de DGH' + (exp ? ' (ya está «' + esc(exp.nombre) + '»: suba otro solo si cambió)' : '') +
        ' <input type="file" name="export" accept=".xlsx"' + (exp ? '' : ' required') + '/></label>' +
        '<label>Fecha del cargue (la de FECHA DE CARGUE) <input type="date" name="fecha" value="' + esc(m.fecha_cargue || V2.hoyISO()) + '" required/></label>' +
        '<label>Respuesta para la calidad a tiempo (opcional; la deciden las médicas, P-10) <textarea name="calidad" rows="2" maxlength="4000" ' +
        'placeholder="Sin texto, la calidad a tiempo va dentro del lote sin respuesta médica (CO-29)">' + esc(m.texto_calidad || '') + '</textarea></label>' +
        '<div class="eu-botones"><button type="submit" class="btn-primary">' + V2.icono('regenerar') +
        (m.estado === 'LISTO' ? ' Volver a armar el MASIVO' : ' Armar el MASIVO') + '</button></div></form>';
    }
    var cuerpo = '';
    if (m.estado === 'ERROR') {
      cuerpo += '<div class="eu-falta" role="alert"><b>No salió el MASIVO.</b> ' + esc(m.error || '') + '</div>';
    }
    if (m.estado === 'LISTO' && (m.archivos || []).length) {
      var filas = m.archivos.map(function (a) {
        return '<tr><td><b>' + esc(a.nombre) + '</b></td><td class="num">' + V2.num(a.facturas) + '</td><td class="num">' + V2.num(a.conceptos) +
          '</td><td class="num">' + V2.cop(a.valor) + '</td><td>' + tag(a.verde ? 'VERDE' : 'ROJO', a.verde ? 'verde' : 'rojo') + '</td><td>' +
          (a.verde ? bajarMas(a.ruta, 'Bajar') : '') + '</td></tr>';
      });
      cuerpo += filasHtml(
        '<th>Archivo</th><th class="num">Facturas</th><th class="num">Ítems</th><th class="num">Valor</th><th>Revisión</th><th></th>',
        filas
      );
      m.archivos.filter(function (a) { return !a.verde; }).forEach(function (a) {
        cuerpo += '<div class="eu-falta" role="alert"><b>' + esc(a.nombre) + ' salió en ROJO: no se manda.</b><ul class="eu-avisos">' +
          (a.quejas || []).map(function (q) { return '<li>' + esc(q) + '</li>'; }).join('') + '</ul></div>';
      });
      cuerpo += '<p>RE9502 (extemporáneas): <b>' + V2.num(m.extemporaneas || 0) + '</b> · RE9901 (a tiempo): <b>' + V2.num(m.a_tiempo || 0) + '</b>' +
        (m.calidad_sin_respuesta ? ' · Calidad a tiempo sin respuesta médica (CO-29): <b>' + V2.num(m.calidad_sin_respuesta) + '</b>' : '') + '</p>';
      var noVan = Object.keys(m.no_van || {}).map(function (k) { return '<li>' + esc(k) + ': ' + V2.num(m.no_van[k]) + '</li>'; }).join('');
      if (noVan) cuerpo += '<p class="v2-tenue">No van en el MASIVO:</p><ul class="eu-avisos v2-tenue">' + noVan + '</ul>';
      var ban = m.bandeja || {};
      if (ban.conceptos) {
        var grupos = Object.keys(ban.grupos || {}).map(function (k) { return V2.num(ban.grupos[k]) + ' ' + (NOMBRE_GRUPO[k] || k); }).join(', ');
        cuerpo += '<p class="v2-tenue">En la bandeja del motor están ' + V2.num(ban.en_la_bandeja || 0) + ' de ' + V2.num(ban.conceptos) +
          ' conceptos' + (grupos ? ': ' + esc(grupos) : '') + '. El MASIVO no los cambia: eso se hace en «La bandeja del motor», abajo (P-300).</p>';
      }
      if (m.verde && m.correo) {
        cuerpo += '<label class="eu-form">El correo para el Ing. (CO-30) <textarea id="eu-mas-correo" rows="9" readonly>' + esc(m.correo) + '</textarea></label>';
      }
      cuerpo += '<div class="eu-botones">' +
        (m.verde && m.correo ? '<button type="button" class="btn-secondary" id="eu-mas-copiar">' + V2.icono('copiar') + ' Copiar el correo</button> ' : '') +
        '<button type="button" class="btn-secondary" id="eu-mas-zip">' + V2.icono('descargar') + ' Bajar el MASIVO</button> ' +
        (m.revisar_archivo ? bajarMas(m.revisar_archivo, 'REVISAR') + ' ' : '') +
        bajarMas(m.leame || 'LEAME MASIVO.txt', 'LEAME') + '</div>';
    }
    return (
      '<section aria-labelledby="eu-paq-mas-t"><h3 class="eu-sub" id="eu-paq-mas-t">MASIVO para el Ing. <small class="v2-tenue">' +
      'el trámite de las objeciones en DGH, con su correo (CO-26 a CO-30)</small></h3>' + cabeza + form + cuerpo + '</section>'
    );
  }

  // ── El GI y su carpeta desde el paquete (Parte 5 de CO-32) ─────────
  //
  // El GI lo da el auditor y se usa tal cual (G-19). El motor arma el Excel de entrada
  // con las facturas que se contestaron en VCO (las que tienen la radicación de Cartera)
  // y el robot del PC arma, como siempre, la carpeta del GI: SOPORTES con los
  // pantallazos de cierre de VCO y el PDF (CO-31). Al terminar le devuelve al motor el
  // control: qué factura quedó con pantallazo y cuál sin él.
  function giEnCurso(r) {
    var t = (r.gi || {}).trabajo;
    return !!t && (t.estado === 'PENDIENTE' || t.estado === 'RECLAMADO');
  }

  function pasoGi(g) {
    var t = g.trabajo || {};
    if (!g.gi) return 'Falta el GI';
    if (t.estado === 'PENDIENTE' || t.estado === 'RECLAMADO') return 'En el PC…';
    if (g.resultado) return g.gi + (g.resultado.sin ? ' · ' + V2.num(g.resultado.sin) + ' sin pantallazo' : '');
    if (t.estado === 'ERROR' || t.estado === 'CANCELADO') return 'No salió la carpeta';
    return 'Falta la carpeta';
  }

  function bajarGi(ruta, texto) {
    return '<button type="button" class="v2-btn-fila" data-gi-archivo="' + esc(ruta) + '">' + V2.icono('descargar') + ' ' + esc(texto) + '</button>';
  }

  // Puro: «El GI y su carpeta» del paquete.
  function giHtml(r) {
    var g = r.gi || {};
    var t = g.trabajo;
    var enCurso = giEnCurso(r);
    var res = g.resultado;
    var cabeza =
      '<p>Cuando terminen las ventanas de VCO, escriba el GI que le dieron para este paquete: se usa tal cual (G-19). El motor arma ' +
      'el Excel de entrada con las facturas que se contestaron en VCO, y el robot del PC arma la carpeta del GI, con SOPORTES (los ' +
      'pantallazos de cierre de VCO) y el PDF (CO-31).</p>';
    if (g.con_facturas === false) {
      cabeza += '<div class="eu-falta" role="alert"><b>Este paquete no tiene guardado lo de cada factura.</b> Oprima «Volver a armar» ' +
        'y después pida la carpeta del GI.</div>';
    }
    var lineas = '';
    if (g.gi) {
      lineas += '<p>GI <b>' + esc(g.gi) + '</b> para <b>' + V2.num(g.facturas || 0) + '</b> factura(s)' +
        (g.pedido_por ? ' (lo dio ' + esc(g.pedido_por) + (g.pedido_en ? ' el ' + esc(fechaHora(g.pedido_en)) : '') + ')' : '') + '. ' +
        (g.con_consecutivo
          ? 'CONSECUTIVO DGH: ' + V2.num(g.con_consecutivo) + ' de ' + V2.num(g.facturas || 0) + ', del export de SEGUIMIENTO del MASIVO.'
          : 'Va sin CONSECUTIVO DGH: no se ha subido el export de SEGUIMIENTO (se sube en el MASIVO).') + '</p>';
      if (g.sin_radicacion) {
        lineas += '<p class="v2-tenue">' + V2.num(g.sin_radicacion) + ' factura(s) sin la radicación de Cartera no llevan GI: no se contestaron en VCO.</p>';
      }
    }
    if (t) {
      var nombre = t.estado === 'RECLAMADO' ? 'El robot la está armando' : NOMBRE_TRABAJO[t.estado] || t.estado;
      lineas += '<p role="status" class="v2-tenue">Robot del PC, trabajo #' + esc(t.id) + ': <b>' + esc(nombre) + '</b>' +
        (t.progreso && enCurso ? ' · ' + esc(t.progreso) : '') +
        (t.estado === 'ERROR' && t.error ? ' · ' + esc(t.error) : '') +
        (enCurso ? '. Esta parte se actualiza sola.' : '') + '</p>';
    }
    var form =
      '<form id="eu-gi-form" class="eu-form">' +
      '<label>GI del paquete <input type="text" name="gi" maxlength="40" autocomplete="off" placeholder="GI-33-5701-2026" value="' +
      esc(g.gi || '') + '" required' + (enCurso ? ' disabled' : '') + '/></label>' +
      '<div class="eu-botones"><button type="submit" class="btn-primary"' + (enCurso || g.con_facturas === false ? ' disabled' : '') + '>' +
      V2.icono('archivo') + (res ? ' Volver a armar la carpeta del GI en el PC' : ' Armar la carpeta del GI en el PC') + '</button>' +
      (g.excel ? ' ' + bajarGi(g.excel, 'Excel de entrada') : '') + '</div></form>';
    var cuerpo = '';
    if (res) {
      // PRI-02: el gestor no ve rutas; se nombra la carpeta y dónde quedó.
      var partes = String(res.carpeta_pc || '').split(/[\\/]+/).filter(Boolean);
      cuerpo += '<p>La carpeta <b>' + esc(partes[partes.length - 1] || g.gi || '') + '</b> quedó en el PC' +
        (partes.length > 1 ? ', dentro de «' + esc(partes[partes.length - 2]) + '»' : '') + (res.pdf ? ', con <b>' + esc(res.pdf) + '</b>' : ', sin PDF') +
        '. Con pantallazo de cierre: <b>' + V2.num(res.con || 0) + '</b> · sin él: <b>' + V2.num(res.sin || 0) + '</b>' +
        (res.revisar ? ' · para revisar en el control: <b>' + V2.num(res.revisar) + '</b>' : '') + '.</p>';
      if (res.sin) {
        var lista = res.sin_lista || [];
        cuerpo += '<div class="eu-falta" role="alert"><b>' + V2.num(res.sin) + ' factura(s) sin pantallazo de cierre de VCO.</b> Van con el GI, ' +
          'pero sin la fecha ni el medio de notificación: el robot no los inventa. ' + esc(lista.join(', ')) + (res.sin > lista.length ? ' …' : '') + '</div>';
      }
      cuerpo += '<div class="eu-botones">' + (res.control ? bajarGi(res.control, 'Control del GI') + ' ' : '') +
        (res.excel_gi ? bajarGi(res.excel_gi, 'Excel con el GI') : '') + '</div>' +
        '<p class="v2-tenue fx-nota">El robot no copia la carpeta a Z: (P-12): esa copia, en la carpeta del mes, se hace a mano.</p>';
    }
    return (
      '<section aria-labelledby="eu-paq-gi-t"><h3 class="eu-sub" id="eu-paq-gi-t">El GI y su carpeta <small class="v2-tenue">' +
      'SOPORTES y el PDF, armados por el robot del PC (CO-31)</small></h3>' + cabeza + lineas + form + cuerpo + '</section>'
    );
  }

  // ── La respuesta del paquete en la bandeja del motor (P-300) ─────────
  //
  // Cada concepto del MASIVO que está en la bandeja recibe el código y el texto que
  // fueron a VCO (CO-25), por el camino de la bandeja (PN-82). Lo ya escrito no se toca,
  // ni la calidad a tiempo sin texto (de las médicas). Con el GI y el pantallazo de
  // cierre de VCO (CO-31), la glosa completa queda radicada ante la entidad con esa
  // fecha, y sale del reloj de Vencimientos. Sin pantallazo no se inventa la fecha.
  function bandejaEnCurso(r) {
    return (((r.anotar_bandeja || {}).hecho) || {}).estado === 'ARMANDO';
  }

  function bandejaHtml(r) {
    var v = r.anotar_bandeja || {};
    var b = v.bandeja || {};
    var h = v.hecho;
    var enCurso = !!h && h.estado === 'ARMANDO';
    var listo = !!h && h.estado === 'LISTO';
    var cuerpo;
    if (!v.puede) {
      cuerpo = '<p class="v2-tenue">Se anota cuando el MASIVO esté en VERDE: la respuesta de cada concepto sale de él (CO-25).</p>';
    } else {
      cuerpo =
        '<p>Cada concepto del MASIVO que está en la bandeja recibe el mismo código y el mismo texto que fueron a VCO. No se toca lo ' +
        'que ya tiene escrito, ni la calidad a tiempo sin texto, que es de las médicas.' +
        (b.conceptos ? ' En la bandeja están <b>' + V2.num(b.en_la_bandeja || 0) + '</b> de ' + V2.num(b.conceptos) + ' conceptos del MASIVO.' : '') + '</p>' +
        (v.gi
          ? '<p>Con el <b>' + esc(v.gi) + '</b>: la glosa que quede con todos sus conceptos contestados, y cuya factura tenga el pantallazo de ' +
            'cierre de VCO, queda radicada ante la entidad con la fecha del pantallazo, y sale del reloj de Vencimientos.</p>'
          : v.gi_pedido
            ? '<p class="v2-tenue">El <b>' + esc(v.gi_pedido) + '</b> todavía no tiene su carpeta: las glosas quedan respondidas. Cuando el ' +
              'robot la devuelva, oprima otra vez para dejarlas radicadas.</p>'
            : '<p class="v2-tenue">Todavía sin GI: las glosas quedan respondidas. Cuando el robot devuelva la carpeta del GI, oprima otra vez ' +
              'para dejarlas radicadas.</p>') +
        (enCurso
          ? '<p role="status"><b>Anotando en la bandeja…</b> ' + esc(h.paso || '') + ' Esta parte se actualiza sola.</p>'
          : '<div class="eu-botones"><button type="button" class="btn-primary" id="eu-ban-anotar">' + V2.icono('bandeja') +
            (h ? ' Volver a anotar en la bandeja' : ' Anotar en la bandeja') + '</button></div>');
    }
    if (h && h.estado === 'ERROR') {
      cuerpo += '<div class="eu-falta" role="alert"><b>No se terminó de anotar la bandeja.</b> ' + esc(h.error || '') +
        ' Lo que alcanzó a quedar no se repite: vuelva a oprimir.</div>';
    }
    if (listo) {
      cuerpo += '<p role="status">Anotado el ' + esc(fechaHora(h.hecho_en)) + ' por ' + esc(h.hecho_por || '') + ': <b>' + V2.num(h.escritos || 0) +
        '</b> concepto(s) con la respuesta de VCO' + (h.gi ? ' · <b>' + V2.num(h.radicadas || 0) + '</b> glosa(s) radicada(s) con el ' + esc(h.gi) : '') +
        (h.ya_escritos ? ' · ' + V2.num(h.ya_escritos) + ' ya tenían escrito y no se tocaron' : '') +
        (h.para_las_medicas ? ' · ' + V2.num(h.para_las_medicas) + ' de calidad a tiempo, para las médicas' : '') +
        (h.cerradas ? ' · ' + V2.num(h.cerradas) + ' de glosas ya decididas o radicadas' : '') + '.</p>';
      if (h.sin_cierre_total) {
        var lista = h.sin_cierre || [];
        cuerpo += '<div class="eu-falta" role="alert"><b>' + V2.num(h.sin_cierre_total) + ' factura(s) sin pantallazo de cierre de VCO:</b> ' +
          'quedan respondidas, pero no radicadas, porque no se inventa la fecha. ' + esc(lista.join(', ')) + (h.sin_cierre_total > lista.length ? ' …' : '') + '</div>';
      }
    }
    return (
      '<section aria-labelledby="eu-paq-ban-t"><h3 class="eu-sub" id="eu-paq-ban-t">La bandeja del motor <small class="v2-tenue">' +
      'la respuesta del paquete en cada concepto, y radicadas con el GI (P-300)</small></h3>' + cuerpo + '</section>'
    );
  }

  // Puro: lo que dice la ventana antes de anotar (con el plan que devuelve el motor).
  function preguntaDeLaBandeja(p) {
    if (!p.a_escribir && !p.a_radicar) return null;
    return 'Se escribe la respuesta de VCO en ' + p.a_escribir + ' concepto(s) de la bandeja' +
      (p.gi ? ', y quedan radicadas con el ' + p.gi + ' ' + p.a_radicar + ' glosa(s)' : '') + '.' +
      (p.ya_escritos ? ' ' + p.ya_escritos + ' ya tienen escrito y no se tocan.' : '') +
      (p.para_las_medicas ? ' ' + p.para_las_medicas + ' de calidad a tiempo quedan para las médicas.' : '') +
      (p.sin_cierre_total ? ' ' + p.sin_cierre_total + ' factura(s) sin pantallazo de cierre no se radican.' : '') +
      ' ¿Seguir?';
  }

  // ── La copia del paquete en el PC (CO-02) ────────────────────────────
  //
  // «Guardar en el PC» le pide al robot del PC que deje todo el paquete junto en
  // Documentos, en «COOSALUD <fecha del cargue>». El motor guarda solo los últimos
  // paquetes: la copia del PC es la que queda. Sin rutas en pantalla (PRI-02).
  function alPcEnCurso(r) {
    var t = (r.al_pc || {}).trabajo;
    return !!t && (t.estado === 'PENDIENTE' || t.estado === 'RECLAMADO');
  }

  // Puro: cómo va la copia en el PC.
  function alPcHtml(r) {
    var v = r.al_pc || {};
    var t = v.trabajo;
    var carpeta = v.carpeta || 'COOSALUD <fecha>';
    if (!t) {
      return '<p class="v2-tenue fx-nota">«Guardar en el PC» deja todo junto en Documentos, en «' + esc(carpeta) + '» (CO-02). ' +
        'El motor guarda solo los últimos paquetes: la copia del PC es la que queda.</p>';
    }
    var enCurso = alPcEnCurso(r);
    var nombre = t.estado === 'RECLAMADO' ? 'El robot lo está guardando' : NOMBRE_TRABAJO[t.estado] || t.estado;
    return '<p role="status" class="v2-tenue">En el PC (CO-02), trabajo #' + esc(t.id) + ': <b>' + esc(nombre) + '</b>' +
      (enCurso && t.progreso ? ' · ' + esc(t.progreso) : '') +
      (t.estado === 'TERMINADO' && t.dijo ? ' · ' + esc(t.dijo) : '') +
      (t.estado === 'ERROR' && (t.error || t.dijo) ? ' · ' + esc(t.error || t.dijo) : '') +
      (enCurso ? '. Esta parte se actualiza sola.' : '') + '</p>';
  }

  // Puro: el cuerpo de un paquete armado (sin la cabecera ni el historial).
  function paqueteHtml(d) {
    var r = d.resultado || {};
    var rta = r.respuestas || {};
    var rad = r.radicacion || {};
    var ver = r.verificacion || {};
    var alertas = '';
    if (!rad.planilla) {
      alertas += '<div class="eu-falta" role="alert"><b>No salió la planilla de VCO.</b> Ninguna factura del paquete está en un libro de ' +
        'Cartera del motor, y la extemporaneidad no se cuenta con la radicación de VCO (CO-04). Suba el libro GLOSAS_Y_DEVOLUCIONES ' +
        'del día con «Volver a armar». Lo demás salió igual.</div>';
    } else if (!ver.verde) {
      alertas += '<div class="eu-falta" role="alert"><b>La planilla de VCO dio ROJO: no la use todavía.</b> Del portal salen ' +
        V2.num(ver.glosas_portal || 0) + ' glosas y la planilla trae ' + V2.num(ver.glosas_planilla || 0) + ': faltan ' + V2.num(ver.faltan || 0) +
        ', sobran ' + V2.num(ver.sobran || 0) + ' y ' + V2.num(ver.distintas || 0) + ' son distintas. El lector del robot lee ' +
        V2.num(ver.lector_del_robot_glosas || 0) + ' de ' + V2.num(ver.contestadas || 0) + ' con respuesta.' +
        (ver.lector_del_robot_error ? ' El lector dijo: ' + esc(ver.lector_del_robot_error) + '.' : '') + '</div>';
    }
    if (rad.sin) {
      var lista = rad.sin_lista || [];
      alertas += '<div class="eu-falta" role="alert"><b>' + V2.num(rad.sin) + ' factura(s) sin la radicación de Cartera.</b> Van sin ' +
        'respuesta en la planilla hasta que suba la hoja que las trae (CO-04), y no están en ninguna lista: ' +
        esc(lista.join(', ')) + (rad.sin > lista.length ? ' …' : '') + '</div>';
    }
    var tarjetas =
      '<div class="stat-grid eu-cifras">' +
      V2.tarjeta({ etiqueta: 'Facturas', valor: V2.num(r.facturas || 0), plata: r.valor_glosado || 0, nota: V2.num(r.glosas || 0) + ' glosas · ' + V2.num((r.lotes || []).length) + ' lote(s) de 300', icono: 'bandeja', tono: 'azul', fuente: 'los archivos del portal VCO; el valor, la suma del DETALLE de cada factura' }) +
      V2.tarjeta({ etiqueta: 'Extemporáneas', valor: V2.num(rta.RE9502 || 0), nota: 'glosas con RE9502 · ' + V2.num(rta.facturas_extemporaneas || 0) + ' facturas', icono: 'reloj', tono: rta.RE9502 ? 'ambar' : 'gris', fuente: 'la radicación del hospital y los días de la hoja de Cartera (CO-04)' }) +
      V2.tarjeta({ etiqueta: 'A tiempo', valor: V2.num(rta.RE9901 || 0), nota: 'glosas con RE9901 y el texto de su tipo (CO-07)', icono: 'lista', tono: 'azul', fuente: 'los textos fijos del área (OBS_POR_TIPO de consolidar_coosalud.py)' }) +
      V2.tarjeta({ etiqueta: 'Calidad para las médicas', valor: V2.num(rta.calidad_medicas || 0), nota: 'glosas a tiempo, en blanco en la planilla (CO-09)', icono: 'analizar', tono: rta.calidad_medicas ? 'ambar' : 'gris', fuente: 'las glosas de CALIDAD que llegaron a tiempo' }) +
      V2.tarjeta({ etiqueta: 'Planilla de VCO', valor: rad.planilla ? (ver.verde ? 'VERDE' : 'ROJO') : 'NO SALIÓ', nota: V2.num(ver.glosas_planilla || 0) + ' de ' + V2.num(ver.glosas_portal || 0) + ' glosas del portal · el robot lee ' + V2.num(ver.lector_del_robot_glosas || 0), icono: 'validador', tono: rad.planilla && ver.verde ? 'verde' : 'rojo', fuente: 'cada glosa de la planilla contra los archivos del portal, y el mismo lector del robot de VCO' }) +
      '</div>';
    var plazos = (r.plazos || []).map(function (g) {
      return '<tr><td>' + esc(g.grupo) + '</td><td class="num">' + V2.num(g.facturas) + '</td><td class="num">' + V2.num(g.glosas) +
        '</td><td class="num">' + V2.cop(g.valor) + '</td></tr>';
    });
    var listas = (r.listas || []).map(function (l) {
      return '<tr><td><b>LISTA ' + esc(l.numero) + '</b></td><td>' + esc(l.nombre) + '</td><td class="num">' + V2.num(l.facturas) + '</td></tr>';
    });
    var fuentes = (rad.fuentes || []).map(function (f) {
      return '<li>' + esc(f.etiqueta) + ': <b>' + V2.num(f.facturas) + '</b> factura(s)</li>';
    }).join('');
    var archivos = (r.archivos || []).map(function (a) {
      return '<tr><td><button type="button" class="v2-btn-fila" data-paq-archivo="' + esc(a.ruta) + '" data-paq-nombre="' + esc(a.nombre) + '">' +
        V2.icono('descargar') + ' ' + esc(a.ruta) + '</button></td><td class="eu-texto">' + esc(a.que_es) + '</td><td class="num">' + esc(tamano(a.bytes)) + '</td></tr>';
    });
    var avisos = (r.avisos || []).map(function (a) { return '<li>' + esc(a) + '</li>'; }).join('');
    var calidad = r.calidad || {};
    return (
      alertas + tarjetas +
      '<div class="eu-paquete-col">' +
      '<section aria-labelledby="eu-paq-plazos"><h3 class="eu-sub" id="eu-paq-plazos">Plazos <small class="v2-tenue">15 días hábiles desde cada glosa; la factura va por la que vence primero (CO-03)</small></h3>' +
      (plazos.length ? filasHtml('<th>Vencen</th><th class="num">Facturas</th><th class="num">Glosas</th><th class="num">Valor</th>', plazos) : V2.vacio('Sin facturas con radicación', 'Las que no tienen radicación de Cartera no entran a los plazos.')) +
      '</section>' +
      '<section aria-labelledby="eu-paq-listas"><h3 class="eu-sub" id="eu-paq-listas">Listas para el robot de VCO <small class="v2-tenue">número corto, una ventana por lista (CO-10)</small></h3>' +
      (listas.length ? filasHtml('<th>Lista</th><th>Facturas que</th><th class="num">Facturas</th>', listas) : V2.vacio('Sin listas', 'Sale una lista cuando hay facturas con su radicación.')) +
      '<p class="v2-tenue fx-nota">' +
      (r.piloto ? 'Piloto: <b>' + esc(r.piloto.factura) + '</b> (' + V2.num(r.piloto.glosas) + ' glosas, sin calidad ni soportes). También va en su lista: si ya quedó cerrado, el robot lo encuentra fuera de la bolsa y sigue. ' : 'No hay una factura que sirva de piloto (todas traen calidad o soportes). ') +
      (r.soportes ? V2.num(r.soportes) + ' factura(s) con SOPORTES a tiempo: el robot adjunta su PDF (CO-11). ' : '') +
      (calidad.glosas ? 'Calidad para las médicas: ' + V2.num(calidad.glosas) + ' glosas de ' + V2.num(calidad.facturas) + ' facturas' + (calidad.primera_vence ? ', la primera vence el ' + V2.fechaDia(calidad.primera_vence) : '') + '.' : '') +
      '</p></section></div>' + vcoHtml(r) + objecionesHtml(r) + masivoHtml(r) + giHtml(r) + bandejaHtml(r) +
      '<section aria-labelledby="eu-paq-rad"><h3 class="eu-sub" id="eu-paq-rad">De dónde salió la radicación <small class="v2-tenue">CO-04: la del hospital, nunca la de VCO</small></h3>' +
      (fuentes ? '<ul class="eu-avisos">' + fuentes + '</ul>' : '<p class="v2-tenue">De ningún libro de Cartera.</p>') + '</section>' +
      '<section aria-labelledby="eu-paq-arch"><h3 class="eu-sub" id="eu-paq-arch">Los archivos <small class="v2-tenue">o todos juntos con «Bajar todo» o «Guardar en el PC»</small></h3>' +
      filasHtml('<th>Archivo</th><th>Qué es</th><th class="num">Tamaño</th>', archivos) + alPcHtml(r) + '</section>' +
      (avisos ? '<details class="eu-historial"><summary>Lo que avisaron los robots al consolidar</summary><ul class="eu-avisos v2-tenue">' + avisos + '</ul></details>' : '') +
      '<p class="v2-tenue fx-nota"><b>Fuera del paquete (CO-32):</b> las facturas por régimen, buscar en qué GI quedó una factura y el ' +
      'índice de soportes del robot de VCO están en el <a href="#/automatizacion">Centro de robots</a>, con sus casillas.</p>'
    );
  }

  function pintarPaquete(cont, d) {
    var caja = cont.querySelector('#eu-resultado');
    var r = d.resultado || {};
    var terminado = d.estado === 'TERMINADO';
    var cabeza =
      '<div class="v2-caja-cabeza"><div class="v2-caja-titulo"><span data-icono="capas" aria-hidden="true"></span><div><h2>' +
      esc(d.codigo) + ' ' + estadoTag(d.estado) + ' ' + tag('Paquete COOSALUD', 'azul') + '</h2><p>«' + esc(d.archivo_nombre) + '» · ' +
      esc(tamano(d.archivo_bytes)) + ' · subido por ' + esc(d.usuario_nombre || d.usuario_email) + ' el ' + esc(fechaHora(d.creado_en)) +
      (r.fecha_cargue ? ' · fecha del cargue ' + esc(V2.fechaDia(r.fecha_cargue)) : '') +
      (d.duracion_s != null ? ' · armado en ' + String(d.duracion_s).replace('.', ',') + ' s' : '') + '</p></div></div>' +
      '<div class="v2-caja-herr">' +
      (terminado ? '<button type="button" class="btn-secondary" id="eu-paq-zip">' + V2.icono('descargar') + ' Bajar todo</button> ' : '') +
      (terminado
        ? '<button type="button" class="btn-secondary" id="eu-paq-al-pc"' + (alPcEnCurso(r) ? ' disabled' : '') +
          ' title="Todo junto en Documentos, en «' + esc((r.al_pc || {}).carpeta || 'COOSALUD <fecha>') + '» (CO-02)">' +
          V2.icono('archivo') + ' Guardar en el PC</button> '
        : '') +
      (d.estado !== 'EN_CURSO' ? '<button type="button" class="btn-secondary" id="eu-paq-rearmar" title="Con la hoja de Cartera que faltaba, o con otra fecha de cargue">' + V2.icono('regenerar') + ' Volver a armar</button>' : '') +
      '</div></div>';
    var cuerpo;
    if (d.estado === 'ERROR' || d.estado === 'INTERRUMPIDO') {
      cuerpo = '<div class="v2-estado v2-estado-error" role="alert">' +
        esc(d.estado === 'INTERRUMPIDO'
          ? 'El armado se interrumpió (el motor se reinició mientras trabajaba). Oprima «Volver a armar»: el ZIP sigue guardado.'
          : d.error || 'El paquete no se terminó de armar.') + '</div>';
    } else {
      cuerpo = paqueteHtml(d);
    }
    caja.innerHTML =
      '<section class="v2-caja eu-bloque" aria-label="El paquete de COOSALUD">' + cabeza +
      '<div class="v2-caja-cuerpo">' + avisoQuitadoHtml(d) + pasosPaqueteHtml(d) + cuerpo + historialHtml(d) + '</div></section>';
    V2.pintarIconos(caja);
    var zip = caja.querySelector('#eu-paq-zip');
    if (zip) zip.onclick = function () {
      bajarDelPaquete(zip, '/entrada-unica/procesos/' + d.id + '/paquete/zip', r.zip || 'COOSALUD ' + d.codigo + '.zip');
    };
    var rearmar = caja.querySelector('#eu-paq-rearmar');
    if (rearmar) rearmar.onclick = function () { volverAArmar(cont, d); };
    var alPc = caja.querySelector('#eu-paq-al-pc');
    if (alPc) alPc.onclick = function () {
      alPc.disabled = true;
      api('/entrada-unica/procesos/' + d.id + '/paquete/al-pc', { method: 'POST', body: {} })
        .then(function (nd) {
          var v = (nd.resultado || {}).al_pc || {};
          V2.aviso('El robot del PC guarda el paquete en Documentos, en «' + (v.carpeta || '') + '» (trabajo #' + ((v.trabajo || {}).id || '') + ').', 'ok');
          pintarPaquete(cont, nd);
        })
        .catch(function (ex) {
          alPc.disabled = false;
          V2.aviso((ex && ex.message) || String(ex), 'error', 10000);
        });
    };
    var vco = caja.querySelector('#eu-paq-vco');
    if (vco) vco.onclick = function () { mandarAVco(cont, d, vco, false); };
    var resto = caja.querySelector('#eu-paq-vco-resto');
    var revise = caja.querySelector('#eu-paq-vco-revise');
    if (resto && revise) {
      revise.onchange = function () { resto.disabled = !revise.checked; };
      resto.onclick = function () { if (revise.checked) mandarAVco(cont, d, resto, true); };
    }
    var buscar = caja.querySelector('#eu-obj-buscar');
    if (buscar) buscar.onclick = function () { pedirBaseAlPc(cont, d, buscar); };
    var subirBase = caja.querySelector('#eu-obj-subir');
    if (subirBase) subirBase.onclick = function () { subirLaBase(cont, d); };
    var armarObj = caja.querySelector('#eu-obj-armar');
    if (armarObj) armarObj.onclick = function () { armarObjeciones(cont, d, new FormData(), armarObj); };
    var zipObj = caja.querySelector('#eu-obj-zip');
    if (zipObj) zipObj.onclick = function () {
      bajarDelPaquete(zipObj, '/entrada-unica/procesos/' + d.id + '/paquete/objeciones/zip', (r.objeciones || {}).zip || 'OBJECIONES ' + d.codigo + '.zip');
    };
    caja.querySelectorAll('[data-obj-archivo]').forEach(function (b) {
      b.onclick = function () {
        var ruta = b.getAttribute('data-obj-archivo');
        bajarDelPaquete(b, '/entrada-unica/procesos/' + d.id + '/paquete/objeciones/archivo?ruta=' + encodeURIComponent(ruta), nombreDeRuta(ruta));
      };
    });
    var formErr = caja.querySelector('#eu-obj-errores-form');
    if (formErr) formErr.addEventListener('submit', function (e) {
      e.preventDefault();
      var fd = new FormData();
      fd.append('lote', formErr.lote.value);
      fd.append('errores', formErr.errores.files[0]);
      if (formErr.sacar && formErr.sacar.checked) fd.append('sacar_no_seleccionables', 'true');
      armarObjeciones(cont, d, fd, formErr.querySelector('[type="submit"]'));
    });
    var formYa = caja.querySelector('#eu-obj-ya-form');
    if (formYa) formYa.addEventListener('submit', function (e) {
      e.preventDefault();
      var fd = new FormData();
      fd.append('ya_objetadas', formYa.ya.files[0]);
      armarObjeciones(cont, d, fd, formYa.querySelector('[type="submit"]'));
    });
    // Mientras el robot del PC tiene un lote del paquete o busca la base, o el motor
    // arma los OBJECIONES, se vuelve a preguntar cómo va (mandamiento 6: lo que tarda
    // dice que sigue vivo).
    var formMas = caja.querySelector('#eu-mas-form');
    if (formMas) formMas.addEventListener('submit', function (e) {
      e.preventDefault();
      var b = formMas.querySelector('[type="submit"]');
      b.disabled = true;
      var fd = new FormData();
      if (formMas.export.files && formMas.export.files[0]) fd.append('export', formMas.export.files[0]);
      fd.append('fecha_cargue', formMas.fecha.value);
      fd.append('texto_calidad', formMas.calidad.value);
      api('/entrada-unica/procesos/' + d.id + '/paquete/masivo', { method: 'POST', body: fd })
        .then(function (nd) { pintarPaquete(cont, nd); })
        .catch(function (ex) {
          b.disabled = false;
          V2.aviso((ex && ex.message) || String(ex), 'error', 10000);
        });
    });
    var zipMas = caja.querySelector('#eu-mas-zip');
    if (zipMas) zipMas.onclick = function () {
      bajarDelPaquete(zipMas, '/entrada-unica/procesos/' + d.id + '/paquete/masivo/zip', (r.masivo || {}).zip || 'MASIVO ' + d.codigo + '.zip');
    };
    caja.querySelectorAll('[data-mas-archivo]').forEach(function (b) {
      b.onclick = function () {
        var ruta = b.getAttribute('data-mas-archivo');
        bajarDelPaquete(b, '/entrada-unica/procesos/' + d.id + '/paquete/masivo/archivo?ruta=' + encodeURIComponent(ruta), nombreDeRuta(ruta));
      };
    });
    var formGi = caja.querySelector('#eu-gi-form');
    if (formGi) formGi.addEventListener('submit', function (e) {
      e.preventDefault();
      var b = formGi.querySelector('[type="submit"]');
      b.disabled = true;
      api('/entrada-unica/procesos/' + d.id + '/paquete/gi', { method: 'POST', body: { gi: formGi.gi.value } })
        .then(function (nd) {
          var g = (nd.resultado || {}).gi || {};
          V2.aviso('El robot del PC arma la carpeta del ' + (g.gi || 'GI') + ' (trabajo #' + ((g.trabajo || {}).id || '') + '). Esta parte se actualiza sola.', 'ok');
          pintarPaquete(cont, nd);
        })
        .catch(function (ex) {
          b.disabled = false;
          V2.aviso((ex && ex.message) || String(ex), 'error', 10000);
        });
    });
    caja.querySelectorAll('[data-gi-archivo]').forEach(function (b) {
      b.onclick = function () {
        var ruta = b.getAttribute('data-gi-archivo');
        bajarDelPaquete(b, '/entrada-unica/procesos/' + d.id + '/paquete/gi/archivo?ruta=' + encodeURIComponent(ruta), nombreDeRuta(ruta));
      };
    });
    var anotar = caja.querySelector('#eu-ban-anotar');
    if (anotar) anotar.onclick = function () {
      anotar.disabled = true;
      api('/entrada-unica/procesos/' + d.id + '/paquete/bandeja')
        .then(function (p) {
          var pregunta = preguntaDeLaBandeja(p);
          if (!pregunta) {
            V2.aviso('No hay nada que anotar: los conceptos ya tienen su respuesta, o no están en la bandeja.', 'info', 8000);
            anotar.disabled = false;
            return null;
          }
          if (!window.confirm(pregunta)) {
            anotar.disabled = false;
            return null;
          }
          return api('/entrada-unica/procesos/' + d.id + '/paquete/bandeja', { method: 'POST', body: {} });
        })
        .then(function (nd) {
          if (!nd) return;
          V2.aviso('El motor está anotando la bandeja. Esta parte se actualiza sola.', 'ok');
          pintarPaquete(cont, nd);
        })
        .catch(function (ex) {
          anotar.disabled = false;
          V2.aviso((ex && ex.message) || String(ex), 'error', 10000);
        });
    };
    var copiar = caja.querySelector('#eu-mas-copiar');
    if (copiar) copiar.onclick = function () { copiarCorreo(caja.querySelector('#eu-mas-correo')); };
    if (loteActivo(r) || objecionesEnCurso(r) || masivoEnCurso(r) || giEnCurso(r) || alPcEnCurso(r) || bandejaEnCurso(r)) {
      if (sondeo) clearTimeout(sondeo);
      sondeo = setTimeout(function () {
        if (!document.body.contains(caja)) return;
        api('/entrada-unica/procesos/' + d.id).then(function (nd) { if (document.body.contains(caja)) pintarPaquete(cont, nd); }).catch(function () {});
      }, (r.objeciones || {}).estado === 'ARMANDO' || masivoEnCurso(r) || bandejaEnCurso(r) ? 3000 : 10000);
    }
    caja.querySelectorAll('[data-paq-archivo]').forEach(function (b) {
      b.onclick = function () {
        bajarDelPaquete(
          b,
          '/entrada-unica/procesos/' + d.id + '/paquete/archivo?ruta=' + encodeURIComponent(b.getAttribute('data-paq-archivo')),
          b.getAttribute('data-paq-nombre')
        );
      };
    });
  }

  function mandarAVco(cont, d, boton, resto) {
    boton.disabled = true;
    api('/entrada-unica/procesos/' + d.id + '/paquete/vco', { method: 'POST', body: { resto: !!resto } })
      .then(function (x) {
        V2.aviso(
          (x.piloto ? 'El piloto ' + x.piloto + ' quedó' : 'El resto (' + x.facturas + ' facturas) quedó') +
            ' en la cola de VCO (lote #' + x.lote + '). El robot del PC lo toma solo.',
          'ok',
          8000
        );
        return api('/entrada-unica/procesos/' + d.id);
      })
      .then(function (nd) { pintarPaquete(cont, nd); })
      .catch(function (e) {
        boton.disabled = false;
        V2.aviso((e && e.message) || String(e), 'error', 10000);
      });
  }

  function pedirBaseAlPc(cont, d, boton) {
    boton.disabled = true;
    api('/entrada-unica/procesos/' + d.id + '/paquete/base-dgh/buscar', { method: 'POST', body: {} })
      .then(function (x) {
        V2.aviso('El robot del PC busca la base (trabajo #' + x.trabajo + '). Cuando la suba, los OBJECIONES se arman solos.', 'ok', 8000);
        return api('/entrada-unica/procesos/' + d.id);
      })
      .then(function (nd) { pintarPaquete(cont, nd); })
      .catch(function (e) {
        boton.disabled = false;
        V2.aviso((e && e.message) || String(e), 'error', 10000);
      });
  }

  function armarObjeciones(cont, d, fd, boton) {
    if (boton) boton.disabled = true;
    api('/entrada-unica/procesos/' + d.id + '/paquete/objeciones', { method: 'POST', body: fd })
      .then(function (nd) { pintarPaquete(cont, nd); })
      .catch(function (e) {
        if (boton) boton.disabled = false;
        V2.aviso((e && e.message) || String(e), 'error', 10000);
      });
  }

  function subirLaBase(cont, d) {
    var v = V2.ventana(
      'Subir la base de DGH de ' + d.codigo,
      '<form id="eu-obj-base" class="eu-form"><p>El export de servicios facturados de DGH (DGReport) con las facturas del paquete, ' +
        'o la base recortada que armó el robot del PC. Reemplaza la que haya: cada factura sale de una sola base (CO-17).</p>' +
        '<label>Base de DGH <input type="file" name="base" accept=".xlsx,.csv" required/></label>' +
        '<div class="v2-ventana-pie"><button type="submit" class="btn-primary">Subir y armar los OBJECIONES</button></div></form>'
    );
    var form = v.cuerpo.querySelector('#eu-obj-base');
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      var b = form.querySelector('[type="submit"]');
      b.disabled = true;
      var fd = new FormData();
      fd.append('base', form.base.files[0]);
      api('/entrada-unica/procesos/' + d.id + '/paquete/objeciones', { method: 'POST', body: fd })
        .then(function (nd) {
          v.cerrar();
          pintarPaquete(cont, nd);
        })
        .catch(function (ex) {
          b.disabled = false;
          V2.aviso((ex && ex.message) || String(ex), 'error', 10000);
        });
    });
  }

  function copiarCorreo(caja) {
    if (!caja) return;
    var texto = caja.value;
    function listo() { V2.aviso('El correo quedó copiado: péguelo en un correo nuevo y adjunte el MASIVO.', 'ok', 6000); }
    function aMano() {
      caja.focus();
      caja.select();
      try {
        document.execCommand('copy');
        listo();
      } catch (err) {
        V2.aviso('No se pudo copiar: selecciónelo y cópielo a mano.', 'error', 8000);
      }
    }
    if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(texto).then(listo, aMano);
    else aMano();
  }

  function bajarDelPaquete(boton, ruta, nombre) {
    boton.disabled = true;
    api(ruta, { blob: true })
      .then(function (b) { V2.bajar(b.blob, b.nombre || nombre); })
      .catch(function (e) { V2.aviso(e.message, 'error'); })
      .then(function () { boton.disabled = false; });
  }

  function volverAArmar(cont, d) {
    var r = d.resultado || {};
    var v = V2.ventana(
      'Volver a armar ' + d.codigo,
      '<form id="eu-rearmar" class="eu-form"><p>El motor vuelve a armar el paquete con el ZIP que ya tiene guardado. Lo de antes se ' +
        'reemplaza, y el historial lo dice.</p>' +
        '<label>Fecha del cargue <input type="date" name="fecha" value="' + esc(r.fecha_cargue || V2.hoyISO()) + '" required/></label>' +
        '<label>Hoja de radicación de Cartera (opcional) <input type="file" name="hojas" accept=".xlsx,.xlsm" multiple/></label>' +
        '<p class="v2-tenue">Es el libro GLOSAS_Y_DEVOLUCIONES del día, o la hoja de la BD de radicación (CO-04). Sin hoja, la ' +
        'radicación sale de los libros que ya se subieron a «Subir Excel». La que suba aquí manda sobre ellos.</p>' +
        '<div class="v2-ventana-pie"><button type="submit" class="btn-primary">Volver a armar</button></div></form>'
    );
    var form = v.cuerpo.querySelector('#eu-rearmar');
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      var b = form.querySelector('button[type="submit"]');
      b.disabled = true;
      var fd = new FormData();
      fd.append('fecha_cargue', form.fecha.value);
      Array.prototype.forEach.call(form.hojas.files || [], function (f) { fd.append('hojas', f); });
      api('/entrada-unica/procesos/' + d.id + '/paquete', { method: 'POST', body: fd })
        .then(function () {
          v.cerrar();
          history.replaceState(null, '', '#/entrada?proceso=' + d.id);
          seguir(cont, d.id);
        })
        .catch(function (ex) {
          b.disabled = false;
          V2.aviso((ex && ex.message) || String(ex), 'error', 8000);
        });
    });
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


  // ── MUTUAL SER, factura por factura (entrega 2) ─────────────────────

  var ENVIADAS = { ENVIADA: true, ENVIADA_PARCIALMENTE: true };

  function tieneRobotPorFactura(r) {
    return (r.entidades || []).some(function (e) {
      return (e.canal || {}).bot && (e.detalle_facturas || []).length;
    });
  }

  function cargarEnvios(cont, d) {
    var caja = cont.querySelector('#eu-envios');
    if (!caja) return;
    if (sondeoEnvios) clearTimeout(sondeoEnvios);
    api('/entrada-unica/procesos/' + d.id + '/envios')
      .then(function (data) {
        pintarEnvios(cont, d, data);
      })
      .catch(function (e) {
        V2.error(caja, e, function () {
          cargarEnvios(cont, d);
        });
      });
  }

  // El historial del proceso, de nuevo: la revisión previa, la autorización y lo
  // que dijo el robot quedan ahí (sin volver a pintar todo el resultado).
  function refrescarHistorial(cont, d) {
    api('/entrada-unica/procesos/' + d.id)
      .then(function (nuevo) {
        var viejo = cont.querySelector('.eu-historial');
        var tmp = document.createElement('div');
        tmp.innerHTML = historialHtml(nuevo);
        var el = tmp.firstElementChild;
        if (!viejo || !el) return;
        el.open = viejo.open;
        viejo.replaceWith(el);
        d.historial = nuevo.historial;
      })
      .catch(function () {});
  }

  // Mientras el robot tenga un trabajo abierto, la pantalla pregunta cada 4 s
  // (mandamiento 6): el agente del PC lo toma en segundos y lo que va diciendo
  // sale en la fila de cada factura. Cuando termina, se refresca el historial.
  var enviosEnCurso = false;
  function seguirEnvios(cont, d, data) {
    if (sondeoEnvios) clearTimeout(sondeoEnvios);
    sondeoEnvios = null;
    var estaba = enviosEnCurso;
    enviosEnCurso = !!data.en_curso;
    if (estaba && !data.en_curso) refrescarHistorial(cont, d);
    if (!data.en_curso) return;
    sondeoEnvios = setTimeout(function () {
      if (!document.body.contains(cont.querySelector('#eu-envios'))) return;
      cargarEnvios(cont, d);
    }, 4000);
  }

  function estadoEnvioHtml(envio) {
    if (!envio) return tag('Sin revisar en el portal', 'gris');
    return (
      tag(envio.nombre, envio.tono) +
      (envio.en_curso
        ? '<div class="eu-en-curso"><span class="v2-rueda" aria-hidden="true"></span> ' + esc(envio.progreso || 'En cola') + '</div>'
        : '')
    );
  }

  function quePasaHtml(envio) {
    if (!envio) return '<span class="v2-tenue">Pida la revisión previa para saber qué dice el portal.</span>';
    var partes = [esc(envio.explicacion || '')];
    if (envio.evidencia_en_el_motor) {
      partes.push('<button type="button" class="eu-enlace" data-evidencia="' + envio.id + '" data-factura="' + esc(envio.factura) + '">Ver la evidencia (PDF del aviso)</button>');
    } else if ((envio.evidencia || []).length) {
      partes.push('<span class="v2-tenue">Evidencia en el PC: ' + esc(envio.evidencia.join(', ')) + '</span>');
    }
    if (envio.autorizado_por) {
      partes.push(
        '<span class="v2-tenue">Envío autorizado el ' + esc(fechaHora(envio.autorizado_en)) + ' por ' + esc(envio.autorizado_por) +
          (envio.sin_nota_de_ajuste ? ', con «Enviar sin Nota de Ajuste» para esta factura' : '') + '.</span>'
      );
    }
    return partes.join('<br>');
  }

  function pintarEnvios(cont, d, data) {
    var caja = cont.querySelector('#eu-envios');
    if (!caja) return;
    // 17-11-2026: el proceso quitado de la lista muestra cómo va cada factura,
    // pero no lanza el robot (el motor tampoco lo deja), y lo dice.
    var quitado = !!d.quitado_en;
    var puede = V2.puedeEditar() && !quitado;
    var notaQuitado = quitado && V2.puedeEditar()
      ? '<p class="eu-robot-nota"><b>Este proceso se quitó de la lista:</b> aquí se ve cómo va cada factura, pero desde él no se lanza el robot. ' +
        'Use el otro proceso de este libro.</p>'
      : '';
    var textos = recordado('eu_textos_excel');
    caja.innerHTML = (data.entidades || [])
      .map(function (e, n) {
        var filas = e.facturas || [];
        return (
          '<h3 class="eu-sub">' + esc(e.entidad) + ' en su portal <span class="v2-tenue">— factura por factura, con el robot «' + esc(e.bot_nombre) + '»</span></h3>' +
          '<p class="eu-robot-nota">Antes, en el PC de cartera: doble clic en <code>tools\\ABRIR_CHROME_ZONASER.cmd</code> (sesión normal) y entrar a Zona Ser en esa ' +
          'ventana, por el menú. La <b>revisión previa</b> solo lee el portal: qué glosas bloquea, qué códigos no tienen texto y si DGH cuadra en valor. ' +
          'El <b>envío</b> va de a una factura, con su autorización, y solo se da por enviada con la foto del aviso del portal.</p>' +
          notaQuitado +
          (puede
            ? '<label class="v2-campo eu-textos">Excel con los textos de las respuestas, en el PC <span class="v2-tenue">(para revisar es opcional: sin él se usa este libro, que no trae los textos; para enviar, hace falta)</span>' +
              '<input type="text" data-textos="' + n + '" value="' + esc(textos) + '" placeholder="D:\\USUARIO CARTERA\\Documents\\…\\MASIVO MUTUAL SER.xlsx" autocomplete="off" spellcheck="false"/></label>'
            : '') +
          '<div class="tbl-wrap"><table class="v2-tabla v2-tabla-densa eu-envios"><thead><tr>' +
          (puede ? '<th><input type="checkbox" data-todas="' + n + '" aria-label="Escoger todas las facturas de ' + esc(e.entidad) + '"/></th>' : '') +
          '<th>Factura</th><th class="num">Glosas</th><th class="num">Valor</th><th>Vence</th><th>Estado en el portal</th><th>Qué pasa</th>' +
          (puede ? '<th></th>' : '') +
          '</tr></thead><tbody>' +
          filas
            .map(function (f) {
              var envio = f.envio;
              var ocupada = envio && envio.en_curso;
              var enviada = envio && ENVIADAS[envio.estado];
              return (
                '<tr>' +
                (puede
                  ? '<td><input type="checkbox" data-escoger="' + n + '" value="' + esc(f.factura) + '"' + (ocupada ? ' disabled' : '') +
                    ' aria-label="Escoger ' + esc(f.factura) + '"/></td>'
                  : '') +
                '<td><span class="v2-codigo">' + esc(f.factura) + '</span>' + (f.etapa ? '<br><span class="v2-tenue">' + esc(f.etapa) + '</span>' : '') + '</td>' +
                '<td class="num">' + V2.num(f.glosas || 0) + (f.conceptos ? '<br><span class="v2-tenue eu-nowrap">' + V2.num(f.conceptos) + ' en DGH</span>' : '') + '</td>' +
                '<td class="num">' + V2.cop(f.valor) + '</td>' +
                '<td>' + esc(V2.fechaDia(f.vence)) + '</td>' +
                '<td>' + estadoEnvioHtml(envio) + '</td>' +
                '<td class="eu-texto">' + quePasaHtml(envio) + '</td>' +
                (puede
                  ? '<td>' + (enviada
                    ? '<span class="v2-tenue">Enviada</span>'
                    : '<button type="button" class="btn-secondary" data-enviar="' + esc(f.factura) + '" data-entidad="' + n + '"' + (ocupada ? ' disabled' : '') + '>Enviar…</button>') + '</td>'
                  : '') +
                '</tr>'
              );
            })
            .join('') +
          '</tbody></table></div>' +
          (puede
            ? '<div class="eu-envios-pie"><button type="button" class="btn-secondary" data-revisar="' + n + '" disabled>Revisión previa de las escogidas</button>' +
              ' <span class="v2-tenue" data-cuantas="' + n + '">Escoja las facturas (hasta 30).</span></div>'
            : '')
        );
      })
      .join('');
    V2.pintarIconos(caja);
    (data.entidades || []).forEach(function (e, n) {
      var marcas = function () {
        return [].slice.call(caja.querySelectorAll('[data-escoger="' + n + '"]:checked')).map(function (x) { return x.value; });
      };
      var boton = caja.querySelector('[data-revisar="' + n + '"]');
      var cuantas = caja.querySelector('[data-cuantas="' + n + '"]');
      var refrescar = function () {
        var k = marcas().length;
        if (!boton) return;
        boton.disabled = !k || k > 30;
        cuantas.textContent = k ? k + (k === 1 ? ' factura escogida' : ' facturas escogidas') + (k > 30 ? ': son más de 30.' : '.') : 'Escoja las facturas (hasta 30).';
      };
      caja.querySelectorAll('[data-escoger="' + n + '"]').forEach(function (x) { x.onchange = refrescar; });
      var todas = caja.querySelector('[data-todas="' + n + '"]');
      if (todas) {
        todas.onchange = function () {
          caja.querySelectorAll('[data-escoger="' + n + '"]:not(:disabled)').forEach(function (x) { x.checked = todas.checked; });
          refrescar();
        };
      }
      var campo = caja.querySelector('[data-textos="' + n + '"]');
      if (campo) campo.onchange = function () { recordar('eu_textos_excel', campo.value.trim()); };
      if (boton) {
        boton.onclick = function () {
          pedirRevision(cont, d, marcas(), campo ? campo.value.trim() : '', boton);
        };
      }
    });
    caja.querySelectorAll('[data-enviar]').forEach(function (b) {
      b.onclick = function () {
        var n = Number(b.getAttribute('data-entidad'));
        var campo = caja.querySelector('[data-textos="' + n + '"]');
        var e = data.entidades[n];
        var f = (e.facturas || []).filter(function (x) { return x.factura === b.getAttribute('data-enviar'); })[0];
        enviarFactura(cont, d, e, f, data, campo ? campo.value.trim() : '');
      };
    });
    caja.querySelectorAll('[data-evidencia]').forEach(function (b) {
      b.onclick = function () {
        b.disabled = true;
        api('/entrada-unica/envios/' + b.getAttribute('data-evidencia') + '/evidencia', { blob: true })
          .then(function (r) {
            V2.bajar(r.blob, r.nombre || b.getAttribute('data-factura') + '_aviso_del_portal.pdf');
          })
          .catch(function (ex) {
            V2.aviso(ex.message, 'error');
          })
          .then(function () {
            b.disabled = false;
          });
      };
    });
    seguirEnvios(cont, d, data);
  }

  function pedirRevision(cont, d, facturas, excel, boton) {
    if (!facturas.length) return;
    boton.disabled = true;
    if (excel) recordar('eu_textos_excel', excel);
    api('/entrada-unica/procesos/' + d.id + '/revision-previa', { method: 'POST', body: { facturas: facturas, excel: excel || null } })
      .then(function (r) {
        V2.aviso(
          'La revisión previa de ' + facturas.length + (facturas.length === 1 ? ' factura' : ' facturas') + ' quedó en cola (trabajo #' + r.trabajo_id +
            '). El agente del PC la toma en segundos si está encendido; aquí se ve cómo va.',
          'ok',
          9000
        );
        pintarEnvios(cont, d, r);
        refrescarHistorial(cont, d);
      })
      .catch(function (ex) {
        V2.aviso(ex.message, 'error', 9000);
        boton.disabled = false;
      });
  }

  function enviarFactura(cont, d, entidad, f, data, excel) {
    var envio = f.envio;
    var lista = envio && envio.estado === 'PENDIENTE_DE_AUTORIZACION';
    var soportes = recordado('eu_soportes') || (data.sugeridos || {}).soportes || '';
    var v = V2.ventana(
      'Autorizar: enviar la ' + f.factura + ' a ' + entidad.entidad,
      '<form class="fx-form"><p>El robot «' + esc(entidad.bot_nombre) + '» entra a Zona Ser en el Chrome del robot, abre la <b>' + esc(f.factura) +
        '</b>, le pone a cada glosa el texto de su código del Excel y el PDF de soporte, elige el código y pulsa ENVIAR. Guarda la foto del aviso del portal ' +
        'como evidencia: si el aviso no sale, la factura <b>no</b> se da por enviada.</p>' +
        (lista
          ? ''
          : '<div class="eu-falta" role="note"><b>Esta factura no tiene una revisión previa con los textos que diga que está lista</b> (hoy: ' +
            esc(envio ? envio.nombre : 'sin revisar en el portal') + '). El robot no llena una glosa sin su texto ni le pone el de otro código, pero conviene revisarla antes.</div>') +
        '<label class="v2-campo">Excel con los textos de las respuestas, en el PC<input name="excel" required value="' + esc(excel || recordado('eu_textos_excel')) +
        '" autocomplete="off" spellcheck="false" placeholder="D:\\USUARIO CARTERA\\Documents\\…\\MASIVO MUTUAL SER.xlsx"/></label>' +
        '<label class="v2-campo">Carpeta con los PDF de soporte, en el PC <span class="v2-tenue">(un PDF por factura con su número: ' + esc(f.factura) + '.pdf)</span>' +
        '<input name="soportes" value="' + esc(soportes) + '" autocomplete="off" spellcheck="false"/></label>' +
        '<label class="v2-campo">Código de respuesta<input name="codigo" value="' + esc((data.sugeridos || {}).codigo || 'RE9901') + '" maxlength="20" autocomplete="off"/></label>' +
        '<label class="eu-check"><input type="checkbox" name="sin_nota"/><span>Si el portal pide la nota de ajuste: <b>enviar sin ella</b>, solo para esta factura. ' +
        'Lo decide quien autoriza; queda anotado con su usuario, la fecha y la hora.</span></label>' +
        '<label class="eu-check eu-autorizo"><input type="checkbox" name="autorizo" required/><span><b>Autorizo el envío de la ' + esc(f.factura) + ' a ' + esc(entidad.entidad) +
        '.</b> Queda en el historial con mi usuario, la fecha y la hora.</span></label>' +
        '<div class="v2-error oculto" role="alert"></div>' +
        '<div class="v2-ventana-pie"><button type="button" class="btn-secondary" data-cancelar>Cancelar</button>' +
        '<button type="submit" class="btn-primary" disabled>Enviar la ' + esc(f.factura) + '</button></div></form>'
    );
    var form = v.cuerpo.querySelector('form');
    var err = form.querySelector('.v2-error');
    var b = form.querySelector('[type="submit"]');
    form.querySelector('[data-cancelar]').onclick = v.cerrar;
    form.autorizo.onchange = function () {
      b.disabled = !form.autorizo.checked;
    };
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      if (!form.autorizo.checked) return;
      b.disabled = true;
      err.classList.add('oculto');
      var cuerpo = {
        factura: f.factura,
        autorizo: true,
        excel: form.excel.value.trim(),
        soportes: form.soportes.value.trim() || null,
        codigo: form.codigo.value.trim() || null,
        sin_nota_de_ajuste: form.sin_nota.checked,
      };
      recordar('eu_textos_excel', cuerpo.excel);
      if (cuerpo.soportes) recordar('eu_soportes', cuerpo.soportes);
      api('/entrada-unica/procesos/' + d.id + '/enviar', { method: 'POST', body: cuerpo })
        .then(function (r) {
          v.cerrar();
          V2.aviso('Autorizado: el envío de la ' + f.factura + ' quedó en cola (trabajo #' + r.trabajo_id + '). Aquí se ve cómo va.', 'ok', 9000);
          pintarEnvios(cont, d, r);
          refrescarHistorial(cont, d);
        })
        .catch(function (ex) {
          err.textContent = (ex && ex.message) || String(ex);
          err.classList.remove('oculto');
          b.disabled = false;
        });
    });
  }

  // ── Buzón ───────────────────────────────────────────────────────────

  var filtrosTodo = { estado: 'ABIERTOS', categoria: '', gravedad: '', origen: '', tareas: false };
  // 13-11-2026 (PN-37): «Sugerencias» es esta misma pantalla con lo que reportó
  // el equipo. Antes era otra pantalla sobre las mismas filas, con otras reglas:
  // dejaba cerrar sin nota, mezclaba los avisos de los bots y corría la hora.
  var filtrosEquipo = { estado: 'ABIERTOS', categoria: '', gravedad: '', origen: 'HUMANO', tareas: false };
  var enUso = filtrosTodo;

  function mostrarSugerencias(cont, params) {
    mostrarBuzon(cont, params, true);
  }

  function mostrarBuzon(cont, params, soloEquipo) {
    detenerSondeo();
    enUso = soloEquipo ? filtrosEquipo : filtrosTodo;
    var filtrosBuzon = enUso; // lo de abajo lee y escribe los filtros de la pantalla abierta
    if (!V2.esCoordinacion()) {
      cont.innerHTML = soloEquipo
        ? V2.cabeza('Sugerencias', '', '', 'Centro de control') +
          V2.vacio('Los reportes del equipo los atiende coordinación', 'Los suyos los ve con el bombillo de arriba, en «Mis reportes».')
        : V2.cabeza('Buzón', '', '', 'Centro de control') +
          V2.vacio('El buzón lo trabaja la coordinación', 'Lo que encuentra el motor en su proceso lo ve en «Subir Excel».');
      return;
    }
    cont.innerHTML =
      (soloEquipo
        ? V2.cabeza(
            'Sugerencias',
            'Lo que reportó el equipo con el bombillo: fallos, mejoras e ideas. Para resolver o descartar un reporte se escribe ' +
              'qué se hizo o por qué: quien lo reportó lo ve en «Mis reportes».',
            '<a class="btn-secondary" href="#/buzon">Ver todo el buzón</a>',
            'Centro de control'
          )
        : V2.cabeza(
        'Buzón',
        'Lo que encontraron los bots y lo que reportó el equipo, <b>una fila por causa raíz</b>. Cada una dice quién la arregla: ' +
          'el archivo (el dato vino mal), una persona (decide o completa) o el motor (hay que cambiar el código). Lo resuelto se ' +
          'verifica solo: si un proceso posterior ya no lo encuentra, pasa a «Verificada»; si vuelve, se reabre.',
        '<a class="btn-secondary" href="#/entrada">Subir Excel</a>',
        'Centro de control'
      )) +
      '<div id="bz-cifras">' + V2.cargando('Leyendo el buzón…') + '</div>' +
      '<section class="v2-caja eu-bloque"><div class="v2-filtros' + (soloEquipo ? ' bz-solo-equipo' : '') + '" id="bz-filtros">' +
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
    var filtrosBuzon = enUso;
    var soloEquipo = enUso === filtrosEquipo;
    var lista = cont.querySelector('#bz-lista');
    lista.innerHTML = V2.cargando('Leyendo el buzón…');
    var q = '?estado=' + encodeURIComponent(abrirId ? '' : filtrosBuzon.estado) +
      '&categoria=' + encodeURIComponent(filtrosBuzon.categoria) + '&gravedad=' + encodeURIComponent(filtrosBuzon.gravedad) +
      '&origen=' + encodeURIComponent(filtrosBuzon.origen) + (filtrosBuzon.tareas ? '&solo_tareas=true' : '');
    api('/buzon' + q)
      .then(function (r) {
        pintarCifras(cont, r.resumen, soloEquipo);
        var items = r.items || [];
        if (!items.length) {
          lista.innerHTML = soloEquipo && filtrosBuzon.estado === 'ABIERTOS'
            ? V2.vacio('No hay reportes del equipo por atender', 'Los que ya se atendieron salen con el filtro «Todas».')
            : V2.vacio('No hay nada con esos filtros', filtrosBuzon.estado === 'ABIERTOS' ? 'El buzón está al día.' : 'Pruebe con otro filtro.');
          return;
        }
        // La lista trae las primeras: si hay más, se dice (antes traía 200 y callaba).
        var hayMas = (r.total || 0) > items.length
          ? '<p class="v2-tenue bz-hay-mas">Hay ' + V2.num(r.total) + ' con esos filtros. Aquí van las ' + V2.num(items.length) + ' primeras: use los filtros para acercarse.</p>'
          : '';
        lista.innerHTML = hayMas + '<div class="bz-lista">' + items.map(tarjetaIncidencia).join('') + '</div>';
        V2.pintarIconos(lista);
        lista.querySelectorAll('[data-accion]').forEach(function (b) {
          b.onclick = function () {
            accion(cont, Number(b.getAttribute('data-id')), b.getAttribute('data-accion'), b.getAttribute('data-equipo') === '1');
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

  function pintarCifras(cont, s, soloEquipo) {
    var caja = cont.querySelector('#bz-cifras');
    if (!s) return;
    if (soloEquipo) {
      // Solo lo que reportó la gente: los avisos de los bots no cuentan aquí.
      var p = s.de_personas || {};
      caja.innerHTML =
        '<div class="stat-grid eu-cifras">' +
        V2.tarjeta({ etiqueta: 'Por atender', valor: V2.num(p.ABIERTA || 0), nota: 'nadie los ha tomado', icono: 'idea', tono: p.ABIERTA ? 'rojo' : 'verde' }) +
        V2.tarjeta({ etiqueta: 'En revisión', valor: V2.num(p.EN_REVISION || 0), nota: 'alguien los está mirando', icono: 'ojo', tono: 'ambar' }) +
        V2.tarjeta({ etiqueta: 'Resueltos', valor: V2.num((p.RESUELTA || 0) + (p.VERIFICADA || 0)), nota: 'con su nota de qué se hizo', icono: 'ok', tono: 'verde' }) +
        V2.tarjeta({ etiqueta: 'Descartados', valor: V2.num(p.DESCARTADA || 0), nota: 'con su nota de por qué', icono: 'nota', tono: 'azul' }) +
        V2.tarjeta({ etiqueta: 'Reportes en total', valor: V2.num(p.total || 0), nota: 'desde que existe el bombillo', icono: 'buzon', tono: 'azul' }) +
        '</div>';
      V2.pintarIconos(caja);
      return;
    }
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
    // Un reporte del equipo ya cerrado se puede volver a abrir (los de los bots
    // se reabren solos si vuelven a aparecer).
    if (!abierta && i.origen !== 'BOT') botones.push(['ABIERTA', 'Volver a abrir']);
    return (
      '<article class="bz-item bz-' + esc((i.gravedad || 'BAJA').toLowerCase()) + '" data-incidencia-id="' + i.id + '">' +
      '<div class="bz-cabeza">' +
      (i.gravedad ? tag(i.gravedad, TONO_GRAVEDAD[i.gravedad]) : '') +
      (i.categoria ? tag(QUIEN[i.categoria] || i.categoria, TONO_CATEGORIA[i.categoria]) : tag(NOMBRE_DEL_TIPO[i.tipo] || i.tipo || 'Del equipo', 'gris')) +
      estadoTag(i.estado) + (i.es_tarea ? tag('Tarea de mejora', 'teal') : '') +
      '<span class="v2-tenue bz-quien">' + esc(i.origen === 'BOT' ? 'Lo detectó: ' + (i.bot || 'un bot') + (i.regla ? ' · regla ' + i.regla : '') : 'Lo reportó: ' + (i.autor_nombre || i.autor_email || '')) +
      ' · ' + esc(fechaHora(i.ultima_vez || i.creado_en)) + '</span></div>' +
      '<h3 class="bz-titulo">' + esc(i.titulo || '(sin título)') + (i.ocurrencias > 1 ? ' <span class="v2-tenue">— ' + V2.num(i.ocurrencias) + ' casos</span>' : '') + '</h3>' +
      '<p class="bz-desc">' + esc(i.descripcion) + '</p>' +
      (i.origen !== 'BOT' && (i.pagina || i.glosa_id)
        ? '<p class="v2-tenue bz-desde">' + (i.pagina ? 'Lo reportó desde ' + esc(nombreDeLaPantalla(i.pagina)) : '') +
          (i.glosa_id ? (i.pagina ? ' · ' : '') + '<a href="#/analizar?responder=' + Number(i.glosa_id) + '">Abrir la glosa que tenía abierta</a>' : '') + '</p>'
        : '') +
      (i.recomendacion ? '<p class="bz-reco"><b>Qué hacer:</b> ' + esc(i.recomendacion) + '</p>' : '') +
      (entidades ? '<div class="bz-entidades">' + entidades + '</div>' : '') +
      (i.origen === 'BOT' ? '<details data-casos="' + i.id + '"><summary>Ver los casos y su evidencia</summary><div class="bz-casos">' + V2.cargando('Leyendo los casos…') + '</div></details>' : '') +
      (i.nota_admin ? '<details><summary>Seguimiento</summary><pre class="bz-nota">' + esc(i.nota_admin) + '</pre></details>' : '') +
      '<div class="bz-acciones">' +
      (i.proceso_id ? '<a class="btn-secondary" href="#/entrada?proceso=' + i.proceso_id + '">Ver el proceso</a>' : '') +
      botones.map(function (b) {
        return '<button type="button" class="' + (b[0] === 'RESUELTA' ? 'btn-primary' : 'btn-secondary') + '" data-accion="' + b[0] + '" data-id="' + i.id + '"' +
          (i.origen !== 'BOT' ? ' data-equipo="1"' : '') + '>' + esc(b[1]) + '</button>';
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

  function accion(cont, id, que, delEquipo) {
    var conNota = que === 'RESUELTA' || que === 'DESCARTADA' || que === 'VERIFICADA' || que === 'TAREA';
    if (!conNota) {
      api('/buzon/' + id, { method: 'PUT', body: { estado: que, nota: '' } })
        .then(function () {
          V2.aviso(que === 'ABIERTA' ? 'Quedó abierto otra vez.' : 'Quedó en revisión.', 'ok');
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
    // Un reporte del equipo no «vuelve a aparecer solo»: lo que se escriba aquí es
    // la respuesta para quien lo reportó (13-11-2026, PN-37).
    if (delEquipo && que !== 'TAREA') {
      titulos = {
        RESUELTA: ['Marcar como resuelto', 'Qué se hizo. Quien lo reportó lo lee en «Mis reportes».', 'Marcar resuelto'],
        DESCARTADA: ['Descartar', 'Por qué no se va a hacer. Quien lo reportó lo lee en «Mis reportes».', 'Descartar'],
        VERIFICADA: ['Marcar como verificado', 'Cómo se comprobó que quedó bien. Quien lo reportó lo lee en «Mis reportes».', 'Marcar verificado'],
      }[que];
    }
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

  // De dónde se reportó: «/clasica#mis-glosas» → «Mis glosas».
  function nombreDeLaPantalla(pagina) {
    var id = String(pagina || '').replace(/^.*#\/?/, '').replace(/[?&].*$/, '');
    var del = V2.pantallaDelMenu ? V2.pantallaDelMenu(id) : null;
    if (del && del.t) return '«' + del.t + '»';
    var deSiempre = V2.marcos && V2.marcos.DE_SIEMPRE ? V2.marcos.DE_SIEMPRE[id] : '';
    return deSiempre ? '«' + deSiempre + '»' : 'el motor';
  }

  // ── Reportar (el bombillo) y «Mis reportes» ─────────────────────────
  // 13-11-2026 (PN-37). El bombillo solo estaba en las pantallas de siempre: en
  // Inicio, la Bandeja o el Buzón no había cómo reportar. Y quien reportaba no
  // volvía a saber nada: ahora la misma ventana le muestra sus reportes y lo que
  // le contestaron.
  var TIPOS_DE_REPORTE = [['BUG', 'Fallo'], ['MEJORA', 'Mejora'], ['IDEA', 'Idea'], ['OTRO', 'Otro']];
  // El tipo en claro, también en la tarjeta del Buzón (decía «BUG»).
  var NOMBRE_DEL_TIPO = {};
  TIPOS_DE_REPORTE.forEach(function (t) {
    NOMBRE_DEL_TIPO[t[0]] = t[1];
  });

  function abrirReportar(verMios) {
    var v = V2.ventana(
      'Reportar un fallo o sugerir una mejora',
      '<div class="rp-pestanas" role="tablist">' +
        '<button type="button" class="rp-pestana" data-rp="nuevo" role="tab">Reportar</button>' +
        '<button type="button" class="rp-pestana" data-rp="mios" role="tab">Mis reportes</button></div>' +
        '<div data-rp-cuerpo></div>'
    );
    var cuerpo = v.cuerpo.querySelector('[data-rp-cuerpo]');
    function elegir(cual) {
      v.cuerpo.querySelectorAll('.rp-pestana').forEach(function (b) {
        var activa = b.getAttribute('data-rp') === cual;
        b.classList.toggle('activa', activa);
        b.setAttribute('aria-selected', activa ? 'true' : 'false');
      });
      if (cual === 'mios') pintarMisReportes(cuerpo);
      else pintarFormularioDeReporte(cuerpo, v, elegir);
    }
    v.cuerpo.querySelectorAll('.rp-pestana').forEach(function (b) {
      b.onclick = function () {
        elegir(b.getAttribute('data-rp'));
      };
    });
    elegir(verMios ? 'mios' : 'nuevo');
  }

  function pintarFormularioDeReporte(cuerpo, v, elegir) {
    cuerpo.innerHTML =
      '<form class="fx-form rp-form">' +
      '<fieldset class="rp-tipos"><legend>Qué es</legend>' +
      TIPOS_DE_REPORTE.map(function (t, n) {
        return '<label><input type="radio" name="tipo" value="' + t[0] + '"' + (n ? '' : ' checked') + '/> ' + esc(t[1]) + '</label>';
      }).join('') +
      '</fieldset>' +
      '<label class="v2-campo">Título<input name="titulo" type="text" required minlength="4" maxlength="200" placeholder="Por ejemplo: el botón Guardar no responde"/></label>' +
      '<label class="v2-campo">Qué pasó<textarea name="descripcion" required minlength="10" maxlength="5000" rows="5" ' +
      'placeholder="Qué estaba haciendo, qué esperaba y qué pasó."></textarea></label>' +
      '<p class="v2-tenue">Se guarda con su nombre y la pantalla en la que está.</p>' +
      '<div class="v2-error oculto" role="alert"></div>' +
      '<div class="v2-ventana-pie"><button type="button" class="btn-secondary" data-cancelar>Cancelar</button>' +
      '<button type="submit" class="btn-primary">Enviar</button></div></form>';
    var form = cuerpo.querySelector('form');
    var err = form.querySelector('.v2-error');
    form.querySelector('[data-cancelar]').onclick = v.cerrar;
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      var b = form.querySelector('[type="submit"]');
      var titulo = form.titulo.value.trim();
      var descripcion = form.descripcion.value.trim();
      err.classList.add('oculto');
      if (titulo.length < 4 || descripcion.length < 10) {
        err.textContent = titulo.length < 4 ? 'El título necesita al menos 4 letras.' : 'Cuente qué pasó con al menos 10 letras.';
        err.classList.remove('oculto');
        return;
      }
      b.disabled = true;
      api('/sugerencias', {
        method: 'POST',
        body: { tipo: form.tipo.value, titulo: titulo, descripcion: descripcion, pagina: (location.pathname + location.hash).slice(0, 120) },
      })
        .then(function () {
          V2.aviso('Reporte enviado. Lo puede seguir en «Mis reportes».', 'ok');
          elegir('mios');
        })
        .catch(function (ex) {
          err.textContent = (ex && ex.message) || String(ex);
          err.classList.remove('oculto');
          b.disabled = false;
        });
    });
    try {
      form.titulo.focus();
    } catch (e) {}
  }

  function pintarMisReportes(cuerpo) {
    cuerpo.innerHTML = V2.cargando('Leyendo sus reportes…');
    api('/sugerencias/yo')
      .then(function (r) {
        var items = r.items || [];
        if (!items.length) {
          cuerpo.innerHTML = V2.vacio('Todavía no ha reportado nada', 'Lo que reporte queda aquí, con lo que le contesten.');
          return;
        }
        cuerpo.innerHTML =
          (r.total > items.length ? '<p class="v2-tenue">Tiene ' + V2.num(r.total) + ' reportes. Aquí van los ' + V2.num(items.length) + ' más recientes.</p>' : '') +
          '<div class="rp-lista">' +
          items.map(function (i) {
            var pasos = (i.seguimiento || []).map(function (s) {
              return '<li>' + (s.cuando ? '<span class="v2-tenue">' + esc(s.cuando) + '</span> · ' : '') +
                (s.que_paso ? '<b>' + esc(s.que_paso) + '</b>' + (s.quien ? ' por ' + esc(s.quien) : '') : '') +
                (s.nota ? (s.que_paso ? ': ' : '') + esc(s.nota) : '') + '</li>';
            }).join('');
            return '<article class="rp-item"><div class="rp-item-cabeza">' + estadoTag(i.estado) +
              '<span class="v2-tenue">' + esc(fechaHora(i.creado_en)) + '</span></div>' +
              '<h3 class="rp-item-titulo">' + esc(i.titulo || '(sin título)') + '</h3>' +
              '<p class="rp-item-desc">' + esc(i.descripcion) + '</p>' +
              (pasos ? '<ul class="rp-pasos">' + pasos + '</ul>' : '<p class="v2-tenue">Todavía no le han contestado.</p>') +
              '</article>';
          }).join('') +
          '</div>';
      })
      .catch(function (e) {
        V2.error(cuerpo, e, function () {
          pintarMisReportes(cuerpo);
        });
      });
  }
  V2.reportar = abrirReportar;
  (function () {
    var boton = document.getElementById('v2-reportar');
    if (boton) boton.onclick = function () {
      abrirReportar(false);
    };
  })();

  V2.pantalla('entrada', { titulo: 'Subir Excel', mostrar: mostrarEntrada });
  V2.pantalla('buzon', { titulo: 'Buzón', mostrar: mostrarBuzon });
  V2.pantalla('admin-sugerencias', { titulo: 'Sugerencias', mostrar: mostrarSugerencias });
})();
