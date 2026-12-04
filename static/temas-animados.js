/* TEMAS ANIMADOS — NO SE EDITA A MANO: lo arma tools/temas_animados.py (ahí está explicado).
   Engancha las capas del tema de color puesto y el control de «Mi cuenta». Aquí no se
   mueve nada: el movimiento es CSS (static/temas-animados.css). */
(function () {
  'use strict';
  var CLAVE = 'hus_movimiento';
  var MODOS = ["quieto", "suave", "festivo"];
  var DE_ENTRADA = 'suave';
  var AYUDA = "Quieto: el tema se ve y nada se mueve. Suave: se mueve solo el fondo, despacio. Festivo: se mueve todo. Quieto no es la pausa: la pausa detiene el movimiento un rato, y Quieto lo deja así.";
  var TEMAS = {"azul-noche":{"ambiente":"<path class=\"ta-figura\" d=\"M362 96L381 72L401 92L420 70L441 89M523 64L537 98L527 136M566 68L553 104L571 138M537 98L553 104M684 62L686 140M660 104L712 98\"/><path class=\"ta-estrella\" d=\"M381 72h0m20 20h0m19-22h0m21 19h0m-191-31h0m220 92h0m140-74h0m142 74h0\"/><path class=\"ta-estrella ta-despues\" d=\"M566 68h0m-29 30h0m8 3h0m8 3h0m-26 32h0m-313 32h0m116 68h0m156 54h0m154-68h0\"/><path class=\"ta-estrella ta-al-final\" d=\"M684 62h0m-24 42h0m52-6h0m30 220h0m-506 54h0m184 38h0m170-26h0\"/><path class=\"ta-estrella ta-brillante\" d=\"M523 64h0m48 74h0m115 2h0m-324-44h0\"/><path class=\"ta-fugaz\" d=\"M0 0l32-13\"/>","firma":"<path class=\"ta-figura\" d=\"M806 4L807 28M796 15L818 14\"/><path class=\"ta-estrella\" d=\"M806 4h0m1 24h0m-11-13h0m22-1h0m-388-9h0m119-1h0m123 1h0m196 22h0m122 1h0m122-1h0\"/><path class=\"ta-estrella ta-despues\" d=\"M488 27h0m124 1h0m121-1h0m194-22h0m125-1h0m120 1h0\"/><path class=\"ta-fugaz\" d=\"M0 0l15-4\"/>"}};
  var raiz = document.documentElement;

  function modo() {
    var guardado = '';
    try { guardado = localStorage.getItem(CLAVE) || ''; } catch (e) {}
    return MODOS.indexOf(guardado) >= 0 ? guardado : DE_ENTRADA;
  }
  function capa(clase, lienzo, dibujo) {
    var caja = document.createElement('div');
    caja.className = clase;
    caja.setAttribute('aria-hidden', 'true');
    caja.innerHTML = '<svg viewBox="0 0 ' + lienzo + '" preserveAspectRatio="xMidYMid slice" focusable="false">' + dibujo + '</svg>';
    return caja;
  }
  function vestir() {
    var viejas = document.querySelectorAll('.ta-ambiente, .ta-firma');
    for (var i = 0; i < viejas.length; i++) viejas[i].parentNode.removeChild(viejas[i]);
    var tema = TEMAS[raiz.getAttribute('data-tema') || ''];
    if (!tema || !document.body) return;
    // El papel no se disfraza: donde está «Analizar», el ambiente se quita con :has() (CSS).
    // Si el navegador no lo entiende, en esa página no se pone.
    var conPapel = document.getElementById('p-analizar');
    var entiende = window.CSS && CSS.supports && CSS.supports('selector(:has(a))');
    if (!conPapel || entiende) {
      document.body.insertBefore(capa('ta-ambiente', '800 450', tema.ambiente), document.body.firstChild);
    }
    var cabecera = document.querySelector('#app > header');
    if (cabecera) {
      cabecera.classList.add('ta-con-firma');
      cabecera.appendChild(capa('ta-firma', '1600 32', tema.firma));
    }
  }
  function pintarControl() {
    var temas = document.getElementById('selector-tema-color');
    if (!temas) return;
    var caja = document.getElementById('selector-movimiento');
    if (!caja) {
      caja = document.createElement('div');
      caja.id = 'selector-movimiento';
      caja.className = 'ta-control';
      caja.setAttribute('role', 'group');
      caja.setAttribute('aria-label', 'Movimiento del tema');
      temas.parentNode.insertBefore(caja, temas.nextSibling);
    }
    var actual = modo();
    var html = '<b>Movimiento del tema</b>';
    MODOS.forEach(function (m) {
      html += '<button type="button" class="ta-modo" data-modo="' + m + '" aria-pressed="' + (m === actual) + '">' +
        m.charAt(0).toUpperCase() + m.slice(1) + '</button>';
    });
    caja.innerHTML = html + '<p class="ta-ayuda">' + AYUDA + '</p>';
  }
  function poner(m) {
    var valido = MODOS.indexOf(m) >= 0 ? m : DE_ENTRADA;
    try { localStorage.setItem(CLAVE, valido); } catch (e) {}
    raiz.setAttribute('data-movimiento', valido);
    pintarControl();
  }
  function pausar() {
    if (document.hidden) raiz.setAttribute('data-ta-en-pausa', '');
    else raiz.removeAttribute('data-ta-en-pausa');
  }

  raiz.setAttribute('data-movimiento', modo());
  function arrancar() { vestir(); pintarControl(); pausar(); }
  if (document.body) arrancar();
  else document.addEventListener('DOMContentLoaded', arrancar);
  window.addEventListener('tema-color', vestir);
  window.addEventListener('storage', function (e) {
    if (e.key === CLAVE) { raiz.setAttribute('data-movimiento', modo()); pintarControl(); }
  });
  document.addEventListener('visibilitychange', pausar);
  document.addEventListener('click', function (e) {
    var boton = e.target && e.target.closest ? e.target.closest('.ta-modo') : null;
    if (boton) poner(boton.getAttribute('data-modo'));
  });
  window.TemasAnimados = { modos: MODOS, actual: modo, poner: poner, temas: Object.keys(TEMAS) };
})();
