/* ═══════════════════════════════════════════════════════════════════
   D.A.N.Y, el robotcito del motor (20-11-2026, PN-68; el nombre, PN-72 y PN-97)

   Se llamó Glosín hasta que Yesid, el mismo 20-11-2026, pidió: «quiero que
   glosin se llame DAN». Cambió todo lo que se ve y se oye; el código sigue
   diciendo Glosin (window.Glosin, este archivo, la preferencia
   «hus_glosin_escondido»), para que quien ya lo escondió no lo vea volver.

   Desde el 02-12-2026 se llama D.A.N.Y (PN-97). Yesid, viendo la vista previa
   en 3D: «el robot se llame D.A.N.Y». Cambió lo mismo que con DAN, y el
   código sigue igual.

   Yesid, 20-11-2026, con la captura de una mascota sentada sobre la caja de
   escribir de otro programa y la de «Analizar»: «como haria para tener una
   mascota interactiva en la pagina de motor de glosas». Del prototipo escogió
   el robot: «me gusta esa mascota sobre todo el robot con todas esa
   interaciones pero hazlo mas bonito mas cariñoso que de ternura no miedo»;
   «encendida» (para todos, con «Esconder» a un clic); el nombre: «Glosín -
   ese me gusta»; y los colores: «que sus colores sean verde y azul como el
   logo de sinac» (los de static/sinac-logo.svg: cabeza azul cielo, cuerpo
   verde, ojos en el azul oscuro).

   El dibujo cambió el 26-11-2026 (PN-83). Yesid, con la imagen de un personaje
   de caricatura: «me gustaria que DAN fuera mas asi mas vomo amigable mas
   tierno, claro que de cuerpo completo»; y, con el boceto: «me gusta DAN, hazlo
   así». Sigue siendo el robot verde y azul; de la imagen se tomó el estilo, no
   el personaje.

   El dibujo cambió otra vez el 28-11-2026 (PN-88): azul noche, blanco y negro,
   con los ojos ámbar. Yesid, con el boceto: «Seguimos con dan noche azul hojos
   ámbar». Cambia los colores de PN-68; la forma y los estados siguen.

   Dónde vive (un solo archivo para las dos páginas):
   · en «Analizar», sentado sobre la caja de la glosa (modo «caja», en la
     página de siempre, static/index.html);
   · en las demás pantallas, de cuerpo completo en la barra de arriba (modo
     «barra», en la página nueva, static/v2/v2-base.js), para no tapar avisos
     ni botones.
   Esconderlo en una página lo esconde en la otra (localStorage y el aviso
   «storage» del navegador); se trae de vuelta en «Mi cuenta».

   Qué dice: lo de hoy de quien entra (/vida/saludo, el mismo saludo de «Capa
   de Vida»): lo vencido, lo que vence, lo recuperado y la racha; un consejo
   útil; y lo que pasa: piensa mientras se analiza, celebra lo radicado y se
   preocupa si algo falla. No llama a la IA.

   Quieto si el equipo pide menos movimiento (prefers-reduced-motion); se
   maneja con el teclado (Enter lo abre, Escape cierra el globo); no sale al
   imprimir.
   ═══════════════════════════════════════════════════════════════════ */
