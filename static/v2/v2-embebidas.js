/* ═══════════════════════════════════════════════════════════════════
   LAS PANTALLAS DE SIEMPRE, DENTRO DE ESTA PÁGINA (30-10-2026, PN-18)

   Yesid, con la página nueva abierta: «no quiero que si le doy analizar
   glosa se salga y me lleve a otro lado quiero una fusion, union todo en
   una sola pagina la unica que van a otras paginas son PREAUDITORIA Y
   IMPORTAR RECEPCION ESTA ULTIMA ME GUSTARIA FUSIONARLA, UNIFICARLA Y QUE
   SE VEA MEJOR TODO EN UNA SOLA PAGINA».

   Las pantallas que esta página todavía no tiene propias (Analizar glosa,
   Conciliación, Objeciones DGH, Contratos, Normatividad, Configuración y
   todo lo de «Más herramientas») se muestran AQUÍ, en un marco al lado del
   contenido, con la misma dirección de esta página (#/analizar,
   #/conciliacion…). Adentro va la página de siempre sin su cabecera ni su
   menú (static/embebida.js). La importación de la recepción va en su propio
   marco (#/importar-recepcion). La pre-auditoría sigue en su página (PN-13).

   · Cada marco se carga UNA vez: pasar de una pantalla a otra no recarga
     nada, solo le dice a la página de adentro cuál abrir.
   · El puente son mensajes del mismo origen (postMessage): «ir»,
     «responder» y «tema» hacia adentro; «lista», «pantalla», «sin-sesion» y
     «abrir» hacia acá.
   · Al salir se cierran los marcos: se cargaron con la sesión que se cierra.

   Las pantallas se van rehaciendo propias una por una (el plan, sección 4);
   la que pase a ser propia sale de esta lista.
   ═══════════════════════════════════════════════════════════════════ */
