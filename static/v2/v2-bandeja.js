/* ═══════════════════════════════════════════════════════════════════
   /v2 — BANDEJA DE GLOSAS (29-10-2026, etapa 3 del plan)

   Yesid, 29-10-2026: «no es solo rediseño visual […] esto es un esquema
   totalmente diferente mas completo ya que trae hasta el nombre del usuario
   el tipo de procedimiento y hasta el pdf de soporte para volver a subirlo a
   la entidad». Y, al ver la primera versión:
   · «no queremos quitar botones o cosas que son importantes y que hoy por hoy
     se usan» (PN-04): la ficha trae todas las acciones de «Mis glosas» de la
     página de siempre: Responder / Ver en Analizar, el PDF radicable, marcar
     respondida, marcar radicada (con el número), enviar a revisión, aprobar o
     devolver, reasignar, la nota crédito y eliminar (a la papelera);
   · «solo saca el pdf que se necesita» (PN-05): arriba van los soportes que
     cita el escrito (en su página) y los que pide la causal; los demás de la
     factura quedan plegados, sin repetidos;
   · la maqueta es un apoyo, no un molde (PN-06): docs/diseno_stitch_2026-10-29/
     bandeja_de_glosas_motor_de_glosas_ia.

   Nada aquí llama a la IA: se muestra lo que el motor ya escribió. Para
   volver a escribir, «Responder en Analizar» abre la glosa en «Analizar
   glosa» (#/analizar?responder=<id>), aquí mismo, con todas sus opciones.
   Rutas: /bandeja-glosas (app/api/routers/bandeja_glosas.py), las de la
   glosa (/glosas/{id}/…, /workflow/{id}/transicionar) y, para los PDF radicados,
   /soportes-auto/archivo (con sus candados desde el 03-09).
   ═══════════════════════════════════════════════════════════════════ */
