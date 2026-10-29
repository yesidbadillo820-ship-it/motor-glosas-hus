/* ═══════════════════════════════════════════════════════════════════
   PÁGINA NUEVA (/v2) — LO COMÚN A TODAS LAS PANTALLAS (29-10-2026)

   Plan: docs/PLAN_NUEVO_ESQUEMA_PAGINA.md, etapa 1. Aquí vive lo que usan
   todas las pantallas de /v2:
   · la sesión: la misma de la página de siempre (hus_token, hus_user y
     hus_rol en el navegador), y el ingreso propio de /v2 (POST /token, con
     la doble verificación);
   · api(): las consultas al motor con la clave, y los errores dichos en
     palabras del área (nunca un «Error 500» suelto);
   · los avisos, el formato de la plata y de las fechas (SDS_FMT de
     sinac-ux.js, el mismo de todas las páginas);
   · las rutas de pantalla (#/inicio, #/bandeja?q=…): cambian al navegar y
     funcionan con «Atrás»;
   · el tema de temporada (lo decide static/temas-festivos.js, como en las
     otras páginas: aquí solo se pinta) y el modo oscuro (la misma llave
     «dark» de la página de siempre).
   Cada pantalla vive en su archivo (v2-inicio.js, v2-calendario.js,
   v2-bandeja.js, v2-pantallas.js) y se registra con V2.pantalla().
   ═══════════════════════════════════════════════════════════════════ */
