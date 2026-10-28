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
   · Antes de recargar le pide al service worker que se actualice
     (registration.update()), para que la recarga traiga los estilos y el
     JavaScript nuevos. Ver static/sw.js: la cabecera azul del 28-10.
   · Si no hay nada a medias, recarga sola, con un aviso corto: «El motor se
     actualizó: recargando…». Espera a que la persona deje de tocar la página
     unos segundos (lo propuso Claude: no se le cambia la pantalla bajo el
     clic).
   · Si hay algo a medias, deja un aviso fijo, sin «Después», con «Recargar
     ahora», y recarga en cuanto quede libre. «A medias» es:
       - CORRIENDO: un análisis o un lote, un trabajo «por detrás», una subida
         de archivo, una consulta al motor que no ha terminado (lo dice cada
         página con SDS_VERSION.corriendo, y aquí se cuentan las consultas);
       - SIN ENVIAR: texto escrito en un campo, o un archivo escogido, que
         todavía no se mandó al motor; y lo que cada página diga con
         SDS_VERSION.aMedias (en el motor, el dictamen que está en pantalla).
     Si nadie toca la pantalla en 10 minutos y no hay nada CORRIENDO, recarga.
   · Antes de recargar guarda lo escrito en los campos que la página pidió
     conservar (SDS_VERSION.conservar: en el motor, la caja de «Analizar
     glosa») y lo devuelve al volver. Una glosa pegada no se pierde.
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
    inactivo: 600000, // 10 min sin tocar nada: recarga aunque haya texto sin enviar
    getLargo: 3000, // una consulta GET cuenta como trabajo si lleva esto o más
    peticionVieja: 1200000, // una consulta colgada 20 min ya no detiene la recarga
    envioTrasAccion: 2000, // lo mandado hasta 2 s después de un clic o un Enter
    foco: 5000, // al volver a la pestaña, no se pregunta más de una vez en esto
    esperaSW: 6000, // tope para que el service worker se actualice
    restaurarMax: 1800000, // lo guardado al recargar vale media hora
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
  var ultimoEnvio = 0; // última vez que eso mandó algo al motor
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

  function empezo(metodo, cuerpo) {
    var id = ++nPeticion;
    var ahora = Date.now();
    var escribe = metodo !== 'GET' && metodo !== 'HEAD';
    enVuelo[id] = { desde: ahora, escribe: escribe, subida: esSubida(cuerpo) };
    // Lo que se manda justo después de un clic o un Enter es lo que la persona
    // envió: el texto que escribió ANTES de ese clic ya no está «sin enviar».
    // Lo escrito después del clic sigue sin enviar, aunque la página mande
    // algo sola mientras se escribe (la vista previa): por eso se anota la
    // hora del clic y no la de la consulta.
    if (escribe && ahora - ultimaAccion <= T.envioTrasAccion && ultimaAccion > ultimoEnvio) {
      ultimoEnvio = ultimaAccion;
    }
    return id;
  }
  function termino(id) {
    delete enVuelo[id];
  }

  if (fetchOriginal) {
    window.fetch = function (entrada, opciones) {
      var metodo = 'GET';
      try {
        metodo = String(
          (opciones && opciones.method) || (entrada && typeof entrada === 'object' && entrada.method) || 'GET'
        ).toUpperCase();
      } catch (_) {}
      var id = empezo(metodo, opciones && opciones.body);
      var promesa;
      try {
        promesa = fetchOriginal(entrada, opciones);
      } catch (e) {
        termino(id);
        throw e;
      }
      return promesa.then(
        function (r) {
          termino(id);
          return r;
        },
        function (e) {
          termino(id);
          throw e;
        }
      );
    };
  }

  var XHR = window.XMLHttpRequest;
  if (XHR && XHR.prototype && XHR.prototype.open && XHR.prototype.send) {
    var abrirXhr = XHR.prototype.open;
    var mandarXhr = XHR.prototype.send;
    XHR.prototype.open = function (metodo) {
      this.__sdsMetodo = String(metodo || 'GET').toUpperCase();
      return abrirXhr.apply(this, arguments);
    };
    XHR.prototype.send = function (cuerpo) {
      var xhr = this;
      var id = empezo(xhr.__sdsMetodo || 'GET', cuerpo);
      var fin = function () {
        termino(id);
        xhr.removeEventListener('loadend', fin);
      };
      xhr.addEventListener('loadend', fin);
      try {
        return mandarXhr.apply(this, arguments);
      } catch (e) {
        termino(id);
        throw e;
      }
    };
  }

  // ── 2. Lo que la persona escribió y no ha mandado ───────────────────
  var escritos = [];
  var TIPOS_DE_TEXTO = /^(text|email|number|tel|url|date|datetime-local|month|time|week|file)$/;

  function esCampo(el) {
    if (!el || el.nodeType !== 1) return false;
    if (el.closest && el.closest('[data-version-ignora]')) return false;
    if (el.isContentEditable) return true;
    if (el.tagName === 'TEXTAREA') return true;
    if (el.tagName !== 'INPUT') return false;
    // La búsqueda y la clave no son trabajo que se pierda.
    return TIPOS_DE_TEXTO.test(String(el.type || 'text').toLowerCase());
  }
  function tieneAlgo(el) {
    if (el.tagName === 'INPUT' && String(el.type).toLowerCase() === 'file') {
      return !!(el.files && el.files.length);
    }
    if (el.isContentEditable && el.tagName !== 'INPUT' && el.tagName !== 'TEXTAREA') {
      return String(el.textContent || '').trim() !== '';
    }
    return String(el.value || '').trim() !== '';
  }
  function anotarEscrito(el) {
    el.__sdsEscrito = Date.now();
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
  var aConservar = [];
  var nombreConservado = '';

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
    if (campos.length) {
      var hayArchivo = campos.some(function (el) {
        return el.tagName === 'INPUT' && String(el.type).toLowerCase() === 'file';
      });
      aMedias.push(hayArchivo ? 'un archivo o un texto que todavía no se ha enviado' : 'texto escrito que todavía no se ha enviado');
    }
    return { corriendo: corriendo, aMedias: aMedias };
  }

  // recargar | esperar, y por qué.
  function decidir(ahora) {
    var o = ocupacion(ahora);
    if (o.corriendo.length) return { recargar: false, corriendo: true, por: o.corriendo.concat(o.aMedias) };
    if (o.aMedias.length) {
      if (ahora - ultimoToque >= T.inactivo) return { recargar: true, por: o.aMedias, inactivo: true };
      return { recargar: false, por: o.aMedias };
    }
    if (ahora - ultimoToque < T.pausa) return { recargar: false, por: ['lo que está haciendo en la pantalla'] };
    return { recargar: true, por: [] };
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
      intentar();
      if (!reloj) reloj = setInterval(intentar, T.tic);
    });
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
    mostrarAvisoFijo(d.por);
  }

  function guardarCampos() {
    var campos = {};
    var hay = false;
    aConservar.forEach(function (id) {
      var el = document.getElementById(id);
      if (el && typeof el.value === 'string' && el.value.trim()) {
        campos[id] = el.value;
        hay = true;
      }
    });
    if (hay) escribir(CLAVE_CAMPOS, { ruta: location.pathname, t: Date.now(), campos: campos });
  }

  function recargar() {
    if (recargando) return;
    recargando = true;
    if (reloj) clearInterval(reloj);
    guardarCampos();
    escribir(CLAVE_RECARGA, { de: base && base.commit, a: nueva && nueva.commit, t: Date.now() });
    try {
      location.reload();
    } catch (_) {}
  }

  function recargarAhora() {
    var d = decidir(Date.now());
    if (d.corriendo) {
      var ok = true;
      try {
        ok = window.confirm(
          'Todavía está corriendo: ' + d.por[0] + '.\n\nSi recarga ahora, eso se corta. ¿Recargar de todos modos?'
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
      '.sds-version-aviso .sds-version-por{font-size:.78rem;opacity:.92}' +
      '.sds-version-aviso .sds-version-commit{font-family:ui-monospace,monospace;background:rgba(255,255,255,.18);' +
      'padding:1px 6px;border-radius:4px;margin-left:4px}' +
      '.sds-version-aviso button{align-self:flex-end;background:#fff;color:var(--sds-blue-900,#1e3a8a);border:0;' +
      'padding:6px 14px;border-radius:var(--sds-radius-md,8px);font-weight:700;font-size:.8rem;cursor:pointer}' +
      '.sds-version-aviso button:focus-visible{outline:2px solid #fff;outline-offset:2px}' +
      '.sds-version-recargando{position:fixed;left:50%;bottom:24px;transform:translateX(-50%);z-index:9999;' +
      'max-width:calc(100vw - 32px);box-sizing:border-box;background:var(--sds-gray-900,#0f172a);color:#fff;' +
      'padding:10px 18px;border-radius:var(--sds-radius-md,8px);box-shadow:var(--sds-shadow-md,0 4px 12px rgba(0,0,0,.2));' +
      'font-family:Inter,system-ui,sans-serif;font-size:.85rem}' +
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
    if (document.getElementById('sds-version-recargando')) return;
    var el = nodo('div', 'sds-version-recargando', 'El motor se actualizó: recargando…');
    el.id = 'sds-version-recargando';
    el.setAttribute('role', 'status');
    document.body.appendChild(el);
  }

  var porMostrado = null;
  function mostrarAvisoFijo(por) {
    if (!document.body) return;
    estilos();
    var texto = por.length ? 'Está esperando a que termine: ' + por.join('; ') + '.' : '';
    var caja = document.getElementById('sds-version-aviso');
    if (caja && porMostrado === texto) return;
    porMostrado = texto;
    if (!caja) {
      caja = nodo('div', 'sds-version-aviso');
      caja.id = 'sds-version-aviso';
      caja.setAttribute('role', 'status');
      caja.setAttribute('aria-live', 'polite');
      caja.setAttribute('data-version-ignora', '1');
      var titulo = nodo('b', '', '↻ El motor se actualizó');
      // El número de la versión es para el administrador (06-10-2026).
      if (String(window.USER_ROL || '').toUpperCase() === 'SUPER_ADMIN' && nueva) {
        titulo.appendChild(nodo('span', 'sds-version-commit', nueva.corto));
      }
      caja.appendChild(titulo);
      var hayCaja = aConservar.some(function (id) {
        return !!document.getElementById(id);
      });
      caja.appendChild(
        nodo(
          'div',
          '',
          'La página se recargará sola apenas termine lo que está haciendo.' +
            (hayCaja && nombreConservado ? ' Lo escrito en ' + nombreConservado + ' se conserva.' : '')
        )
      );
      var motivo = nodo('div', 'sds-version-por', '');
      motivo.id = 'sds-version-por';
      caja.appendChild(motivo);
      var boton = nodo('button', '', 'Recargar ahora');
      boton.type = 'button';
      boton.id = 'sds-version-recargar';
      boton.addEventListener('click', recargarAhora);
      caja.appendChild(boton);
      document.body.appendChild(caja);
    }
    var lugar = document.getElementById('sds-version-por');
    if (lugar) lugar.textContent = texto;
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

  // ── 6. Al volver de la recarga: lo escrito vuelve a su campo ────────
  function restaurarCampos() {
    var guardado = leer(CLAVE_CAMPOS);
    if (!guardado) return;
    borrar(CLAVE_CAMPOS);
    if (guardado.ruta !== location.pathname) return;
    if (!(Date.now() - Number(guardado.t || 0) < T.restaurarMax)) return;
    var volvio = false;
    Object.keys(guardado.campos || {}).forEach(function (id) {
      var el = document.getElementById(id);
      var valor = guardado.campos[id];
      if (!el || typeof valor !== 'string' || String(el.value || '').trim()) return;
      el.value = valor;
      anotarEscrito(el); // sigue sin enviar: la próxima versión también lo espera
      volvio = true;
      try {
        el.dispatchEvent(new Event('input', { bubbles: true }));
      } catch (_) {}
    });
    if (volvio) mostrarRecuperado();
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
    // Los campos (por id) cuyo texto se guarda antes de recargar, y cómo se
    // llaman en el aviso («la caja de la glosa»).
    conservar: function (ids, nombre) {
      (ids || []).forEach(function (id) {
        if (aConservar.indexOf(id) < 0) aConservar.push(id);
      });
      if (nombre) nombreConservado = String(nombre);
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