(function () {
  'use strict';
  var esc = V2.esc;
  var api = V2.api;
  var icono = V2.icono;
  // PN-80: el estado de los borradores del piloto automático
  // (`auto_pilot_worker.ESTADO_CUARENTENA`).
  var BORRADOR_DEL_PILOTO = 'PENDIENTE_APROBACION_HUMANA';

  var VEREDICTO = {
    LISTO: { texto: 'Listo para radicar', corto: 'Listo', tono: 'verde', ico: 'ok' },
    NO_LISTO: { texto: 'No listo', corto: 'No listo', tono: 'rojo', ico: 'no' },
    SIN_CALIFICAR: { texto: 'Sin calificar', corto: 'Sin calificar', tono: 'gris', ico: 'pausa' },
    ESCRITO_CAMBIO: { texto: 'El escrito cambió', corto: 'Cambió', tono: 'ambar', ico: 'alerta' },
  };
  // Las familias de causales del manual único de glosas (Res. 2284 de 2023).
  var CAUSALES = [
    ['FA', 'Facturación'],
    ['TA', 'Tarifas'],
    ['SO', 'Soportes'],
    ['AU', 'Autorización'],
    ['CO', 'Cobertura'],
    ['CL', 'Calidad / pertinencia'],
    ['SA', 'Seguimiento de acuerdos'],
  ];
  // Las pestañas de arriba: cada una es un juego de filtros. Las cifras salen
  // de /bandeja-glosas/resumen (las cuatro primeras son de lo abierto).
  var PESTANAS = [
    { k: 'abiertas', t: 'Abiertas', f: { vista: 'abiertas', veredicto: '', vence: false }, cifra: function (r) { return r.abiertas.glosas; } },
    // 30-10-2026: la regla de Vencimientos, una sola (la cifra de Inicio y la
    // de Vencimientos son esta misma). Cuenta también la respondida sin
    // radicar: por eso no va con el filtro de «Abiertas».
    // 04-11-2026: las vencidas van en su pestaña, no dentro de «Vencen en ≤ N
    // días» (son las VENCIDAS de Vencimientos; las otras, sus CRÍTICAS).
    { k: 'vencidas', t: 'Vencidas', f: { vista: 'todas', veredicto: '', vence: false, vencidas: true }, cifra: function (r) { return r.por_vencer.vencidas; }, tono: 'rojo' },
    { k: 'vencen', t: 'Vencen pronto', f: { vista: 'todas', veredicto: '', vence: true }, cifra: function (r) { return r.por_vencer.glosas; }, tono: 'rojo' },
    { k: 'listas', t: 'Listas para radicar', f: { vista: 'abiertas', veredicto: 'LISTO', vence: false }, cifra: function (r) { return r.listas.glosas; }, tono: 'verde' },
    { k: 'nolistas', t: 'No listas', f: { vista: 'abiertas', veredicto: 'NO_LISTO', vence: false }, cifra: function (r) { return r.no_listas.glosas; }, tono: 'rojo' },
    { k: 'sin', t: 'Sin calificar', f: { vista: 'abiertas', veredicto: 'SIN', vence: false }, cifra: function (r) { return r.sin_calificar ? r.sin_calificar.glosas : null; } },
    // PN-80 (Yesid, 23-11-2026: el motor como agente; empieza por la auditoría de
    // glosas). Los borradores del piloto automático esperan el clic de una
    // persona: «Liberar» o «Devolver a revisión». Sale a la vista cuando hay.
    { k: 'aprobar', t: 'Para aprobar', f: { vista: 'todas', veredicto: '', vence: false, para_aprobar: true }, cifra: function (r) { return r.para_aprobar ? r.para_aprobar.glosas : null; }, tono: 'verde' },
    // La entidad sostuvo la glosa: sigue la mesa de conciliación (Inicio las
    // pone en «Lo primero de hoy»).
    { k: 'ratificadas', t: 'Ratificadas', f: { vista: 'todas', veredicto: '', vence: false, estado: 'RATIFICADA' }, cifra: function (r) { return r.ratificadas ? r.ratificadas.glosas : null; }, tono: 'morado' },
    { k: 'cerradas', t: 'Cerradas', f: { vista: 'cerradas', veredicto: '', vence: false } },
    { k: 'todas', t: 'Todas', f: { vista: 'todas', veredicto: '', vence: false } },
  ];

  // Coordinación abre con todas; el gestor, con las suyas (P-149).
  // `facturas`: la lista pegada (E1 del lote, 16-12-2026), como HUS0000585496 separadas por coma.
  var filtros = { alcance: null, pestana: 'abiertas', vista: 'abiertas', veredicto: '', vence: false, vencidas: false, para_aprobar: false, estado: '', causal: '', entidad: '', q: '', facturas: '', pagina: 1 };

  // ── La lista de facturas pegada (E1 del lote, 16-12-2026) ─────────────
  // Yesid, 16-12-2026: que el motor «lea el excel, identifique el problema de
  // cada glosa, encuentre la solución y radique por lote». El primer paso: pegar
  // la columna de facturas del Excel y ver solo esas. La misma lectura que el
  // motor (`bandeja_glosas.facturas_de_la_lista`): una factura entera por pedazo
  // (HUS0000585496, HUS585496 o 585496), sin repetir y hasta 300.
  var MAX_FACTURAS_PEGADAS = 300;
  function facturasDeLaLista(texto) {
    var vistas = [];
    String(texto || '')
      .split(/[\s,;|]+/)
      .forEach(function (pedazo) {
        var m = /^(?:HUS[-_]?)?(\d{4,12})$/i.exec(pedazo.trim());
        if (!m || vistas.length >= MAX_FACTURAS_PEGADAS) return;
        var n = String(parseInt(m[1], 10));
        var canonica = 'HUS' + (n.length >= 10 ? n : ('0000000000' + n).slice(-10));
        if (vistas.indexOf(canonica) < 0) vistas.push(canonica);
      });
    return vistas;
  }
  var elegida = null;
  // Al volver a la bandeja, la fila de la glosa abierta se deja a la vista (F-07).
  var restaurarFila = false;
  // F3 (revisión del 20-11): la última lista pintada, para pasar de una glosa a
  // la otra y de página, y qué fila abrir cuando llegue la página nueva.
  var ultimaLista = null;
  var alPintar = null;
  var urlVisor = null;

  function pestanaDe(k) {
    for (var i = 0; i < PESTANAS.length; i++) if (PESTANAS[i].k === k) return PESTANAS[i];
    return PESTANAS[0];
  }
  function aplicarPestana(k) {
    var p = pestanaDe(k);
    filtros.pestana = p.k;
    filtros.vista = p.f.vista;
    filtros.veredicto = p.f.veredicto;
    filtros.vence = p.f.vence;
    filtros.vencidas = !!p.f.vencidas;
    filtros.para_aprobar = !!p.f.para_aprobar;
    filtros.estado = p.f.estado || '';
    filtros.pagina = 1;
  }
  function plazo(d) {
    if (d === null || d === undefined) return '<span class="v2-plazo v2-plazo-gris" title="Sin fecha desde la cual contar">Sin fecha</span>';
    // 04-11-2026: el plazo vivo ya baja de 0. Negativo = vencida hace esos
    // días hábiles; 0 = hoy es el último día.
    if (d < 0) {
      var hace = -d === 1 ? '1 día' : -d + ' días';
      return '<span class="v2-plazo v2-plazo-rojo" title="El plazo se cumplió hace ' + hace + ' hábiles">Vencida hace ' + hace + '</span>';
    }
    if (d === 0) return '<span class="v2-plazo v2-plazo-rojo" title="Hoy es el último día hábil del plazo">Vence hoy</span>';
    var t = d === 1 ? '1 día' : d + ' días';
    return '<span class="v2-plazo v2-plazo-' + (d <= 3 ? 'ambar' : 'azul') + '" title="' + t + ' hábiles">' + t + '</span>';
  }
  // 02-12-2026: «vence» es la fecha de la misma cuenta que los días (el motor la manda
  // en fecha_vencimiento). Antes salía el VENCE del libro de Cartera: «vence 30/11/2026»
  // junto a «2 días» (HUS0000577180). Si el libro dice otra fecha, se muestra aparte,
  // como en Vencimientos (PN-23).
  function venceDeLaFicha(c) {
    if (!c.fecha_vencimiento) return '';
    var html = '<span class="v2-tenue">vence ' + V2.fechaDia(c.fecha_vencimiento) + '</span>';
    var cartera = String(c.vence_cartera || '').slice(0, 10);
    if (cartera && cartera !== String(c.fecha_vencimiento).slice(0, 10)) {
      html += '<span class="v2-tenue" title="El VENCE que traía el libro de Cartera. La fecha de arriba es la del plazo que cuenta el motor: 15 días hábiles desde la recepción, sin festivos.">Cartera: ' + V2.fechaDia(cartera) + '</span>';
    }
    return html;
  }
  function etiquetaEscrito(v) {
    var x = VEREDICTO[v] || VEREDICTO.SIN_CALIFICAR;
    return '<span class="v2-tag v2-tag-' + x.tono + ' v2-estado-escrito">' + icono(x.ico) + esc(x.corto) + '</span>';
  }
  function sinDato(v) {
    var t = String(v || '').trim();
    return !t || /^(n\/?a|null|none|-+)$/i.test(t);
  }
  function referencia(g) {
    return g.radicado ? 'Rad. ' + g.radicado : g.consecutivo_dgh ? 'DGH ' + g.consecutivo_dgh : 'Glosa #' + g.id;
  }
  // ── El sitio de la bandeja, en la dirección (F-07, fase F0, 20-11-2026) ──
  // Revisión de experiencia del 20-11 (PN-67): «la dirección solo guarda q y
  // glosa […] al recargar, al volver de Analizar o al compartir el enlace, el
  // usuario aterriza en "Abiertas" página 1». Ahora la dirección lleva el sitio
  // completo: alcance, pestana, causal, entidad, q, pagina y glosa.
  // Tres reglas:
  //  · la entidad de la barra de arriba manda (el aviso «v2:entidad-de-arriba»,
  //    más abajo);
  //  · los enlaces viejos (?veredicto=LISTO, ?vence=1, ?vencidas=1) se entienden
  //    al entrar, y la dirección se reescribe al formato nuevo;
  //  · la dirección se REEMPLAZA (replaceState), no se acumula: «Atrás» sigue
  //    saliendo de la bandeja.
  function alcancePorDefecto() {
    return V2.esCoordinacion() ? 'todas' : 'mias';
  }
  function esCausal(c) {
    return CAUSALES.some(function (x) {
      return x[0] === c;
    });
  }
  // La dirección de este sitio, con la glosa que se diga (la abierta, si no).
  function direccion(glosa) {
    var p = new URLSearchParams();
    p.set('pestana', filtros.pestana);
    if (filtros.alcance && filtros.alcance !== alcancePorDefecto()) p.set('alcance', filtros.alcance);
    if (filtros.causal) p.set('causal', filtros.causal);
    if (filtros.entidad) p.set('entidad', filtros.entidad);
    if (filtros.q) p.set('q', filtros.q);
    if (filtros.facturas) p.set('facturas', filtros.facturas);
    if (filtros.pagina > 1) p.set('pagina', String(filtros.pagina));
    var g = glosa === undefined ? elegida : glosa;
    if (g) p.set('glosa', g);
    return '#/bandeja?' + p.toString();
  }
  function fijarDireccion() {
    var nueva = direccion();
    if (location.hash !== nueva) history.replaceState(null, '', nueva);
  }
  // Lo que dice la dirección al entrar. Una dirección con «pestana» es el sitio
  // completo (la escribió esta pantalla: un enlace compartido, «Atrás», una
  // recarga): lo que no trae vuelve a su valor de siempre. Sin «pestana» (el
  // menú, el buscador de arriba, los enlaces de Inicio y de otras pantallas)
  // abre en «Abiertas» (T0.3, encargo del 23-11), se quedan la causal, la
  // entidad y el alcance de esta visita, y se toma lo que traiga.
  function leerLaDireccion(params) {
    if (!filtros.alcance) filtros.alcance = alcancePorDefecto();
    if (params.has('pestana')) {
      aplicarPestana(params.get('pestana'));
      filtros.alcance = alcancePorDefecto();
      filtros.causal = '';
      filtros.entidad = V2.entidad();
    } else {
      // T0.3 (encargo del 23-11-2026): sin pestaña en la dirección, la bandeja
      // abre en «Abiertas». Antes se quedaba en la de esta visita (lo había
      // propuesto Claude el 20-11). Los enlaces viejos la cambian, como siempre.
      aplicarPestana('abiertas');
      if (params.get('veredicto') === 'LISTO') {
        // Los enlaces de Inicio: «Revisar» (listas), «Ver los no listos» y «Priorizar».
        aplicarPestana('listas');
      } else if (params.get('veredicto') === 'NO_LISTO') {
        aplicarPestana('nolistas');
      } else if (params.get('vencidas')) {
        aplicarPestana('vencidas');
      } else if (params.get('vence')) {
        aplicarPestana('vencen');
      }
    }
    var alcance = params.get('alcance');
    if (alcance === 'mias' || alcance === 'todas') filtros.alcance = alcance;
    if (params.has('causal')) {
      var causal = String(params.get('causal') || '').toUpperCase();
      filtros.causal = esCausal(causal) ? causal : '';
    }
    // La de la dirección; sin ella, la de la barra de arriba.
    if (params.has('entidad')) filtros.entidad = String(params.get('entidad') || '').trim();
    else if (V2.entidad()) filtros.entidad = V2.entidad();
    filtros.q = params.get('q') || '';
    filtros.facturas = facturasDeLaLista(params.get('facturas') || '').join(',');
    var pagina = parseInt(params.get('pagina'), 10);
    filtros.pagina = pagina > 0 ? pagina : 1;
    var glosa = params.get('glosa') || '';
    elegida = /^\d+$/.test(glosa) ? glosa : null;
  }
  // La barra de arriba manda: al cambiarla, la bandeja toma esa entidad (o
  // ninguna, con «Todas las entidades») y vuelve a la página 1, aunque la
  // dirección trajera otra. La barra avisa antes de volver a pintar la pantalla
  // (v2-base.js), así que la dirección ya va con la entidad nueva.
  window.addEventListener('v2:entidad-de-arriba', function (e) {
    filtros.entidad = (e && e.detail) || '';
    filtros.pagina = 1;
    if (/^#\/bandeja(\?|$)/.test(location.hash || '')) fijarDireccion();
  });
  function rutaDeLaLista(porPagina, pagina) {
    return (
      '/bandeja-glosas?alcance=' + filtros.alcance + '&vista=' + filtros.vista + '&pagina=' + pagina + '&por_pagina=' + porPagina +
      (filtros.veredicto ? '&veredicto=' + filtros.veredicto : '') +
      (filtros.vence ? '&vence=true' : '') +
      (filtros.vencidas ? '&vencidas=true' : '') +
      (filtros.para_aprobar ? '&para_aprobar=true' : '') +
      (filtros.estado ? '&estado=' + filtros.estado : '') +
      (filtros.causal ? '&causal=' + filtros.causal : '') +
      (filtros.entidad ? '&entidad=' + encodeURIComponent(filtros.entidad) : '') +
      (filtros.q ? '&q=' + encodeURIComponent(filtros.q) : '') +
      (filtros.facturas ? '&facturas=' + encodeURIComponent(filtros.facturas) : '')
    );
  }

  // ── La pantalla ─────────────────────────────────────────────────────
  function mostrar(cont, params) {
    leerLaDireccion(params);
    buscadaEnSuPagina = null; // T2.3: una dirección nueva vuelve a buscar su glosa
    // La dirección queda en el formato nuevo, con todo el sitio (F-07).
    fijarDireccion();
    restaurarFila = true;

    // P-236 / PN-71 (Yesid, 20-11-2026, «Empezar por la Bandeja»): la letra de
    // la Bandeja va en 15 px (.bj-letra, v2.css); el menú y la barra no cambian.
    cont.innerHTML =
      '<div class="bj-letra">' +
      V2.cabeza(
        'Bandeja de glosas',
        'Escoja una glosa: a la derecha sale el caso, lo que dice el motor del escrito, los soportes que la glosa necesita ' +
          'y todo lo que se puede hacer con ella.',
        '<button type="button" class="btn-secondary" id="bj-pegar" title="Pegue la columna de facturas de un Excel y vea solo esas">' +
          icono('lista') + 'Pegar facturas</button>' +
          '<button type="button" class="btn-secondary" id="bj-csv">' + icono('descargar') + 'Bajar la lista</button>' +
          // 12-11-2026: consulta solo mira; «Analizar glosa» no está en su menú.
          (V2.puedeEditar() ? '<a class="btn-primary" href="#/analizar">' + icono('mas') + 'Analizar una glosa nueva</a>' : '')
      ) +
      '<div class="bj-pestanas" role="tablist" aria-label="Qué glosas ver" id="bj-pestanas"></div>' +
      '<div class="bj-calificar oculto" id="bj-calificar"></div>' +
      '<div class="bj-calificar bj-lote oculto" id="bj-lote" role="status"></div>' +
      '<div class="v2-filtros bj-filtros">' +
      '<span class="v2-cal-vistas oculto" id="bj-alcance" role="group" aria-label="De quién"></span>' +
      '<select class="v2-control" id="bj-causal" aria-label="Causal"><option value="">Todas las causales</option>' +
      CAUSALES.map(function (c) { return '<option value="' + c[0] + '">' + c[0] + ' · ' + esc(c[1]) + '</option>'; }).join('') +
      '</select>' +
      // F3 (revisión del 20-11, 3.3): la entidad, con la lista de las que el
      // motor conoce («se escribe a mano: errores de tilde y de nombre»); se
      // puede seguir escribiendo solo una parte del nombre.
      '<input class="v2-control" id="bj-entidad" placeholder="Entidad" aria-label="Filtrar por entidad" list="bj-entidades" autocomplete="off"/>' +
      '<datalist id="bj-entidades"></datalist>' +
      // Y el buscador acepta también el número de la glosa (#8814) y el NIT.
      '<input class="v2-control bj-buscar" id="bj-q" type="search" placeholder="Factura, radicado, paciente, NIT o #glosa" aria-label="Buscar" value="' + esc(filtros.q) + '"/>' +
      '</div>' +
      '<div class="v2-bandeja"><section aria-label="Lista de glosas" class="bj-columna-lista"><div id="bj-lista">' + esqueletoDeLaLista() + '</div></section>' +
      '<section class="v2-ficha" id="bj-ficha" aria-label="Ficha de la glosa" aria-live="polite">' +
      '<div class="v2-panel bj-ficha-vacia">' + V2.vacio('Escoja una glosa', 'A la derecha sale todo lo del caso, listo para responder o radicar.') + '</div>' +
      '</section></div></div>';

    cont.querySelector('#bj-causal').value = filtros.causal;
    cont.querySelector('#bj-entidad').value = filtros.entidad;
    var demora;
    function cambio() {
      clearTimeout(demora);
      demora = setTimeout(function () {
        filtros.causal = cont.querySelector('#bj-causal').value;
        filtros.entidad = cont.querySelector('#bj-entidad').value.trim();
        filtros.q = cont.querySelector('#bj-q').value.trim();
        filtros.pagina = 1;
        igualarLaBarra(cont);
        fijarDireccion();
        cargarCifras(cont);
        cargarLista(cont);
      }, 300);
    }
    cont.querySelector('#bj-causal').addEventListener('change', cambio);
    ['bj-entidad', 'bj-q'].forEach(function (id) {
      cont.querySelector('#' + id).addEventListener('input', cambio);
    });
    cont.querySelector('#bj-csv').onclick = function () {
      bajarCsv(this);
    };
    cont.querySelector('#bj-pegar').onclick = function () {
      pegarFacturas(cont);
    };
    llenarEntidades(cont);
    pintarPestanas(cont, null);
    cargarCifras(cont);
    cargarLista(cont);
    if (elegida) abrirFicha(cont, elegida);
  }

  // Las entidades que el motor conoce (las de las glosas, las de las actas y
  // el catálogo), para la lista del filtro de entidad. Se piden una vez por
  // visita a la página; si no llegan, el campo sigue sirviendo a mano.
  // T0.1 (encargo del 23-11-2026): la casilla de la entidad y la barra de arriba
  // dicen lo mismo. La barra solo tiene nombres completos, así que:
  // - si lo escrito es una entidad de la lista (sin importar mayúsculas, tildes
  //   ni espacios de más), la casilla queda con su nombre y la barra la toma;
  // - si es parte de un nombre, o nada, la barra queda en «Todas las entidades»
  //   y la casilla sigue buscando por la parte escrita (F3, 20-11).
  // El camino de la barra a la casilla ya existía (v2:entidad-de-arriba).
  function igualarLaBarra(cont) {
    var escrito = filtros.entidad;
    if (!escrito) {
      V2.fijarEntidad('');
      return;
    }
    (entidadesConocidas || Promise.resolve([])).then(function (nombres) {
      if (filtros.entidad !== escrito) return; // ya escribió otra cosa
      var exacto =
        nombres.filter(function (n) {
          return nombreLimpio(n) === nombreLimpio(escrito);
        })[0] || '';
      V2.fijarEntidad(exacto);
      if (exacto && exacto !== escrito) {
        var casilla = cont.querySelector('#bj-entidad');
        if (casilla && casilla.value.trim() === escrito) casilla.value = exacto;
        filtros.entidad = exacto;
        fijarDireccion();
      }
    });
  }
  function nombreLimpio(t) {
    return String(t || '')
      .normalize('NFD')
      .replace(/[\u0300-\u036f]/g, '')
      .replace(/\s+/g, ' ')
      .trim()
      .toUpperCase();
  }

  var entidadesConocidas = null;
  function llenarEntidades(cont) {
    if (!entidadesConocidas) {
      entidadesConocidas = api('/agenda-conciliaciones/entidades')
        .then(function (lista) {
          return (lista || [])
            .map(function (x) {
              return (x && x.nombre) || '';
            })
            .filter(Boolean);
        })
        .catch(function () {
          entidadesConocidas = null;
          return [];
        });
    }
    entidadesConocidas.then(function (nombres) {
      var lista = cont.querySelector('#bj-entidades');
      if (!lista) return;
      lista.innerHTML = nombres
        .map(function (n) {
          return '<option value="' + esc(n) + '"></option>';
        })
        .join('');
    });
  }

  var cifras = null;
  function cargarCifras(cont) {
    api(
      '/bandeja-glosas/resumen?alcance=' + filtros.alcance +
        (filtros.entidad ? '&entidad=' + encodeURIComponent(filtros.entidad) : '') +
        // Con una lista pegada, las cifras de las pestañas son las de esas facturas.
        (filtros.facturas ? '&facturas=' + encodeURIComponent(filtros.facturas) : '')
    )
      .then(function (r) {
        cifras = r;
        pintarPestanas(cont, r);
        pintarCalificar(cont);
        // Si la lista llegó vacía antes que las cifras, su letrero se rehace.
        var vacio = cont.querySelector('#bj-lista [data-vacio]');
        if (vacio) vacio.innerHTML = vacioDeLaLista();
      })
      .catch(function () {
        pintarPestanas(cont, null);
      });
  }

  // F3 (revisión del 20-11, 3.3): «Son nueve y compiten con los filtros de
  // abajo» → cinco a la vista y las demás detrás de «Más». La escogida se ve
  // siempre, aunque sea de las de «Más» (un enlace de Inicio a «Ratificadas»);
  // ninguna se quitó (PN-04).
  var A_LA_VISTA = ['abiertas', 'vencidas', 'vencen', 'listas', 'sin'];
  var masAbierto = false;
  function pintarPestanas(cont, r) {
    var caja = cont.querySelector('#bj-pestanas');
    if (!caja) return;
    var detras = 0;
    caja.innerHTML =
      PESTANAS.map(function (p) {
        var t = p.k === 'vencen' && r ? 'Vencen en ≤ ' + r.por_vencer.umbral_dias + ' días' : p.t;
        var n = r && p.cifra ? p.cifra(r) : null;
        // «Para aprobar» sale a la vista cuando hay borradores (PN-80).
        var deMas = A_LA_VISTA.indexOf(p.k) < 0 && filtros.pestana !== p.k && !(p.k === 'aprobar' && n > 0);
        if (deMas) detras++;
        return (
          '<button type="button" role="tab" class="bj-pestana' + (p.tono ? ' bj-pestana-' + p.tono : '') + '" data-pestana="' + p.k + '" aria-selected="' +
          (filtros.pestana === p.k) + '"' + (deMas && !masAbierto ? ' hidden' : '') + '>' + esc(t) +
          (n !== null && n !== undefined ? '<span class="bj-cifra">' + V2.num(n) + '</span>' : '') + '</button>'
        );
      }).join('') +
      (detras
        ? '<button type="button" class="bj-pestana bj-mas" id="bj-mas" aria-expanded="' + masAbierto + '">' +
          (masAbierto ? 'Menos ▴' : 'Más (' + detras + ') ▾') + '</button>'
        : '');
    var mas = caja.querySelector('#bj-mas');
    if (mas) {
      mas.onclick = function () {
        masAbierto = !masAbierto;
        pintarPestanas(cont, r);
        var otra = cont.querySelector('#bj-mas');
        if (otra) otra.focus();
      };
    }
    caja.querySelectorAll('[data-pestana]').forEach(function (b) {
      b.onclick = function () {
        aplicarPestana(b.getAttribute('data-pestana'));
        fijarDireccion();
        pintarPestanas(cont, r);
        pintarCalificar(cont);
        cargarLista(cont);
      };
    });
  }

  // ── Calificar en lote, sin IA (30-10-2026) ─────────────────────────────
  // Yesid: «los contadores Listas/No listas sirven poco porque casi todo está
  // "sin calificar": agrega una forma de calificar en lote las que ya tienen
  // escrito, sin llamar a la IA». El motor va de a 100
  // (/bandeja-glosas/calificar-sin-ia) y aquí se muestra el avance.
  var calificando = false;
  function pintarCalificar(cont) {
    var caja = cont.querySelector('#bj-calificar');
    if (!caja || calificando) return;
    var n = cifras && cifras.sin_calificar ? cifras.sin_calificar.con_escrito : 0;
    if (filtros.pestana !== 'sin' || !n || !V2.puedeEditar()) {
      caja.classList.add('oculto');
      return;
    }
    caja.classList.remove('oculto');
    caja.innerHTML =
      '<div class="bj-calificar-txt">' + icono('ok') + '<span><b>' + V2.num(n) + (n === 1 ? ' tiene' : ' tienen') + ' escrito</b> y ' +
      (n === 1 ? 'se puede calificar' : 'se pueden calificar') + ' ya, sin IA: el motor revisa sus marcas y sus citas de normas. ' +
      'Los folios contra los PDF solo se revisan al analizar.</span></div>' +
      '<button type="button" class="btn-primary btn-sm" id="bj-calificar-btn">' + icono('ok') + 'Calificar sin IA</button>';
    V2.pintarIconos(caja);
    caja.querySelector('#bj-calificar-btn').onclick = function () {
      calificarEnLote(cont, n);
    };
  }
  function calificarEnLote(cont, total) {
    var caja = cont.querySelector('#bj-calificar');
    calificando = true;
    var suma = { revisadas: 0, listas: 0, no_listas: 0, sin_calificar: 0 };
    function avance(texto) {
      caja.innerHTML = '<div class="bj-calificar-txt" role="status" aria-live="polite">' + icono('reloj') + '<span>' + texto + '</span></div>';
      V2.pintarIconos(caja);
    }
    function vuelta(despues) {
      avance('Calificando… <b>' + V2.num(suma.revisadas) + ' de ' + V2.num(total) + '</b> revisadas.');
      api('/bandeja-glosas/calificar-sin-ia?alcance=' + filtros.alcance + '&despues_de=' + despues +
        (filtros.entidad ? '&entidad=' + encodeURIComponent(filtros.entidad) : ''), { method: 'POST' })
        .then(function (d) {
          ['revisadas', 'listas', 'no_listas', 'sin_calificar'].forEach(function (k) { suma[k] += d[k]; });
          if (d.quedan > 0 && d.revisadas > 0) return vuelta(d.ultimo_id);
          calificando = false;
          V2.aviso(
            'Listo: ' + V2.num(suma.listas) + ' listas y ' + V2.num(suma.no_listas) + ' no listas.' +
              (suma.sin_calificar ? ' ' + V2.num(suma.sin_calificar) + ' no se pudieron calificar sin analizarlas.' : ''),
            'ok'
          );
          cargarCifras(cont);
          cargarLista(cont);
        })
        .catch(function (e) {
          calificando = false;
          // Lo ya calificado queda guardado: el botón sigue desde ahí.
          caja.innerHTML = '<div class="v2-error">' + esc(e.message) + ' Lo que alcanzó a calificar quedó guardado.</div>';
          cargarCifras(cont);
        });
    }
    vuelta(0);
  }

  function pintarAlcance(cont, d) {
    var caja = cont.querySelector('#bj-alcance');
    if (!d.puede_ver_todas || V2.sesion.rol === 'VIEWER') {
      caja.classList.add('oculto');
      return;
    }
    caja.classList.remove('oculto');
    caja.innerHTML =
      '<button type="button" data-alcance="mias" aria-pressed="' + (d.alcance === 'mias') + '">Las mías</button>' +
      '<button type="button" data-alcance="todas" aria-pressed="' + (d.alcance === 'todas') + '">Todas</button>';
    caja.querySelectorAll('button').forEach(function (b) {
      b.onclick = function () {
        filtros.alcance = b.getAttribute('data-alcance');
        filtros.pagina = 1;
        fijarDireccion();
        cargarCifras(cont);
        cargarLista(cont);
      };
    });
  }

  // La ventana para pegar la lista (E1 del lote, 16-12-2026). Con la lista, la
  // bandeja muestra solo esas facturas, en la pestaña y con los filtros de siempre.
  function pegarFacturas(cont) {
    var v = V2.ventana(
      'Pegar facturas',
      '<p class="v2-tenue">Pegue la columna de facturas del Excel, tal cual: una por renglón, o separadas por coma o espacio. ' +
        'Sirven HUS0000585496, HUS585496 o 585496. Hasta ' + MAX_FACTURAS_PEGADAS + '.</p>' +
        '<textarea class="v2-control" id="bj-pegadas" rows="10" style="width:100%" aria-label="Facturas"></textarea>' +
        '<p class="v2-tenue" id="bj-pegadas-cuenta" aria-live="polite"></p>' +
        '<div class="v2-acciones"><button type="button" class="btn-primary" id="bj-pegadas-ver">' + icono('lista') + 'Ver solo estas</button>' +
        '<button type="button" class="btn-secondary" id="bj-pegadas-no">Cancelar</button></div>'
    );
    var caja = v.cuerpo.querySelector('#bj-pegadas');
    var cuenta = v.cuerpo.querySelector('#bj-pegadas-cuenta');
    caja.value = filtros.facturas ? filtros.facturas.split(',').join('\n') : '';
    function contar() {
      var n = facturasDeLaLista(caja.value).length;
      cuenta.textContent = n ? n + (n === 1 ? ' factura' : ' facturas') + (n >= MAX_FACTURAS_PEGADAS ? ' (el tope)' : '') : '';
    }
    caja.addEventListener('input', contar);
    contar();
    caja.focus();
    v.cuerpo.querySelector('#bj-pegadas-no').onclick = v.cerrar;
    v.cuerpo.querySelector('#bj-pegadas-ver').onclick = function () {
      var lista = facturasDeLaLista(caja.value);
      if (!lista.length) {
        V2.aviso('No se encontró ninguna factura en lo pegado. Pegue la columna de facturas (HUS…).', 'error');
        return;
      }
      v.cerrar();
      usarLaLista(cont, lista.join(','));
    };
  }
  function usarLaLista(cont, facturas) {
    filtros.facturas = facturas;
    filtros.pagina = 1;
    fijarDireccion();
    cargarCifras(cont);
    cargarLista(cont);
  }
  // E2 del lote (16-12-2026): «Analizar estas N». Se pregunta una vez, aquí; después la
  // página de siempre abre cada glosa y corre su «Analizar todos» (`analizarLaCola` en
  // static/index.html), y abajo a la derecha dice cómo va, con «Detener».
  function analizarLaLista(ids) {
    var v = V2.ventana(
      'Analizar la lista',
      '<p>Se abren en «Analizar», una tras otra, las <b>' + V2.num(ids.length) + (ids.length === 1 ? ' glosa' : ' glosas') +
        '</b> de esta pestaña, y en cada una corre «Analizar todos», el de siempre:</p><ul>' +
        '<li>lo que ya tiene su respuesta guardada se trae como está, sin la IA;</li>' +
        '<li>los renglones con la misma glosa se analizan una sola vez;</li>' +
        '<li>no pregunta en cada glosa; abajo a la derecha dice cómo va, con «Detener».</li></ul>' +
        '<p class="v2-tenue">Puede tardar varios minutos por glosa, y lo que no tiene respuesta usa la IA. Deje esta pestaña abierta mientras termina.</p>' +
        '<div class="v2-acciones"><button type="button" class="btn-primary" id="bj-cola-si">' + icono('analizar') + 'Empezar</button>' +
        '<button type="button" class="btn-secondary" id="bj-cola-no">Cancelar</button></div>'
    );
    v.cuerpo.querySelector('#bj-cola-no').onclick = v.cerrar;
    v.cuerpo.querySelector('#bj-cola-si').onclick = function () {
      v.cerrar();
      V2.ir('#/analizar?cola=' + ids.join(','));
    };
  }
  // Lo que pasó con cada factura pegada: cuántas salen aquí, cuántas en otra
  // pestaña o con otro filtro, y cuáles no están en la bandeja.
  function pintarListaPegada(cont, lote) {
    var caja = cont.querySelector('#bj-lote');
    if (!caja) return;
    if (!filtros.facturas || !lote) {
      caja.classList.add('oculto');
      caja.innerHTML = '';
      return;
    }
    var partes = [V2.num(lote.en_esta_vista) + ' en esta pestaña'];
    if (lote.en_otra_vista) partes.push(V2.num(lote.en_otra_vista) + ' en otra pestaña o con otro filtro');
    if (lote.no_estan.length) partes.push(V2.num(lote.no_estan.length) + ' no ' + (lote.no_estan.length === 1 ? 'está' : 'están') + ' en la bandeja');
    caja.innerHTML =
      '<div class="bj-calificar-txt">' + icono('lista') + '<span><b>Solo las ' + V2.num(lote.pedidas) + ' facturas pegadas.</b> ' +
      esc(partes.join(' · ')) + '.' +
      (lote.no_estan.length ? '<br/><small class="v2-tenue">No están: ' + esc(lote.no_estan.join(', ')) + '</small>' : '') +
      '</span></div>' +
      '<span class="v2-acciones">' +
      // E2 del lote (16-12-2026): las glosas de esta pestaña, una tras otra, en «Analizar».
      (lote.glosas && lote.glosas.length && V2.puedeEditar()
        ? '<button type="button" class="btn-primary btn-sm" id="bj-lote-analizar">' + icono('analizar') + 'Analizar estas ' +
          V2.num(lote.glosas.length) + '</button>'
        : '') +
      // E3 del lote (16-12-2026): «Radicar respuestas por entidad» con solo las de la lista.
      ((lote.en_esta_vista || lote.en_otra_vista) && V2.puedeEditar()
        ? '<button type="button" class="btn-secondary btn-sm" id="bj-lote-radicar" title="Abre «Radicar respuestas por entidad» con solo las facturas de esta lista">' +
          icono('enviar') + 'Radicar estas por entidad</button>'
        : '') +
      (lote.en_otra_vista && filtros.pestana !== 'todas' ? '<button type="button" class="btn-secondary btn-sm" id="bj-lote-todas">Ver en «Todas»</button>' : '') +
      (lote.no_estan.length ? '<button type="button" class="btn-secondary btn-sm" id="bj-lote-copiar">' + icono('copiar') + 'Copiar las que no están</button>' : '') +
      '<button type="button" class="btn-secondary btn-sm" id="bj-lote-cambiar">Cambiar la lista</button>' +
      '<button type="button" class="btn-secondary btn-sm" id="bj-lote-quitar">' + icono('cerrar') + 'Quitar la lista</button></span>';
    caja.classList.remove('oculto');
    var todas = caja.querySelector('#bj-lote-todas');
    if (todas)
      todas.onclick = function () {
        aplicarPestana('todas');
        fijarDireccion();
        pintarPestanas(cont, cifras);
        cargarLista(cont);
      };
    var copiar = caja.querySelector('#bj-lote-copiar');
    if (copiar)
      copiar.onclick = function () {
        navigator.clipboard.writeText(lote.no_estan.join('\n')).then(
          function () {
            V2.aviso('Copiadas las ' + lote.no_estan.length + ' que no están en la bandeja.', 'ok');
          },
          function () {
            V2.aviso('El navegador no dejó copiar.', 'error');
          }
        );
      };
    var analizarlas = caja.querySelector('#bj-lote-analizar');
    if (analizarlas)
      analizarlas.onclick = function () {
        analizarLaLista(lote.glosas);
      };
    var radicarlas = caja.querySelector('#bj-lote-radicar');
    if (radicarlas)
      radicarlas.onclick = function () {
        V2.ir('#/radicar-entidades?facturas=' + encodeURIComponent(filtros.facturas));
      };
    caja.querySelector('#bj-lote-cambiar').onclick = function () {
      pegarFacturas(cont);
    };
    caja.querySelector('#bj-lote-quitar').onclick = function () {
      usarLaLista(cont, '');
    };
  }

  var pedidoLista = 0;
  function cargarLista(cont) {
    var caja = cont.querySelector('#bj-lista');
    var mio = ++pedidoLista;
    caja.innerHTML = esqueletoDeLaLista();
    api(rutaDeLaLista(30, filtros.pagina))
      .then(function (d) {
        if (mio !== pedidoLista) return; // llegó tarde: ya se pidió otra
        // El alcance que de verdad se aplicó: al gestor el motor le da las suyas
        // aunque la dirección pida «todas» (F-07: la dirección dice lo que se ve).
        if (d.alcance && d.alcance !== filtros.alcance) {
          filtros.alcance = d.alcance;
          fijarDireccion();
        }
        pintarAlcance(cont, d);
        pintarListaPegada(cont, d.lista_pegada);
        pintarLista(cont, caja, d);
      })
      .catch(function (e) {
        if (mio !== pedidoLista) return;
        V2.error(caja, e, function () {
          cargarLista(cont);
        });
      });
  }

  // Lo que dice la lista cuando no trae nada.
  // 17-11-2026 (recorrido, paso 8): con «Abiertas» vacía y glosas ratificadas,
  // la pantalla decía «¡Todo al día!». Una ratificada no cuenta como abierta
  // (va a conciliación), pero está ahí con su fecha: se dice dónde verla.
  // T1.6 (encargo del 23-11-2026): mientras llegan las glosas, ocho renglones del
  // alto de una fila, para que la pantalla no salte al llegar los datos. Llevan su
  // propia clase y no .bj-fila: el teclado y las pruebas cuentan las filas de verdad.
  function esqueletoDeLaLista() {
    var renglon = '<div class="bj-fila-esqueleto" aria-hidden="true"><span></span><span></span><span></span></div>';
    return '<div class="v2-panel bj-esqueleto" role="status"><span class="v2-sr">Trayendo las glosas…</span>' + new Array(9).join(renglon) + '</div>';
  }

  function vacioDeLaLista() {
    var conFiltro = filtros.q || filtros.entidad || filtros.causal || filtros.facturas;
    var abiertas = filtros.pestana === 'abiertas';
    var ratificadas = !conFiltro && abiertas && cifras && cifras.ratificadas ? cifras.ratificadas.glosas : 0;
    if (ratificadas) {
      return V2.vacio(
        'No hay glosas abiertas',
        (ratificadas === 1 ? 'Hay 1 glosa ratificada: está' : 'Hay ' + V2.num(ratificadas) + ' glosas ratificadas: están') + ' en la pestaña «Ratificadas».'
      );
    }
    if (!conFiltro && filtros.pestana === 'aprobar') {
      return V2.vacio('Nada para aprobar', 'Cuando el piloto automático deje un escrito listo, sale aquí para que usted lo libere o lo devuelva.');
    }
    return V2.vacio(
      conFiltro ? 'Nada con esos filtros' : abiertas ? '¡Todo al día!' : 'Nada en esta pestaña',
      conFiltro ? 'Revise el número de la factura o quite los filtros.' : 'Cuando lleguen glosas, salen aquí.'
    );
  }

  function pintarLista(cont, caja, d) {
    // Una página que ya no existe (un enlace viejo, o la lista se achicó): la
    // última que sí tiene glosas.
    if (!d.items.length && d.total > 0 && filtros.pagina > 1) {
      filtros.pagina = Math.max(1, Math.ceil(d.total / d.por_pagina));
      fijarDireccion();
      cargarLista(cont);
      return;
    }
    ultimaLista = d;
    if (!d.items.length) {
      caja.innerHTML = '<div class="v2-panel" data-vacio="1">' + vacioDeLaLista() + '</div>';
      if (filtros.q && filtros.pestana !== 'todas') buscarEnTodas(cont, caja);
      return;
    }
    var paginas = Math.max(1, Math.ceil(d.total / d.por_pagina));
    var desde = (d.pagina - 1) * d.por_pagina + 1;
    caja.innerHTML =
      '<div class="v2-panel bj-lista"><div class="bj-lista-cabeza"><span>' + V2.num(d.total) + (d.total === 1 ? ' glosa' : ' glosas') +
      '</span><span class="v2-plata">' + V2.cop(d.valor_total) + ' <small class="v2-tenue">glosado</small></span></div>' +
      '<div role="listbox" aria-label="Glosas">' +
      d.items
        .map(function (g) {
          var paciente = g.paciente && !sinDato(g.paciente) ? g.paciente : '';
          var servicio = [g.cups, g.servicio].filter(Boolean).join(' · ');
          return (
            '<a class="bj-fila' + (String(g.id) === String(elegida) ? ' bj-elegida' : '') + '" role="option" aria-selected="' +
            (String(g.id) === String(elegida)) + '" id="bj-fila-' + g.id + '" href="' + esc(direccion(String(g.id))) + '" data-glosa="' + g.id + '">' +
            '<span class="bj-f1"><b class="v2-factura">' + esc(g.factura || '—') + '</b><span class="bj-entidad" title="' +
            esc((g.entidad || '') + (g.nit ? ' · NIT ' + g.nit : '')) + '">' + esc(g.entidad_corta || g.entidad || '—') + '</span>' +
            '<span class="v2-plata">' + V2.cop(g.valor_objetado) + '</span></span>' +
            '<span class="bj-f2">' + (g.codigo ? '<span class="v2-codigo">' + esc(g.codigo) + '</span>' : '') +
            (g.conceptos > 1 ? '<span class="v2-tenue">+' + (g.conceptos - 1) + '</span>' : '') +
            '<span class="bj-servicio" title="' + esc(servicio) + '">' + esc(servicio || 'Sin servicio identificado') + '</span>' + plazo(g.dias) + '</span>' +
            '<span class="bj-f3"><span class="v2-tenue v2-mono">' + esc(referencia(g)) + '</span>' +
            (paciente ? '<span class="bj-paciente" title="' + esc(paciente) + '">' + esc(paciente) + '</span>' : '<span class="bj-paciente v2-tenue">Paciente sin dato</span>') +
            etiquetaEscrito(g.veredicto) + '</span></a>'
          );
        })
        .join('') +
      '</div>' +
      '<div class="v2-paginas"><span>Mostrando ' + desde + '–' + (desde + d.items.length - 1) + ' de ' + V2.num(d.total) + '</span>' +
      '<span class="v2-paginas-botones"><span class="v2-mono" style="margin-right:6px">Pág ' + d.pagina + ' de ' + paginas + '</span>' +
      '<button type="button" data-pag="-1" aria-label="Página anterior"' + (d.pagina <= 1 ? ' disabled' : '') + '>' + icono('izquierda') + '</button>' +
      numerosDePagina(d.pagina, paginas) +
      '<button type="button" data-pag="1" aria-label="Página siguiente"' + (d.pagina >= paginas ? ' disabled' : '') + '>' + icono('derecha') + '</button>' +
      // T2.4 (encargo del 23-11-2026): saltar a una página escribiendo su número.
      (paginas > 1
        ? '<label class="bj-ir-a">Ir a la página <input type="number" min="1" max="' + paginas + '" inputmode="numeric" data-ir-a aria-label="Ir a la página (1 a ' + paginas + ')"/></label>'
        : '') +
      '</span></div></div>';
    // 30-10-2026: con «HUS0000561312» buscado, la ficha seguía en otra factura
    // (la que estaba abierta antes de buscar). Si lo que se buscó no la trae,
    // se abre la primera de lo buscado.
    if (filtros.q && d.items.length && !d.items.some(function (g) { return String(g.id) === String(elegida); })) {
      elegirFila(cont, caja, caja.querySelector('.bj-fila'));
    }
    // T2.3 (encargo del 23-11-2026): al entrar por un enlace, la glosa que no está
    // en esta página se busca en la suya, con los mismos filtros.
    if (restaurarFila && elegida && !filtros.q && !d.items.some(function (g) { return String(g.id) === String(elegida); })) {
      buscarLaElegida(cont, caja);
    }
    caja.querySelectorAll('.bj-fila').forEach(function (a) {
      a.onclick = function (e) {
        e.preventDefault();
        elegirFila(cont, caja, a);
      };
    });
    // T2.6 (encargo del 23-11-2026): la lista se recorre con el teclado.
    var listbox = caja.querySelector('[role="listbox"]');
    if (listbox) {
      listbox.addEventListener('keydown', function (e) {
        teclaEnLaLista(cont, caja, e);
      });
      listbox.addEventListener('focusin', function (e) {
        if (e.target && e.target.classList && e.target.classList.contains('bj-fila')) listbox.setAttribute('aria-activedescendant', e.target.id);
      });
    }
    // T2.4: «Ir a la página»: un número fuera de las páginas va a la más cercana.
    var irA = caja.querySelector('[data-ir-a]');
    if (irA) {
      irA.addEventListener('keydown', function (e) {
        if (e.key !== 'Enter') return;
        e.preventDefault();
        var n = parseInt(irA.value, 10);
        if (!(n > 0)) n = 1;
        n = Math.min(Math.max(n, 1), paginas);
        if (n === filtros.pagina) {
          irA.value = '';
          return;
        }
        filtros.pagina = n;
        fijarDireccion();
        cargarLista(cont);
        caja.scrollIntoView({ block: 'start', behavior: 'smooth' });
      });
    }
    caja.querySelectorAll('[data-pag]').forEach(function (b) {
      b.onclick = function () {
        filtros.pagina += Number(b.getAttribute('data-pag'));
        fijarDireccion();
        cargarLista(cont);
        caja.scrollIntoView({ block: 'start', behavior: 'smooth' });
      };
    });
    // F3: los números de página («1 2 3 … 24»).
    caja.querySelectorAll('[data-ir]').forEach(function (b) {
      b.onclick = function () {
        var n = Number(b.getAttribute('data-ir'));
        if (n === filtros.pagina) return;
        filtros.pagina = n;
        fijarDireccion();
        cargarLista(cont);
        caja.scrollIntoView({ block: 'start', behavior: 'smooth' });
      };
    });
    // F3: «Siguiente glosa» llegó al borde de la página: se abre la primera de
    // la página nueva (o la última, si venía de «Anterior»).
    if (alPintar) {
      var cual = alPintar;
      alPintar = null;
      var filas = caja.querySelectorAll('.bj-fila');
      var destino = cual === 'ultima' ? filas[filas.length - 1] : filas[0];
      if (destino) {
        elegirFila(cont, caja, destino);
        enfocarFila(destino);
      }
    } else {
      actualizarPaso(cont);
    }
    // Al volver (de Analizar, con «Atrás» o al recargar), la fila de la glosa
    // abierta queda a la vista, en el medio, con las de alrededor: la ficha y la
    // lista apuntan a la misma.
    if (restaurarFila) {
      restaurarFila = false;
      var fila = caja.querySelector('.bj-elegida');
      if (fila) fila.scrollIntoView({ block: 'center' });
    }
  }

  // T2.3 (encargo del 23-11-2026): la glosa del enlace (`glosa=…`) que no está en la
  // página que se pintó se busca en la suya (/bandeja-glosas/ubicacion, con los
  // mismos filtros de la lista) y la lista va allá. Una sola vez por glosa, para no
  // dar vueltas. Si no está en esta lista, se dice, y su ficha sigue abierta.
  var buscadaEnSuPagina = null;
  function buscarLaElegida(cont, caja) {
    var id = String(elegida);
    if (buscadaEnSuPagina === id) return;
    buscadaEnSuPagina = id;
    var ruta = rutaDeLaLista(30, filtros.pagina).replace('/bandeja-glosas?', '/bandeja-glosas/ubicacion?glosa=' + encodeURIComponent(id) + '&');
    api(ruta)
      .then(function (u) {
        if (String(elegida) !== id) return; // ya abrió otra
        if (u.pagina > 0 && u.pagina !== filtros.pagina) {
          filtros.pagina = u.pagina;
          restaurarFila = true;
          fijarDireccion();
          cargarLista(cont);
        } else if (u.pagina === 0 && caja.isConnected) {
          var aviso = document.createElement('div');
          aviso.className = 'bj-no-esta';
          aviso.setAttribute('role', 'status');
          aviso.textContent = 'La glosa #' + id + ' no está en «' + pestanaDe(filtros.pestana).t + '» con estos filtros. Su ficha sigue abierta a la derecha.';
          caja.insertBefore(aviso, caja.firstChild);
        }
      })
      .catch(function () {}); // sin la ubicación, la lista queda como estaba
  }

  // T2.6 (encargo del 23-11-2026): las flechas mueven el foco de fila en fila,
  // Inicio y Fin van a la primera y a la última, y Enter (lo de siempre en un
  // enlace) o la barra espaciadora abren la ficha. El lector de pantalla oye en qué
  // fila va (aria-activedescendant). Tab no se toca, y la fila sigue siendo un
  // enlace (el clic del medio y «copiar enlace» dependen de eso).
  function teclaEnLaLista(cont, caja, e) {
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    var filas = Array.prototype.slice.call(caja.querySelectorAll('.bj-fila'));
    var i = filas.indexOf(document.activeElement);
    if (i < 0) return;
    var destino = null;
    if (e.key === 'ArrowDown') destino = filas[Math.min(i + 1, filas.length - 1)];
    else if (e.key === 'ArrowUp') destino = filas[Math.max(i - 1, 0)];
    else if (e.key === 'Home') destino = filas[0];
    else if (e.key === 'End') destino = filas[filas.length - 1];
    else if (e.key === ' ' || e.key === 'Spacebar') {
      e.preventDefault();
      elegirFila(cont, caja, filas[i]);
      return;
    } else return;
    e.preventDefault();
    enfocarFila(destino);
    var listbox = caja.querySelector('[role="listbox"]');
    if (listbox) listbox.setAttribute('aria-activedescendant', destino.id);
  }

  // La fila escogida: se marca y se abre su ficha.
  function elegirFila(cont, caja, a) {
    if (!a) return;
    caja.querySelectorAll('.bj-elegida').forEach(function (x) {
      x.classList.remove('bj-elegida');
      x.setAttribute('aria-selected', 'false');
    });
    a.classList.add('bj-elegida');
    a.setAttribute('aria-selected', 'true');
    abrirFicha(cont, a.getAttribute('data-glosa'));
  }
  function enfocarFila(a) {
    try {
      a.focus({ preventScroll: true });
    } catch (e) {}
    a.scrollIntoView({ block: 'nearest' });
  }

  // ── Recorrer la bandeja sin volver a la lista (F3, revisión del 20-11) ──
  // «No hay forma de pasar a la siguiente glosa sin volver a la lista» y «las
  // filas no se pueden recorrer con el teclado». «‹ Anterior» y «Siguiente ›»
  // en la ficha, y las teclas j / k, abren la de abajo o la de arriba; en el
  // borde de la página siguen con la página de al lado.
  function numerosDePagina(actual, total) {
    if (total <= 1) return '';
    var ver = {};
    [1, total, actual - 1, actual, actual + 1].forEach(function (n) {
      if (n >= 1 && n <= total) ver[n] = true;
    });
    var html = '';
    var antes = 0;
    Object.keys(ver)
      .map(Number)
      .sort(function (a, b) {
        return a - b;
      })
      .forEach(function (n) {
        if (antes && n - antes > 1) html += '<span class="bj-pag-hueco" aria-hidden="true">…</span>';
        html +=
          '<button type="button" class="bj-pag-n" data-ir="' + n + '" aria-label="Página ' + n + '"' +
          (n === actual ? ' aria-current="page"' : '') + '>' + n + '</button>';
        antes = n;
      });
    return html;
  }
  // Dónde está la glosa en la lista: «12 de 83», o nada si no está en la página.
  function posicionDe(id) {
    var d = ultimaLista;
    if (!d || !d.items) return null;
    for (var i = 0; i < d.items.length; i++) {
      if (String(d.items[i].id) === String(id)) return { n: (d.pagina - 1) * d.por_pagina + i + 1, total: d.total };
    }
    return null;
  }
  function barraDePaso(id) {
    var pos = posicionDe(id);
    var primera = pos && pos.n <= 1;
    var ultima = pos && pos.n >= pos.total;
    return (
      '<nav class="fx-pasar" aria-label="Pasar de glosa">' +
      '<button type="button" class="btn-secondary btn-sm" data-pasar="-1" title="La glosa anterior de la lista (tecla K)"' +
      (primera ? ' disabled' : '') + '>‹ Anterior</button>' +
      (pos ? '<span class="v2-tenue">' + V2.num(pos.n) + ' de ' + V2.num(pos.total) + '</span>' : '') +
      '<button type="button" class="btn-secondary btn-sm" data-pasar="1" title="La siguiente glosa de la lista (tecla J)"' +
      (ultima ? ' disabled' : '') + '>Siguiente ›</button></nav>'
    );
  }
  function activarPaso(cont) {
    cont.querySelectorAll('#bj-ficha [data-pasar]').forEach(function (b) {
      b.onclick = function () {
        pasar(cont, Number(b.getAttribute('data-pasar')));
      };
    });
  }
  // La barra de la ficha, con la lista que acaba de llegar: la ficha pudo
  // abrirse antes que la lista (un enlace con su glosa, una recarga) y no sabía
  // en qué puesto iba ni si era la primera o la última.
  function actualizarPaso(cont) {
    var barra = cont.querySelector('#bj-ficha .fx-pasar');
    if (!barra || !elegida) return;
    var nueva = document.createElement('div');
    nueva.innerHTML = barraDePaso(elegida);
    barra.parentNode.replaceChild(nueva.firstChild, barra);
    activarPaso(cont);
  }
  function pasar(cont, paso) {
    var caja = cont.querySelector('#bj-lista');
    if (!caja) return;
    var filas = Array.prototype.slice.call(caja.querySelectorAll('.bj-fila'));
    if (!filas.length) return;
    var i = -1;
    filas.forEach(function (a, n) {
      if (a.getAttribute('data-glosa') === String(elegida)) i = n;
    });
    var j = i < 0 ? 0 : i + paso;
    if (j >= 0 && j < filas.length) {
      elegirFila(cont, caja, filas[j]);
      enfocarFila(filas[j]);
      return;
    }
    var d = ultimaLista;
    if (!d) return;
    var paginas = Math.max(1, Math.ceil(d.total / d.por_pagina));
    if (j >= filas.length && d.pagina < paginas) {
      filtros.pagina = d.pagina + 1;
      alPintar = 'primera';
    } else if (j < 0 && d.pagina > 1) {
      filtros.pagina = d.pagina - 1;
      alPintar = 'ultima';
    } else {
      return; // es la primera o la última de todas
    }
    fijarDireccion();
    cargarLista(cont);
  }
  // j / k en la bandeja. No se atrapan mientras se escribe, con una ventana
  // abierta ni con Ctrl, Alt o ⌘ (esos son de los atajos de siempre).
  document.addEventListener('keydown', function (e) {
    var tecla = typeof e.key === 'string' ? e.key.toLowerCase() : '';
    if (tecla !== 'j' && tecla !== 'k') return;
    if (e.ctrlKey || e.metaKey || e.altKey || e.repeat) return;
    if (!/^#\/bandeja(\?|$)/.test(location.hash || '')) return;
    var activo = document.activeElement;
    if (activo && (/^(INPUT|TEXTAREA|SELECT)$/.test(activo.tagName) || activo.isContentEditable)) return;
    if (document.querySelector('.v2-ventana-fondo')) return;
    var cont = document.getElementById('v2-pantalla');
    if (!cont || !cont.querySelector('#bj-lista .bj-fila')) return;
    e.preventDefault();
    pasar(cont, tecla === 'j' ? 1 : -1);
  });

  // Lo buscado no está en la pestaña abierta: se mira en todas y se dice dónde
  // está. 10-11-2026: un paciente con su glosa «Levantada» daba, en «Abiertas»,
  // «Nada con esos filtros. Revise el número de la factura», y la glosa existía.
  function buscarEnTodas(cont, caja) {
    var mio = pedidoLista;
    api(
      '/bandeja-glosas?alcance=' + filtros.alcance + '&vista=todas&pagina=1&por_pagina=5' +
        (filtros.causal ? '&causal=' + filtros.causal : '') +
        (filtros.entidad ? '&entidad=' + encodeURIComponent(filtros.entidad) : '') +
        '&q=' + encodeURIComponent(filtros.q)
    )
      .then(function (d) {
        if (mio !== pedidoLista || !d.total) return; // ya se pidió otra cosa, o no está
        var g = d.items[0];
        var estado = g && g.estado ? String(g.estado).toLowerCase().replace(/_/g, ' ') : '';
        var pista =
          d.total === 1
            ? 'Está en «Todas»: la glosa de la factura <b>' + esc(g.factura || '#' + g.id) + '</b>' + (estado ? ' quedó <b>' + esc(estado) + '</b>.' : '.')
            : 'Hay ' + V2.num(d.total) + ' en «Todas».';
        caja.innerHTML =
          '<div class="v2-panel">' +
          V2.vacio('No está en «' + pestanaDe(filtros.pestana).t + '»', pista) +
          '<p class="bj-en-otra"><button type="button" class="btn-primary btn-sm" id="bj-ver-en-todas">Ver en «Todas»</button></p>' +
          '</div>';
        caja.querySelector('#bj-ver-en-todas').onclick = function () {
          aplicarPestana('todas');
          fijarDireccion();
          pintarPestanas(cont, cifras);
          pintarCalificar(cont);
          cargarLista(cont);
        };
      })
      .catch(function () {});
  }

  // El CSV para Excel: sin el nombre del paciente; un texto que empieza con
  // = + - @ va con apóstrofo para que Excel no lo tome como fórmula.
  function bajarCsv(boton) {
    boton.disabled = true;
    api(rutaDeLaLista(100, 1))
      .then(function (d) {
        function celda(v) {
          var t = String(v === null || v === undefined ? '' : v);
          if (typeof v !== 'number' && /^[=+\-@\t\r]/.test(t)) t = "'" + t;
          return /[";\n\r]/.test(t) ? '"' + t.replace(/"/g, '""') + '"' : t;
        }
        var filas = [['Factura', 'Radicado', 'Entidad', 'NIT', 'Código', 'Servicio', 'Valor glosado', 'Días hábiles que quedan', 'Escrito']];
        d.items.forEach(function (g) {
          filas.push([
            g.factura, g.radicado || g.consecutivo_dgh || '', g.entidad, g.nit || '', g.codigo || '',
            [g.cups, g.servicio].filter(Boolean).join(' · '), Math.round(g.valor_objetado || 0),
            g.dias === null || g.dias === undefined ? '' : g.dias, (VEREDICTO[g.veredicto] || VEREDICTO.SIN_CALIFICAR).texto,
          ]);
        });
        var texto = '﻿' + filas.map(function (f) { return f.map(celda).join(';'); }).join('\r\n');
        V2.bajar(new Blob([texto], { type: 'text/csv;charset=utf-8' }), 'bandeja_de_glosas_' + V2.hoyISO() + '.csv');
        if (d.total > d.items.length) V2.aviso('Se bajaron las primeras ' + d.items.length + ' de ' + d.total + '. Para todas, use Informes.', 'info');
      })
      .catch(function (e) {
        V2.aviso(e.message, 'error');
      })
      .then(function () {
        boton.disabled = false;
      });
  }

  // ── La ficha ────────────────────────────────────────────────────────
  function abrirFicha(cont, glosaId) {
    var caja = cont.querySelector('#bj-ficha');
    elegida = String(glosaId);
    fijarDireccion();
    caja.innerHTML = '<div class="v2-panel">' + V2.cargando('Abriendo la ficha…') + '</div>';
    api('/bandeja-glosas/' + glosaId)
      .then(function (f) {
        if (String(f.id) !== elegida) return; // ya se escogió otra
        pintarFicha(cont, caja, f);
        // En pantallas angostas la ficha va debajo de la lista: se baja a ella.
        if (window.innerWidth <= 1100) caja.scrollIntoView({ block: 'start', behavior: 'smooth' });
      })
      .catch(function (e) {
        V2.error(caja, e, function () {
          abrirFicha(cont, glosaId);
        });
      });
  }

  function recargar(cont, f) {
    cargarCifras(cont);
    cargarLista(cont);
    abrirFicha(cont, f.id);
  }

  function datoFicha(nombre, valor, nota) {
    return (
      '<div class="fx-dato"><dt>' + esc(nombre) + '</dt><dd>' + (valor === null || valor === undefined || valor === '' ? '<span class="v2-tenue">Sin dato</span>' : valor) +
      (nota ? '<div class="v2-tenue">' + nota + '</div>' : '') + '</dd></div>'
    );
  }

  // Qué botones lleva: los mismos de «Mis glosas» (static/index.html,
  // loadMisGlosas: «Construir botones de acción según estado y rol»).
  function accionesDe(f) {
    var c = f.caso;
    var editor = V2.puedeEditar();
    var coord = V2.esCoordinacion();
    var tieneEscrito = !!(f.escrito && f.escrito.parrafos && f.escrito.parrafos.length);
    var respondida = (c.estado || '').toUpperCase() === 'RESPONDIDA' || (c.workflow_state || '').toUpperCase() === 'RESPONDIDA';
    var wf = (c.workflow_state || '').toUpperCase();
    var principales = [];
    var mas = [];
    // PN-80: un borrador del piloto automático se libera o se devuelve. Lo
    // libera una persona: la máquina nunca lo deja respondido sola. Sin
    // escrito en la glosa (lo detuvo el corte del OCR) no hay qué liberar: el
    // motor dice si se puede, con la regla de liberar() (`piloto.se_puede_liberar`).
    // «Liberar» hace lo de «Marcar respondida», que desde este estado no pasa
    // (workflow_service no tiene esa transición).
    var borrador = wf === BORRADOR_DEL_PILOTO;
    var liberable = editor && borrador && !!(f.piloto && f.piloto.se_puede_liberar);
    if (liberable) principales.push({ k: 'liberar', t: 'Liberar: queda respondida', ico: 'ok', primario: true });
    if (editor && borrador) principales.push({ k: 'devolver', t: 'Devolver a revisión', ico: 'izquierda' });
    if (editor) {
      principales.push({ k: 'responder', t: respondida || tieneEscrito ? 'Abrir en Analizar' : 'Responder en Analizar', ico: 'analizar', primario: !liberable });
    }
    if (tieneEscrito) principales.push({ k: 'pdf', t: 'PDF radicable', ico: 'pdf' });
    if (editor && tieneEscrito && !respondida && !borrador) principales.push({ k: 'respondida', t: 'Marcar respondida', ico: 'ok' });
    if (editor) principales.push({ k: 'radicada', t: 'Marcar radicada', ico: 'enviar' });
    if (tieneEscrito) mas.push({ k: 'copiar', t: 'Copiar el escrito', ico: 'copiar' });
    if (editor && wf === 'BORRADOR') mas.push({ k: 'wf:EN_REVISION', t: 'Enviar a revisión', ico: 'enviar' });
    if (coord && wf === 'EN_REVISION') {
      mas.push({ k: 'wf:APROBADA', t: 'Aprobar', ico: 'ok' });
      mas.push({ k: 'wf:BORRADOR', t: 'Devolver a borrador', ico: 'izquierda' });
    }
    if (editor && (f.valores.aceptado || 0) > 0) mas.push({ k: 'nota', t: c.numero_nota_credito ? 'Editar la nota crédito' : 'Agregar la nota crédito', ico: 'nota' });
    mas.push({ k: 'conciliacion', t: 'Mesa de conciliación ↗', ico: 'conciliaciones' });
    if (coord) {
      // T3.4 (encargo del 23-11-2026): van juntas, debajo del rótulo «Zona delicada».
      mas.push({ k: 'reasignar', t: 'Reasignar', ico: 'usuario', delicada: true });
      mas.push({ k: 'eliminar', t: 'Eliminar (a la papelera)', ico: 'papelera', peligro: true, delicada: true });
    }
    // 24-11-2026: el GI llega después de radicar (lo da el gestor). 25-11-2026
    // (tarea 50): radicada ante la entidad es RADICADA_EN_EPS, la del robot y la de
    // «Marcar radicada». «RADICADA» es el estado con que nace toda glosa: el botón
    // salía en las recién recibidas.
    if (editor && wf === 'RADICADA_EN_EPS') principales.push({ k: 'carpeta-gi', t: 'Carpeta del GI', ico: 'descargar' });
    return { principales: principales, mas: mas };
  }

  // P-236, punto 4 (PN-79; Yesid, 23-11-2026: «Explicarla (Recomendado)»). La
  // revisión del 20-11 (F-14): la «Confianza 82 % · alto» salía sin decir de qué
  // está hecha ni para qué sirve. Las siete piezas y sus pesos son los de
  // `app/services/confidence_scorer.calcular_confianza`; los niveles, los del
  // código (alto desde 0,70; medio desde 0,50) y el techo de 0,69 con el escrito
  // NO LISTO (`bajar_por_bloqueo`).
  var QUE_ES_LA_CONFIANZA =
    '<details class="fx-que-es"><summary>¿Qué es?</summary><div>' +
    '<p>Es la confianza del motor en el escrito, de 0 a 100. Se arma con siete piezas:</p><ul>' +
    '<li>la cláusula del contrato vigente con la entidad (20);</li>' +
    '<li>las normas y las citas legales verificadas (20);</li>' +
    '<li>un precedente: una glosa parecida ya levantada (15);</li>' +
    '<li>la calidad del escrito (15);</li>' +
    '<li>los soportes adjuntados (10);</li>' +
    '<li>los datos verificados contra la base, sin diferencias (10);</li>' +
    '<li>los valores numéricos consistentes (10).</li></ul>' +
    '<p>Alto, desde 70; medio, de 50 a 69; bajo, menos de 50. Si el motor no deja radicar el escrito, no pasa de 69.</p>' +
    '<p><b>Sirve para priorizar la revisión, no para decidir si se radica:</b> eso lo dice «Listo / No listo».</p>' +
    '</div></details>';

  function pintarFicha(cont, caja, f) {
    var c = f.caso, v = f.valores, ver = f.veredicto;
    var verd = VEREDICTO[ver.estado] || VEREDICTO.SIN_CALIFICAR;
    var acc = accionesDe(f);

    // La banda del veredicto: lo primero que se lee de la glosa.
    var detalle = '';
    if (ver.estado === 'NO_LISTO') {
      detalle = ver.motivos.length
        ? '<ul class="fx-motivos">' + ver.motivos.map(function (m) { return '<li>' + icono('no') + '<span>' + esc(typeof m === 'string' ? m : m.texto || JSON.stringify(m)) + '</span></li>'; }).join('') + '</ul>'
        : '<p>El motor no guardó el motivo: ábrala en Analizar para verlo.</p>';
    } else if (ver.estado === 'LISTO') {
      detalle = '<p>El motor calificó el escrito y no le ve bloqueo para radicar.</p>';
    } else if (ver.estado === 'ESCRITO_CAMBIO') {
      detalle = '<p>El escrito se editó después de que el motor lo calificó (' +
        esc(VEREDICTO[ver.veredicto_anterior] ? VEREDICTO[ver.veredicto_anterior].texto.toLowerCase() : 'sin dato') + '). Vuelva a analizarlo para saber si está listo.</p>';
    } else {
      detalle = '<p>' + (f.escrito.parrafos.length
        ? 'El escrito de esta glosa no tiene veredicto guardado. Ábrala en Analizar para saberlo, o califique las de esta clase en lote, sin IA, en la pestaña «Sin calificar».'
        : 'Todavía no tiene escrito. Ábrala en Analizar para que el motor lo escriba.') + '</p>';
    }
    if (ver.origen === 'LOTE_SIN_IA' && (ver.estado === 'LISTO' || ver.estado === 'NO_LISTO')) {
      detalle += '<p class="fx-origen">' + icono('alerta') + 'Calificado en lote, sin IA, con el escrito guardado: se revisaron sus marcas y sus citas de normas, ' +
        'no los folios contra los PDF. Para el veredicto completo, ábrala en Analizar.</p>';
    }
    // 23-11-2026 (PN-82): la glosa del libro se califica con lo de sus conceptos.
    if (ver.origen === 'CONCEPTOS' && (ver.estado === 'LISTO' || ver.estado === 'NO_LISTO')) {
      detalle += '<p class="fx-origen">' + icono('capas') + 'Es lo que dicen sus conceptos, cada uno con lo último que se respondió en Analizar: ' +
        'la glosa queda lista solo cuando todos lo están.</p>';
    }
    if (ver.faltan && ver.faltan.length) {
      detalle += '<p class="fx-faltan-t">Antes de radicar, complete:</p><ul class="fx-faltan">' +
        ver.faltan.map(function (m) { return '<li>' + esc(typeof m === 'string' ? m : m.texto || JSON.stringify(m)) + '</li>'; }).join('') + '</ul>';
    }

    var conceptos = f.conceptos
      .map(function (k) {
        return (
          '<div class="fx-concepto"><div class="fx-concepto-cab">' + (k.codigo ? '<span class="v2-codigo">' + esc(k.codigo) + '</span>' : '') +
          '<b>' + esc(k.nombre || 'Causal sin nombre en el catálogo') + '</b><span class="v2-plata">' + V2.cop(k.valor_objetado) + '</span></div>' +
          // F2 (02-12-2026): el sello de la evidencia de su escrito. No va en el papel.
          selloDelConcepto(k.sello) +
          ((k.cups || k.servicio) ? '<div class="fx-cups">' + icono('preauditoria') + '<span><b class="v2-mono">' + esc(k.cups || '') + '</b>' + (k.cups && k.servicio ? ' · ' : '') + esc(k.servicio || '') + '</span></div>' : '') +
          (k.motivo_entidad ? '<blockquote class="fx-cita">«' + esc(k.motivo_entidad) + '»</blockquote>' : '<p class="v2-tenue">La entidad no escribió un motivo para este concepto.</p>') +
          '</div>'
        );
      })
      .join('');

    var paciente = c.paciente && !sinDato(c.paciente) ? esc(c.paciente) : '';
    caja.innerHTML =
      '<article class="v2-panel fx">' +
      // F3: pasar a la glosa anterior o a la siguiente sin volver a la lista.
      barraDePaso(f.id) +
      // Cabeza
      '<header class="fx-cabeza"><div><div class="fx-factura">' + esc(c.factura || 'Sin factura') + '</div>' +
      '<div class="fx-chips">' + (c.radicado ? '<span class="v2-codigo">Rad. ' + esc(c.radicado) + '</span>' : '') +
      (c.consecutivo_dgh ? '<span class="v2-codigo">DGH ' + esc(c.consecutivo_dgh) + '</span>' : '') +
      '<span class="v2-tenue">Glosa #' + f.id + (c.etapa ? ' · ' + esc(c.etapa.toLowerCase()) : '') + (c.estado ? ' · ' + esc(c.estado.toLowerCase()) : '') + '</span></div></div>' +
      '<div class="fx-vence">' + plazo(c.dias) + venceDeLaFicha(c) + '</div></header>' +
      // Banda del veredicto
      // F1 (02-12-2026): los cinco plazos de la factura. Vacío si el reloj está apagado.
      '<div id="fx-reloj"></div>' +
      '<section class="fx-banda fx-banda-' + verd.tono + '" aria-label="Lo que dice el motor del escrito">' +
      '<div class="fx-banda-cab">' + icono(verd.ico) + '<h2>' + esc(verd.texto) + '</h2>' +
      (ver.confianza !== null && ver.confianza !== undefined
        ? '<div class="fx-confianza">Confianza ' + Math.round(ver.confianza) + ' %' + (ver.confianza_nivel ? ' · ' + esc(ver.confianza_nivel) : '') + QUE_ES_LA_CONFIANZA + '</div>'
        : '') +
      '</div>' + detalle + loQueDecidioElPiloto(f.piloto) +
      (ver.calificado_en ? '<p class="fx-banda-pie">Calificado por el motor el ' + esc(V2.fechaHora(ver.calificado_en)) + '</p>' : '') + '</section>' +
      // Acciones
      '<div class="fx-acciones" role="toolbar" aria-label="Acciones de la glosa">' +
      acc.principales.map(function (a) {
        return '<button type="button" class="' + (a.primario ? 'btn-primary' : 'btn-secondary') + ' btn-sm" data-accion="' + a.k + '">' + icono(a.ico) + esc(a.t) + '</button>';
      }).join('') +
      (acc.mas.length
        ? '<div class="fx-mas"><button type="button" class="btn-secondary btn-sm fx-mas-btn" id="fx-mas-btn" aria-haspopup="menu" aria-expanded="false" ' +
          'aria-label="Más acciones" title="Más acciones">' + icono('mas_opciones') + '</button>' +
          '<div class="fx-menu oculto" role="menu" id="fx-menu">' +
          acc.mas.map(function (a, i) {
            // T3.4: antes de la primera delicada, el separador con su rótulo.
            var zona = a.delicada && !(i > 0 && acc.mas[i - 1].delicada)
              ? '<div class="fx-menu-zona" role="separator" aria-label="Zona delicada">Zona delicada</div>'
              : '';
            return zona + '<button type="button" role="menuitem" class="fx-menu-item' + (a.peligro ? ' fx-peligro' : '') + '" data-accion="' + a.k + '">' + icono(a.ico) + esc(a.t) + '</button>';
          }).join('') + '</div></div>'
        : '') +
      '</div>' +
      // El caso
      '<section class="fx-sec"><h3>El caso</h3><dl class="fx-datos">' +
      '<div id="fx-paciente-dato">' +
      datoFicha(
        'Paciente',
        paciente || (c.paciente_completo ? '<span class="v2-tenue">Buscándolo en la factura…</span>' : ''),
        c.paciente_completo && paciente
          ? '<button type="button" class="v2-btn-fila" id="fx-documento">' + icono('ojo') + 'Ver el documento (RIPS)</button><span id="fx-doc"></span>'
          : paciente || !c.paciente_completo ? 'Solo lo ve su gestor y coordinación.' : ''
      ) + '</div>' +
      datoFicha('Entidad', esc(c.entidad), c.nit ? 'NIT ' + esc(c.nit) : '') +
      datoFicha('Responsable', esc(c.responsable || 'Sin asignar')) +
      datoFicha('Fecha de la glosa', c.fecha_glosa ? V2.fechaDia(c.fecha_glosa) : '', c.fuente_fecha_glosa ? esc(c.fuente_fecha_glosa) : '') +
      datoFicha('Radicación de la factura', c.fecha_radicacion_factura ? V2.fechaDia(c.fecha_radicacion_factura) : '') +
      datoFicha(
        'Código de respuesta',
        c.codigo_respuesta
          ? '<span class="v2-codigo">' + esc(c.codigo_respuesta) + '</span>'
          : '<span class="v2-tenue">Sin código todavía</span>',
        c.codigo_respuesta
          ? esc(c.codigo_respuesta_significado || '') + (c.codigo_respuesta_fuente ? ' · ' + esc(c.codigo_respuesta_fuente) : '')
          : 'Lo pone el motor al escribir la respuesta en Analizar glosa («Abrir en Analizar»), según lo que se responda.'
      ) +
      '</dl></section>' +
      // F3 (02-12-2026): lo que exige la entidad, con el archivo de cada dato.
      '<section class="fx-sec fx-pagador" id="fx-pagador" aria-label="Lo que exige la entidad">' +
      '<h3>Lo que exige la entidad</h3>' + V2.cargando('Leyendo la ficha de la entidad…') + '</section>' +
      // Los valores
      '<section class="fx-sec"><h3>Los valores</h3><div class="fx-tiles">' +
      '<div class="fx-tile"><span>Facturado</span><b class="v2-plata">' + (v.facturado !== null && v.facturado !== undefined ? V2.cop(v.facturado) : 'Sin dato') + '</b>' +
      '<small>' + esc(v.fuente_facturado || 'La hoja de recepción no lo trajo; no se supone.') + '</small></div>' +
      '<div class="fx-tile fx-tile-rojo"><span>Glosado</span><b class="v2-plata">' + V2.cop(v.objetado) + '</b><small>En disputa: ' + V2.cop(v.en_disputa) + '</small></div>' +
      '<div class="fx-tile fx-tile-verde"><span>Aceptado</span><b class="v2-plata">' + V2.cop(v.aceptado) + '</b>' +
      '<small>' + (v.recuperado ? 'Recuperado: ' + V2.cop(v.recuperado) : c.numero_nota_credito ? 'Nota crédito ' + esc(c.numero_nota_credito) : '&nbsp;') + '</small></div>' +
      '</div></section>' +
      // Lo que glosa la entidad
      '<section class="fx-sec"><h3>Lo que glosa la entidad</h3>' + (conceptos || '<p class="v2-tenue">Sin conceptos.</p>') + '</section>' +
      // Los soportes que necesita
      '<section class="fx-sec"><h3>Los soportes que necesita esta glosa</h3><div id="fx-citas-faltan"></div>' +
      '<div id="fx-soportes">' + V2.cargando('Buscando los PDF radicados de la factura…') + '</div></section>' +
      // El escrito
      '<section class="fx-sec"><div class="fx-sec-cab"><h3>El escrito</h3>' +
      (f.escrito.parrafos.length ? '<span><button type="button" class="v2-btn-fila" data-accion="copiar">' + icono('copiar') + 'Copiar</button> ' +
        '<button type="button" class="v2-btn-fila" data-accion="pdf">' + icono('pdf') + 'PDF</button></span>' : '') + '</div>' +
      (f.escrito.normas.length ? '<div class="fx-normas">' + f.escrito.normas.map(function (n) { return '<span class="fx-norma">' + esc(n) + '</span>'; }).join('') + '</div>' : '') +
      // Yesid, 29-10-2026: «no es lo mismo decir segun ley se anexa soporte a
      // decir segun el folio x de la pagina x el servicio x fue realizado por
      // el doct@r x». En tarifas y cobertura no aplica (es del contrato).
      // 03-11-2026 (HUS0000569920): lo guardado es el letrero «GLOSA REQUIERE
      // SOPORTES», no un escrito: se dice eso, no que el escrito no da la prueba.
      (f.escrito.pendiente
        ? '<div class="fx-sin-prueba" role="note">' + icono('alerta') + '<div><b>' + esc(f.escrito.pendiente) + '</b>' +
          (V2.puedeEditar() ? '<div><button type="button" class="btn-secondary btn-sm" data-accion="responder">' + icono('analizar') + 'Escribirlo en Analizar</button></div>' : '') +
          '</div></div>'
        : '') +
      (f.escrito.prueba && f.escrito.prueba.aplica && f.escrito.prueba.cita === false
        ? '<div class="fx-sin-prueba" role="note">' + icono('alerta') + '<div><b>Este escrito no dice dónde está la prueba.</b> ' +
          'No da el folio ni la página del soporte, ni el servicio y quien lo hizo. Con los PDF radicados, el motor lo escribe así: ' +
          '«según la epicrisis, folio 3, el servicio … lo realizó el Dr. …». Pesa más ante la entidad.' +
          (V2.puedeEditar() ? '<div><button type="button" class="btn-secondary btn-sm" data-accion="responder">' + icono('analizar') + 'Volver a escribirlo en Analizar</button></div>' : '') +
          '</div></div>'
        : '') +
      // 30-10-2026, Yesid: «"El escrito" aparece vacío: muestra el escrito
      // guardado». El marco salía vacío cuando el escrito de la glosa no
      // tenía texto: ahora el motor manda el guardado (el de la glosa, o el de
      // sus conceptos, o su última versión) y lo dice. Va con su formato, en
      // el marco: en párrafos de texto la tabla de arriba quedaba partida
      // renglón por renglón («se daño el escrito vea comos sale todo feo»).
      (f.escrito.parrafos.length
        ? (f.escrito.fuente ? '<p class="fx-escrito-fuente">' + icono('alerta') + 'La glosa no tenía el escrito a la mano: este es el de ' + esc(f.escrito.fuente) + '.</p>' : '') +
          '<iframe class="v2-escrito" id="fx-escrito" title="El escrito de respuesta" sandbox="allow-same-origin"></iframe>'
        : V2.vacio('Todavía no hay escrito', 'Use «Responder en Analizar» para que el motor lo arme.')) +
      '</section>' +
      (V2.puedeEditar()
        ? '<section class="fx-sec"><h3>Lo que ya se le envió a la entidad (Z:)</h3><div id="fx-enviadas">' +
          '<button type="button" class="v2-btn-fila" id="fx-buscar-enviadas">' + icono('buscar') + 'Buscar lo ya enviado</button></div></section>'
        : '') +
      '</article>';

    var marcoEscrito = caja.querySelector('#fx-escrito');
    if (marcoEscrito) {
      // Sin «allow-scripts»: lo que traiga el escrito no corre. Con
      // «allow-same-origin» la ficha puede medirlo y darle su alto.
      marcoEscrito.onload = function () {
        try {
          var alto = marcoEscrito.contentDocument.documentElement.scrollHeight;
          marcoEscrito.style.height = Math.min(Math.max(alto + 4, 420), 900) + 'px';
        } catch (e) {}
      };
      marcoEscrito.srcdoc =
        '<!DOCTYPE html><html lang="es" translate="no"><head><meta charset="utf-8"><meta name="google" content="notranslate">' +
        '<style>body{font-family:Arial,Helvetica,sans-serif;font-size:13px;line-height:1.55;color:#131b2e;background:#fff;margin:16px}</style></head><body>' +
        f.escrito.html + '</body></html>';
    }
    V2.pintarIconos(caja);
    activarAcciones(cont, caja, f);
    activarPaso(cont);
    var botonDoc = caja.querySelector('#fx-documento');
    if (botonDoc) {
      botonDoc.onclick = function () {
        botonDoc.disabled = true;
        var salida = caja.querySelector('#fx-doc');
        api('/bandeja-glosas/' + f.id + '/documento')
          .then(function (d) {
            botonDoc.remove();
            salida.innerHTML = d.documento
              ? '<b>' + esc(d.documento) + '</b> <span class="v2-tenue">(últimos 4 dígitos; del RIPS ' + esc(d.fuente || '') + ')</span>'
              : '<span class="v2-tenue">' + esc(d.problema || 'Sin dato') + '</span>';
          })
          .catch(function (e) {
            botonDoc.disabled = false;
            salida.innerHTML = '<span class="v2-tenue">' + esc(e.message) + '</span>';
          });
      };
    }
    // La hoja de recepción no trae el nombre del paciente (sale «N/A»): se lee
    // de la factura (FEV) del servidor de facturación electrónica o de la
    // radicada, y queda guardado en la glosa (Yesid, 29-10 y 03-11:
    // «el nombre del paciente y el servicio sigue sin traerlos»).
    if (!paciente && c.paciente_completo) buscarPaciente(caja, f);
    var botonEnv = caja.querySelector('#fx-buscar-enviadas');
    if (botonEnv) botonEnv.onclick = function () { buscarEnviadas(caja, f); };
    pintarCitasQueFaltan(caja, f);
    cargarSoportes(caja, f);
    cargarReloj(caja, f);
    cargarFichaDelPagador(caja, f);
  }

  function buscarPaciente(caja, f) {
    var dato = caja.querySelector('#fx-paciente-dato');
    api('/bandeja-glosas/' + f.id + '/paciente')
      .then(function (d) {
        if (!dato.isConnected) return;
        if (d.nombre) {
          dato.innerHTML = datoFicha(
            'Paciente',
            esc(d.nombre),
            (d.documentos && d.documentos.length ? '<b>' + esc(d.documentos.join(', ')) + '</b> · ' : '') +
              'leído de la factura ' + esc(d.fuente || '') + (d.guardado ? ', y guardado en la glosa' : '')
          );
          f.caso.paciente = d.nombre;
          // Y en la lista de la izquierda, sin recargarla.
          var enLista = document.querySelector('.bj-fila[data-glosa="' + f.id + '"] .bj-paciente');
          if (enLista) {
            enLista.textContent = d.nombre;
            enLista.title = d.nombre;
            enLista.classList.remove('v2-tenue');
          }
        } else {
          dato.innerHTML = datoFicha('Paciente', '', esc(d.problema || 'La factura no lo trae.'));
        }
      })
      .catch(function (e) {
        if (dato.isConnected) dato.innerHTML = datoFicha('Paciente', '', esc(e.message));
      });
  }

  // ── Las acciones ────────────────────────────────────────────────────
  var cerrarFuera = null; // T3.3: el único oyente de «clic afuera» del menú
  function activarAcciones(cont, caja, f) {
    var menu = caja.querySelector('#fx-menu');
    var botonMas = caja.querySelector('#fx-mas-btn');
    function cerrarMenu() {
      if (!menu) return;
      menu.classList.add('oculto');
      botonMas.setAttribute('aria-expanded', 'false');
    }
    if (botonMas) {
      botonMas.onclick = function (e) {
        e.stopPropagation();
        var abierto = !menu.classList.contains('oculto');
        menu.classList.toggle('oculto', abierto);
        botonMas.setAttribute('aria-expanded', String(!abierto));
        if (!abierto) {
          var primero = menu.querySelector('button');
          if (primero) primero.focus();
        }
      };
      // T3.3 (encargo del 23-11-2026): un solo oyente de «clic afuera» en el
      // documento. Antes cada ficha dejaba el suyo, y al recorrer 40 glosas con J y
      // K quedaban 40 vivos hasta el siguiente clic. El de la ficha anterior se quita
      // antes de poner el de esta.
      if (cerrarFuera) document.removeEventListener('click', cerrarFuera);
      cerrarFuera = function (e) {
        if (!caja.contains(botonMas)) {
          document.removeEventListener('click', cerrarFuera);
          cerrarFuera = null;
          return;
        }
        if (!menu.contains(e.target)) cerrarMenu();
      };
      document.addEventListener('click', cerrarFuera);
      menu.addEventListener('keydown', function (e) {
        if (e.key === 'Escape') {
          cerrarMenu();
          botonMas.focus();
        }
      });
    }
    caja.querySelectorAll('[data-accion]').forEach(function (b) {
      b.onclick = function () {
        cerrarMenu();
        hacer(cont, b, f, b.getAttribute('data-accion'));
      };
    });
  }

  // La pregunta antes de bajar el PDF de un escrito NO LISTO (P-210), con hasta tres
  // motivos; "" si el escrito no está NO LISTO. Las mismas palabras de «Analizar
  // glosa» (static/index.html, imprimirDictamen).
  function mensajeDelPdfNoListo(ver) {
    if (!ver || ver.estado !== 'NO_LISTO') return '';
    var motivos = (ver.motivos || [])
      .map(function (m) {
        return typeof m === 'string' ? m : (m && m.texto) || '';
      })
      .filter(Boolean)
      .slice(0, 3);
    return (
      'Este escrito está NO LISTO PARA RADICAR' +
      (motivos.length ? ':\n• ' + motivos.join('\n• ') : '.') +
      '\n\nEl PDF le sirve para revisarlo, no para radicarlo. ¿Bajarlo de todas formas?'
    );
  }

  function hacer(cont, boton, f, k) {
    var c = f.caso;
    if (k === 'responder') {
      V2.ir('#/analizar?responder=' + encodeURIComponent(f.id));
    } else if (k === 'pdf') {
      bajarElPdf(f, boton);
    } else if (k === 'copiar') {
      try {
        navigator.clipboard.writeText(f.escrito.texto || '').then(
          function () {
            V2.aviso('Escrito copiado.', 'ok');
          },
          function () {
            V2.aviso('El navegador no dejó copiar: seleccione el texto del escrito.', 'error');
          }
        );
      } catch (e) {
        V2.aviso('El navegador no dejó copiar: seleccione el texto del escrito.', 'error');
      }
    } else if (k === 'respondida') {
      marcarRespondida(cont, f);
    } else if (k === 'liberar') {
      liberarBorrador(cont, f);
    } else if (k === 'devolver') {
      devolverBorrador(cont, f);
    } else if (k === 'radicada') {
      marcarRadicada(cont, f);
    } else if (k === 'carpeta-gi') {
      carpetaDelGI(cont, f);
    } else if (k.indexOf('wf:') === 0) {
      cambiarFlujo(cont, f, k.slice(3), boton.textContent.trim());
    } else if (k === 'nota') {
      notaCredito(cont, f);
    } else if (k === 'conciliacion') {
      // PN-48 (19-11-2026): Conciliaciones llega con la entidad de la glosa.
      V2.ir('#/conciliacion' + (c && c.entidad ? '?entidad=' + encodeURIComponent(c.entidad) : ''));
    } else if (k === 'reasignar') {
      reasignar(cont, f);
    } else if (k === 'eliminar') {
      eliminar(cont, f);
    }
  }

  // El PDF radicable de la glosa: el botón de la ficha y el de «Marcar radicada»
  // por correo. P-210 (Yesid, 13-11-2026: «Dejarlo así»), también aquí (25-11-2026,
  // HUS0000577566): el PDF de un escrito NO LISTO pregunta antes de bajarse y avisa
  // que es para revisar, como en «Analizar glosa». La Bandeja lo bajaba sin decir
  // nada, con la firma del hospital.
  // `nombre`: el del adjunto del correo (P-160, «HUS….pdf»), si se baja para eso.
  function bajarElPdf(f, boton, nombre) {
    var noListo = mensajeDelPdfNoListo(f.veredicto);
    if (noListo && !window.confirm(noListo)) return;
    if (boton) boton.disabled = true;
    api('/glosas/' + f.id + '/dictamen.pdf', { blob: true })
      .then(function (r) {
        V2.bajar(r.blob, nombre || r.nombre || 'RESPUESTA_' + (f.caso.factura || f.id) + '.pdf');
        if (noListo) {
          V2.aviso('PDF descargado. Es para revisarlo: el escrito está NO LISTO PARA RADICAR. Arréglelo antes de radicar.', 'aviso', 12000);
        }
      })
      .catch(function (e) {
        V2.aviso(e.message, 'error');
      })
      .then(function () {
        if (boton) boton.disabled = false;
      });
  }

  function formulario(titulo, cuerpo, textoBoton, enviar, peligro) {
    var v = V2.ventana(
      titulo,
      '<form class="fx-form">' + cuerpo + '<div class="v2-error oculto" role="alert"></div>' +
        '<div class="v2-ventana-pie"><button type="button" class="btn-secondary" data-cancelar>Cancelar</button>' +
        '<button type="submit" class="' + (peligro ? 'btn-peligro' : 'btn-primary') + '">' + esc(textoBoton) + '</button></div></form>'
    );
    // Las ventanas de la Bandeja, con su misma letra (PN-71).
    var caja = v.cuerpo.closest('.v2-ventana');
    if (caja) caja.classList.add('bj-letra');
    var form = v.cuerpo.querySelector('form');
    // La caja del error es la del final (role="alert"): un aviso del cuerpo
    // con la misma clase, como el «No listo» de «Marcar respondida», no se
    // esconde al enviar ni se llena con el error.
    var err = form.querySelector('.v2-error[role="alert"]');
    form.querySelector('[data-cancelar]').onclick = v.cerrar;
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      err.classList.add('oculto');
      var boton = form.querySelector('[type="submit"]');
      boton.disabled = true;
      Promise.resolve()
        .then(function () {
          return enviar(form);
        })
        .then(function () {
          v.cerrar();
        })
        .catch(function (ex) {
          err.textContent = (ex && ex.message) || String(ex);
          err.classList.remove('oculto');
        })
        .then(function () {
          boton.disabled = false;
        });
    });
    return v;
  }

  function loQueDecidioElPiloto(p) {
    if (!p) return '';
    if (p.detenida_por_ocr) {
      return (
        '<p class="fx-piloto fx-piloto-ocr"><b>La detuvo el corte del OCR:</b> los soportes no se leyeron completos. ' +
        (p.se_puede_liberar
          ? 'El escrito que se ve es el que tenía de antes: si sirve, «Liberar»; si no, contéstela en Analizar o devuélvala a revisión.'
          : 'No tiene escrito: contéstela en Analizar o devuélvala a revisión.') +
        '</p>'
      );
    }
    var datos = [];
    if (p.confianza !== null && p.confianza !== undefined) datos.push('confianza ' + Math.round(p.confianza * 100) + ' %');
    if (p.riesgo) datos.push('riesgo ' + esc(p.riesgo.toLowerCase()));
    if (p.modelo) datos.push('escrito con ' + esc(p.modelo));
    return (
      '<p class="fx-piloto"><b>El piloto automático la dejó para aprobar.</b> ' +
      (p.regla ? esc(p.regla) + ' ' : '') + (datos.length ? '(' + datos.join(' · ') + ')' : '') +
      (p.se_puede_liberar
        ? ' Revise el escrito: si está bien, «Liberar»; si no, «Devolver a revisión».'
        : ' La glosa no tiene escrito guardado: contéstela en Analizar o devuélvala a revisión.') +
      '</p>'
    );
  }

  function liberarBorrador(cont, f) {
    formulario(
      'Liberar el borrador',
      '<p>La glosa de la factura <b>' + esc(f.caso.factura || f.id) + '</b> queda <b>respondida</b>, a su nombre, con el escrito que dejó el piloto automático. Queda en la bitácora del piloto y en «Registro de actividad».</p>',
      'Liberar',
      function () {
        return api('/autopilot/liberar/' + f.id, { method: 'POST' }).then(function () {
          V2.aviso('Liberada: la glosa quedó respondida.', 'ok');
          if (window.Glosin) Glosin.celebrar('¡Una menos para aprobar!');
          recargar(cont, f);
        });
      }
    );
  }

  function devolverBorrador(cont, f) {
    formulario(
      'Devolver a revisión',
      '<p>La glosa sale de «Para aprobar» sin quedar respondida y vuelve a revisión, para que alguien la conteste a mano.</p>' +
        '<label class="v2-campo">Por qué (opcional)<textarea name="motivo" maxlength="300" placeholder="Por ejemplo: el escrito no cita el contrato."></textarea></label>',
      'Devolver',
      function (form) {
        var motivo = form.motivo.value.trim();
        return api('/autopilot/devolver/' + f.id + (motivo ? '?motivo=' + encodeURIComponent(motivo) : ''), { method: 'POST' }).then(function () {
          V2.aviso('Devuelta a revisión.', 'ok');
          recargar(cont, f);
        });
      }
    );
  }

  function marcarRespondida(cont, f) {
    var ver = f.veredicto;
    var aviso =
      ver.estado === 'NO_LISTO'
        ? '<div class="v2-error"><b>El motor la dejó «No listo».</b> ' + esc((ver.motivos[0] && (ver.motivos[0].texto || ver.motivos[0])) || '') + '</div>'
        : ver.estado === 'ESCRITO_CAMBIO'
        ? '<div class="v2-error">El escrito cambió después de calificarlo: el motor no sabe si está listo.</div>'
        : '';
    formulario(
      'Marcar respondida',
      aviso + '<p>La glosa de la factura <b>' + esc(f.caso.factura || f.id) + '</b> pasa a «Respondidas» en Mis glosas. El escrito ya quedó guardado.</p>' +
        '<label class="v2-campo">Nota (opcional)<input name="nota" maxlength="300"/></label>',
      ver.estado === 'NO_LISTO' ? 'Marcarla respondida igual' : 'Marcar respondida',
      function (form) {
        return api('/workflow/' + f.id + '/transicionar', {
          method: 'POST',
          body: { hacia: 'RESPONDIDA', nota: form.nota.value.trim() || 'Marcada como respondida desde la bandeja (/v2)' },
        }).then(function () {
          V2.aviso('Listo: la glosa quedó respondida.', 'ok');
          recargar(cont, f);
        });
      },
      ver.estado === 'NO_LISTO'
    );
  }

  // PN-69 (Yesid, 20-11-2026, «Pedir el motivo»): sin respuesta en el motor
  // (ni escrito ni la marca de respondida), el botón sigue (PN-04) y pide el
  // porqué, que queda en la auditoría. El motor también lo exige (409): si sabe
  // algo que la ficha no (alguien borró el escrito), el campo sale ahí mismo.
  function marcarRadicada(cont, f) {
    var sinRespuesta = f.caso.con_respuesta === false;
    var oculto = sinRespuesta ? '' : ' hidden';
    // 26-11-2026 (P-160): si la entidad se contesta por correo, la ventana trae el
    // correo listo y pide la evidencia del envío (`pasosDelCorreo`).
    var cr = f.correo_de_respuesta || null;
    // 27-11-2026. Yesid: «no solo fomag quiere que todas las entidades quden como
    // proteger». Donde el robot escribe la respuesta en el portal (hoy FOMAG, en Horus),
    // la ventana lo lanza para esta glosa (`pasosDelRobot`). Donde el motor todavía no la
    // envía solo, `canal.texto` dice por dónde se radica y por qué.
    var canal = f.canal || null;
    var robot = canal && canal.robot ? canal.robot : null;
    if (robot) cr = null;
    // 30-11-2026 (SALUD MIA). Yesid: «enviar correo porque no deja responder por la
    // entidad colocar la opcion en el motor de glosas de envio por correo». La entidad
    // se contesta en su plataforma, y su correo es para cuando la plataforma no deja
    // (`cr.opcional`): la ventana de siempre, con un botón que la cambia a la del correo,
    // y en la del correo otro para volver.
    var siNoDeja = cr && cr.opcional ? cr : null;
    if (siNoDeja && !f.por_correo) cr = null;
    // El archivo que la entidad recibe con lo de la Bandeja (PN-90, PN-91).
    var archivo = robot ? null : archivoDeLaEntidad(canal);
    function pedirElMotivo(form) {
      sinRespuesta = true;
      Array.prototype.forEach.call(form.querySelectorAll('[data-motivo]'), function (x) {
        x.hidden = false;
      });
      form.motivo.focus();
    }
    var v = formulario(
      'Marcar radicada ante la entidad',
      '<div data-motivo' + oculto + '><p class="fx-aviso-motivo"><b>Esta glosa no tiene respuesta en el motor:</b> no hay escrito y no está marcada respondida. Para marcarla radicada, escriba el motivo.</p></div>' +
        (robot
          ? pasosDelRobot(robot, f)
          : cr
          ? '<p><b>' + (cr.opcional ? 'La plataforma no deja responder: la respuesta a ' + esc(cr.entidad) + ' va por correo.' : esc(cr.entidad) + ' se contesta por correo.') + '</b> ' +
            (elMotorEnvia(cr)
              ? 'Escriba el GI: el motor lo puede enviar con el PDF y guardar la evidencia. O cópielo, envíelo usted y adjunte aquí la evidencia del envío.'
              : 'Escriba el GI, copie el correo, envíelo con el PDF de la factura y adjunte aquí la evidencia del envío.') +
            (cr.opcional ? ' <button type="button" class="v2-btn-fila" data-en-la-plataforma>Sí se pudo en la plataforma</button>' : '') +
            // PN-92: el Excel de SANITAS va antes del correo, que lo lleva pegado.
            '</p>' + (archivo ? pasosDelArchivo(archivo) : '') + pasosDelCorreo(cr, f)
          : (canal && canal.texto ? '<p class="fx-canal">' + esc(canal.texto) + '</p>' : '') +
            (siNoDeja
              ? '<p class="fx-canal">' + esc(siNoDeja.entidad) + ' se contesta en ' + esc(siNoDeja.plataforma || 'su plataforma') +
                '. Si la plataforma no deja responder, la respuesta se envía por correo. ' +
                '<button type="button" class="v2-btn-fila" data-por-correo>La plataforma no deja: enviarla por correo</button></p>'
              : '') +
            (archivo ? pasosDelArchivo(archivo) : '') +
            '<p>Deja la constancia: el número que dio la entidad al recibir la respuesta. Queda en la auditoría.</p>' +
            '<label class="v2-campo">N° de radicado de la entidad<input name="numero" required maxlength="50" autocomplete="off"/></label>') +
        '<div class="v2-fila"><label class="v2-campo">Fecha de radicación<input name="fecha" type="date" value="' + V2.hoyISO() + '"/></label></div>' +
        '<div data-motivo' + oculto + '><label class="v2-campo">Motivo (obligatorio)<textarea name="motivo" maxlength="500" placeholder="Por ejemplo: se respondió por fuera del motor, en el portal de la entidad."></textarea></label></div>' +
        '<label class="v2-campo">Observación (opcional)<textarea name="obs" maxlength="2000" placeholder="' +
        (cr ? 'Si la deja vacía, queda «Enviado por correo a …» con la fecha y el asunto.' : 'Canal, archivo de confirmación…') +
        '"></textarea></label>' +
        (cr || robot ? '' : camposDelGI()),
      'Marcar radicada',
      function (form) {
        // Por correo el GI es obligatorio: va en el asunto y es el número de la
        // radicación, porque la entidad no da uno (P-257).
        var gi = datosDelGI(form, !!cr);
        var numero = cr ? gi.consecutivo : form.numero.value.trim();
        if (!numero) {
          if (robot) mostrarElCampo(form.numero);
          throw new Error(robot ? 'Si la radicó usted a mano, escriba el número que dio el portal; si no, oprima «Radicar en ' + robot.nombre + '».' : 'Escriba el número de radicado: es la evidencia.');
        }
        var motivo = form.motivo.value.trim();
        if (sinRespuesta && !motivo) {
          form.motivo.focus();
          throw new Error('Escriba el motivo: la glosa no tiene respuesta en el motor.');
        }
        var obs = form.obs.value.trim();
        if (cr && !obs) {
          obs = (cr.opcional ? 'La plataforma no dejó responder. ' : '') +
            'Enviado por correo a ' + cr.entidad + ' el ' + V2.fechaDia(form.fecha.value || V2.hoyISO()) +
            '. Asunto: ' + lasPartesDelCorreo(cr, f, gi.consecutivo).asunto;
        }
        var cuerpo = { numero_radicado: numero, fecha_radicacion: form.fecha.value || null, observacion: obs || null };
        if (sinRespuesta) cuerpo.motivo_sin_respuesta = motivo;
        return api('/glosas/' + f.id + '/marcar-radicada', {
          method: 'POST',
          body: cuerpo,
        }).then(
          function () {
            V2.aviso('Radicación registrada: N° ' + numero + '.', 'ok');
            // Glosín celebra (PN-68).
            if (window.Glosin) Glosin.celebrar('¡Quedó radicada! Una menos.');
            if (!gi) return recargar(cont, f);
            return conElPdfDeLaRespuesta(f, gi, !!(cr && form.con_pdf && form.con_pdf.checked), cr)
              .then(function (gi) {
                return armarCarpetaDelGI(f, gi);
              })
              .then(
              function () {
                recargar(cont, f);
              },
              function (ex) {
                recargar(cont, f);
                throw new Error('La radicación sí quedó registrada, pero la carpeta del GI no se armó: ' + ((ex && ex.message) || ex) + ' Vuelva a intentarlo con «Carpeta del GI».');
              }
            );
          },
          function (ex) {
            if (ex && ex.estado === 409 && !sinRespuesta) pedirElMotivo(form);
            throw ex;
          }
        );
      }
    );
    if (cr) prenderElCorreoParaRadicar(v.cuerpo.querySelector('form'), cr, f);
    if (elMotorEnvia(cr)) prenderElEnvioDelMotor(v.cuerpo.querySelector('form'), cr, f, v, cont);
    if (robot) prenderElRobot(v.cuerpo.querySelector('form'), robot, f, v, cont);
    if (archivo) prenderElArchivo(v.cuerpo.querySelector('form'), f, archivo, v, cont);
    proponerElGiDeHoy(v.cuerpo.querySelector('form'), f, !!cr || !!robot);
    // 30-11-2026 (SALUD MIA): de la ventana de siempre a la del correo, y de vuelta.
    if (siNoDeja) {
      var cambiar = function (porCorreo) {
        v.cerrar();
        var g = {};
        for (var k in f) if (Object.prototype.hasOwnProperty.call(f, k)) g[k] = f[k];
        g.por_correo = porCorreo;
        marcarRadicada(cont, g);
      };
      var aCorreo = v.cuerpo.querySelector('[data-por-correo]');
      if (aCorreo) aCorreo.onclick = function () { cambiar(true); };
      var aPlataforma = v.cuerpo.querySelector('[data-en-la-plataforma]');
      if (aPlataforma) aPlataforma.onclick = function () { cambiar(false); };
    }
  }

  // 30-11-2026 (PN-90 y PN-91). Yesid: «la idea es que todo quede y que lo puedan hacer
  // desde la bandeja», y para SANITAS: «este mismo sistema se podria implementar con
  // sanitas que es por correo y toca reponder el excel que ellos envian». La ventana
  // recibe el archivo de la entidad y el motor lo arma con lo contestado en la Bandeja:
  // - SALUD TOTAL: la notificación («…Detalle.txt») → el RTAGLOSA para su FTP, cada
  //   registro con la versión corta de 500 letras (app/services/salud_total_desde_la_bandeja.py);
  // - SANITAS: su Excel (900006037.xlsx) → el mismo Excel con ACEPTA, NO_ACEPTA y el
  //   escrito entero (app/services/sanitas_desde_la_bandeja.py).
  // Lo que falta contestar no se adivina: la ventana dice qué falta y por qué.
  var ARCHIVO_DE_LA_ENTIDAD = {
    salud_total: {
      titulo: 'El archivo para Salud Total',
      explica: 'Suba la notificación que mandó Salud Total (el «…Detalle.txt»). El motor arma el archivo con lo contestado en la Bandeja: ' +
        'cada registro con la respuesta de su grupo, en 500 letras. La respuesta larga sigue en la Bandeja y en el PDF.',
      etiqueta: 'Notificación de Salud Total (.txt)',
      acepta: '.txt,text/plain',
      campo: 'notificacion',
      ruta: '/salud-total/archivo',
      falta: 'Escoja la notificación de Salud Total (el «…Detalle.txt»).',
      noTrae: 'Esa notificación no trae la factura de esta glosa: revise que sea la de Salud Total para esta factura.',
      sinArchivo: 'Ninguna factura está completa: todavía no hay archivo. Conteste en la Bandeja lo que dice arriba.',
      // 30-11-2026 (PN-90, el robot). Yesid: «pero la idea es que el motor la suba de una vez a
      // filezilla y tome pantallazo» (app/services/salud_total_ftps.py).
      subir: true,
      despues: '«⬆ Subir a Salud Total» lo sube a RESPUESTA_GLOSA, comprueba en el servidor que quedó con su tamaño, deja radicadas las facturas del archivo con el GI de abajo y guarda el pantallazo y el TXT en la carpeta del GI. ' +
        '«🔌 Probar la conexión» solo entra y mira la carpeta: no sube nada. Si prefiere, bájelo y súbalo con FileZilla.',
      bajado: 'Súbalo con FileZilla a RESPUESTA_GLOSA y deje aquí el GI y el archivo.',
      porDefecto: 'RTAGLOSA.txt',
      revisando: 'Revisando la notificación contra la Bandeja…',
    },
    sanitas: {
      titulo: 'El Excel para SANITAS',
      explica: 'Suba el Excel que mandó SANITAS (900006037.xlsx). El motor llena ACEPTA, NO_ACEPTA y OBSERVACIONES_RESPUESTA_GLOSA con lo contestado en la Bandeja: ' +
        'cada renglón con la respuesta de su grupo y el escrito entero. No borra renglones, no cambia valores y no pisa lo que ya esté escrito.',
      etiqueta: 'Excel de SANITAS (.xlsx)',
      acepta: '.xlsx',
      campo: 'excel',
      ruta: '/sanitas/excel',
      falta: 'Escoja el Excel que mandó SANITAS (900006037.xlsx).',
      noTrae: 'Ese Excel no trae la factura de esta glosa: revise que sea el de SANITAS para esta factura.',
      sinArchivo: 'El Excel no se llena todavía: hay renglones sin una respuesta segura. Conteste en la Bandeja lo que dice arriba.',
      // PN-92: si el motor envía el correo, lo llena otra vez y lo pega solo.
      despues: 'Si el motor envía el correo (abajo), lo llena otra vez con la Bandeja y lo pega solo. Si lo envía usted, bájelo y adjúntelo, con el PDF.',
      bajado: 'Adjúntelo al correo de la respuesta a SANITAS, con el PDF.',
      porDefecto: '900006037.xlsx',
      revisando: 'Revisando el Excel contra la Bandeja…',
    },
  };

  function archivoDeLaEntidad(canal) {
    if (!canal) return null;
    if (canal.salud_total) return ARCHIVO_DE_LA_ENTIDAD.salud_total;
    if (canal.sanitas) return ARCHIVO_DE_LA_ENTIDAD.sanitas;
    return null;
  }

  function pasosDelArchivo(cfg) {
    return (
      '<fieldset class="fx-gi fx-archivo"><legend>' + esc(cfg.titulo) + '</legend>' +
      '<p>' + esc(cfg.explica) + '</p>' +
      '<label class="v2-campo">' + esc(cfg.etiqueta) + '<input name="archivo_entidad" type="file" accept="' + cfg.acepta + '"/></label>' +
      '<div class="fx-envio-botones">' +
      '<button type="button" class="btn-secondary" data-archivo="revisar">🔎 Revisar qué va</button>' +
      '<button type="button" class="btn-primary" data-archivo="descargar" disabled>⬇ Descargar el archivo</button>' +
      (cfg.subir
        ? '<button type="button" class="btn-secondary" data-archivo="probar">🔌 Probar la conexión</button>' +
          '<button type="button" class="btn-primary" data-archivo="subir" disabled>⬆ Subir a Salud Total</button>'
        : '') +
      '</div>' +
      '<div data-archivo="resumen" aria-live="polite"></div>' +
      (cfg.subir ? '<div data-archivo="foto" aria-live="polite"></div>' : '') +
      '<p class="v2-tenue">' + esc(cfg.despues) + '</p>' +
      '</fieldset>'
    );
  }

  function lineaDeLaFactura(x) {
    var cabeza = '<b>' + esc(x.factura) + '</b> · ' + V2.num(x.registros) + ' registro(s) · ' + V2.cop(x.valor);
    // 17-12-2026 (HUS0000581265, PN-99): la factura que ya trae todas sus respuestas en el
    // archivo (la contestada en DGH) va como vino: no lleva nada de la Bandeja.
    if (x.incluida && x.registros && x.ya_traian_respuesta >= x.registros) {
      return cabeza + ' — ✅ va en el archivo como vino: sus ' + V2.num(x.registros) +
        ' registro(s) ya traen su respuesta y no se tocan.';
    }
    if (x.incluida) {
      return cabeza + ' — ✅ va en el archivo: ' + V2.num(x.de_la_bandeja) + ' con la respuesta de la Bandeja' +
        (x.en_cero_con_plantilla ? ', ' + V2.num(x.en_cero_con_plantilla) + ' en $ 0 con la respuesta de siempre de Salud Total' : '') +
        // PN-94 (Yesid, 30-11-2026): «CUANDO VAYAN GLOSAS POR 0 ESAS SE DEBEN QUITAR».
        (x.en_cero_fuera ? ', y ' + V2.num(x.en_cero_fuera) + ' en $ 0 que no van: no son glosa' : '') +
        (x.ya_traian_respuesta ? ', ' + V2.num(x.ya_traian_respuesta) + ' ya traían respuesta y no se tocan' : '') +
        (x.aceptado ? '. Acepta ' + V2.cop(x.aceptado) : '') + '.';
    }
    if (x.solo_en_cero) return cabeza + ' — no va: todos sus registros vienen en $ 0, no hay glosa que contestar.';
    if (x.completa) return cabeza + ' — completa, pero no va en este archivo.';
    var p = (x.problemas || [])[0];
    return cabeza + ' — ❌ no va: ' + V2.num(x.cuantos_problemas) + ' registro(s) sin respuesta segura' +
      (p ? '. El primero, ' + esc(p.codigo) + ' ' + esc(p.servicio) + ' (' + V2.cop(p.valor) + '): ' + esc(p.motivo) : '') + '.';
  }

  function resumenDelArchivo(d, cfg) {
    var html = '';
    if (!d.trae_esta_factura) html += '<p class="fx-aviso-motivo">' + esc(cfg.noTrae) + '</p>';
    html += '<ul class="fx-archivo-facturas">' + (d.facturas || []).map(function (x) {
      return '<li>' + lineaDeLaFactura(x) + '</li>';
    }).join('') + '</ul>';
    var grupos = [];
    (d.facturas || []).forEach(function (x) {
      if (x.incluida) grupos = grupos.concat(x.grupos || []);
    });
    if (grupos.length) {
      html += '<details><summary>Lo que dice el archivo: ' + V2.num(grupos.length) + ' respuesta(s) distinta(s)</summary><ol>' +
        grupos.map(function (g) {
          return '<li><b>' + esc(g.codigo_glosa) + ' → ' + esc(g.codigo_respuesta) + '</b> · ' + V2.num(g.registros) + ' registro(s) · ' + V2.cop(g.valor) +
            (g.de_la_plantilla ? ' · <i>respuesta de siempre de Salud Total</i>' : '') +
            '<div class="v2-tenue">' + esc(g.observacion) + ' <small>(' + V2.num(g.letras) + ' letras)</small></div></li>';
        }).join('') + '</ol></details>';
    }
    (d.avisos || []).forEach(function (a) {
      html += '<p class="v2-tenue">' + esc(a) + '</p>';
    });
    html += d.registros
      ? '<p><b>' + esc(d.nombre) + '</b>: ' + V2.num(d.registros) + ' registro(s).</p>'
      : '<p class="fx-aviso-motivo">' + esc(cfg.sinArchivo) + '</p>';
    return html;
  }

  function prenderElArchivo(form, f, cfg, v, cont) {
    var revisar = form.querySelector('[data-archivo="revisar"]');
    var descargar = form.querySelector('[data-archivo="descargar"]');
    var subir = form.querySelector('[data-archivo="subir"]');
    var probar = form.querySelector('[data-archivo="probar"]');
    var foto = form.querySelector('[data-archivo="foto"]');
    var ultimo = null;
    var resumen = form.querySelector('[data-archivo="resumen"]');
    var campo = form.querySelector('input[name="archivo_entidad"]');
    var err = form.querySelector('.v2-error[role="alert"]');
    var datos = function () {
      var archivo = campo.files && campo.files[0];
      if (!archivo) throw new Error(cfg.falta);
      var d = new FormData();
      d.append(cfg.campo, archivo);
      return d;
    };
    var fallo = function (ex) {
      err.textContent = (ex && ex.message) || String(ex);
      err.classList.remove('oculto');
    };
    campo.onchange = function () {
      descargar.disabled = true;
      if (subir) subir.disabled = true;
      ultimo = null;
      resumen.innerHTML = '';
    };
    revisar.onclick = function () {
      err.classList.add('oculto');
      var cuerpo;
      try {
        cuerpo = datos();
      } catch (ex) {
        fallo(ex);
        return;
      }
      revisar.disabled = true;
      resumen.textContent = cfg.revisando;
      api('/glosas/' + f.id + cfg.ruta, { method: 'POST', body: cuerpo })
        .then(function (d) {
          resumen.innerHTML = resumenDelArchivo(d, cfg);
          descargar.disabled = !d.registros;
          // «Subir» se prende como «Descargar»: solo con registros que van.
          if (subir) subir.disabled = !d.registros;
          ultimo = {
            nombre: d.nombre,
            registros: d.registros,
            facturas: (d.facturas || []).filter(function (x) { return x.incluida; }).map(function (x) { return x.factura; }),
          };
        })
        .catch(function (ex) {
          resumen.textContent = '';
          fallo(ex);
        })
        .then(function () {
          revisar.disabled = false;
        });
    };
    descargar.onclick = function () {
      err.classList.add('oculto');
      var cuerpo;
      try {
        cuerpo = datos();
      } catch (ex) {
        fallo(ex);
        return;
      }
      descargar.disabled = true;
      api('/glosas/' + f.id + cfg.ruta + '?descargar=1', { method: 'POST', body: cuerpo, blob: true })
        .then(function (r) {
          var nombre = r.nombre || cfg.porDefecto;
          V2.bajar(r.blob, nombre);
          V2.aviso('Se descargó ' + nombre + ', con ' + V2.num(+r.cabecera('X-Registros') || 0) + ' registro(s). ' + cfg.bajado, 'ok', 14000);
        })
        .catch(fallo)
        .then(function () {
          descargar.disabled = false;
        });
    };
    if (subir) prenderLaSubida(form, f, v, cont, campo, subir, probar, foto, err, function () { return ultimo; });
  }

  // 30-11-2026 (PN-90, el robot de Salud Total). Yesid: «pero la idea es que el motor la suba
  // de una vez a filezilla y tome pantallazo». «⬆ Subir a Salud Total» sube el RTAGLOSA a
  // RESPUESTA_GLOSA, comprueba con SIZE que quedó, deja radicadas las facturas del archivo con
  // el GI y guarda el pantallazo y el TXT en la carpeta del GI. «🔌 Probar la conexión» solo
  // entra y lee la carpeta (POST /glosas/{id}/salud-total/subir con ensayo).
  function fotoDeLaSubida(png, texto) {
    if (!png) return texto ? '<p class="v2-tenue">' + esc(texto) + '</p>' : '';
    return '<figure class="fx-foto-ftp"><img alt="Lo que contestó el servidor de Salud Total" style="max-width:100%;border:1px solid var(--sds-borde, #d1d5db);border-radius:6px" src="data:image/png;base64,' + png + '"/>' +
      (texto ? '<figcaption class="v2-tenue">' + esc(texto) + '</figcaption>' : '') + '</figure>';
  }

  function prenderLaSubida(form, f, v, cont, campo, subir, probar, foto, err, ultimo) {
    var fallo = function (ex) {
      var det = ex && ex.datos && ex.datos.detail;
      if (det && typeof det === 'object' && det.pantallazo_png) foto.innerHTML = fotoDeLaSubida(det.pantallazo_png, 'Lo que alcanzó a contestar el servidor.');
      err.textContent = (ex && ex.message) || String(ex);
      err.classList.remove('oculto');
    };
    probar.onclick = function () {
      err.classList.add('oculto');
      var cuerpo = new FormData();
      var archivo = campo.files && campo.files[0];
      if (archivo) cuerpo.append('notificacion', archivo);
      cuerpo.append('ensayo', 'true');
      probar.disabled = true;
      foto.textContent = 'Entrando al servidor de Salud Total…';
      api('/glosas/' + f.id + '/salud-total/subir', { method: 'POST', body: cuerpo })
        .then(function (d) {
          var c = d.constancia || {};
          foto.innerHTML = fotoDeLaSubida(
            d.pantallazo_png,
            'Entró a ' + (c.servidor || 'el servidor') + ' y leyó ' + (c.carpeta || 'la carpeta') + ': no subió nada.' +
              (c.ya_estaba ? ' Ojo: ya hay un ' + c.nombre + ' en la carpeta; el motor no lo pisa.' : '')
          );
        })
        .catch(function (ex) {
          foto.textContent = '';
          fallo(ex);
        })
        .then(function () {
          probar.disabled = false;
        });
    };
    subir.onclick = function () {
      err.classList.add('oculto');
      var gi = ((form.gi && form.gi.value) || '').trim().toUpperCase();
      if (!gi) {
        err.textContent = 'Escriba abajo el GI: con ese número quedan radicadas las facturas del archivo. El motor no lo inventa.';
        err.classList.remove('oculto');
        if (form.gi) form.gi.focus();
        return;
      }
      var archivo = campo.files && campo.files[0];
      var u = ultimo();
      if (!archivo || !u) {
        err.textContent = 'Primero suba la notificación y oprima «🔎 Revisar qué va».';
        err.classList.remove('oculto');
        return;
      }
      if (
        !window.confirm(
          'Se va a subir ' + (u.nombre || 'el RTAGLOSA') + ' (' + V2.num(u.registros || 0) + ' registro(s); facturas ' + u.facturas.join(', ') +
            ') a la carpeta RESPUESTA_GLOSA de Salud Total, y esas facturas quedan radicadas con el ' + gi + '.\n\n' +
            'Un archivo subido no se puede borrar desde el motor. ¿Subirlo?'
        )
      ) {
        return;
      }
      var cuerpo = new FormData();
      cuerpo.append('notificacion', archivo);
      cuerpo.append('consecutivo', gi);
      var etiqueta = subir.textContent;
      subir.disabled = true;
      probar.disabled = true;
      subir.textContent = 'Subiendo…';
      foto.textContent = 'Subiendo a Salud Total y comprobando en el servidor… Si Salud Total corta la conexión, el motor vuelve a intentar, como FileZilla.';
      api('/glosas/' + f.id + '/salud-total/subir', { method: 'POST', body: cuerpo })
        .then(function (d) {
          // 01-12-2026: el servidor de Salud Total a veces corta la conexión de los datos;
          // el motor vuelve a intentar y aquí se dice cuántas veces cortó.
          var cortes = ((d.constancia || {}).cortes || []).length;
          var reintento = cortes
            ? ' Subió al intento ' + d.constancia.intentos + ': Salud Total cortó la conexión ' + cortes + (cortes === 1 ? ' vez' : ' veces') + ' antes de recibirlo.'
            : '';
          foto.innerHTML = fotoDeLaSubida(d.pantallazo_png, 'Quedó en el servidor de Salud Total. Este pantallazo quedó en la carpeta del ' + d.consecutivo + '.' + reintento);
          V2.aviso(
            'Subido a Salud Total y comprobado en el servidor: ' + d.nombre + '. Quedaron radicadas con el ' + d.consecutivo + ': ' + (d.radicadas || []).join(', ') +
              (d.carpeta ? '. La carpeta del GI quedó en ' + d.carpeta : '') + '.' + (d.aviso ? ' ' + d.aviso : ''),
            d.aviso ? 'aviso' : 'ok',
            16000
          );
          if (window.Glosin) Glosin.celebrar('¡Subido y radicado!');
          if (cont) recargar(cont, f);
        })
        .catch(function (ex) {
          if (!(ex && ex.datos && ex.datos.detail && ex.datos.detail.pantallazo_png)) foto.textContent = '';
          fallo(ex);
          subir.disabled = false;
        })
        .then(function () {
          subir.textContent = etiqueta;
          probar.disabled = false;
        });
    };
  }

  // 27-11-2026. Yesid: «la idea es que todas queden como hicimos proteger que desde hay
  // mismo el boton de marcar radicada se envie la respuesta sin entrar a otros lados».
  // Donde el robot escribe la respuesta en el portal (FOMAG en Horus y, desde el 03-12-2026,
  // SIMED en el Dispensario), la ventana
  // lo lanza para esta glosa (POST /glosas/{id}/radicar-con-el-robot) y dice cómo va
  // (GET /glosas/{id}/robot). Cuando el portal confirma, el motor la deja radicada con
  // el GI y arma la carpeta del GI con el pantallazo y el PDF
  // (app/services/robot_desde_la_ventana.py). Radicarla a mano sigue igual.
  function pasosDelRobot(robot, f) {
    var entidad = (f.caso && f.caso.entidad) || robot.portal;
    // G-79 (17-12-2026, HUS0000582761): el escrito NO LISTO también se radica con el
    // robot si el gestor lo decide. Yesid: «SI ESTAN MAL QUE ESTE MAL ESA MERDA ASI LAS
    // VOY A ENVIAR». El aviso nace a la vista si el motor la dejó NO LISTO, y se abre
    // solo si el motor la frena por la calidad del escrito al pedirla (motivo NO_LISTO).
    var noListo = !!(f.veredicto && f.veredicto.estado === 'NO_LISTO');
    return (
      '<p><b>' + esc(entidad) + ' se contesta en ' + esc(robot.nombre) + '.</b> Escriba el GI: el robot la radica desde aquí, toma el pantallazo, ' +
      'la deja radicada y arma la carpeta del GI. O radíquela usted y deje aquí el número y la evidencia.</p>' +
      '<fieldset class="fx-gi"><legend>1. El GI que le dio el gestor</legend>' +
      '<label class="v2-campo">Consecutivo del GI<input name="gi" maxlength="30" autocomplete="off" placeholder="GI-__-____-____"/></label>' +
      '<p class="v2-tenue">Queda como número de la radicación y nombra la carpeta. El motor no lo inventa.</p></fieldset>' +
      '<fieldset class="fx-gi fx-robot"><legend>2. El robot de ' + esc(robot.nombre) + '</legend>' +
      // 27-11-2026 (el ensayo de la HUS0000580849): el libro solo radica lo que está
      // respondida. La ventana lo dice antes del clic y la deja marcar aquí mismo.
      (robot.falta
        ? '<div class="fx-aviso-motivo" data-robot="falta"><p>' + esc(robot.falta) + '</p>' +
          (robot.puede_marcar_respondida ? '<button type="button" class="btn-secondary" data-robot="respondida">✔ Marcar respondida</button>' : '') +
          '</div>'
        : '') +
      '<div class="fx-envio-botones">' +
      '<button type="button" class="btn-secondary" data-robot="ensayo">🧪 Ensayo sin guardar</button>' +
      '<button type="button" class="btn-primary" data-robot="radicar"' + (robot.falta ? ' disabled title="Primero márquela respondida"' : '') + '>🤖 Radicar en ' + esc(robot.nombre) + '</button>' +
      '</div>' +
      '<div class="fx-aviso-motivo" data-robot="igual"' + (noListo ? '' : ' hidden') + '>' +
      '<p>El escrito está NO LISTO PARA RADICAR. Si usted decide radicarlo así, oprima «Radicar igual en ' + esc(robot.nombre) +
      '»: el robot lo radica, queda radicada con el GI y anotado que fue decisión suya.</p>' +
      '<button type="button" class="btn-primary" data-robot="radicar-igual"' + (robot.falta ? ' disabled title="Primero márquela respondida"' : '') + '>🤖 Radicar igual en ' + esc(robot.nombre) + '</button>' +
      '</div>' +
      '<p class="v2-tenue">El ensayo llena el formulario y sale sin guardar, con el pantallazo: si es la primera vez, hágalo antes. ' +
      'Corre en el PC del HUS que tenga abierto el agente de bots (AGENTE_BOTS.cmd).' + (robot.persona ? ' ' + esc(robot.persona) : '') + '</p>' +
      '<p class="fx-robot-estado" data-robot="estado" aria-live="polite">' + esc(comoVaElRobot(robot.como_va)) + '</p>' +
      // G-63 (28-11-2026): la que el robot dejó dudosa se resuelve aquí mismo, sin ir a
      // «Radicar respuestas»: la misma ruta y las mismas reglas de esa pantalla.
      '<div class="fx-aviso-motivo fx-dudosa" data-robot="dudosa"' + (esDudosa(robot.como_va) ? '' : ' hidden') + '>' +
      '<p>Mírela en el portal y diga aquí qué pasó. Hasta que lo diga, nadie la vuelve a mandar: así no se radica dos veces.</p>' +
      '<label class="v2-campo">N° de radicado que muestra el portal<input name="radicado_dudosa" maxlength="120" autocomplete="off"/></label>' +
      '<p class="v2-tenue">Si no lo tiene a la vista, puede dejarlo vacío: queda «verificado a mano», con su nombre y la hora.</p>' +
      '<div class="fx-envio-botones">' +
      '<button type="button" class="btn-primary" data-robot="si-quedo">✔ Sí quedó</button>' +
      '<button type="button" class="btn-secondary" data-robot="no-quedo">✖ No quedó</button>' +
      '</div></div>' +
      '</fieldset>' +
      // 04-12-2026 (HUS0000568991, pantallazo de Yesid: «no me sale para adjuntarle los
      // archivos»). Este renglón venía siempre cerrado: el robot decía «radíquela a mano y
      // deje aquí el número», el aviso rojo decía «Adjunte lo que se radicó», y el campo
      // para adjuntar no se veía. Ahora nace abierto cuando el robot ya la dejó para una
      // persona, y se abre solo cuando falta el número o la evidencia (`mostrarElCampo`).
      '<details class="fx-a-mano"' + (quedoParaUnaPersona(robot.como_va) ? ' open' : '') + '><summary>¿La radicó usted a mano en el portal?</summary>' +
      '<label class="v2-campo">N° de radicado del portal<input name="numero" maxlength="50" autocomplete="off"/></label>' +
      '<label class="v2-campo">Lo que se radicó: el pantallazo del portal, el PDF de la respuesta…<input name="evidencia" type="file" multiple accept=".png,.jpg,.jpeg,.pdf,.zip,.json,.xml,.msg,.eml,.docx,.doc,.xlsx,.xls,.txt"/></label>' +
      '<p class="v2-tenue">Con el número (y el GI y la evidencia, si los tiene) queda radicada y se arma la carpeta del GI, como siempre. ' +
      'Si el portal no dio número, puede escribir el mismo GI.</p>' +
      '</details>'
    );
  }

  // Lo que dice la ventana de cómo va el robot, en una línea.
  function comoVaElRobot(cv) {
    if (!cv) return '';
    var c = cv.corrida;
    var l = cv.libro;
    if (cv.radicada && l && l.estado === 'RADICADA') {
      // La radicó otra corrida, sin GI (la de «Radicar respuestas»): se dice.
      if (!cv.numero_radicado) {
        return '✅ Radicada en el portal (radicado ' + (l.radicado_numero || '—') + '), sin GI: déjeselo con «Carpeta del GI».';
      }
      return '✅ Radicada en el portal (radicado ' + (l.radicado_numero || '—') + '). Quedó con el ' + cv.numero_radicado +
        (cv.carpeta ? '. ' + cv.carpeta.detalle : '.');
    }
    if (!c) {
      // Sin corrida de esta ventana (la dejó dudosa el robot de «Radicar respuestas», o la
      // devolvió a la cola una persona): el libro dice lo que pasa.
      if (esDudosa(cv)) return textoDudosa(l);
      if (l && l.estado === 'PENDIENTE' && l.ultimo_error) return '↩️ ' + l.ultimo_error;
      // 04-12-2026: y si el robot ya la dejó para una persona, se dice por qué.
      if (quedoParaUnaPersona(cv)) return textoParaUnaPersona(l);
      return '';
    }
    var sinPc = cv.hay_un_pc ? '' : ' ⚠️ Ningún PC con el agente de bots está escuchando: abra AGENTE_BOTS.cmd en el PC del HUS (sesión normal, sin administrador).';
    if (c.estado === 'PENDIENTE') return '⏳ En cola, esperando al PC del robot.' + sinPc;
    if (c.estado === 'RECLAMADO') {
      if (l && l.estado === 'EN_PORTAL_SIN_CONFIRMAR') return '🤖 El robot ya oprimió guardar en el portal: esperando que confirme…';
      return '🤖 El robot está en el portal' + (c.progreso ? ': ' + c.progreso : '…');
    }
    // 09-12-2026: el motivo del robot ya trae su punto final; se quita para no dejar «..».
    if (c.estado === 'ERROR') return '❌ El robot falló: ' + String(c.error || 'sin detalle').replace(/\.+\s*$/, '') + '. Lo que ya se envió, si algo, lo dice el libro de radicación.';
    if (c.estado === 'CANCELADO') return 'La corrida se canceló.';
    if (c.ensayo) return '✅ Ensayo terminado, sin guardar: el pantallazo y el texto de cada renglón quedaron en el PC del robot.' + (c.progreso ? ' ' + c.progreso : '');
    if (l && l.estado === 'FALLIDA') return '❌ No se envió nada: ' + (l.ultimo_error || 'sin detalle') + '. Puede volver a intentarlo.';
    // 27-11-2026 (auditoría): desde la ventana ya se puede volver a mandar al robot.
    if (l && l.estado === 'HUMANO_REQUERIDO') return textoParaUnaPersona(l);
    if (l && (l.estado === 'VERIFICAR_MANUAL' || l.estado === 'EN_PORTAL_SIN_CONFIRMAR')) return textoDudosa(l);
    if (l && l.estado === 'RADICADA') return '✅ Radicada en el portal (radicado ' + (l.radicado_numero || '—') + ').';
    // «No quedó» (G-63): volvió a la cola, y el libro dice por qué.
    if (l && l.estado === 'PENDIENTE' && l.ultimo_error) return '↩️ ' + l.ultimo_error;
    return 'El robot terminó sin radicarla' + (c.error ? ': ' + c.error : '') + '.';
  }

  // El robot no la radicó y la dejó para una persona. 04-12-2026: dice dónde se deja lo
  // radicado a mano, que es el renglón de abajo (antes decía «deje aquí el número», y el
  // campo estaba escondido).
  function textoParaUnaPersona(l) {
    return '✋ El robot no la radicó: ' + (l.ultimo_error || 'el portal no dejó al robot') +
      '. Arregle lo que dice (si fue el captcha, que haya alguien para marcarlo) y vuelva a oprimir «Radicar»; ' +
      'o, si ya está radicada, deje el número y la evidencia aquí abajo, en «¿La radicó usted a mano en el portal?».';
  }

  // ¿El robot ya terminó y la dejó para una persona? Ahí lo que sigue es el renglón de
  // «a mano», y se abre solo.
  function quedoParaUnaPersona(cv) {
    var l = cv && cv.libro;
    return !!(l && l.estado === 'HUMANO_REQUERIDO' && elRobotTermino(cv));
  }

  // 27-11-2026, el piloto de la HUS0000580849: la ventana no decía qué vio el robot. Desde
  // el 28-11 (G-63) se resuelve aquí abajo, con «Sí quedó» o «No quedó».
  function textoDudosa(l) {
    return '⚠️ No se sabe si quedó: mírela en el portal y diga aquí abajo si quedó. No la vuelva a mandar.' +
      (l.ultimo_error ? ' Lo que vio el robot: ' + l.ultimo_error : '');
  }

  // ¿El robot dejó la factura dudosa y ya no hay nada que esperar de él? Mientras el robot
  // sigue en el portal (oprimió guardar y espera el aviso), todavía no se pregunta.
  function esDudosa(cv) {
    var l = cv && cv.libro;
    return !!(l && (l.estado === 'VERIFICAR_MANUAL' || l.estado === 'EN_PORTAL_SIN_CONFIRMAR') && elRobotTermino(cv));
  }

  // ¿Ya no hay nada que esperar del robot?
  function elRobotTermino(cv) {
    var c = cv && cv.corrida;
    if (!c) return true;
    if (c.estado === 'PENDIENTE') return false;
    if (c.estado !== 'RECLAMADO') return true;
    return false;
  }

  function prenderElRobot(form, robot, f, v, cont) {
    var estado = form.querySelector('[data-robot="estado"]');
    var botones = Array.prototype.slice.call(
      form.querySelectorAll('[data-robot="ensayo"], [data-robot="radicar"], [data-robot="radicar-igual"]')
    );
    var igual = form.querySelector('[data-robot="igual"]');
    var err = form.querySelector('.v2-error[role="alert"]');
    var reloj = null;
    var radicadaAlAbrir = !!(robot.como_va && robot.como_va.radicada);
    var ultimo = robot.como_va;
    var dudosa = form.querySelector('[data-robot="dudosa"]');
    var porUnaPersona = false;
    var aMano = form.querySelector('details.fx-a-mano');
    var pintar = function (cv) {
      ultimo = cv;
      estado.textContent = comoVaElRobot(cv);
      if (dudosa) dudosa.hidden = !esDudosa(cv);
      // Lo que sigue es dejar el número y la evidencia: el renglón se abre solo.
      if (aMano && quedoParaUnaPersona(cv)) aMano.open = true;
    };
    // «Radicar» se queda apagado mientras falte marcarla respondida.
    var soltar = function () {
      botones.forEach(function (b) {
        b.disabled = b.getAttribute('data-robot') !== 'ensayo' && !!form.querySelector('[data-robot="falta"]');
      });
    };
    var marcar = form.querySelector('[data-robot="respondida"]');
    if (marcar) {
      marcar.onclick = function () {
        err.classList.add('oculto');
        var ver = f.veredicto || {};
        if (ver.estado === 'NO_LISTO' && !window.confirm('El motor la dejó «No listo»: así el robot no la radica, aunque quede respondida. ¿Marcarla respondida igual?')) return;
        marcar.disabled = true;
        api('/workflow/' + f.id + '/transicionar', {
          method: 'POST',
          body: { hacia: 'RESPONDIDA', nota: 'Marcada respondida desde «Marcar radicada», para el robot de ' + robot.nombre },
        })
          .then(function () {
            var caja = form.querySelector('[data-robot="falta"]');
            if (caja) caja.remove();
            form.querySelectorAll('[data-robot="radicar"], [data-robot="radicar-igual"]').forEach(function (rad) {
              rad.removeAttribute('title');
            });
            soltar();
            V2.aviso('Quedó respondida. Ya puede oprimir «Radicar en ' + robot.nombre + '».', 'ok', 9000);
          })
          .catch(function (ex) {
            marcar.disabled = false;
            err.textContent = (ex && ex.message) || String(ex);
            err.classList.remove('oculto');
          });
      };
    }
    var mirar = function () {
      clearTimeout(reloj);
      if (!form.isConnected) return;
      api('/glosas/' + f.id + '/robot')
        .then(function (d) {
          if (!form.isConnected) return;
          var cv = d.como_va;
          pintar(cv);
          if (cv && cv.radicada && !radicadaAlAbrir) {
            radicadaAlAbrir = true;
            // «Sí quedó» (G-63): la verificó una persona, no la radicó el robot.
            if (window.Glosin) Glosin.celebrar(porUnaPersona ? '¡Quedó radicada!' : '¡El robot la radicó!');
            V2.aviso(comoVaElRobot(cv), 'ok', 16000);
            recargar(cont, f);
            return;
          }
          if (elRobotTermino(cv)) {
            soltar();
            return;
          }
          reloj = setTimeout(mirar, 4000);
        })
        .catch(function () {
          if (form.isConnected) reloj = setTimeout(mirar, 8000);
        });
    };
    botones.forEach(function (b) {
      b.onclick = function () {
        err.classList.add('oculto');
        var ensayo = b.getAttribute('data-robot') === 'ensayo';
        var aunqueNoListo = b.getAttribute('data-robot') === 'radicar-igual';
        var gi = form.gi.value.trim().toUpperCase();
        if (!ensayo && !gi) {
          err.textContent = 'Escriba el GI: queda como número de la radicación y nombra la carpeta. El motor no lo inventa.';
          err.classList.remove('oculto');
          form.gi.focus();
          return;
        }
        var pregunta = ensayo
          ? 'Ensayo en ' + robot.nombre + ', SIN guardar.\n\nEl robot llena el formulario de la factura ' + (f.caso.factura || '') +
            ' como lo haría de verdad, toma el pantallazo y sale sin guardar nada. ¿Seguir?'
          : 'El robot va a contestar en ' + robot.nombre + ' la factura ' + (f.caso.factura || '') + ' con el escrito del motor, subir el PDF y guardar.' +
            (robot.persona ? '\n\n' + robot.persona : '') + '\n\nCuando el portal confirme, queda radicada con el ' + gi + ' y se arma la carpeta del GI. ¿Seguir?';
        if (aunqueNoListo) {
          pregunta = 'El escrito está NO LISTO PARA RADICAR. Usted decide radicarlo así: queda anotado que fue decisión suya.\n\n' + pregunta;
        }
        if (!window.confirm(pregunta)) return;
        botones.forEach(function (x) {
          x.disabled = true;
        });
        var cuerpo = { consecutivo: gi || null, ensayo: ensayo };
        if (aunqueNoListo) cuerpo.aunque_no_listo = true;
        api('/glosas/' + f.id + '/radicar-con-el-robot', { method: 'POST', body: cuerpo })
          .then(function (d) {
            pintar(d.como_va);
            V2.aviso(ensayo ? 'Ensayo pedido al robot. La ventana dice cómo va.' : 'Pedido al robot. La ventana dice cómo va; puede cerrarla: el robot sigue.', 'ok', 9000);
            reloj = setTimeout(mirar, 3000);
          })
          .catch(function (ex) {
            soltar();
            err.textContent = (ex && ex.message) || String(ex);
            err.classList.remove('oculto');
            // G-79: lo frenó la calidad del escrito. El gestor puede decidir radicarla igual.
            var det = ex && ex.datos && ex.datos.detail;
            if (igual && det && det.motivo === 'NO_LISTO') igual.hidden = false;
          });
      };
    });
    // G-63 (28-11-2026): «Sí quedó» y «No quedó», con la ruta de «Radicar respuestas»
    // (/radicacion/{id}/verificar): la única salida de una dudosa es que una persona mire
    // el portal. Si el robot iba con un GI de esta ventana, «Sí quedó» la deja radicada
    // con ese GI y arma su carpeta (`al_confirmar_el_portal`).
    if (dudosa) {
      var campo = dudosa.querySelector('input[name="radicado_dudosa"]');
      campo.addEventListener('keydown', function (e) {
        if (e.key === 'Enter') e.preventDefault(); // Enter aquí no envía la ventana entera
      });
      dudosa.querySelectorAll('[data-robot="si-quedo"], [data-robot="no-quedo"]').forEach(function (b) {
        b.onclick = function () {
          var l = ultimo && ultimo.libro;
          if (!l) return;
          err.classList.add('oculto');
          var quedo = b.getAttribute('data-robot') === 'si-quedo';
          var numero = quedo ? campo.value.trim() : '';
          var pregunta = quedo
            ? 'Usted miró el portal y la respuesta SÍ está allá' + (numero ? ', con el radicado ' + numero : '') + '.\n\n' +
              (numero ? '' : 'Sin número queda «verificado a mano», con su nombre y la hora.\n\n') + '¿Confirma?'
            : 'Usted miró el portal y la respuesta NO está. Vuelve a la cola para que el robot la intente otra vez.\n\n¿Confirma?';
          if (!window.confirm(pregunta)) return;
          b.disabled = true;
          api('/radicacion/' + l.id + '/verificar', { method: 'POST', body: { quedo_radicada: quedo, radicado_numero: numero } })
            .then(function () {
              b.disabled = false;
              porUnaPersona = quedo;
              V2.aviso(quedo ? 'Quedó como radicada en la entidad.' : 'Volvió a la cola para intentarlo otra vez.', 'ok', 9000);
              mirar();
            })
            .catch(function (ex) {
              b.disabled = false;
              err.textContent = (ex && ex.message) || String(ex);
              err.classList.remove('oculto');
            });
        };
      });
    }
    // Si ya había una corrida andando (la ventana se cerró y se volvió a abrir), sigue.
    if (!elRobotTermino(robot.como_va)) {
      botones.forEach(function (b) {
        b.disabled = true;
      });
      reloj = setTimeout(mirar, 1500);
    }
  }

  // PN-87 (26-11-2026). Yesid: «cuando son de la misma entidad y las respondo el mismo
  // dia les coloco el mismo GI para no tener que estar sacando GI a lo loco». El motor
  // busca el GI con que usted ya radicó hoy otra glosa de la misma entidad
  // (app/services/gi_del_dia.py). Por correo, donde el GI es obligatorio, lo deja
  // escrito. Si no, lo ofrece con un botón: escribirlo pide también la evidencia.
  function proponerElGiDeHoy(form, f, porCorreo) {
    if (!form || !form.gi) return;
    api('/bandeja-glosas/' + f.id + '/gi-del-dia')
      .then(function (d) {
        if (!d || !d.consecutivo || !form.isConnected || form.gi.value.trim()) return;
        var usar = function () {
          form.gi.value = d.consecutivo;
          form.gi.dispatchEvent(new Event('input', { bubbles: true }));
        };
        var nota = document.createElement('p');
        nota.className = 'v2-tenue fx-gi-hoy';
        nota.textContent = 'Es el GI con que usted radicó hoy la ' + (d.factura || 'otra factura') + (d.entidad ? ' de ' + d.entidad : '') + '.';
        if (porCorreo) {
          usar();
          nota.textContent += ' Si esta va con otro, cámbielo.';
        } else {
          var b = document.createElement('button');
          b.type = 'button';
          b.className = 'v2-btn-fila';
          b.textContent = 'Usar el ' + d.consecutivo;
          b.onclick = function () {
            usar();
            form.gi.focus();
          };
          nota.appendChild(document.createTextNode(' '));
          nota.appendChild(b);
        }
        form.gi.closest('label').insertAdjacentElement('afterend', nota);
      })
      .catch(function () {
        /* sin la propuesta, la ventana de siempre */
      });
  }

  // 26-11-2026 (P-160). Yesid, con la ventana de la HUS0000577566 (FAMISANAR): «no
  // lo veo que arma un correo que deje el correo listo para copiarlo y pegarlo luego
  // que pida la evidencia de que se envio el correo y con eso arma el GI con la
  // evidencia del envio del correo a la entidad». El correo estaba en «Radicar
  // respuestas por entidad»; ahora la ventana va en tres pasos: el GI, el correo
  // listo para copiar y la evidencia del envío. Con eso queda radicada, con el GI
  // como número (P-257), y se arma la carpeta del GI. El motor no envía nada, salvo
  // que tenga la clave del buzón del hospital (P-258, `envioDelMotor`).
  function pasosDelCorreo(cr, f) {
    var pdf = adjuntoDelCorreo(f, cr, GI_SIN_ESCRIBIR);
    var copiar = function (clave) {
      return ' <button type="button" class="v2-btn-fila" data-copiar="' + clave + '">Copiar</button>';
    };
    return (
      '<fieldset class="fx-gi"><legend>1. El GI que le dio el gestor</legend>' +
      '<label class="v2-campo">Consecutivo del GI<input name="gi" maxlength="30" autocomplete="off" placeholder="GI-__-____-____" required/></label>' +
      '<p class="v2-tenue">Va en el asunto y en el texto del correo, y queda como número de la radicación: por correo la entidad no da uno. El motor no lo inventa.</p></fieldset>' +
      '<fieldset class="fx-gi fx-correo"><legend>2. El correo a ' + esc(cr.entidad) + ', listo para copiar</legend>' +
      (elMotorEnvia(cr)
        ? ''
        : '<p class="v2-tenue">El motor no lo envía: cópielo en su correo' + (cr.desde ? ' (' + esc(cr.desde) + ')' : '') + '.</p>') +
      '<dl class="rd-correo-datos">' +
      '<dt>Para</dt><dd>' + destinatariosHtml(cr) + copiar('para') + '</dd>' +
      '<dt>Asunto</dt><dd><span data-correo="asunto"></span>' + copiar('asunto') + '</dd>' +
      '<dt>Texto</dt><dd><pre class="rd-correo-texto" data-correo="texto"></pre>' + copiar('texto') + '</dd>' +
      '<dt>Adjunto</dt><dd><span data-correo="adjunto">' + esc(pdf) + '</span> <button type="button" class="v2-btn-fila" data-bajar-pdf>Bajar el PDF</button>' +
      // PN-92: SANITAS lo recibe también con su Excel lleno.
      (cr.excel ? '<div>+ <b>' + esc(cr.excel) + '</b>: el de «El Excel para ' + esc(cr.entidad) + '», lleno con lo contestado en la Bandeja.</div>' : '') +
      (cr.adjuntos ? '<div class="v2-tenue">' + esc(cr.adjuntos) + '</div>' : '') + '</dd>' +
      '</dl>' + envioDelMotor(cr, f) + '</fieldset>' +
      '<fieldset class="fx-gi"><legend>3. La evidencia del envío</legend>' +
      '<label class="v2-campo">El pantallazo del correo enviado, o el correo guardado (.msg, .eml)' +
      '<input name="evidencia" type="file" multiple accept=".png,.jpg,.jpeg,.pdf,.msg,.eml" required/></label>' +
      '<label class="fx-casilla"><input type="checkbox" name="con_pdf" checked/> Guardar también en la carpeta el PDF que se mandó (' + esc(pdf) + ')</label>' +
      '<p class="v2-tenue">Con el GI y la evidencia, la glosa queda radicada y se arma la carpeta del GI con su SOPORTES y su PDF, con carátula y el GI y la factura al pie de cada hoja, como los del Dispensario.</p></fieldset>'
    );
  }

  // 27-11-2026. Yesid: «no solo fomag quiere que todas las entidades quden como
  // proteger». El correo de una entidad que no está en la plantilla sale con las
  // direcciones de la ficha de Cartera (cr.origen «FICHA»): alguna puede ser de una
  // persona o vieja, y ningún correo las ha confirmado. Cada una va con su casilla, y el
  // motor solo le escribe a las marcadas, nunca a otra (envio_de_la_respuesta.a_quienes).
  function destinatariosHtml(cr) {
    var todas = (cr.para || []).join('; ');
    if (cr.origen !== 'FICHA') return '<span data-correo="para">' + esc(todas) + '</span>';
    return (
      '<div class="fx-para">' +
      (cr.para || [])
        .map(function (p) {
          return '<label class="fx-casilla"><input type="checkbox" data-para value="' + esc(p) + '" checked/> ' + esc(p) + '</label>';
        })
        .join('') +
      '<span data-correo="para" hidden>' + esc(todas) + '</span>' +
      '<p class="fx-aviso-motivo">Salen de la ficha de entidades de Cartera, y ningún correo las ha confirmado: desmarque las que no sean de respuesta de glosas de ' +
      esc(cr.entidad) + '.' + (cr.tambien_en_fisico ? ' La ficha dice que además va en físico.' : '') + '</p>' +
      '</div>'
    );
  }

  function losMarcados(form, cr) {
    if (cr.origen !== 'FICHA') return (cr.para || []).slice();
    return Array.prototype.filter
      .call(form.querySelectorAll('[data-para]'), function (x) {
        return x.checked;
      })
      .map(function (x) {
        return x.value;
      });
  }

  // P-258 (26-11-2026). Yesid: «que se conecte a una cuenta de gmail en este caso la
  // del hus glosasydevoluciones@hus.gov.co y que desde hay prepare el correo lo envie y
  // saque ella misma la evidencia de que se envio». Y: «por ahora solo nos vamos a
  // enfocar en que envie la respuesta de la glosa». Si el motor tiene la clave del
  // buzón, el paso 2 trae «Enviar una prueba al buzón» y, con la orden de Yesid
  // (GLOSAS_CORREO_MODO=real), «Enviar a la entidad». El motor envía, guarda la
  // constancia y el correo tal cual salió, la deja radicada con el GI y arma la carpeta
  // del GI (app/services/envio_de_la_respuesta.py). Copiar y pegar sigue igual.
  function elMotorEnvia(cr) {
    return !!(cr && cr.motor && cr.motor.configurado);
  }

  function envioDelMotor(cr, f) {
    if (!elMotorEnvia(cr)) return '';
    var real = cr.motor.modo === 'real';
    var noListo = !!(f.veredicto && f.veredicto.estado === 'NO_LISTO');
    // El motor tampoco lo envía (P-258): la pantalla lo dice antes del clic.
    var borrador = ((f.caso && f.caso.workflow_state) || '').toUpperCase() === BORRADOR_DEL_PILOTO;
    // P-264 (G-73, 09-12-2026). Yesid: «Cartera revisa las ocho direcciones antes del primer
    // envío real. No se manda nada "como está".» Las de la ficha de Cartera no salen de verdad
    // hasta que Cartera las confirme y pasen a la plantilla del correo; el motor lo frena igual.
    var sinRevisar = cr.origen === 'FICHA';
    return (
      '<div class="fx-envio-motor">' +
      '<p><b>El motor lo puede enviar desde ' + esc(cr.motor.desde || 'el buzón del hospital') + '</b>, con el PDF' +
      (cr.excel ? ' y el Excel lleno (' + esc(cr.excel) + ', el que suba arriba)' : '') + ', y guardar la constancia del envío.</p>' +
      '<div class="fx-envio-botones">' +
      '<button type="button" class="btn-secondary" data-enviar="prueba">Enviar una prueba al buzón</button>' +
      (real
        ? '<button type="button" class="btn-primary" data-enviar="real"' + (noListo || borrador || sinRevisar ? ' disabled' : '') + '>Enviar a ' + esc(cr.entidad) + '</button>'
        : '') +
      // G-79 (17-12-2026, HUS0000578311): con el escrito NO LISTO, el gestor decide si sale
      // igual. Yesid: «SI ESTAN MAL QUE ESTE MAL ESA MERDA ASI LAS VOY A ENVIAR».
      (real && noListo && !borrador && !sinRevisar
        ? '<button type="button" class="btn-primary" data-enviar="real" data-aunque-no-listo="1">Enviar igual a ' + esc(cr.entidad) + '</button>'
        : '') +
      '</div>' +
      (sinRevisar && real ? '<p class="fx-aviso-motivo">Las direcciones de ' + esc(cr.entidad) + ' salen de la ficha de Cartera, y Cartera todavía no las ha revisado: no se manda nada como está (P-264). La prueba al buzón sí se puede. Cuando Cartera las confirme, pasan a la plantilla del correo y ahí sí sale.</p>' : '') +
      (noListo && real && !borrador && !sinRevisar
        ? '<p class="fx-aviso-motivo">El escrito está NO LISTO PARA RADICAR. Si usted decide enviarlo así, oprima «Enviar igual a ' + esc(cr.entidad) + '»: el motor lo envía, lo deja radicado con el GI y anota que fue decisión suya.</p>'
        : '') +
      (noListo && real && (borrador || sinRevisar) ? '<p class="fx-aviso-motivo">El escrito está NO LISTO PARA RADICAR: la prueba al buzón sí se puede; a ' + esc(cr.entidad) + ', no.</p>' : '') +
      (borrador && real ? '<p class="fx-aviso-motivo">Es un borrador del piloto automático: libérelo primero («Liberar») y después envíelo. La prueba al buzón sí se puede.</p>' : '') +
      (real
        ? '<p class="v2-tenue">Con el envío, la glosa queda radicada con el GI y se arma la carpeta del GI con la constancia, el correo tal cual salió y el PDF. No hace falta el paso 3.</p>'
        : '<p class="v2-tenue">Por ahora solo pruebas: el envío a ' + esc(cr.entidad) + ' se activa con la orden de Yesid, después del piloto (P-258).</p>') +
      '<p class="v2-tenue">O cópielo y envíelo usted, como siempre, con el paso 3.</p>' +
      '</div>'
    );
  }

  function prenderElEnvioDelMotor(form, cr, f, v, cont) {
    Array.prototype.forEach.call(form.querySelectorAll('[data-enviar]'), function (b) {
      b.onclick = function () {
        var prueba = b.getAttribute('data-enviar') === 'prueba';
        var aunqueNoListo = !prueba && b.getAttribute('data-aunque-no-listo') === '1';
        var err = form.querySelector('.v2-error[role="alert"]');
        err.classList.add('oculto');
        var gi = form.gi.value.trim().toUpperCase();
        if (!gi) {
          err.textContent = 'Escriba el GI: va en el asunto y es el número de la radicación. El motor no lo inventa.';
          err.classList.remove('oculto');
          form.gi.focus();
          return;
        }
        var para = losMarcados(form, cr);
        if (!para.length) {
          err.textContent = 'Marque por lo menos una dirección.';
          err.classList.remove('oculto');
          return;
        }
        // PN-92: SANITAS recibe su Excel lleno; sin él, el motor no envía nada.
        if (cr.excel && !elExcelDelCorreo(form)) {
          err.textContent = 'Suba arriba, en «El Excel para ' + cr.entidad + '», el Excel que mandó (' + cr.excel + '): va pegado al correo, lleno con lo de la Bandeja.';
          err.classList.remove('oculto');
          return;
        }
        // Las de la ficha de Cartera no llegan aquí de verdad: su botón está apagado (P-264).
        if (
          !prueba &&
          !window.confirm(
            (aunqueNoListo
              ? 'El escrito está NO LISTO PARA RADICAR. Usted decide enviarlo así: queda anotado que fue decisión suya.\n\n'
              : '') +
              'Se le va a enviar el correo a ' + cr.entidad + ' (' + para.join('; ') + ') desde ' + cr.motor.desde +
              ', con ' + adjuntoDelCorreo(f, cr, gi) + (cr.excel ? ' y ' + cr.excel + ' lleno' : '') + '.' +
              // 17-12-2026 (HUS0000585496): el Excel de SANITAS puede traer varias facturas.
              (cr.excel
                ? '\n\nSi ' + cr.excel + ' trae otras facturas de ' + cr.entidad + ' que están en la Bandeja, van en este mismo correo, ' +
                  'cada una con su PDF, y quedan radicadas con el mismo GI.'
                : '') +
              '\n\nUn correo enviado no se puede devolver. ¿Enviarlo?'
          )
        ) {
          return;
        }
        enviarDesdeElMotor(form, cr, f, v, cont, gi, prueba, false, b, para, aunqueNoListo);
      };
    });
  }

  function enviarDesdeElMotor(form, cr, f, v, cont, gi, prueba, reenviar, boton, para, aunqueNoListo) {
    var err = form.querySelector('.v2-error[role="alert"]');
    var botones = Array.prototype.slice.call(form.querySelectorAll('[data-enviar], [type="submit"]'));
    var estaban = botones.map(function (x) {
      return x.disabled;
    });
    var etiqueta = boton.textContent;
    botones.forEach(function (x) {
      x.disabled = true;
    });
    boton.textContent = 'Enviando…';
    var conElExcel = cr.excel ? ' y el Excel lleno' : '';
    // PN-92: el Excel que mandó la entidad (SANITAS) va con el pedido; el motor lo llena
    // otra vez con la Bandeja y lo pega al correo.
    return (cr.excel ? enBase64(elExcelDelCorreo(form)) : Promise.resolve(null))
      .then(function (excel) {
        // 27-11-2026: solo a las marcadas; y las de la ficha, confirmadas en la ventana.
        var cuerpo = { consecutivo: gi, prueba: prueba, reenviar: reenviar, para: para, confirmo_direcciones: !prueba && cr.origen === 'FICHA' };
        if (excel) cuerpo.excel_b64 = excel;
        // G-79: el gestor decidió enviarlo aunque el escrito esté NO LISTO.
        if (aunqueNoListo) cuerpo.aunque_no_listo = true;
        return api('/glosas/' + f.id + '/enviar-correo', { method: 'POST', body: cuerpo, blob: true });
      })
      .then(function (r) {
        V2.bajar(r.blob, r.nombre || (prueba ? 'constancia-prueba.pdf' : gi + '.zip'));
        var para = decodeURIComponent(r.cabecera('X-Correo-Para') || '');
        var aviso = decodeURIComponent(r.cabecera('X-Correo-Aviso') || '');
        if (prueba) {
          V2.aviso('Prueba enviada a ' + para + ', con el PDF' + conElExcel + '. Revise el buzón: llega con «[PRUEBA]» en el asunto. Se descargó la constancia. La glosa no se tocó.', 'ok', 14000);
          return;
        }
        var donde = r.cabecera('X-Carpeta-GI');
        V2.aviso(
          'Enviado a ' + cr.entidad + ' (' + para + '). Quedó radicada con el ' + gi +
            (donde ? ', y la carpeta del GI quedó en ' + decodeURIComponent(donde) : '') +
            ' con la constancia, el correo y el PDF' + conElExcel + '. Se descargó ' + (r.nombre || gi) + '.' + (aviso ? ' ' + aviso : ''),
          aviso ? 'aviso' : 'ok',
          16000
        );
        if (window.Glosin) Glosin.celebrar('¡Enviado y radicado!');
        v.cerrar();
        recargar(cont, f);
      })
      .catch(function (ex) {
        var d = ex && ex.datos && ex.datos.detail;
        var motivo = d && typeof d === 'object' ? d.motivo : '';
        if (!prueba && !reenviar && (motivo === 'YA_ENVIADO' || motivo === 'YA_RADICADA') && window.confirm(ex.message + '\n\n¿Enviarlo otra vez?')) {
          return enviarDesdeElMotor(form, cr, f, v, cont, gi, prueba, true, boton, para, aunqueNoListo);
        }
        // G-79 (17-12-2026): lo frenó un escrito NO LISTO, de esta factura o de otra del
        // mismo Excel. El gestor puede decidir enviarlo igual, aquí mismo.
        if (
          !prueba &&
          !aunqueNoListo &&
          motivo === 'NO_LISTO' &&
          window.confirm(
            ex.message + '\n\nSi usted decide enviarlo así, el motor lo envía, lo deja radicado con el GI y anota que fue decisión suya. ¿Enviarlo igual?'
          )
        ) {
          return enviarDesdeElMotor(form, cr, f, v, cont, gi, prueba, reenviar, boton, para, true);
        }
        err.textContent = (ex && ex.message) || String(ex);
        err.classList.remove('oculto');
      })
      .then(function () {
        botones.forEach(function (x, i) {
          x.disabled = estaban[i];
        });
        boton.textContent = etiqueta;
      });
  }

  function lasPartesDelCorreo(cr, f, gi) {
    // 26-11-2026 (HUS0000577566): las cifras son las de la carátula del PDF que se
    // manda (`valores_del_papel`); las de la ficha solo si el motor no las mandó.
    var fv = f.valores || {};
    var v = cr.valores || { glosado: fv.objetado, aceptado: fv.aceptado };
    var factura = f.caso.factura || '';
    return {
      asunto: V2.correoConLosDatos(cr.asunto, gi, factura, v.glosado, v.aceptado),
      texto: V2.correoConLosDatos(V2.textoDelCorreo(cr, 1), gi, factura, v.glosado, v.aceptado),
    };
  }

  function prenderElCorreoParaRadicar(form, cr, f) {
    var pintar = function () {
      var gi = form.gi.value.trim().toUpperCase();
      var partes = lasPartesDelCorreo(cr, f, gi);
      form.querySelector('[data-correo="asunto"]').textContent = partes.asunto;
      form.querySelector('[data-correo="texto"]').textContent = partes.texto;
      // PN-92: el nombre del PDF, con el GI si la entidad lo recibe así (SANITAS).
      form.querySelector('[data-correo="adjunto"]').textContent = adjuntoDelCorreo(f, cr, gi || GI_SIN_ESCRIBIR);
      // «Copiar» copia solo las direcciones marcadas.
      form.querySelector('[data-correo="para"]').textContent = losMarcados(form, cr).join('; ');
    };
    form.gi.addEventListener('input', pintar);
    Array.prototype.forEach.call(form.querySelectorAll('[data-para]'), function (x) {
      x.addEventListener('change', pintar);
    });
    pintar();
    Array.prototype.forEach.call(form.querySelectorAll('[data-copiar]'), function (b) {
      b.onclick = function () {
        var texto = form.querySelector('[data-correo="' + b.getAttribute('data-copiar') + '"]').textContent;
        try {
          navigator.clipboard.writeText(texto).then(
            function () {
              V2.aviso('Copiado.', 'ok');
            },
            function () {
              V2.aviso('El navegador no dejó copiar: seleccione el texto.', 'error');
            }
          );
        } catch (e) {
          V2.aviso('El navegador no dejó copiar: seleccione el texto.', 'error');
        }
      };
    });
    var pdf = form.querySelector('[data-bajar-pdf]');
    pdf.onclick = function () {
      bajarElPdf(f, pdf, adjuntoDelCorreo(f, cr, form.gi.value.trim().toUpperCase()));
    };
  }

  // El GI todavía sin escribir, como lo muestra el molde del correo (V2.correoConLosDatos).
  var GI_SIN_ESCRIBIR = 'GI-__-____-2026';

  // El nombre del PDF que va en el correo: el número de la factura (P-160). Si la
  // plantilla de la entidad dice otro (`nombre_del_pdf`), va ese: SANITAS lo recibe
  // con el GI, «GI-33-5664-2026.pdf» (PN-92, envio_de_la_respuesta.nombre_del_adjunto).
  function adjuntoDelCorreo(f, cr, gi) {
    var factura = f.caso.factura || 'respuesta';
    if (cr && cr.nombre_del_pdf && gi) return cr.nombre_del_pdf.split('{gi}').join(gi).split('{factura}').join(factura);
    return factura + '.pdf';
  }

  // PN-92 (30-11-2026). El Excel que se subió en «El Excel para …» (SANITAS): el motor
  // lo llena otra vez con la Bandeja y lo pega al correo. Va en base64 en el pedido.
  function elExcelDelCorreo(form) {
    var campo = form.querySelector('input[name="archivo_entidad"]');
    return campo && campo.files && campo.files[0] ? campo.files[0] : null;
  }

  function enBase64(archivo) {
    return new Promise(function (bien, mal) {
      if (!archivo) {
        mal(new Error('Falta el Excel: súbalo arriba y vuelva a enviar.'));
        return;
      }
      var lector = new FileReader();
      lector.onload = function () {
        var url = String(lector.result || '');
        bien(url.slice(url.indexOf(',') + 1));
      };
      lector.onerror = function () {
        mal(new Error('No se pudo leer el Excel: vuelva a escogerlo.'));
      };
      lector.readAsDataURL(archivo);
    });
  }

  // Por correo, la carpeta del GI guarda también el PDF que se mandó, con el nombre
  // de la factura, igual que el adjunto. Si no se puede bajar, la carpeta se arma
  // con lo demás y se dice.
  function conElPdfDeLaRespuesta(f, gi, incluir, cr) {
    if (!incluir) return Promise.resolve(gi);
    return api('/glosas/' + f.id + '/dictamen.pdf', { blob: true }).then(
      function (r) {
        var archivos = Array.prototype.slice.call(gi.archivos);
        archivos.push(new File([r.blob], adjuntoDelCorreo(f, cr, gi.consecutivo), { type: 'application/pdf' }));
        return { consecutivo: gi.consecutivo, archivos: archivos };
      },
      function () {
        V2.aviso('El PDF de la respuesta no se pudo agregar a la carpeta del GI: súbalo con «Carpeta del GI».', 'aviso', 12000);
        return gi;
      }
    );
  }

  // Yesid, 24-11-2026: «LA IDEA ES QUE EL MOTOR PIDA ESE DATO CUANDO YA RADIQUE
  // LA RESPUESTA ANTE LA ENTIDAD Y TENGA LA CARPETA CON LOS SOPORTE DE EVIDENCIA
  // TAL CUAL SE LOS PASAMOS EN EL FORMATO QUE SACO LO DE LOS DISPENSARIO». El
  // motor guarda lo subido en <GI>\SOPORTES y arma <GI>.pdf con carátula y pie
  // (G-53); la carpeta baja en un ZIP (app/services/carpeta_del_gi.py).
  function camposDelGI(obligatorio) {
    return (
      '<fieldset class="fx-gi"><legend>Carpeta del GI' + (obligatorio ? '' : ' (si ya tiene el consecutivo)') + '</legend>' +
      // 25-11-2026: el ejemplo era un GI de verdad (GI-33-5751-2026) y se veía como si
      // ya estuviera escrito. Ahora es un molde con rayas, que no se confunde.
      '<label class="v2-campo">Consecutivo del GI o del GR, el que dio el gestor<input name="gi" maxlength="30" autocomplete="off" placeholder="GI-__-____-____"' + (obligatorio ? ' required' : '') + '/></label>' +
      '<label class="v2-campo">Lo que se radicó: el pantallazo del portal o del correo, el PDF de la respuesta, el ZIP…<input name="evidencia" type="file" multiple accept=".png,.jpg,.jpeg,.pdf,.zip,.json,.xml,.msg,.eml,.docx,.doc,.xlsx,.xls,.txt"' + (obligatorio ? ' required' : '') + '/></label>' +
      '<p class="v2-tenue">Queda en la carpeta del GI con su SOPORTES y su PDF, con carátula y el GI y la factura al pie de cada hoja, como los del Dispensario.</p>' +
      '</fieldset>'
    );
  }

  // 04-12-2026. El campo que falta puede estar dentro de un renglón cerrado («¿La radicó
  // usted a mano en el portal?»): se abre y se le pone el cursor, para que el aviso rojo
  // no mande a buscar un campo que no se ve.
  function mostrarElCampo(campo) {
    if (!campo) return;
    var renglon = campo.closest ? campo.closest('details') : null;
    if (renglon && !renglon.open) renglon.open = true;
    if (campo.focus) campo.focus();
  }

  function datosDelGI(form, obligatorio) {
    // 26-11-2026: en mayúsculas, como sale en el asunto del correo. Escrito en
    // minúscula llegaba así a la radicación y a la carpeta del GI.
    var gi = form.gi.value.trim().toUpperCase();
    var archivos = form.evidencia.files;
    if (!gi && !archivos.length) {
      if (obligatorio) throw new Error('Escriba el consecutivo del GI y adjunte lo que se radicó.');
      return null;
    }
    if (!gi) throw new Error('Escriba el consecutivo del GI o del GR que le dio el gestor: el motor no lo inventa.');
    if (!archivos.length) {
      mostrarElCampo(form.evidencia);
      throw new Error('Adjunte lo que se radicó: el pantallazo del portal o del correo, o el PDF de la respuesta.');
    }
    return { consecutivo: gi, archivos: archivos };
  }

  function armarCarpetaDelGI(f, gi) {
    var datos = new FormData();
    datos.append('consecutivo', gi.consecutivo);
    Array.prototype.forEach.call(gi.archivos, function (a) {
      datos.append('archivos', a);
    });
    return api('/glosas/' + f.id + '/carpeta-gi', { method: 'POST', body: datos, blob: true }).then(function (r) {
      var nombre = r.nombre || gi.consecutivo + '.zip';
      V2.bajar(r.blob, nombre);
      var donde = r.cabecera('X-Carpeta-GI');
      var fuera = r.cabecera('X-Fuera-Del-PDF');
      var malos = r.cabecera('X-Danados-GI');
      var yaEstaban = r.cabecera('X-Ya-Estaban-GI');
      // MG-27: si la carátula salió sin el resumen de valores, se dice.
      var sinResumen = r.cabecera('X-Sin-Resumen-GI');
      var texto = 'Carpeta del GI armada' + (donde ? ' en ' + decodeURIComponent(donde) : '') + ', con ' + V2.num(+r.cabecera('X-Hojas-GI') || 0) + ' hoja(s) en su PDF. Se descargó ' + nombre + '.';
      if (yaEstaban) texto += ' Ya estaban en SOPORTES y no se repitieron: ' + decodeURIComponent(yaEstaban) + '.';
      if (fuera) texto += ' Quedaron solo en SOPORTES (no van en el PDF): ' + decodeURIComponent(fuera) + '.';
      if (malos) texto += ' Revise: ' + decodeURIComponent(malos) + '.';
      if (sinResumen) texto += ' ' + decodeURIComponent(sinResumen);
      V2.aviso(texto, malos || sinResumen ? 'aviso' : 'ok', 12000);
    });
  }

  function carpetaDelGI(cont, f) {
    formulario(
      'Carpeta del GI',
      '<p>La respuesta ya está radicada. Escriba el consecutivo que le dio el gestor y adjunte lo que se radicó. Si el GI ya tiene carpeta (otra factura del mismo GI), esto se agrega y su PDF se vuelve a armar con todo.</p>' +
        camposDelGI(true),
      'Armar la carpeta del GI',
      function (form) {
        return armarCarpetaDelGI(f, datosDelGI(form, true)).then(function () {
          recargar(cont, f);
        });
      }
    );
  }

  function cambiarFlujo(cont, f, hacia, etiqueta) {
    formulario(
      etiqueta,
      '<label class="v2-campo">Comentario (opcional)<textarea name="comentario" maxlength="500"></textarea></label>',
      etiqueta,
      function (form) {
        return api('/glosas/' + f.id + '/workflow', {
          method: 'PATCH',
          body: { nuevo_estado: hacia, comentario: form.comentario.value.trim() },
        }).then(function () {
          V2.aviso(etiqueta + ': hecho.', 'ok');
          recargar(cont, f);
        });
      }
    );
  }

  function notaCredito(cont, f) {
    var v = formulario(
      f.caso.numero_nota_credito ? 'Editar la nota crédito' : 'Agregar la nota crédito',
      '<p>La nota crédito de lo aceptado (' + V2.cop(f.valores.aceptado) + '). Si la glosa no estaba aceptada, queda aceptada.</p>' +
        '<label class="v2-campo">N° de la nota crédito<input name="numero" required maxlength="60"/></label>' +
        '<div class="v2-fila"><label class="v2-campo">Fecha<input name="fecha" type="date" value="' + V2.hoyISO() + '"/></label>' +
        '<label class="v2-campo">Valor<input name="valor" inputmode="decimal" placeholder="' + esc(String(Math.round(f.valores.aceptado || 0))) + '"/></label></div>' +
        '<label class="v2-campo">Observación (opcional)<textarea name="obs" maxlength="500"></textarea></label>',
      'Guardar la nota crédito',
      function (form) {
        var valor = form.valor.value.replace(/[^\d,.-]/g, '').replace(/\./g, '').replace(',', '.');
        return api('/glosas/' + f.id + '/nota-credito', {
          method: 'PATCH',
          body: {
            numero_nota: form.numero.value.trim(),
            fecha_nota: form.fecha.value || null,
            valor: valor ? Number(valor) : null,
            observacion: form.obs.value.trim() || null,
          },
        }).then(function () {
          V2.aviso('Nota crédito guardada.', 'ok');
          recargar(cont, f);
        });
      }
    );
    api('/glosas/' + f.id + '/nota-credito')
      .then(function (d) {
        var form = v.cuerpo.querySelector('form');
        if (!d || !form) return;
        if (d.numero_nota || d.numero_nota_credito) form.numero.value = d.numero_nota || d.numero_nota_credito;
        if (d.fecha_nota) form.fecha.value = String(d.fecha_nota).slice(0, 10);
        if (d.valor) form.valor.value = String(Math.round(d.valor));
        if (d.observacion) form.obs.value = d.observacion;
      })
      .catch(function () {});
  }

  function reasignar(cont, f) {
    var v = formulario(
      'Reasignar la glosa',
      '<p>Responsable de hoy: <b>' + esc(f.caso.responsable || 'Sin asignar') + '</b>.</p>' +
        '<label class="v2-campo">Nuevo responsable<select name="email" required><option value="">Cargando…</option></select></label>',
      'Reasignar',
      function (form) {
        var email = form.email.value;
        if (!email) throw new Error('Escoja a quién se la pasa.');
        return api('/glosas/' + f.id + '/asignar', { method: 'PATCH', body: { auditor_email: email } }).then(function () {
          V2.aviso('Glosa reasignada: ahora la ve ' + email + '.', 'ok');
          recargar(cont, f);
        });
      }
    );
    api('/usuarios/asignables')
      .then(function (lista) {
        var sel = v.cuerpo.querySelector('select');
        var gente = (lista || []).filter(function (u) {
          return (u.activo === undefined || u.activo) && ['AUDITOR', 'COORDINADOR', 'SUPER_ADMIN'].indexOf(String(u.rol || '').toUpperCase()) > -1;
        });
        sel.innerHTML = '<option value="">Escoja…</option>' + gente.map(function (u) {
          return '<option value="' + esc(u.email) + '"' + (u.email === f.caso.auditor_email ? ' disabled' : '') + '>' + esc((u.nombre || u.email) + ' · ' + u.email) + '</option>';
        }).join('');
      })
      .catch(function (e) {
        var sel = v.cuerpo.querySelector('select');
        if (sel) sel.innerHTML = '<option value="">' + esc(e.message) + '</option>';
      });
  }

  // 12-11-2026 (PN-35, prueba y error de «Papelera»): la misma pregunta que
  // en la página de siempre. El motor dice cuál glosa es y qué hay que saber
  // antes (si la respuesta ya se radicó, si la entidad ya decidió, si está en
  // conciliación o si tiene nota crédito), y la razón es obligatoria: antes
  // era «recomendada».
  // T3.2 del encargo del 23-11 (y F3 de la revisión del 20-11): «Eliminar» se
  // confirma escribiendo el número de la factura (un clic errado ya no basta), y
  // durante unos segundos se puede deshacer, con la restauración de la Papelera
  // (POST /papelera/{id}/restaurar). El motivo, los avisos de antes y los días
  // para restaurar siguen como estaban, y la ruta del borrado no cambia.
  var SEGUNDOS_PARA_DESHACER = 10;

  // El número que se escribe para confirmar: el de la factura, o el de la glosa
  // si no tiene (el corte del OCR deja «N/A»).
  function numeroParaConfirmar(d, f) {
    var factura = String(d.factura || f.caso.factura || '').trim();
    return factura && factura.toUpperCase() !== 'N/A' ? factura : '#' + f.id;
  }
  function esElMismoNumero(escrito, numero) {
    var limpio = function (x) { return String(x || '').replace(/\s+/g, '').toUpperCase(); };
    return limpio(escrito) === limpio(numero);
  }

  function eliminar(cont, f) {
    api('/glosas/' + f.id + '/antes-de-eliminar')
      .then(function (d) {
        var minimo = d.largo_minimo_del_motivo || 3;
        var dias = d.dias_para_restaurar || 30;
        var numero = numeroParaConfirmar(d, f);
        var deFactura = numero.charAt(0) !== '#';
        var avisos = (d.avisos || []).length
          ? '<div class="v2-error" id="bj-elim-avisos"><b>Antes de eliminarla:</b><ul class="fx-motivos">' +
            d.avisos.map(function (a) { return '<li>' + icono('alerta') + '<span>' + esc(a) + '</span></li>'; }).join('') + '</ul></div>'
          : '';
        formulario(
          'Eliminar la glosa',
          '<p>Factura <b>' + esc(d.factura || f.caso.factura || 'sin número') + '</b>' +
            (d.entidad ? ' · ' + esc(d.entidad) : '') +
            (d.codigo_glosa ? ' · código ' + esc(d.codigo_glosa) : '') +
            ' · <b>' + V2.cop(d.valor_objetado) + '</b></p>' +
            avisos +
            '<p>Pasa a la <b>papelera</b> con todo lo suyo (conceptos, escrito, comentarios y conciliación). Se puede restaurar durante ' + dias + ' días; después se borra para siempre.</p>' +
            '<label class="v2-campo">¿Por qué se elimina? (obligatorio)<input name="motivo" required minlength="' + minimo + '" maxlength="300" autocomplete="off" placeholder="Ej.: se cargó dos veces el mismo Excel"/></label>' +
            '<label class="v2-campo">Para confirmar, escriba el número de la ' + (deFactura ? 'factura' : 'glosa') + ': <b class="v2-mono">' + esc(numero) + '</b>' +
            '<input name="confirmar" required maxlength="40" autocomplete="off" spellcheck="false"/></label>',
          'Eliminar',
          function (form) {
            var motivo = form.motivo.value.replace(/\s+/g, ' ').trim();
            if (motivo.length < minimo) {
              throw new Error('Escriba por qué se elimina (al menos ' + minimo + ' letras). Queda anotado en la papelera y en «Registro de actividad».');
            }
            if (!esElMismoNumero(form.confirmar.value, numero)) {
              throw new Error('El número no coincide: para eliminar esta glosa escriba ' + numero + '. No se borró nada.');
            }
            return api('/glosas/' + f.id + '?motivo=' + encodeURIComponent(motivo), { method: 'DELETE' }).then(function (r) {
              V2.aviso('La glosa quedó en la papelera. Se puede restaurar durante ' + dias + ' días.', 'ok');
              elegida = null;
              fijarDireccion();
              var ficha = cont.querySelector('#bj-ficha');
              ficha.innerHTML = '<div class="v2-panel bj-ficha-vacia">' + V2.vacio('Glosa eliminada', 'Está en «Papelera», en el grupo Administración del menú.') + '</div>';
              ofrecerDeshacer(cont, ficha.querySelector('.bj-ficha-vacia'), r && r.papelera_id, numero);
              cargarCifras(cont);
              cargarLista(cont);
            });
          },
          true
        );
      })
      .catch(function (e) {
        V2.aviso('No se puede eliminar: ' + ((e && e.message) || e), 'error');
      });
  }

  // La barra de «Deshacer» (T3.2): unos segundos para arrepentirse. Después
  // queda el camino de siempre, la Papelera.
  function ofrecerDeshacer(cont, caja, papeleraId, numero) {
    if (!caja || !papeleraId) return;
    var barra = document.createElement('div');
    barra.className = 'bj-deshacer';
    barra.setAttribute('role', 'status');
    barra.innerHTML =
      '<span>' + (numero.charAt(0) === '#' ? 'La glosa <b>' + esc(numero) + '</b>' : 'La glosa de la factura <b>' + esc(numero) + '</b>') +
      ' quedó en la papelera.</span>' +
      '<button type="button" class="btn-secondary btn-sm" data-deshacer>Deshacer</button>' +
      '<span class="v2-tenue" data-cuenta>' + SEGUNDOS_PARA_DESHACER + ' s</span>';
    caja.classList.add('con-deshacer');
    caja.appendChild(barra);
    var quedan = SEGUNDOS_PARA_DESHACER;
    var reloj = setInterval(function () {
      quedan -= 1;
      var cuenta = barra.querySelector('[data-cuenta]');
      if (cuenta) cuenta.textContent = quedan + ' s';
      if (quedan <= 0) {
        clearInterval(reloj);
        barra.remove();
      }
    }, 1000);
    barra.querySelector('[data-deshacer]').onclick = function () {
      clearInterval(reloj);
      this.disabled = true;
      api('/papelera/' + papeleraId + '/restaurar', { method: 'POST' })
        .then(function (r) {
          barra.remove();
          V2.aviso('Se deshizo: la glosa volvió a la bandeja.', 'ok');
          elegida = r && r.nuevo_id ? String(r.nuevo_id) : null;
          fijarDireccion();
          cargarCifras(cont);
          cargarLista(cont);
          if (elegida) abrirFicha(cont, elegida);
        })
        .catch(function (e) {
          // Por ejemplo, si la factura se volvió a cargar (409): se decide en la Papelera.
          barra.classList.add('bj-deshacer-error');
          barra.innerHTML = '<span>No se pudo deshacer: ' + esc((e && e.message) || String(e)) + ' Sigue en «Papelera».</span>';
        });
    };
  }

  // ── Los soportes: primero lo que la glosa necesita (PN-05) ──────────
  function pintarCitasQueFaltan(caja, f) {
    var sc = f.veredicto.soportes_citados;
    var div = caja.querySelector('#fx-citas-faltan');
    var faltan = sc && sc.citas ? sc.citas.filter(function (k) { return !k.hallado; }) : [];
    if (!faltan.length) return;
    div.innerHTML = faltan
      .map(function (k) {
        return (
          '<div class="fx-falta">' + icono('alerta') + '<span><b>' + esc(k.documento) + '</b>: el escrito lo pide y no se halló en los PDF radicados' +
          (k.pista && k.pista.archivo ? '. Puede estar en <span class="v2-mono">' + esc(k.pista.archivo) + '</span>, páginas ' + esc((k.pista.paginas || []).join(', ')) + ': revíselo.' : '.') +
          '</span></div>'
        );
      })
      .join('');
    V2.pintarIconos(div);
  }

  function filaSoporte(s) {
    return (
      '<div class="fx-soporte' + (s.citado ? ' fx-soporte-citado' : s.exigido ? ' fx-soporte-exigido' : '') + '">' +
      icono('pdf', 'fx-soporte-ico') +
      '<div class="fx-soporte-txt"><span class="v2-mono fx-soporte-nombre">' + esc(s.nombre) + '</span>' +
      '<span class="v2-tenue">' + (s.por_que ? esc(s.por_que) + (s.pagina ? ' · página ' + esc(s.pagina) : '') : esc(s.tipo_codigo || 'Otro')) +
      (s.kb ? ' · ' + V2.num(s.kb) + ' KB' : '') + '</span></div>' +
      '<button type="button" class="v2-btn-fila" data-ver-archivo="' + esc(s.nombre) + '"' + (s.pagina ? ' data-pagina="' + esc(s.pagina) + '"' : '') + '>' +
      icono('ojo') + (s.pagina ? 'Ver la página ' + esc(s.pagina) : 'Ver') + '</button>' +
      '<button type="button" class="v2-btn-fila" data-bajar-archivo="' + esc(s.nombre) + '" title="Bajar con su nombre de la Res. 2284">' + icono('descargar') + '<span class="v2-sr">Bajar</span></button>' +
      '</div>'
    );
  }

  // Puro: el aviso de que el motor no alcanza el servidor de soportes (18-11-2026).
  // El PC del motor perdió la entrada a \\Prime y la ficha mostró el error crudo.
  // La lista sale de lo que el motor ya conocía; abrir un archivo no se puede.
  function avisoSinServidorHtml(d) {
    return d && d.sin_servidor
      ? '<div class="v2-estado v2-estado-aviso" role="status">' + esc(d.sin_servidor) + '</div>'
      : '';
  }

  // ── El sello de la evidencia de cada ítem (F2 del plan único, 02-12-2026, PU-32) ──
  // Verificado con soporte, no verificado o refutado, con su motivo; lo arma el
  // motor sin IA al analizar. Es de trabajo interno: nunca va en el papel que se
  // radica, y no frena nada. Si el escrito cambió después, el sello ya no vale y
  // se dice. Los ítems de antes de F2 dicen «Sin sello»: no se adivinan.
  var SELLO_DEL_ITEM = {
    VERIFICADO: { texto: 'Verificado con soporte', tono: 'azul' },
    NO_VERIFICADO: { texto: 'No verificado', tono: 'gris' },
    REFUTADO: { texto: 'Refutado', tono: 'rojo' },
    ESCRITO_CAMBIO: { texto: 'El escrito cambió', tono: 'ambar' },
    SIN_SELLO: { texto: 'Sin sello', tono: 'gris' }
  };

  function selloDelConcepto(s) {
    if (!s || !s.estado) return '';
    var t = SELLO_DEL_ITEM[s.estado] || SELLO_DEL_ITEM.SIN_SELLO;
    var hallados = (s.soportes || []).map(function (h) {
      return esc(h.documento || 'Soporte') + ': ' + esc(h.archivo || '') + (h.pagina ? ', página ' + esc(String(h.pagina)) : '');
    });
    return '<div class="fx-sello" aria-label="Sello de la evidencia">' +
      '<span class="v2-plazo v2-plazo-' + t.tono + '">' + esc(t.texto) + '</span>' +
      (s.motivo ? '<span class="v2-tenue">' + esc(s.motivo) + '</span>' : '') +
      (hallados.length ? '<ul class="fx-sello-soportes">' + hallados.map(function (x) { return '<li>' + x + '</li>'; }).join('') + '</ul>' : '') +
      '</div>';
  }

  // ── El reloj de los cinco hitos (F1 del plan único, 02-12-2026, PU-30) ──
  // Radicar, formular, responder, decidir y pagar, con el estado único: el plazo
  // del HUS más urgente que siga abierto. Los de la entidad se ven, pero no
  // prenden la alarma (PU-30.3), así que su chapa va siempre en gris. Con la
  // bandera RELOJ_CINCO_HITOS apagada la ruta dice «encendido: false» y aquí no
  // se pinta nada (PU-30.5). Los colores son los del plazo de siempre.
  var ESTADO_DEL_HITO = {
    corriendo: 'Corriendo',
    vencido: 'Vencido',
    a_tiempo: 'A tiempo',
    tarde: 'Tarde',
    sin_dato: 'Sin dato',
    no_aplica: 'No aplica',
    cerrado_sin_fecha: 'Cerrado sin fecha',
    sin_fecha_de_pago: 'Sin fecha de pago'
  };

  function chapaDelHito(h) {
    if (h.de_quien === 'HUS' && (h.estado === 'corriendo' || h.estado === 'vencido')) return plazo(h.dias_restantes);
    var tono = h.de_quien === 'HUS' && h.estado === 'tarde' ? 'ambar' : h.estado === 'a_tiempo' ? 'azul' : 'gris';
    return '<span class="v2-plazo v2-plazo-' + tono + '">' + esc(ESTADO_DEL_HITO[h.estado] || h.estado) + '</span>';
  }

  function pintarReloj(r) {
    var manda = null;
    (r.hitos || []).forEach(function (h) { if (h.clave === r.manda) manda = h; });
    var cabeza = manda
      ? plazo(manda.dias_restantes) + ' <b>' + esc(r.texto) + '</b>'
      : '<span class="v2-plazo v2-plazo-gris">Al día</span> <span class="v2-tenue">' + esc(r.texto) + '</span>';
    var filas = (r.hitos || []).map(function (h) {
      return '<li class="fx-hito">' + chapaDelHito(h) + '<div><b>' + h.numero + '. ' + esc(h.nombre) + '</b>' +
        '<span class="v2-tenue"> · ' + (h.de_quien === 'HUS' ? 'el HUS' : 'la entidad') + ' · ' + h.dias_habiles +
        ' días hábiles desde ' + esc(h.desde) + ' · ' + esc(h.fuente) + '</span>' +
        '<p>' + esc(h.texto) + '</p></div></li>';
    }).join('');
    return '<section class="fx-sec fx-reloj" aria-label="Los cinco plazos de la factura">' +
      '<h3>Los cinco plazos de la factura' + (r.glosas > 1 ? ' (' + r.glosas + ' glosas)' : '') + '</h3>' +
      '<p class="fx-reloj-manda">' + cabeza + '</p><ol class="fx-hitos">' + filas + '</ol></section>';
  }

  function cargarReloj(caja, f) {
    var sitio = caja.querySelector('#fx-reloj');
    if (!sitio) return;
    api('/bandeja-glosas/' + f.id + '/reloj')
      .then(function (r) {
        sitio.innerHTML = r && r.encendido ? pintarReloj(r) : '';
      })
      .catch(function (e) {
        sitio.innerHTML = '<section class="fx-sec fx-reloj"><h3>Los cinco plazos de la factura</h3>' +
          '<p class="v2-tenue">No se pudo leer el reloj de la factura: ' + esc((e && e.message) || 'sin respuesta del motor') + '.</p></section>';
      });
  }

  // ── La ficha del pagador (F3 del plan único, 02-12-2026) ──
  // Qué exige la entidad de la glosa: formato, soportes, canal, plazo y
  // cláusula, y debajo de cada dato el archivo de donde salió. La ruta solo
  // lee y nunca trae usuarios ni claves. Si el motor no tiene a la entidad en
  // ningún registro, dice «Sin ficha» y dónde la buscó: ni tarjeta vacía ni error.
  var TITULO_FICHA_DEL_PAGADOR = '<h3>Lo que exige la entidad</h3>';

  function renglonDeLaFicha(r) {
    return '<p class="fx-pagador-dato">' + esc(r.texto) +
      '<small class="v2-tenue fx-pagador-fuente">De ' + esc(r.archivo) + (r.detalle ? ' · ' + esc(r.detalle) : '') + '</small></p>';
  }

  function pintarFichaDelPagador(d) {
    if (!d.con_ficha) {
      return TITULO_FICHA_DEL_PAGADOR +
        '<div class="v2-estado v2-estado-aviso" role="status">' + esc(d.sin_ficha || 'Sin ficha.') + '</div>' +
        ((d.revisados || []).length
          ? '<p class="v2-tenue">Se buscó en: ' + d.revisados.map(esc).join(' · ') + '.</p>'
          : '');
    }
    var avisos = (d.avisos || []).map(function (a) {
      return '<div class="v2-estado v2-estado-aviso" role="note">' + esc(a) + '</div>';
    }).join('');
    var campos = (d.campos || []).map(function (c) {
      var cuerpo = (c.renglones || []).length
        ? c.renglones.map(renglonDeLaFicha).join('')
        : '<p class="fx-pagador-dato v2-tenue">' + esc(c.sin_dato || 'Sin dato.') + '</p>';
      return '<div class="fx-pagador-campo"><dt>' + esc(c.titulo) + '</dt><dd>' + cuerpo + '</dd></div>';
    }).join('');
    return TITULO_FICHA_DEL_PAGADOR + avisos + '<dl class="fx-pagador-campos">' + campos + '</dl>';
  }

  function cargarFichaDelPagador(caja, f) {
    var sitio = caja.querySelector('#fx-pagador');
    if (!sitio) return;
    api('/bandeja-glosas/' + f.id + '/ficha-del-pagador')
      .then(function (d) {
        if (!sitio.isConnected) return;
        sitio.innerHTML = pintarFichaDelPagador(d || {});
      })
      .catch(function (e) {
        if (!sitio.isConnected) return;
        sitio.innerHTML = TITULO_FICHA_DEL_PAGADOR +
          '<p class="v2-tenue">No se pudo leer la ficha de la entidad: ' + esc((e && e.message) || 'sin respuesta del motor') + '.</p>';
      });
  }

  function cargarSoportes(caja, f) {
    var div = caja.querySelector('#fx-soportes');
    api('/bandeja-glosas/' + f.id + '/soportes')
      .then(function (d) {
        if (!d.soportes.length) {
          div.innerHTML = avisoSinServidorHtml(d) + '<p class="v2-tenue">' + esc(d.motivo || 'No hay soportes.') + '</p>' + pintarNormas(d.normas_del_hospital);
          V2.pintarIconos(div);
          activarSoportes(div, f);
          return;
        }
        var necesarios = d.soportes.filter(function (s) { return s.citado || s.exigido; });
        var demas = d.soportes.filter(function (s) { return !s.citado && !s.exigido; });
        var html = avisoSinServidorHtml(d);
        if (necesarios.length) {
          html += necesarios.map(filaSoporte).join('');
        } else {
          html += '<p class="fx-sin-necesarios">' +
            (d.exige && d.exige.length
              ? 'La causal pide ' + esc(d.exige.join(' y ')) + ', y no está entre los PDF radicados de la factura.'
              : 'El escrito no cita soportes y la causal no pide un documento que el índice reconozca. Revise los de la factura.') +
            '</p>';
        }
        if (demas.length) {
          html += '<details class="fx-demas"' + (necesarios.length ? '' : ' open') + '><summary>Los demás soportes de la factura (' + demas.length + ')</summary>' +
            demas.map(filaSoporte).join('') + '</details>';
        }
        if (d.repetidos) html += '<p class="v2-tenue fx-nota">' + d.repetidos + (d.repetidos === 1 ? ' archivo repetido' : ' archivos repetidos') + ' en el índice no se muestran dos veces.</p>';
        if (d.construyendo) html += '<p class="v2-tenue fx-nota">El índice de soportes se está actualizando: puede faltar algún archivo nuevo.</p>';
        html += pintarNormas(d.normas_del_hospital);
        div.innerHTML = html;
        V2.pintarIconos(div);
        activarSoportes(div, f);
      })
      .catch(function (e) {
        V2.error(div, e, function () {
          cargarSoportes(caja, f);
        });
      });
  }

  // Fase 4 (03-11-2026). Yesid: «en la parte donde dice soporte que necesita la
  // glosa se deberian colocar esos soportes […] y […] el pdf con los valores de
  // estos materiales de osteosintesis». Salen de la carpeta de resoluciones del
  // servidor de cartera, con los candados de /bandeja-glosas/{id}/norma.
  function pintarNormas(normas) {
    if (!normas || !normas.length) return '';
    return '<div class="fx-normas-hus"><h4>Resoluciones del hospital para adjuntar</h4>' +
      normas.map(function (n) {
        return '<div class="fx-norma-hus"><div><b>' + esc(n.numero) + '</b>' + (n.fecha ? ' · ' + esc(n.fecha) : '') + '</div>' +
          '<div class="v2-tenue">' + esc(n.tema || '') + (n.vigencia ? ' · ' + esc(n.vigencia) : '') + '</div>' +
          n.archivos.map(function (a) {
            var datos = ' data-clave="' + esc(n.clave) + '" data-cual="' + esc(a.cual) + '" data-nombre="' + esc(a.nombre) + '"';
            return '<div class="fx-norma-archivo"><span>' + esc(a.etiqueta) + '</span> ' +
              (a.esta
                ? '<button type="button" class="v2-btn-fila" data-ver-norma' + datos + '>' + icono('ojo') + 'Ver</button> ' +
                  '<button type="button" class="v2-btn-fila" data-bajar-norma' + datos + '>' + icono('descargar') + 'Bajar</button>'
                : '<span class="v2-tenue">no está en la carpeta del servidor (' + esc(a.nombre) + ')</span>') +
              '</div>';
          }).join('') + '</div>';
      }).join('') +
      (normas.length > 1 ? '<p class="v2-tenue fx-nota">Va primero la que rige hoy. La que se adjunta es la que regía el día del servicio.</p>' : '') +
      '</div>';
  }

  function urlNorma(f, b) {
    return '/bandeja-glosas/' + f.id + '/norma?clave=' + encodeURIComponent(b.getAttribute('data-clave')) +
      '&cual=' + encodeURIComponent(b.getAttribute('data-cual'));
  }

  function activarSoportes(div, f) {
    div.querySelectorAll('[data-ver-norma]').forEach(function (b) {
      b.onclick = function () {
        verEnVisor(b.getAttribute('data-nombre'), urlNorma(f, b), null);
      };
    });
    div.querySelectorAll('[data-bajar-norma]').forEach(function (b) {
      b.onclick = function () {
        b.disabled = true;
        api(urlNorma(f, b), { blob: true })
          .then(function (r) {
            V2.bajar(r.blob, b.getAttribute('data-nombre'));
          })
          .catch(function (e) {
            V2.aviso(e.message, 'error');
          })
          .then(function () {
            b.disabled = false;
          });
      };
    });
    div.querySelectorAll('[data-ver-archivo]').forEach(function (b) {
      b.onclick = function () {
        verSoporte(f, b.getAttribute('data-ver-archivo'), b.getAttribute('data-pagina'));
      };
    });
    div.querySelectorAll('[data-bajar-archivo]').forEach(function (b) {
      b.onclick = function () {
        var nombre = b.getAttribute('data-bajar-archivo');
        b.disabled = true;
        api('/soportes-auto/archivo?factura=' + encodeURIComponent(f.caso.factura) + '&nombre=' + encodeURIComponent(nombre), { blob: true })
          .then(function (r) {
            // Con su nombre de la Res. 2284 (EPI_…, HEV_…): el que piden los portales.
            V2.bajar(r.blob, nombre);
          })
          .catch(function (e) {
            V2.aviso(e.message, 'error');
          })
          .then(function () {
            b.disabled = false;
          });
      };
    });
  }

  function cerrarVisor() {
    if (urlVisor) {
      URL.revokeObjectURL(urlVisor);
      urlVisor = null;
    }
  }

  // El PDF en un visor grande, abierto en la página que cita el escrito.
  function verSoporte(f, nombre, pagina) {
    verEnVisor(nombre, '/soportes-auto/archivo?factura=' + encodeURIComponent(f.caso.factura) + '&nombre=' + encodeURIComponent(nombre), pagina);
  }

  function verEnVisor(nombre, url, pagina) {
    var v = V2.ventana(nombre + (pagina ? ' · página ' + pagina : ''), V2.cargando('Abriendo ' + nombre + '…'), { ancha: true, alCerrar: cerrarVisor });
    v.cuerpo.parentNode.classList.add('fx-visor-ventana');
    api(url, { blob: true })
      .then(function (r) {
        cerrarVisor();
        urlVisor = URL.createObjectURL(r.blob);
        var esPdf = /\.pdf$/i.test(nombre) || (r.blob.type || '').indexOf('pdf') > -1;
        v.cuerpo.innerHTML =
          (esPdf ? '<iframe class="v2-visor" title="' + esc(nombre) + '"></iframe>' : '<p class="v2-tenue">Este archivo no se puede ver aquí: bájelo.</p>') +
          '<div class="v2-ventana-pie"><button type="button" class="btn-primary" id="fx-visor-bajar">' + icono('descargar') + 'Bajar ' + esc(nombre) + '</button></div>';
        var marco = v.cuerpo.querySelector('iframe');
        if (marco) marco.src = urlVisor + (pagina ? '#page=' + encodeURIComponent(pagina) : '');
        v.cuerpo.querySelector('#fx-visor-bajar').onclick = function () {
          V2.bajar(r.blob, nombre);
        };
      })
      .catch(function (e) {
        V2.error(v.cuerpo, e);
      });
  }

  function buscarEnviadas(caja, f) {
    var div = caja.querySelector('#fx-enviadas');
    div.innerHTML = V2.cargando('Buscando en las carpetas de las respuestas enviadas…');
    api('/bandeja-glosas/' + f.id + '/respuestas-enviadas')
      .then(function (d) {
        var archivos = d.archivos || [];
        if (!archivos.length) {
          div.innerHTML = '<p class="v2-tenue">' + esc(d.detalle || 'No hay nada enviado de esta factura.') + '</p>';
          return;
        }
        div.innerHTML =
          (d.consecutivos && d.consecutivos.length ? '<p class="v2-tenue">Consecutivo: ' + esc(d.consecutivos.join(', ')) + '</p>' : '') +
          archivos
            .map(function (a) {
              return (
                '<div class="fx-soporte">' + icono('enviar', 'fx-soporte-ico') + '<div class="fx-soporte-txt"><span class="v2-mono fx-soporte-nombre">' + esc(a.nombre) +
                '</span><span class="v2-tenue">' + esc(a.mes) + ' ' + esc(a.anio) + '</span></div>' +
                '<button type="button" class="v2-btn-fila" data-enviado="' + esc(a.id) + '" data-nombre="' + esc(a.nombre) + '">' + icono('descargar') + 'Bajar</button></div>'
              );
            })
            .join('');
        V2.pintarIconos(div);
        div.querySelectorAll('[data-enviado]').forEach(function (b) {
          b.onclick = function () {
            b.disabled = true;
            api('/bandeja-glosas/' + f.id + '/respuesta-enviada?archivo=' + encodeURIComponent(b.getAttribute('data-enviado')), { blob: true })
              .then(function (r) {
                V2.bajar(r.blob, b.getAttribute('data-nombre'));
              })
              .catch(function (e) {
                V2.aviso(e.message, 'error');
              })
              .then(function () {
                b.disabled = false;
              });
          };
        });
      })
      .catch(function (e) {
        V2.error(div, e);
      });
  }

  V2.pantalla('bandeja', { titulo: 'Bandeja de glosas', mostrar: mostrar });
})();