(function () {
  'use strict';
  if (window.Glosin) return;

  var CLAVE = 'hus_glosin_escondido';
  var ESTADOS = ['reposo', 'saluda', 'pensando', 'celebra', 'preocupada', 'duerme'];
  var DORMIR_EN = 5 * 60 * 1000;
  var PENSAR_HASTA = 3 * 60 * 1000;
  var RENOVAR_SALUDO = 10 * 60 * 1000;

  // ── El dibujo: DAN azul noche (28-11-2026, PN-88) ────────────────────
  // Yesid, 28-11-2026, con el boceto azul noche delante: «Seguimos con dan noche
  // azul hojos ámbar». Casco blanco con luz y sombra, visor negro con los ojos que
  // brillan en ámbar, y el azul noche en los audífonos, el cuello, el corazón, la
  // pantaloneta y las mangas. Cambia los colores de PN-68 (verde y azul del logo);
  // la forma de cuerpo completo y los seis estados siguen como en PN-83. Los nombres
  // de las piezas (gl-…) son los de antes: los estados, el gorro de Navidad y las
  // animaciones de abajo no cambian.
  var VISTA = '0 0 128 168';
  var CORAZON = 'M0 -1.6 c-1.5 -3.2 -6.5 -2.7 -6.2 1 c.25 2.5 3.5 4.2 6.2 6.5 c2.7 -2.3 5.95 -4 6.2 -6.5 c.3 -3.7 -4.7 -4.2 -6.2 -1z';
  var CHISPA = 'M0 -6 L1.6 -1.6 L6 0 L1.6 1.6 L0 6 L-1.6 1.6 L-6 0 L-1.6 -1.6Z';
  // Un bracito: el borde, el brazo blanco, la manga azul y la mano.
  function brazo(x1, y1, x2, y2) {
    var mx = x1 + (x2 - x1) * 0.36;
    var my = y1 + (y2 - y1) * 0.36;
    var l = ' x1="' + x1 + '" y1="' + y1 + '" x2="' + x2 + '" y2="' + y2 + '"';
    return '<line class="gl-brazo-borde"' + l + '/><line class="gl-brazo"' + l + '/>' +
      '<line class="gl-manga" x1="' + x1 + '" y1="' + y1 + '" x2="' + mx.toFixed(1) + '" y2="' + my.toFixed(1) + '"/>' +
      '<circle class="gl-mano" cx="' + x2 + '" cy="' + y2 + '" r="6.4"/>';
  }
  var SVG =
    '<defs>' +
    '<radialGradient id="gl-casco" cx="36%" cy="26%" r="80%"><stop offset="0" stop-color="#ffffff"/><stop offset=".55" stop-color="#f1f4f9"/><stop offset="1" stop-color="#c9d3e1"/></radialGradient>' +
    '<radialGradient id="gl-blanco" cx="38%" cy="28%" r="85%"><stop offset="0" stop-color="#ffffff"/><stop offset=".6" stop-color="#eef2f7"/><stop offset="1" stop-color="#cdd6e2"/></radialGradient>' +
    '<linearGradient id="gl-azul" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#24497f"/><stop offset="1" stop-color="#0c1d3a"/></linearGradient>' +
    '<linearGradient id="gl-azul-lineal" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#24497f"/><stop offset="1" stop-color="#102448"/></linearGradient>' +
    '<radialGradient id="gl-visor" cx="40%" cy="30%" r="85%"><stop offset="0" stop-color="#26303f"/><stop offset=".7" stop-color="#0b0f17"/><stop offset="1" stop-color="#030508"/></radialGradient>' +
    '<linearGradient id="gl-rojo" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#ef4444"/><stop offset="1" stop-color="#a51c1c"/></linearGradient>' +
    '<filter id="gl-brillo" x="-40%" y="-40%" width="180%" height="180%"><feGaussianBlur stdDeviation="1.7" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>' +
    '<clipPath id="gl-torso"><rect x="40" y="101" width="48" height="49" rx="21"/></clipPath>' +
    '</defs>' +
    '<ellipse cx="64" cy="163.5" rx="28" ry="4.2" fill="#0b1426" opacity=".14"/>' +
    '<g class="gl-todo">' +
    // Los bracitos van detrás del cuerpo: cada estado muestra una postura (abajo,
    // saludando, arriba, las manos juntas).
    '<g class="gl-pose-abajo">' + brazo(45, 113, 33, 137) + brazo(83, 113, 95, 137) + '</g>' +
    '<g class="gl-pose-saluda">' + brazo(45, 113, 33, 137) + '<g class="gl-mano-saluda">' + brazo(83, 111, 106, 90) + '</g></g>' +
    '<g class="gl-pose-arriba">' + brazo(45, 111, 20, 90) + brazo(83, 111, 108, 90) + '</g>' +
    '<g class="gl-pose-juntos">' + brazo(45, 113, 57, 136) + brazo(83, 113, 71, 136) + '</g>' +
    // Piernas y zapatos (la suela azul).
    '<g class="gl-pies"><rect x="49" y="144" width="11" height="10" rx="4" fill="#f1f4f8" stroke="#b4c0d1" stroke-width="1.2"/>' +
    '<rect x="68" y="144" width="11" height="10" rx="4" fill="#f1f4f8" stroke="#b4c0d1" stroke-width="1.2"/>' +
    '<ellipse cx="54" cy="157.6" rx="11.2" ry="6" fill="url(#gl-azul)"/><ellipse cx="54" cy="155.4" rx="10.4" ry="5.4" fill="url(#gl-blanco)"/>' +
    '<ellipse cx="74" cy="157.6" rx="11.2" ry="6" fill="url(#gl-azul)"/><ellipse cx="74" cy="155.4" rx="10.4" ry="5.4" fill="url(#gl-blanco)"/></g>' +
    // El cuerpo: blanco, con la pantaloneta azul, el cuello y el corazón que late.
    '<g clip-path="url(#gl-torso)"><rect x="40" y="101" width="48" height="49" rx="21" fill="url(#gl-blanco)"/>' +
    '<path d="M38 133 Q64 143 90 133 V152 H38Z" fill="url(#gl-azul)"/></g>' +
    '<rect x="40" y="101" width="48" height="49" rx="21" fill="none" stroke="#b4c0d1" stroke-width="1.2"/>' +
    '<ellipse cx="64" cy="103" rx="15" ry="4.6" fill="url(#gl-azul)"/>' +
    '<circle cx="64" cy="119" r="6.4" fill="url(#gl-azul)"/>' +
    '<g transform="translate(64 119.6) scale(.6)"><path class="gl-latido gl-corazon" d="' + CORAZON + '" fill="#ffffff"/></g>' +
    // Los audífonos; la cabeza tapa la mitad de adentro.
    '<rect x="4" y="50" width="15" height="32" rx="7.5" fill="url(#gl-azul)"/><rect x="7.5" y="56" width="4" height="18" rx="2" fill="#5b82bd" opacity=".55"/>' +
    '<rect x="109" y="50" width="15" height="32" rx="7.5" fill="url(#gl-azul)"/><rect x="116.5" y="56" width="4" height="18" rx="2" fill="#5b82bd" opacity=".55"/>' +
    // Las antenas (en diciembre las tapa el gorro).
    '<g class="gl-antena"><path d="M46 27 L39 12" stroke="#8d9bb0" stroke-width="2.6" stroke-linecap="round"/><circle cx="38" cy="9.5" r="4.4" fill="url(#gl-azul)"/>' +
    '<path d="M82 27 L89 12" stroke="#8d9bb0" stroke-width="2.6" stroke-linecap="round"/><circle cx="90" cy="9.5" r="4.4" fill="url(#gl-azul)"/></g>' +
    // El casco y su brillo.
    '<rect x="12" y="22" width="104" height="88" rx="44" fill="url(#gl-casco)"/>' +
    '<rect x="12" y="22" width="104" height="88" rx="44" fill="none" stroke="#b4c0d1" stroke-width="1.2"/>' +
    '<path d="M30 41 Q43 29 63 27.5" stroke="#ffffff" stroke-width="5" stroke-linecap="round" fill="none" opacity=".95"/>' +
    // El visor negro.
    '<rect x="24" y="40" width="80" height="57" rx="27" fill="url(#gl-visor)" stroke="#060a12" stroke-width="1.4"/>' +
    '<path d="M36 50 Q46 43.5 60 43.2" stroke="#ffffff" stroke-width="3.2" stroke-linecap="round" fill="none" opacity=".2"/>' +
    '<circle cx="93" cy="55" r="1.7" fill="#ffffff" opacity=".25"/>' +
    // La cara que brilla, en ámbar.
    '<g filter="url(#gl-brillo)">' +
    '<ellipse class="gl-luz gl-mejilla" cx="38.5" cy="82" rx="6" ry="3" opacity=".3"/><ellipse class="gl-luz gl-mejilla" cx="89.5" cy="82" rx="6" ry="3" opacity=".3"/>' +
    '<g class="gl-ojos">' +
    '<g class="gl-abiertos"><g class="gl-pupilas"><ellipse class="gl-luz" cx="48" cy="66" rx="6.2" ry="7.6"/><ellipse class="gl-luz" cx="80" cy="66" rx="6.2" ry="7.6"/>' +
    '<circle cx="50.2" cy="62.6" r="1.8" fill="#ffffff"/><circle cx="82.2" cy="62.6" r="1.8" fill="#ffffff"/></g></g>' +
    '<g class="gl-felices"><g class="gl-trazo" stroke-width="4.2"><path d="M41 71 L48 62 L55 71"/><path d="M73 71 L80 62 L87 71"/></g></g>' +
    '<g class="gl-cerrados"><g class="gl-trazo" stroke-width="4.2"><path d="M40 66 Q48 73 56 66"/><path d="M72 66 Q80 73 88 66"/></g></g>' +
    '</g>' +
    '<g class="gl-cejas"><g class="gl-trazo" stroke-width="3"><path d="M40 57 L52 53"/><path d="M88 57 L76 53"/></g></g>' +
    '<g class="gl-boca"><path class="gl-trazo" stroke-width="3.4" d="M57 81 Q64 87 71 81"/></g>' +
    '<g class="gl-boca-abierta"><path class="gl-luz" d="M55 79 Q64 90 73 79 Z"/></g>' +
    '<g class="gl-boca-grande"><path class="gl-luz" d="M53 78 Q64 93 75 78 Z"/></g>' +
    '<g class="gl-boca-o"><circle class="gl-trazo" stroke-width="2.8" cx="67" cy="83" r="3.2"/></g>' +
    '<g class="gl-boca-ondita"><path class="gl-trazo" stroke-width="2.8" d="M55 84 Q58 81 61 84 T67 84 T73 84"/></g>' +
    '<g class="gl-boca-dormida"><ellipse class="gl-luz" cx="64" cy="84" rx="2.6" ry="1.8" opacity=".8"/></g>' +
    '<g class="gl-estrellas"><g class="gl-luz"><path transform="translate(12 58)" d="' + CHISPA + '"/><path transform="translate(116 46) scale(.8)" d="' + CHISPA + '"/>' +
    '<path transform="translate(22 30) scale(.6)" d="' + CHISPA + '"/></g></g>' +
    '</g>' +
    '<path class="gl-gota" d="M108 40 q4.2 6.8 0 10 q-4.2 -3.2 0 -10Z" fill="#7cc8f2"/>' +
    '<g class="gl-ondas" stroke-width="2.2" stroke-linecap="round" fill="none"><path d="M115 87 q5 -3 4 -9"/><path d="M120 97 q6 -2 6.5 -9"/></g>' +
    // En diciembre: el gorro de Navidad, en lugar de las antenas.
    '<g class="gl-gorro"><path d="M22 48 Q32 6 94 8.5 Q86 24 104 46 Q64 28 22 48Z" fill="url(#gl-rojo)"/>' +
    '<path d="M14 52 Q64 24 114 52 L113 63 Q64 36 15 63Z" fill="#ffffff" stroke="#dce3ec" stroke-width="1"/>' +
    '<circle cx="95" cy="9.5" r="7" fill="#ffffff" stroke="#dce3ec" stroke-width="1"/></g>' +
    '</g>' +
    '<g class="gl-puntos"><circle cx="104" cy="30" r="3.3"/><circle cx="112" cy="22" r="3.3"/><circle cx="120" cy="14" r="3.3"/></g>' +
    '<g class="gl-zz" font-family="system-ui, sans-serif" font-weight="800"><text x="103" y="35" font-size="17">z</text><text x="114" y="21" font-size="12">z</text></g>';

  var CSS =
    // Los ojos ámbar (PN-88) y el azul de los detalles; en oscuro, el detalle va claro.
    '.gl{font-family:inherit;--gl-ojo:#ffc46b;--gl-detalle:#1d3a66}' +
    'body.dark .gl,body.dark-mode .gl{--gl-detalle:#8ee3ff}' +
    '.gl[hidden],.gl-globo[hidden]{display:none!important}' +
    '.gl-boton{border:none;background:none;padding:0;cursor:pointer;display:block;border-radius:16px}' +
    '.gl-boton:focus-visible{outline:3px solid #1d4ed8;outline-offset:3px}' +
    '.gl-boton svg{display:block;overflow:visible}' +
    // --gl-lado: lo que mide D.A.N.Y sobre la caja. El plano, 80; el muñeco 3D de
    // Navidad (static/dany3d.js) lo sube a 130 (02-12-2026). Con 80 todo queda igual.
    '.gl-caja{--gl-lado:80px;position:absolute;left:18px;top:calc(4px - var(--gl-lado));z-index:6}' +
    // Sin sitio encima (una glosa abierta esconde el saludo y la caja queda
    // pegada al borde): se sienta al lado, a la izquierda (acomodar).
    '.gl-caja.gl-al-lado{left:calc(-12px - var(--gl-lado));top:-2px}' +
    '.gl-caja .gl-boton svg{width:80px;height:80px}' +
    '.gl-barra{position:relative;display:inline-flex;align-items:center}' +
    // 26-11-2026 (PN-83): en la barra, de cuerpo completo y del alto de la barra.
    '.gl-barra .gl-boton svg{width:31px;height:40px}' +
    '.gl-todo{transform-origin:64px 160px;transform-box:view-box}' +
    '.gl-mano-saluda{transform-origin:83px 111px;transform-box:view-box}' +
    '.gl-ojos{transform-origin:64px 66px;transform-box:view-box}' +
    '.gl-brazo-borde{stroke:#b4c0d1;stroke-width:12.6;stroke-linecap:round}' +
    '.gl-brazo{stroke:#f7f9fc;stroke-width:10;stroke-linecap:round}' +
    '.gl-manga{stroke:url(#gl-azul-lineal);stroke-width:10.4;stroke-linecap:round}' +
    '.gl-mano{fill:#ffffff;stroke:#b4c0d1;stroke-width:1.3}' +
    '.gl .gl-luz{fill:var(--gl-ojo)}' +
    '.gl .gl-trazo{stroke:var(--gl-ojo);fill:none;stroke-linecap:round;stroke-linejoin:round}' +
    '.gl-puntos,.gl-zz{fill:var(--gl-detalle)}' +
    '.gl-ondas{stroke:var(--gl-detalle)}' +
    '.gl-mejilla{transition:opacity .25s,transform .25s;transform-box:fill-box;transform-origin:center}' +
    '.gl-boton:hover .gl-mejilla,.gl-boton:focus-visible .gl-mejilla{opacity:.75;transform:scale(1.25)}' +
    // Lo que no es del reposo va escondido; cada estado muestra lo suyo.
    '.gl-gorro,.gl-cerrados,.gl-felices,.gl-cejas,.gl-boca-abierta,.gl-boca-grande,.gl-boca-o,.gl-boca-ondita,.gl-boca-dormida,' +
    '.gl-zz,.gl-puntos,.gl-gota,.gl-ondas,.gl-estrellas,.gl-pose-saluda,.gl-pose-arriba,.gl-pose-juntos{display:none}' +
    'html[data-skin="navidad"] .gl-gorro{display:inline}' +
    'html[data-skin="navidad"] .gl-antena{display:none}' +
    '.gl-saluda .gl-pose-abajo,.gl-celebra .gl-pose-abajo,.gl-preocupada .gl-pose-abajo{display:none}' +
    '.gl-saluda .gl-pose-saluda,.gl-saluda .gl-ondas,.gl-celebra .gl-pose-arriba,.gl-celebra .gl-estrellas,' +
    '.gl-preocupada .gl-pose-juntos,.gl-preocupada .gl-cejas{display:inline}' +
    '.gl-duerme .gl-abiertos,.gl-celebra .gl-abiertos{display:none}' +
    '.gl-duerme .gl-cerrados,.gl-celebra .gl-felices{display:inline}' +
    '.gl-saluda .gl-boca,.gl-celebra .gl-boca,.gl-pensando .gl-boca,.gl-preocupada .gl-boca,.gl-duerme .gl-boca{display:none}' +
    '.gl-saluda .gl-boca-abierta,.gl-celebra .gl-boca-grande,.gl-pensando .gl-boca-o,.gl-preocupada .gl-boca-ondita,.gl-duerme .gl-boca-dormida{display:inline}' +
    '.gl-duerme .gl-zz,.gl-pensando .gl-puntos,.gl-preocupada .gl-gota{display:inline}' +
    '.gl-pensando .gl-pupilas{transform:translate(2px,-4px)}' +
    '.gl-duerme .gl-latido,.gl-duerme .gl-corazon{opacity:.4}' +
    '@media (prefers-reduced-motion:no-preference){' +
    '.gl-reposo .gl-todo{animation:gl-respirar 3.4s ease-in-out infinite}' +
    '.gl-ojos{animation:gl-parpadear 5s infinite}' +
    '.gl-duerme .gl-ojos,.gl-celebra .gl-ojos{animation:none}' +
    '.gl-latido{animation:gl-latir 1.6s ease-in-out infinite;transform-box:fill-box;transform-origin:center}' +
    '.gl-duerme .gl-latido{animation:none}' +
    '.gl-saluda .gl-mano-saluda{animation:gl-saludar .55s ease-in-out 4}' +
    '.gl-saluda .gl-todo{animation:gl-ladear 2.2s ease-in-out 1}' +
    '.gl-celebra .gl-todo{animation:gl-saltar .6s ease-out 3}' +
    '.gl-celebra .gl-estrellas{animation:gl-brillar .6s ease-in-out 3}' +
    '.gl-pensando .gl-puntos circle{animation:gl-punto 1.2s infinite}' +
    '.gl-pensando .gl-puntos circle:nth-child(2){animation-delay:.2s}' +
    '.gl-pensando .gl-puntos circle:nth-child(3){animation-delay:.4s}' +
    '.gl-duerme .gl-zz text{animation:gl-flotar 2.6s ease-in-out infinite}' +
    '.gl-duerme .gl-zz text:nth-child(2){animation-delay:1.1s}' +
    '.gl-duerme .gl-todo{animation:gl-respirar 5s ease-in-out infinite}' +
    '.gl-preocupada .gl-gota{animation:gl-resbalar 1.8s ease-in infinite}' +
    '.gl-mimo{animation:gl-mimo 1.4s ease-out forwards}' +
    '}' +
    '@media (prefers-reduced-motion:reduce){.gl-mimo{display:none}}' +
    // Las distancias van en las unidades del dibujo (168 de alto).
    '@keyframes gl-respirar{0%,100%{transform:translateY(0)}50%{transform:translateY(-4px)}}' +
    '@keyframes gl-parpadear{0%,93%,100%{transform:scaleY(1)}96%{transform:scaleY(.12)}}' +
    '@keyframes gl-latir{0%,100%{transform:scale(1)}15%{transform:scale(1.25)}30%{transform:scale(1)}45%{transform:scale(1.18)}}' +
    '@keyframes gl-saludar{0%,100%{transform:rotate(0)}50%{transform:rotate(-16deg)}}' +
    '@keyframes gl-ladear{0%,100%{transform:rotate(0)}30%,70%{transform:rotate(-5deg)}}' +
    '@keyframes gl-saltar{0%,100%{transform:translateY(0)}45%{transform:translateY(-24px)}}' +
    '@keyframes gl-brillar{0%,100%{opacity:1}50%{opacity:.35}}' +
    '@keyframes gl-punto{0%,100%{opacity:.25}50%{opacity:1}}' +
    '@keyframes gl-flotar{0%{opacity:0;transform:translate(0,0)}30%{opacity:1}100%{opacity:0;transform:translate(16px,-28px)}}' +
    '@keyframes gl-resbalar{0%{opacity:0;transform:translateY(0)}30%{opacity:1}100%{opacity:0;transform:translateY(12px)}}' +
    '@keyframes gl-mimo{0%{opacity:0;transform:translate(0,0) scale(.6)}20%{opacity:1}100%{opacity:0;transform:translate(var(--gl-dx),-46px) scale(1.15)}}' +
    '.gl-mimo{position:absolute;pointer-events:none;font-size:16px;line-height:1;color:#f59e0b;z-index:7}' +
    '.gl-mimo:nth-of-type(2n){color:#3b6fb6}' +
    // El globo
    // El globo, en el azul noche de DAN (PN-88).
    '.gl-globo{position:absolute;z-index:3100;width:min(340px,calc(100vw - 32px));background:#fff;color:#0f172a;border:1px solid #c7d4ea;' +
    'border-radius:16px;padding:12px 14px;box-shadow:0 10px 28px rgba(19,41,75,.18);font-size:.9rem;text-align:left;line-height:1.45}' +
    '.gl-caja .gl-globo{left:calc(var(--gl-lado) + 14px);top:-26px}' +
    '.gl-barra .gl-globo{right:-6px;top:calc(100% + 10px)}' +
    '.gl-globo::before{content:"";position:absolute;width:14px;height:14px;background:inherit;border:1px solid #c7d4ea;transform:rotate(45deg)}' +
    '.gl-caja .gl-globo::before{left:-8px;top:40px;border-top:none;border-right:none}' +
    '.gl-barra .gl-globo::before{right:18px;top:-8px;border-bottom:none;border-right:none}' +
    '.gl-quien{margin:0 0 4px;font-size:.76rem;font-weight:700;letter-spacing:.03em;color:#1d3a66}' +
    '.gl-texto{margin:0 0 8px}' +
    '.gl-acciones{display:flex;gap:8px;flex-wrap:wrap}' +
    '.gl-acciones button{font:inherit;font-size:.84rem;border-radius:999px;padding:5px 12px;cursor:pointer;border:1px solid #e2e8f0;background:#fff;color:#0f172a}' +
    '.gl-acciones .gl-ir{background:#13294b;border-color:#13294b;color:#fff}' +
    'body.dark .gl-globo,body.dark-mode .gl-globo{background:#0f1a2e;color:#e2e8f0;border-color:#24497f}' +
    'body.dark .gl-quien,body.dark-mode .gl-quien{color:#ffc46b}' +
    'body.dark .gl-globo::before,body.dark-mode .gl-globo::before{border-color:#24497f}' +
    'body.dark .gl-acciones button:not(.gl-ir),body.dark-mode .gl-acciones button:not(.gl-ir){background:#1e293b;color:#e2e8f0;border-color:#334155}' +
    '@media (max-width:760px){.gl-caja{display:none}}' +
    '@media print{.gl{display:none!important}}';

  // ── Lo que hay en esta página ───────────────────────────────────────
  var caja = null; // el contenedor de Glosín
  var boton = null;
  var globo = null;
  var opciones = {};
  var pausado = false;
  var modoActual = 'caja';
  var margenPuesto = 0;
  var cual = 0;
  var saludo = null;
  var saludoEn = 0;
  var pedido = null;
  var reloj = { volver: null, dormir: null, globo: null };
  var estadoActual = 'reposo';

  function leer(k) {
    try {
      return localStorage.getItem(k);
    } catch (e) {
      return null;
    }
  }
  function escondido() {
    return leer(CLAVE) === '1';
  }
  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function num(n) {
    if (window.V2 && V2.num) return V2.num(n);
    if (typeof window.fmtNum === 'function') return window.fmtNum(n);
    return Number(n || 0).toLocaleString('es-CO');
  }
  function plata(n) {
    if (window.V2 && V2.cop) return V2.cop(n);
    if (typeof window.fmtCOP === 'function') return window.fmtCOP(n);
    return '$ ' + Math.round(Number(n || 0)).toLocaleString('es-CO');
  }
  function ir(hash) {
    if (opciones.ir) return opciones.ir(hash);
    try {
      (window.top || window).location.hash = hash;
    } catch (e) {
      location.hash = hash;
    }
  }
  function avisar(texto) {
    if (opciones.avisar) return opciones.avisar(texto);
    if (window.V2 && V2.aviso) return V2.aviso(texto);
    if (typeof window.toast === 'function') return window.toast('D.A.N.Y', texto, 'info');
  }

  function ponerEstilos() {
    if (document.getElementById('gl-estilos')) return;
    var s = document.createElement('style');
    s.id = 'gl-estilos';
    s.textContent = CSS;
    (document.head || document.documentElement).appendChild(s);
  }

  // ── Los estados ─────────────────────────────────────────────────────
  function ponerEstado(nombre, html, accion) {
    if (!caja || ESTADOS.indexOf(nombre) < 0) return;
    ESTADOS.forEach(function (k) {
      caja.classList.remove('gl-' + k);
    });
    // Se lee el ancho para que la animación vuelva a arrancar si se repite.
    void caja.offsetWidth;
    caja.classList.add('gl-' + nombre);
    estadoActual = nombre;
    caja.setAttribute('data-estado', nombre);
    clearTimeout(reloj.volver);
    var dura = { saluda: 2300, celebra: 2400, pensando: PENSAR_HASTA, preocupada: 12000 }[nombre];
    if (dura) {
      reloj.volver = setTimeout(function () {
        ponerEstado('reposo');
      }, dura);
    }
    if (html) hablar(html, accion, 8000);
    else if (nombre === 'duerme') cerrarGlobo(false);
  }

  // ── El globo ────────────────────────────────────────────────────────
  // cerrarEn: los mensajes que salen solos (el análisis terminó, algo falló,
  // quedó radicada) se cierran a los segundos; el que se abre tocándolo se
  // queda hasta que lo cierren.
  function hablar(html, accion, cerrarEn) {
    if (!globo || caja.hidden) return;
    clearTimeout(reloj.globo);
    if (cerrarEn) {
      reloj.globo = setTimeout(function () {
        if (!caja.matches(':hover') && !caja.contains(document.activeElement)) cerrarGlobo(false);
      }, cerrarEn);
    }
    globo.innerHTML =
      '<p class="gl-quien">D.A.N.Y</p><p class="gl-texto">' + html + '</p><div class="gl-acciones">' +
      (accion ? '<button type="button" class="gl-ir" data-ir="' + esc(accion.ir) + '">' + esc(accion.boton) + '</button>' : '') +
      '<button type="button" data-gl="otra">Otra cosa</button>' +
      '<button type="button" data-gl="esconder">Esconder a D.A.N.Y</button></div>';
    globo.hidden = false;
    boton.setAttribute('aria-expanded', 'true');
    var b = globo.querySelector('[data-ir]');
    if (b) {
      b.onclick = function () {
        cerrarGlobo(false);
        ir(b.getAttribute('data-ir'));
      };
    }
    globo.querySelector('[data-gl="otra"]').onclick = function () {
      cual++;
      contarLoDeHoy(true);
    };
    globo.querySelector('[data-gl="esconder"]').onclick = function () {
      guardarEscondido(true);
      avisar('D.A.N.Y se fue a descansar. Para traerlo de vuelta: «Mi cuenta» → «D.A.N.Y, el robotcito».');
    };
  }
  function cerrarGlobo(enfocar) {
    if (!globo || globo.hidden) return;
    globo.hidden = true;
    boton.setAttribute('aria-expanded', 'false');
    if (enfocar) boton.focus();
  }

  // Lo de hoy: el saludo de «Capa de Vida» (/vida/saludo), pedido una vez cada
  // diez minutos como mucho.
  function pedirSaludo() {
    if (saludo && Date.now() - saludoEn < RENOVAR_SALUDO) return Promise.resolve(saludo);
    if (pedido) return pedido;
    var token = leer('hus_token');
    if (!token || !window.fetch) return Promise.resolve(null);
    pedido = fetch('/vida/saludo', { headers: { Authorization: 'Bearer ' + token } })
      .then(function (r) {
        if (!r.ok) throw new Error(String(r.status));
        return r.json();
      })
      .then(function (d) {
        saludo = d;
        saludoEn = Date.now();
        return d;
      })
      .catch(function () {
        return null;
      })
      .then(function (d) {
        pedido = null;
        return d;
      });
    return pedido;
  }
  function mensajes(s) {
    var lista = [];
    if (s) {
      var hola = '<b>¡' + esc(s.saludo || 'Hola') + (s.nombre ? ', ' + esc(s.nombre) : '') + '!</b> ';
      if (s.vencidas || s.por_vencer) {
        var partes = [];
        if (s.vencidas) partes.push('<b>' + num(s.vencidas) + '</b> ' + (s.vencidas === 1 ? 'vencida' : 'vencidas'));
        if (s.por_vencer) partes.push('<b>' + num(s.por_vencer) + '</b> que ' + (s.por_vencer === 1 ? 'vence' : 'vencen') + ' pronto');
        lista.push({
          html: hola + 'Tiene ' + partes.join(' y ') + '. ¿Empezamos por esas?',
          accion: s.vencidas
            ? { ir: '#/bandeja?pestana=vencidas', boton: 'Ver las vencidas' }
            : { ir: '#/bandeja?pestana=vencen', boton: 'Ver las que vencen' },
        });
      } else {
        lista.push({ html: hola + esc(s.mensaje_pendientes || 'No tiene nada vencido ni por vencer. ¡Qué bien!') });
      }
    } else {
      lista.push({ html: '<b>¡Hola!</b> Soy D.A.N.Y. Estoy aquí para acompañarlo mientras trabaja.' });
    }
    lista.push({
      html: 'Un truquito: en la Bandeja, la tecla <b>J</b> pasa a la siguiente glosa y la <b>K</b> a la anterior.',
      accion: { ir: '#/bandeja?pestana=abiertas', boton: 'Ir a la Bandeja' },
    });
    if (s && (s.recuperado_semana > 0 || s.racha_dias >= 3)) {
      var t = [];
      if (s.recuperado_semana > 0) t.push('Esta semana se recuperaron <b>' + esc(plata(s.recuperado_semana)) + '</b>.');
      if (s.racha_dias >= 3) t.push('¡Lleva ' + num(s.racha_dias) + ' días seguidos respondiendo! 💙');
      lista.push({ html: t.join(' ') });
    } else if (s && s.frase) {
      lista.push({ html: esc(s.frase) });
    }
    return lista;
  }
  // enfocar: el globo se vuelve a dibujar y el botón «Otra cosa» que tenía el
  // foco desaparece; se le devuelve al nuevo, para seguir con el teclado.
  function contarLoDeHoy(enfocar) {
    pedirSaludo().then(function (s) {
      var lista = mensajes(s);
      var m = lista[cual % lista.length];
      hablar(m.html, m.accion);
      if (enfocar) {
        var otra = globo.querySelector('[data-gl="otra"]');
        if (otra) otra.focus();
      }
    });
  }

  // Cuando lo tocan le salen corazones (verdes y azules).
  function mimos() {
    for (var i = 0; i < 4; i++) {
      var c = document.createElement('span');
      c.className = 'gl-mimo';
      c.setAttribute('aria-hidden', 'true');
      c.textContent = '♥';
      var ancho = boton.offsetWidth || 40;
      c.style.left = ancho / 2 - 6 + (i - 1.5) * 9 + 'px';
      c.style.top = '-6px';
      c.style.setProperty('--gl-dx', (i - 1.5) * 9 + 'px');
      c.style.animationDelay = i * 0.12 + 's';
      caja.appendChild(c);
      setTimeout(
        function (el) {
          if (el.parentNode) el.parentNode.removeChild(el);
        },
        1900,
        c
      );
    }
  }

  // ── Se duerme a los 5 minutos sin uso y despierta con cualquier movimiento ──
  function despertar() {
    if (!caja) return;
    if (estadoActual === 'duerme') ponerEstado('reposo');
    clearTimeout(reloj.dormir);
    reloj.dormir = setTimeout(function () {
      if (estadoActual === 'reposo') ponerEstado('duerme');
    }, DORMIR_EN);
  }

  // ── Visible o no ────────────────────────────────────────────────────
  function aplicarVisible() {
    if (!caja) return;
    var antes = caja.hidden;
    caja.hidden = escondido() || pausado;
    if (caja.hidden) cerrarGlobo(false);
    else {
      acomodar();
      if (antes) ponerEstado('saluda');
    }
  }

  // ── Que no quede cortado (20-11-2026) ───────────────────────────────
  // Yesid mandó la captura del PC: con una glosa abierta en «Analizar» solo se
  // le veían los pies. El saludo de arriba se esconde, la caja queda pegada al
  // borde de la pantalla (#p-analizar, que recorta lo que se sale) y Glosín,
  // sentado 76 px por encima, quedaba afuera. Se mide el sitio que hay:
  //  · encima de la caja, si cabe (lo de siempre);
  //  · si no, al lado, a la izquierda, si cabe;
  //  · si tampoco, la caja baja lo justo para que quepa encima.
  // El sitio que necesita sale de lo que mide sobre la caja (--gl-lado): 80 el plano
  // (78 de alto encima y 96 de ancho al lado) y más el muñeco 3D de Navidad.
  function ladoEnLaCaja() {
    return parseFloat(getComputedStyle(caja).getPropertyValue('--gl-lado')) || 80;
  }
  function recortador(el) {
    for (var x = el.parentElement; x && x !== document.body; x = x.parentElement) {
      var cs = getComputedStyle(x);
      if (cs.overflow !== 'visible' || cs.overflowY !== 'visible' || cs.overflowX !== 'visible') return x;
    }
    return document.documentElement;
  }
  // ── Que no tape nada (02-12-2026) ───────────────────────────────────
  // Yesid mandó la captura del PC (3:21 p. m.): con el aviso «Borrador no enviado»
  // encima de la caja, D.A.N.Y se sentaba encima del aviso y le tapaba la letra. El
  // sitio de encima se medía solo hasta el borde que recorta. Ahora se mide también
  // hasta lo primero que esté pintado encima de la caja, en la franja del cuerpo de
  // D.A.N.Y (las puntas de las ramas pueden salirse): un aviso, una pastilla o una
  // letra. El blanco alrededor del saludo, que va centrado, no cuenta, y lo escondido
  // (como la etiqueta para lectores de pantalla, de 1 × 1) tampoco.
  function pintaFondo(cs) {
    if (cs.backgroundImage !== 'none' || cs.boxShadow !== 'none') return true;
    var fondo = cs.backgroundColor;
    if (fondo && fondo !== 'transparent' && !/,\s*0\)$/.test(fondo)) return true;
    return ['Top', 'Right', 'Bottom', 'Left'].some(function (l) {
      return parseFloat(cs['border' + l + 'Width']) > 0 && cs['border' + l + 'Style'] !== 'none';
    });
  }
  function libreEncima(host, marco, rh, lado, alto) {
    // Donde empieza la caja, sin el margen que D.A.N.Y mismo le puso.
    var techo = rh.top - margenPuesto;
    var desde = rh.left + 18 + lado * 0.2;
    var hasta = rh.left + 18 + lado * 0.8;
    var piso = -Infinity;
    var vistos = 0;
    function contar(r) {
      if (r.width < 1 || r.height < 1) return;
      if (r.right <= desde || r.left >= hasta || r.bottom <= techo - alto || r.top >= techo) return;
      if (r.bottom > piso) piso = r.bottom;
    }
    function mirar(n) {
      if (++vistos > 400) return;
      if (n.nodeType === 3) {
        if (!/\S/.test(n.nodeValue)) return;
        var rango = document.createRange();
        rango.selectNodeContents(n);
        var rs = rango.getClientRects();
        for (var i = 0; i < rs.length; i++) contar(rs[i]);
        return;
      }
      if (n.nodeType !== 1) return;
      var r = n.getBoundingClientRect();
      if (r.width < 2 || r.height < 2) return;
      if (r.bottom <= techo - alto || r.top >= techo) return;
      var cs = getComputedStyle(n);
      if (cs.visibility === 'hidden' || cs.opacity === '0') return;
      if (pintaFondo(cs)) return contar(r);
      for (var h = n.firstChild; h; h = h.nextSibling) mirar(h);
    }
    // Lo que va antes de la caja: sus hermanos de arriba y los de sus contenedores,
    // hasta el que recorta.
    for (var x = host; x && x !== marco && x !== document.body; x = x.parentNode) {
      for (var s = x.previousSibling; s; s = s.previousSibling) mirar(s);
    }
    return piso === -Infinity ? Infinity : Math.max(0, techo - piso);
  }
  function acomodar() {
    if (!caja || modoActual !== 'caja' || caja.hidden) return;
    var host = caja.parentNode;
    if (!host || !host.getBoundingClientRect) return;
    var marco = recortador(host);
    var rh = host.getBoundingClientRect();
    var rm = marco.getBoundingClientRect();
    // El sitio encima, sin contar el margen que Glosín mismo puso.
    var arriba = rh.top - rm.top + (marco.scrollTop || 0) - margenPuesto;
    var izquierda = rh.left - rm.left;
    var lado = ladoEnLaCaja();
    var ALTO = lado - 2;
    var ANCHO = lado + 16;
    // Ni lo que esté pintado encima de la caja, como el aviso del borrador (ver arriba).
    arriba = Math.min(arriba, libreEncima(host, marco, rh, lado, ALTO));
    var margen = 0;
    if (arriba >= ALTO) {
      caja.classList.remove('gl-al-lado');
    } else if (izquierda >= ANCHO) {
      caja.classList.add('gl-al-lado');
    } else {
      caja.classList.remove('gl-al-lado');
      margen = Math.ceil(ALTO - arriba);
    }
    if (margen !== margenPuesto) {
      host.style.marginTop = margen ? margen + 'px' : '';
      margenPuesto = margen;
    }
  }
  function guardarEscondido(si) {
    try {
      if (si) localStorage.setItem(CLAVE, '1');
      else localStorage.removeItem(CLAVE);
    } catch (e) {}
    aplicarVisible();
  }
  // Lo que se esconde o se muestra en la otra página (la de siempre va en su
  // marco) llega por el aviso «storage».
  window.addEventListener('storage', function (e) {
    if (e.key === CLAVE) aplicarVisible();
  });

  // ── Montar ──────────────────────────────────────────────────────────
  // donde: el elemento que lo recibe. opciones.modo: 'caja' (sentado sobre
  // ese elemento) o 'barra' (su carita, en la barra de arriba).
  function montar(donde, op) {
    if (caja || !donde) return caja;
    opciones = op || {};
    ponerEstilos();
    var modo = opciones.modo === 'barra' ? 'barra' : 'caja';
    modoActual = modo;
    caja = document.createElement(modo === 'barra' ? 'span' : 'div');
    caja.className = 'gl gl-' + modo + ' gl-reposo';
    caja.id = 'glosin';
    var idGlobo = 'gl-globo';
    caja.innerHTML =
      '<button type="button" class="gl-boton" aria-label="D.A.N.Y, el robotcito del motor: tóquelo para ver lo de hoy" ' +
      'aria-expanded="false" aria-controls="' + idGlobo + '" title="D.A.N.Y">' +
      '<svg viewBox="' + VISTA + '" aria-hidden="true" focusable="false">' + SVG + '</svg></button>' +
      '<div class="gl-globo" id="' + idGlobo + '" role="status" aria-live="polite" hidden></div>';
    if (modo === 'caja' && getComputedStyle(donde).position === 'static') donde.style.position = 'relative';
    if (modo === 'barra') donde.insertBefore(caja, donde.firstChild);
    else donde.appendChild(caja);
    boton = caja.querySelector('.gl-boton');
    globo = caja.querySelector('.gl-globo');
    boton.addEventListener('click', function () {
      mimos();
      if (!globo.hidden) {
        cerrarGlobo(false);
        ponerEstado('reposo');
        return;
      }
      ponerEstado('saluda');
      contarLoDeHoy();
    });
    // Escape cierra el globo esté donde esté el foco, y lo deja en Glosín si
    // estaba adentro.
    document.addEventListener('keydown', function (e) {
      if (e.key !== 'Escape' || globo.hidden) return;
      var adentro = caja.contains(document.activeElement) || document.activeElement === document.body;
      cerrarGlobo(adentro);
    });
    document.addEventListener('pointerdown', function (e) {
      if (!globo.hidden && !caja.contains(e.target)) cerrarGlobo(false);
    });
    ['mousemove', 'keydown', 'pointerdown', 'scroll'].forEach(function (ev) {
      document.addEventListener(ev, despertar, { passive: true });
    });
    aplicarVisible();
    if (!caja.hidden) ponerEstado('saluda');
    despertar();
    // Cuando cambia lo de alrededor (se abre o se cierra una glosa, cambia el
    // ancho de la ventana), se vuelve a medir el sitio.
    if (modo === 'caja') {
      if (window.ResizeObserver) {
        var mirar = new ResizeObserver(function () {
          acomodar();
        });
        mirar.observe(donde.parentElement || donde);
        mirar.observe(donde);
        // Y cuando cambia lo que mide él (en Navidad, el muñeco 3D es más grande).
        mirar.observe(boton);
      }
      window.addEventListener('resize', acomodar);
      setTimeout(acomodar, 0);
    }
    // En Navidad, static/dany3d.js le pone encima el muñeco 3D de Yesid (P-291).
    try {
      document.dispatchEvent(new CustomEvent('glosin:montado', { detail: caja }));
    } catch (e) {}
    return caja;
  }

  // Lo que otras partes del motor le piden. Si no está montado o está
  // escondido, no hace nada.
  window.Glosin = {
    montar: montar,
    estado: function (nombre, texto) {
      if (!caja || caja.hidden) return;
      ponerEstado(nombre, texto ? esc(texto) : null);
    },
    celebrar: function (texto) {
      if (!caja || caja.hidden) return;
      ponerEstado('celebra');
      if (texto) hablar(esc(texto), null, 6000);
      mimos();
    },
    // Terminó la espera (23-11-2026): si sigue pensando, vuelve al reposo. Lo
    // que pasó después (el escrito listo, un error) lo dice quien lo sabe, y no
    // se pisa.
    dejarDePensar: function () {
      if (caja && estadoActual === 'pensando') ponerEstado('reposo');
    },
    // La página nueva lo aparta mientras «Analizar» muestra el suyo.
    pausar: function (si) {
      pausado = !!si;
      aplicarVisible();
    },
    escondido: escondido,
    esconder: function () {
      guardarEscondido(true);
    },
    mostrar: function () {
      guardarEscondido(false);
    },
  };
})();
