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
   Cada pantalla vive en su archivo (v2-inicio.js,
   v2-bandeja.js, v2-pantallas.js) y se registra con V2.pantalla(). Las que
   esta página todavía no tiene propias se muestran dentro de ella, en un
   marco (v2-embebidas.js, 30-10-2026, PN-18).
   ═══════════════════════════════════════════════════════════════════ */
(function () {
  'use strict';

  var V2 = (window.V2 = window.V2 || {});
  var pantallas = {};
  var ordenPantallas = [];

  // ── La página de siempre vive en /clasica (29-10-2026) ──────────────
  // Yesid: «EMPIEZA CON LA FUSION DE V2 A LA PAGINA PRINCIPAL» (PN-17). Desde
  // ese día / es esta página, y la de siempre queda en /clasica.
  // 30-10-2026 (PN-18): «no quiero que si le doy analizar glosa se salga y me
  // lleve a otro lado». Los enlaces y marcadores viejos de la de siempre
  // (/#analizar, /?tab=mis-glosas, /?responder=12, el acceso directo del
  // celular) ya no salen de aquí: abren esa pantalla dentro de esta página.
  // PN-20, el mismo día: «AUN SALEN LAS DOS PAGINAS Y LA IDEA ES QUE SALGA
  // SOLO UNA». /clasica sola ya no se abre: el motor lleva a / con lo que
  // traiga (/clasica?tab=…, /clasica#…), y esto lo abre aquí dentro.
  var CLASICA = '/clasica';
  V2.CLASICA = CLASICA;
  (function () {
    var q = location.search || '';
    var h = location.hash || '';
    var tab = q.match(/[?&]tab=([\w-]+)/);
    var responder = q.match(/[?&]responder=(\d+)/);
    var vieja = h.match(/^#([A-Za-z][\w-]*)$/);
    if (!tab && !responder && !vieja) return;
    var destino = responder ? '#/analizar?responder=' + responder[1] : '#/' + (tab ? tab[1] : vieja[1]);
    history.replaceState(null, '', location.pathname + destino);
  })();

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
  // 26-11-2026 (P-160): el correo de respuesta de glosa con sus datos puestos
  // (`app/data/correo_de_respuesta_de_glosas.json`). Lo usan «Radicar respuestas
  // por entidad» y «Marcar radicada» de la Bandeja: un solo molde para los dos.
  // 09-12-2026 (P-269, G-73): con una sola factura, el texto que la nombra en singular,
  // si la plantilla lo trae. Es el mismo de `envio_de_la_respuesta.el_texto`.
  V2.textoDelCorreo = function (cr, cuantas) {
    if (cuantas === 1 && cr && cr.texto_una_factura) return cr.texto_una_factura;
    return (cr && cr.texto) || '';
  };
  V2.correoConLosDatos = function (plantilla, gi, facturas, glosado, aceptado) {
    return String(plantilla || '')
      .split('{gi}').join(gi || 'GI-__-____-2026')
      .split('{facturas}').join(facturas || '[sin facturas]')
      .split('{glosado}').join('$ ' + V2.num(glosado || 0))
      .split('{aceptado}').join('$ ' + V2.num(aceptado || 0));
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
  // Dónde está el calendario de las mesas: en «Conciliación» de la página de
  // siempre, donde se arman las actas (Yesid, 29-10-2026: «me gustaria que
  // esta parte estuviera alla»). Inicio lo enlaza.
  V2.rutaCalendario = '#/conciliacion';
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

  // ── Los dibujos (los de la maqueta, hechos aquí: nada de internet) ───
  // Trazos de 24×24 con el color de la letra. V2.icono('bandeja') da el
  // dibujo listo para meter en un texto; los [data-icono] de la página se
  // llenan solos al arrancar.
  var TRAZOS = {
    // 17-12-2026 (Fase 5 del agente de IA): «Agente de IA», un robot con su antena.
    agente: '<path d="M12 8V4H8"/><rect x="4" y="8" width="16" height="12" rx="2"/><path d="M2 14h2"/><path d="M20 14h2"/><path d="M15 13v2"/><path d="M9 13v2"/>',
    inicio: '<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>',
    bandeja: '<path d="M22 12h-6l-2 3h-4l-2-3H2"/><path d="M5.45 5.11 2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11z"/>',
    analizar: '<path d="M12 20h9"/><path d="M16.5 3.5a2.12 2.12 0 0 1 3 3L7 19l-4 1 1-4Z"/>',
    conciliaciones: '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>',
    objeciones: '<rect x="8" y="2" width="8" height="4" rx="1"/><path d="M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2"/><path d="M12 11v4"/><path d="M12 18h.01"/>',
    validador: '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6"/><path d="m9 15 2 2 4-4"/>',
    mas_opciones: '<circle cx="12" cy="5" r="1"/><circle cx="12" cy="12" r="1"/><circle cx="12" cy="19" r="1"/>',
    copiar: '<rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/>',
    pdf: '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6"/><path d="M9 13h6M9 17h4"/>',
    regenerar: '<path d="M21 12a9 9 0 1 1-3-6.7L21 8"/><path d="M21 3v5h-5"/>',
    enviar: '<path d="m22 2-7 20-4-9-9-4z"/><path d="M22 2 11 13"/>',
    usuario: '<path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/>',
    papelera: '<path d="M3 6h18"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6"/><path d="M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/>',
    cerrar: '<path d="M18 6 6 18M6 6l12 12"/>',
    ojo: '<path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
    nota: '<path d="M12 20h9"/><path d="M16.5 3.5a2.12 2.12 0 0 1 3 3L7 19l-4 1 1-4Z"/>',
    preauditoria: '<path d="m9 11 3 3L22 4"/><path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"/>',
    contratos: '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6"/><path d="M16 13H8"/><path d="M16 17H8"/>',
    informes: '<path d="M3 3v18h18"/><path d="M18 17V9"/><path d="M13 17V5"/><path d="M8 17v-3"/>',
    normas: '<path d="M12 3v18"/><path d="M5 7h14"/><path d="M5 7 2 14a3 3 0 0 0 6 0z"/><path d="m19 7-3 7a3 3 0 0 0 6 0z"/><path d="M8 21h8"/>',
    configuracion: '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06A1.65 1.65 0 0 0 4.68 15a1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06A1.65 1.65 0 0 0 9 4.68a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06A1.65 1.65 0 0 0 19.4 9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/>',
    buscar: '<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/>',
    luna: '<path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/>',
    sol: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41"/>',
    menu: '<path d="M3 6h18M3 12h18M3 18h18"/>',
    plegar: '<rect x="3" y="3" width="18" height="18" rx="2"/><path d="M9 3v18"/><path d="m16 15-3-3 3-3"/>',
    escudo: '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><path d="m9 12 2 2 4-4"/>',
    alerta: '<circle cx="12" cy="12" r="10"/><path d="M12 8v4"/><path d="M12 16h.01"/>',
    ok: '<path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><path d="M22 4 12 14.01l-3-3"/>',
    no: '<circle cx="12" cy="12" r="10"/><path d="m15 9-6 6M9 9l6 6"/>',
    calendario: '<rect x="3" y="4" width="18" height="18" rx="2"/><path d="M16 2v4M8 2v4M3 10h18"/>',
    video: '<path d="m23 7-7 5 7 5V7z"/><rect x="1" y="5" width="15" height="14" rx="2"/>',
    lugar: '<path d="M20 10c0 6-8 12-8 12s-8-6-8-12a8 8 0 0 1 16 0z"/><circle cx="12" cy="10" r="3"/>',
    flecha: '<path d="M5 12h14"/><path d="m12 5 7 7-7 7"/>',
    externo: '<path d="M15 3h6v6"/><path d="M10 14 21 3"/><path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/>',
    descargar: '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><path d="m7 10 5 5 5-5"/><path d="M12 15V3"/>',
    // 06-11-2026: la entrada única y el buzón (static/v2/v2-entrada.js).
    subir: '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><path d="m17 8-5-5-5 5"/><path d="M12 3v12"/>',
    // El buzón es un buzón de cartas: la bandeja de entrada ya es «Bandeja de glosas».
    buzon: '<path d="M22 17a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V9.5C2 7 4 5 6.5 5H18c2.2 0 4 1.8 4 4v8Z"/><path d="M15 9h3v2"/><path d="M6.5 5C9 5 11 7 11 9.5V17a2 2 0 0 1-2 2"/><path d="M6 10h1"/>',
    // 06-11-2026. Yesid, con la foto del menú: «que no salgan repetidos veo que se
    // ven algunos repetidos». Un dibujo propio para cada botón del menú (la prueba
    // tests/test_frontend/test_el_menu_v2_no_repite_iconos_y_lleva_nieve.py lo cuida).
    excel: '<rect x="3" y="3" width="18" height="18" rx="2"/><path d="M3 9h18"/><path d="M3 15h18"/><path d="M9 9v12"/><path d="M15 9v12"/>',
    lista: '<path d="m3 17 2 2 4-4"/><path d="m3 7 2 2 4-4"/><path d="M13 6h8"/><path d="M13 12h8"/><path d="M13 18h8"/>',
    archivo: '<rect x="2" y="3" width="20" height="5" rx="1"/><path d="M4 8v11a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8"/><path d="M10 12h4"/>',
    tendencia: '<path d="M22 7 13.5 15.5 8.5 10.5 2 17"/><path d="M16 7h6v6"/>',
    malla: '<rect x="16" y="16" width="6" height="6" rx="1"/><rect x="2" y="16" width="6" height="6" rx="1"/><rect x="9" y="2" width="6" height="6" rx="1"/><path d="M5 16v-3a1 1 0 0 1 1-1h12a1 1 0 0 1 1 1v3"/><path d="M12 12V8"/>',
    edificio: '<path d="M6 22V4a2 2 0 0 1 2-2h8a2 2 0 0 1 2 2v18Z"/><path d="M6 12H4a2 2 0 0 0-2 2v6a2 2 0 0 0 2 2h2"/><path d="M18 9h2a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2h-2"/><path d="M10 6h4"/><path d="M10 10h4"/><path d="M10 14h4"/><path d="M10 18h4"/>',
    globo: '<circle cx="12" cy="12" r="10"/><path d="M12 2a14.5 14.5 0 0 0 0 20 14.5 14.5 0 0 0 0-20"/><path d="M2 12h20"/>',
    // 20-11-2026 (PN-66): la lista de tareas de «Radicar respuestas a glosas».
    tareas: '<path d="M11 6h10"/><path d="M11 12h10"/><path d="M11 18h10"/><path d="m3 6 1.5 1.5L7 4.5"/><path d="m3 12 1.5 1.5L7 10.5"/><path d="m3 18 1.5 1.5L7 16.5"/>',
    tacometro: '<path d="m12 14 4-4"/><path d="M3.34 19a10 10 0 1 1 17.32 0"/>',
    torta: '<path d="M21.21 15.89A10 10 0 1 1 8 2.83"/><path d="M22 12A10 10 0 0 0 12 2v10z"/>',
    pulso: '<path d="M22 12h-4l-3 9L9 3l-3 9H2"/>',
    insignia: '<path d="M3.85 8.62a4 4 0 0 1 4.78-4.77 4 4 0 0 1 6.74 0 4 4 0 0 1 4.78 4.78 4 4 0 0 1 0 6.74 4 4 0 0 1-4.77 4.78 4 4 0 0 1-6.75 0 4 4 0 0 1-4.78-4.77 4 4 0 0 1 0-6.76Z"/><path d="m9 12 2 2 4-4"/>',
    capas: '<path d="m12.83 2.18a2 2 0 0 0-1.66 0L2.6 6.08a1 1 0 0 0 0 1.83l8.58 3.91a2 2 0 0 0 1.66 0l8.58-3.9a1 1 0 0 0 0-1.83Z"/><path d="m22 17.65-9.17 4.16a2 2 0 0 1-1.66 0L2 17.65"/><path d="m22 12.65-9.17 4.16a2 2 0 0 1-1.66 0L2 12.65"/>',
    idea: '<path d="M15 14c.2-1 .7-1.7 1.5-2.5 1-.9 1.5-2.2 1.5-3.5A6 6 0 0 0 6 8c0 1 .2 2.2 1.5 3.5.7.7 1.3 1.5 1.5 2.5"/><path d="M9 18h6"/><path d="M10 22h4"/>',
    llave: '<path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z"/>',
    corazon: '<path d="M19 14c1.49-1.46 3-3.21 3-5.5A5.5 5.5 0 0 0 16.5 3c-1.76 0-3 .5-4.5 2-1.5-1.5-2.74-2-4.5-2A5.5 5.5 0 0 0 2 8.5c0 2.3 1.5 4.05 3 5.5l7 7Z"/>',
    clip: '<path d="m21.44 11.05-9.19 9.19a6 6 0 0 1-8.49-8.49l8.57-8.57A4 4 0 1 1 18 8.84l-8.59 8.57a2 2 0 0 1-2.83-2.83l8.49-8.48"/>',
    filtro: '<path d="M22 3H2l8 9.46V19l4 2v-8.54L22 3z"/>',
    mas: '<path d="M12 5v14M5 12h14"/>',
    libro: '<path d="M4 19.5v-15A2.5 2.5 0 0 1 6.5 2H20v20H6.5a2.5 2.5 0 0 1 0-5H20"/><path d="M8 7h8"/><path d="M8 11h6"/>',
    reloj: '<circle cx="12" cy="12" r="10"/><path d="M12 6v6l4 2"/>',
    izquierda: '<path d="m15 18-6-6 6-6"/>',
    derecha: '<path d="m9 18 6-6-6-6"/>',
    pausa: '<circle cx="12" cy="12" r="10"/><path d="M8 12h8"/>',
    // 09-11-2026 (PN-26): los dos grupos plegados del menú por etapas.
    ajustes: '<path d="M4 21v-7M4 10V3M12 21v-9M12 8V3M20 21v-5M20 12V3"/><path d="M2 14h4M10 8h4M18 16h4"/>',
    matraz: '<path d="M10 2v7.31L4.2 19.5A1.7 1.7 0 0 0 5.7 22h12.6a1.7 1.7 0 0 0 1.5-2.5L14 9.31V2"/><path d="M8.5 2h7"/><path d="M7 16h10"/>',
  };
  function svgDe(nombre) {
    return (
      '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">' +
      (TRAZOS[nombre] || '') + '</svg>'
    );
  }
  V2.icono = function (nombre, clase) {
    return '<span class="v2-ico' + (clase ? ' ' + clase : '') + '" aria-hidden="true">' + svgDe(nombre) + '</span>';
  };
  V2.pintarIconos = function (raiz) {
    (raiz || document).querySelectorAll('[data-icono]').forEach(function (el) {
      if (!el.firstChild) el.innerHTML = svgDe(el.getAttribute('data-icono'));
    });
  };
  function ponerIcono(el, nombre) {
    el.setAttribute('data-icono', nombre);
    el.innerHTML = svgDe(nombre);
  }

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
      // 25-11-2026, HUS0000574344: el motor sí decía qué pasó con la carpeta del GI
      // y la pantalla lo tapaba con el letrero de siempre. Si el motor lo dijo, se
      // muestra, con la hora para buscarlo en el registro.
      if (det) return det.slice(0, 400) + ' (' + hora + ')';
      if (estado === 502 || estado === 503 || estado === 504 || estado === 524) {
        return 'El motor no contestó a tiempo (' + hora + '): puede que se esté reiniciando. Espere un minuto y vuelva a intentar.';
      }
      return 'El motor tuvo un problema al responder (' + hora + '). Intente de nuevo; si se repite, avise con esa hora.';
    }
    return det || 'El motor no aceptó la consulta (' + estado + ').';
  }

  // ── Consultas al motor ──────────────────────────────────────────────
  // api(ruta, {method, body, blob, tiempo}). body: un objeto (va como JSON) o un
  // FormData. Con blob:true devuelve {blob, nombre, cabecera()} (un PDF, un Excel).
  //
  // 03-12-2026: una consulta de LECTURA (GET, sin descarga) que el motor no
  // contesta en 30 segundos se corta y dice por qué. Antes no tenía tope: si el
  // motor no contestaba, la pantalla se quedaba en «Cargando…» para siempre,
  // sin decir nada. Lo que manda o baja algo (POST, un PDF, un Excel) sigue sin
  // tope: un análisis con la IA, un lote o un Excel de miles de renglones
  // pueden tardar más, y cortarlos dejaría el trabajo a medias. `tiempo`
  // (milisegundos) pone otro tope a una consulta; 0, ninguno.
  V2.TIEMPO_DE_ESPERA = 30000;
  function api(url, opts) {
    opts = opts || {};
    var cabeceras = {};
    if (sesion.token) cabeceras.Authorization = 'Bearer ' + sesion.token;
    // 18-12-2026 (Fase 7 del agente): las cabeceras propias de un pedido, como la clave
    // de idempotencia con que se pide un trabajo al agente.
    if (opts.cabeceras) {
      Object.keys(opts.cabeceras).forEach(function (k) {
        cabeceras[k] = opts.cabeceras[k];
      });
    }
    var init = { method: opts.method || 'GET', headers: cabeceras };
    if (opts.body !== undefined) {
      if (typeof FormData !== 'undefined' && opts.body instanceof FormData) init.body = opts.body;
      else {
        cabeceras['Content-Type'] = 'application/json';
        init.body = JSON.stringify(opts.body);
      }
    }
    var lectura = String(init.method).toUpperCase() === 'GET' && !opts.blob;
    var tope = opts.tiempo !== undefined ? opts.tiempo : lectura ? V2.TIEMPO_DE_ESPERA : 0;
    var reloj = null;
    var vencio = false;
    if (tope > 0 && typeof AbortController !== 'undefined') {
      var control = new AbortController();
      init.signal = control.signal;
      reloj = setTimeout(function () {
        vencio = true;
        control.abort();
      }, tope);
    }
    function soltar() {
      if (reloj) clearTimeout(reloj);
    }
    return fetch(url, init).then(
      function (r) {
        soltar();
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
            // `cabecera(nombre)`: lo que el motor diga de la descarga en una
            // cabecera (cuántos RIPS se leyeron, por ejemplo). '' si no vino.
            return {
              blob: b,
              nombre: nombreDelArchivo(r),
              cabecera: function (nombre) {
                return r.headers.get(nombre) || '';
              },
            };
          });
        }
        if (r.status === 204) return null;
        var tipo = r.headers.get('content-type') || '';
        return tipo.indexOf('json') > -1 ? r.json() : r.text();
      },
      function () {
        soltar();
        if (vencio) {
          var err = new ErrorV2(
            'El motor no contestó en ' + Math.max(1, Math.round(tope / 1000)) + ' segundos. Puede estar ocupado ' +
              'o reiniciándose: vuelva a intentar en un momento.',
            0
          );
          err.sinRespuesta = true;
          throw err;
        }
        throw new ErrorV2('No hay conexión con el motor. Revise la red y vuelva a intentar.', 0);
      }
    );
  }
  V2.api = api;

  // 03-12-2026: si una pantalla no atiende el error de una consulta que no
  // llegó (sin conexión, o sin respuesta en el tiempo de arriba), sale aquí un
  // aviso con «Reintentar», que vuelve a pintar la pantalla. Así ninguna se
  // queda en «Cargando…» sin decir nada. Uno solo a la vez: si el motor está
  // caído, las consultas que se repiten solas no llenan la pantalla de avisos.
  var avisoSinMotor = null;
  window.addEventListener('unhandledrejection', function (ev) {
    var e = ev && ev.reason;
    if (!(e instanceof ErrorV2) || e.estado !== 0) return;
    if (ev.preventDefault) ev.preventDefault();
    if (avisoSinMotor && avisoSinMotor.isConnected) return;
    avisoSinMotor = V2.aviso(e.message, 'error', 30000, {
      texto: 'Reintentar',
      hacer: function () {
        if (V2.recargarPantalla) V2.recargarPantalla();
      },
    });
  });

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
  // `accion` (03-12-2026): {texto, hacer} pone un botón en el aviso («Reintentar»).
  // Devuelve el aviso, o nada si la página no tiene dónde ponerlo.
  V2.aviso = function (texto, tipo, ms, accion) {
    var caja = document.getElementById('v2-avisos');
    if (!caja) return;
    var a = document.createElement('div');
    a.className = 'v2-aviso v2-aviso-' + (tipo || 'info');
    a.setAttribute('role', tipo === 'error' ? 'alert' : 'status');
    a.textContent = texto;
    if (accion && accion.texto && accion.hacer) {
      var hacer = document.createElement('button');
      hacer.type = 'button';
      hacer.className = 'v2-aviso-accion';
      hacer.textContent = accion.texto;
      hacer.onclick = function () {
        a.remove();
        accion.hacer();
      };
      a.appendChild(hacer);
    }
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
    return a;
  };

  // ── Piezas de pantalla ──────────────────────────────────────────────
  // El encabezado de cada pantalla. `miga`: el texto chico de arriba (la
  // maqueta pone «E.S.E. HUS · SINAC SC · …»).
  V2.cabeza = function (titulo, sub, accionesHtml, miga) {
    return (
      '<div class="page-head v2-cabeza"><div>' +
      (miga
        ? '<div class="v2-miga"><span class="v2-miga-chip">E.S.E. HUS · SINAC SC</span><span class="v2-miga-punto">•</span><span>' +
          V2.esc(miga) + '</span></div>'
        : '') +
      '<h1 class="page-title">' + V2.esc(titulo) + '</h1>' +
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
  // Una tarjeta de cifra: la etiqueta, el valor y de dónde sale (mandamiento
  // 10). Con la forma de la maqueta: el dibujo arriba a la derecha, la cifra
  // con su unidad, la plata en letra de máquina y un pie de color con el
  // enlace. t = {etiqueta, valor, unidad, plata, nota, icono, latido, tono,
  // fuente, pie, enlace, textoEnlace}.
  V2.tarjeta = function (t) {
    var conPie = t.pie || t.enlace;
    return (
      '<div class="stat-card v2-tarjeta' + (t.tono ? ' v2-tono-' + t.tono : '') + (conPie ? '' : ' v2-tarjeta-sin-pie') + '"' +
      (t.fuente ? ' title="' + V2.esc('De dónde sale: ' + t.fuente) + '"' : '') +
      (t.enlace ? ' data-ir="' + V2.esc(t.enlace) + '"' : '') + '>' +
      '<div class="stat-card-cabeza"><div class="stat-card-label">' +
      (t.latido ? '<span class="v2-latido" aria-hidden="true"></span>' : '') + V2.esc(t.etiqueta) + '</div>' +
      (t.icono ? '<span data-icono="' + V2.esc(t.icono) + '" aria-hidden="true"></span>' : '') + '</div>' +
      '<div class="stat-card-value">' + t.valor +
      (t.unidad ? '<span class="stat-card-unidad">' + V2.esc(t.unidad) + '</span>' : '') + '</div>' +
      (t.plata !== undefined && t.plata !== null
        ? '<div class="v2-tarjeta-plata">' + V2.cop(t.plata) + ' <small>COP</small></div>'
        : '') +
      (t.nota ? '<div class="v2-tarjeta-nota">' + t.nota + '</div>' : '') +
      (conPie
        ? '<div class="v2-tarjeta-pie"><span>' + (t.pie || '') + '</span>' +
          (t.enlace
            ? '<a class="v2-tarjeta-enlace" href="' + V2.esc(t.enlace) + '">' + V2.esc(t.textoEnlace || 'Ver') + ' ' +
              V2.icono('flecha') + '</a>'
            : '') +
          '</div>'
        : '') +
      '</div>'
    );
  };
  // Las tarjetas con enlace se abren con un clic en cualquier parte.
  document.addEventListener('click', function (e) {
    var t = e.target.closest && e.target.closest('.stat-card[data-ir]');
    if (!t || e.target.closest('a')) return;
    var destino = t.getAttribute('data-ir');
    if (destino.charAt(0) === '#') V2.ir(destino);
    else location.href = destino;
  });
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

  // Las pantallas que se mudaron (Yesid, 29-10-2026: «colocamos todo donde
  // debe ir sin tener paginas por aparte»). Un enlace viejo a #/calendario o
  // a #/preauditoria lleva a donde está ahora.
  var MUDADAS = { calendario: '#/conciliacion', preauditoria: '/preauditoria' };

  function mostrarLaDeLaDireccion() {
    if (!sesion.token) return;
    var vieja = (location.hash || '').match(/^#\/([\w-]+)/);
    if (vieja && MUDADAS[vieja[1]]) {
      location.replace(MUDADAS[vieja[1]]);
      return;
    }
    var d = leerDireccion();
    var def = pantallas[d.id];
    var cont = document.getElementById('v2-pantalla');
    if (!def || !cont) return;
    // Glosín (PN-68): en «Analizar» se sienta sobre la caja de la glosa, en la
    // página de siempre; la carita de la barra se aparta mientras tanto.
    if (window.Glosin) Glosin.pausar(d.id === 'analizar');
    // 20-11-2026 (PN-63), Yesid: «No basta con ocultar botones visualmente».
    // Lo que el menú no le da al gestor tampoco se le abre escribiendo la
    // dirección (#/entrada, #/informes…): sale el motivo, no la pantalla. Es la
    // regla del menú (`veLaHerramienta`), y el motor también se lo niega
    // (app/api/deps.py). Los demás roles siguen como estaban.
    var delMenu = V2.pantallaDelMenu(d.id);
    if (sesion.rol === 'AUDITOR' && delMenu && !veLaHerramienta(delMenu)) {
      noEsDelGestor(cont, delMenu);
      return;
    }
    marcarEnElMenu(d.id);
    V2.contarUso(d.id);
    document.title = def.titulo + ' — Motor de Glosas';
    cont.innerHTML = '';
    document.getElementById('sidebar-nav').classList.remove('abierto');
    // Las pantallas de siempre van en su marco, al lado (v2-embebidas.js).
    cont.classList.toggle('oculto', !!def.enMarco);
    if (!def.enMarco && V2.marcos) V2.marcos.esconder();
    try {
      def.mostrar(cont, d.params);
      V2.pintarIconos(cont);
    } catch (e) {
      console.error(e);
      V2.error(cont, e, mostrarLaDeLaDireccion);
    }
    if (def.enMarco) return;
    try {
      cont.focus({ preventScroll: true });
    } catch (e) {}
  }
  // Lo que ve el gestor si escribe la dirección de una pantalla que no es suya.
  function noEsDelGestor(cont, h) {
    marcarEnElMenu(h.id);
    document.title = h.t + ' — Motor de Glosas';
    document.getElementById('sidebar-nav').classList.remove('abierto');
    cont.classList.remove('oculto');
    if (V2.marcos) V2.marcos.esconder();
    cont.innerHTML =
      V2.cabeza(h.t, '', '<a class="btn-secondary" href="#/inicio">' + V2.icono('inicio') + 'Ir al inicio</a>') +
      '<div role="alert">' +
      V2.vacio(
        h.quien === 'admin' ? 'Esta función es de administración' : 'Esta función es de coordinación y administración',
        'El gestor no la tiene. Si necesita algo de aquí, pídaselo a coordinación.'
      ) +
      '</div>';
    V2.pintarIconos(cont);
  }
  V2.recargarPantalla = mostrarLaDeLaDireccion;
  V2.direccion = leerDireccion;

  // ── El ingreso ──────────────────────────────────────────────────────
  function mostrarIngreso(mensaje) {
    quitarEsqueleto();
    document.getElementById('app').classList.add('oculto');
    document.getElementById('login-screen').classList.remove('oculto');
    var err = document.getElementById('login-error');
    if (mensaje) {
      err.textContent = mensaje;
      err.classList.remove('oculto');
    }
    var correo = document.getElementById('login-email');
    if (correo) correo.focus();
    // 01-12-2026 (PN-95): las fotos de la temporada, si las hay.
    if (window.FotosDelIngreso) FotosDelIngreso.mostrar();
  }

  // ── «¿Olvidó su clave?» (01-12-2026, PN-96) ──────────────────────────
  // Las claves las pone administración con «Clave», en Usuarios (PN-33): aquí
  // se pide una. El motor contesta lo mismo exista o no el correo, y
  // administración ve el pedido con la cifra roja de «Configuración».
  function verPedirClave(ver) {
    var panel = document.getElementById('login-olvide-form');
    if (!panel) return;
    var form = document.getElementById('login-form');
    var info = document.querySelector('#login-screen .v2-lb-info');
    [form, info].forEach(function (el) {
      if (el) el.classList.toggle('oculto', ver);
    });
    panel.classList.toggle('oculto', !ver);
    var msj = document.getElementById('login-olvide-msj');
    msj.className = 'oculto';
    msj.textContent = '';
    if (ver) {
      var correo = document.getElementById('login-olvide-correo');
      correo.value = document.getElementById('login-email').value.trim();
      correo.focus();
    } else {
      document.getElementById('login-email').focus();
    }
  }
  V2.verPedirClave = verPedirClave;

  function pedirClaveNueva(e) {
    e.preventDefault();
    var correo = document.getElementById('login-olvide-correo').value.trim();
    var msj = document.getElementById('login-olvide-msj');
    var boton = document.getElementById('login-olvide-btn');
    function decir(texto, esError) {
      msj.textContent = texto;
      msj.className = esError ? 'v2-error' : 'v2-lb-olvide-ok';
    }
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(correo)) {
      decir('Escriba su correo completo, como usuario@hus.gov.co.', true);
      return;
    }
    boton.disabled = true;
    boton.textContent = 'Enviando el pedido…';
    fetch('/auth/olvide-mi-clave', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ correo: correo }),
    })
      .then(function (r) {
        if (r.status === 429) {
          throw new ErrorV2('Ya hizo varios pedidos seguidos. Espere un minuto: el primero ya llegó.');
        }
        if (!r.ok) throw new ErrorV2('El motor no recibió el pedido. Intente otra vez en un momento.');
        return r.json();
      })
      .then(function (d) {
        decir(d.mensaje || 'Listo. Administración ya tiene el aviso.', false);
      })
      .catch(function (ex) {
        decir(ex instanceof ErrorV2 ? ex.message : 'No hay conexión con el motor. Intente otra vez en un momento.', true);
      })
      .then(function () {
        boton.disabled = false;
        boton.textContent = 'Pedir clave nueva';
      });
  }

  // Cerrar sesión porque la persona lo pidió (el botón «Salir» y la paleta).
  // 07-12-2026 (Fase 3.3 de la auditoría de Yesid): el motor anula la sesión. Antes solo se borraba el token del navegador, y seguía sirviendo hasta vencer.
  // Solo cuando la persona lo pide. Cuando la sesión ya se cayó (un 401), la página llama a salir(), que solo limpia este navegador: no hay nada que anular, y una prueba del navegador vuelve a usar el mismo token.
  // Va con fetch y no con api(): un 401 de aquí no puede volver a llamar a salir().
  function cerrarSesion() {
    if (sesion.token) {
      try {
        fetch('/auth/logout', {
          method: 'POST',
          headers: { Authorization: 'Bearer ' + sesion.token },
          keepalive: true,
        }).catch(function () {});
      } catch (e) {
        /* sin red, la sesión vence sola */
      }
    }
    salir();
  }
  V2.cerrarSesion = cerrarSesion;

  function salir(mensaje) {
    sesion.token = '';
    sesion.nombre = '';
    sesion.rol = '';
    guardar('hus_token', null);
    guardar('hus_user', null);
    guardar('hus_rol', null);
    // Las pantallas de siempre se cargaron con la sesión que se cierra.
    if (V2.marcos) V2.marcos.cerrarTodos();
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
        .then(function (d) {
          // 07-12-2026 (Fase 3.3): la clave nueva cierra las sesiones de la vieja; esta
          // pantalla sigue con el token nuevo que manda el motor.
          if (d && d.access_token) {
            sesion.token = d.access_token;
            guardar('hus_token', sesion.token);
          }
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

  function iniciales(nombre) {
    var partes = String(nombre || '')
      .replace(/@.*/, '')
      .split(/[\s._-]+/)
      .filter(function (p) {
        return /^[a-záéíóúñ]/i.test(p) && !/^(de|del|la|las|los|y)$/i.test(p);
      });
    return ((partes[0] || '?').charAt(0) + (partes.length > 1 ? partes[partes.length - 1].charAt(0) : '')).toUpperCase();
  }

  // Al abrir, cada paso va por su lado (30-10-2026). Ese día, después de
  // fusionar la página única, Yesid entró y la página se quedó en «Cargando…»,
  // con medio menú, hasta que le dio F5: el navegador juntó el HTML de una
  // versión con el JavaScript de la otra, el JavaScript buscó un botón que
  // ese HTML no tenía y todo lo que seguía no corrió. La huella en la
  // dirección de cada archivo (app/core/estaticos.py) evita la mezcla; esto
  // evita que un paso que falle se lleve a los demás.
  function paso(nombre, fn) {
    try {
      fn();
    } catch (e) {
      console.error('Al abrir la página (' + nombre + '):', e);
    }
  }
  function ponerTexto(id, texto) {
    var el = document.getElementById(id);
    if (el) el.textContent = texto;
  }
  // 03-12-2026: el esqueleto que la página muestra mientras llega el JavaScript
  // (v2.html, #v2-esqueleto) se va cuando sale el ingreso o la aplicación.
  function quitarEsqueleto() {
    var e = document.getElementById('v2-esqueleto');
    if (e) e.remove();
  }
  V2.quitarEsqueleto = quitarEsqueleto;

  function abrirLaAplicacion() {
    quitarEsqueleto();
    paso('ingreso', function () {
      document.getElementById('login-screen').classList.add('oculto');
      document.getElementById('app').classList.remove('oculto');
      // Las fotos de la entrada dejan de pasar (PN-95).
      if (window.FotosDelIngreso) FotosDelIngreso.parar();
    });
    ponerTexto('v2-usuario', sesion.nombre);
    ponerTexto('v2-iniciales', iniciales(sesion.nombre));
    ponerTexto('v2-rol', NOMBRE_ROL[sesion.rol] || sesion.rol || '');
    // El menú por etapas (PN-26), con lo que ve el rol de la sesión.
    paso('menú', pintarMenu);
    if (!location.hash) history.replaceState(null, '', '#/inicio');
    paso('entidades', llenarEntidades);
    // 20-11-2026 (PN-68): Glosín, el robotcito, en la barra de arriba
    // (static/glosin.js). Antes de pintar la pantalla, para que se aparte si
    // la primera es «Analizar», donde se sienta sobre la caja de la glosa.
    paso('DAN', function () {
      if (!window.Glosin) return;
      Glosin.montar(document.getElementById('v2-glosin'), {
        modo: 'barra',
        ir: V2.ir,
        avisar: function (texto) {
          V2.aviso(texto);
        },
      });
    });
    paso('pantalla', mostrarLaDeLaDireccion);
    paso('insignias', function () {
      if (leerDireccion().id !== 'inicio') V2.actualizarInsignias();
    });
  }

  // ── El menú, por etapas del trabajo (09-11-2026, PN-26) ──────────────
  // Yesid, con el menú en la mano: «siento que es muchas rutas muchas cosas y
  // avaces llegan a confundir». Vio la maqueta del menú por etapas y dijo:
  // «dale, arranca con la fase 1, me gusta y sigue con todas las demas
  // implementaciones». Desde ese día el menú sigue el camino del trabajo
  // (`ETAPAS`): recibir, responder, enviar, cerrar, facturas nuevas,
  // consultar e informes. Abajo, plegados, «Administración» y «En prueba».
  // Ya no hay «Más herramientas» (PN-17): cada pantalla está en su etapa.
  //
  // No se borra ninguna pantalla (PN-04) y cada quien ve las mismas que antes.
  // La regla es la de siempre (`veLaHerramienta`):
  //   · `quien: 'admin'`: solo administración;
  //   · `quien: 'coord'`: coordinación y administración;
  //   · `todos`: todos los roles. Son las del menú de arriba de antes
  //     (PN-19 y PN-20), que también veía el gestor;
  //   · `gestor`: también el gestor (AUDITOR). Son las de
  //     AUDITOR_TABS_PERMITIDAS de static/index.html, y una prueba vigila que
  //     coincidan;
  //   · sin marca: todos menos el gestor;
  //   · `enExpediente`: coordinación las abre desde «Expediente» (PN-16);
  //   · `sinConsulta`: una pantalla de trabajo, que el rol de consulta no puede
  //     usar. 11-11-2026 (RF-14): a consulta le salía «Radicar facturas nuevas»
  //     en el menú y adentro, «No se pudo cargar».
  // `propia`: es pantalla de esta página y no va al marco de la de siempre.
  // `href`: se abre en su página (solo la pre-auditoría, PN-13).
  // `prueba`: lleva la etiqueta «En prueba» (está hecha, pero no se ha probado
  // en el PC con casos reales); `experimental`, la de «Experimental». Cuando
  // se pruebe, basta con borrar la marca.
  var MENU = [
    { id: 'inicio', g: 'inicio', t: 'Inicio', ico: 'inicio', todos: true, propia: true },
    { id: 'mi-dia', g: 'inicio', t: 'Mi día', ico: 'calendario', gestor: true, enExpediente: true },
    { id: 'mi-desempeno', g: 'inicio', t: 'Mi desempeño', ico: 'tendencia', gestor: true, enExpediente: true },
    // 06-11-2026: la entrada única y el buzón (static/v2/v2-entrada.js).
    // 20-11-2026 (PN-63), Yesid: «Opciones que deben ocultarse al Gestor: Subir
    // Excel. Informes.» Sin `gestor`: el gestor ya no tiene ni el Libro de
    // Cartera ni la Importación masiva (las rutas tampoco se lo dejan).
    { id: 'entrada', g: 'recibir', t: 'Subir Excel', ico: 'excel', propia: true, prueba: true },
    { id: 'importar-recepcion', g: 'recibir', t: 'Importar recepción', ico: 'descargar', quien: 'coord', propia: true },
    { id: 'importacion-masiva', g: 'recibir', t: 'Importación masiva', ico: 'capas', prueba: true },
    { id: 'buzon', g: 'recibir', t: 'Buzón', ico: 'buzon', quien: 'coord', propia: true, prueba: true },
    { id: 'bandeja', g: 'responder', t: 'Bandeja de glosas', ico: 'bandeja', todos: true, propia: true },
    { id: 'mis-glosas', g: 'responder', t: 'Mis glosas', ico: 'lista', gestor: true },
    { id: 'vencimientos', g: 'responder', t: 'Vencimientos', ico: 'alerta', gestor: true },
    { id: 'historial', g: 'responder', t: 'Historial', ico: 'archivo', gestor: true },
    // 12-11-2026: no es para consulta. La pantalla le abría completa, con un
    // aviso rojo de permiso al entrar, y el motor le negaba el análisis.
    { id: 'analizar', g: 'responder', t: 'Analizar glosa', ico: 'analizar', todos: true, sinConsulta: true },
    // 17-12-2026 (Fase 5 del agente de IA, G-80): lanzar el agente, ver lo que hizo y
    // aprobar (static/v2/v2-agente.js). El gestor la usa con lo suyo; consulta no.
    { id: 'agente', g: 'responder', t: 'Agente de IA', ico: 'agente', gestor: true, sinConsulta: true, propia: true, prueba: true },
    { id: 'objeciones-dgh', g: 'enviar', t: 'Objeciones DGH', ico: 'objeciones', todos: true },
    // Antes «Radicación ante entidades» y «Radicar en portales». Las dos llevan
    // a la entidad las RESPUESTAS a glosas, no facturas nuevas: el nombre lo dice.
    // 20-11-2026 (PN-66), Yesid: «Quiero una interfaz orientada a tareas». La
    // primera de la familia «Radicar respuestas a glosas»: qué hacer, en orden,
    // y el estado del robot en palabras (static/v2/v2-radicar-tareas.js). Las
    // otras tres pestañas siguen como estaban. Consulta no radica.
    { id: 'radicar-tareas', g: 'enviar', t: 'Radicar respuestas a glosas', ico: 'tareas', gestor: true, sinConsulta: true, propia: true },
    { id: 'radicar-entidades', g: 'enviar', t: 'Radicar respuestas por entidad', ico: 'edificio', gestor: true, propia: true, prueba: true },
    { id: 'radicar', g: 'enviar', t: 'Radicar respuestas en portales', ico: 'globo', gestor: true },
    { id: 'automatizacion', g: 'enviar', t: 'Automatización', ico: 'regenerar', gestor: true },
    { id: 'glosas-adres', g: 'enviar', t: 'Glosas ADRES', ico: 'escudo', todos: true },
    // 20-11-2026 (PN-64), Yesid: «Salud Total es una entidad que debe operar
    // normalmente». Sale de «En prueba» y va con las demás de enviar: arma el
    // archivo de respuesta que se le manda a Salud Total. Una pantalla de
    // trabajo: consulta no la tiene (PN-37).
    { id: 'salud-total', g: 'enviar', t: 'Salud Total', ico: 'corazon', gestor: true, sinConsulta: true },
    { id: 'conciliacion', g: 'cerrar', t: 'Conciliaciones', ico: 'conciliaciones', todos: true },
    { id: 'plazos', g: 'cerrar', t: 'Radicación y plazos', ico: 'reloj', todos: true, propia: true },
    { id: 'preauditoria', g: 'facturas', t: 'Pre-auditoría', ico: 'preauditoria', todos: true, propia: true, href: '/preauditoria' },
    // Antes «Radicar facturas» (RF-10): las facturas nuevas, los servicios.
    { id: 'radicar-facturas', g: 'facturas', t: 'Radicar facturas nuevas', ico: 'enviar', todos: true, sinConsulta: true, propia: true, prueba: true },
    // 11-11-2026: las dos son de esta página (static/v2/v2-validadores.js) y no
    // son para el rol de consulta, que no valida archivos (PN-28).
    { id: 'validador', g: 'facturas', t: 'Validador RIPS', ico: 'validador', gestor: true, sinConsulta: true, propia: true, prueba: true },
    { id: 'validador-adres', g: 'facturas', t: 'Validador ADRES', ico: 'insignia', gestor: true, sinConsulta: true, propia: true, prueba: true },
    // 11-11-2026 (P-188): se llamaba «Normatividad (Res. 2284)» y lo primero
    // que abría era el liquidador de tarifas. Ahora son dos pestañas de
    // «Tarifas y normas»: el liquidador y la biblioteca de normas.
    { id: 'consulta-normativa', g: 'consultar', t: 'Liquidador de tarifas', ico: 'normas', todos: true, prueba: true },
    { id: 'normas', g: 'consultar', t: 'Normas', ico: 'libro', todos: true, prueba: true },
    { id: 'contratos', g: 'consultar', t: 'Contratos y tarifas', ico: 'contratos', gestor: true, prueba: true },
    { id: 'malla', g: 'consultar', t: 'Malla contractual', ico: 'malla', gestor: true, prueba: true },
    { id: 'soportes', g: 'consultar', t: 'Soportes', ico: 'clip', gestor: true },
    // 20-11-2026 (PN-63): sin `todos`, el gestor no la tiene. Consulta,
    // coordinación y administración, como antes.
    { id: 'informes', g: 'informes', t: 'Informes', ico: 'informes', propia: true, prueba: true },
    { id: 'mando', g: 'informes', t: 'Mando ejecutivo', ico: 'tacometro', quien: 'coord', prueba: true },
    { id: 'dashboard', g: 'informes', t: 'Tablero', ico: 'torta' },
    // 12-11-2026 (PN-33): «Configuración» son dos pestañas. «Mi cuenta» es de
    // cada quien (el tema, los sonidos, los atajos, las vacaciones y la doble
    // clave) y la ven todos; «Usuarios», las cuentas, sigue siendo de
    // coordinación y administración. Antes lo personal estaba dentro de
    // «Usuarios», que el gestor no tenía en el menú.
    { id: 'mi-cuenta', g: 'admin', t: 'Mi cuenta', ico: 'configuracion', todos: true },
    { id: 'usuarios', g: 'admin', t: 'Usuarios', ico: 'usuario', quien: 'coord' },
    // 12-11-2026 (PN-34): solo coordinación y administración, que son los que
    // el motor deja leer el registro. A consulta le salía en el menú y adentro
    // solo había errores.
    { id: 'audit', g: 'admin', t: 'Registro de actividad', ico: 'ojo', quien: 'coord' },
    // 12-11-2026 (PN-35): el gestor la mira (31-08: «que los gestores tengan
    // permisos para mirar»). Consulta no: el motor no lo deja, y adentro solo
    // le salía «no tiene permiso».
    { id: 'papelera', g: 'admin', t: 'Papelera', ico: 'papelera', gestor: true, sinConsulta: true },
    { id: 'expediente', g: 'admin', t: 'Expediente', ico: 'buscar', quien: 'coord' },
    // 13-11-2026 (PN-37): es el Buzón con lo que reportó el equipo (v2-entrada.js).
    { id: 'admin-sugerencias', g: 'admin', t: 'Sugerencias', ico: 'idea', quien: 'admin', propia: true },
    { id: 'diagnostico', g: 'admin', t: 'Diagnóstico', ico: 'llave', quien: 'admin' },
    // Antes «Pre-auditoría concurrente»: se confundía con «Pre-auditoría».
    { id: 'pre-auditoria', g: 'prueba', t: 'Pre-auditoría antes de facturar', ico: 'pulso', experimental: true },
  ];
  V2.MENU = MENU;
  // Las etapas, en el orden del menú. Las `plegable` van abajo, en un grupo
  // que se abre y se cierra (se recuerda en este navegador).
  var ETAPAS = [
    { id: 'inicio' },
    { id: 'recibir', n: '1', t: 'Recibir' },
    { id: 'responder', n: '2', t: 'Responder' },
    { id: 'enviar', n: '3', t: 'Enviar' },
    { id: 'cerrar', n: '4', t: 'Cerrar' },
    { id: 'facturas', n: '5', t: 'Facturas nuevas' },
    { id: 'consultar', n: '6', t: 'Consultar' },
    { id: 'informes', n: '7', t: 'Informes' },
    { id: 'admin', t: 'Administración', ico: 'ajustes', plegable: true },
    { id: 'prueba', t: 'En prueba', ico: 'matraz', plegable: true },
  ];
  V2.ETAPAS = ETAPAS;
  function veLaHerramienta(h) {
    var coord = V2.esCoordinacion();
    if (h.quien === 'admin') return sesion.rol === 'SUPER_ADMIN';
    if (h.quien === 'coord') return coord;
    if (h.enExpediente && coord) return false;
    if (sesion.rol === 'AUDITOR') return !!(h.gestor || h.todos);
    if (h.sinConsulta && sesion.rol === 'VIEWER') return false;
    return true;
  }
  V2.veLaHerramienta = veLaHerramienta;
  V2.pantallaDelMenu = function (id) {
    return MENU.filter(function (h) {
      return h.id === id;
    })[0] || null;
  };

  // ── Fase 2 (09-11-2026, PN-26): las que son lo mismo, juntas ──────────
  // «Sigue con todas las demas implementaciones». Las pantallas que son lo
  // mismo con otro filtro (la bandeja, «Mis glosas», «Vencimientos» e
  // «Historial»), o que hacen el mismo trabajo por otro camino, van juntas:
  // el menú muestra una sola entrada por familia (la primera que el rol ve) y,
  // arriba de la pantalla, una fila de pestañas lleva a las demás. Las
  // direcciones no cambian (#/mis-glosas sigue abriendo «Mis glosas»), ni
  // quién ve cada una. Para volver a la fase 1 basta con poner `false` aquí.
  var MENU_CON_PESTANAS = true;
  // `t`: el nombre de la familia en el menú, si no es el de su primera
  // pantalla. `pestanas`: el nombre de cada una en la fila, en el orden de `ids`.
  var FAMILIAS = [
    { ids: ['inicio', 'mi-dia', 'mi-desempeno'], pestanas: ['Inicio', 'Mi día', 'Mi desempeño'] },
    { ids: ['entrada', 'importar-recepcion', 'importacion-masiva'], pestanas: ['Libro de Cartera', 'Recepción', 'Importación masiva'] },
    { ids: ['bandeja', 'mis-glosas', 'vencimientos', 'historial'], pestanas: ['Bandeja', 'Mis glosas', 'Vencimientos', 'Historial'] },
    {
      t: 'Radicar respuestas a glosas',
      ids: ['radicar-tareas', 'radicar', 'radicar-entidades', 'automatizacion'],
      pestanas: ['Qué hacer', 'Robots en portales', 'Por entidad', 'Centro de robots'],
    },
    { t: 'Validadores', ids: ['validador', 'validador-adres'], pestanas: ['RIPS', 'ADRES (FURIPS)'] },
    { t: 'Tarifas y normas', ids: ['consulta-normativa', 'normas'], pestanas: ['Liquidador de tarifas', 'Normas'] },
    { ids: ['contratos', 'malla'], pestanas: ['Contratos y tarifas', 'Malla contractual'] },
    { ids: ['informes', 'mando', 'dashboard'], pestanas: ['Gestión', 'Mando ejecutivo', 'Tablero'] },
    { t: 'Configuración', ids: ['mi-cuenta', 'usuarios'], pestanas: ['Mi cuenta', 'Usuarios'] },
  ];
  V2.FAMILIAS = FAMILIAS;
  function familiaDe(id) {
    if (!MENU_CON_PESTANAS) return null;
    for (var i = 0; i < FAMILIAS.length; i++) if (FAMILIAS[i].ids.indexOf(id) > -1) return FAMILIAS[i];
    return null;
  }
  function visiblesDe(familia) {
    return familia.ids.filter(function (id) {
      var h = V2.pantallaDelMenu(id);
      return h && veLaHerramienta(h);
    });
  }
  // La entrada del menú que lleva a esta pantalla: la primera de su familia
  // que el rol ve (la misma pantalla, si no tiene familia).
  function cabezaDe(id) {
    var f = familiaDe(id);
    var visibles = f ? visiblesDe(f) : [];
    return visibles.length ? visibles[0] : id;
  }
  V2.cabezaDe = cabezaDe;

  // Lo que la etapa muestra con el rol de la sesión: de cada familia, solo
  // su primera pantalla, con el nombre de la familia.
  function entradasDe(etapa) {
    var salida = [];
    MENU.forEach(function (h) {
      if (h.g !== etapa || !veLaHerramienta(h) || cabezaDe(h.id) !== h.id) return;
      var f = familiaDe(h.id);
      if (!f || !f.t) {
        salida.push(h);
        return;
      }
      var copia = {};
      Object.keys(h).forEach(function (k) {
        copia[k] = h[k];
      });
      copia.t = f.t;
      salida.push(copia);
    });
    return salida;
  }

  // La fila de pestañas de la pantalla abierta, si su familia tiene más de
  // una pantalla que el rol ve. Va arriba de la pantalla, sea propia o de las
  // de siempre (en su marco).
  function pintarPestanas(id) {
    var caja = document.getElementById('v2-pestanas');
    if (!caja) return;
    var f = familiaDe(id);
    var visibles = f ? visiblesDe(f) : [];
    if (visibles.length < 2 || visibles.indexOf(id) < 0) {
      caja.classList.add('oculto');
      caja.innerHTML = '';
      return;
    }
    caja.setAttribute('aria-label', 'Pantallas de «' + (f.t || V2.pantallaDelMenu(visibles[0]).t) + '»');
    caja.innerHTML = visibles
      .map(function (pid) {
        var h = V2.pantallaDelMenu(pid);
        var nombre = f.pestanas[f.ids.indexOf(pid)] || h.t;
        return (
          '<a class="v2-pestana" href="#/' + V2.esc(pid) + '"' + (pid === id ? ' aria-current="page"' : '') + '>' +
          V2.esc(nombre) + etiquetaDe(h) + '</a>'
        );
      })
      .join('');
    caja.classList.remove('oculto');
  }
  // Las cifras del menú: el número rojo de la bandeja y el azul de las mesas.
  // 01-12-2026 (PN-96): y, para administración, las claves pedidas desde la
  // entrada, en «Configuración» (la familia sale en el menú con su primera
  // pantalla, «Mi cuenta»; «Usuarios» es su segunda pestaña).
  var INSIGNIAS = {
    bandeja: ['sn-badge-bandeja', 'rojo'],
    conciliacion: ['sn-badge-conciliaciones', 'azul'],
    'mi-cuenta': ['sn-badge-claves', 'rojo'],
  };
  function etiquetaDe(h) {
    if (h.experimental) {
      return '<span class="sn-etiqueta sn-etiqueta-experimental" title="Todavía no es para el trabajo diario">Experimental</span>';
    }
    if (h.prueba) {
      return '<span class="sn-etiqueta" title="Está hecha, pero no se ha probado en el PC con casos reales">En prueba</span>';
    }
    return '';
  }
  V2.etiquetaDe = etiquetaDe;
  function itemDelMenu(h, enGrupo) {
    var ins = INSIGNIAS[h.id];
    var cuerpo =
      '<span class="sn-ico" data-icono="' + h.ico + '" aria-hidden="true"></span>' +
      '<span class="sn-item-label">' + V2.esc(h.t) + '</span>' + etiquetaDe(h) +
      (ins ? '<span class="sn-badge sn-badge-' + ins[1] + ' oculto" id="' + ins[0] + '"></span>' : '');
    var clase = 'sn-item' + (enGrupo ? ' sn-sub' : '');
    if (h.href) {
      return (
        '<a class="' + clase + '" href="' + V2.esc(h.href) + '" data-cuenta="' + V2.esc(h.id) + '" title="' + V2.esc(h.t) + ', en su página">' + cuerpo +
        '<span class="sn-fuera" aria-label="en su página">↗</span></a>'
      );
    }
    return (
      '<a class="' + clase + '" href="#/' + V2.esc(h.id) + '" data-pantalla="' + V2.esc(h.id) + '" title="' + V2.esc(h.t) + '">' +
      cuerpo + '</a>'
    );
  }
  function pintarMenu() {
    var nav = document.querySelector('#sidebar-nav .sn-lista');
    if (!nav) return;
    var arriba = '';
    var abajo = '';
    ETAPAS.forEach(function (e) {
      var items = entradasDe(e.id);
      if (!items.length) return;
      if (e.plegable) {
        var abierto = leer('v2_menu_' + e.id) === '1';
        abajo +=
          '<div class="sn-plegable" data-etapa="' + e.id + '">' +
          '<button type="button" class="sn-item sn-mas-btn" id="sn-grupo-' + e.id + '-btn" aria-expanded="' + abierto + '" ' +
          'aria-controls="sn-grupo-' + e.id + '" title="' + V2.esc(e.t) + ': ' + items.length + ' pantallas">' +
          '<span class="sn-ico" data-icono="' + e.ico + '" aria-hidden="true"></span><span class="sn-item-label">' + V2.esc(e.t) + '</span>' +
          '<span class="sn-badge sn-badge-azul">' + items.length + '</span><span class="sn-mas-flecha" aria-hidden="true">›</span></button>' +
          '<div class="sn-mas-lista" id="sn-grupo-' + e.id + '"' + (abierto ? '' : ' hidden') + '>' +
          items.map(function (h) {
            return itemDelMenu(h, true);
          }).join('') +
          '</div></div>';
        return;
      }
      arriba +=
        '<div class="sn-etapa" data-etapa="' + e.id + '"' + (e.n ? ' role="group" aria-labelledby="sn-etapa-' + e.id + '"' : '') + '>' +
        (e.n
          ? '<div class="sn-etapa-titulo" id="sn-etapa-' + e.id + '"><span class="sn-etapa-n">' + e.n + '</span>' +
            '<span aria-hidden="true">·</span><span>' + V2.esc(e.t) + '</span></div>'
          : '') +
        items.map(function (h) {
          return itemDelMenu(h, false);
        }).join('') +
        '</div>';
    });
    nav.innerHTML = arriba + '<div class="sn-mas' + (abajo ? '' : ' oculto') + '" id="sn-mas">' + abajo + '</div>';
    V2.pintarIconos(nav);
    // La que abre en su página (la pre-auditoría) también cuenta en el uso.
    Array.prototype.forEach.call(nav.querySelectorAll('[data-cuenta]'), function (a) {
      a.addEventListener('click', function () {
        V2.contarUso(a.getAttribute('data-cuenta'));
      });
    });
    Array.prototype.forEach.call(nav.querySelectorAll('.sn-mas-btn'), function (boton) {
      boton.onclick = function () {
        var lista = document.getElementById(boton.getAttribute('aria-controls'));
        var abrir = lista.hidden;
        lista.hidden = !abrir;
        boton.setAttribute('aria-expanded', String(abrir));
        guardar('v2_menu_' + boton.parentNode.getAttribute('data-etapa'), abrir ? '1' : null);
      };
    });
  }
  // La pantalla abierta, marcada en el menú: si es pestaña de una familia
  // (fase 2), se marca la entrada de la familia. Si está en un grupo plegado,
  // el grupo se abre para que se vea cuál es (sin cambiar lo que quedó guardado).
  // PN-16 (29-10-2026): «Mi día», «Mi desempeño» e «Inteligencia» los abre
  // coordinación desde «Expediente»; no están en su menú.
  function seAbreDesdeExpediente(id) {
    if (!V2.esCoordinacion()) return false;
    var h = V2.pantallaDelMenu(id);
    return id === 'inteligencia' || !!(h && h.enExpediente);
  }
  V2.seAbreDesdeExpediente = seAbreDesdeExpediente;
  function marcarEnElMenu(id) {
    var enElMenu = cabezaDe(id);
    // 12-11-2026 (PN-36): con una de esas tres abierta, el menú deja marcado
    // «Expediente», que es de donde vienen y a donde vuelven. Antes quedaba
    // marcado «Inicio» (con «Mi día» y «Mi desempeño») o nada («Inteligencia»).
    var desdeExpediente = seAbreDesdeExpediente(id);
    if (desdeExpediente) enElMenu = 'expediente';
    pintarPestanas(desdeExpediente ? 'expediente' : id);
    document.querySelectorAll('#sidebar-nav .sn-item[data-pantalla]').forEach(function (a) {
      var activo = a.getAttribute('data-pantalla') === enElMenu;
      a.classList.toggle('active', activo);
      if (activo) a.setAttribute('aria-current', 'page');
      else a.removeAttribute('aria-current');
    });
    var activa = document.querySelector('#sidebar-nav .sn-mas-lista .sn-item.active');
    var lista = activa && activa.parentNode;
    if (lista && lista.hidden) {
      lista.hidden = false;
      var boton = document.getElementById(lista.id + '-btn');
      if (boton) boton.setAttribute('aria-expanded', 'true');
    }
  }
  V2.marcarEnElMenu = marcarEnElMenu;

  // ── Qué pantalla abre cada rol (09-11-2026, PN-26) ───────────────────
  // Para decidir el menú con datos: el motor guarda cuántas veces se abrió
  // cada pantalla, por día y por rol, sin el nombre de nadie
  // (app/services/uso_pantallas.py; lo muestra Diagnóstico). Volver a pintar
  // la misma pantalla (cambiar la entidad de arriba) no cuenta otra vez. Va
  // por su lado: si falla, la página ni se entera, y `keepalive` deja que
  // llegue aunque el enlace lleve a otra página (la pre-auditoría).
  var ultimaContada = '';
  V2.contarUso = function (id) {
    if (!id || id === ultimaContada || !sesion.token) return;
    ultimaContada = id;
    try {
      fetch('/uso/pantalla', {
        method: 'POST',
        keepalive: true,
        headers: { Authorization: 'Bearer ' + sesion.token, 'Content-Type': 'application/json' },
        body: JSON.stringify({ pantalla: id }),
      }).catch(function () {});
    } catch (e) {}
  };

  // ── La entidad de la barra de arriba ────────────────────────────────
  // «E.S.E. HUS · Todas las entidades» o una sola: Inicio y la bandeja se
  // ven solo con esa. Se recuerda mientras la pestaña esté abierta.
  V2.entidad = function () {
    try {
      return sessionStorage.getItem('v2_entidad') || '';
    } catch (e) {
      return '';
    }
  };
  // T0.1 (encargo del 23-11-2026): una pantalla deja la barra de arriba con la
  // entidad que escogió (la Bandeja, con su casilla). Guarda la entidad como lo
  // hace el cambio de la barra, pero sin avisar ni volver a pintar: la pantalla
  // que la llama ya se está pintando con ella. '' es «Todas las entidades».
  // El encargo la nombraba como si existiera; no existía.
  V2.fijarEntidad = function (nombre) {
    nombre = String(nombre || '').trim();
    try {
      if (nombre) sessionStorage.setItem('v2_entidad', nombre);
      else sessionStorage.removeItem('v2_entidad');
    } catch (e) {}
    var sel = document.getElementById('v2-entidad');
    if (!sel) return;
    var esta = Array.prototype.some.call(sel.options, function (o) {
      return o.value === nombre;
    });
    if (nombre && !esta) {
      var o = document.createElement('option');
      o.value = nombre;
      o.textContent = nombre;
      sel.appendChild(o);
    }
    sel.value = nombre;
  };
  var entidadesPuestas = false;
  function llenarEntidades() {
    var sel = document.getElementById('v2-entidad');
    var elegida = V2.entidad();
    if (elegida && !entidadesPuestas) {
      var o = document.createElement('option');
      o.value = elegida;
      o.textContent = elegida;
      sel.appendChild(o);
      sel.value = elegida;
    }
    if (entidadesPuestas) return;
    entidadesPuestas = true;
    api('/agenda-conciliaciones/entidades')
      .then(function (lista) {
        var nombres = (lista || [])
          .map(function (x) {
            return (x && x.nombre) || '';
          })
          .filter(Boolean);
        sel.innerHTML = '<option value="">E.S.E. HUS · Todas las entidades</option>';
        if (elegida && nombres.indexOf(elegida) < 0) nombres.unshift(elegida);
        nombres.forEach(function (n) {
          var op = document.createElement('option');
          op.value = n;
          op.textContent = n;
          sel.appendChild(op);
        });
        sel.value = elegida;
      })
      .catch(function () {
        entidadesPuestas = false; // sin la lista, el selector sigue con «Todas»
      });
  }

  // ── Las insignias del menú («3 por vencer», «4 esta semana») ────────
  V2.insignia = function (id, texto) {
    var el = document.getElementById(id);
    if (!el) return;
    el.textContent = texto || '';
    el.classList.toggle('oculto', !texto);
  };
  V2.alcancePropio = function () {
    return V2.esCoordinacion() || sesion.rol === 'VIEWER' ? 'todas' : 'mias';
  };
  V2.semana = function () {
    var hoy = new Date();
    var lunes = new Date(hoy);
    lunes.setDate(hoy.getDate() - ((hoy.getDay() + 6) % 7));
    var domingo = new Date(lunes);
    domingo.setDate(lunes.getDate() + 6);
    return { desde: V2.isoDe(lunes), hasta: V2.isoDe(domingo) };
  };
  V2.insigniasDe = function (resumen, mesasDeLaSemana) {
    if (resumen) {
      // 04-11-2026: las vencidas van aparte de las que vencen pronto (PN-23).
      // 09-11-2026 (PN-26, «sigue con todas las demas implementaciones»): el
      // número rojo cuenta solo las que vencen en 3 días hábiles o menos, las
      // críticas de PN-24. Decía las vencidas, y en el PC eran 4490: un número
      // que siempre marca miles deja de mirarse. Las vencidas siguen en la
      // pestaña «Vencimientos» y en el aviso del botón.
      var pv = resumen.por_vencer;
      var n = pv.glosas || 0;
      var vencidas = pv.vencidas || 0;
      var dias = pv.umbral_dias || 3;
      V2.insignia('sn-badge-bandeja', n ? n + ' por vencer' : '');
      var boton = document.querySelector('#sidebar-nav .sn-item[data-pantalla="bandeja"]');
      if (boton) {
        boton.title =
          'Bandeja de glosas · ' + (n === 1 ? '1 vence' : n + ' vencen') + ' en ' + dias + ' días hábiles o menos' +
          (vencidas ? ' · ' + vencidas + (vencidas === 1 ? ' ya vencida' : ' ya vencidas') + ' (en «Vencimientos»)' : '');
      }
    }
    if (mesasDeLaSemana) {
      var vivas = mesasDeLaSemana.filter(function (m) {
        return m.estado !== 'CANCELADA';
      }).length;
      V2.insignia('sn-badge-conciliaciones', vivas ? vivas + ' esta semana' : '');
    }
  };
  V2.actualizarInsignias = function () {
    var sem = V2.semana();
    api('/bandeja-glosas/resumen?alcance=' + V2.alcancePropio())
      .then(function (r) {
        V2.insigniasDe(r, null);
      })
      .catch(function () {});
    api('/agenda-conciliaciones?desde=' + sem.desde + '&hasta=' + sem.hasta)
      .then(function (d) {
        V2.insigniasDe(null, (d && d.mesas) || []);
      })
      .catch(function () {});
    // Las claves pedidas con «¿Olvidó su clave?» (PN-96): solo administración
    // las pone, así que solo a ella le sale la cifra.
    if (sesion.rol === 'SUPER_ADMIN') {
      api('/usuarios/pedidos-de-clave')
        .then(function (d) {
          var n = ((d && d.pendientes) || []).length;
          V2.insignia('sn-badge-claves', n ? n + (n === 1 ? ' pide clave' : ' piden clave') : '');
        })
        .catch(function () {});
    }
  };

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
    // Las pantallas de adentro llevan el mismo tema (v2-embebidas.js).
    if (V2.marcos && V2.marcos.avisarAspecto) V2.marcos.avisarAspecto();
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
    V2.pintarIconos(document);
    var botonOscuro = document.getElementById('v2-oscuro');
    function iconoDelModo() {
      // El dibujo dice a qué modo se pasa: la luna en claro, el sol en oscuro.
      ponerIcono(botonOscuro.querySelector('[data-icono]'), document.body.classList.contains('dark') ? 'sol' : 'luna');
    }
    if (leer('dark') === '1') document.body.classList.add('dark');
    iconoDelModo();
    botonOscuro.onclick = function () {
      document.body.classList.toggle('dark');
      guardar('dark', document.body.classList.contains('dark') ? '1' : '0');
      iconoDelModo();
    };
    var app = document.getElementById('app');
    if (leer('v2_menu_plegado') === '1') app.classList.add('plegado');
    document.getElementById('v2-plegar').onclick = function () {
      app.classList.toggle('plegado');
      guardar('v2_menu_plegado', app.classList.contains('plegado') ? '1' : null);
    };
    document.getElementById('v2-salir').onclick = function () {
      cerrarSesion();
    };
    var menu = document.getElementById('sidebar-nav');
    document.getElementById('v2-menu-btn').onclick = function (e) {
      e.stopPropagation();
      menu.classList.toggle('abierto');
    };
    // En el celular, tocar fuera del menú lo cierra.
    document.addEventListener('click', function (e) {
      if (menu.classList.contains('abierto') && !menu.contains(e.target)) menu.classList.remove('abierto');
    });
    document.getElementById('v2-entidad').addEventListener('change', function () {
      try {
        if (this.value) sessionStorage.setItem('v2_entidad', this.value);
        else sessionStorage.removeItem('v2_entidad');
      } catch (e) {}
      // F-07 (20-11-2026): la barra de arriba manda. Se avisa antes de volver a
      // pintar, para que la pantalla (la bandeja) deje de usar la entidad que
      // traía la dirección y tome esta, o ninguna con «Todas las entidades».
      try {
        window.dispatchEvent(new CustomEvent('v2:entidad-de-arriba', { detail: this.value || '' }));
      } catch (e) {}
      mostrarLaDeLaDireccion();
    });
    document.getElementById('v2-buscar').addEventListener('submit', function (e) {
      e.preventDefault();
      var q = document.getElementById('v2-buscar-q').value.trim();
      if (q) V2.ir('#/bandeja?q=' + encodeURIComponent(q));
    });
    document.getElementById('login-form').addEventListener('submit', entrar);
    // El ojo de la clave: mostrarla o esconderla.
    var ojo = document.getElementById('login-ver-clave');
    if (ojo) {
      ojo.addEventListener('click', function () {
        var clave = document.getElementById('login-pass');
        var ver = clave.type === 'password';
        clave.type = ver ? 'text' : 'password';
        ojo.setAttribute('aria-pressed', String(ver));
        ojo.setAttribute('aria-label', ver ? 'Esconder la clave' : 'Mostrar la clave');
        ojo.title = ojo.getAttribute('aria-label');
        clave.focus();
      });
    }
    // 01-12-2026 (PN-96): «¿Olvidó su clave?».
    var olvide = document.getElementById('login-olvide');
    if (olvide) {
      olvide.addEventListener('click', function () {
        verPedirClave(true);
      });
      document.getElementById('login-olvide-volver').addEventListener('click', function () {
        verPedirClave(false);
      });
      document.getElementById('login-olvide-form').addEventListener('submit', pedirClaveNueva);
    }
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
