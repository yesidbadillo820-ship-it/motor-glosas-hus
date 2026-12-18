/* ═══════════════════════════════════════════════════════════════════
   /v2 — «AGENTE DE IA»: lanzar, ver, aprobar y radicar (17-12-2026)

   Fase 5 del agente de IA del motor (G-80, «PROMPT MAESTRO — AGENTE DE IA
   DEL MOTOR DE GLOSAS HUS», sección 22): «Pantalla sencilla para lanzar el
   agente, ver pasos, evidencia, faltantes, borrador y aprobar», usable por
   Cartera sin consola, y las métricas sin datos de pacientes.

   Qué se ve, en orden:
     1. Lanzar: «Tomar la siguiente glosa» o «Preparar la glosa #…». Corre
        por detrás (minutos): la pantalla pregunta cómo va y no se cuelga.
     2. Las métricas (solo coordinación): cuántos trabajos, cuántos esperan a
        una persona, cuántos se aprobaron, se corrigieron o se rechazaron, por
        qué se detuvieron y los días con el agente contra los días a mano.
     3. Los trabajos, por grupo: por aprobar, esperando datos, aprobados,
        corriendo y cerrados. Cada uno se abre en una ventana con el resumen,
        lo que falta (y el cuestionario si espera datos), el borrador completo,
        lo que dice el verificador ahora, los pasos, la evidencia, las
        diferencias con el escrito de ahora y los botones de la persona:
        aprobar y liberar, aprobar igual (G-79), rechazar, preparar la
        radicación, radicar con el GI del día y el seguimiento.

   Nada nuevo por debajo: todo sale de /agente/trabajos… y /agente/bandeja…
   (app/api/routers/agente_trabajos.py y agente_bandeja.py). El agente nunca
   aprueba, libera ni radica solo: cada botón de esos es el clic de una
   persona, con la huella del escrito que tiene a la vista.
   ═══════════════════════════════════════════════════════════════════ */