(function () {
  'use strict';

  // Las de la página de siempre, con su título. Las del menú, las de «Más
  // herramientas» y las que solo se abren por un enlace (Alertas, Plata
  // recuperada…). Los ids son los de static/index.html.
  var DE_SIEMPRE = {
    analizar: 'Analizar glosa',
    'glosas-adres': 'Glosas ADRES',
    conciliacion: 'Conciliaciones',
    'objeciones-dgh': 'Objeciones DGH',
    contratos: 'Contratos y tarifas',
    tarifas: 'Contratos y tarifas',
    'consulta-normativa': 'Liquidador de tarifas',
    normas: 'Normas',
    usuarios: 'Configuración',
    inteligencia: 'Inteligencia',
    plata: 'Plata recuperada',
    alertas: 'Alertas',
    gold: 'Plantillas Gold',
    'resumen-mes': 'Resumen del mes',
    'gobierno-ia': 'Gobierno IA',
  };
  // Las del menú que son de la página de siempre (las `propia`, como el
  // Validador RIPS, son pantallas de esta página). Desde el 09-11-2026 el menú
  // va por etapas (PN-26) y ya no hay «Más herramientas»: es una sola lista.
  (V2.MENU || []).forEach(function (h) {
    if (!h.propia) DE_SIEMPRE[h.id] = h.t;
  });

  var MARCOS = {
    clasica: { base: '/clasica?embebida=1', titulo: 'La página de siempre' },
    recepcion: { base: '/importar-recepcion?embebida=1', titulo: 'Importar recepción' },
  };
  var estado = {}; // marco → {el, listo, pendiente}
  var actual = null; // {marco, id}

  function caja() {
    return document.getElementById('v2-marcos');
  }

  // Lo que se le dice a la de adentro del aspecto: el modo oscuro y el tema
  // de temporada ('halloween', 'navidad'… o '' si no va ninguno).
  function aspecto() {
    var clave = '';
    try {
      if (window._temaFestivoActual && typeof _claveDelTema === 'function') clave = _claveDelTema(window._temaFestivoActual);
    } catch (e) {}
    return { oscuro: document.body.classList.contains('dark'), festivo: clave };
  }
  function avisarAspecto() {
    Object.keys(estado).forEach(function (m) {
      if (estado[m].listo) avisar(m, 'tema', aspecto());
    });
  }

  function avisar(marco, tipo, datos) {
    var e = estado[marco];
    if (!e || !e.el || !e.el.contentWindow) return;
    e.el.contentWindow.postMessage({ motor: 'nueva', tipo: tipo, datos: datos || {} }, location.origin);
  }

  // E2 del lote (16-12-2026): «Analizar estas N» de la Bandeja llega con ?cola=1,2,3
  // (los números de las glosas). La de adentro las analiza una tras otra.
  function colaDe(params) {
    var c = params && params.get('cola');
    if (!c || !/^\d+(,\d+)*$/.test(c)) return null;
    return c.split(',').map(Number).slice(0, 300);
  }

  function crear(marco, id, params) {
    var c = caja();
    var url = MARCOS[marco].base;
    var responder = params && params.get('responder');
    if (responder && /^\d+$/.test(responder)) url += '&responder=' + responder;
    if (marco === 'clasica' && id) url += '#' + encodeURIComponent(id);
    var el = document.createElement('iframe');
    el.className = 'v2-marco';
    el.title = MARCOS[marco].titulo;
    el.setAttribute('data-marco', marco);
    el.src = url;
    c.appendChild(el);
    estado[marco] = { el: el, listo: false, pendiente: null };
  }

  function mostrar(marco, id, params) {
    var c = caja();
    if (!c) return;
    c.classList.remove('oculto');
    // Con una pantalla de siempre a la vista, el bombillo de arriba se esconde:
    // adentro va el suyo (13-11-2026, PN-37).
    document.body.classList.add('v2-con-marco');
    actual = { marco: marco, id: id };
    var e = estado[marco];
    // PN-48 (19-11-2026): desde la ficha de una glosa, Conciliaciones llega con
    // la entidad puesta en el calendario.
    var entidad = (params && params.get('entidad')) || '';
    var cola = marco === 'clasica' ? colaDe(params) : null;
    if (!e || !e.el) {
      crear(marco, id, params);
      if (entidad && marco === 'clasica') estado[marco].pendiente = ['ir', { id: id, entidad: entidad }];
      if (cola) estado[marco].pendiente = ['cola', { ids: cola }];
    } else if (marco === 'clasica') {
      var responder = params && params.get('responder');
      var orden = cola
        ? ['cola', { ids: cola }]
        : responder && /^\d+$/.test(responder)
          ? ['responder', { id: responder }]
          : ['ir', { id: id, entidad: entidad }];
      if (e.listo) avisar(marco, orden[0], orden[1]);
      else e.pendiente = orden; // se manda cuando la de adentro diga «lista»
    }
    // La cola se entrega una vez: sin ella en la dirección, recargar no la repite.
    if (cola) history.replaceState(null, '', location.pathname + location.search + '#/' + id);
    Array.prototype.forEach.call(c.querySelectorAll('.v2-marco'), function (f) {
      f.classList.toggle('oculto', f.getAttribute('data-marco') !== marco);
    });
  }

  function esconder() {
    var c = caja();
    if (c) c.classList.add('oculto');
    document.body.classList.remove('v2-con-marco');
    actual = null;
  }

  function cerrarTodos() {
    Object.keys(estado).forEach(function (m) {
      if (estado[m].el) estado[m].el.remove();
    });
    estado = {};
    esconder();
  }

  V2.marcos = { mostrar: mostrar, esconder: esconder, cerrarTodos: cerrarTodos, avisarAspecto: avisarAspecto, DE_SIEMPRE: DE_SIEMPRE };

  // Lo que dice la página de adentro.
  window.addEventListener('message', function (ev) {
    if (ev.origin !== location.origin) return;
    var m = ev.data || {};
    if (m.motor !== 'embebida') return;
    var marco = Object.keys(estado).filter(function (k) {
      return estado[k].el && estado[k].el.contentWindow === ev.source;
    })[0];
    if (!marco) return;
    var datos = m.datos || {};
    if (m.tipo === 'lista') {
      var e = estado[marco];
      e.listo = true;
      avisar(marco, 'tema', aspecto());
      if (e.pendiente) {
        avisar(marco, e.pendiente[0], e.pendiente[1]);
        e.pendiente = null;
      }
    } else if (m.tipo === 'pantalla') {
      // Cambió la pantalla por dentro (un «Responder», un atajo): la
      // dirección y el menú de aquí la siguen, sin volver a pedirla.
      if (marco !== 'clasica' || !DE_SIEMPRE[datos.id] || !actual || actual.marco !== 'clasica') return;
      if (actual.id === datos.id) return;
      actual.id = datos.id;
      history.replaceState(null, '', location.pathname + location.search + '#/' + datos.id);
      // El menú marca la nueva y, si está en un grupo plegado, lo abre. Y
      // cuenta como abierta (PN-26: qué pantalla abre cada rol).
      V2.marcarEnElMenu(datos.id);
      V2.contarUso(datos.id);
      document.title = DE_SIEMPRE[datos.id] + ' — Motor de Glosas';
    } else if (m.tipo === 'cola') {
      // E2 del lote: terminó la lista de la Bandeja. El detalle lo dice el letrero de adentro.
      var n = Number(datos.total) || 0;
      V2.aviso(
        'Terminó la lista de la Bandeja: ' + (Number(datos.hechas) || 0) + ' de ' + n + ' glosas analizadas' +
          (datos.fallas ? '; ' + datos.fallas + ' sin analizar (el letrero de «Analizar» dice cuáles).' : '.'),
        datos.fallas ? 'aviso' : 'ok',
        12000
      );
    } else if (m.tipo === 'sin-sesion') {
      V2.salir('Su sesión terminó. Vuelva a entrar.');
    } else if (m.tipo === 'abrir') {
      abrir(String(datos.url || ''));
    }
  });

  // Un enlace que la de adentro no abre en el marco (static/embebida.js).
  function abrir(url) {
    var u;
    try {
      u = new URL(url, location.href);
    } catch (e) {
      return;
    }
    if (u.origin !== location.origin) return;
    var vieja = (u.hash || '').match(/^#([A-Za-z][\w-]*)$/);
    if ((u.pathname === '/' || u.pathname === '/v2' || u.pathname === '/clasica') && vieja) V2.ir('#/' + vieja[1]);
    else if (u.pathname === '/' || u.pathname === '/v2') V2.ir(u.hash && u.hash.indexOf('#/') === 0 ? u.hash : '#/inicio');
    else if (u.pathname === '/importar-recepcion') V2.ir('#/importar-recepcion');
    else if (u.pathname === '/importar-masiva') V2.ir('#/importacion-masiva');
    else location.href = u.pathname + u.search + u.hash;
  }

  // El modo oscuro de aquí lo sigue la de adentro (los dos guardan «dark»).
  // Se vigila la clase de <body> y no el clic del botón: el botón cambia su
  // dibujo al hacer clic, y el clic llegaba desde un dibujo que ya no está.
  var oscuroAntes = null;
  new MutationObserver(function () {
    var oscuro = document.body.classList.contains('dark');
    if (oscuro === oscuroAntes) return;
    oscuroAntes = oscuro;
    avisarAspecto();
  }).observe(document.body, { attributes: true, attributeFilter: ['class'] });

  // Las pantallas: una por cada una de la página de siempre, y la recepción.
  function sinPermiso(cont, titulo, id) {
    cont.classList.remove('oculto');
    esconder();
    // 13-11-2026 (PN-37): decía siempre «Pídale a coordinación el permiso»,
    // también a coordinación y en las pantallas que son solo de administración.
    var h = id && typeof id === 'object' ? id : V2.pantallaDelMenu && id ? V2.pantallaDelMenu(id) : null;
    var deQuien = h && h.quien === 'admin' ? 'Es solo de administración.'
      : h && h.quien === 'coord' ? 'Es de coordinación y administración.'
      : 'Si la necesita, pídasela a coordinación.';
    cont.innerHTML = V2.cabeza(titulo, '') + V2.vacio('Esta pantalla no está en su menú', deQuien);
  }
  function puedeVer(id) {
    // 12-11-2026 (PN-36): las tres que coordinación abre desde «Expediente»
    // (PN-16) no están en su menú, pero son suyas. Al recargar la página en una
    // de ellas decía «Esta pantalla no está en su menú».
    if (V2.seAbreDesdeExpediente && V2.seAbreDesdeExpediente(id)) return true;
    var h = V2.pantallaDelMenu ? V2.pantallaDelMenu(id) : null;
    if (h && V2.veLaHerramienta) return V2.veLaHerramienta(h);
    if (id === 'importar-recepcion') return V2.esCoordinacion(); // como en el menú
    return true;
  }
  Object.keys(DE_SIEMPRE).forEach(function (id) {
    V2.pantalla(id, {
      titulo: DE_SIEMPRE[id],
      enMarco: true,
      mostrar: function (cont, params) {
        if (!puedeVer(id)) return sinPermiso(cont, DE_SIEMPRE[id], id);
        mostrar('clasica', id, params);
      },
    });
  });
  V2.pantalla('importar-recepcion', {
    titulo: 'Importar recepción',
    enMarco: true,
    mostrar: function (cont) {
      if (!puedeVer('importar-recepcion')) return sinPermiso(cont, 'Importar recepción', { quien: 'coord' });
      mostrar('recepcion', 'importar-recepcion');
    },
  });
})();
