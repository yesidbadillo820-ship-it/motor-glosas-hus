/* ═══════════════════════════════════════════════════════════════════
   DENTRO DE LA PÁGINA NUEVA (30-10-2026, PN-18)

   Yesid, con la página nueva abierta: «no quiero que si le doy analizar
   glosa se salga y me lleve a otro lado quiero una fusion, union todo en
   una sola pagina». Las pantallas que la página nueva todavía no tiene
   propias (Analizar glosa, Conciliación, Objeciones DGH, Contratos…, y la
   importación de la recepción) se muestran DENTRO de ella, en un marco:
   static/v2/v2-embebidas.js. Esta hoja va en esas páginas
   (static/index.html y static/importar-recepcion.html) y hace dos cosas:

   1. Con ?embebida=1 y metida en un marco, pone la clase «embebida» en
      <html>: cada página esconde con ella su cabecera, su menú y su marca,
      que ya los pone la página nueva.
   2. Es el puente con la página nueva, con mensajes del mismo origen:
      · avisar(tipo, datos): «lista», «pantalla» (cambió la pantalla por
        dentro), «sin-sesion», «abrir» (un enlace a otra página);
      · alRecibir(tipo, fn): «ir», «responder», «tema»;
      · ir(url): abre otra página del motor. Adentro se la pasa a la de
        afuera; fuera de un marco, va directo. Para los botones que no son
        enlaces (onclick), que el puente no ve.

   Fuera de un marco no hace nada. Desde el 30-10-2026 (PN-20) /clasica e
   /importar-recepcion solas ya no se abren: el motor lleva a la principal.
   ═══════════════════════════════════════════════════════════════════ */
(function () {
  'use strict';
  var params = new URLSearchParams(window.location.search || '');
  var enMarco = false;
  try {
    enMarco = window.parent !== window;
  } catch (e) {
    enMarco = true;
  }
  var activa = params.get('embebida') === '1' && enMarco;
  var oyentes = {};
  var api = {
    activa: activa,
    avisar: function () {},
    alRecibir: function (tipo, fn) {
      oyentes[tipo] = fn;
    },
    ir: function (url) {
      if (activa) api.avisar('abrir', { url: url });
      else window.location.href = url;
    },
  };
  window.EMBEBIDA = api;
  if (!activa) return;

  document.documentElement.classList.add('embebida');

  api.avisar = function (tipo, datos) {
    try {
      window.parent.postMessage({ motor: 'embebida', tipo: tipo, datos: datos || null }, window.location.origin);
    } catch (e) {}
  };

  // Solo se escucha a la página que la contiene, y del mismo origen.
  window.addEventListener('message', function (e) {
    if (e.origin !== window.location.origin || e.source !== window.parent) return;
    var m = e.data || {};
    if (m.motor !== 'nueva' || typeof oyentes[m.tipo] !== 'function') return;
    try {
      oyentes[m.tipo](m.datos || {});
    } catch (err) {
      if (window.console) console.error(err);
    }
  });

  // El modo oscuro sigue al de la página nueva (los dos guardan «dark»), y
  // el tema de temporada también (30-10-2026), si la página sabe ponerlo.
  api.alRecibir('tema', function (d) {
    if (document.body) document.body.classList.toggle('dark', !!d.oscuro);
    if (typeof d.festivo === 'string' && typeof api.alCambiarTemporada === 'function') api.alCambiarTemporada(d.festivo);
  });

  // Un enlace a otra página del motor no se abre dentro del marco: quedaría
  // la página nueva metida dentro de sí misma. Se le pasa a la de afuera.
  var PAGINAS = /^\/(?:|v2|clasica|preauditoria|importar-recepcion|importar-masiva)$/;
  document.addEventListener(
    'click',
    function (e) {
      var a = e.target && e.target.closest ? e.target.closest('a[href]') : null;
      if (!a || e.defaultPrevented || a.target === '_blank' || a.hasAttribute('download')) return;
      var url;
      try {
        url = new URL(a.getAttribute('href'), window.location.href);
      } catch (err) {
        return;
      }
      if (url.origin !== window.location.origin || !PAGINAS.test(url.pathname)) return;
      if (url.pathname === window.location.pathname && !url.search) return; // un #ancla de esta misma página
      e.preventDefault();
      api.avisar('abrir', { url: url.pathname + url.search + url.hash });
    },
    true
  );
})();