(function () {
  'use strict';
  var esc = V2.esc;
  var api = V2.api;

  var GRUPOS = [
    ['por_aprobar', 'Por aprobar'],
    ['esperando_datos', 'Esperando datos'],
    ['aprobados', 'Aprobados'],
    ['corriendo', 'Corriendo'],
    ['cerrados', 'Cerrados'],
    ['', 'Todos'],
  ];
  // Cómo se ve cada estado del trabajo (app/services/agente/estado.py).
  var ESTADOS = {
    ESPERANDO_APROBACION: ['ambar', 'Espera su aprobación'],
    LISTO_PARA_RADICAR: ['verde', 'Listo para radicar'],
    APROBADO_PARA_RADICAR: ['azul', 'Aprobado'],
    RADICADO: ['verde', 'Radicado'],
    ESPERANDO_DATOS: ['ambar', 'Espera datos'],
    OMITIDO: ['gris', 'Omitido'],
    BLOQUEADO: ['rojo', 'Bloqueado'],
    ERROR: ['rojo', 'Error'],
  };
  var MOTIVOS = {
    SIN_SOPORTES: 'Sin soportes en el índice',
    SIN_RESPUESTA: 'El motor no dejó un escrito real',
    CAMBIO_DURANTE_EL_ANALISIS: 'Alguien cambió la glosa mientras se analizaba',
    SE_CAYO: 'Quedó a medias (el motor se reinició)',
    RECHAZADO_POR_HUMANO: 'Una persona lo rechazó',
    RADICADA_POR_FUERA: 'La radicaron sin el agente',
  };
  var estado = { grupo: 'por_aprobar' };

  function etiquetaDelEstado(e) {
    var t = ESTADOS[e] || ['azul', 'Trabajando'];
    return V2.etiqueta(t[1], t[0]);
  }

  // ── Lo que corre por detrás (preparar, siguiente, responder) ─────────
  // La ruta contesta 202 con el número del trabajo de atrás; aquí se pregunta
  // cómo va cada pocos segundos y se baja la respuesta cuando termina
  // (app/core/por_detras.py). `avance(segundos)` dice que sigue vivo.
  function esperarDetras(promesa, avance) {
    return promesa.then(function (r) {
      if (!r || !r.trabajo_id || r.estado !== 'en_curso') return r;
      var id = encodeURIComponent(r.trabajo_id);
      return new Promise(function (listo, fallo) {
        function preguntar() {
          api('/por-detras/' + id)
            .then(function (e) {
              if (avance) avance(e.segundos || 0);
              if (e.estado !== 'listo') return setTimeout(preguntar, 3000);
              api('/por-detras/' + id + '/respuesta').then(listo, fallo);
            })
            .catch(function (err) {
              // Sin conexión un momento: el trabajo sigue en el motor.
              if (err && err.estado === 0) return setTimeout(preguntar, 5000);
              fallo(err);
            });
        }
        setTimeout(preguntar, 2000);
      });
    });
  }

  // ── La pantalla ───────────────────────────────────────────────────────
  function mostrar(cont) {
    cont.innerHTML =
      V2.cabeza(
        'Agente de IA',
        'Prepara la respuesta con los soportes, verifica lo que escribió y la deja para que usted la apruebe. ' +
          'Nada se libera ni se radica sin su clic.',
        '<button type="button" class="btn-primary" id="ag-siguiente">' + V2.icono('agente') + 'Tomar la siguiente glosa</button>' +
          '<button type="button" class="btn-secondary" id="ag-actualizar">' + V2.icono('regenerar') + 'Actualizar</button>'
      ) +
      // 18-12-2026 (Fase 6, G-81): responder una entidad completa, sin ir factura por factura.
      '<section class="v2-panel ag-lote" aria-labelledby="ag-lote-titulo">' +
      '<h2 id="ag-lote-titulo">Responder una entidad completa</h2>' +
      '<p class="ag-pista">Escoja la entidad y, si la entidad mandó su Excel (SANITAS), súbalo. El agente prepara todas ' +
      'sus glosas con los soportes y usted las envía con un clic: el correo con el Excel lleno, un PDF por factura, ' +
      'la radicación y el ZIP del GI.</p>' +
      '<div class="ag-lote-campos">' +
      '<label for="ag-lote-entidad">Entidad</label><select id="ag-lote-entidad" class="input"><option value="">Cargando las entidades…</option></select>' +
      '<label for="ag-lote-excel">El Excel que mandó la entidad (solo si lo pide)</label><input id="ag-lote-excel" type="file" accept=".xlsx">' +
      '<button type="button" class="btn-primary" id="ag-lote-armar">Armar el lote</button>' +
      '</div><div id="ag-lote-mios" class="ag-pista"></div><div id="ag-lote" aria-live="polite"></div></section>' +
      '<div class="v2-panel ag-lanzar"><label for="ag-glosa">Preparar una glosa por su número</label>' +
      '<input id="ag-glosa" class="input" inputmode="numeric" placeholder="Número de la glosa (id)">' +
      '<button type="button" class="btn-secondary" id="ag-preparar">Preparar esta glosa</button>' +
      '<span class="ag-avance" id="ag-avance" role="status"></span></div>' +
      '<div id="ag-metricas"></div>' +
      '<div class="ag-grupos" role="group" aria-label="Qué trabajos ver">' +
      GRUPOS.map(function (g) {
        return '<button type="button" class="ag-grupo-boton" aria-pressed="false" data-ag-grupo="' + g[0] + '">' + esc(g[1]) + '</button>';
      }).join('') +
      '</div><div id="ag-lista">' + V2.cargando('Mirando los trabajos del agente…') + '</div>';
    V2.pintarIconos(cont);
    cont.querySelector('#ag-actualizar').onclick = function () {
      cargar(cont);
    };
    cont.querySelector('#ag-siguiente').onclick = function () {
      var accion = 'siguiente';
      lanzar(cont, this, api('/agente/bandeja/siguiente', pedido(accion)), accion);
    };
    cont.querySelector('#ag-preparar').onclick = function () {
      var id = parseInt(cont.querySelector('#ag-glosa').value, 10);
      if (!(id > 0)) return V2.aviso('Escriba el número de la glosa (solo cifras).', 'aviso');
      var accion = 'preparar-' + id;
      lanzar(cont, this, api('/agente/glosas/' + id + '/analizar', pedido(accion)), accion);
    };
    cont.querySelectorAll('[data-ag-grupo]').forEach(function (b) {
      b.onclick = function () {
        estado.grupo = b.getAttribute('data-ag-grupo');
        cargar(cont);
      };
    });
    cont.querySelector('#ag-lote-armar').onclick = function () {
      armarLote(cont, this);
    };
    cargarEntidades(cont);
    cargarMisLotes(cont, true);
    cargar(cont);
    if (V2.esCoordinacion()) cargarMetricas(cont);
  }

  // 18-12-2026 (Fase 7, sección 18 del prompt maestro): cada pedido al agente lleva su
  // clave de idempotencia. Si el motor no alcanzó a contestar y la persona vuelve a pedir,
  // va la misma clave y el motor devuelve el mismo trabajo: no toma otra glosa ni gasta
  // otra vez la IA. La clave se cambia cuando el motor contesta.
  var claves = {};
  function claveNueva() {
    if (window.crypto && typeof window.crypto.randomUUID === 'function') return window.crypto.randomUUID();
    return 'p' + Date.now().toString(36) + '-' + Math.random().toString(36).slice(2, 12);
  }
  function pedido(accion) {
    if (!claves[accion]) claves[accion] = claveNueva();
    return { method: 'POST', body: {}, cabeceras: { 'Idempotency-Key': claves[accion] } };
  }

  function lanzar(cont, boton, promesa, accion) {
    var avance = cont.querySelector('#ag-avance');
    boton.disabled = true;
    avance.textContent = 'El agente está trabajando…';
    esperarDetras(promesa, function (s) {
      avance.textContent = 'El agente está trabajando… lleva ' + s + ' s. Puede seguir en otra pantalla.';
    })
      .then(function (r) {
        if (accion) delete claves[accion];
        boton.disabled = false;
        avance.textContent = '';
        V2.aviso((r && r.mensaje) || 'El agente terminó.', r && r.estado === 'lista_para_revision' ? 'ok' : 'info', 9000);
        cargar(cont);
        var tid = r && r.resultado && r.resultado.trabajo_id;
        if (tid) abrir(cont, tid);
      })
      .catch(function (e) {
        // Si el motor contestó (con un error), el pedido terminó: el próximo es otro. Si no
        // contestó (sin red), se guarda la clave para volver a pedir lo mismo.
        if (accion && e && e.estado) delete claves[accion];
        boton.disabled = false;
        avance.textContent = '';
        V2.aviso(e.message, 'error');
      });
  }

  // ── La lista ──────────────────────────────────────────────────────────
  function cargar(cont) {
    var caja = cont.querySelector('#ag-lista');
    cont.querySelectorAll('[data-ag-grupo]').forEach(function (b) {
      b.setAttribute('aria-pressed', b.getAttribute('data-ag-grupo') === estado.grupo ? 'true' : 'false');
    });
    caja.innerHTML = V2.cargando('Mirando los trabajos del agente…');
    api('/agente/trabajos?grupo=' + encodeURIComponent(estado.grupo) + '&limite=100')
      .then(function (d) {
        if (!d.trabajos.length) {
          caja.innerHTML = V2.vacio(
            'No hay trabajos en este grupo.',
            'Con «Tomar la siguiente glosa» el agente prepara la que más urge de su bandeja.'
          );
          return;
        }
        caja.innerHTML =
          '<div class="v2-panel"><table class="v2-tabla v2-tabla-densa"><thead><tr>' +
          '<th>#</th><th>Factura</th><th>Entidad</th><th>Causal</th><th class="v2-num">Objetado</th>' +
          '<th>Estado</th><th>Riesgo</th><th>Cuándo</th><th></th></tr></thead><tbody>' +
          d.trabajos.map(fila).join('') +
          '</tbody></table></div>';
        caja.querySelectorAll('[data-ag-abrir]').forEach(function (b) {
          b.onclick = function () {
            abrir(cont, parseInt(b.getAttribute('data-ag-abrir'), 10));
          };
        });
      })
      .catch(function (e) {
        V2.error(caja, e, function () {
          cargar(cont);
        });
      });
  }

  function fila(t) {
    var motivo = t.error_codigo ? MOTIVOS[t.error_codigo] || t.error_codigo : '';
    return (
      '<tr><td>' + t.trabajo_id + '</td><td>' + esc(t.factura || '—') + '</td><td>' + esc(t.entidad || '—') +
      '</td><td>' + esc(t.codigo_glosa || '—') + '</td><td class="v2-num">' + V2.cop(t.valor_objetado) + '</td><td>' +
      etiquetaDelEstado(t.estado) +
      (t.bloqueos ? ' ' + V2.etiqueta(t.bloqueos + ' por corregir', 'rojo') : '') +
      (motivo ? '<div class="ag-motivo">' + esc(motivo) + '</div>' : '') +
      '</td><td>' + esc(t.riesgo || '—') + '</td><td>' + esc(V2.fechaHora(t.terminado_en || t.iniciado_en)) +
      '</td><td><button type="button" class="btn-secondary" data-ag-abrir="' + t.trabajo_id + '">Abrir</button></td></tr>'
    );
  }

  // ── Las métricas (coordinación) ───────────────────────────────────────
  function cargarMetricas(cont) {
    var caja = cont.querySelector('#ag-metricas');
    caja.innerHTML = V2.cargando('Contando lo del agente en los últimos 30 días…');
    api('/agente/trabajos/metricas?dias=30')
      .then(function (m) {
        var tr = m.trabajos;
        var ap = m.aprobaciones;
        var comp = m.comparacion;
        var mediana = m.tiempos.trabajo_segundos.mediana;
        caja.innerHTML =
          '<div class="stat-grid ag-tarjetas">' +
          V2.tarjeta({ etiqueta: 'Trabajos (30 días)', valor: V2.num(tr.total), fuente: 'agente_trabajos' }) +
          V2.tarjeta({ etiqueta: 'Esperan a una persona', valor: V2.num(tr.esperando_a_una_persona), tono: 'ambar', fuente: 'estados ESPERANDO_APROBACION y LISTO_PARA_RADICAR' }) +
          V2.tarjeta({ etiqueta: 'Aprobados', valor: V2.num(ap.aprobadas), nota: V2.num(ap.aprobar_igual) + ' con «Aprobar igual»', fuente: 'agente_aprobaciones' }) +
          V2.tarjeta({ etiqueta: 'Corregidos antes de aprobar', valor: V2.num(ap.corregidas_antes_de_aprobar), nota: 'de ' + V2.num(ap.liberadas_con_huella_del_borrador) + ' liberados', fuente: 'la huella del borrador contra la del escrito aprobado' }) +
          V2.tarjeta({ etiqueta: 'Rechazados', valor: V2.num(ap.rechazadas), tono: ap.rechazadas ? 'rojo' : '', fuente: 'agente_aprobaciones' }) +
          V2.tarjeta({ etiqueta: 'Tiempo por trabajo', valor: mediana === null ? '—' : V2.num(mediana), unidad: mediana === null ? '' : 's', nota: 'mediana', fuente: 'iniciado y terminado de cada trabajo' }) +
          '</div>' +
          '<div class="v2-panel ag-comparacion"><b>Con el agente y a mano</b> (días de la recepción a la respuesta, mediana): ' +
          'con el agente ' + (comp.con_agente.mediana === null ? '—' : comp.con_agente.mediana) + ' en ' + V2.num(comp.con_agente.glosas) + ' glosas; ' +
          'a mano ' + (comp.a_mano.mediana === null ? '—' : comp.a_mano.mediana) + ' en ' + V2.num(comp.a_mano.glosas) + ' glosas.' +
          '<div class="ag-pista">' + esc(comp.como_se_mide) + '</div>' +
          (Object.keys(tr.por_motivo).length
            ? '<div class="ag-pista">Por qué se detuvieron: ' +
              Object.keys(tr.por_motivo).map(function (k) {
                return esc(MOTIVOS[k] || k) + ' (' + tr.por_motivo[k] + ')';
              }).join(' · ') + '</div>'
            : '') +
          '</div>';
      })
      .catch(function (e) {
        V2.error(caja, e, function () {
          cargarMetricas(cont);
        });
      });
  }

  // ── Un trabajo, en su ventana ─────────────────────────────────────────
  function textoDelEscrito(html) {
    // El escrito como texto, con sus párrafos. El HTML no se pinta: se lee.
    var conSaltos = String(html || '')
      .replace(/<\/(p|div|li|h[1-6]|tr)>/gi, '\n')
      .replace(/<br\s*\/?>/gi, '\n');
    var doc = new DOMParser().parseFromString(conSaltos, 'text/html');
    return (doc.body.textContent || '').replace(/\n{3,}/g, '\n\n').trim();
  }

  function lista(titulo, cosas, tono) {
    if (!cosas || !cosas.length) return '';
    return (
      '<div class="ag-caja ag-' + tono + '"><b>' + esc(titulo) + '</b><ul>' +
      cosas.map(function (c) {
        return '<li>' + esc(c) + '</li>';
      }).join('') +
      '</ul></div>'
    );
  }

  function abrir(cont, id) {
    var v = V2.ventana('Trabajo del agente #' + id, V2.cargando('Abriendo el trabajo…'), { ancha: true });
    Promise.all([
      api('/agente/trabajos/' + id),
      api('/agente/trabajos/' + id + '/aprobacion'),
      api('/agente/trabajos/' + id + '/evidencias'),
    ])
      .then(function (r) {
        pintar(cont, v, id, r[0], r[1], r[2]);
      })
      .catch(function (e) {
        V2.error(v.cuerpo, e, function () {
          abrir(cont, id);
        });
      });
  }

  function pintar(cont, v, id, t, a, ev) {
    var res = t.resultado || {};
    var faltan = (a.faltantes || []).map(function (f) {
      return (f.bloquea ? '⛔ ' : '') + (f.descripcion || '') + (f.donde_conseguirlo ? ' — ' + f.donde_conseguirlo : '');
    });
    var acc = a.acciones || {};
    var esperaDatos = t.estado === 'ESPERANDO_DATOS';
    var botones = [];
    if (acc.liberar_borrador && acc.liberar_borrador.puede) {
      botones.push('<button type="button" class="btn-primary" data-ag-accion="liberar">Aprobar y liberar</button>');
      if ((a.verificacion.bloqueos || []).length) {
        botones.push('<button type="button" class="btn-secondary" data-ag-accion="liberar-igual">Aprobar igual</button>');
      }
    }
    if (acc.rechazar && acc.rechazar.puede) botones.push('<button type="button" class="btn-secondary" data-ag-accion="rechazar">Rechazar</button>');
    if (['ESPERANDO_APROBACION', 'LISTO_PARA_RADICAR', 'APROBADO_PARA_RADICAR'].indexOf(t.estado) > -1) {
      botones.push('<button type="button" class="btn-secondary" data-ag-accion="preparar">Preparar radicación</button>');
    }
    if (acc.radicar && (acc.radicar.puede || acc.radicar.no_disponible)) {
      botones.push('<button type="button" class="btn-secondary" data-ag-accion="radicar">Radicar</button>');
    }
    if (t.estado === 'APROBADO_PARA_RADICAR' || t.estado === 'ESPERANDO_APROBACION' || t.estado === 'LISTO_PARA_RADICAR') {
      botones.push('<button type="button" class="btn-ghost" data-ag-accion="seguimiento">Seguimiento</button>');
    }
    botones.push('<button type="button" class="btn-ghost" data-ag-accion="diferencias">Ver lo que cambió</button>');
    v.cuerpo.innerHTML =
      '<div class="ag-cabeza">' + etiquetaDelEstado(t.estado) + ' <b>Factura ' + esc(a.glosa.factura || '—') + '</b> · ' +
      esc(a.glosa.entidad || '—') + ' · ' + esc(a.glosa.codigo_glosa || '—') + ' · objetado ' + V2.cop(a.glosa.valor_objetado) +
      ' · <a href="#/bandeja?glosa=' + t.glosa_id + '">Abrir la glosa</a></div>' +
      (res.resumen ? '<p class="ag-resumen">' + esc(res.resumen) + '</p>' : '') +
      (res.siguiente_paso ? '<p class="ag-pista"><b>Lo que sigue:</b> ' + esc(res.siguiente_paso) + '</p>' : '') +
      lista('Lo que impide liberarlo ahora', a.verificacion.bloqueos, 'rojo') +
      lista('Lo que hay que mirar', a.verificacion.advertencias, 'ambar') +
      // Si espera datos, lo que falta va en el cuestionario, para contestarlo ahí mismo.
      (esperaDatos ? cuestionario(res) : lista('Lo que falta', faltan, 'gris')) +
      '<div class="ag-botones">' + botones.join('') + '</div>' +
      '<div id="ag-resultado" role="status"></div>' +
      tituloDelEscrito(res, a) +
      (a.borrador.dictamen
        ? '<pre class="ag-escrito" id="ag-escrito"></pre><div class="ag-pista">Código de respuesta: ' + esc(a.borrador.codigo_respuesta || '—') +
          ' · Aceptado: ' + V2.cop(a.borrador.valor_aceptado) + ' · Huella: <code>' + esc(String(a.huella).slice(0, 12)) + '…</code></div>'
        : V2.vacio('La glosa no tiene escrito.', 'Si espera datos, conteste el cuestionario y el agente vuelve a prepararlo.')) +
      '<details><summary>Los pasos (' + t.pasos.length + ')</summary><table class="v2-tabla v2-tabla-densa"><tbody>' +
      t.pasos.map(function (p) {
        return '<tr><td>' + p.orden + '</td><td>' + esc(p.herramienta) + '</td><td>' + esc(p.estado) + '</td><td class="v2-num">' +
          (p.duracion_ms === null ? '—' : V2.num(p.duracion_ms) + ' ms') + '</td><td>' + esc(p.error_mensaje || '') + '</td></tr>';
      }).join('') +
      '</tbody></table></details>' +
      '<details><summary>La evidencia (' + ev.evidencias.length + ')</summary><ul class="ag-evidencia">' +
      ev.evidencias.map(function (e) {
        return '<li>' + V2.etiqueta(e.tipo, e.verificada ? 'verde' : 'gris') + ' ' + esc(e.afirmacion_que_sustenta || '') +
          ' <span class="ag-pista">' + esc(e.fuente) + (e.pagina ? ', pág. ' + e.pagina : '') + (e.articulo ? ', art. ' + esc(e.articulo) : '') +
          '</span></li>';
      }).join('') +
      '</ul></details>';
    var pre = v.cuerpo.querySelector('#ag-escrito');
    if (pre) pre.textContent = textoDelEscrito(a.borrador.dictamen);
    v.cuerpo.querySelectorAll('[data-ag-accion]').forEach(function (b) {
      b.onclick = function () {
        accion(cont, v, id, a, b.getAttribute('data-ag-accion'), b);
      };
    });
    var contestar = v.cuerpo.querySelector('[data-ag-contestar]');
    if (contestar) {
      contestar.onclick = function () {
        responder(cont, v, id, contestar);
      };
    }
  }

  // Qué escrito se ve. Se aprueba siempre lo que está a la vista (`a.huella`). Si es el
  // mismo borrador que dejó el agente, se dice, y si alguien lo cambió después, también.
  // Si el trabajo no guardó la huella de un borrador (no dejó ninguno, o es de antes de la
  // Fase 5), solo se dice que es el escrito de la glosa, sin afirmar quién lo escribió.
  function tituloDelEscrito(res, a) {
    if (!a.borrador.dictamen || !res.borrador_huella) return '<h3>El escrito que la glosa tiene ahora</h3>';
    if (res.borrador_huella !== a.huella) {
      return (
        '<h3>El borrador del agente, cambiado después</h3><p class="ag-pista">Alguien cambió el escrito después de que ' +
        'el agente lo dejó. Lo que se ve es lo que tiene ahora, y es lo que se aprueba. «Ver lo que cambió» muestra las diferencias.</p>'
      );
    }
    return '<h3>El borrador del agente</h3>';
  }

  function cuestionario(res) {
    // Lo que falta, numerado con lo que bloquea primero: el mismo orden del cuestionario
    // del motor (`informe.cuestionario`).
    var faltan = (res.faltantes || []).slice();
    var preguntas = faltan
      .filter(function (f) {
        return f.bloquea;
      })
      .concat(
        faltan.filter(function (f) {
          return !f.bloquea;
        })
      )
      .map(function (f, i) {
        return { n: i + 1, pregunta: f.descripcion, bloquea: f.bloquea };
      });
    if (!preguntas.length) return '';
    return (
      '<div class="ag-caja ag-azul"><b>Lo que el agente necesita para seguir</b>' +
      preguntas.map(function (p) {
        return '<div class="ag-pregunta" data-n="' + p.n + '"><label><input type="checkbox" class="ag-conseguido"> ' +
          esc(p.n + '. ' + p.pregunta) + '</label><input class="input ag-nota" maxlength="300" placeholder="Nota (sin datos del paciente)"></div>';
      }).join('') +
      '<button type="button" class="btn-primary" data-ag-contestar>Contestar y volver a preparar</button></div>'
    );
  }

  function responder(cont, v, id, boton) {
    var respuestas = [];
    v.cuerpo.querySelectorAll('.ag-pregunta').forEach(function (p) {
      respuestas.push({
        n: parseInt(p.getAttribute('data-n'), 10),
        conseguido: p.querySelector('.ag-conseguido').checked,
        respuesta: p.querySelector('.ag-nota').value || '',
      });
    });
    boton.disabled = true;
    var salida = v.cuerpo.querySelector('#ag-resultado');
    salida.textContent = 'El agente vuelve a preparar la glosa…';
    esperarDetras(
      api('/agente/trabajos/' + id + '/responder-faltantes', { method: 'POST', body: { respuestas: respuestas, volver_a_preparar: true } }),
      function (s) {
        salida.textContent = 'El agente vuelve a preparar la glosa… lleva ' + s + ' s.';
      }
    )
      .then(function (r) {
        V2.aviso('Contestado. ' + ((r.nuevo && r.nuevo.mensaje) || ''), 'ok', 9000);
        v.cerrar();
        cargar(cont);
        var nuevo = r.nuevo && r.nuevo.resultado && r.nuevo.resultado.trabajo_id;
        if (nuevo) abrir(cont, nuevo);
      })
      .catch(function (e) {
        boton.disabled = false;
        salida.textContent = '';
        V2.aviso(e.message, 'error');
      });
  }

  // ── Los botones de la persona ─────────────────────────────────────────
  function aprobarYUsar(id, a, accionDelToken, igual, usar) {
    return api('/agente/trabajos/' + id + '/aprobar', {
      method: 'POST',
      body: { accion: accionDelToken, huella: a.huella, igual: !!igual },
    }).then(function (r) {
      if (r.estado === 'no_disponible') return r;
      return usar(r.token);
    });
  }

  function mostrarResultado(v, html) {
    var caja = v.cuerpo.querySelector('#ag-resultado');
    caja.innerHTML = html;
    caja.scrollIntoView({ block: 'nearest' });
  }

  function noDisponible(motivo, pasos) {
    return '<div class="ag-caja ag-ambar"><b>El agente no la radica:</b> ' + esc(motivo) + '<br><b>Cómo se hace:</b>' + lista2(pasos || []) + '</div>';
  }

  // Un formulario corto dentro de la ventana del trabajo (rechazar, radicar).
  function formulario(v, camposHtml, textoDelBoton, alConfirmar) {
    mostrarResultado(
      v,
      '<div class="ag-caja ag-azul">' + camposHtml +
        '<button type="button" class="btn-primary" data-ag-confirmar>' + esc(textoDelBoton) + '</button></div>'
    );
    var b = v.cuerpo.querySelector('[data-ag-confirmar]');
    b.onclick = function () {
      alConfirmar(b);
    };
    var primero = v.cuerpo.querySelector('#ag-resultado textarea, #ag-resultado input');
    if (primero) primero.focus();
  }

  function lista2(items) {
    return '<ul>' + items.map(function (i) {
      return '<li>' + esc(i) + '</li>';
    }).join('') + '</ul>';
  }

  function accion(cont, v, id, a, que, boton) {
    var hecho = function (r) {
      boton.disabled = false;
      return r;
    };
    var fallo = function (e) {
      boton.disabled = false;
      var det = e && e.datos && e.datos.detail && e.datos.detail.detalle;
      V2.aviso(e.message, 'error');
      if (det && det.length) mostrarResultado(v, '<div class="ag-caja ag-rojo"><b>Lo que frena:</b>' + lista2(det) + '</div>');
    };
    boton.disabled = true;
    if (que === 'liberar' || que === 'liberar-igual') {
      var igual = que === 'liberar-igual';
      if (igual && !window.confirm('El verificador frena este escrito. ¿Lo aprueba igual, así como está? Queda escrito que fue su decisión.')) {
        boton.disabled = false;
        return;
      }
      aprobarYUsar(id, a, 'liberar_borrador', igual, function (token) {
        return api('/agente/trabajos/' + id + '/liberar', { method: 'POST', body: { token: token } });
      })
        .then(hecho)
        .then(function (r) {
          V2.aviso(r.mensaje || 'Liberado.', 'ok', 9000);
          v.cerrar();
          cargar(cont);
        })
        .catch(fallo);
    } else if (que === 'rechazar') {
      boton.disabled = false;
      formulario(
        v,
        '<label class="ag-pregunta">¿Por qué lo rechaza? (sin datos del paciente)' +
          '<textarea class="input" id="ag-motivo" maxlength="400" rows="3"></textarea></label>',
        'Rechazar el borrador',
        function (b) {
          var motivo = (v.cuerpo.querySelector('#ag-motivo').value || '').trim();
          if (motivo.length < 3) return V2.aviso('Diga en pocas palabras por qué lo rechaza.', 'aviso');
          b.disabled = true;
          api('/agente/trabajos/' + id + '/rechazar', { method: 'POST', body: { motivo: motivo } })
            .then(function (r) {
              V2.aviso(r.mensaje, 'ok', 9000);
              v.cerrar();
              cargar(cont);
            })
            .catch(function (e) {
              b.disabled = false;
              fallo(e);
            });
        }
      );
    } else if (que === 'preparar') {
      api('/agente/trabajos/' + id + '/preparar-radicacion', { method: 'POST', body: {} })
        .then(hecho)
        .then(function (r) {
          mostrarResultado(
            v,
            '<div class="ag-caja ' + (r.listo ? 'ag-verde' : 'ag-ambar') + '"><b>' +
              (r.listo ? 'Listo para radicar.' : 'Todavía falta:') + '</b><ul>' +
              r.lista_de_chequeo.map(function (i) {
                var marca = i.ok === true ? '✅' : i.ok === false ? '❌' : '➖';
                return '<li>' + marca + ' ' + esc(i.nombre) + (i.detalle ? ' — ' + esc(i.detalle) : '') + '</li>';
              }).join('') +
              '</ul><b>Por dónde se radica:</b> ' + esc(r.canal.robot || r.canal.medio || r.canal.modo) +
              (r.canal.por_que_no ? '<div class="ag-pista">' + esc(r.canal.por_que_no) + '</div>' : '') +
              lista2(r.pasos) + '</div>'
          );
          cargar(cont);
        })
        .catch(fallo);
    } else if (que === 'radicar') {
      boton.disabled = false;
      var rad = (a.acciones && a.acciones.radicar) || {};
      if (rad.no_disponible) {
        // El agente no la radica (modo asistido o una entidad sin robot): los pasos a mano.
        mostrarResultado(v, noDisponible(rad.motivo, rad.pasos));
        return;
      }
      formulario(
        v,
        '<label class="ag-pregunta">El GI del día<input class="input" id="ag-gi" maxlength="40" placeholder="GI-33-____-2026"></label>',
        'Aprobar y pedir el robot',
        function (b) {
          var gi = (v.cuerpo.querySelector('#ag-gi').value || '').trim();
          if (gi.length < 5) return V2.aviso('Escriba el GI del día.', 'aviso');
          b.disabled = true;
          aprobarYUsar(id, a, 'radicar', false, function (token) {
            return api('/agente/trabajos/' + id + '/radicar', { method: 'POST', body: { token: token, gi: gi } });
          })
            .then(function (r) {
              if (r.estado === 'no_disponible') return mostrarResultado(v, noDisponible(r.motivo, r.pasos));
              mostrarResultado(v, '<div class="ag-caja ag-verde">' + esc(r.mensaje) + '</div>');
              cargar(cont);
            })
            .catch(function (e) {
              b.disabled = false;
              fallo(e);
            });
        }
      );
    } else if (que === 'seguimiento') {
      api('/agente/trabajos/' + id + '/seguimiento', { method: 'POST', body: {} })
        .then(hecho)
        .then(function (r) {
          var va = r.como_va || {};
          mostrarResultado(
            v,
            '<div class="ag-caja ' + (r.radicada ? 'ag-verde' : 'ag-gris') + '">' +
              (r.radicada
                ? 'La entidad ya la tiene radicada' + (va.numero_radicado ? ' (N° ' + esc(va.numero_radicado) + ')' : '') + '.'
                : 'Todavía no está radicada.' + (va.libro ? ' En el libro de radicación: ' + esc(va.libro.estado) + '.' : '')) +
              (r.se_cerro_ahora ? ' El trabajo quedó cerrado.' : '') + '</div>'
          );
          if (r.se_cerro_ahora) cargar(cont);
        })
        .catch(fallo);
    } else if (que === 'diferencias') {
      api('/agente/trabajos/' + id + '/diferencias')
        .then(hecho)
        .then(function (d) {
          if (!d.hay_borrador) return mostrarResultado(v, '<div class="ag-caja ag-gris">No hay una versión del borrador del agente para comparar.</div>');
          if (d.igual) return mostrarResultado(v, '<div class="ag-caja ag-verde">El escrito de ahora es el mismo que dejó el agente.</div>');
          mostrarResultado(
            v,
            '<div class="ag-caja ag-azul"><b>Lo que cambió:</b> ' + V2.num(d.quitadas) + ' palabras quitadas y ' + V2.num(d.agregadas) + ' agregadas' +
              (d.es_el_aprobado ? ' (el escrito de ahora es el aprobado)' : '') + '.<ul class="ag-cambios">' +
              d.cambios.map(function (c) {
                return '<li><span class="ag-quitado">' + esc(c.antes) + '</span> → <span class="ag-agregado">' + esc(c.ahora) + '</span></li>';
              }).join('') +
              '</ul></div>'
          );
        })
        .catch(fallo);
    } else {
      boton.disabled = false;
    }
  }

  // ── Responder una entidad completa (Fase 6, G-81) ──────────────────────
  // Todo sale de /agente/lotes-por-entidad (app/api/routers/agente_lotes_por_entidad.py).
  // Armar no gasta IA; «Preparar» corre por detrás y dice cuánto lleva; «Enviar» es UN clic
  // del gestor y manda exactamente lo que vio (la huella de cada escrito del tablero).
  var LOTE_ESTADOS = {
    LISTO: ['verde', 'Lista'],
    NO_LISTO: ['rojo', 'NO LISTO'],
    SIN_CALIFICAR: ['ambar', 'Sin calificar'],
    SIN_ESCRITO: ['gris', 'Sin escrito'],
    RADICADA: ['azul', 'Ya radicada'],
  };

  // Dólares con coma decimal, como el resto de cifras de la página: «US$ 0,42».
  function usd(v) {
    var n = Number(v);
    return 'US$ ' + (isFinite(n) ? n.toFixed(2).replace('.', ',') : '—');
  }
  function hayCifra(v) {
    return v !== null && v !== undefined && v !== '';
  }

  function cargarEntidades(cont) {
    var sel = cont.querySelector('#ag-lote-entidad');
    api('/agente/lotes-por-entidad/entidades')
      .then(function (d) {
        var lista = (d && d.entidades) || [];
        sel.innerHTML =
          '<option value="">Escoja la entidad</option>' +
          lista
            .map(function (e) {
              var cuantas = e.pide_excel ? 'con el Excel que mandó' : V2.num(e.abiertas) + ' abiertas';
              return '<option value="' + esc(e.entidad) + '">' + esc(e.entidad) + ' (' + cuantas + ')</option>';
            })
            .join('');
      })
      .catch(function () {
        sel.innerHTML = '<option value="">No se pudieron cargar las entidades</option>';
      });
  }

  // Los últimos lotes (coordinación ve los de todos, con quién lo armó). Al entrar a la
  // pantalla, el gestor ve otra vez su último lote abierto: si se fue a otra pantalla
  // mientras el agente preparaba, aquí lo encuentra (mandamiento 6).
  var LOTE_ABIERTO = { ARMADO: 1, PREPARANDO: 1, PREPARADO: 1 };
  function cargarMisLotes(cont, reabrir) {
    var caja = cont.querySelector('#ag-lote-mios');
    if (!caja) return;
    api('/agente/lotes-por-entidad?limite=5')
      .then(function (d) {
        var lotes = (d && d.lotes) || [];
        if (!lotes.length) {
          caja.innerHTML = '';
          return;
        }
        caja.innerHTML =
          'Últimos lotes: ' +
          lotes
            .map(function (l) {
              return '<button type="button" class="btn-ghost" data-agl-abrir="' + l.lote_id + '">#' + l.lote_id + ' ' + esc(l.entidad) +
                ' · ' + esc(l.estado) + (V2.esCoordinacion() && l.creado_por ? ' · ' + esc(l.creado_por) : '') + '</button>';
            })
            .join(' ');
        caja.querySelectorAll('[data-agl-abrir]').forEach(function (b) {
          b.onclick = function () {
            abrirLote(cont, b.getAttribute('data-agl-abrir'));
          };
        });
        var ultimo = lotes[0];
        if (reabrir && !V2.esCoordinacion() && LOTE_ABIERTO[ultimo.estado] && !cont.querySelector('#ag-lote').innerHTML) {
          abrirLote(cont, ultimo.lote_id);
        }
      })
      .catch(function () {
        caja.innerHTML = '';
      });
  }

  function abrirLote(cont, id) {
    var caja = cont.querySelector('#ag-lote');
    if (!caja) return;
    caja.innerHTML = V2.cargando('Abriendo el lote #' + esc(String(id)) + '…');
    api('/agente/lotes-por-entidad/' + encodeURIComponent(id))
      .then(function (tab) {
        pintarLote(cont, tab);
      })
      .catch(function (e) {
        caja.innerHTML = '<div class="ag-caja ag-rojo">' + esc(e.message) + '</div>';
      });
  }

  function armarLote(cont, boton) {
    var entidad = cont.querySelector('#ag-lote-entidad').value;
    if (!entidad) return V2.aviso('Escoja la entidad.', 'aviso');
    var forma = new FormData();
    forma.append('entidad', entidad);
    var archivo = cont.querySelector('#ag-lote-excel').files[0];
    if (archivo) forma.append('excel', archivo, archivo.name);
    boton.disabled = true;
    var caja = cont.querySelector('#ag-lote');
    caja.innerHTML = V2.cargando('Armando el lote de ' + entidad + '…');
    api('/agente/lotes-por-entidad', { method: 'POST', body: forma })
      .then(function (tab) {
        pintarLote(cont, tab);
        cargarMisLotes(cont, false);
      })
      .catch(function (e) {
        caja.innerHTML = '<div class="ag-caja ag-rojo">' + esc(e.message) + '</div>';
      })
      .then(function () {
        boton.disabled = false;
      });
  }

  function lasQueVan(tab, incluirNoListo) {
    var van = incluirNoListo ? ['LISTO', 'NO_LISTO', 'SIN_CALIFICAR'] : ['LISTO'];
    return tab.glosas.filter(function (f) {
      return van.indexOf(f.estado) > -1;
    });
  }

  function pintarLote(cont, tab) {
    // Si la persona ya está en otra pantalla, no hay dónde pintar: no es un error.
    var caja = cont.querySelector('#ag-lote');
    if (!caja) return;
    var c = tab.cuentas || {};
    var abierto = tab.estado !== 'ENVIADO' && tab.estado !== 'CANCELADO';
    var costo = tab.costo || {};
    var html =
      '<div class="ag-cabeza"><b>Lote #' + tab.lote_id + ' · ' + esc(tab.entidad) + '</b> ' + V2.etiqueta(tab.estado, abierto ? 'azul' : 'gris') +
      (tab.excel ? ' <span class="ag-pista">Con su Excel: ' + esc(tab.excel) + '</span>' : '') + '</div>' +
      '<p class="ag-resumen">' + V2.num(tab.total) + ' glosa(s): ' + V2.num(c.LISTO || 0) + ' lista(s) por ' + V2.cop(tab.valor_listas) +
      ', ' + V2.num(c.NO_LISTO || 0) + ' NO LISTO, ' + V2.num((c.SIN_ESCRITO || 0) + (c.SIN_CALIFICAR || 0)) + ' sin escrito o sin calificar y ' +
      V2.num(c.RADICADA || 0) + ' ya radicada(s).</p>';
    if (tab.faltan_en_la_bandeja && tab.faltan_en_la_bandeja.length) {
      html += '<div class="ag-caja ag-ambar"><b>Del Excel no están en su Bandeja:</b> ' + esc(tab.faltan_en_la_bandeja.join(', ')) +
        '. Impórtelas (o son de otro gestor): el Excel de la entidad sale con todas sus facturas, o no sale.</div>';
    }
    if (tab.resultado) html += '<div class="ag-caja ag-verde">' + esc(tab.resultado) + '</div>';
    var botones = [];
    if (abierto && tab.estado !== 'PREPARANDO' && tab.por_preparar > 0) {
      botones.push('<button type="button" class="btn-primary" data-agl-accion="preparar">Preparar con el agente (' + V2.num(tab.por_preparar) + ')</button>');
    }
    if (tab.estado === 'PREPARANDO') botones.push('<button type="button" class="btn-secondary" data-agl-accion="detener">Detener</button>');
    botones.push('<button type="button" class="btn-ghost" data-agl-accion="actualizar">Actualizar</button>');
    if (abierto) botones.push('<button type="button" class="btn-ghost" data-agl-accion="cancelar">Cancelar el lote</button>');
    if (tab.por_preparar > 0 && abierto) {
      html += '<p class="ag-pista" title="' + esc(costo.como_se_mide || '') + '">Pasan por la IA ' + V2.num(tab.por_preparar) + ' glosa(s)' +
        (hayCifra(costo.estimado_usd) ? ': más o menos ' + usd(costo.estimado_usd) : ': todavía no hay con qué calcular lo que cuesta') +
        (costo.tope_mes_usd ? '. Este mes van ' + usd(costo.gastado_mes_usd) + ' de ' + usd(costo.tope_mes_usd) : '') +
        '. Las que ya tienen escrito no gastan IA.</p>';
    }
    html += '<div class="ag-botones">' + botones.join('') + '</div><div id="ag-lote-avance" class="ag-avance" role="status">' +
      (tab.estado === 'PREPARANDO'
        ? 'El agente está preparando este lote: van ' + V2.num(tab.preparadas) + ' de ' + V2.num(tab.total) + '. «Actualizar» dice cómo va.'
        : '') +
      '</div>';
    html += '<div class="v2-panel"><table class="v2-tabla v2-tabla-densa"><thead><tr><th>Factura</th><th>Causal</th><th class="v2-num">Objetado</th><th>Estado</th><th>Por qué</th><th></th></tr></thead><tbody>' +
      tab.glosas
        .map(function (f) {
          var e = LOTE_ESTADOS[f.estado] || ['gris', f.estado];
          return '<tr><td>' + esc(f.factura || '—') + '</td><td>' + esc(f.codigo_glosa || '—') + '</td><td class="v2-num">' + V2.cop(f.valor_objetado) +
            '</td><td>' + V2.etiqueta(e[1], e[0]) + (f.borrador_sin_liberar ? ' ' + V2.etiqueta('Borrador del agente', 'azul') : '') +
            '</td><td class="ag-motivo">' + esc(f.motivo || '') + '</td><td><a href="#/bandeja?glosa=' + f.glosa_id + '">Abrir</a></td></tr>';
        })
        .join('') +
      '</tbody></table></div>';
    if (abierto && tab.por_correo) {
      var co = tab.correo || {};
      html += '<div class="ag-caja ag-azul ag-lote-envio"><b>Enviar a ' + esc(co.entidad || tab.entidad) + '</b>' +
        '<div class="ag-pista">Va a: ' + esc((co.para || []).join('; ')) + (co.excel ? ' · con su Excel lleno (' + esc(co.excel) + ')' : '') + '</div>' +
        '<label class="ag-pregunta">El GI del día<input class="input" id="ag-lote-gi" maxlength="40" placeholder="GI-33-____-2026"></label>' +
        '<label><input type="checkbox" id="ag-lote-igual"> Incluir las NO LISTO y las sin calificar: usted decide enviarlas así («Enviar igual»)</label>' +
        '<div class="ag-botones"><button type="button" class="btn-secondary" data-agl-accion="prueba">Enviar una prueba al buzón</button>' +
        '<button type="button" class="btn-primary" data-agl-accion="enviar">Enviar a ' + esc(co.entidad || tab.entidad) + '</button></div></div>';
    } else if (abierto) {
      html += '<div class="ag-caja ag-ambar">' + esc(tab.entidad) + ' no se contesta por correo: con los escritos listos, radíquela por su canal en «Radicar respuestas».</div>';
    }
    caja.innerHTML = html;
    caja.querySelectorAll('[data-agl-accion]').forEach(function (b) {
      b.onclick = function () {
        accionDelLote(cont, tab, b.getAttribute('data-agl-accion'), b);
      };
    });
  }

  function accionDelLote(cont, tab, que, boton) {
    var base = '/agente/lotes-por-entidad/' + tab.lote_id;
    var otraVez = function (r) {
      pintarLote(cont, r);
      cargarMisLotes(cont, false);
    };
    var fallo = function (e) {
      boton.disabled = false;
      V2.aviso(e.message, 'error', 12000);
    };
    if (que === 'actualizar') return api(base).then(otraVez).catch(fallo);
    if (que === 'detener') return api(base + '/detener', { method: 'POST', body: {} }).then(otraVez).catch(fallo);
    if (que === 'cancelar') {
      if (!window.confirm('¿Cancela el lote? No se toca ninguna glosa; el Excel guardado se borra.')) return;
      return api(base + '/cancelar', { method: 'POST', body: {} }).then(otraVez).catch(fallo);
    }
    if (que === 'preparar') {
      var costo = tab.costo || {};
      var pregunta = 'El agente va a analizar ' + tab.por_preparar + ' glosa(s) con la IA' +
        (hayCifra(costo.estimado_usd) ? ' (más o menos ' + usd(costo.estimado_usd) + ')' : '') +
        '. Corre por detrás y puede tardar. ¿Empieza?';
      if (!window.confirm(pregunta)) return;
      boton.disabled = true;
      var avance = cont.querySelector('#ag-lote-avance');
      var vueltas = 0;
      return esperarDetras(api(base + '/preparar', { method: 'POST', body: {} }), function (s) {
        avance.textContent = 'El agente está preparando el lote… lleva ' + s + ' s. Puede seguir en otra pantalla.';
        vueltas += 1;
        if (vueltas % 4 === 0) {
          api(base).then(function (r) {
            avance.textContent = 'Preparadas ' + V2.num(r.preparadas) + ' de ' + V2.num(r.total) + '… lleva ' + s + ' s.';
          }).catch(function () {});
        }
      })
        .then(function (r) {
          V2.aviso('El agente terminó el lote: revise el tablero antes de enviar.', 'ok', 9000);
          otraVez(r);
        })
        .catch(fallo);
    }
    if (que === 'prueba' || que === 'enviar') {
      var gi = (cont.querySelector('#ag-lote-gi').value || '').trim();
      if (gi.length < 5) return V2.aviso('Escriba el GI del día.', 'aviso');
      var igual = cont.querySelector('#ag-lote-igual').checked;
      var van = lasQueVan(tab, igual);
      if (!van.length) return V2.aviso('No hay facturas para enviar en este lote.', 'aviso');
      var prueba = que === 'prueba';
      if (!prueba) {
        var valor = van.reduce(function (s, f) { return s + (f.valor_objetado || 0); }, 0);
        if (!window.confirm('Se envían ' + van.length + ' factura(s) por ' + V2.cop(valor) + ' a ' + tab.entidad + ' con el ' + gi +
          (igual ? ', incluidas las NO LISTO (decisión suya)' : '') + '. Quedan radicadas. ¿Envía?')) return;
      }
      var vistas = {};
      van.forEach(function (f) { vistas[String(f.glosa_id)] = f.huella; });
      boton.disabled = true;
      return api(base + '/enviar', { method: 'POST', body: { gi: gi, vistas: vistas, incluir_no_listo: igual, prueba: prueba }, blob: true })
        .then(function (r) {
          V2.bajar(r.blob, r.nombre || (prueba ? 'constancia-prueba.pdf' : gi + '.zip'));
          V2.aviso(prueba
            ? 'Prueba enviada al buzón del hospital. No se radicó nada.'
            : 'Enviado a ' + tab.entidad + ': ' + van.length + ' factura(s) con el ' + gi + '. Se descargó el ZIP del GI.', 'ok', 14000);
          return api(base).then(otraVez);
        })
        .catch(fallo);
    }
  }

  V2.pantalla('agente', { titulo: 'Agente de IA', mostrar: mostrar });
})();
