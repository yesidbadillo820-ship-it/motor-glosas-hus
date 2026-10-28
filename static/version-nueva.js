/* ═══════════════════════════════════════════════════════════════════
   VERSIÓN NUEVA DEL MOTOR: LA PÁGINA SE RECARGA SOLA (28-10-2026, MP-14)

   Yesid, el 28-10-2026: «como hacemos para que en todos los pc donde esten
   trabajando se les reinicie a la fuerza la pagina para que puedan ver las
   actualizaciones?».

   El PC de cartera se actualiza solo (tools/autodeploy_motor_local.cmd), pero
   las pantallas que ya estaban abiertas seguían con la versión vieja. El motor
   avisaba «Nueva versión disponible» con «Después» y «↻ Recargar», solo en la
   página principal, y la gente le daba «Después». La Pre-auditoría y las demás
   páginas ni avisaban.

   Ahora TODAS las páginas cargan este archivo, y hacen esto:
   · Cada 30 segundos, y al volver a la pestaña, preguntan /sistema/version.
   · La versión nueva cuenta cuando cambió el código Y el motor ya se reinició
     con él (proceso_arrancado_en), y se vio igual dos veces seguidas. Entre el
     «git reset» y el reinicio el disco ya es nuevo y el motor sigue viejo: si
     la página se recargaba ahí, caía con el motor apagado. Si solo cambió la
     documentación, el motor no se reinicia y no hay nada que recargar.
   · También cuenta como versión nueva que el navegador cambie de service
     worker por su cuenta (la primera vez que llega uno nuevo): esa página
     traía los estilos y el JavaScript del viejo. Una vez por pestaña.
   · Antes de recargar le pide al service worker que se actualice
     (registration.update()), para que la recarga traiga los estilos y el
     JavaScript nuevos. Ver static/sw.js: la cabecera azul del 28-10.
   · Si no hay nada a medias, recarga sola, con un aviso corto: «El motor se
     actualizó: recargando…». Espera a que la persona deje de tocar la página
     unos segundos (lo propuso Claude: no se le cambia la pantalla bajo el
     clic).
   · Si hay algo a medias, deja un aviso fijo, sin «Después», con «Recargar
     ahora» y un botón para minimizarlo, y recarga en cuanto quede libre.
     «A medias» es:
       - CORRIENDO: un análisis o un lote, un trabajo «por detrás», una subida
         de archivo, una consulta al motor que no ha terminado (lo dice cada
         página con SDS_VERSION.corriendo, y aquí se cuentan las consultas);
       - SIN ENVIAR: texto escrito en un campo, o un archivo escogido o
         soltado, que todavía no se mandó al motor, o que el motor rechazó; y
         lo que cada página diga con SDS_VERSION.aMedias (en el motor, el
         dictamen que está en pantalla).
     Si nadie toca la pantalla en 10 minutos y no hay nada CORRIENDO, recarga.
   · Antes de recargar guarda todo lo escrito que sigue sin enviar (los campos
     con id) y lo devuelve al volver. Una glosa pegada no se pierde, ni un
     formulario a medio llenar. Lo que no se puede guardar (un archivo
     escogido) lo dice: al volver, un aviso pide escogerlo otra vez.
   · No recarga en bucle: si ya recargó por esa versión y el motor sigue
     diciendo otra, no vuelve a intentarlo en esa pestaña.

   La decisión la toma el navegador con lo que ve en su propia página. El
   servidor también sabe si hay alguien trabajando (/sistema/ocupacion), pero
   eso es de todos los usuarios juntos: no dice qué tiene a medias ESTA
   pestaña.

   Lo comprueban tests/test_frontend/test_la_pagina_se_recarga_sola.py y
   test_service_worker_no_cachea_la_api.py.
   ═══════════════════════════════════════════════════════════════════ */

