/* ═══════════════════════════════════════════════════════════════════
   /v2 — INICIO (29-10-2026, etapa 1 del plan)

   La forma es la de la maqueta de Google Stitch que trajo Yesid el 29-10
   («sigue ese diseño»): docs/diseno_stitch_2026-10-29/inicio_motor_de_glosas_ia.
   Las cifras son del motor, cada una con su fuente al pasar el ratón
   (mandamiento 10). De la maqueta NO se copia lo que el motor no sabe
   (plan, sección 6): el régimen de la entidad, los porcentajes de éxito, el
   «informe del día en PDF», la base legal del pie ni los textos de ejemplo.

   · Las cuatro tarjetas y las barras: GET /bandeja-glosas/resumen, con la
     regla de la bandeja (lo abierto es lo de «Mi día»; el gestor ve lo suyo,
     coordinación todo). Los días son hábiles y se cuentan hoy, como en
     Vencimientos.
   · Lo que vence primero: GET /bandeja-glosas, la misma lista de la bandeja
     (de lo que menos tiempo le queda a lo que más).
   · Validaciones pendientes: la bandeja con veredicto NO_LISTO.
   · Las mesas de esta semana: GET /agenda-conciliaciones (etapa 2).
   · La entidad de la barra de arriba filtra todo lo de esta pantalla.
   ═══════════════════════════════════════════════════════════════════ */
