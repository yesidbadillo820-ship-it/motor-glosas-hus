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
      lanzar(cont, this, api('/agente/bandeja/siguiente', { method: 'POST', body: {} }));
    };
    cont.querySelector('#ag-preparar').onclick = function () {
      var id = parseInt(cont.querySelector('#ag-glosa').value, 10);
      if (!(id > 0)) return V2.aviso('Escriba el número de la glosa (solo cifras).', 'aviso');
      lanzar(cont, this, api('/agente/bandeja/preparar/' + id, { method: 'POST', body: {} }));
    };
    cont.querySelectorAll('[data-ag-grupo]').forEach(function (b) {
      b.onclick = function () {
        estado.grupo = b.getAttribute('data-ag-grupo');
        cargar(cont);
      };
    });
    cargar(cont);
    if (V2.esCoordinacion()) cargarMetricas(cont);
  }

  function lanzar(cont, boton, promesa) {
    var avance = cont.querySelector('#ag-avance');
    boton.disabled = true;
    avance.textContent = 'El agente está trabajando…';
    esperarDetras(promesa, function (s) {
      avance.textContent = 'El agente está trabajando… lleva ' + s + ' s. Puede seguir en otra pantalla.';
    })
      .then(function (r) {
        boton.disabled = false;
        avance.textContent = '';
        V2.aviso((r && r.mensaje) || 'El agente terminó.', r && r.estado === 'lista_para_revision' ? 'exito' : 'info', 9000);
        cargar(cont);
        var tid = r && r.resultado && r.resultado.trabajo_id;
        if (tid) abrir(cont, tid);
      })
      .catch(function (e) {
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
          '<th>#</th><th>Factura</th><th>Entidad</th><th>Causal</th><th class="num">Objetado</th>' +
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
      '</td><td>' + esc(t.codigo_glosa || '—') + '</td><td class="num">' + V2.cop(t.valor_objetado) + '</td><td>' +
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
        return '<tr><td>' + p.orden + '</td><td>' + esc(p.herramienta) + '</td><td>' + esc(p.estado) + '</td><td class="num">' +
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
        V2.aviso('Contestado. ' + ((r.nuevo && r.nuevo.mensaje) || ''), 'exito', 9000);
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
          V2.aviso(r.mensaje || 'Liberado.', 'exito', 9000);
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
              V2.aviso(r.mensaje, 'exito', 9000);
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

  V2.pantalla('agente', { titulo: 'Agente de IA', mostrar: mostrar });
})();
