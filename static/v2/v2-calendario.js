/* ═══════════════════════════════════════════════════════════════════
   /v2 — CALENDARIO DE CONCILIACIONES (29-10-2026, etapa 2 del plan)

   Yesid, 29-10-2026: «colocar un calendario en conciliaciones pero grande
   dinamico donde coloquen los datos de la conciliacion y hasta el link para
   no perder nada». Y: «se van armando mes a mes cada vez que sale una
   concilicion».

   · El mes grande, la semana o la lista. En cada día, una pastilla por mesa
     con el color de su tipo; las dudosas van con borde punteado, las
     canceladas tachadas. Los festivos de Colombia, en rojo.
   · Clic en un día: anotar una mesa ese día. Clic en una mesa: todo lo de la
     mesa, con «Entrar a la reunión», cambiar el estado, unirla al acta.
   · Las notas del mes, como el cuadro «Notas» de cada hoja del Excel.
   · Cargar el cronograma de Excel, con la vista previa antes de cargar, y
     bajarlo en Excel con la misma forma.
   Rutas: /agenda-conciliaciones (app/api/routers/agenda_conciliaciones.py).
   ═══════════════════════════════════════════════════════════════════ */
(function () {
  'use strict';
  var esc = V2.esc;
  var api = V2.api;

  var TIPOS = [
    ['GLOSAS', 'Glosas'],
    ['SOAT', 'SOAT'],
    ['CARTERA', 'Cartera'],
    ['DEVOLUCIONES', 'Devoluciones'],
    ['COVID', 'Covid'],
    ['CIRCULAR_030', 'Circular 030'],
    ['OTRO', 'Otro'],
  ];
  var ESTADOS = [
    ['PROGRAMADA', 'Programada'],
    ['REALIZADA', 'Realizada'],
    ['REPROGRAMADA', 'Reprogramada'],
    ['CANCELADA', 'Cancelada'],
  ];
  var DIAS = ['Lunes', 'Martes', 'Miércoles', 'Jueves', 'Viernes', 'Sábado', 'Domingo'];
  var MAX_EN_DIA = 4;

  var estado = { mes: null, vista: 'mes', semana: null, filtros: { entidad: '', tipo: '', responsable: '' }, datos: null };
  var entidades = null;

  function primeroDelMes(iso) {
    var p = iso.split('-');
    return new Date(+p[0], +p[1] - 1, 1);
  }
  function lunesDe(d) {
    var x = new Date(d.getFullYear(), d.getMonth(), d.getDate());
    x.setDate(x.getDate() - ((x.getDay() + 6) % 7));
    return x;
  }
  function sumarDias(d, n) {
    var x = new Date(d.getFullYear(), d.getMonth(), d.getDate());
    x.setDate(x.getDate() + n);
    return x;
  }
  function claseTipo(m) {
    return 't-' + (m.tipo || 'SIN');
  }
  function ruta() {
    return (
      '#/calendario?mes=' + estado.mes.slice(0, 7) + '&vista=' + estado.vista +
      (estado.vista === 'semana' && estado.semana ? '&semana=' + estado.semana : '')
    );
  }

  // ── La pantalla ─────────────────────────────────────────────────────
  function mostrar(cont, params) {
    var hoy = V2.hoyISO();
    var mes = /^\d{4}-\d{2}$/.test(params.get('mes') || '') ? params.get('mes') + '-01' : hoy.slice(0, 7) + '-01';
    estado.mes = mes;
    estado.vista = ['mes', 'semana', 'lista'].indexOf(params.get('vista')) > -1 ? params.get('vista') : 'mes';
    estado.semana = /^\d{4}-\d{2}-\d{2}$/.test(params.get('semana') || '') ? params.get('semana') : V2.isoDe(lunesDe(new Date()));

    var acciones =
      (V2.puedeEditar()
        ? '<button type="button" class="btn-primary" id="cal-anotar">+ Anotar una mesa</button>' +
          '<button type="button" class="btn-secondary" id="cal-cargar">Cargar el cronograma de Excel</button>'
        : '') +
      '<button type="button" class="btn-secondary" id="cal-bajar">Bajar en Excel</button>';
    cont.innerHTML =
      V2.cabeza(
        'Calendario de conciliaciones',
        'Cada mesa con su fecha, su hora, el enlace de la reunión, el responsable y el acta. ' +
          'Se anota cuando sale la conciliación; nada se queda por fuera.',
        acciones
      ) +
      '<div class="v2-cal-barra">' +
      '<button type="button" class="btn-secondary btn-sm" id="cal-ant" aria-label="Mes anterior">‹</button>' +
      '<span class="v2-cal-mes" id="cal-titulo"></span>' +
      '<button type="button" class="btn-secondary btn-sm" id="cal-sig" aria-label="Mes siguiente">›</button>' +
      '<button type="button" class="btn-secondary btn-sm" id="cal-hoy">Hoy</button>' +
      '<span class="v2-cal-vistas" role="group" aria-label="Cómo ver el calendario">' +
      '<button type="button" data-vista="mes">Mes</button><button type="button" data-vista="semana">Semana</button>' +
      '<button type="button" data-vista="lista">Lista</button></span>' +
      '<input class="v2-control" id="cal-f-entidad" placeholder="Entidad" aria-label="Filtrar por entidad" value="' + esc(estado.filtros.entidad) + '"/>' +
      '<select class="v2-control" id="cal-f-tipo" aria-label="Filtrar por tipo"><option value="">Todos los tipos</option>' +
      TIPOS.map(function (t) {
        return '<option value="' + t[0] + '"' + (estado.filtros.tipo === t[0] ? ' selected' : '') + '>' + t[1] + '</option>';
      }).join('') +
      '<option value="SIN"' + (estado.filtros.tipo === 'SIN' ? ' selected' : '') + '>Sin tipo</option></select>' +
      '<input class="v2-control" id="cal-f-resp" placeholder="Responsable" aria-label="Filtrar por responsable" value="' + esc(estado.filtros.responsable) + '"/>' +
      '</div>' +
      '<div class="v2-cal-lado"><div id="cal-cuerpo">' + V2.cargando('Leyendo el calendario…') + '</div>' +
      '<aside><div class="v2-panel"><div class="v2-panel-cuerpo">' +
      '<h2 class="v2-sec-titulo">Notas del mes</h2><div class="v2-notas-mes" id="cal-notas">' + V2.cargando() + '</div></div></div>' +
      '<div class="v2-panel" style="margin-top:12px"><div class="v2-panel-cuerpo"><h2 class="v2-sec-titulo">Este mes</h2><div id="cal-resumen"></div>' +
      '<div class="v2-leyenda">' +
      TIPOS.map(function (t) {
        return '<span class="v2-mesa t-' + t[0] + '">' + t[1] + '</span>';
      }).join('') +
      '<span class="v2-mesa t-SIN v2-revisar">Para revisar</span></div></div></div></aside></div>';

    cont.querySelectorAll('.v2-cal-vistas button').forEach(function (b) {
      b.setAttribute('aria-pressed', b.getAttribute('data-vista') === estado.vista ? 'true' : 'false');
      b.onclick = function () {
        estado.vista = b.getAttribute('data-vista');
        V2.ir(ruta());
      };
    });
    cont.querySelector('#cal-ant').onclick = function () {
      mover(-1);
    };
    cont.querySelector('#cal-sig').onclick = function () {
      mover(1);
    };
    cont.querySelector('#cal-hoy').onclick = function () {
      estado.mes = V2.hoyISO().slice(0, 7) + '-01';
      estado.semana = V2.isoDe(lunesDe(new Date()));
      V2.ir(ruta());
    };
    var demora;
    ['cal-f-entidad', 'cal-f-tipo', 'cal-f-resp'].forEach(function (id) {
      var el = cont.querySelector('#' + id);
      el.addEventListener(el.tagName === 'SELECT' ? 'change' : 'input', function () {
        clearTimeout(demora);
        demora = setTimeout(function () {
          estado.filtros = {
            entidad: cont.querySelector('#cal-f-entidad').value.trim(),
            tipo: cont.querySelector('#cal-f-tipo').value,
            responsable: cont.querySelector('#cal-f-resp').value.trim(),
          };
          cargar(cont);
        }, 300);
      });
    });
    if (V2.puedeEditar()) {
      cont.querySelector('#cal-anotar').onclick = function () {
        formulario(null, estado.vista === 'semana' ? estado.semana : null);
      };
      cont.querySelector('#cal-cargar').onclick = cargarExcel;
    }
    cont.querySelector('#cal-bajar').onclick = function () {
      var b = this;
      b.disabled = true;
      api('/agenda-conciliaciones/exportar.xlsx?anio=' + estado.mes.slice(0, 4), { blob: true })
        .then(function (r) {
          V2.bajar(r.blob, r.nombre || 'CALENDARIO_CONCILIACIONES.xlsx');
        })
        .catch(function (e) {
          V2.aviso(e.message, 'error');
        })
        .then(function () {
          b.disabled = false;
        });
    };
    cargar(cont);
  }

  function mover(n) {
    if (estado.vista === 'semana') {
      var s = estado.semana.split('-');
      var lunes = sumarDias(new Date(+s[0], +s[1] - 1, +s[2]), 7 * n);
      estado.semana = V2.isoDe(lunes);
      estado.mes = estado.semana.slice(0, 7) + '-01';
    } else {
      var d = primeroDelMes(estado.mes);
      d.setMonth(d.getMonth() + n);
      estado.mes = V2.isoDe(d);
    }
    V2.ir(ruta());
  }

  function rango() {
    if (estado.vista === 'semana') {
      var s = estado.semana.split('-');
      var lunes = new Date(+s[0], +s[1] - 1, +s[2]);
      return { desde: V2.isoDe(lunes), hasta: V2.isoDe(sumarDias(lunes, 6)) };
    }
    var primero = primeroDelMes(estado.mes);
    if (estado.vista === 'lista') {
      return { desde: V2.isoDe(primero), hasta: V2.isoDe(new Date(primero.getFullYear(), primero.getMonth() + 1, 0)) };
    }
    // El mes completo en semanas de lunes a domingo, como el Excel.
    var desde = lunesDe(primero);
    var ultimo = new Date(primero.getFullYear(), primero.getMonth() + 1, 0);
    var hasta = sumarDias(lunesDe(ultimo), 6);
    return { desde: V2.isoDe(desde), hasta: V2.isoDe(hasta) };
  }

  function cargar(cont) {
    var cuerpo = cont.querySelector('#cal-cuerpo');
    var r = rango();
    var primero = primeroDelMes(estado.mes);
    cont.querySelector('#cal-titulo').textContent =
      estado.vista === 'semana'
        ? 'Semana del ' + V2.fechaDia(r.desde)
        : V2.MESES[primero.getMonth()].charAt(0).toUpperCase() + V2.MESES[primero.getMonth()].slice(1) + ' de ' + primero.getFullYear();
    var q =
      '/agenda-conciliaciones?desde=' + r.desde + '&hasta=' + r.hasta +
      (estado.filtros.entidad ? '&entidad=' + encodeURIComponent(estado.filtros.entidad) : '') +
      (estado.filtros.tipo ? '&tipo=' + encodeURIComponent(estado.filtros.tipo) : '') +
      (estado.filtros.responsable ? '&responsable=' + encodeURIComponent(estado.filtros.responsable) : '');
    api(q)
      .then(function (d) {
        estado.datos = d;
        if (estado.vista === 'lista') pintarLista(cuerpo, d);
        else pintarGrilla(cuerpo, d, r);
        pintarResumen(cont.querySelector('#cal-resumen'), d);
      })
      .catch(function (e) {
        V2.error(cuerpo, e, function () {
          cargar(cont);
        });
      });
    cargarNotas(cont.querySelector('#cal-notas'), primero.getFullYear(), primero.getMonth() + 1);
  }

  function pintarResumen(caja, d) {
    var mesActual = estado.mes.slice(0, 7);
    var delMes = d.mesas.filter(function (m) {
      return estado.vista !== 'mes' || m.fecha.slice(0, 7) === mesActual;
    });
    var revisar = delMes.filter(function (m) {
      return m.revisar;
    }).length;
    var porConfirmar = delMes.filter(function (m) {
      return m.estado === 'PROGRAMADA' && m.fecha < V2.hoyISO();
    }).length;
    caja.innerHTML =
      '<ul class="v2-lista-simple">' +
      '<li><span><b>' + V2.num(delMes.length) + '</b> mesas</span></li>' +
      '<li><span><b>' + V2.num(revisar) + '</b> para revisar</span></li>' +
      '<li><span><b>' + V2.num(porConfirmar) + '</b> ya pasaron y siguen «Programadas»: confirme si se hicieron</span></li>' +
      '</ul>';
  }

  function textoPastilla(m) {
    return (m.hora_inicio ? m.hora_inicio + ' ' : '') + m.entidad;
  }
  function titulo(m) {
    return (
      [m.hora_inicio, m.entidad, m.tipo_nombre, m.responsable, m.estado_nombre].filter(Boolean).join(' · ') +
      (m.revisar ? ' · Para revisar: ' + (m.revisar_motivo || '') : '')
    );
  }
  function pastilla(m) {
    return (
      '<button type="button" class="v2-mesa ' + claseTipo(m) + (m.revisar ? ' v2-revisar' : '') +
      (m.estado === 'CANCELADA' ? ' v2-cancelada' : '') + '" data-mesa="' + m.id + '" title="' + esc(titulo(m)) + '">' +
      esc(textoPastilla(m)) + '</button>'
    );
  }

  function pintarGrilla(cuerpo, d, r) {
    var porDia = {};
    d.mesas.forEach(function (m) {
      (porDia[m.fecha] = porDia[m.fecha] || []).push(m);
    });
    var hoy = V2.hoyISO();
    var mesActual = estado.mes.slice(0, 7);
    var s = r.desde.split('-');
    var dia = new Date(+s[0], +s[1] - 1, +s[2]);
    var html = '<div class="v2-cal' + (estado.vista === 'semana' ? ' v2-cal-semana' : '') + '" role="grid">';
    html += DIAS.map(function (n) {
      return '<div class="v2-cal-dia-semana" role="columnheader">' + n + '</div>';
    }).join('');
    while (V2.isoDe(dia) <= r.hasta) {
      var iso = V2.isoDe(dia);
      var mesas = porDia[iso] || [];
      var festivo = (d.festivos || {})[iso];
      var clases = 'v2-cal-dia' +
        (estado.vista === 'mes' && iso.slice(0, 7) !== mesActual ? ' fuera' : '') +
        (iso === hoy ? ' hoy' : '') + (festivo ? ' festivo' : '');
      var max = estado.vista === 'semana' ? 50 : MAX_EN_DIA;
      html +=
        '<div class="' + clases + '" role="gridcell" data-dia="' + iso + '" aria-label="' + esc(V2.fechaDia(iso) + (festivo ? ', festivo: ' + festivo : '') + ', ' + mesas.length + ' mesas') + '">' +
        '<span class="v2-cal-num">' + dia.getDate() + '</span>' +
        (festivo ? '<span class="v2-cal-festivo">' + esc(festivo) + '</span>' : '') +
        mesas.slice(0, max).map(pastilla).join('') +
        (mesas.length > max ? '<button type="button" class="v2-mas" data-dia-mas="' + iso + '">+' + (mesas.length - max) + ' más</button>' : '') +
        '</div>';
      dia = sumarDias(dia, 1);
    }
    html += '</div>';
    if (!d.mesas.length) {
      html +=
        '<p class="v2-tenue" style="margin-top:10px">No hay mesas en este ' + (estado.vista === 'semana' ? 'semana' : 'mes') +
        (V2.puedeEditar() ? '. Haga clic en un día para anotar una.' : '.') + '</p>';
    }
    cuerpo.innerHTML = html;
    activar(cuerpo, d);
  }

  function pintarLista(cuerpo, d) {
    if (!d.mesas.length) {
      cuerpo.innerHTML = V2.vacio(
        'No hay mesas en este mes',
        V2.puedeEditar() ? 'Use «+ Anotar una mesa» cuando salga una conciliación.' : ''
      );
      return;
    }
    cuerpo.innerHTML =
      '<div class="tbl-wrap"><table class="v2-tabla"><thead><tr><th>Fecha</th><th>Hora</th><th>Entidad</th><th>Tipo</th>' +
      '<th>Responsable</th><th>Estado</th><th>Acta</th><th>Reunión</th></tr></thead><tbody>' +
      d.mesas
        .map(function (m) {
          var enlace = V2.enlaceSeguro(m.enlace);
          return (
            '<tr class="v2-fila-clic" data-mesa="' + m.id + '" tabindex="0"><td>' + V2.fechaDia(m.fecha) + '</td><td>' +
            esc(m.hora_inicio || '—') + '</td><td><b>' + esc(m.entidad) + '</b>' +
            (m.revisar ? ' ' + V2.etiqueta('Para revisar', 'ambar') : '') + '</td><td><span class="v2-mesa ' + claseTipo(m) +
            '" style="display:inline-block;width:auto">' + esc(m.tipo_nombre) + '</span></td><td>' + esc(m.responsable || '—') +
            '</td><td>' + etiquetaEstado(m) + '</td><td>' + (m.acta_numero ? 'Acta ' + esc(m.acta_numero) : '—') + '</td><td>' +
            (enlace ? '<a href="' + esc(enlace) + '" target="_blank" rel="noopener noreferrer" data-no-abrir="1">Entrar</a>' : '—') +
            '</td></tr>'
          );
        })
        .join('') +
      '</tbody></table></div>';
    activar(cuerpo, d);
  }

  function etiquetaEstado(m) {
    if (m.estado === 'PROGRAMADA' && m.fecha < V2.hoyISO()) return V2.etiqueta('Programada · ¿se hizo?', 'ambar');
    var tono = { PROGRAMADA: 'azul', REALIZADA: 'verde', REPROGRAMADA: 'morado', CANCELADA: 'gris' }[m.estado] || 'gris';
    return V2.etiqueta(m.estado_nombre || m.estado, tono);
  }

  function activar(cuerpo, d) {
    var porId = {};
    d.mesas.forEach(function (m) {
      porId[m.id] = m;
    });
    cuerpo.querySelectorAll('[data-mesa]').forEach(function (el) {
      function abrir(e) {
        if (e && e.target && e.target.getAttribute('data-no-abrir')) return;
        if (e) e.stopPropagation();
        detalle(porId[el.getAttribute('data-mesa')]);
      }
      el.addEventListener('click', abrir);
      if (el.tagName === 'TR') {
        el.addEventListener('keydown', function (e) {
          if (e.key === 'Enter') abrir(e);
        });
      }
    });
    cuerpo.querySelectorAll('[data-dia-mas]').forEach(function (b) {
      b.addEventListener('click', function (e) {
        e.stopPropagation();
        var iso = b.getAttribute('data-dia-mas');
        listaDelDia(iso, d.mesas.filter(function (m) {
          return m.fecha === iso;
        }));
      });
    });
    if (V2.puedeEditar()) {
      cuerpo.querySelectorAll('.v2-cal-dia[data-dia]').forEach(function (celda) {
        celda.addEventListener('click', function () {
          formulario(null, celda.getAttribute('data-dia'));
        });
      });
    }
  }

  function listaDelDia(iso, mesas) {
    var v = V2.ventana(
      'Mesas del ' + V2.fechaDia(iso),
      '<div class="v2-leyenda" style="flex-direction:column">' + mesas.map(pastilla).join('') + '</div>'
    );
    v.cuerpo.querySelectorAll('[data-mesa]').forEach(function (b) {
      b.onclick = function () {
        var m = mesas.filter(function (x) {
          return String(x.id) === b.getAttribute('data-mesa');
        })[0];
        v.cerrar();
        detalle(m);
      };
    });
  }

  // ── Una mesa ────────────────────────────────────────────────────────
  function dato(nombre, valor) {
    return '<div><dt>' + esc(nombre) + '</dt><dd>' + (valor === null || valor === undefined || valor === '' ? '—' : valor) + '</dd></div>';
  }

  function detalle(m) {
    var enlace = V2.enlaceSeguro(m.enlace);
    var html =
      '<div class="v2-veredicto">' + '<span class="v2-mesa ' + claseTipo(m) + '" style="width:auto">' + esc(m.tipo_nombre) + '</span> ' +
      etiquetaEstado(m) + (m.revisar ? ' ' + V2.etiqueta('Para revisar', 'ambar') : '') + '</div>' +
      (m.revisar ? '<p class="v2-cita">' + esc(m.revisar_motivo || '') + '</p>' : '') +
      '<dl class="v2-datos" style="margin-top:10px">' +
      dato('Fecha', V2.fechaDia(m.fecha)) +
      dato('Hora', esc([m.hora_inicio, m.hora_fin].filter(Boolean).join(' a '))) +
      dato('Entidad', esc(m.entidad)) +
      dato('NIT', esc(m.nit)) +
      dato('Responsable', esc(m.responsable)) +
      dato('Modalidad', esc(m.modalidad === 'VIRTUAL' ? 'Virtual' : m.modalidad === 'PRESENCIAL' ? 'Presencial' : '')) +
      dato('Lugar', esc(m.lugar)) +
      dato('Valor a conciliar', m.valor !== null && m.valor !== undefined ? V2.cop(m.valor) : '') +
      dato('Acta', m.mesa_id ? 'Acta ' + esc(m.acta_numero || m.mesa_id) + ' (' + esc(m.acta_estado || '') + ')' : '') +
      '</dl>' +
      (enlace
        ? '<div class="v2-ventana-pie" style="justify-content:flex-start">' +
          '<a class="btn-primary" href="' + esc(enlace) + '" target="_blank" rel="noopener noreferrer">Entrar a la reunión</a>' +
          '<button type="button" class="btn-secondary" id="mesa-copiar">Copiar el enlace</button></div>'
        : '') +
      (m.notas ? '<h3 class="v2-sec-titulo" style="margin-top:12px">Notas</h3><p class="v2-cita">' + esc(m.notas) + '</p>' : '') +
      (m.origen === 'EXCEL'
        ? '<p class="v2-tenue">Cargada del cronograma de Excel (' + esc(m.origen_detalle || '') + '): «' + esc(m.texto_original || '') + '»</p>'
        : '') +
      '<p class="v2-tenue">Anotada por ' + esc(m.creado_por || '—') + ' el ' + V2.fechaHora(m.creado_en) +
      (m.actualizado_por ? '; último cambio de ' + esc(m.actualizado_por) + ' el ' + V2.fechaHora(m.actualizado_en) : '') + '.</p>' +
      (V2.puedeEditar()
        ? '<div class="v2-ventana-pie">' +
          (m.revisar ? '<button type="button" class="btn-secondary" data-accion="revisada">Ya la revisé</button>' : '') +
          (m.estado !== 'REALIZADA' ? '<button type="button" class="btn-secondary" data-accion="realizada">Marcar realizada</button>' : '') +
          (m.estado !== 'CANCELADA' ? '<button type="button" class="btn-secondary" data-accion="cancelada">Cancelar la mesa</button>' : '') +
          '<button type="button" class="btn-peligro" data-accion="quitar">Quitar del calendario</button>' +
          '<button type="button" class="btn-primary" data-accion="editar">Cambiar</button></div>'
        : '');
    var v = V2.ventana(m.entidad + ' — ' + V2.fechaDia(m.fecha), html, { ancha: false });
    var copiar = v.cuerpo.querySelector('#mesa-copiar');
    if (copiar) {
      copiar.onclick = function () {
        try {
          navigator.clipboard.writeText(enlace).then(function () {
            V2.aviso('Enlace copiado.', 'ok');
          });
        } catch (e) {
          V2.aviso('No se pudo copiar: ' + enlace, 'error');
        }
      };
    }
    v.cuerpo.querySelectorAll('[data-accion]').forEach(function (b) {
      b.onclick = function () {
        var accion = b.getAttribute('data-accion');
        if (accion === 'editar') {
          v.cerrar();
          formulario(m);
          return;
        }
        if (accion === 'quitar') {
          if (!confirm('¿Quitar esta mesa del calendario? No se borra: queda guardada con su nombre y la fecha, y se puede recuperar.')) return;
          api('/agenda-conciliaciones/' + m.id, { method: 'DELETE' }).then(listo(v, 'Mesa quitada del calendario.'), fallo);
          return;
        }
        var cambios =
          accion === 'revisada' ? { revisada: true } : accion === 'realizada' ? { estado: 'REALIZADA' } : { estado: 'CANCELADA' };
        api('/agenda-conciliaciones/' + m.id, { method: 'PATCH', body: cambios }).then(listo(v, 'Listo.'), fallo);
      };
    });
  }

  function listo(v, texto) {
    return function () {
      if (v) v.cerrar();
      V2.aviso(texto, 'ok');
      V2.recargarPantalla();
    };
  }
  function fallo(e) {
    V2.aviso(e.message, 'error');
  }

  // ── Anotar o cambiar ────────────────────────────────────────────────
  function opciones(lista, actual, vacio) {
    return (
      (vacio ? '<option value="">' + vacio + '</option>' : '') +
      lista
        .map(function (o) {
          return '<option value="' + o[0] + '"' + (o[0] === actual ? ' selected' : '') + '>' + o[1] + '</option>';
        })
        .join('')
    );
  }

  function formulario(m, fecha) {
    m = m || {};
    var nueva = !m.id;
    var html =
      '<form id="mesa-form" novalidate>' +
      '<div class="v2-fila">' +
      '<label class="v2-campo">Fecha<input id="mf-fecha" type="date" required value="' + esc(m.fecha || fecha || V2.hoyISO()) + '"/></label>' +
      '<label class="v2-campo">Hora de inicio<input id="mf-hora-inicio" type="time" value="' + esc(m.hora_inicio || '') + '"/></label>' +
      '<label class="v2-campo">Hora de fin<input id="mf-hora-fin" type="time" value="' + esc(m.hora_fin || '') + '"/></label>' +
      '</div>' +
      '<div class="v2-fila">' +
      '<label class="v2-campo">Entidad<input id="mf-entidad" list="mf-entidades" required autocomplete="off" value="' + esc(m.entidad || '') + '"/><datalist id="mf-entidades"></datalist></label>' +
      '<label class="v2-campo">NIT<input id="mf-nit" value="' + esc(m.nit || '') + '"/></label>' +
      '</div>' +
      '<div class="v2-fila">' +
      '<label class="v2-campo">Tipo<select id="mf-tipo">' + opciones(TIPOS, m.tipo || '', 'Sin tipo') + '</select></label>' +
      '<label class="v2-campo">Responsable<input id="mf-responsable" value="' + esc(m.responsable || '') + '"/></label>' +
      '</div>' +
      '<div class="v2-fila">' +
      '<label class="v2-campo">Modalidad<select id="mf-modalidad">' +
      opciones([['VIRTUAL', 'Virtual'], ['PRESENCIAL', 'Presencial']], m.modalidad || 'VIRTUAL', 'Sin decir') + '</select></label>' +
      '<label class="v2-campo">Valor a conciliar<input id="mf-valor" type="number" min="0" step="1" value="' + esc(m.valor !== null && m.valor !== undefined ? m.valor : '') + '"/></label>' +
      (nueva ? '' : '<label class="v2-campo">Estado<select id="mf-estado">' + opciones(ESTADOS, m.estado || 'PROGRAMADA') + '</select></label>') +
      '</div>' +
      '<label class="v2-campo">Enlace de la reunión<input id="mf-enlace" type="url" placeholder="https://…" value="' + esc(m.enlace || '') + '"/>' +
      '<span class="v2-ayuda">Teams, Meet, Zoom… Tiene que empezar con https://</span></label>' +
      '<label class="v2-campo">Lugar (si es presencial)<input id="mf-lugar" value="' + esc(m.lugar || '') + '"/></label>' +
      (V2.puedeEditar() ? '<label class="v2-campo">Acta de la mesa<select id="mf-acta"><option value="">Todavía no tiene acta</option></select>' +
        '<span class="v2-ayuda">El acta se arma en la pantalla de Conciliación de la página de siempre.</span></label>' : '') +
      '<label class="v2-campo">Notas<textarea id="mf-notas">' + esc(m.notas || '') + '</textarea></label>' +
      '<div id="mf-error" class="v2-error oculto" role="alert"></div>' +
      '<div class="v2-ventana-pie"><button type="submit" class="btn-primary">' + (nueva ? 'Anotar la mesa' : 'Guardar los cambios') + '</button></div>' +
      '</form>';
    var v = V2.ventana(nueva ? 'Anotar una mesa de conciliación' : 'Cambiar la mesa', html, { ancha: true });
    var c = v.cuerpo;
    cargarEntidades().then(function (lista) {
      var dl = c.querySelector('#mf-entidades');
      if (!dl) return;
      dl.innerHTML = lista
        .map(function (e) {
          return '<option value="' + esc(e.nombre) + '">' + (e.nit ? 'NIT ' + esc(e.nit) : '') + '</option>';
        })
        .join('');
      c.querySelector('#mf-entidad').addEventListener('change', function () {
        var nombre = this.value.trim().toUpperCase();
        var e = lista.filter(function (x) {
          return x.nombre === nombre;
        })[0];
        var nit = c.querySelector('#mf-nit');
        if (e && e.nit && !nit.value) nit.value = e.nit;
      });
    });
    var actaSel = c.querySelector('#mf-acta');
    if (actaSel) {
      api('/conciliaciones/mesa?limite=100')
        .then(function (actas) {
          (actas.mesas || actas || []).forEach(function (a) {
            var o = document.createElement('option');
            o.value = a.id;
            o.textContent = 'Acta ' + (a.numero_acta || a.id) + ' · ' + (a.razon_social || '') + ' · ' + (a.estado || '');
            if (m.mesa_id === a.id) o.selected = true;
            actaSel.appendChild(o);
          });
        })
        .catch(function () {
          /* sin actas a la vista: el campo queda en «Todavía no tiene acta» */
        });
    }
    c.querySelector('#mesa-form').addEventListener('submit', function (e) {
      e.preventDefault();
      var err = c.querySelector('#mf-error');
      err.classList.add('oculto');
      var datos = {
        fecha: c.querySelector('#mf-fecha').value,
        hora_inicio: c.querySelector('#mf-hora-inicio').value,
        hora_fin: c.querySelector('#mf-hora-fin').value,
        entidad: c.querySelector('#mf-entidad').value,
        nit: c.querySelector('#mf-nit').value,
        tipo: c.querySelector('#mf-tipo').value || null,
        responsable: c.querySelector('#mf-responsable').value,
        modalidad: c.querySelector('#mf-modalidad').value,
        valor: c.querySelector('#mf-valor').value === '' ? null : Number(c.querySelector('#mf-valor').value),
        enlace: c.querySelector('#mf-enlace').value,
        lugar: c.querySelector('#mf-lugar').value,
        notas: c.querySelector('#mf-notas').value,
      };
      if (actaSel) datos.mesa_id = actaSel.value ? Number(actaSel.value) : null;
      if (!nueva) datos.estado = c.querySelector('#mf-estado').value;
      if (!datos.fecha || !datos.entidad.trim()) {
        err.textContent = 'Faltan la fecha y la entidad.';
        err.classList.remove('oculto');
        return;
      }
      if (datos.enlace && !V2.enlaceSeguro(datos.enlace)) {
        err.textContent = 'El enlace de la reunión tiene que empezar con https:// (o http://).';
        err.classList.remove('oculto');
        return;
      }
      var boton = c.querySelector('button[type=submit]');
      boton.disabled = true;
      var pedido = nueva
        ? api('/agenda-conciliaciones', { method: 'POST', body: datos })
        : api('/agenda-conciliaciones/' + m.id, { method: 'PATCH', body: datos });
      pedido
        .then(function () {
          v.cerrar();
          V2.aviso(nueva ? 'Mesa anotada.' : 'Cambios guardados.', 'ok');
          V2.recargarPantalla();
        })
        .catch(function (ex) {
          err.textContent = ex.message;
          err.classList.remove('oculto');
          boton.disabled = false;
        });
    });
  }

  function cargarEntidades() {
    if (entidades) return Promise.resolve(entidades);
    return api('/agenda-conciliaciones/entidades')
      .then(function (l) {
        entidades = l || [];
        return entidades;
      })
      .catch(function () {
        return [];
      });
  }

  // ── Notas del mes ───────────────────────────────────────────────────
  function cargarNotas(caja, anio, mes) {
    api('/agenda-conciliaciones/notas/' + anio + '/' + mes)
      .then(function (n) {
        if (!V2.puedeEditar()) {
          caja.innerHTML = n.texto ? '<p class="v2-cita">' + esc(n.texto) + '</p>' : '<p class="v2-tenue">Sin notas este mes.</p>';
          return;
        }
        caja.innerHTML =
          '<textarea class="v2-control" id="cal-nota-texto" aria-label="Notas del mes">' + esc(n.texto) + '</textarea>' +
          '<div class="v2-ventana-pie"><span class="v2-tenue" id="cal-nota-quien">' +
          (n.actualizado_por ? 'Última: ' + esc(n.actualizado_por) : '') + '</span>' +
          '<button type="button" class="btn-secondary btn-sm" id="cal-nota-guardar">Guardar la nota</button></div>';
        caja.querySelector('#cal-nota-guardar').onclick = function () {
          api('/agenda-conciliaciones/notas/' + anio + '/' + mes, {
            method: 'PUT',
            body: { texto: caja.querySelector('#cal-nota-texto').value },
          })
            .then(function () {
              V2.aviso('Nota del mes guardada.', 'ok');
            })
            .catch(fallo);
        };
      })
      .catch(function (e) {
        V2.error(caja, e);
      });
  }

  // ── Cargar el cronograma de Excel ───────────────────────────────────
  function cargarExcel() {
    var v = V2.ventana(
      'Cargar el cronograma de Excel',
      '<p class="v2-sub">Escoja el cronograma (una hoja por mes, un renglón «ENTIDAD - tipo - responsable» por mesa). ' +
        'Primero se muestra lo que se cargaría; nada se guarda hasta que lo confirme. Cargar el mismo archivo dos veces no repite mesas.</p>' +
        '<label class="v2-campo">Archivo (.xlsx)<input id="cx-archivo" type="file" accept=".xlsx,.xlsm"/></label>' +
        '<div class="v2-ventana-pie"><button type="button" class="btn-primary" id="cx-ver">Ver qué se cargaría</button></div>' +
        '<div id="cx-previa"></div>',
      { ancha: true }
    );
    var c = v.cuerpo;
    c.querySelector('#cx-ver').onclick = function () {
      var archivo = c.querySelector('#cx-archivo').files[0];
      var caja = c.querySelector('#cx-previa');
      if (!archivo) {
        V2.aviso('Escoja primero el archivo.', 'error');
        return;
      }
      caja.innerHTML = V2.cargando('Leyendo el cronograma…');
      var fd = new FormData();
      fd.append('archivo', archivo);
      api('/agenda-conciliaciones/importar/vista-previa', { method: 'POST', body: fd })
        .then(function (p) {
          pintarPrevia(caja, p, archivo, v);
        })
        .catch(function (e) {
          V2.error(caja, e);
        });
    };
  }

  function pintarPrevia(caja, p, archivo, v) {
    var tipos = Object.keys(p.por_tipo)
      .map(function (t) {
        return '<tr><td>' + esc(t) + '</td><td class="v2-num">' + V2.num(p.por_tipo[t]) + '</td></tr>';
      })
      .join('');
    var meses = Object.keys(p.por_mes)
      .map(function (k) {
        var mm = +k.slice(5, 7);
        return '<tr><td>' + V2.MESES[mm - 1] + ' ' + k.slice(0, 4) + '</td><td class="v2-num">' + V2.num(p.por_mes[k]) + '</td></tr>';
      })
      .join('');
    var filas = p.mesas
      .slice(0, 400)
      .map(function (m) {
        return (
          '<tr><td>' + V2.fechaDia(m.fecha) + '</td><td>' + esc(m.entidad) + '</td><td>' + esc(m.tipo_nombre) + '</td><td>' +
          esc(m.responsable || '—') + '</td><td class="v2-mono">' + esc(m.origen_detalle) + '</td><td>' +
          (m.ya_en_calendario ? V2.etiqueta('Ya está', 'gris') : m.revisar ? V2.etiqueta('Para revisar', 'ambar') : V2.etiqueta('Nueva', 'verde')) +
          (m.revisar_motivo ? '<div class="v2-tenue">' + esc(m.revisar_motivo) + '</div>' : '') + '</td></tr>'
        );
      })
      .join('');
    caja.innerHTML =
      '<div class="stat-grid" style="margin:12px 0">' +
      V2.tarjeta({ etiqueta: 'Mesas leídas', valor: V2.num(p.total) }) +
      V2.tarjeta({ etiqueta: 'Nuevas', valor: V2.num(p.nuevas), tono: 'verde' }) +
      V2.tarjeta({ etiqueta: 'Ya estaban', valor: V2.num(p.ya_en_calendario), tono: 'gris' }) +
      V2.tarjeta({ etiqueta: 'Para revisar', valor: V2.num(p.para_revisar), tono: p.para_revisar ? 'ambar' : 'verde' }) +
      '</div>' +
      (p.avisos.length ? '<div class="v2-error">' + p.avisos.map(esc).join('<br>') + '</div>' : '') +
      '<p class="v2-tenue">Para comparar con el cronograma de 2026: según la nota de bitácora del 29-10 (sin comprobar contra el archivo), ' +
      'tenía 145 mesas de enero a octubre (68 de glosas, 17 de SOAT, 15 de cartera, 8 de devoluciones, 3 de covid, 1 de la circular 030 ' +
      'y 33 sin tipo). Si las cifras no dan, revise las mesas marcadas antes de cargar.</p>' +
      '<div class="v2-fila"><div class="tbl-wrap"><table class="v2-tabla"><thead><tr><th>Tipo</th><th class="v2-num">Mesas</th></tr></thead><tbody>' +
      tipos + '</tbody></table></div><div class="tbl-wrap"><table class="v2-tabla"><thead><tr><th>Mes</th><th class="v2-num">Mesas</th></tr></thead><tbody>' +
      meses + '</tbody></table></div></div>' +
      '<h3 class="v2-sec-titulo" style="margin-top:14px">Renglón por renglón</h3>' +
      '<div class="tbl-wrap" style="max-height:340px"><table class="v2-tabla"><thead><tr><th>Fecha</th><th>Entidad</th><th>Tipo</th><th>Responsable</th><th>Celda</th><th>Queda</th></tr></thead><tbody>' +
      filas + '</tbody></table></div>' +
      (p.mesas.length > 400 ? '<p class="v2-tenue">Se muestran 400 de ' + V2.num(p.mesas.length) + '.</p>' : '') +
      '<div class="v2-ventana-pie"><button type="button" class="btn-primary" id="cx-confirmar"' + (p.nuevas ? '' : ' disabled') + '>Cargar las ' +
      V2.num(p.nuevas) + ' mesas nuevas</button></div>';
    var confirmar = caja.querySelector('#cx-confirmar');
    confirmar.onclick = function () {
      confirmar.disabled = true;
      var fd = new FormData();
      fd.append('archivo', archivo);
      api('/agenda-conciliaciones/importar/confirmar', { method: 'POST', body: fd })
        .then(function (r) {
          v.cerrar();
          V2.aviso(
            'Listo: ' + r.cargadas + ' mesas cargadas (' + r.para_revisar + ' para revisar)' +
              (r.notas_cargadas ? ' y ' + r.notas_cargadas + ' notas de mes' : '') + '.',
            'ok',
            9000
          );
          V2.recargarPantalla();
        })
        .catch(function (e) {
          confirmar.disabled = false;
          V2.aviso(e.message, 'error');
        });
    };
  }

  V2.pantalla('calendario', { titulo: 'Calendario de conciliaciones', mostrar: mostrar });
})();