(function () {
  'use strict';
  var esc = V2.esc;
  var api = V2.api;
  var POR_PAGINA = 6;
  var DIAS = ['domingo', 'lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado'];

  function fechaLarga(d) {
    return DIAS[d.getDay()] + ' ' + d.getDate() + ' de ' + V2.MESES[d.getMonth()] + ' de ' + d.getFullYear();
  }
  function diaDeLaSemana(iso) {
    var m = String(iso || '').match(/^(\d{4})-(\d{2})-(\d{2})/);
    if (!m) return '';
    var d = new Date(+m[1], +m[2] - 1, +m[3]);
    return DIAS[d.getDay()].charAt(0).toUpperCase() + DIAS[d.getDay()].slice(1);
  }
  function filtrosComunes() {
    var p = 'alcance=' + V2.alcancePropio();
    if (V2.entidad()) p += '&entidad=' + encodeURIComponent(V2.entidad());
    return p;
  }
  function deQuien() {
    return V2.alcancePropio() === 'mias' ? 'las suyas' : 'todo el hospital';
  }
  // Yesid, 29-10-2026: «quisiera que aca se salude al gestor». El nombre es
  // el de la sesión («YESID PEREZ» → «Yesid»); si es un correo, lo de antes
  // de la @.
  function saludo() {
    var h = new Date().getHours();
    var parte = h < 12 ? 'Buenos días' : h < 19 ? 'Buenas tardes' : 'Buenas noches';
    var n = String(V2.sesion.nombre || '').trim();
    if (n.indexOf('@') > 0) n = n.split('@')[0].replace(/[._-]+/g, ' ');
    var primero = n.split(/\s+/)[0] || '';
    if (primero) primero = primero.charAt(0).toUpperCase() + primero.slice(1).toLowerCase();
    return parte + (primero ? ', ' + primero : '');
  }
  function cuantas(n, una, varias) {
    return V2.num(n) + ' ' + (n === 1 ? una : varias);
  }

  // ── Las piezas de la tabla ──────────────────────────────────────────
  function plazo(dias, umbral) {
    if (dias === null || dias === undefined) {
      return '<span class="v2-plazo v2-plazo-gris" title="Sin fecha de recepción ni de radicación: no hay desde dónde contar">Sin fecha</span>';
    }
    // 10-11-2026 (PN-23, Yesid: las vencidas «nunca bajan de 0»): aquí toda
    // vencida decía «0 días», aunque se hubiera vencido hace meses. Ahora dice lo
    // mismo que la bandeja: negativo = vencida hace esos días hábiles; 0 = hoy
    // es el último día.
    if (dias < 0) {
      var hace = -dias === 1 ? '1 día' : -dias + ' días';
      return '<span class="v2-plazo v2-plazo-rojo" title="El plazo se cumplió hace ' + hace + ' hábiles">Vencida hace ' + hace + '</span>';
    }
    if (dias === 0) {
      return '<span class="v2-plazo v2-plazo-rojo" title="Hoy es el último día hábil del plazo">Vence hoy</span>';
    }
    var texto = dias === 1 ? '1 día' : dias + ' días';
    var tono = dias <= umbral ? 'ambar' : 'azul';
    return '<span class="v2-plazo v2-plazo-' + tono + '" title="' + texto + ' hábiles">' + texto + '</span>';
  }
  var ESCRITO = {
    LISTO: ['verde', 'ok', 'Listo', 'Listo para radicar: el motor calificó el escrito y no le ve bloqueo.', 'Listo para radicar'],
    NO_LISTO: ['rojo', 'no', 'No listo', 'El motor encontró un bloqueo: ábrala para ver el motivo.', 'No listo'],
    ESCRITO_CAMBIO: ['ambar', 'alerta', 'Cambió', 'El escrito se editó después de calificarlo: hay que volver a calificarlo.', 'El escrito cambió'],
    SIN_CALIFICAR: ['gris', 'pausa', 'Sin calificar', 'Todavía no hay escrito calificado por el motor.', 'Sin calificar'],
  };
  function estadoDelEscrito(v) {
    var e = ESCRITO[v] || ESCRITO.SIN_CALIFICAR;
    return (
      '<span class="v2-tag v2-tag-' + e[0] + ' v2-estado-escrito" title="' + esc(e[3]) + '">' + V2.icono(e[1]) + esc(e[2]) + '</span>'
    );
  }
  function referencia(g) {
    return g.radicado ? 'Rad. ' + g.radicado : g.consecutivo_dgh ? 'DGH ' + g.consecutivo_dgh : 'Glosa #' + g.id;
  }

  // ── La pantalla ─────────────────────────────────────────────────────
  function mostrar(cont) {
    var entidad = V2.entidad();
    cont.innerHTML =
      V2.cabeza(
        saludo(),
        'Esto es lo primero de hoy en ' + (V2.alcancePropio() === 'mias' ? 'lo que tiene a su cargo' : 'todo el hospital') +
          (entidad ? ', solo de <b>' + esc(entidad) + '</b>' : '') +
          '. Abajo, las cifras: pase el ratón por una para ver de dónde sale.',
        '<a class="btn-secondary" href="#/plazos">' + V2.icono('reloj') + 'Radicación y plazos</a>' +
          (V2.puedeEditar() ? '<a class="btn-primary" href="#/analizar">' + V2.icono('mas') + 'Nueva respuesta a glosa</a>' : ''),
        fechaLarga(new Date())
      ) +
      '<section class="v2-hoy" id="ini-hoy" aria-labelledby="ini-hoy-t"><h2 class="v2-hoy-titulo" id="ini-hoy-t">Lo primero de hoy</h2>' +
      '<div id="ini-hoy-lista">' + V2.cargando('Mirando lo urgente…') + '</div></section>' +
      '<div class="stat-grid stat-grid-4" id="ini-tarjetas">' + V2.cargando('Leyendo las cifras…') + '</div>' +
      '<div class="v2-inicio-medio">' +
      '<section class="v2-caja" aria-labelledby="ini-vence-t">' +
      '<div class="v2-caja-cabeza"><div class="v2-caja-titulo"><span data-icono="alerta" class="v2-ico-rojo"></span><div>' +
      '<h2 id="ini-vence-t">Lo que vence primero <span id="ini-vence-chip"></span></h2>' +
      '<p>Las glosas abiertas, de la que menos tiempo le queda a la que más. Días hábiles contados hoy.</p></div></div>' +
      '<div class="v2-caja-herr"><input class="v2-control" id="ini-filtro" type="search" placeholder="Filtrar por factura o radicado…" aria-label="Filtrar por factura o radicado"/>' +
      '<button type="button" class="btn-secondary btn-sm" id="ini-csv" title="Bajar esta lista (hasta 100 glosas) para abrirla en Excel">' +
      V2.icono('descargar') + 'CSV</button></div></div>' +
      '<div id="ini-vence">' + V2.cargando() + '</div></section>' +
      '<div class="v2-columna">' +
      '<section class="v2-caja" aria-labelledby="ini-mesas-t"><div class="v2-caja-cabeza"><div class="v2-caja-titulo">' +
      '<span data-icono="conciliaciones" class="v2-ico-azul"></span><div><h2 id="ini-mesas-t">Mesas de esta semana <span id="ini-mesas-chip"></span></h2>' +
      '<p>Las anotadas en el calendario de conciliaciones.</p></div></div></div>' +
      '<div class="v2-caja-cuerpo" id="ini-mesas">' + V2.cargando() + '</div></section>' +
      '<section class="v2-caja" aria-labelledby="ini-validar-t"><div class="v2-caja-cabeza"><div class="v2-caja-titulo">' +
      '<span data-icono="objeciones" class="v2-ico-rojo"></span><div><h2 id="ini-validar-t">Validaciones pendientes <span id="ini-validar-chip"></span></h2>' +
      '<p>Escritos que el motor calificó «No listo», con el primer motivo.</p></div></div></div>' +
      '<div class="v2-caja-cuerpo" id="ini-validar">' + V2.cargando() + '</div></section>' +
      '</div></div>' +
      '<section class="v2-caja" aria-labelledby="ini-barras-t" id="ini-barras-caja">' +
      '<div class="v2-caja-cabeza"><div class="v2-caja-titulo"><span data-icono="informes" class="v2-ico-azul"></span><div>' +
      '<h2 id="ini-barras-t">Valor glosado por entidad</h2>' +
      '<p>Todas las glosas que ' + (V2.alcancePropio() === 'mias' ? 'tiene a cargo' : 'tiene el motor') +
      ', abiertas y cerradas: lo recuperado, lo que aceptó el hospital, lo que sigue en disputa y lo cerrado sin el valor anotado.</p></div></div>' +
      '<div class="v2-leyenda-barras" aria-hidden="true"><span><i class="b-recuperado"></i>Recuperado</span><span><i class="b-aceptado"></i>Aceptado por el hospital</span>' +
      '<span><i class="b-disputa"></i>En disputa (abiertas)</span><span><i class="b-sin-anotar"></i>Cerrado sin valor anotado</span></div></div>' +
      '<div id="ini-barras">' + V2.cargando() + '</div></section>';

    var estado = { pagina: 1, q: '', umbral: 3 };
    cargarResumenYMesas(cont, estado);
    cargarLista(cont, estado);
    cargarNoListos(cont);

    var espera = null;
    cont.querySelector('#ini-filtro').addEventListener('input', function () {
      var v = this.value.trim();
      clearTimeout(espera);
      espera = setTimeout(function () {
        estado.q = v;
        estado.pagina = 1;
        cargarLista(cont, estado);
      }, 300);
    });
    cont.querySelector('#ini-csv').addEventListener('click', function () {
      bajarCsv(this, estado);
    });
  }

  // ── Tarjetas, mesas y barras ────────────────────────────────────────
  function cargarResumenYMesas(cont, estado) {
    var sem = V2.semana();
    var conEntidad = V2.entidad() ? '&entidad=' + encodeURIComponent(V2.entidad()) : '';
    Promise.all([
      api('/bandeja-glosas/resumen?' + filtrosComunes()).catch(function (e) {
        return { _error: e };
      }),
      api('/agenda-conciliaciones?desde=' + sem.desde + '&hasta=' + sem.hasta + conEntidad).catch(function (e) {
        return { _error: e };
      }),
    ]).then(function (r) {
      var res = r[0];
      var agenda = r[1];
      var mesas = agenda._error ? null : agenda.mesas || [];
      if (!res._error) estado.umbral = res.por_vencer.umbral_dias;
      pintarHoy(cont, res, agenda, mesas);
      pintarTarjetas(cont, res, agenda, mesas, sem);
      pintarMesas(cont, agenda, mesas);
      pintarBarras(cont, res);
      // Las insignias del menú son de todo lo suyo, sin la entidad elegida.
      if (V2.entidad()) V2.actualizarInsignias();
      else V2.insigniasDe(res._error ? null : res, mesas);
      V2.pintarIconos(cont);
    });
  }

  // «Lo primero de hoy» (Yesid, 29-10-2026: «que tenga cosas mas
  // importantes»): lo que no da espera, en orden. Primero lo que ya se vence,
  // después las mesas de hoy, los escritos que el motor detuvo, las
  // ratificadas que van a conciliación, lo que vence en pocos días y lo que
  // ya se puede radicar. Cada renglón lleva a la bandeja ya filtrada.
  function pintarHoy(cont, res, agenda, mesas) {
    var caja = cont.querySelector('#ini-hoy-lista');
    if (res._error) {
      V2.error(caja, res._error, function () {
        V2.recargarPantalla();
      });
      return;
    }
    var pv = res.por_vencer;
    var hoy = V2.hoyISO();
    var renglones = [];
    function poner(r) {
      renglones.push(r);
    }
    // 04-11-2026: las vencidas son las de menos de 0 días, las VENCIDAS de
    // Vencimientos. Antes el plazo vivo no bajaba de 0, y aquí iban juntas las
    // que vencen hoy y las ya vencidas.
    if (pv.vencidas) {
      poner({
        tono: 'rojo',
        texto: '<b>' + cuantas(pv.vencidas, 'glosa', 'glosas') + '</b> ' + (pv.vencidas === 1 ? 'ya se venció' : 'ya se vencieron'),
        plata: pv.valor_vencidas,
        enlace: '#/bandeja?vencidas=1',
        accion: pv.vencidas === 1 ? 'Responderla' : 'Responderlas',
        fuente: 'Glosas en juego con el plazo ya cumplido (menos de 0 días hábiles, contados hoy), las mismas «Vencidas» de Vencimientos (GET /bandeja-glosas/resumen)',
      });
    }
    (mesas || [])
      .filter(function (m) {
        return String(m.fecha || '').slice(0, 10) === hoy && m.estado !== 'CANCELADA' && m.estado !== 'REALIZADA';
      })
      .slice(0, 3)
      .forEach(function (m) {
        var enlace = V2.enlaceSeguro(m.enlace);
        poner({
          tono: 'azul',
          texto:
            'Mesa de conciliación con <b>' + esc(m.entidad || 'sin entidad') + '</b>' +
            (m.hora_inicio ? ' a las ' + esc(m.hora_inicio) : ' hoy') +
            (m.tipo_nombre ? ' <span class="v2-tenue">· ' + esc(m.tipo_nombre) + '</span>' : ''),
          enlace: enlace || V2.rutaCalendario,
          externo: !!enlace,
          accion: enlace ? 'Entrar a la reunión' : 'Ver la mesa',
          fuente: 'El calendario de conciliaciones (GET /agenda-conciliaciones)',
        });
      });
    if (res.no_listas.glosas) {
      poner({
        tono: 'ambar',
        texto:
          'El motor detuvo <b>' + cuantas(res.no_listas.glosas, 'escrito', 'escritos') + '</b>: ' +
          (res.no_listas.glosas === 1 ? 'tiene un motivo que corregir' : 'cada uno tiene su motivo que corregir') + ' antes de radicar',
        plata: res.no_listas.valor,
        enlace: '#/bandeja?veredicto=NO_LISTO',
        accion: res.no_listas.glosas === 1 ? 'Corregirlo' : 'Corregirlos',
        fuente: 'Glosas abiertas que el motor calificó «No listo» al escribir',
      });
    }
    if (res.ratificadas && res.ratificadas.glosas) {
      poner({
        tono: 'morado',
        texto:
          '<b>' + cuantas(res.ratificadas.glosas, 'glosa ratificada', 'glosas ratificadas') + '</b> ' +
          (res.ratificadas.glosas === 1 ? 'espera' : 'esperan') + ' la mesa de conciliación',
        plata: res.ratificadas.valor,
        enlace: '#/bandeja?pestana=ratificadas',
        accion: res.ratificadas.glosas === 1 ? 'Verla' : 'Verlas',
        fuente: 'Glosas en estado RATIFICADA: la entidad sostuvo la glosa y sigue la conciliación',
      });
    }
    // Ya sin las vencidas, que van en su renglón (04-11-2026).
    var pronto = pv.glosas;
    if (pronto > 0) {
      poner({
        tono: 'ambar',
        texto:
          '<b>' + cuantas(pronto, 'glosa', 'glosas') + '</b> ' + (pv.vencidas ? 'más ' : '') + (pronto === 1 ? 'vence' : 'vencen') +
          ' en ' + pv.umbral_dias + ' días hábiles o menos',
        plata: pv.valor,
        enlace: '#/bandeja?vence=1',
        accion: pronto === 1 ? 'Adelantarla' : 'Adelantarlas',
        fuente: 'Glosas en juego a ' + pv.umbral_dias + ' días hábiles o menos del vencimiento, hoy incluido, contados hoy (las «Críticas» de Vencimientos)',
      });
    }
    if (res.listas.glosas) {
      poner({
        tono: 'verde',
        texto: '<b>' + cuantas(res.listas.glosas, 'escrito está listo', 'escritos están listos') + '</b> para radicar',
        plata: res.listas.valor,
        enlace: '#/bandeja?veredicto=LISTO',
        accion: 'Radicar',
        fuente: 'Glosas abiertas que el motor calificó LISTO al escribir',
      });
    }
    if (!renglones.length) {
      caja.innerHTML =
        '<p class="v2-hoy-nada">' + V2.icono('ok') +
        'Nada urgente hoy: ninguna glosa vence en ' + pv.umbral_dias + ' días hábiles, no hay mesas hoy ni escritos detenidos.</p>';
      return;
    }
    caja.innerHTML =
      '<ol class="v2-hoy-lista">' +
      renglones
        .map(function (r) {
          return (
            '<li class="v2-hoy-renglon v2-hoy-' + r.tono + '" title="' + esc(r.fuente) + '">' +
            '<span class="v2-hoy-texto">' + r.texto + '</span>' +
            (r.plata ? '<span class="v2-plata v2-hoy-plata">' + V2.cop(r.plata) + '</span>' : '<span class="v2-hoy-plata"></span>') +
            '<a class="v2-hoy-ir" href="' + esc(r.enlace) + '"' + (r.externo ? ' target="_blank" rel="noopener noreferrer"' : '') + '>' +
            esc(r.accion) + V2.icono(r.externo ? 'video' : 'flecha') + '</a></li>'
          );
        })
        .join('') +
      '</ol>';
  }

  function pintarTarjetas(cont, res, agenda, mesas, sem) {
    var html = '';
    var fuente = 'GET /bandeja-glosas/resumen · ' + deQuien() + ', con la regla de «Mi día» para lo abierto';
    if (res._error) {
      html += V2.tarjeta({ etiqueta: 'Glosas', valor: '—', nota: esc(res._error.message), tono: 'gris', icono: 'bandeja' });
    } else {
      var entidadTexto = V2.entidad()
        ? 'Solo ' + esc(V2.entidad())
        : 'En ' + V2.num(res.entidades_con_abiertas) + (res.entidades_con_abiertas === 1 ? ' entidad' : ' entidades');
      html += V2.tarjeta({
        etiqueta: 'Glosas abiertas',
        valor: V2.num(res.abiertas.glosas),
        unidad: res.abiertas.glosas === 1 ? 'glosa' : 'glosas',
        plata: res.abiertas.valor,
        icono: 'bandeja',
        pie: entidadTexto,
        enlace: '#/bandeja',
        textoEnlace: 'Ver bandeja',
        fuente: fuente + '. La plata es lo glosado (valor objetado).',
      });
      var pv = res.por_vencer;
      html += V2.tarjeta({
        etiqueta: 'Vencen en ≤ ' + pv.umbral_dias + ' días hábiles',
        valor: V2.num(pv.glosas),
        unidad: pv.glosas === 1 ? 'glosa' : 'glosas',
        plata: pv.valor,
        icono: 'alerta',
        // 04-11-2026: la cifra ya no lleva las vencidas; van en el pie.
        tono: pv.glosas || pv.vencidas ? 'rojo' : 'gris',
        latido: pv.glosas > 0 || pv.vencidas > 0,
        pie: pv.vencidas ? 'Además, ' + V2.num(pv.vencidas) + (pv.vencidas === 1 ? ' ya vencida' : ' ya vencidas') : 'Ninguna vencida',
        enlace: '#/plazos',
        textoEnlace: 'Priorizar hoy',
        fuente:
          fuente + '. Días hábiles que quedan, contados hoy desde la recepción de la glosa (o la radicación de la factura), como en Vencimientos.',
      });
      html += V2.tarjeta({
        etiqueta: 'Listas para radicar',
        valor: V2.num(res.listas.glosas),
        unidad: res.listas.glosas === 1 ? 'escrito' : 'escritos',
        plata: res.listas.valor,
        icono: 'ok',
        tono: 'verde',
        pie: res.no_listas.glosas ? V2.num(res.no_listas.glosas) + ' más quedaron «No listo»' : 'El motor no les ve bloqueo',
        enlace: '#/bandeja?veredicto=LISTO',
        textoEnlace: 'Revisar',
        fuente:
          fuente + '. Lo que el motor calificó LISTO al escribir; si el escrito se editó después, la bandeja lo muestra como «El escrito cambió».',
      });
    }
    if (!mesas) {
      html += V2.tarjeta({
        etiqueta: 'En conciliación esta semana',
        valor: '—',
        nota: esc(agenda._error.message),
        tono: 'gris',
        icono: 'conciliaciones',
      });
    } else {
      var vivas = mesas.filter(function (m) {
        return m.estado !== 'CANCELADA';
      });
      var conValor = vivas.filter(function (m) {
        return m.valor !== null && m.valor !== undefined;
      });
      var suma = conValor.reduce(function (a, m) {
        return a + (Number(m.valor) || 0);
      }, 0);
      html += V2.tarjeta({
        etiqueta: 'En conciliación esta semana',
        valor: V2.num(vivas.length),
        unidad: vivas.length === 1 ? 'mesa' : 'mesas',
        plata: conValor.length ? suma : null,
        nota: conValor.length ? '' : vivas.length ? 'Sin valor anotado en las mesas.' : '',
        icono: 'conciliaciones',
        tono: 'azul',
        pie: 'Del ' + V2.fechaDia(sem.desde).slice(0, 5) + ' al ' + V2.fechaDia(sem.hasta).slice(0, 5),
        enlace: V2.rutaCalendario,
        textoEnlace: 'Cronograma',
        fuente:
          'GET /agenda-conciliaciones · las mesas de lunes a domingo, sin las canceladas. La plata es la suma de las que tienen valor anotado.',
      });
    }
    cont.querySelector('#ini-tarjetas').innerHTML = html;
    var chip = cont.querySelector('#ini-vence-chip');
    if (!res._error && chip) {
      // 04-11-2026: las vencidas, aparte y primero; ya no van dentro de «en N
      // días o menos».
      var pvc = res.por_vencer;
      var enPlazo = V2.num(pvc.glosas) + ' en ' + pvc.umbral_dias + ' días o menos';
      chip.className = 'v2-chip ' + (pvc.glosas || pvc.vencidas ? 'v2-chip-rojo' : 'v2-chip-azul');
      chip.textContent = pvc.vencidas
        ? V2.num(pvc.vencidas) + (pvc.vencidas === 1 ? ' vencida' : ' vencidas') + (pvc.glosas ? ' · ' + enPlazo : '')
        : pvc.glosas
          ? enPlazo
          : 'Nada en ' + pvc.umbral_dias + ' días';
    }
  }

  function pintarMesas(cont, agenda, mesas) {
    var caja = cont.querySelector('#ini-mesas');
    if (!mesas) {
      V2.error(caja, agenda._error, function () {
        V2.recargarPantalla();
      });
      return;
    }
    var vivas = mesas.filter(function (m) {
      return m.estado !== 'CANCELADA';
    });
    var programadas = vivas.filter(function (m) {
      return m.estado === 'PROGRAMADA';
    }).length;
    var chip = cont.querySelector('#ini-mesas-chip');
    chip.className = 'v2-chip v2-chip-azul';
    chip.textContent = programadas + (programadas === 1 ? ' programada' : ' programadas');
    if (!vivas.length) {
      caja.innerHTML = V2.vacio('No hay mesas anotadas esta semana', '<a href="' + V2.rutaCalendario + '">Abrir el calendario</a> para anotar una.');
      return;
    }
    caja.innerHTML =
      vivas
        .slice(0, 4)
        .map(function (m) {
          var enlace = V2.enlaceSeguro(m.enlace);
          var donde = enlace
            ? '<a class="v2-enlace-chico" href="' + esc(enlace) + '" target="_blank" rel="noopener noreferrer">' +
              '<span data-icono="video"></span>Entrar a la reunión</a>'
            : m.lugar
            ? '<span class="v2-tarjetita-meta" title="' + esc(m.lugar) + '"><span data-icono="lugar"></span>' + esc(m.lugar) + '</span>'
            : '<span class="v2-tenue">' + esc(m.modalidad ? m.modalidad.toLowerCase() : 'Sin enlace ni lugar') + '</span>';
          return (
            '<div class="v2-tarjetita">' +
            '<div class="v2-tarjetita-fila"><b title="' + esc(m.entidad) + '">' + esc(m.entidad) + '</b>' +
            (m.valor !== null && m.valor !== undefined ? '<span class="v2-plata v2-ico-azul">' + V2.cop(m.valor) + '</span>' : V2.etiqueta(m.tipo_nombre, 'azul')) +
            '</div>' +
            '<div class="v2-tarjetita-meta"><span data-icono="calendario"></span>' + esc(diaDeLaSemana(m.fecha)) + ' ' +
            esc(V2.fechaDia(m.fecha)) + (m.hora_inicio ? ' · ' + esc(m.hora_inicio) : '') +
            (m.estado === 'REALIZADA' ? ' · ' + V2.etiqueta('Realizada', 'verde') : '') + '</div>' +
            '<div class="v2-tarjetita-fila"><span class="v2-tenue" title="Responsable">' + esc(m.responsable || 'Sin responsable') + '</span>' + donde + '</div>' +
            '</div>'
          );
        })
        .join('') +
      (vivas.length > 4
        ? '<p style="margin:10px 0 0"><a href="' + V2.rutaCalendario + '">Ver las ' + vivas.length + ' de la semana →</a></p>'
        : '');
  }

  function pintarBarras(cont, res) {
    var caja = cont.querySelector('#ini-barras');
    if (res._error) {
      V2.error(caja, res._error, function () {
        V2.recargarPantalla();
      });
      return;
    }
    var ents = res.por_entidad || [];
    if (!ents.length) {
      caja.innerHTML = V2.vacio('Todavía no hay glosas', 'Las barras salen cuando el motor tenga glosas de alguna entidad.');
      return;
    }
    function trozo(clase, valor, total, nombre) {
      if (!valor || !total) return '';
      var ancho = Math.max(0.5, (100 * valor) / total);
      return '<span class="' + clase + '" style="width:' + ancho.toFixed(2) + '%" title="' + esc(nombre + ': ' + V2.cop(valor)) + '"></span>';
    }
    var ahora = new Date();
    caja.innerHTML =
      '<div class="v2-barras">' +
      ents
        .map(function (e) {
          return (
            '<div><div class="v2-barra-cabeza"><div><span class="v2-barra-nombre">' + esc(e.entidad) + '</span> ' +
            '<span class="v2-tenue v2-mono">(' + V2.num(e.glosas) + (e.glosas === 1 ? ' glosa' : ' glosas') + ', ' +
            V2.num(e.abiertas) + (e.abiertas === 1 ? ' abierta' : ' abiertas') + ')</span></div>' +
            '<div class="v2-barra-cifras"><span class="v2-plata">' + V2.cop(e.glosado) + '</span>' +
            '<span class="v2-mono" style="color:var(--st-verde);font-weight:600">' + V2.cop(e.recuperado) + ' recuperado</span></div></div>' +
            '<div class="v2-barra" role="img" aria-label="' +
            esc(
              e.entidad + ': glosado ' + V2.cop(e.glosado) + ', recuperado ' + V2.cop(e.recuperado) + ', aceptado ' +
                V2.cop(e.aceptado) + ', en disputa ' + V2.cop(e.en_disputa) + ', sin anotar ' + V2.cop(e.sin_anotar)
            ) + '">' +
            trozo('b-recuperado', e.recuperado, e.glosado, 'Recuperado') +
            trozo('b-aceptado', e.aceptado, e.glosado, 'Aceptado por el hospital') +
            trozo('b-disputa', e.en_disputa, e.glosado, 'En disputa') +
            trozo('b-sin-anotar', e.sin_anotar, e.glosado, 'Cerrado sin valor anotado') +
            '</div></div>'
          );
        })
        .join('') +
      '</div>' +
      '<div class="v2-pie-datos"><span>Corte: ' + esc(V2.fechaHora(ahora.toISOString())) + ' · calculado por el motor con lo guardado' +
      (res.total_entidades > ents.length ? ' · se ven las ' + ents.length + ' con más glosado de ' + res.total_entidades : '') +
      '</span><span>Fuente: GET /bandeja-glosas/resumen</span></div>';
  }

  // ── Lo que vence primero ────────────────────────────────────────────
  function rutaDeLaLista(estado, porPagina, pagina) {
    return (
      '/bandeja-glosas?' + filtrosComunes() + '&vista=abiertas&por_pagina=' + porPagina + '&pagina=' + pagina +
      (estado.q ? '&q=' + encodeURIComponent(estado.q) : '')
    );
  }
  function cargarLista(cont, estado) {
    var caja = cont.querySelector('#ini-vence');
    caja.innerHTML = V2.cargando();
    api(rutaDeLaLista(estado, POR_PAGINA, estado.pagina))
      .then(function (d) {
        if (!d.items.length) {
          caja.innerHTML = estado.q
            ? V2.vacio('Nada con «' + estado.q + '»', 'Pruebe con otra factura o radicado.')
            : V2.vacio('¡Todo al día!', 'No hay glosas abiertas ' + (V2.alcancePropio() === 'mias' ? 'a su cargo' : '') + '.');
          return;
        }
        var paginas = Math.max(1, Math.ceil(d.total / d.por_pagina));
        var desde = (d.pagina - 1) * d.por_pagina + 1;
        caja.innerHTML =
          '<div style="overflow-x:auto"><table class="v2-tabla v2-tabla-densa"><thead><tr>' +
          '<th>Factura y radicado</th><th>Entidad</th><th>Causal (Res. 2284)</th><th class="v2-num">Valor objetado</th>' +
          '<th style="text-align:center" title="Días hábiles que quedan">Término</th><th>Escrito</th></tr></thead><tbody>' +
          d.items
            .map(function (g) {
              var causal = g.nombre_codigo || g.servicio || '';
              return (
                // La fila entera abre la ficha en la bandeja; la factura es el enlace (teclado).
                '<tr class="v2-fila-clic" data-glosa="' + g.id + '"><td><a class="v2-factura" href="#/bandeja?glosa=' + g.id +
                '" title="Abrir la ficha en la bandeja">' + esc(g.factura || '—') + '</a><div class="v2-tenue v2-mono" style="white-space:nowrap">' +
                esc(referencia(g)) + '</div></td>' +
                '<td><div class="v2-recorte" style="font-weight:500" title="' + esc((g.entidad || '') + (g.nit ? ' · NIT ' + g.nit : '')) + '">' + esc(g.entidad || '—') + '</div></td>' +
                '<td><div style="display:flex;align-items:center;gap:6px">' + (g.codigo ? '<span class="v2-codigo">' + esc(g.codigo) + '</span>' : '') +
                '<span class="v2-tenue v2-recorte" title="' + esc(causal) + '">' + esc(causal || (g.codigo ? '' : 'Sin código')) + '</span></div></td>' +
                '<td class="v2-num"><span class="v2-plata">' + V2.cop(g.valor_objetado) + '</span></td>' +
                '<td style="text-align:center">' + plazo(g.dias, estado.umbral) + '</td>' +
                '<td>' + estadoDelEscrito(g.veredicto) + '</td></tr>'
              );
            })
            .join('') +
          '</tbody></table></div>' +
          '<div class="v2-paginas"><span>Mostrando ' + desde + '–' + (desde + d.items.length - 1) + ' de ' + V2.num(d.total) +
          (d.total === 1 ? ' glosa abierta' : ' glosas abiertas') + '</span>' +
          '<span class="v2-paginas-botones"><span class="v2-mono" style="margin-right:6px">Pág ' + d.pagina + ' de ' + paginas + '</span>' +
          '<button type="button" data-pag="-1" aria-label="Página anterior"' + (d.pagina <= 1 ? ' disabled' : '') + '>' + V2.icono('izquierda') + '</button>' +
          '<button type="button" data-pag="1" aria-label="Página siguiente"' + (d.pagina >= paginas ? ' disabled' : '') + '>' + V2.icono('derecha') + '</button></span></div>';
        caja.querySelectorAll('tr[data-glosa]').forEach(function (tr) {
          tr.addEventListener('click', function (e) {
            if (!e.target.closest('a')) V2.ir('#/bandeja?glosa=' + tr.getAttribute('data-glosa'));
          });
        });
        caja.querySelectorAll('[data-pag]').forEach(function (b) {
          b.onclick = function () {
            estado.pagina += Number(b.getAttribute('data-pag'));
            cargarLista(cont, estado);
          };
        });
      })
      .catch(function (e) {
        V2.error(caja, e, function () {
          cargarLista(cont, estado);
        });
      });
  }

  // El CSV para Excel: sin el nombre del paciente, con punto y coma y la
  // marca de UTF-8 para que las tildes salgan bien.
  function bajarCsv(boton, estado) {
    boton.disabled = true;
    api(rutaDeLaLista(estado, 100, 1))
      .then(function (d) {
        function celda(v) {
          var t = String(v === null || v === undefined ? '' : v);
          // Un texto que empieza con = + - @ Excel lo toma como fórmula: se le
          // antepone un apóstrofo (los números se dejan como números).
          if (typeof v !== 'number' && /^[=+\-@\t\r]/.test(t)) t = "'" + t;
          return /[";\n\r]/.test(t) ? '"' + t.replace(/"/g, '""') + '"' : t;
        }
        var filas = [['Factura', 'Radicado', 'Entidad', 'NIT', 'Código', 'Causal', 'Valor objetado', 'Días hábiles que quedan', 'Estado del escrito']];
        d.items.forEach(function (g) {
          filas.push([
            g.factura,
            g.radicado || g.consecutivo_dgh || '',
            g.entidad,
            g.nit || '',
            g.codigo || '',
            g.nombre_codigo || g.servicio || '',
            Math.round(g.valor_objetado || 0),
            g.dias === null || g.dias === undefined ? '' : g.dias,
            (ESCRITO[g.veredicto] || ESCRITO.SIN_CALIFICAR)[4],
          ]);
        });
        var texto = '﻿' + filas.map(function (f) {
          return f.map(celda).join(';');
        }).join('\r\n');
        V2.bajar(new Blob([texto], { type: 'text/csv;charset=utf-8' }), 'lo_que_vence_primero_' + V2.hoyISO() + '.csv');
        if (d.total > d.items.length) V2.aviso('Se bajaron las primeras ' + d.items.length + ' de ' + d.total + '. Para todas, use Informes.', 'info');
      })
      .catch(function (e) {
        V2.aviso(e.message, 'error');
      })
      .then(function () {
        boton.disabled = false;
      });
  }

  // ── Validaciones pendientes ─────────────────────────────────────────
  function cargarNoListos(cont) {
    var caja = cont.querySelector('#ini-validar');
    api('/bandeja-glosas?' + filtrosComunes() + '&vista=abiertas&veredicto=NO_LISTO&por_pagina=5')
      .then(function (d) {
        var chip = cont.querySelector('#ini-validar-chip');
        chip.className = 'v2-chip ' + (d.total ? 'v2-chip-rojo' : 'v2-chip-azul');
        chip.textContent = d.total + (d.total === 1 ? ' no listo' : ' no listos');
        if (!d.items.length) {
          caja.innerHTML = V2.vacio('Ningún escrito detenido', 'Lo que el motor deje «No listo» aparece aquí con su motivo.');
          return;
        }
        caja.innerHTML =
          d.items
            .slice(0, 3)
            .map(function (g) {
              return (
                '<div class="v2-tarjetita"><div class="v2-tarjetita-fila"><span><span class="v2-factura">' + esc(g.factura || '—') +
                '</span> <span class="v2-tenue">(' + esc(g.entidad || '—') + ')</span></span>' +
                (g.codigo ? '<span class="v2-codigo">Glosa ' + esc(g.codigo) + '</span>' : '') + '</div>' +
                '<p class="v2-tarjetita-texto">' + esc(g.veredicto_motivo || 'El motor no guardó el motivo: ábrala para verlo.') + '</p>' +
                '<div style="display:flex;justify-content:flex-end"><a class="v2-btn-fila" href="#/bandeja?glosa=' + g.id + '">Revisar en la bandeja' +
                V2.icono('flecha') + '</a></div></div>'
              );
            })
            .join('') +
          (d.total > 3 ? '<p style="margin:10px 0 0"><a href="#/bandeja?veredicto=NO_LISTO">Ver los ' + d.total + ' →</a></p>' : '');
        V2.pintarIconos(caja);
      })
      .catch(function (e) {
        V2.error(caja, e, function () {
          cargarNoListos(cont);
        });
      });
  }

  V2.pantalla('inicio', { titulo: 'Inicio', mostrar: mostrar });
})();