(function () {
  'use strict';

  var V2 = (window.V2 = window.V2 || {});
  var pantallas = {};
  var ordenPantallas = [];

  function leer(llave) {
    try {
      return localStorage.getItem(llave) || '';
    } catch (e) {
      return '';
    }
  }
  function guardar(llave, valor) {
    try {
      if (valor === null) localStorage.removeItem(llave);
      else localStorage.setItem(llave, valor);
    } catch (e) {}
  }

  var sesion = (V2.sesion = {
    token: leer('hus_token'),
    nombre: leer('hus_user'),
    rol: (leer('hus_rol') || '').toUpperCase(),
  });

  V2.esCoordinacion = function () {
    return sesion.rol === 'SUPER_ADMIN' || sesion.rol === 'COORDINADOR';
  };
  // AUDITOR o más: los que trabajan las glosas y las mesas (app/api/deps.py,
  // get_auditor_o_superior). El VIEWER solo mira.
  V2.puedeEditar = function () {
    return V2.esCoordinacion() || sesion.rol === 'AUDITOR';
  };
  var NOMBRE_ROL = {
    SUPER_ADMIN: 'Administración',
    COORDINADOR: 'Coordinación',
    AUDITOR: 'Gestor',
    VIEWER: 'Consulta',
  };

  // ── Texto y formato ─────────────────────────────────────────────────
  V2.esc = function (s) {
    return String(s === null || s === undefined ? '' : s)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  };
  // La plata, siempre con el formateador compartido (sinac-ux.js).
  V2.cop = function (v) {
    if (window.SDS_FMT) return SDS_FMT.cop(v);
    return '$' + Math.round(Number(v) || 0);
  };
  V2.num = function (v) {
    return window.SDS_FMT ? SDS_FMT.num(v) : String(Math.round(Number(v) || 0));
  };
  // Una fecha «AAAA-MM-DD» (o el comienzo de una fecha con hora) como
  // «DD/MM/AAAA», sin pasar por la zona horaria: new Date('2026-11-03') es la
  // medianoche de Greenwich, que en Bogotá todavía es el 2 de noviembre.
  V2.fechaDia = function (v) {
    if (!v) return '—';
    var m = String(v).match(/^(\d{4})-(\d{2})-(\d{2})/);
    if (!m) return window.SDS_FMT ? SDS_FMT.fechaCorta(v) : String(v);
    return m[3] + '/' + m[2] + '/' + m[1];
  };
  V2.fechaHora = function (v) {
    return window.SDS_FMT ? SDS_FMT.fecha(v) : String(v || '—');
  };
  // La fecha de hoy como «AAAA-MM-DD», en la hora del equipo.
  V2.hoyISO = function () {
    return V2.isoDe(new Date());
  };
  V2.isoDe = function (d) {
    return (
      d.getFullYear() + '-' + ('0' + (d.getMonth() + 1)).slice(-2) + '-' + ('0' + d.getDate()).slice(-2)
    );
  };
  V2.MESES = [
    'enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio',
    'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre',
  ];

  // ── Errores en palabras del área ────────────────────────────────────
  function ErrorV2(mensaje, estado, datos) {
    this.message = mensaje;
    this.estado = estado || 0;
    this.datos = datos || null;
  }
  ErrorV2.prototype = Object.create(Error.prototype);
  V2.ErrorV2 = ErrorV2;

  function detalleDe(d) {
    if (!d) return '';
    var det = d.detail;
    if (typeof det === 'string') return det;
    if (Array.isArray(det)) {
      return det
        .map(function (x) {
          var campo = (x.loc || []).slice(-1)[0];
          return (campo ? campo + ': ' : '') + (x.msg || '');
        })
        .join(' · ');
    }
    if (det && typeof det === 'object' && det.mensaje) return det.mensaje;
    return '';
  }
  function mensajeDe(estado, d) {
    var det = detalleDe(d);
    if (estado === 403) {
      return det || 'Su rol (' + (NOMBRE_ROL[sesion.rol] || sesion.rol || 'sin rol') + ') no tiene permiso para esto.';
    }
    if (estado === 428) {
      return 'Antes de seguir tiene que cambiar su clave.';
    }
    if (estado === 429) return 'Demasiadas consultas seguidas: espere un minuto y vuelva a intentar.';
    if (estado >= 500) {
      var hora = new Date().toTimeString().slice(0, 5);
      return 'El motor tuvo un problema al responder (' + hora + '). Intente de nuevo; si se repite, avise con esa hora.';
    }
    return det || 'El motor no aceptó la consulta (' + estado + ').';
  }

  // ── Consultas al motor ──────────────────────────────────────────────
  // api(ruta, {method, body, blob}). body: un objeto (va como JSON) o un
  // FormData. Con blob:true devuelve {blob, nombre} (un PDF, un Excel).
  function api(url, opts) {
    opts = opts || {};
    var cabeceras = {};
    if (sesion.token) cabeceras.Authorization = 'Bearer ' + sesion.token;
    var init = { method: opts.method || 'GET', headers: cabeceras };
    if (opts.body !== undefined) {
      if (typeof FormData !== 'undefined' && opts.body instanceof FormData) init.body = opts.body;
      else {
        cabeceras['Content-Type'] = 'application/json';
        init.body = JSON.stringify(opts.body);
      }
    }
    return fetch(url, init).then(
      function (r) {
        if (r.status === 401) {
          salir('Su sesión terminó: vuelva a entrar.');
          throw new ErrorV2('Su sesión terminó: vuelva a entrar.', 401);
        }
        if (r.status === 428) {
          // La clave inicial: el motor no deja hacer nada más hasta cambiarla.
          cambiarClave(true);
        }
        if (!r.ok) {
          return r
            .json()
            .catch(function () {
              return {};
            })
            .then(function (d) {
              throw new ErrorV2(mensajeDe(r.status, d), r.status, d);
            });
        }
        if (opts.blob) {
          return r.blob().then(function (b) {
            return { blob: b, nombre: nombreDelArchivo(r) };
          });
        }
        if (r.status === 204) return null;
        var tipo = r.headers.get('content-type') || '';
        return tipo.indexOf('json') > -1 ? r.json() : r.text();
      },
      function () {
        throw new ErrorV2('No hay conexión con el motor. Revise la red y vuelva a intentar.', 0);
      }
    );
  }
  V2.api = api;

  function nombreDelArchivo(r) {
    var cd = r.headers.get('content-disposition') || '';
    var m = cd.match(/filename\*=UTF-8''([^;]+)/i);
    if (m) {
      try {
        return decodeURIComponent(m[1]);
      } catch (e) {}
    }
    m = cd.match(/filename="?([^";]+)"?/i);
    return m ? m[1] : '';
  }

  // Baja un archivo con su nombre (el que manda el motor, o `nombre`).
  V2.bajar = function (blob, nombre) {
    var url = URL.createObjectURL(blob);
    var a = document.createElement('a');
    a.href = url;
    a.download = nombre || 'archivo';
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(function () {
      URL.revokeObjectURL(url);
    }, 60000);
  };

  // ── Avisos ──────────────────────────────────────────────────────────
  V2.aviso = function (texto, tipo, ms) {
    var caja = document.getElementById('v2-avisos');
    if (!caja) return;
    var a = document.createElement('div');
    a.className = 'v2-aviso v2-aviso-' + (tipo || 'info');
    a.setAttribute('role', tipo === 'error' ? 'alert' : 'status');
    a.textContent = texto;
    var x = document.createElement('button');
    x.type = 'button';
    x.className = 'v2-aviso-x';
    x.setAttribute('aria-label', 'Cerrar el aviso');
    x.textContent = '✕';
    x.onclick = function () {
      a.remove();
    };
    a.appendChild(x);
    caja.appendChild(a);
    setTimeout(function () {
      a.remove();
    }, ms || (tipo === 'error' ? 12000 : 5000));
  };

  // ── Piezas de pantalla ──────────────────────────────────────────────
  V2.cabeza = function (titulo, sub, accionesHtml) {
    return (
      '<div class="page-head v2-cabeza"><div><h1 class="page-title">' + V2.esc(titulo) + '</h1>' +
      (sub ? '<p class="v2-sub">' + sub + '</p>' : '') + '</div>' +
      (accionesHtml ? '<div class="v2-acciones">' + accionesHtml + '</div>' : '') + '</div>'
    );
  };
  V2.cargando = function (texto) {
    return (
      '<div class="v2-estado v2-estado-cargando" role="status"><span class="v2-rueda" aria-hidden="true"></span>' +
      V2.esc(texto || 'Cargando…') + '</div>'
    );
  };
  // Un error que se entiende, con «Reintentar» si se pasa la función.
  V2.error = function (cont, err, reintentar) {
    var div = document.createElement('div');
    div.className = 'v2-estado v2-estado-error';
    div.setAttribute('role', 'alert');
    div.innerHTML =
      '<b>No se pudo cargar.</b> <span>' + V2.esc((err && err.message) || String(err)) + '</span>';
    if (reintentar) {
      var b = document.createElement('button');
      b.type = 'button';
      b.className = 'btn-secondary';
      b.textContent = 'Reintentar';
      b.onclick = reintentar;
      div.appendChild(b);
    }
    cont.innerHTML = '';
    cont.appendChild(div);
  };
  V2.vacio = function (titulo, pista) {
    return (
      '<div class="empty-state"><div class="es-title">' + V2.esc(titulo) + '</div>' +
      (pista ? '<div class="es-hint">' + pista + '</div>' : '') + '</div>'
    );
  };
  // Una tarjeta de cifra: la etiqueta, el valor y de dónde sale (mandamiento 10).
  V2.tarjeta = function (t) {
    return (
      '<div class="stat-card v2-tarjeta' + (t.tono ? ' v2-tono-' + t.tono : '') + '"' +
      (t.fuente ? ' title="' + V2.esc('De dónde sale: ' + t.fuente) + '"' : '') + '>' +
      '<div class="stat-card-label">' + V2.esc(t.etiqueta) + '</div>' +
      '<div class="stat-card-value">' + t.valor + '</div>' +
      (t.nota ? '<div class="v2-tarjeta-nota">' + t.nota + '</div>' : '') +
      (t.enlace ? '<a class="v2-tarjeta-enlace" href="' + V2.esc(t.enlace) + '">' + V2.esc(t.textoEnlace || 'Ver') + ' →</a>' : '') +
      '</div>'
    );
  };
  // Un enlace de reunión solo se pinta si empieza con http:// o https://. El
  // motor ya lo exige al guardarlo; esto es la segunda cerradura.
  V2.enlaceSeguro = function (url) {
    return /^https?:\/\/[^\s"'<>]+$/i.test(String(url || '').trim()) ? String(url).trim() : '';
  };
  V2.etiqueta = function (texto, tono) {
    return '<span class="v2-tag v2-tag-' + (tono || 'gris') + '">' + V2.esc(texto) + '</span>';
  };

  // Una ventana encima de la pantalla. Devuelve {cuerpo, cerrar}.
  var ventanaAbierta = null;
  V2.ventana = function (titulo, html, opciones) {
    opciones = opciones || {};
    if (ventanaAbierta) ventanaAbierta.cerrar();
    var fondo = document.createElement('div');
    fondo.className = 'v2-ventana-fondo';
    fondo.innerHTML =
      '<div class="v2-ventana' + (opciones.ancha ? ' v2-ventana-ancha' : '') + '" role="dialog" aria-modal="true" aria-label="' +
      V2.esc(titulo) + '"><div class="v2-ventana-cabeza"><h2>' + V2.esc(titulo) +
      '</h2><button type="button" class="hdr-btn v2-ventana-x" aria-label="Cerrar">✕</button></div>' +
      '<div class="v2-ventana-cuerpo">' + html + '</div></div>';
    document.body.appendChild(fondo);
    var anterior = document.activeElement;
    function cerrar() {
      fondo.remove();
      document.removeEventListener('keydown', alTeclear);
      ventanaAbierta = null;
      if (anterior && anterior.focus) anterior.focus();
      if (opciones.alCerrar) opciones.alCerrar();
    }
    function alTeclear(e) {
      if (e.key === 'Escape') cerrar();
    }
    document.addEventListener('keydown', alTeclear);
    fondo.querySelector('.v2-ventana-x').onclick = cerrar;
    fondo.addEventListener('mousedown', function (e) {
      if (e.target === fondo) cerrar();
    });
    var primero = fondo.querySelector('input, select, textarea, button:not(.v2-ventana-x)');
    if (primero) primero.focus();
    ventanaAbierta = { cuerpo: fondo.querySelector('.v2-ventana-cuerpo'), cerrar: cerrar };
    return ventanaAbierta;
  };

  // ── Las pantallas y las rutas ───────────────────────────────────────
  // V2.pantalla('inicio', {titulo, mostrar: function(cont, params){…}})
  V2.pantalla = function (id, def) {
    pantallas[id] = def;
    ordenPantallas.push(id);
  };
  V2.pantallasRegistradas = function () {
    return ordenPantallas.slice();
  };
  V2.ir = function (ruta) {
    if (location.hash === ruta) mostrarLaDeLaDireccion();
    else location.hash = ruta;
  };

  function leerDireccion() {
    var m = (location.hash || '').match(/^#\/([\w-]+)(?:\?(.*))?$/);
    var id = m ? m[1] : 'inicio';
    return { id: pantallas[id] ? id : 'inicio', params: new URLSearchParams((m && m[2]) || '') };
  }

  function mostrarLaDeLaDireccion() {
    if (!sesion.token) return;
    var d = leerDireccion();
    var def = pantallas[d.id];
    var cont = document.getElementById('v2-pantalla');
    if (!def || !cont) return;
    document.querySelectorAll('#sidebar-nav .sn-item[data-pantalla]').forEach(function (a) {
      var activo = a.getAttribute('data-pantalla') === d.id;
      a.classList.toggle('active', activo);
      if (activo) a.setAttribute('aria-current', 'page');
      else a.removeAttribute('aria-current');
    });
    document.title = def.titulo + ' — Motor de Glosas';
    cont.innerHTML = '';
    document.getElementById('sidebar-nav').classList.remove('abierto');
    try {
      def.mostrar(cont, d.params);
    } catch (e) {
      console.error(e);
      V2.error(cont, e, mostrarLaDeLaDireccion);
    }
    try {
      cont.focus({ preventScroll: true });
    } catch (e) {}
  }
  V2.recargarPantalla = mostrarLaDeLaDireccion;

  // ── El ingreso ──────────────────────────────────────────────────────
  function mostrarIngreso(mensaje) {
    document.getElementById('app').classList.add('oculto');
    document.getElementById('login-screen').classList.remove('oculto');
    var err = document.getElementById('login-error');
    if (mensaje) {
      err.textContent = mensaje;
      err.classList.remove('oculto');
    }
    var correo = document.getElementById('login-email');
    if (correo) correo.focus();
  }

  function salir(mensaje) {
    sesion.token = '';
    sesion.nombre = '';
    sesion.rol = '';
    guardar('hus_token', null);
    guardar('hus_user', null);
    guardar('hus_rol', null);
    mostrarIngreso(mensaje);
  }
  V2.salir = salir;

  function entrar(e) {
    e.preventDefault();
    var correo = document.getElementById('login-email').value.trim();
    var clave = document.getElementById('login-pass').value;
    var codigo = document.getElementById('login-totp').value.trim();
    var err = document.getElementById('login-error');
    var boton = document.getElementById('btn-login');
    err.classList.add('oculto');
    if (!correo || !clave) {
      err.textContent = 'Escriba el correo y la clave.';
      err.classList.remove('oculto');
      return;
    }
    var fd = new FormData();
    fd.append('username', correo);
    fd.append('password', clave);
    if (codigo) fd.append('totp', codigo);
    boton.disabled = true;
    boton.textContent = 'Ingresando…';
    fetch('/token', { method: 'POST', body: fd })
      .then(function (r) {
        if (r.ok) return r.json();
        return r
          .json()
          .catch(function () {
            return {};
          })
          .then(function (d) {
            if (r.status === 429) {
              throw new ErrorV2(
                'Demasiados intentos seguidos. Su clave puede estar bien: espere un minuto sin intentar y pruebe una sola vez.'
              );
            }
            if (r.headers.get('X-2FA-Required') === 'true' || (detalleDe(d) || '').indexOf('2FA') > -1) {
              document.getElementById('login-totp-field').classList.remove('oculto');
              document.getElementById('login-totp').focus();
              throw new ErrorV2(codigo ? 'El código no es válido.' : 'Escriba el código de 6 dígitos de su aplicación.');
            }
            throw new ErrorV2(detalleDe(d) || 'El correo o la clave no coinciden.');
          });
      })
      .then(function (d) {
        sesion.token = d.access_token;
        sesion.nombre = d.nombre || correo;
        sesion.rol = (d.rol || '').toUpperCase();
        guardar('hus_token', sesion.token);
        guardar('hus_user', sesion.nombre);
        guardar('hus_rol', sesion.rol);
        document.getElementById('login-pass').value = '';
        abrirLaAplicacion();
        // La clave inicial solo sirve para cambiarla (app/api/deps.py: 428).
        if (d.must_change_password) cambiarClave(true);
      })
      .catch(function (ex) {
        err.textContent = (ex && ex.message) || 'No hay conexión con el motor.';
        err.classList.remove('oculto');
      })
      .then(function () {
        boton.disabled = false;
        boton.textContent = 'Ingresar';
      });
  }

  // Cambiar la clave: la misma ruta de la página de siempre
  // (POST /auth/cambiar-password). Con «obligatorio», la ventana no se cierra
  // hasta cambiarla, porque el motor no deja hacer nada más (428).
  var cambiandoClave = false;
  function cambiarClave(obligatorio) {
    if (cambiandoClave) return;
    cambiandoClave = true;
    var v = V2.ventana(
      'Cambiar la clave',
      (obligatorio
        ? '<p class="v2-sub">Su clave es temporal: antes de seguir tiene que poner una suya.</p>'
        : '') +
        '<form id="v2-clave-form">' +
        '<label class="v2-campo">Clave actual<input id="v2-clave-actual" type="password" autocomplete="current-password" required/></label>' +
        '<label class="v2-campo">Clave nueva<input id="v2-clave-nueva" type="password" autocomplete="new-password" required minlength="8"/>' +
        '<span class="v2-ayuda">Mínimo 8 caracteres, con letras y números, distinta de la actual.</span></label>' +
        '<label class="v2-campo">Repita la clave nueva<input id="v2-clave-otra" type="password" autocomplete="new-password" required/></label>' +
        '<div id="v2-clave-error" class="v2-error oculto" role="alert"></div>' +
        '<div class="v2-ventana-pie"><button type="submit" class="btn-primary">Cambiar la clave</button></div></form>',
      {
        alCerrar: function () {
          cambiandoClave = false;
          if (obligatorio && !claveCambiada) salir('Para entrar tiene que cambiar la clave temporal.');
        },
      }
    );
    var claveCambiada = false;
    v.cuerpo.querySelector('#v2-clave-form').addEventListener('submit', function (e) {
      e.preventDefault();
      var err = v.cuerpo.querySelector('#v2-clave-error');
      err.classList.add('oculto');
      api('/auth/cambiar-password', {
        method: 'POST',
        body: {
          password_actual: v.cuerpo.querySelector('#v2-clave-actual').value,
          password_nueva: v.cuerpo.querySelector('#v2-clave-nueva').value,
          password_nueva_confirmacion: v.cuerpo.querySelector('#v2-clave-otra').value,
        },
      })
        .then(function () {
          claveCambiada = true;
          v.cerrar();
          V2.aviso('Listo: la clave quedó cambiada.', 'ok');
          mostrarLaDeLaDireccion();
        })
        .catch(function (ex) {
          err.textContent = ex.message;
          err.classList.remove('oculto');
        });
    });
  }
  V2.cambiarClave = cambiarClave;

  function abrirLaAplicacion() {
    document.getElementById('login-screen').classList.add('oculto');
    document.getElementById('app').classList.remove('oculto');
    document.getElementById('v2-usuario').textContent = sesion.nombre;
    var rol = document.getElementById('v2-rol');
    rol.textContent = NOMBRE_ROL[sesion.rol] || sesion.rol || '';
    rol.title = 'El rol lo da su cuenta';
    if (!location.hash) history.replaceState(null, '', '#/inicio');
    mostrarLaDeLaDireccion();
  }

  // ── El tema de temporada (MP-12) ────────────────────────────────────
  // Qué tema va lo decide static/temas-festivos.js, el mismo de las otras
  // páginas; lo quitado en una queda quitado en las demás. Aquí solo se
  // pinta: el disfraz (Halloween, Navidad) y el letrero de arriba.
  function ponerTema(tema) {
    window._temaFestivoActual = tema || null;
    var skin = (tema && tema.skin) || null;
    if (typeof _ponerAdornosDelDisfraz === 'function') {
      _ponerAdornosDelDisfraz(skin, [['disfraz-adornos', '#app > header', 'disfraz-adornos', _ADORNOS_DISFRAZ]]);
    }
    letrero(tema);
  }
  function letrero(tema, nota) {
    var b = document.getElementById('banner-festivo-global');
    var cerrado = false;
    try {
      cerrado = sessionStorage.getItem('_festivo_cerrado') === '1';
    } catch (e) {}
    if (!nota && (!tema || cerrado)) {
      if (b) b.remove();
      return;
    }
    if (!b) {
      b = document.createElement('div');
      b.id = 'banner-festivo-global';
      document.body.insertBefore(b, document.body.firstChild);
    }
    b.innerHTML = '';
    var texto = document.createElement('span');
    if (nota) texto.textContent = nota;
    else texto.innerHTML = V2.esc(tema.emoji) + ' <b>' + V2.esc(tema.titulo) + '</b> · ' + V2.esc(tema.mensaje.replace(/^[^\s]+\s/, ''));
    b.appendChild(texto);
    if (!nota) {
      var quitar = document.createElement('button');
      quitar.type = 'button';
      quitar.className = 'bf-boton';
      quitar.title = 'Quitar este tema en este navegador mientras dure su temporada';
      quitar.textContent = 'Quitar tema';
      quitar.onclick = quitarTema;
      b.appendChild(quitar);
    }
    var x = document.createElement('button');
    x.type = 'button';
    x.className = 'bf-cerrar';
    x.setAttribute('aria-label', 'Cerrar el letrero');
    x.textContent = '✕';
    x.onclick = function () {
      if (window._temaFestivoActual) {
        try {
          sessionStorage.setItem('_festivo_cerrado', '1');
        } catch (e) {}
      }
      b.remove();
    };
    b.appendChild(x);
    if (nota) {
      setTimeout(function () {
        if (b.parentNode && !window._temaFestivoActual) b.remove();
      }, 12000);
    }
  }
  function quitarTema() {
    try {
      var r = _quitarTemaGuardado(window._temaFestivoActual);
      ponerTema(r.tema);
      if (r.vistaPrevia) {
        if (!window._temaFestivoActual) letrero(null, 'Vista previa quitada. Cada tema sale solo en su temporada.');
        return;
      }
      letrero(
        null,
        'Tema quitado: no vuelve a salir en esta temporada en este navegador, tampoco en la página de siempre. ' +
          'Para verlo otra vez: abra la página con ?festivo=auto al final de la dirección.'
      );
    } catch (e) {
      console.warn('Quitar tema:', e);
    }
  }

  // ── Arranque ────────────────────────────────────────────────────────
  V2.arrancar = function () {
    if (leer('dark') === '1') document.body.classList.add('dark');
    document.getElementById('v2-oscuro').onclick = function () {
      document.body.classList.toggle('dark');
      guardar('dark', document.body.classList.contains('dark') ? '1' : '0');
    };
    document.getElementById('v2-salir').onclick = function () {
      salir();
    };
    document.getElementById('v2-menu-btn').onclick = function () {
      document.getElementById('sidebar-nav').classList.toggle('abierto');
    };
    document.getElementById('v2-buscar').addEventListener('submit', function (e) {
      e.preventDefault();
      var q = document.getElementById('v2-buscar-q').value.trim();
      if (q) V2.ir('#/bandeja?q=' + encodeURIComponent(q));
    });
    document.getElementById('login-form').addEventListener('submit', entrar);
    window.addEventListener('hashchange', mostrarLaDeLaDireccion);
    try {
      if (typeof _temaFestivoDeLaPagina === 'function') ponerTema(_temaFestivoDeLaPagina());
    } catch (e) {
      console.warn('Tema de temporada:', e);
    }
    // MP-14: con una ventana abierta, la recarga por versión nueva espera.
    if (window.SDS_VERSION) {
      SDS_VERSION.aMedias(function () {
        return document.querySelector('.v2-ventana-fondo') ? 'la ventana que está abierta' : '';
      });
    }
    if (sesion.token) abrirLaAplicacion();
    else mostrarIngreso();
  };
})();