(function () {
  'use strict';
  if (window.SDS_VERSION) return; // cargado dos veces: una sola lógica

  // Los tiempos, en milisegundos. Las pruebas los acortan con
  // window.SDS_VERSION_TIEMPOS antes de cargar el archivo.
  var T = {
    cada: 30000, // cada cuánto se pregunta la versión
    confirmar: 5000, // la versión nueva se vuelve a preguntar antes de creerla
    tic: 2000, // mientras espera, cada cuánto mira si ya quedó libre
    pausa: 20000, // sin tocar la página, para recargar cuando no hay nada a medias
    aviso: 3000, // lo que dura «recargando…» antes de recargar
    inactivo: 600000, // 10 min sin tocar nada: recarga aunque haya algo sin enviar
    getLargo: 3000, // una consulta GET cuenta como trabajo si lleva esto o más
    peticionVieja: 1200000, // una consulta colgada 20 min ya no detiene la recarga
    envioTrasAccion: 2000, // lo mandado hasta 2 s después de un clic o un Enter
    foco: 5000, // al volver a la pestaña, no se pregunta más de una vez en esto
    esperaSW: 6000, // tope para que el service worker se actualice
    restaurarMax: 1800000, // lo guardado al recargar vale media hora
    restaurarEspera: 4000, // un campo que la página pinta un poco después
    swBucle: 600000, // por cambio de service worker, una recarga en 10 min
  };
  try {
    var ajustes = window.SDS_VERSION_TIEMPOS;
    if (ajustes && typeof ajustes === 'object') {
      Object.keys(ajustes).forEach(function (k) {
        if (k in T && typeof ajustes[k] === 'number') T[k] = ajustes[k];
      });
    }
  } catch (_) {}

  var CLAVE_RECARGA = 'sds_version_recargo';
  var CLAVE_CAMPOS = 'sds_version_campos';
  var CLAVE_SW = 'sds_version_sw';

  function leer(clave) {
    try {
      var crudo = window.sessionStorage.getItem(clave);
      return crudo ? JSON.parse(crudo) : null;
    } catch (_) {
      return null;
    }
  }
  function escribir(clave, valor) {
    try {
      window.sessionStorage.setItem(clave, JSON.stringify(valor));
    } catch (_) {}
  }
  function borrar(clave) {
    try {
      window.sessionStorage.removeItem(clave);
    } catch (_) {}
  }

  // ── 1. Lo que la página está mandando al motor ──────────────────────
  // Se envuelve fetch y XMLHttpRequest UNA vez, aquí, antes que el resto de la
  // página. Así cuenta toda consulta presente y futura, sin tocar las 300 que
  // hace el motor.
  var fetchOriginal = typeof window.fetch === 'function' ? window.fetch.bind(window) : null;
  var enVuelo = {};
  var nPeticion = 0;
  var ultimaAccion = 0; // último clic, Enter o formulario mandado
  var ultimoEnvio = 0; // la acción más reciente cuyo envío el motor ACEPTÓ
  var ultimoToque = Date.now(); // última vez que la persona tocó la página

  function esSubida(cuerpo) {
    try {
      return (
        (typeof FormData !== 'undefined' && cuerpo instanceof FormData) ||
        (typeof Blob !== 'undefined' && cuerpo instanceof Blob)
      );
    } catch (_) {
      return false;
    }
  }

  // Lo que la página manda sola para MOSTRAR algo no es enviar: no guarda
  // nada. La vista previa de «Analizar glosa» sale 450 ms después de escribir
  // o de cambiar la entidad: pegar la glosa y escoger la EPS con un clic la
  // daba por enviada, y la recarga la borraba (revisión del 28-10).
  var NO_ES_ENVIO = /\/(preview|dedupe-check)\/?(\?|#|$)/i;

  function empezo(metodo, cuerpo, url) {
    var id = ++nPeticion;
    var ahora = Date.now();
    var escribe = metodo !== 'GET' && metodo !== 'HEAD';
    var envia = escribe && !NO_ES_ENVIO.test(String(url || ''));
    // Lo que se manda justo después de un clic o un Enter es lo que la persona
    // envió: el texto que escribió ANTES de ese clic deja de estar «sin
    // enviar»... pero solo si el motor lo acepta (ver termino). Lo escrito
    // después del clic sigue sin enviar, aunque la página mande algo sola
    // mientras se escribe (la vista previa): por eso se anota la hora del clic
    // y no la de la consulta.
    var accion = envia && ahora - ultimaAccion <= T.envioTrasAccion && ultimaAccion > ultimoEnvio ? ultimaAccion : 0;
    enVuelo[id] = { desde: ahora, escribe: escribe, subida: esSubida(cuerpo), accion: accion };
    return id;
  }
  // Revisión del 28-10: el envío se daba por hecho al SALIR la consulta. Si el
  // motor lo rechazaba (un 422 al analizar, un 400 al crear un usuario, un 409
  // al registrar un oficio) y la persona se quedaba leyendo el error, la página
  // se recargaba y borraba la factura, las fechas y los PDF. Ahora solo cuenta
  // como enviado lo que el motor aceptó.
  function termino(id, bien) {
    var p = enVuelo[id];
    delete enVuelo[id];
    if (bien && p && p.accion > ultimoEnvio) ultimoEnvio = p.accion;
  }

  if (fetchOriginal) {
    window.fetch = function (entrada, opciones) {
      var metodo = 'GET';
      var url = '';
      try {
        metodo = String(
          (opciones && opciones.method) || (entrada && typeof entrada === 'object' && entrada.method) || 'GET'
        ).toUpperCase();
        url = typeof entrada === 'string' ? entrada : String((entrada && entrada.url) || entrada || '');
      } catch (_) {}
      var id = empezo(metodo, opciones && opciones.body, url);
      var promesa;
      try {
        promesa = fetchOriginal(entrada, opciones);
      } catch (e) {
        termino(id, false);
        throw e;
      }
      return promesa.then(
        function (r) {
          termino(id, !!(r && r.ok));
          return r;
        },
        function (e) {
          termino(id, false);
          throw e;
        }
      );
    };
  }

  var XHR = window.XMLHttpRequest;
  if (XHR && XHR.prototype && XHR.prototype.open && XHR.prototype.send) {
    var abrirXhr = XHR.prototype.open;
    var mandarXhr = XHR.prototype.send;
    XHR.prototype.open = function (metodo, url) {
      this.__sdsMetodo = String(metodo || 'GET').toUpperCase();
      this.__sdsUrl = String(url || '');
      return abrirXhr.apply(this, arguments);
    };
    XHR.prototype.send = function (cuerpo) {
      var xhr = this;
      var id = empezo(xhr.__sdsMetodo || 'GET', cuerpo, xhr.__sdsUrl);
      var fin = function () {
        var estado = Number(xhr.status) || 0;
        termino(id, estado >= 200 && estado < 400);
        xhr.removeEventListener('loadend', fin);
      };
      xhr.addEventListener('loadend', fin);
      try {
        return mandarXhr.apply(this, arguments);
      } catch (e) {
        termino(id, false);
        throw e;
      }
    };
  }

  // ── 2. Lo que la persona escribió y no ha mandado ───────────────────
  var escritos = [];
  var TIPOS_DE_TEXTO = /^(text|email|number|tel|url|date|datetime-local|month|time|week|file)$/;
  // Lo que se escribe aquí no se copia al navegador, aunque no sea type=password.
  var CAMPO_SECRETO = /clave|contrase|passw|token|secret|api.?key/i;

  function esCampo(el) {
    if (!el || el.nodeType !== 1) return false;
    if (el.closest && el.closest('[data-version-ignora]')) return false;
    if (el.isContentEditable) return true;
    if (el.tagName === 'TEXTAREA') return true;
    if (el.tagName !== 'INPUT') return false;
    // La búsqueda y la clave no son trabajo que se pierda.
    return TIPOS_DE_TEXTO.test(String(el.type || 'text').toLowerCase());
  }
  function esArchivo(el) {
    return el.tagName === 'INPUT' && String(el.type).toLowerCase() === 'file';
  }
  function tieneAlgo(el) {
    if (esArchivo(el)) return !!(el.files && el.files.length);
    if (el.isContentEditable && el.tagName !== 'INPUT' && el.tagName !== 'TEXTAREA') {
      return String(el.textContent || '').trim() !== '';
    }
    return String(el.value || '').trim() !== '';
  }
  // Se puede guardar y devolver: texto de un campo con id, que no sea secreto.
  function seGuarda(el) {
    if (esArchivo(el) || !el.id) return false;
    if (el.tagName !== 'INPUT' && el.tagName !== 'TEXTAREA') return false;
    return !CAMPO_SECRETO.test(el.id + ' ' + ((el.getAttribute && el.getAttribute('name')) || ''));
  }
  // Cómo se llama el campo para la persona: su rótulo, o lo que dice adentro.
  function etiquetaDe(el) {
    var t = '';
    try {
      if (el.labels && el.labels.length) t = el.labels[0].textContent;
    } catch (_) {}
    if (!t && el.getAttribute) {
      t = el.getAttribute('aria-label') || el.getAttribute('placeholder') || el.getAttribute('title') || el.getAttribute('name') || '';
    }
    t = String(t || '').replace(/\s+/g, ' ').trim();
    return t.length > 50 ? t.slice(0, 47) + '…' : t;
  }
  function nombreDe(el) {
    return etiquetaDe(el) || el.id || 'un campo';
  }
  function nombresDeArchivos(el) {
    var lista = [];
    try {
      for (var i = 0; i < el.files.length; i++) lista.push('«' + el.files[i].name + '»');
    } catch (_) {}
    return lista.join(', ');
  }
  function anotarEscrito(el) {
    el.__sdsEscrito = Math.max(Date.now(), ultimoEnvio + 1);
    if (escritos.indexOf(el) < 0) escritos.push(el);
  }
  function camposSinEnviar() {
    escritos = escritos.filter(function (el) {
      return el.isConnected !== false;
    });
    return escritos.filter(function (el) {
      if (el.disabled) return false;
      if (!(el.__sdsEscrito > ultimoEnvio)) return false;
      return tieneAlgo(el);
    });
  }
  // ¿Detiene la recarga? Lo que se pierde, siempre. El texto que se guarda y
  // vuelve solo, si se ve: un texto viejo en un panel que ya no está en
  // pantalla (un filtro de otra sección, el correo del ingreso) dejaba la
  // página esperando todo el día; igual se guarda y vuelve.
  function seVe(el) {
    try {
      return typeof el.getClientRects !== 'function' || el.getClientRects().length > 0;
    } catch (_) {
      return true;
    }
  }
  function detiene(el) {
    return !seGuarda(el) || seVe(el);
  }
  // Lo que se pierde al recargar: un archivo escogido, o lo escrito en un
  // campo que no se puede guardar.
  function loQueSePierde(campos) {
    var pierde = [];
    campos.forEach(function (el) {
      if (seGuarda(el)) return;
      if (esArchivo(el)) {
        var donde = etiquetaDe(el);
        pierde.push('volver a escoger el archivo ' + nombresDeArchivos(el) + (donde ? ' (en «' + donde + '»)' : ''));
      }
      else pierde.push('volver a escribir lo de «' + nombreDe(el) + '»');
    });
    return pierde;
  }

  function tocar() {
    ultimoToque = Date.now();
  }
  function accion() {
    ultimaAccion = Date.now();
    ultimoToque = ultimaAccion;
  }
  function oir(objetivo, tipo, fn) {
    try {
      objetivo.addEventListener(tipo, fn, true);
    } catch (_) {}
  }
  oir(document, 'input', function (e) {
    if (!e.isTrusted) return;
    tocar();
    if (esCampo(e.target)) anotarEscrito(e.target);
  });
  oir(document, 'change', function (e) {
    if (!e.isTrusted) return;
    if (esCampo(e.target)) anotarEscrito(e.target);
  });
  // Un archivo SOLTADO en una casilla: la página lo pone en el campo sin el
  // evento «change» (revisión del 28-10, la hoja de trabajo en «Armar el
  // acta»). Se anota el campo de archivo de la casilla donde cayó; la página
  // lo pone ahí justo después. Si la casilla no tiene campo (la importación
  // masiva guarda el archivo aparte), lo dice la propia página con aMedias.
  oir(document, 'drop', function (e) {
    if (!e.isTrusted) return;
    tocar();
    try {
      var dt = e.dataTransfer;
      if (!dt || !dt.files || !dt.files.length) return;
      var t = e.target && e.target.nodeType === 1 ? e.target : e.target && e.target.parentElement;
      var zona = t && t.closest ? t.closest('[ondrop]') || t : null;
      var campo = zona && zona.querySelector ? zona.querySelector('input[type=file]') : null;
      if (campo && esCampo(campo)) anotarEscrito(campo);
    } catch (_) {}
  });
  oir(document, 'click', function (e) {
    if (e.isTrusted) accion();
  });
  oir(document, 'submit', function (e) {
    if (e.isTrusted) accion();
  });
  oir(document, 'keydown', function (e) {
    if (!e.isTrusted) return;
    if (e.key === 'Enter') accion();
    else tocar();
  });
  // El «scroll» no cuenta: también lo dispara la página sola (al bajar hasta
  // el resultado), y una animación que se mueva la tendría «en uso» siempre.
  // La rueda, las teclas y el dedo sí son de la persona.
  ['pointerdown', 'wheel', 'touchstart'].forEach(function (tipo) {
    oir(document, tipo, function (e) {
      if (e.isTrusted) tocar();
    });
  });

  // ── 3. Lo que cada página dice que está haciendo ────────────────────
  var queCorre = [];
  var queQueda = [];
  var queAvisar = [];

  function preguntar(lista) {
    var motivos = [];
    lista.forEach(function (fn) {
      try {
        var m = fn();
        if (m) motivos.push(String(m));
      } catch (_) {}
    });
    return motivos;
  }

  function ocupacion(ahora) {
    var corriendo = preguntar(queCorre);
    var subidas = 0;
    var consultas = 0;
    Object.keys(enVuelo).forEach(function (id) {
      var p = enVuelo[id];
      var edad = ahora - p.desde;
      if (edad >= T.peticionVieja) return; // colgada: no detiene para siempre
      if (p.subida) subidas++;
      else if (p.escribe || edad >= T.getLargo) consultas++;
    });
    if (subidas) corriendo.push(subidas === 1 ? 'un archivo que se está subiendo' : subidas + ' archivos que se están subiendo');
    if (consultas) corriendo.push(consultas === 1 ? 'una respuesta del motor que no ha llegado' : consultas + ' respuestas del motor que no han llegado');
    var aMedias = preguntar(queQueda);
    var campos = camposSinEnviar();
    var detienen = campos.filter(detiene);
    if (detienen.length) {
      aMedias.push(
        detienen.some(esArchivo) ? 'un archivo o un texto que todavía no se ha enviado' : 'texto escrito que todavía no se ha enviado'
      );
    }
    return {
      corriendo: corriendo,
      aMedias: aMedias,
      seGuardan: campos.filter(seGuarda).length,
      pierde: loQueSePierde(campos),
    };
  }

  // recargar | esperar, y por qué.
  function decidir(ahora) {
    var o = ocupacion(ahora);
    var d;
    if (o.corriendo.length) d = { recargar: false, corriendo: true, por: o.corriendo.concat(o.aMedias) };
    else if (o.aMedias.length) {
      if (ahora - ultimoToque >= T.inactivo) d = { recargar: true, por: o.aMedias, inactivo: true };
      else d = { recargar: false, por: o.aMedias };
    } else if (ahora - ultimoToque < T.pausa) d = { recargar: false, por: ['lo que está haciendo en la pantalla'] };
    else d = { recargar: true, por: [] };
    d.seGuardan = o.seGuardan;
    d.pierde = o.pierde;
    return d;
  }

  // ── 4. La versión ───────────────────────────────────────────────────
  var base = null; // lo que tenía el motor cuando se abrió la página
  var candidata = null; // lo nuevo, visto una vez
  var nueva = null; // lo nuevo, confirmado
  var recargando = false;
  var reloj = null;
  var avisoReloj = null;
  var preguntando = null;
  var porFoco = 0;

  function conTope(promesa, ms) {
    return new Promise(function (ok) {
      var listo = false;
      var t = setTimeout(function () {
        if (!listo) {
          listo = true;
          ok(null);
        }
      }, ms);
      promesa.then(
        function (v) {
          if (listo) return;
          listo = true;
          clearTimeout(t);
          ok(v);
        },
        function () {
          if (listo) return;
          listo = true;
          clearTimeout(t);
          ok(null);
        }
      );
    });
  }

  function revisar() {
    if (!fetchOriginal || recargando) return Promise.resolve();
    if (preguntando) return preguntando;
    preguntando = conTope(
      fetchOriginal('/sistema/version', { cache: 'no-store', headers: { Accept: 'application/json' } }).then(function (r) {
        return r && r.ok ? r.json() : null;
      }),
      8000
    ).then(function (d) {
      preguntando = null;
      if (d) recibir(d);
    });
    return preguntando;
  }

  function recibir(d) {
    var commit = String((d && (d.commit_full || d.commit)) || '');
    // «dev» o vacío: el motor no pudo leer su versión (por ejemplo, a mitad
    // del git reset). Eso no es una versión nueva.
    if (!commit || commit === 'dev') return;
    var proceso = d.proceso_arrancado_en != null ? String(d.proceso_arrancado_en) : '';
    if (!base) {
      base = { commit: commit, proceso: proceso };
      // La marca de la recarga anterior solo se guarda si el motor sigue
      // diciendo lo mismo que antes de recargar: esa recarga no tomó, y por
      // esa versión no se vuelve a recargar (sin bucle).
      var antes = leer(CLAVE_RECARGA);
      if (antes && antes.de !== commit) borrar(CLAVE_RECARGA);
      return;
    }
    if (nueva) return;
    if (commit === base.commit) {
      candidata = null;
      if (proceso) base.proceso = proceso; // se reinició sin código nuevo
      return;
    }
    // Código nuevo en el disco, pero el motor que contesta es el mismo de
    // antes: o falta el reinicio, o solo cambió la documentación. No hay nada
    // nuevo que recargar todavía.
    if (base.proceso && proceso && proceso === base.proceso) {
      candidata = null;
      return;
    }
    if (candidata && candidata.commit === commit && candidata.proceso === proceso) {
      candidata = null;
      llegoVersionNueva({ commit: commit, proceso: proceso, corto: String(d.commit || commit.slice(0, 7)) });
      return;
    }
    candidata = { commit: commit, proceso: proceso };
    setTimeout(revisar, T.confirmar);
  }

  function llegoVersionNueva(v) {
    var antes = leer(CLAVE_RECARGA);
    if (antes && antes.a === v.commit) {
      // Ya se recargó por esta versión y el motor volvió a decir otra: no se
      // insiste, para no recargar en bucle.
      nueva = v;
      nueva.sinReintento = true;
      try {
        console.warn('[SDS_VERSION] ya se recargó por ' + v.corto + ' y no tomó: no se vuelve a intentar en esta pestaña.');
      } catch (_) {}
      return;
    }
    nueva = v;
    actualizarServiceWorker().then(function () {
      if (recargando) return;
      empezarAEsperar();
    });
  }

  function empezarAEsperar() {
    intentar();
    if (!reloj) reloj = setInterval(intentar, T.tic);
  }

  // El service worker se actualiza ANTES de recargar: si no, la recarga la
  // atiende el viejo, que da los estilos y el JavaScript de su caché (la
  // cabecera azul del 28-10).
  function actualizarServiceWorker() {
    try {
      var sw = navigator.serviceWorker;
      if (!sw || typeof sw.getRegistration !== 'function') return Promise.resolve();
      var trabajo = sw.getRegistration().then(function (reg) {
        if (!reg || typeof reg.update !== 'function') return null;
        return Promise.resolve(reg.update()).then(function () {
          var nuevo = reg.installing || reg.waiting;
          if (!nuevo || typeof nuevo.addEventListener !== 'function') return null;
          return new Promise(function (ok) {
            nuevo.addEventListener('statechange', function () {
              if (nuevo.state === 'activated' || nuevo.state === 'redundant') ok(null);
            });
          });
        });
      });
      return conTope(trabajo, T.esperaSW);
    } catch (_) {
      return Promise.resolve();
    }
  }

  // LA PRIMERA VEZ (revisión del 28-10). Una pestaña con el service worker
  // viejo recarga (con «↻ Recargar» del aviso de antes, o a mano): el HTML
  // llega nuevo, pero el CSS y el JS los da el viejo de su copia. Segundos
  // después el navegador instala el nuevo, que toma el control
  // («controllerchange»)... y la página seguía con los estilos viejos hasta la
  // versión siguiente. Ahora ese cambio cuenta como una versión nueva, con las
  // mismas esperas, y una sola vez por pestaña (sin bucle). Si la página no
  // venía de un service worker (la primera visita, o Ctrl+Shift+R), no hay
  // nada viejo que cambiar. Si la recarga ya la pidió la versión nueva (que
  // también cambia de service worker), no se cuenta dos veces.
  var swAlCargar = false;
  try {
    swAlCargar = !!(navigator.serviceWorker && navigator.serviceWorker.controller);
  } catch (_) {}
  function cambioDeServiceWorker() {
    if (!swAlCargar || recargando || nueva) return;
    var antes = leer(CLAVE_SW);
    if (antes && Date.now() - Number(antes.t || 0) < T.swBucle) {
      try {
        console.warn('[SDS_VERSION] el service worker cambió otra vez: no se vuelve a recargar por eso en esta pestaña.');
      } catch (_) {}
      return;
    }
    nueva = { commit: base ? base.commit : '', proceso: base ? base.proceso : '', corto: '', sw: true };
    empezarAEsperar();
  }
  try {
    navigator.serviceWorker.addEventListener('controllerchange', cambioDeServiceWorker);
  } catch (_) {}

  function intentar() {
    if (recargando || !nueva || nueva.sinReintento) return;
    var d = decidir(Date.now());
    if (d.recargar) {
      if (!avisoReloj) {
        mostrarRecargando();
        avisoReloj = setTimeout(function () {
          avisoReloj = null;
          if (decidir(Date.now()).recargar) recargar();
          else intentar();
        }, T.aviso);
      }
      return;
    }
    if (avisoReloj) {
      clearTimeout(avisoReloj);
      avisoReloj = null;
    }
    quitar('sds-version-recargando');
    mostrarAvisoFijo(d);
  }

  // Antes de recargar: TODO lo escrito que sigue sin enviar (revisión del
  // 28-10: antes solo la caja de la glosa, y aun ya enviada). Lo ya enviado no
  // se guarda: una glosa ya analizada no vuelve a la caja como «sin enviar»
  // para que la analicen otra vez; lo que la página quiera decir de ella va
  // en las notas (SDS_VERSION.alRecargar).
  function guardarCampos() {
    var campos = {};
    var nombres = {};
    var hay = false;
    camposSinEnviar().forEach(function (el) {
      if (!seGuarda(el)) return;
      campos[el.id] = el.value;
      nombres[el.id] = nombreDe(el);
      hay = true;
    });
    var pierde = loQueSePierde(camposSinEnviar());
    var notas = preguntar(queAvisar);
    if (hay || pierde.length || notas.length) {
      escribir(CLAVE_CAMPOS, {
        ruta: location.pathname,
        t: Date.now(),
        campos: campos,
        nombres: nombres,
        pierde: pierde,
        notas: notas,
      });
    }
  }

  function recargar() {
    if (recargando) return;
    recargando = true;
    if (reloj) clearInterval(reloj);
    guardarCampos();
    if (nueva && nueva.sw) escribir(CLAVE_SW, { t: Date.now() });
    else escribir(CLAVE_RECARGA, { de: base && base.commit, a: nueva && nueva.commit, t: Date.now() });
    try {
      location.reload();
    } catch (_) {}
  }

  function recargarAhora() {
    var d = decidir(Date.now());
    var partes = [];
    if (d.corriendo) partes.push('Todavía está corriendo: ' + d.por[0] + '. Si recarga ahora, eso se corta.');
    if (d.pierde.length) partes.push('Si recarga ahora, habrá que ' + d.pierde.join('; ') + '.');
    if (partes.length) {
      var ok = true;
      try {
        ok = window.confirm(
          partes.join('\n\n') +
            (d.seGuardan ? '\n\nLo escrito sin enviar se guarda y vuelve solo.' : '') +
            '\n\n¿Recargar de todos modos?'
        );
      } catch (_) {}
      if (!ok) return;
    }
    recargar();
  }

  // ── 5. Lo que se ve ─────────────────────────────────────────────────
  function estilos() {
    if (document.getElementById('sds-version-estilos')) return;
    var s = document.createElement('style');
    s.id = 'sds-version-estilos';
    s.textContent =
      '.sds-version-aviso{position:fixed;right:16px;bottom:16px;z-index:9998;max-width:min(360px,calc(100vw - 32px));' +
      'box-sizing:border-box;background:var(--sds-blue-900,#1e3a8a);color:#fff;padding:14px 16px;' +
      'border-radius:var(--sds-radius-lg,12px);box-shadow:var(--sds-shadow-lg,0 10px 30px rgba(0,0,0,.25));' +
      'font-family:Inter,system-ui,sans-serif;font-size:.85rem;line-height:1.4;display:flex;flex-direction:column;gap:8px}' +
      '.sds-version-aviso b{font-size:.92rem}' +
      '.sds-version-cabeza{display:flex;align-items:center;justify-content:space-between;gap:10px}' +
      '.sds-version-aviso .sds-version-por,.sds-version-aviso .sds-version-guarda{font-size:.78rem;opacity:.92}' +
      '.sds-version-aviso .sds-version-commit{font-family:ui-monospace,monospace;background:rgba(255,255,255,.18);' +
      'padding:1px 6px;border-radius:4px;margin-left:4px}' +
      '.sds-version-aviso button{align-self:flex-end;background:#fff;color:var(--sds-blue-900,#1e3a8a);border:0;' +
      'padding:6px 14px;border-radius:var(--sds-radius-md,8px);font-weight:700;font-size:.8rem;cursor:pointer}' +
      '.sds-version-aviso button.sds-version-min-btn{align-self:auto;background:transparent;color:#fff;' +
      'border:1px solid rgba(255,255,255,.55);padding:2px 9px;font-size:.78rem;line-height:1.2}' +
      '.sds-version-aviso button:focus-visible{outline:2px solid #fff;outline-offset:2px}' +
      // Minimizado: solo la cabecera, como una pastilla. La recarga sigue en
      // pie (no es «Después»); solo deja ver lo que tapaba.
      '.sds-version-aviso.sds-version-min{padding:6px 8px 6px 12px;gap:0}' +
      '.sds-version-aviso.sds-version-min>:not(.sds-version-cabeza){display:none}' +
      '.sds-version-aviso.sds-version-min b{font-size:.8rem}' +
      '.sds-version-recargando{position:fixed;left:50%;bottom:24px;transform:translateX(-50%);z-index:9999;' +
      'max-width:calc(100vw - 32px);box-sizing:border-box;background:var(--sds-gray-900,#0f172a);color:#fff;' +
      'padding:10px 18px;border-radius:var(--sds-radius-md,8px);box-shadow:var(--sds-shadow-md,0 4px 12px rgba(0,0,0,.2));' +
      'font-family:Inter,system-ui,sans-serif;font-size:.85rem}' +
      '.sds-version-aviso textarea{width:100%;box-sizing:border-box;min-height:56px;max-height:120px;font:inherit;' +
      'font-size:.75rem;color:#0f172a;background:#fff;border:0;border-radius:6px;padding:6px}' +
      '@media print{.sds-version-aviso,.sds-version-recargando{display:none !important}}';
    (document.head || document.body).appendChild(s);
  }

  function quitar(id) {
    var el = document.getElementById(id);
    if (el && el.parentNode) el.parentNode.removeChild(el);
  }

  function nodo(tipo, clase, texto) {
    var el = document.createElement(tipo);
    if (clase) el.className = clase;
    if (texto) el.textContent = texto;
    return el;
  }

  function mostrarRecargando() {
    if (!document.body) return;
    estilos();
    quitar('sds-version-aviso');
    quitarEspacio();
    if (document.getElementById('sds-version-recargando')) return;
    var el = nodo('div', 'sds-version-recargando', 'El motor se actualizó: recargando…');
    el.id = 'sds-version-recargando';
    el.setAttribute('role', 'status');
    document.body.appendChild(el);
  }

  // Revisión del 28-10: el aviso tapaba el último botón del dictamen («Ver
  // detalle» del piloto automático) hasta 10 minutos, en el escritorio y en el
  // celular, y la página ya no bajaba más. Dos arreglos:
  // · mientras el aviso está puesto, el panel que se desplaza debajo de él
  //   (distinto en cada pantalla: se busca el que está ahí) recibe espacio
  //   abajo del alto del aviso, para que lo último suba por encima;
  // · el aviso se puede minimizar, y queda como una pastilla.
  var espaciados = [];
  function hacerEspacio(caja) {
    try {
      var r = caja.getBoundingClientRect();
      if (!r || !r.height) return;
      var pila = document.elementsFromPoint(r.left + r.width / 2, r.top + r.height / 2) || [];
      var debajo = null;
      for (var i = 0; i < pila.length; i++) {
        if (!caja.contains(pila[i])) {
          debajo = pila[i];
          break;
        }
      }
      var panel = null;
      for (var n = debajo; n && n !== document.body && n !== document.documentElement; n = n.parentElement) {
        var cs = getComputedStyle(n);
        if (/(auto|scroll)/.test(cs.overflowY) && n.scrollHeight > n.clientHeight) {
          panel = n;
          break;
        }
      }
      panel = panel || document.body;
      if (panel.__sdsPad == null) {
        panel.__sdsPad = parseFloat(getComputedStyle(panel).paddingBottom) || 0;
        panel.__sdsPadAntes = panel.style.paddingBottom;
        espaciados.push(panel);
      }
      var quiere = Math.ceil(panel.__sdsPad + r.height + 24) + 'px';
      if (panel.style.paddingBottom !== quiere) panel.style.paddingBottom = quiere;
    } catch (_) {}
  }
  function quitarEspacio() {
    espaciados.forEach(function (n) {
      try {
        n.style.paddingBottom = n.__sdsPadAntes || '';
        n.__sdsPad = null;
      } catch (_) {}
    });
    espaciados = [];
  }

  var minimizado = false;
  function ponerMinimizado(caja, boton) {
    if (minimizado) caja.classList.add('sds-version-min');
    else caja.classList.remove('sds-version-min');
    boton.textContent = minimizado ? 'Abrir' : 'Minimizar';
    boton.setAttribute('aria-expanded', minimizado ? 'false' : 'true');
    boton.setAttribute('aria-label', minimizado ? 'Abrir el aviso de la versión nueva' : 'Minimizar el aviso');
  }

  function mostrarAvisoFijo(d) {
    if (!document.body) return;
    estilos();
    var por = d.por || [];
    var texto = por.length ? 'Está esperando a que termine: ' + por.join('; ') + '.' : '';
    var guarda = [];
    if (d.seGuardan) guarda.push('Lo escrito sin enviar se guarda y vuelve solo al recargar.');
    if (d.pierde && d.pierde.length) guarda.push('Al recargar habrá que ' + d.pierde.join('; ') + '.');
    var caja = document.getElementById('sds-version-aviso');
    if (!caja) {
      caja = nodo('div', 'sds-version-aviso');
      caja.id = 'sds-version-aviso';
      caja.setAttribute('role', 'status');
      caja.setAttribute('aria-live', 'polite');
      caja.setAttribute('data-version-ignora', '1');
      var cabeza = nodo('div', 'sds-version-cabeza');
      var titulo = nodo('b', '', '↻ El motor se actualizó');
      // El número de la versión es para el administrador (06-10-2026).
      if (String(window.USER_ROL || '').toUpperCase() === 'SUPER_ADMIN' && nueva && nueva.corto) {
        titulo.appendChild(nodo('span', 'sds-version-commit', nueva.corto));
      }
      cabeza.appendChild(titulo);
      var min = nodo('button', 'sds-version-min-btn', '');
      min.type = 'button';
      min.id = 'sds-version-minimizar';
      min.addEventListener('click', function () {
        minimizado = !minimizado;
        ponerMinimizado(caja, min);
        hacerEspacio(caja);
      });
      cabeza.appendChild(min);
      caja.appendChild(cabeza);
      caja.appendChild(nodo('div', '', 'La página se recargará sola apenas termine lo que está haciendo.'));
      var lineaGuarda = nodo('div', 'sds-version-guarda', '');
      lineaGuarda.id = 'sds-version-guarda';
      caja.appendChild(lineaGuarda);
      var motivo = nodo('div', 'sds-version-por', '');
      motivo.id = 'sds-version-por';
      caja.appendChild(motivo);
      var boton = nodo('button', '', 'Recargar ahora');
      boton.type = 'button';
      boton.id = 'sds-version-recargar';
      boton.addEventListener('click', recargarAhora);
      caja.appendChild(boton);
      ponerMinimizado(caja, min);
      document.body.appendChild(caja);
    }
    var lugar = document.getElementById('sds-version-por');
    if (lugar && lugar.textContent !== texto) lugar.textContent = texto;
    var lugarGuarda = document.getElementById('sds-version-guarda');
    var textoGuarda = guarda.join(' ');
    if (lugarGuarda && lugarGuarda.textContent !== textoGuarda) lugarGuarda.textContent = textoGuarda;
    hacerEspacio(caja);
  }

  function mostrarRecuperado() {
    if (!document.body) return;
    estilos();
    var el = nodo('div', 'sds-version-recargando', 'El motor se actualizó. Se recuperó lo que había escrito.');
    el.id = 'sds-version-recuperado';
    el.setAttribute('role', 'status');
    document.body.appendChild(el);
    setTimeout(function () {
      quitar('sds-version-recuperado');
    }, 8000);
  }

  // Al volver, lo que la persona tiene que saber se queda en pantalla hasta
  // que diga «Entendido»: pudo haber estado fuera los 10 minutos.
  function mostrarAlVolver(lineas, sueltos) {
    if (!document.body) return;
    estilos();
    quitar('sds-version-al-volver');
    var caja = nodo('div', 'sds-version-aviso');
    caja.id = 'sds-version-al-volver';
    caja.setAttribute('role', 'status');
    caja.setAttribute('data-version-ignora', '1');
    caja.appendChild(nodo('b', '', '↻ El motor se actualizó y la página se recargó'));
    lineas.forEach(function (l) {
      caja.appendChild(nodo('div', '', l));
    });
    sueltos.forEach(function (s) {
      caja.appendChild(nodo('div', 'sds-version-por', 'No se pudo devolver solo lo escrito en «' + s.nombre + '». Aquí está, para copiarlo:'));
      var t = nodo('textarea', '', '');
      t.readOnly = true;
      t.value = s.valor;
      caja.appendChild(t);
    });
    var boton = nodo('button', '', 'Entendido');
    boton.type = 'button';
    boton.id = 'sds-version-entendido';
    boton.addEventListener('click', function () {
      quitar('sds-version-al-volver');
    });
    caja.appendChild(boton);
    document.body.appendChild(caja);
  }

  // ── 6. Al volver de la recarga: lo escrito vuelve a su campo ────────
  // Vuelve al campo con el mismo id si la persona no ha escrito ahí desde que
  // abrió la página: así no se pisa lo nuevo, pero sí lo que la página pone
  // sola al abrir (la fecha y hora de ahora en «Registrar oficio»). Un campo
  // que la página pinta un poco después se espera unos segundos; si no
  // aparece, el texto se muestra para copiarlo.
  function restaurarCampos() {
    var guardado = leer(CLAVE_CAMPOS);
    if (!guardado) return;
    borrar(CLAVE_CAMPOS);
    if (guardado.ruta !== location.pathname) return;
    if (!(Date.now() - Number(guardado.t || 0) < T.restaurarMax)) return;
    var porPoner = guardado.campos || {};
    var nombres = guardado.nombres || {};
    var puestos = [];
    var sueltos = [];
    var desde = Date.now();
    function poner() {
      Object.keys(porPoner).forEach(function (id) {
        var valor = porPoner[id];
        var el = document.getElementById(id);
        if (!el || typeof valor !== 'string') return;
        delete porPoner[id];
        var nombre = nombres[id] || nombreDe(el);
        if (String(el.value || '') === valor) {
          anotarEscrito(el);
          puestos.push(nombre);
          return;
        }
        if (escritos.indexOf(el) >= 0 && String(el.value || '').trim()) {
          sueltos.push({ nombre: nombre, valor: valor });
          return;
        }
        el.value = valor;
        anotarEscrito(el); // sigue sin enviar: la próxima versión también lo espera
        puestos.push(nombre);
        try {
          el.dispatchEvent(new Event('input', { bubbles: true }));
        } catch (_) {}
      });
    }
    function terminar() {
      Object.keys(porPoner).forEach(function (id) {
        if (typeof porPoner[id] === 'string') sueltos.push({ nombre: nombres[id] || id, valor: porPoner[id] });
      });
      var lineas = [];
      if (puestos.length) lineas.push('Se recuperó lo que había escrito en: «' + puestos.join('», «') + '».');
      (guardado.notas || []).forEach(function (n) {
        lineas.push(String(n));
      });
      if ((guardado.pierde || []).length) lineas.push('Hay que ' + guardado.pierde.join('; ') + '.');
      if (!sueltos.length && lineas.length === 1 && puestos.length) mostrarRecuperado();
      else if (lineas.length || sueltos.length) mostrarAlVolver(lineas, sueltos);
    }
    poner();
    if (!Object.keys(porPoner).length) return terminar();
    var r = setInterval(function () {
      poner();
      if (!Object.keys(porPoner).length || Date.now() - desde >= T.restaurarEspera) {
        clearInterval(r);
        terminar();
      }
    }, 250);
  }

  function alVolver() {
    if (document.visibilityState === 'hidden') return;
    var ahora = Date.now();
    if (ahora - porFoco < T.foco) return;
    porFoco = ahora;
    revisar();
    if (nueva) intentar();
  }

  function arrancar() {
    restaurarCampos();
    revisar();
    setInterval(revisar, T.cada);
    try {
      document.addEventListener('visibilitychange', alVolver);
      window.addEventListener('focus', alVolver);
    } catch (_) {}
  }

  window.SDS_VERSION = {
    // fn() devuelve el nombre de lo que está corriendo, o '' si nada.
    corriendo: function (fn) {
      if (typeof fn === 'function') queCorre.push(fn);
    },
    // fn() devuelve el nombre de lo que quedó a medias, o '' si nada.
    aMedias: function (fn) {
      if (typeof fn === 'function') queQueda.push(fn);
    },
    // fn() devuelve una frase para decir al volver de la recarga (por ejemplo,
    // dónde quedó guardada la glosa que estaba en pantalla), o '' si nada.
    alRecargar: function (fn) {
      if (typeof fn === 'function') queAvisar.push(fn);
    },
    // El motor contestó bien al envío, pero lo que se mandó no salió (el
    // análisis falló después, por detrás): lo escrito dentro de `raiz` (o en
    // toda la página) vuelve a contar como sin enviar.
    sinEnviar: function (raiz) {
      escritos.forEach(function (el) {
        if (!raiz || (raiz.contains && raiz.contains(el))) anotarEscrito(el);
      });
    },
    revisar: revisar,
    recargarAhora: recargarAhora,
    estado: function () {
      return {
        base: base,
        candidata: candidata,
        nueva: nueva,
        recargando: recargando,
        decision: decidir(Date.now()),
      };
    },
  };

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', arrancar);
  } else {
    arrancar();
  }
})();
