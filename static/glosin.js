/* ═══════════════════════════════════════════════════════════════════
   DAN, el robotcito del motor (20-11-2026, PN-68; el nombre, PN-72)

   Se llamó Glosín hasta que Yesid, el mismo 20-11-2026, pidió: «quiero que
   glosin se llame DAN». Cambió todo lo que se ve y se oye; el código sigue
   diciendo Glosin (window.Glosin, este archivo, la preferencia
   «hus_glosin_escondido»), para que quien ya lo escondió no lo vea volver.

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

  // ── El dibujo (original; los colores del logo de SINAC) ──────────────
  // 26-11-2026 (PN-83): más tierno y de cuerpo completo, como el boceto que
  // aprobó Yesid («me gusta DAN, hazlo así»;
  // bitacora/2026-11-26_1002_dan-mas-tierno-y-de-cuerpo-completo.md). Cabeza grande de muñeco, ojos con
  // dos brillos, los audífonos del robot a los lados y bracitos que cambian de
  // postura con el estado. El mismo dibujo va en la caja y en la barra: en la
  // barra ya no se recorta a la cabeza.
  var VISTA = '-4 4 128 168';
  var CORAZON = 'M0 -1.6 c-1.5 -3.2 -6.5 -2.7 -6.2 1 c.25 2.5 3.5 4.2 6.2 6.5 c2.7 -2.3 5.95 -4 6.2 -6.5 c.3 -3.7 -4.7 -4.2 -6.2 -1z';
  function brazos(clase, a, b) {
    var trazo = ' stroke="#34d399" stroke-width="11" stroke-linecap="round" fill="none"/>';
    return '<g class="' + clase + '"><path d="' + a + '"' + trazo + b + '</g>';
  }
  var SVG =
    '<defs>' +
    '<linearGradient id="gl-ojo" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#1e3a8a"/><stop offset="1" stop-color="#4f46e5"/></linearGradient>' +
    '<linearGradient id="gl-cabeza" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#f0f9ff"/><stop offset="1" stop-color="#dbeafe"/></linearGradient>' +
    '<linearGradient id="gl-cuerpo" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#dcfce7"/><stop offset="1" stop-color="#bbf7d0"/></linearGradient>' +
    '</defs>' +
    '<ellipse cx="60" cy="166" rx="30" ry="4.5" fill="#0f172a" opacity=".08"/>' +
    '<g class="gl-todo">' +
    // Los bracitos van detrás del cuerpo y de la cabeza: cada estado muestra
    // una postura (abajo, saludando, arriba, las manos juntas).
    brazos('gl-pose-abajo', 'M45 124 L31 138', '<path d="M75 124 L89 138" stroke="#34d399" stroke-width="11" stroke-linecap="round" fill="none"/>') +
    brazos('gl-pose-saluda', 'M45 124 L31 138', '<g class="gl-mano-saluda"><path d="M75 122 L105 104" stroke="#34d399" stroke-width="11" stroke-linecap="round" fill="none"/></g>') +
    brazos('gl-pose-arriba', 'M45 122 L13 103', '<path d="M75 122 L107 103" stroke="#34d399" stroke-width="11" stroke-linecap="round" fill="none"/>') +
    brazos('gl-pose-juntos', 'M45 124 L53 138', '<path d="M75 124 L67 138" stroke="#34d399" stroke-width="11" stroke-linecap="round" fill="none"/>') +
    '<g class="gl-pies"><ellipse cx="49" cy="157" rx="10" ry="7" fill="#34d399"/><ellipse cx="71" cy="157" rx="10" ry="7" fill="#34d399"/></g>' +
    '<rect x="37" y="113" width="46" height="42" rx="19" fill="url(#gl-cuerpo)" stroke="#4ade80" stroke-width="2"/>' +
    '<g transform="translate(60 132) scale(1.15)"><path class="gl-corazon" d="' + CORAZON + '" fill="#0ea5e9"/></g>' +
    // Los audífonos del robot; la cabeza tapa la mitad de adentro.
    '<rect x="6" y="68" width="13" height="26" rx="6.5" fill="#7dd3fc"/><rect x="9" y="74" width="5" height="14" rx="2.5" fill="#e0f2fe"/>' +
    '<rect x="101" y="68" width="13" height="26" rx="6.5" fill="#7dd3fc"/><rect x="106" y="74" width="5" height="14" rx="2.5" fill="#e0f2fe"/>' +
    '<g class="gl-antena"><path d="M60 40 V27" stroke="#94a3b8" stroke-width="2.4" stroke-linecap="round"/>' +
    '<g transform="translate(60 22) scale(.9)"><path class="gl-latido" d="' + CORAZON + '" fill="#10b981"/></g></g>' +
    '<rect x="15" y="38" width="90" height="80" rx="38" fill="url(#gl-cabeza)" stroke="#38bdf8" stroke-width="2.5"/>' +
    '<path d="M30 56 q8 -12 24 -13" stroke="#fff" stroke-width="4" stroke-linecap="round" fill="none" opacity=".85"/>' +
    '<rect x="25" y="52" width="70" height="56" rx="26" fill="#ffffff"/>' +
    '<ellipse class="gl-mejilla" cx="34.5" cy="92" rx="7" ry="4.2" fill="#f9a8d4" opacity=".85"/>' +
    '<ellipse class="gl-mejilla" cx="85.5" cy="92" rx="7" ry="4.2" fill="#f9a8d4" opacity=".85"/>' +
    '<g class="gl-ojos">' +
    '<g class="gl-abiertos"><ellipse cx="45" cy="77" rx="9.5" ry="11.5" fill="url(#gl-ojo)"/><ellipse cx="75" cy="77" rx="9.5" ry="11.5" fill="url(#gl-ojo)"/>' +
    '<g class="gl-pupilas"><circle cx="48.6" cy="71.6" r="3.9" fill="#fff"/><circle cx="78.6" cy="71.6" r="3.9" fill="#fff"/>' +
    '<circle cx="41.8" cy="82.2" r="1.7" fill="#fff"/><circle cx="71.8" cy="82.2" r="1.7" fill="#fff"/></g></g>' +
    '<g class="gl-cerrados" stroke="#1e3a8a" stroke-width="3.2" stroke-linecap="round" fill="none"><path d="M37 77 q8 7 16 0"/><path d="M67 77 q8 7 16 0"/></g>' +
    '<g class="gl-felices" stroke="#1e3a8a" stroke-width="3.2" stroke-linecap="round" fill="none"><path d="M37 80 q8 -10 16 0"/><path d="M67 80 q8 -10 16 0"/></g>' +
    '</g>' +
    '<g class="gl-cejas" stroke="#1e3a8a" stroke-width="2.4" stroke-linecap="round"><path d="M37 62 l11 -4"/><path d="M83 62 l-11 -4"/></g>' +
    '<path class="gl-boca" d="M54 95 q6 5.5 12 0" stroke="#1e3a8a" stroke-width="2.6" stroke-linecap="round" fill="none"/>' +
    '<g class="gl-boca-abierta"><path d="M53 93 q7 9 14 0 z" fill="#1e3a8a"/><path d="M56.5 97 q3.5 2.6 7 0" fill="#f472b6"/></g>' +
    '<g class="gl-boca-grande"><path d="M51.5 91.5 q8.5 11 17 0 z" fill="#1e3a8a"/><path d="M55.2 96.6 q4.8 3.4 9.6 0" fill="#f472b6"/></g>' +
    '<ellipse class="gl-boca-o" cx="60" cy="96" rx="3" ry="3.6" fill="#1e3a8a"/>' +
    '<path class="gl-boca-ondita" d="M53.5 97 q3.2 -3 6.5 0 q3.3 3 6.5 0" stroke="#1e3a8a" stroke-width="2.4" stroke-linecap="round" fill="none"/>' +
    '<ellipse class="gl-boca-dormida" cx="60" cy="97" rx="2.2" ry="1.7" fill="#1e3a8a" opacity=".8"/>' +
    '<path class="gl-gota" d="M98 50 q4 6.5 0 9.5 q-4 -3 0 -9.5Z" fill="#7dd3fc"/>' +
    '<g class="gl-ondas" stroke="#94a3b8" stroke-width="2" stroke-linecap="round" fill="none"><path d="M113 97 q5 -2 5 -8"/><path d="M117 106 q6 -1 8 -7"/></g>' +
    '<g class="gl-estrellas"><g fill="#fbbf24"><path d="M10 58 l2 5 5 .4 -4 3.2 1.4 5 -4.4 -2.8 -4.4 2.8 1.4 -5 -4 -3.2 5 -.4z"/>' +
    '<path d="M110 50 l1.6 4 4 .3 -3.2 2.6 1.1 4 -3.5 -2.2 -3.5 2.2 1.1 -4 -3.2 -2.6 4 -.3z"/></g>' +
    '<circle cx="22" cy="36" r="2.4" fill="#10b981"/><circle cx="114" cy="74" r="2.2" fill="#10b981"/>' +
    '<circle cx="100" cy="30" r="2" fill="#0ea5e9"/><circle cx="8" cy="86" r="1.8" fill="#0ea5e9"/></g>' +
    // En diciembre: el gorro de Navidad, en lugar de la antena.
    '<g class="gl-gorro"><path d="M24 54 Q34 10 90 14 Q82 30 96 52 Q60 36 24 54Z" fill="#dc2626"/>' +
    '<path d="M18 60 Q60 30 102 60 L101 70 Q60 42 19 70Z" fill="#fff"/><circle cx="92" cy="14" r="7" fill="#fff"/></g>' +
    '</g>' +
    '<g class="gl-puntos" fill="#10b981"><circle cx="100" cy="30" r="3.4"/><circle cx="109" cy="22" r="3.4"/><circle cx="118" cy="14" r="3.4"/></g>' +
    '<g class="gl-zz" fill="#0ea5e9" font-family="system-ui, sans-serif" font-weight="700"><text x="100" y="34" font-size="18">z</text><text x="112" y="20" font-size="13">z</text></g>';

  var CSS =
    '.gl{font-family:inherit}' +
    '.gl[hidden],.gl-globo[hidden]{display:none!important}' +
    '.gl-boton{border:none;background:none;padding:0;cursor:pointer;display:block;border-radius:16px}' +
    '.gl-boton:focus-visible{outline:3px solid #1d4ed8;outline-offset:3px}' +
    '.gl-boton svg{display:block;overflow:visible}' +
    '.gl-caja{position:absolute;left:18px;top:-76px;z-index:6}' +
    // Sin sitio encima (una glosa abierta esconde el saludo y la caja queda
    // pegada al borde): se sienta al lado, a la izquierda (acomodar).
    '.gl-caja.gl-al-lado{left:-92px;top:-2px}' +
    '.gl-caja .gl-boton svg{width:80px;height:80px}' +
    '.gl-barra{position:relative;display:inline-flex;align-items:center}' +
    // 26-11-2026 (PN-83): en la barra, de cuerpo completo y del alto de la barra.
    '.gl-barra .gl-boton svg{width:31px;height:40px}' +
    '.gl-todo{transform-origin:60px 164px}' +
    '.gl-mano-saluda{transform-origin:75px 122px;transform-box:view-box}' +
    '.gl-ojos{transform-origin:60px 77px;transform-box:view-box}' +
    '.gl-mejilla{transition:opacity .25s,transform .25s;transform-box:fill-box;transform-origin:center}' +
    '.gl-boton:hover .gl-mejilla,.gl-boton:focus-visible .gl-mejilla{opacity:1;transform:scale(1.25)}' +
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
    '.gl-pensando .gl-pupilas{transform:translateY(-3px)}' +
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
    '.gl-mimo{position:absolute;pointer-events:none;font-size:16px;line-height:1;color:#10b981;z-index:7}' +
    '.gl-mimo:nth-of-type(2n){color:#0ea5e9}' +
    // El globo
    '.gl-globo{position:absolute;z-index:3100;width:min(340px,calc(100vw - 32px));background:#fff;color:#0f172a;border:1px solid #a7f3d0;' +
    'border-radius:16px;padding:12px 14px;box-shadow:0 10px 28px rgba(5,150,105,.16);font-size:.9rem;text-align:left;line-height:1.45}' +
    '.gl-caja .gl-globo{left:94px;top:-26px}' +
    '.gl-barra .gl-globo{right:-6px;top:calc(100% + 10px)}' +
    '.gl-globo::before{content:"";position:absolute;width:14px;height:14px;background:inherit;border:1px solid #a7f3d0;transform:rotate(45deg)}' +
    '.gl-caja .gl-globo::before{left:-8px;top:40px;border-top:none;border-right:none}' +
    '.gl-barra .gl-globo::before{right:18px;top:-8px;border-bottom:none;border-right:none}' +
    '.gl-quien{margin:0 0 4px;font-size:.76rem;font-weight:700;letter-spacing:.03em;color:#059669}' +
    '.gl-texto{margin:0 0 8px}' +
    '.gl-acciones{display:flex;gap:8px;flex-wrap:wrap}' +
    '.gl-acciones button{font:inherit;font-size:.84rem;border-radius:999px;padding:5px 12px;cursor:pointer;border:1px solid #e2e8f0;background:#fff;color:#0f172a}' +
    '.gl-acciones .gl-ir{background:#047857;border-color:#047857;color:#fff}' +
    'body.dark .gl-globo,body.dark-mode .gl-globo{background:#0f2a24;color:#e2e8f0;border-color:#065f46}' +
    'body.dark .gl-globo::before,body.dark-mode .gl-globo::before{border-color:#065f46}' +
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
    if (typeof window.toast === 'function') return window.toast('DAN', texto, 'info');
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
      '<p class="gl-quien">DAN</p><p class="gl-texto">' + html + '</p><div class="gl-acciones">' +
      (accion ? '<button type="button" class="gl-ir" data-ir="' + esc(accion.ir) + '">' + esc(accion.boton) + '</button>' : '') +
      '<button type="button" data-gl="otra">Otra cosa</button>' +
      '<button type="button" data-gl="esconder">Esconder a DAN</button></div>';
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
      avisar('DAN se fue a descansar. Para traerlo de vuelta: «Mi cuenta» → «DAN, el robotcito».');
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
      lista.push({ html: '<b>¡Hola!</b> Soy DAN. Estoy aquí para acompañarlo mientras trabaja.' });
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
  var ALTO = 78;
  var ANCHO = 96;
  function recortador(el) {
    for (var x = el.parentElement; x && x !== document.body; x = x.parentElement) {
      var cs = getComputedStyle(x);
      if (cs.overflow !== 'visible' || cs.overflowY !== 'visible' || cs.overflowX !== 'visible') return x;
    }
    return document.documentElement;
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
      '<button type="button" class="gl-boton" aria-label="DAN, el robotcito del motor: tóquelo para ver lo de hoy" ' +
      'aria-expanded="false" aria-controls="' + idGlobo + '" title="DAN">' +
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
      }
      window.addEventListener('resize', acomodar);
      setTimeout(acomodar, 0);
    }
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
