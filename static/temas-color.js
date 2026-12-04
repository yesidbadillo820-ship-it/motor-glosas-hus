/* ═══════════════════════════════════════════════════════════════════
   TEMAS DE COLOR (28-11-2026, PN-88) — NO SE EDITA A MANO
   Lo arma tools/temas_de_color.py. Pone en <html data-tema="…"> el tema guardado en
   este navegador (localStorage «hus_tema_color»), el mismo en todas las páginas del
   motor y en las pantallas de la página de siempre que se abren dentro de la nueva:
   cuando se cambia en una, las demás se enteran (el aviso «storage»). Se escoge en
   «Mi cuenta». Sin tema guardado queda el de siempre (SINAC).
   ═══════════════════════════════════════════════════════════════════ */
(function () {
  'use strict';
  var CLAVE = 'hus_tema_color';
  var TEMAS = [{"id": "azul-noche", "nombre": "Azul noche", "cabecera": "#0d1c35", "boton": "#2b5aab", "fondo": "#f7f8fb"}, {"id": "oceano", "nombre": "Océano", "cabecera": "#08303a", "boton": "#157891", "fondo": "#f6fafb"}, {"id": "turquesa", "nombre": "Turquesa", "cabecera": "#0a3834", "boton": "#167c71", "fondo": "#f7fbfa"}, {"id": "pino", "nombre": "Pino", "cabecera": "#123029", "boton": "#2e7a67", "fondo": "#f7faf9"}, {"id": "cielo", "nombre": "Cielo", "cabecera": "#05273d", "boton": "#0f73b6", "fondo": "#f6f9fb"}, {"id": "cobalto", "nombre": "Cobalto", "cabecera": "#08143a", "boton": "#1b40bb", "fondo": "#f6f7fb"}, {"id": "indigo", "nombre": "Índigo", "cabecera": "#0f0f33", "boton": "#3030a6", "fondo": "#f7f7fb"}, {"id": "lavanda", "nombre": "Lavanda", "cabecera": "#1b1132", "boton": "#5636a1", "fondo": "#f8f6fb"}, {"id": "uva", "nombre": "Uva", "cabecera": "#281132", "boton": "#8136a1", "fondo": "#f9f7fa"}, {"id": "orquidea", "nombre": "Orquídea", "cabecera": "#32112f", "boton": "#a13698", "fondo": "#fbf7fa"}, {"id": "rosa", "nombre": "Rosa", "cabecera": "#350d21", "boton": "#ab2b6b", "fondo": "#fbf6f8"}, {"id": "cafe", "nombre": "Café de Santander", "cabecera": "#2d2016", "boton": "#916646", "fondo": "#faf9f7"}, {"id": "arena", "nombre": "Arena", "cabecera": "#2b2417", "boton": "#816b46", "fondo": "#fbf9f7"}, {"id": "grafito", "nombre": "Grafito", "cabecera": "#1e2024", "boton": "#636874", "fondo": "#f8f8f9"}, {"id": "pizarra", "nombre": "Pizarra", "cabecera": "#1a2128", "boton": "#546a83", "fondo": "#f8f9fa"}, {"id": "acero", "nombre": "Acero", "cabecera": "#1b2428", "boton": "#55727f", "fondo": "#f8f9f9"}, {"id": "alto-contraste", "nombre": "Alto contraste", "cabecera": "#000000", "boton": "#002b80", "fondo": "#ffffff"}];
  var POR_ID = {};
  TEMAS.forEach(function (t) { POR_ID[t.id] = t; });
  var COLOR_DE_SIEMPRE = null;

  function leer() {
    try { return localStorage.getItem(CLAVE) || ''; } catch (e) { return ''; }
  }
  function aplicar(id) {
    var raiz = document.documentElement;
    var tema = POR_ID[id];
    if (tema) raiz.setAttribute('data-tema', id);
    else raiz.removeAttribute('data-tema');
    // La barra del navegador del celular, con el color de la cabecera del tema.
    var meta = document.querySelector('meta[name="theme-color"]');
    if (meta) {
      if (COLOR_DE_SIEMPRE === null) COLOR_DE_SIEMPRE = meta.getAttribute('content') || '';
      meta.setAttribute('content', tema ? tema.cabecera : COLOR_DE_SIEMPRE);
    }
    try { window.dispatchEvent(new CustomEvent('tema-color', { detail: tema ? id : '' })); } catch (e) {}
  }
  function poner(id) {
    var valido = POR_ID[id] ? id : '';
    try {
      if (valido) localStorage.setItem(CLAVE, valido);
      else localStorage.removeItem(CLAVE);
    } catch (e) {}
    aplicar(valido);
  }
  aplicar(leer());
  window.addEventListener('storage', function (e) {
    if (e.key === CLAVE) aplicar(e.newValue || '');
  });
  window.TemasColor = {
    lista: TEMAS,
    actual: function () { return POR_ID[leer()] ? leer() : ''; },
    poner: poner,
  };
})();
