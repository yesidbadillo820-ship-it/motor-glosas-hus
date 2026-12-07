/* TEMAS ANIMADOS — NO SE EDITA A MANO: lo arma tools/temas_animados.py (ahí está explicado). Aquí no se mueve nada: el movimiento es CSS. */
(function () {
'use strict';
var CLAVE = 'hus_movimiento';
var MODOS = ["quieto", "suave", "festivo"];
var DE_ENTRADA = 'suave';
var AYUDA = "Quieto: el tema se ve y nada se mueve. Suave: se mueve solo el fondo, despacio. Festivo: se mueve todo. Quieto no es la pausa: la pausa detiene el movimiento un rato, y Quieto lo deja así.";
var TEMAS = {"azul-noche":["<path class='ta-figura' d='M362 96L381 72L401 92L420 70L441 89M523 64L537 98L527 136M566 68L553 104L571 138M537 98L553 104M684 62L686 140M660 104L712 98'/><path class='ta-estrella' d='M381 72h0m20 20h0m19-22h0m21 19h0m-191-31h0m220 92h0m140-74h0m142 74h0'/><path class='ta-estrella ta-despues' d='M566 68h0m-29 30h0m8 3h0m8 3h0m-26 32h0m-313 32h0m116 68h0m156 54h0m154-68h0'/><path class='ta-estrella ta-al-final' d='M684 62h0m-24 42h0m52-6h0m30 220h0m-506 54h0m184 38h0m170-26h0'/><path class='ta-estrella ta-brillante' d='M523 64h0m48 74h0m115 2h0m-324-44h0'/><path class='ta-fugaz' d='M0 0l32-13'/>","<path class='ta-figura' d='M806 4L807 28M796 15L818 14'/><path class='ta-estrella' d='M806 4h0m1 24h0m-11-13h0m22-1h0m-388-9h0m119-1h0m123 1h0m196 22h0m122 1h0m122-1h0'/><path class='ta-estrella ta-despues' d='M488 27h0m124 1h0m121-1h0m194-22h0m125-1h0m120 1h0'/><path class='ta-fugaz' d='M0 0l15-4'/>"],"oceano":["<path class='ta-agua' d='M790 118C740 114 680 98 632 72C612 60 588 50 562 52M776 128C730 124 676 110 634 88M760 138C716 134 668 122 630 104M512 112C490 116 466 118 440 118'/><path class='ta-labio' d='M562 52C538 54 520 66 518 84C516 98 530 106 540 98C548 90 542 80 534 84M566 50c-2-9-10-12-16-8M548 54c-3-7-10-8-14-3M532 62c-4-6-11-5-13 1'/><path class='ta-burbuja' d='M639 150a3 3 0 1 0 6 0a3 3 0 1 0-6 0m108-4a3 3 0 1 0 6 0a3 3 0 1 0-6 0'/><path class='ta-burbuja ta-burbuja-media' d='M702 160a2 2 0 1 0 4 0a2 2 0 1 0-4 0m68-4a2 2 0 1 0 4 0a2 2 0 1 0-4 0'/><path class='ta-burbuja ta-burbuja-honda' d='M610 158a2 2 0 1 0 4 0a2 2 0 1 0-4 0m77-12a3 3 0 1 0 6 0a3 3 0 1 0-6 0'/>","<path class='ta-crestas' d='M444 28q15-7 30 0 15-7 30 0 15-7 30 0 15-7 30 0 15-7 30 0 15-7 30 0 15-7 30 0 15-7 30 0'/><path class='ta-crestas ta-crestas-otras' d='M916 28q15-7 30 0 15-7 30 0 15-7 30 0 15-7 30 0 15-7 30 0 15-7 30 0 15-7 30 0 15-7 30 0'/><path class='ta-burbuja' d='M476 12h0m136-3h0m294 2h0m140-3h0m104 4h0'/>"],"indigo":["<path class='ta-cortina ta-cortina-alta' d='M470 48v28m30-32v32m30-34v26m30-24v30m30-34v34m30-38v28m30-30v24m30-22v30m30-32v34m30-38v26m30-24v22'/><path class='ta-cortina' d='M444 74v34m18-38v40m18-44v46m18-48v42m18-40v36m18-32v30m18-28v34m18-36v42m18-48v48m18-54v44m18-46v38m18-36v32m18-28v36m18-34v44m18-46v50m18-54v42m18-44v36m18-34v30m18-26v26'/><path class='ta-cortina ta-cortina-baja' d='M600 110v18m26-22v22m26-24v26m26-24v20m26-16v24m26-26v18m26-22v22'/>","<path class='ta-velo' d='M444 2v9m18-9v12m18-12v8m18-8v13m18-13v10m18-10v7m18-7v11m18-11v9m18-9v13m18-13v8m18-8v11m18-11v9m18-9v12m18-12v8'/><path class='ta-velo ta-velo-otro' d='M920 2v9m18-9v12m18-12v8m18-8v13m18-13v10m18-10v7m18-7v11m18-11v9m18-9v13m18-13v8m18-8v11m18-11v9m18-9v12m18-12v8'/>"],"grafito":["<path class='ta-horizontales' d='M440 46h340m-340 20h340m-340 20h340m-340 20h340m-340 20h340m-340 20h340'/><path class='ta-verticales' d='M440 46v100m20-100v100m20-100v100m20-100v100m20-100v100m20-100v100m20-100v100m20-100v100m20-100v100m20-100v100m20-100v100m20-100v100m20-100v100m20-100v100m20-100v100m20-100v100m20-100v100m20-100v100'/><path class='ta-punta' d='M0 0h0'/>","<path class='ta-regla' d='M444 28h256M444 28v-8m42 8v-4m42 4v-8m42 8v-4m42 4v-8m42 8v-4m42 4v-8M900 28h256M900 28v-8m42 8v-4m42 4v-8m42 8v-4m42 4v-8m42 8v-4m42 4v-8M790 28h40l-40-22z'/><path class='ta-punta' d='M0 0h0'/>"],"turquesa":["<path class='ta-onda' d='M520 100a120 40 0 1 0 240 0a120 40 0 1 0-240 0'/><path class='ta-onda ta-onda-segunda' d='M520 100a120 40 0 1 0 240 0a120 40 0 1 0-240 0'/><path class='ta-onda ta-onda-tercera' d='M520 100a120 40 0 1 0 240 0a120 40 0 1 0-240 0'/><path class='ta-gota' d='M640 91v7'/>","<path class='ta-gota-quieta' d='M572 28h0m432 0h0'/><path class='ta-onda' d='M542 28a30 3 0 1 0 60 0a30 3 0 1 0-60 0'/><path class='ta-onda ta-onda-lejana' d='M974 28a30 3 0 1 0 60 0a30 3 0 1 0-60 0'/>"],"pino":["<path class='ta-pinos' d='M540 82l-7 13h5l-10 13h6l-12 16h36l-12-16h6l-10-13h5zm0 42v8M598 66l-9 16h6l-12 17h7l-14 19h44l-14-19h7l-12-17h6zm0 52v10M652 90l-6 12h4l-8 11h5l-11 14h32l-11-14h5l-8-11h4zm0 37v7'/><path class='ta-bruma' d='M440 112h330'/><path class='ta-bruma ta-bruma-baja' d='M470 126h300'/><path class='ta-aguja' d='M560 66l4 8m-4-8l-4 8'/><path class='ta-aguja ta-aguja-media' d='M614 64l4 8m-4-8l-4 8'/><path class='ta-aguja ta-aguja-tarde' d='M668 72l4 8m-4-8l-4 8'/>","<path class='ta-pinos' d='M552 19l-3 5h2l-4 5h10l-4-5h2zm0 10v3M564 21l-3 5h2l-4 5h10l-4-5h2zm0 10v3M998 21l-3 5h2l-4 5h10l-4-5h2zm0 10v3M1010 19l-3 5h2l-4 5h10l-4-5h2zm0 10v3'/><path class='ta-bruma' d='M520 27h580'/>"],"cielo":["<path class='ta-sol' d='M699 86a13 13 0 1 0 26 0a13 13 0 1 0-26 0'/><path class='ta-halo' d='M688 86a24 24 0 1 0 48 0a24 24 0 1 0-48 0'/><path class='ta-nube' d='M468 96h86a12 12 0 0 0-8-21a18 18 0 0 0-32-9a14 14 0 0 0-26 8a15 15 0 0 0-20 22z'/><path class='ta-nube ta-nube-lenta' d='M598 132h62a10 10 0 0 0-6-17a14 14 0 0 0-26-6a11 11 0 0 0-20 7a10 10 0 0 0-10 16z'/>","<path class='ta-sol' d='M794 0a6 6 0 0 0 12 0'/><path class='ta-halo' d='M789 0a11 11 0 1 0 22 0a11 11 0 1 0-22 0'/><path class='ta-nube' d='M600 31h30a4 4 0 0 0-4-6a6 6 0 0 0-11-2a5 5 0 0 0-9 2a4 4 0 0 0-6 6z'/><path class='ta-nube ta-nube-lenta' d='M960 31h26a4 4 0 0 0-4-5a5 5 0 0 0-9-2a4 4 0 0 0-8 2a4 4 0 0 0-5 5z'/>"],"cobalto":["<path class='ta-chip' d='M452 74h24v46h-24zM476 82h6m-6 10h6m-6 10h6m-6 10h6'/><path class='ta-pista' d='M482 82h36l14-14h86l10 10h46M674 78a3 3 0 1 0 6 0a3 3 0 1 0-6 0'/><path class='ta-pista ta-pista-media' d='M482 92h110l12 12h62M666 104a3 3 0 1 0 6 0a3 3 0 1 0-6 0'/><path class='ta-pista ta-pista-tarde' d='M482 102h24l22 22h120l8-8h24M680 116a3 3 0 1 0 6 0a3 3 0 1 0-6 0'/>","<path class='ta-pista' d='M520 3h44l4 4h64l4-4h36M672 3a3 3 0 1 0 6 0a3 3 0 1 0-6 0'/><path class='ta-pista ta-pista-media' d='M950 29h50l4-4h70l4 4h40M1118 29a3 3 0 1 0 6 0a3 3 0 1 0-6 0'/>"],"lavanda":["<path class='ta-espigas' d='M690 158q-6-46 2-92M700 158q2-50 18-86M682 158q-14-40-22-74'/><path class='ta-espigas ta-botones' d='M686 92h0m5-5h0m-5-6h0m6-5h0m-4-6h0m19 23h0m6-5h0m-4-6h0m6-5h0m-2-6h0m-47 32h0m-5-5h0m4-6h0m-5-5h0m2-5h0'/><path class='ta-petalo' d='M612 60q4-5 8 0q-4 5-8 0'/><path class='ta-petalo ta-petalo-segundo' d='M640 104q4-5 8 0q-4 5-8 0'/><path class='ta-petalo ta-petalo-tercero' d='M588 86q4-5 8 0q-4 5-8 0'/>","<path class='ta-tallos' d='M566 32q-1-6 2-12M1004 32q-1-6 2-12'/><path class='ta-botones' d='M565 24h0m4-2h0m-3-2h0m437 4h0m4-2h0m-3-2h0'/><path class='ta-petalo' d='M640 26q4-5 8 0q-4 5-8 0'/>"],"uva":["<path class='ta-racimo' d='M598 96a6 6 0 1 0 12 0a6 6 0 1 0-12 0m13 0a6 6 0 1 0 12 0a6 6 0 1 0-12 0m13 0a6 6 0 1 0 12 0a6 6 0 1 0-12 0m-20 11a6 6 0 1 0 12 0a6 6 0 1 0-12 0m13 0a6 6 0 1 0 12 0a6 6 0 1 0-12 0m-6 11a6 6 0 1 0 12 0a6 6 0 1 0-12 0M617 90q0-8 7-12q4-16 22-14q-2 16-22 14m8-4q8-6 13-1t-2 7M560 140q30-6 60 0t60 0'/><path class='ta-brillo' d='M600 94a4 4 0 0 1 3-3M619 105a4 4 0 0 1 3-3'/><path class='ta-brillo ta-brillo-otro' d='M626 94a4 4 0 0 1 3-3M606 105a4 4 0 0 1 3-3'/><path class='ta-hervor' d='M594 137h0'/><path class='ta-hervor ta-hervor-luego' d='M646 138h0'/>","<path class='ta-racimo' d='M520 2q25 5 50 0t50 0M960 2q25 5 50 0t50 0M584 7a2 2 0 1 0 4 0a2 2 0 1 0-4 0m5 0a2 2 0 1 0 4 0a2 2 0 1 0-4 0m-3 4a2 2 0 1 0 4 0a2 2 0 1 0-4 0m435-4a2 2 0 1 0 4 0a2 2 0 1 0-4 0m5 0a2 2 0 1 0 4 0a2 2 0 1 0-4 0m-3 4a2 2 0 1 0 4 0a2 2 0 1 0-4 0'/><path class='ta-brillo' d='M585 6h0M1022 6h0'/>"]};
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
var conPapel = document.getElementById('p-analizar');
var entiende = window.CSS && CSS.supports && CSS.supports('selector(:has(a))');
if (!conPapel || entiende) {
document.body.insertBefore(capa('ta-ambiente', '800 450', tema[0]), document.body.firstChild);
}
var cabecera = document.querySelector('#app > header');
if (cabecera) {
cabecera.classList.add('ta-con-firma');
cabecera.appendChild(capa('ta-firma', '1600 32', tema[1]));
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