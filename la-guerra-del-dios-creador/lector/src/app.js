/* La Guerra del Dios Creador — lector de la edición coleccionista.
   Tira vertical de papel con viñetas compuestas, rotulación manga, arte
   procedural en tinta (art.js) e ilustraciones oficiales cuando existen. */
(function () {
  'use strict';
  const D = window.__GUERRA__;
  const Art = window.GuerraArt;

  // ================================================================ util
  const $ = (s, r) => (r || document).querySelector(s);
  const $$ = (s, r) => Array.from((r || document).querySelectorAll(s));
  function el(tag, attrs) {
    const e = document.createElement(tag);
    if (attrs) for (const k in attrs) {
      const v = attrs[k];
      if (v == null || v === false) continue;
      if (k === 'class') e.className = v;
      else if (k === 'html') e.innerHTML = v;
      else if (k === 'style' && typeof v === 'object') { for (const s in v) { if (s.startsWith('--')) e.style.setProperty(s, v[s]); else e.style[s] = v[s]; } }
      else if (k.startsWith('on') && typeof v === 'function') e.addEventListener(k.slice(2), v);
      else e.setAttribute(k, v === true ? '' : v);
    }
    for (let i = 2; i < arguments.length; i++) add(e, arguments[i]);
    return e;
  }
  function add(e, k) {
    if (k == null || k === false) return;
    if (Array.isArray(k)) { k.forEach(x => add(e, x)); return; }
    e.append(k.nodeType ? k : document.createTextNode(String(k)));
  }
  const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const md = s => esc(s).replace(/&quot;([^&]+?)&quot;/g, '«$1»').replace(/\*\*(.+?)\*\*/g, '<b>$1</b>').replace(/\*(.+?)\*/g, '<i>$1</i>');
  const plain = s => String(s || '').replace(/\*+/g, '').trim();
  function unwrap(s) { // quita el *…* que envuelve una cartela entera
    const t = String(s || '').trim();
    if (/^\*[^*]/.test(t) && /[^*]\*$/.test(t) && t.slice(1, -1).indexOf('*') === -1) return t.slice(1, -1);
    return t;
  }
  const pad2 = n => String(n).padStart(2, '0');
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  const ROMAN = ['I', 'II', 'III', 'IV', 'V', 'VI', 'VII', 'VIII', 'IX', 'X', 'XI', 'XII'];
  const hexA = (hex, a) => { const n = parseInt(hex.slice(1), 16); return `rgba(${(n >> 16) & 255},${(n >> 8) & 255},${n & 255},${a})`; };
  function seeded(str) { let h = 2166136261; for (let i = 0; i < str.length; i++) { h ^= str.charCodeAt(i); h = Math.imul(h, 16777619); } return () => { h += 0x6D2B79F5; let t = h; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }

  const store = {
    get(k, d) { try { const v = localStorage.getItem('gdc:' + k); return v == null ? d : JSON.parse(v); } catch (e) { return d; } },
    set(k, v) { try { localStorage.setItem('gdc:' + k, JSON.stringify(v)); } catch (e) { /* sin almacenamiento */ } },
  };

  const ICON = {
    back: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M15 18l-6-6 6-6"/></svg>',
    list: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01"/></svg>',
    book: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 19.5A2.5 2.5 0 016.5 17H20V3H6.5A2.5 2.5 0 004 5.5v14z"/><path d="M4 19.5A2.5 2.5 0 006.5 22H20v-5"/></svg>',
    map: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="4"/><path d="M12 3v5M12 16v5M3 12h5M16 12h5"/></svg>',
    gear: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 00.3 1.8l.1.1a2 2 0 11-2.8 2.8l-.1-.1a1.7 1.7 0 00-1.8-.3 1.7 1.7 0 00-1 1.5V21a2 2 0 11-4 0v-.1a1.7 1.7 0 00-1.1-1.5 1.7 1.7 0 00-1.8.3l-.1.1a2 2 0 11-2.8-2.8l.1-.1a1.7 1.7 0 00.3-1.8 1.7 1.7 0 00-1.5-1H3a2 2 0 110-4h.1a1.7 1.7 0 001.5-1.1 1.7 1.7 0 00-.3-1.8l-.1-.1a2 2 0 112.8-2.8l.1.1a1.7 1.7 0 001.8.3H9a1.7 1.7 0 001-1.5V3a2 2 0 114 0v.1a1.7 1.7 0 001 1.5 1.7 1.7 0 001.8-.3l.1-.1a2 2 0 112.8 2.8l-.1.1a1.7 1.7 0 00-.3 1.8V9a1.7 1.7 0 001.5 1H21a2 2 0 110 4h-.1a1.7 1.7 0 00-1.5 1z"/></svg>',
    people: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M17 21v-2a4 4 0 00-4-4H5a4 4 0 00-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 00-3-3.87M16 3.13a4 4 0 010 7.75"/></svg>',
    x: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M18 6L6 18M6 6l12 12"/></svg>',
    next: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12h14M13 6l6 6-6 6"/></svg>',
  };
  const icon = (k) => el('span', { html: ICON[k], 'aria-hidden': 'true', style: { display: 'inline-grid' } });

  // ================================================================ canon
  const ARC_COLORS = [['#765a1c', '#e0b25a'], ['#a3242a', '#e8636a'], ['#246656', '#4fcfb0'], ['#556270', '#9fb4c4'], ['#43458a', '#9ea3ff'], ['#8a3a91', '#e08de8'], ['#a4501c', '#ef9a53'], ['#745b18', '#dcb555'], ['#1f6b6b', '#57e0d6'], ['#2f6690', '#7fc4f0'], ['#4a2f6e', '#b58cf2'], ['#7a1a1a', '#ff5c5c']];

  const HUMANOS = ['alejandro_magno', 'juana_de_arco', 'miyamoto_musashi', 'boudica', 'anibal_barca', 'gengis_kan', 'espartaco', 'leonidas_i', 'artemisia_i', 'shaka_zulu', 'ricardo_i', 'khalid_ibn_al_walid', 'yi_sunsin', 'vlad_iii', 'nakano_takeko', 'subotai', 'sargon_de_acad', 'catalina_de_erauso', 'simo_hayha', 'pachacutec'];
  const SECUNDARIOS = ['archivista_nerea', 'tobias', 'yuko_nakano'];
  const DIOSES = ['zeus_general', 'amaterasu_general', 'susanoo_general', 'perun_general', 'quetzalcoatl_general', 'loki_general', 'erlang_shen_general', 'hades_general', 'ogun_general', 'ishtar_general', 'tumatauenga_general', 'indra_general', 'sekhmet_general', 'huitzilopochtli_general', 'anubis_general', 'morrigan_general', 'shiva_general', 'viracocha_general', 'odin_general', 'lugh_general'];
  const HERMANOS = ['khaos', 'terminus', 'mnemosyne', 'aletheia', 'ozymandias', 'kyklos', 'kenoma', 'gestalt', 'ananke', 'echos', 'morphos', 'nous'];
  const GODS = new Set(DIOSES), HERM = new Set(HERMANOS), CAST = new Set([...HUMANOS, ...SECUNDARIOS, ...DIOSES, ...HERMANOS]);
  const NAMES = {
    alejandro_magno: 'Alejandro Magno', juana_de_arco: 'Juana de Arco', miyamoto_musashi: 'Miyamoto Musashi', boudica: 'Boudica', anibal_barca: 'Aníbal Barca', gengis_kan: 'Gengis Kan', espartaco: 'Espartaco', leonidas_i: 'Leónidas I', artemisia_i: 'Artemisia I', shaka_zulu: 'Shaka Zulu', ricardo_i: 'Ricardo I', khalid_ibn_al_walid: 'Khalid ibn al-Walid', yi_sunsin: 'Yi Sun-sin', vlad_iii: 'Vlad III', nakano_takeko: 'Nakano Takeko', subotai: 'Subotai', sargon_de_acad: 'Sargón de Acad', catalina_de_erauso: 'Catalina de Erauso', simo_hayha: 'Simo Häyhä', pachacutec: 'Pachacútec',
    archivista_nerea: 'Nerea', tobias: 'Tobías', yuko_nakano: 'Yūko Nakano',
    zeus_general: 'Zeus', amaterasu_general: 'Amaterasu', susanoo_general: 'Susanoo', perun_general: 'Perún', quetzalcoatl_general: 'Quetzalcóatl', loki_general: 'Loki', erlang_shen_general: 'Erlang Shen', hades_general: 'Hades', ogun_general: 'Ogún', ishtar_general: 'Ishtar', tumatauenga_general: 'Tūmatauenga', indra_general: 'Indra', sekhmet_general: 'Sekhmet', huitzilopochtli_general: 'Huitzilopochtli', anubis_general: 'Anubis', morrigan_general: 'Morrígan', shiva_general: 'Shiva', viracocha_general: 'Viracocha', odin_general: 'Odín', lugh_general: 'Lugh',
    khaos: 'Khaos', terminus: 'Terminus', mnemosyne: 'Mnemosyne', aletheia: 'Aletheia', ozymandias: 'Ozymandias', kyklos: 'Kyklos', kenoma: 'Kenoma', gestalt: 'Gestalt', ananke: 'Ananke', echos: 'Echos', morphos: 'Morphos', nous: 'Nous', apeiron: 'Apeiron',
  };
  const SPEAKER = {
    'ALEJANDRO': 'alejandro_magno', 'NEREA': 'archivista_nerea', 'JUANA': 'juana_de_arco', 'CATALINA': 'catalina_de_erauso', 'MUSASHI': 'miyamoto_musashi', 'ESPARTACO': 'espartaco', 'BOUDICA': 'boudica', 'VLAD III': 'vlad_iii', 'LEÓNIDAS': 'leonidas_i', 'KHALID': 'khalid_ibn_al_walid', 'YI SUN-SIN': 'yi_sunsin', 'NAKANO TAKEKO': 'nakano_takeko', 'NAKANO': 'nakano_takeko', 'ODÍN': 'odin_general', 'TOBÍAS': 'tobias', 'ANÍBAL': 'anibal_barca', 'ZEUS': 'zeus_general', 'MNEMOSYNE': 'mnemosyne', 'SUSANOO': 'susanoo_general', 'ANUBIS': 'anubis_general', 'PACHACÚTEC': 'pachacutec', 'TERMINUS': 'terminus', 'ALETHEIA': 'aletheia', 'SARGÓN': 'sargon_de_acad', 'SUBOTAI': 'subotai', 'SEKHMET': 'sekhmet_general', 'QUETZALCÓATL': 'quetzalcoatl_general', 'LOKI': 'loki_general', 'AMATERASU': 'amaterasu_general', 'HADES': 'hades_general', 'GENGIS KAN': 'gengis_kan', 'SHAKA ZULU': 'shaka_zulu', 'RICARDO I': 'ricardo_i', 'PERÚN': 'perun_general', 'OGÚN': 'ogun_general', 'INDRA': 'indra_general', 'ARTEMISIA I': 'artemisia_i', 'ARTEMISIA': 'artemisia_i', 'ERLANG SHEN': 'erlang_shen_general', 'LUGH': 'lugh_general', 'SHIVA': 'shiva_general', 'VIRACOCHA': 'viracocha_general', 'OZYMANDIAS': 'ozymandias', 'KYKLOS': 'kyklos', 'ISHTAR': 'ishtar_general', 'MORRÍGAN': 'morrigan_general', 'KHAOS': 'khaos', 'ANANKE': 'ananke', 'KENOMA': 'kenoma', 'NOUS': 'nous', 'GESTALT': 'gestalt', 'ECHOS': 'echos', 'MORPHOS': 'morphos', 'APEIRON': 'apeiron',
    'SIMO HÄYHÄ': 'simo_hayha', 'SIMO': 'simo_hayha', 'TŪMATAUENGA': 'tumatauenga_general', 'YŪKO': 'yuko_nakano', 'YUKO': 'yuko_nakano',
    'FALSA CATALINA': 'loki_general', 'FALSA JUANA': 'loki_general', 'FALSO TOBÍAS': 'loki_general', 'CAMBIANTE LÍDER': 'cambiantes',
  };
  const DIVINE_SIDE = /OLÍMPICO|AMANECER|CELESTIAL|LEONES CARMESÍ|CAMBIANTE/;
  const speakerToken = s => SPEAKER[String(s || '').trim().toUpperCase()] || null;

  // Las Llaves de Apeiron, en el orden en que caen en la obra.
  const LLAVES = [
    { n: 1, name: 'El Espacio Fragmentado', god: 'quetzalcoatl_general', ch: 7, front: 5, fx: 'Los continentes de Pangea Nova se desplazan y se fusionan sin aviso: fronteras que desaparecen, rutas que dejan de existir. Nadie controla ya el mapa que memorizó.' },
    { n: 2, name: 'La Ira de los Elementos', god: 'perun_general', ch: 9, front: 4, fx: 'El clima del mundo colapsa. Desiertos que se congelan, océanos que hierven, temperaturas extremas que alternan sin patrón.' },
    { n: 3, name: 'La Torre Fragmentada', god: 'loki_general', ch: 10, front: 6, fx: 'El lenguaje deja de ser confiable. Las palabras llegan torcidas; hasta las redes mentales empiezan a fallar.' },
    { n: 4, name: 'El Hierro Blando', god: 'ogun_general', ch: 11, front: 9, fx: 'Las armas pierden su durabilidad al azar: espadas que se derriten a mitad de un duelo, armaduras que se vuelven papel.' },
    { n: 5, name: 'El Sol Oscuro', god: 'amaterasu_general', ch: 12, front: 2, fx: 'El mundo entra en una oscuridad perpetua teñida de rojo. El cielo no vuelve a aclarar del todo nunca más.' },
    { n: 6, name: 'La Herida Eterna', god: 'anubis_general', ch: 13, front: 15, fx: 'La cicatrización deja de existir. Un corte pequeño no deja de sangrar; ninguna herida vuelve a cerrarse.' },
    { n: 7, name: 'El Eje Invertido', god: 'susanoo_general', ch: 14, front: 3, fx: 'La gravedad se invierte y se deforma en zonas impredecibles del mapa. Hay lugares donde caer es subir.' },
    { n: 8, name: 'El Flujo Dislocado', god: 'odin_general', ch: 15, front: 19, fx: 'El tiempo deja de fluir igual para todos: soldados que envejecen diez años en un minuto, golpes que llegan antes de ser lanzados.' },
    { n: 9, name: 'El Velo Roto', god: 'hades_general', ch: 16, front: 8, fx: 'La frontera entre vivos y muertos colapsa. Los caídos no descansan: permanecen de pie donde murieron.' },
    { n: 10, name: 'El Instante Cero', god: 'zeus_general', ch: 18, front: 1, fx: 'El último sello. Las leyes que los Doce Hermanos impusieron sobre la realidad empiezan a apagarse, una por una. Apeiron despierta.' },
  ];
  const FALLEN = { 5: ['sekhmet_general'], 7: ['quetzalcoatl_general'], 9: ['perun_general'], 10: ['loki_general'], 11: ['ogun_general', 'leonidas_i'], 12: ['amaterasu_general'], 13: ['anubis_general'], 14: ['susanoo_general'], 15: ['odin_general'], 16: ['hades_general'], 17: ['nakano_takeko'], 18: ['zeus_general'] };
  const FALL_CH = {}; for (const c in FALLEN) for (const t of FALLEN[c]) FALL_CH[t] = +c;

  // Frentes de Pangea Nova (mapa-de-la-guerra.md). a = ángulo en grados, inner = Bastión de la Voluntad.
  const FRONTS = [
    null,
    { h: 'Llanuras del Horizonte', ht: 'alejandro_magno', d: 'Olimpo Suspendido', dt: 'zeus_general', a: 144 },
    { h: 'Bastión de Orleans Nova', ht: 'juana_de_arco', d: 'Imperio del Amanecer', dt: 'amaterasu_general', a: 150, inner: 1 },
    { h: 'Las Rutas Perdidas (Musashi)', ht: 'miyamoto_musashi', d: 'Mar de la Tormenta Eterna', dt: 'susanoo_general', a: -36 },
    { h: 'Tierras Quemadas de Icenia', ht: 'boudica', d: 'Meseta del Trueno Constante', dt: 'perun_general', a: -126 },
    { h: 'Paso de los Elefantes', ht: 'anibal_barca', d: 'Cielo de Obsidiana', dt: 'quetzalcoatl_general', a: 0 },
    { h: 'Las Rutas Perdidas (Catalina)', ht: 'catalina_de_erauso', d: 'Territorio disperso de Loki', dt: 'loki_general', a: -18 },
    { h: 'Estepa del Yam', ht: 'gengis_kan', d: 'Puesto de Guardia Celestial', dt: 'erlang_shen_general', a: -72 },
    { h: 'Refugio de los Libres', ht: 'espartaco', d: 'El Inframundo', dt: 'hades_general', a: 175, inner: 1 },
    { h: 'El Paso — Termópilas Cósmico', ht: 'leonidas_i', d: 'Cordillera de las Forjas', dt: 'ogun_general', a: 200, inner: 1 },
    { h: 'Costa de la Luna Negra', ht: 'artemisia_i', d: 'Jardines de Uruk', dt: 'ishtar_general', a: 54 },
    { h: 'Sabana del Cuerno', ht: 'shaka_zulu', d: 'Territorio anfibio', dt: 'tumatauenga_general', a: 72 },
    { h: 'Bastión del León', ht: 'ricardo_i', d: 'Cielo de los Cien Sacrificios', dt: 'indra_general', a: 108 },
    { h: 'Frontera del Desierto Rojo', ht: 'khalid_ibn_al_walid', d: 'Desierto Carmesí', dt: 'sekhmet_general', a: 90 },
    { h: 'Estrecho del Dragón', ht: 'yi_sunsin', d: 'Templo del Sur', dt: 'huitzilopochtli_general', a: 18 },
    { h: 'Bosques de Târgoviște Nova', ht: 'vlad_iii', d: 'El Duat', dt: 'anubis_general', a: -108 },
    { h: 'Paso de Aizu', ht: 'nakano_takeko', d: 'Campo de Niebla', dt: 'morrigan_general', a: 225, inner: 1 },
    { h: 'Las Rutas Perdidas (Subotai)', ht: 'subotai', d: 'La Meseta Calcinada', dt: 'shiva_general', a: -54 },
    { h: 'El Imperio en Expansión', ht: 'sargon_de_acad', d: 'Montañas de Viracocha', dt: 'viracocha_general', a: 126 },
    { h: 'Frontera Helada del Norte', ht: 'simo_hayha', d: 'El Salón Eterno', dt: 'odin_general', a: -90 },
    { h: 'Terrazas del Sol de Piedra', ht: 'pachacutec', d: 'Tuatha Dé', dt: 'lugh_general', a: 36 },
  ];
  const REGIONS = [
    { name: 'Tierras Salvajes del Norte', a: -108 },
    { name: 'Corazón de la Horda', a: -54 },
    { name: 'Las Rutas Perdidas', a: -12 },
    { name: 'La Muralla del Sur', a: 63 },
    { name: 'Imperio en Expansión', a: 128 },
    { name: 'Bastión de la Voluntad', a: 187, inner: 1 },
  ];
  const DIVINE_CH = new Set([14, 16, 18]); // capítulos que ocurren en territorio divino
  const CH_FRONT = { 1: 0, 2: 0, 3: 0, 4: 1, 5: 13, 6: 14, 7: 5, 8: 0, 9: 4, 10: 6, 11: 9, 12: 2, 13: 15, 14: 3, 15: 19, 16: 8, 17: 16, 18: 1, 19: -1 };

  // Ilustraciones oficiales (color).
  const ILLUS = {
    juana_de_arco: { portrait: 'juana_portrait', full: 'juana_full' },
    alejandro_magno: { portrait: 'alejandro_portrait', full: 'alejandro_full' },
    zeus_general: { portrait: 'zeus_portrait', full: 'zeus_portrait', wide: 'zeus_wide' },
    miyamoto_musashi: { portrait: 'musashi_portrait', full: 'musashi_full' },
  };
  const TITLE_ART = { 1: 'alejandro_full', 3: 'alejandro_full', 4: 'alejandro_full', 8: 'juana_full', 12: 'juana_full', 14: 'musashi_full', 18: 'zeus_wide' };
  const artSrc = k => (D.art && D.art[k]) || null;

  // ================================================================ datos
  const FLAT = [];
  D.arcs.forEach((a, ai) => a.chapters.forEach(c => FLAT.push({ arc: a, ai, c, n: c.num })));
  const BYNUM = new Map(FLAT.map(f => [f.n, f]));
  const TOC = new Map((D.toc || []).map(t => [t.num, t]));
  const LAST_CH = FLAT[FLAT.length - 1].n;
  function chTitle(n) {
    const t = TOC.get(n);
    if (t && t.title) return t.title;
    const raw = BYNUM.get(n).c.title || '';
    const m = raw.match(/"([^"]+)"/);
    const s = (m ? m[1] : raw).toLowerCase();
    return s.charAt(0).toUpperCase() + s.slice(1);
  }
  const chProt = n => (TOC.get(n) && TOC.get(n).protagonist) || '';
  const CODEX = {};
  for (const e of (D.codex || [])) CODEX[e.token] = e;
  const codexOf = t => CODEX[t] || { token: t, nombre: NAMES[t] || t, epiteto: '', cultura: '', faccion: '', poder: '', poder_desc: '', resumen: '', rival: '', epitafio: '' };

  const DEF_META = { scene: 'abstracto', time: 'dia', weather: 'ninguno', shot: 'normal', effect: 'ninguno', intensity: 2, characters: [], focus: '', sfx: '', mood: 'tension', palette: 'claro', accent: false };
  function metaFor(n, id, pn) {
    const m = D.dir && D.dir[n] && D.dir[n][id];
    if (m) return Object.assign({}, DEF_META, m);
    // Sin dirección visual: se deduce lo mínimo del guion.
    const tag = (pn.tag || '').toLowerCase();
    const shot = /splash|página completa/.test(tag) ? 'splash' : /ancho|horizontal/.test(tag) ? 'ancho' : /vertical|imponente/.test(tag) ? 'vertical' : /primer plano|rostro/.test(tag) ? 'primer_plano' : /detalle/.test(tag) ? 'detalle' : 'normal';
    const sp = pn.blocks.filter(b => b.type === 'dialogue').map(b => speakerToken(b.speaker)).filter(Boolean);
    return Object.assign({}, DEF_META, { shot, characters: sp.slice(0, 4), focus: sp[0] || '', accent: /impacto/.test(tag), intensity: /impacto/.test(tag) ? 4 : 2 });
  }

  // Primera aparición de cada personaje.
  const FIRST = {};
  for (const f of FLAT) for (const pg of f.c.pages) for (const pn of pg.panels) {
    const id = 'p' + pg.num + '.' + pn.num;
    const m = D.dir && D.dir[f.n] && D.dir[f.n][id];
    const toks = new Set(m ? m.characters : []);
    for (const b of pn.blocks) if (b.type === 'dialogue' && !/^FALS/.test(b.speaker)) { const t = speakerToken(b.speaker); if (t) toks.add(t); }
    for (const t of toks) if (!(t in FIRST)) FIRST[t] = { n: f.n, id };
  }

  const FIRSTF = {};
  for (const f of FLAT) for (const pg of f.c.pages) for (const pn of pg.panels) {
    const id = 'p' + pg.num + '.' + pn.num;
    const m = D.dir && D.dir[f.n] && D.dir[f.n][id];
    if (m && m.focus && CAST.has(m.focus) && !(m.focus in FIRSTF) && m.shot !== 'detalle') FIRSTF[m.focus] = { n: f.n, id };
  }

  // ================================================================ estado
  const S = Object.assign({ theme: 'auto', dir: true, names: true, motion: true, fs: 1 }, store.get('settings', {}));
  const READ = new Set(store.get('read', []));
  const saveRead = () => store.set('read', [...READ]);
  const reached = () => Math.max(0, ...READ, (store.get('last', null) || {}).c || 0);
  const brokenBefore = n => LLAVES.filter(k => k.ch < n);
  const brokenRead = () => LLAVES.filter(k => READ.has(k.ch));
  function wsFor(n) { const b = new Set(brokenBefore(n).map(k => k.n)); return { gravity: b.has(7), echo: b.has(8), ghosts: b.has(9), dimmed: b.has(5), lang: b.has(3) }; }

  const mqDark = window.matchMedia ? matchMedia('(prefers-color-scheme: dark)') : { matches: false, addEventListener() {} };
  const isDark = () => S.theme === 'dark' || (S.theme === 'auto' && mqDark.matches);
  let curArc = 0;
  function setArc(ai, tint) {
    curArc = ai;
    const [l, d] = ARC_COLORS[ai], r = document.documentElement.style, dk = isDark();
    r.setProperty('--acc', dk ? d : l);
    r.setProperty('--acc-hi', d);
    r.setProperty('--acc-paper', l);
    r.setProperty('--acc-soft', hexA(dk ? d : l, dk ? 0.16 : 0.12));
    if (tint != null) r.setProperty('--void-tint', tint);
  }
  function applySettings() {
    const r = document.documentElement;
    if (S.theme === 'auto') r.removeAttribute('data-theme'); else r.setAttribute('data-theme', S.theme);
    document.body.classList.toggle('no-dir', !S.dir);
    document.body.classList.toggle('no-names', !S.names);
    document.body.classList.toggle('no-motion', !S.motion);
    r.style.setProperty('--fs', S.fs);
    setArc(curArc);
  }
  function themeChanged() {
    // los lienzos y colores calculados con el tema anterior se rehacen conservando la posición
    const y = window.scrollY, sheetOpen = !!sheetEl;
    if (sheetOpen) { sheetEl.remove(); sheetEl = null; }
    route(true);
    requestAnimationFrame(() => window.scrollTo(0, y));
    if (sheetOpen) openSettings();
  }
  mqDark.addEventListener && mqDark.addEventListener('change', () => { if (S.theme === 'auto') { applySettings(); themeChanged(); } });

  // ================================================================ pintura diferida
  const DPR = () => Math.min(window.devicePixelRatio || 1, 2);
  const jobs = new WeakMap();
  const queue = [];
  let pumping = false;
  function paintNow(canvas) {
    const job = jobs.get(canvas);
    if (!job || !canvas.isConnected) return;
    const r = canvas.getBoundingClientRect();
    if (r.width < 2 || r.height < 2) return;
    let k = DPR();
    if (r.width * k > 1700) k = 1700 / r.width;
    const w = Math.round(r.width * k), h = Math.round(r.height * k);
    if (canvas.width === w && canvas.height === h && canvas.dataset.painted) return;
    canvas.width = w; canvas.height = h;
    try { job(canvas); } catch (e) { console.error('pintura', e); }
    canvas.dataset.painted = '1';
  }
  function schedule(canvas) {
    if (queue.includes(canvas)) return;
    queue.push(canvas);
    if (!pumping) { pumping = true; requestAnimationFrame(pump); }
  }
  function pump() {
    // la viñeta más cercana a la pantalla primero
    const vh = window.innerHeight;
    queue.sort((a, b) => Math.abs(a.getBoundingClientRect().top - vh / 3) - Math.abs(b.getBoundingClientRect().top - vh / 3));
    const c = queue.shift();
    if (c) paintNow(c);
    if (queue.length) setTimeout(() => requestAnimationFrame(pump), 0); else pumping = false;
  }
  let paintIO = null;
  function paintObserver() {
    if (!paintIO && 'IntersectionObserver' in window) paintIO = new IntersectionObserver(es => { for (const e of es) if (e.isIntersecting) schedule(e.target); }, { rootMargin: '900px 0px' });
    return paintIO;
  }
  function lazyCanvas(canvas, job) {
    jobs.set(canvas, job);
    const io = paintObserver();
    if (io) io.observe(canvas); else schedule(canvas);
    return canvas;
  }
  function repaintVisible() {
    for (const c of $$('canvas')) {
      if (!jobs.has(c)) continue;
      const r = c.getBoundingClientRect();
      if (r.bottom > -900 && r.top < window.innerHeight + 900) { delete c.dataset.painted; schedule(c); }
      else delete c.dataset.painted;
    }
  }

  // ================================================================ vista y ciclo de vida
  const app = () => $('#app');
  let disposers = [];
  function onDispose(fn) { disposers.push(fn); }
  function listen(target, ev, fn, opts) { target.addEventListener(ev, fn, opts); onDispose(() => target.removeEventListener(ev, fn, opts)); }
  function reset() {
    disposers.forEach(f => { try { f(); } catch (e) { /* nada */ } });
    disposers = [];
    if (paintIO) { paintIO.disconnect(); paintIO = null; }
    queue.length = 0;
    closeSheet();
    app().innerHTML = '';
  }

  function toast(msg) {
    let t = $('.toast');
    if (!t) { t = el('div', { class: 'toast', role: 'status' }); document.body.append(t); }
    t.textContent = msg; t.classList.add('on');
    clearTimeout(toast._t); toast._t = setTimeout(() => t.classList.remove('on'), 2200);
  }

  function keysEl(count, big) {
    const k = el('span', { class: 'keys' + (big ? ' lg' : ''), role: 'img', title: count + ' de 10 Llaves rotas', 'aria-label': count + ' de 10 Llaves rotas' });
    for (let i = 0; i < 10; i++) k.append(el('i', { class: 'key' + (i < count ? ' broken' : '') }));
    return k;
  }

  function header(o) {
    const h = el('header', { class: 'hdr' });
    if (o.back) h.append(el('a', { class: 'iconbtn', href: o.back, 'aria-label': 'Volver' }, icon('back')));
    else h.append(el('a', { class: 'brand', href: '#/' }, 'GDC'));
    const t = el('div', { class: 'ttl' });
    if (o.sub) t.append(el('span', {}, o.sub));
    if (o.title) t.append(el('b', {}, o.title));
    h.append(t);
    if (o.keys != null) h.append(keysEl(o.keys));
    h.append(el('a', { class: 'iconbtn', href: '#/indice', 'aria-label': 'Índice' }, icon('list')));
    h.append(el('a', { class: 'iconbtn', href: '#/codice', 'aria-label': 'Códice' }, icon('book')));
    if (o.cast) h.append(el('button', { class: 'iconbtn castbtn', 'aria-label': 'Personajes en escena', onclick: o.cast }, icon('people')));
    h.append(el('a', { class: 'iconbtn' + (o.cast ? ' opt' : ''), href: '#/mapa', 'aria-label': 'Mapa de Pangea Nova' }, icon('map')));
    h.append(el('button', { class: 'iconbtn', 'aria-label': 'Ajustes', onclick: openSettings }, icon('gear')));
    if (o.progress) h.append(el('i', { class: 'prog' }));
    return h;
  }
  function autoHide(hdr) {
    let lastY = window.scrollY;
    listen(window, 'scroll', () => {
      const y = window.scrollY;
      if (y > lastY + 6 && y > 120) hdr.classList.add('hide');
      else if (y < lastY - 6) hdr.classList.remove('hide');
      lastY = y;
    }, { passive: true });
  }

  // ================================================================ portada
  function viewHome() {
    const nRead = brokenRead().length;
    setArc(11, nRead / 10);
    const last = store.get('last', null);
    const cv = el('canvas', { class: 'bgart', 'aria-hidden': 'true' });
    const startN = last && BYNUM.has(last.c) ? last.c : FLAT[0].n;
    const go = el('a', { class: 'btn primary', href: '#/c/' + startN }, last ? 'Continuar · Cap. ' + startN : 'Empezar a leer', icon('next'));
    const pages = FLAT.reduce((s, f) => s + f.c.pages.length, 0);
    const panels = FLAT.reduce((s, f) => s + f.c.pages.reduce((t, p) => t + p.panels.length, 0), 0);
    const cover = el('section', { class: 'cover' }, cv,
      el('div', { class: 'cover-in' },
        el('div', { class: 'eyebrow' }, 'Edición coleccionista · manga seinen de fantasía oscura'),
        el('h1', { html: '<em>Pangea Nova</em>La Guerra del<br>Dios Creador' }),
        el('p', { class: 'quote' }, '«Mil millones de años de silencio no se rompen con un grito. Se rompen con veinte.»'),
        el('div', { class: 'row' }, go,
          el('a', { class: 'btn', href: '#/indice' }, 'Índice'),
          el('a', { class: 'btn', href: '#/codice' }, 'Códice'),
          el('a', { class: 'btn', href: '#/mapa' }, 'Mapa')),
        el('div', { class: 'stats' },
          el('span', {}, el('b', {}, '12'), ' arcos'), el('span', {}, el('b', {}, String(FLAT.length)), ' capítulos'),
          el('span', {}, el('b', {}, String(pages)), ' páginas'), el('span', {}, el('b', {}, String(panels)), ' viñetas'),
          el('span', { style: { display: 'inline-flex', gap: '10px', alignItems: 'center' } }, 'Llaves', keysEl(nRead)))));
    const paintCover = () => {
      const r = cover.getBoundingClientRect();
      const k = Math.min(DPR(), 1600 / Math.max(r.width, 1));
      cv.width = Math.round(r.width * k); cv.height = Math.round(r.height * k);
      Art.paintPanel(cv, { scene: 'fortaleza_noche', time: 'noche', weather: 'humo', shot: 'splash', effect: 'ninguno', intensity: 4, characters: [], focus: '', mood: 'misterio', palette: 'oscuro', accent: true }, { seed: 'portada-gdc', accent: ARC_COLORS[11][0], ritual: true, chapter: 1 });
    };

    const gal = el('div', { class: 'gallery' });
    for (const [t, k] of [['juana_de_arco', 'juana_portrait'], ['alejandro_magno', 'alejandro_portrait'], ['miyamoto_musashi', 'musashi_portrait'], ['zeus_general', 'zeus_portrait']]) {
      if (!artSrc(k)) continue;
      const c = codexOf(t);
      gal.append(el('button', { onclick: () => openProfile(t) }, el('img', { src: artSrc(k), alt: NAMES[t], loading: 'lazy' }), el('div', { class: 'cap' }, el('span', {}, c.epiteto || (GODS.has(t) ? 'General Divino' : 'Comandante humano')), el('b', {}, NAMES[t]))));
    }
    const sec = el('section', { class: 'home-sec' },
      el('div', { class: 'eyebrow' }, 'Láminas a color'),
      el('h2', {}, 'Los rostros de la guerra'),
      gal,
      el('div', { style: { height: '48px' } }),
      el('div', { class: 'eyebrow' }, 'La edición'),
      el('h2', {}, 'Todo lo que contiene'),
      el('div', { class: 'home-grid' },
        el('a', { class: 'tile', href: '#/indice' }, el('span', { class: 'eyebrow' }, '12 arcos · ' + FLAT.length + ' capítulos'), el('b', {}, 'Índice'), el('p', {}, 'Cada capítulo con su portada, su protagonista y tu progreso de lectura.')),
        el('a', { class: 'tile', href: '#/codice' }, el('span', { class: 'eyebrow' }, '56 fichas'), el('b', {}, 'Códice'), el('p', {}, 'Comandantes, Generales Divinos y los Doce Hermanos. Se desbloquean a medida que lees.')),
        el('a', { class: 'tile', href: '#/mapa' }, el('span', { class: 'eyebrow' }, '20 frentes · 10 Llaves'), el('b', {}, 'Mapa de Pangea Nova'), el('p', {}, 'Del Exterior a la Cúspide. El mapa cambia cuando se rompen las Llaves.'))),
      el('p', { class: 'foot' }, 'La Guerra del Dios Creador · edición coleccionista'));
    const hdr = header({});
    hdr.classList.add('on-cover');
    listen(window, 'scroll', () => { hdr.classList.toggle('on-cover', window.scrollY <= window.innerHeight * 0.7); }, { passive: true });
    app().append(el('div', { class: 'view home' }, hdr, cover, sec));
    requestAnimationFrame(paintCover);
    let rw = window.innerWidth;
    listen(window, 'resize', debounce(() => { if (Math.abs(window.innerWidth - rw) > 40) { rw = window.innerWidth; paintCover(); } }, 250));
  }
  function debounce(fn, ms) { let t; onDispose(() => clearTimeout(t)); return function () { clearTimeout(t); t = setTimeout(fn, ms); }; }

  // ================================================================ índice
  function chapterThumbMeta(f) {
    const dir = (D.dir && D.dir[f.n]) || {};
    const ids = Object.keys(dir);
    let best = null;
    const score = m => (m.focus && m.focus !== 'apeiron' ? 3 : 0) + (m.accent ? 2 : 0) + m.intensity * 0.5 - (['destello', 'lineas_foco', 'distorsion'].includes(m.effect) ? 3 : 0) - (m.shot === 'detalle' || m.scene === 'abstracto' ? 4 : 0);
    for (const id of ids) { const m = dir[id]; if (!best || score(m) > score(best)) best = m; }
    return Object.assign({}, DEF_META, best || dir['p1.1'] || metaFor(f.n, 'p1.1', f.c.pages[0].panels[0]));
  }
  function viewIndex() {
    setArc(curArc, brokenRead().length / 10);
    const w = el('div', { class: 'wrap' },
      el('div', { class: 'eyebrow' }, 'Índice'),
      el('h1', {}, 'Doce arcos. Diez Llaves.'),
      el('p', { class: 'lede' }, 'La guerra completa, capítulo a capítulo. Las caídas y las Llaves rotas solo se marcan en los capítulos que ya leíste.'));
    D.arcs.forEach((a, ai) => {
      const [l, d] = ARC_COLORS[ai];
      const sec = el('section', { class: 'arc', style: { '--arc': isDark() ? d : l } },
        el('div', { class: 'arc-h' }, el('span', { class: 'n' }, pad2(ai + 1)), el('span', { class: 'e' }, 'Arco ' + ROMAN[ai]), el('h2', {}, a.title)));
      const grid = el('div', { class: 'chs' });
      for (const c of a.chapters) {
        const f = BYNUM.get(c.num), read = READ.has(c.num);
        const th = el('div', { class: 'th' });
        const tk = TITLE_ART[c.num];
        const firstUse = tk && Object.keys(TITLE_ART).map(Number).sort((x, y) => x - y).find(k => TITLE_ART[k] === tk) === c.num;
        if (tk && firstUse && artSrc(tk)) th.append(el('img', { src: artSrc(tk), alt: '', loading: 'lazy', style: { objectPosition: '50% 20%' } }));
        else {
          const m = chapterThumbMeta(f);
          th.append(lazyCanvas(el('canvas', { 'aria-hidden': 'true' }), cv => Art.paintPanel(cv, Object.assign({}, m, { shot: m.shot === 'primer_plano' ? 'primer_plano' : 'vertical' }), { seed: 'thumb' + c.num, accent: l, chapter: c.num, focusX: 0.5, dimmed: wsFor(c.num).dimmed })));
        }
        th.append(el('span', { class: 'num' }, String(c.num)));
        const meta = el('div', { class: 'meta' }, el('span', { class: 'pill' }, c.pages.length + ' págs'));
        if (read) meta.append(el('span', { class: 'pill read' }, 'Leído'));
        const lk = LLAVES.find(k => k.ch === c.num);
        if (read && lk) meta.append(el('span', { class: 'pill key' }, 'Llave ' + lk.n));
        if (read && FALLEN[c.num]) meta.append(el('span', { class: 'pill dead' }, FALLEN[c.num].length > 1 ? FALLEN[c.num].length + ' caídos' : 'Cae ' + NAMES[FALLEN[c.num][0]]));
        grid.append(el('a', { class: 'chc', href: '#/c/' + c.num }, th, el('div', { class: 'bd' }, el('span', { class: 'eyebrow' }, 'Capítulo ' + c.num), el('b', {}, chTitle(c.num)), el('span', { class: 'prot' }, chProt(c.num)), meta)));
      }
      sec.append(grid);
      w.append(sec);
    });
    app().append(el('div', { class: 'view page-view' }, header({ back: '#/', title: 'Índice', sub: 'La Guerra del Dios Creador' }), w));
  }

  // ================================================================ lector
  function readerLayout(width) { return { wide: width >= 600, side: width >= 620 }; }

  // Personajes presentes en cada página (para los rieles y la hoja «En escena»).
  function pageCast(f) {
    const out = {};
    for (const pg of f.c.pages) {
      const seen = [];
      const push = t => { if (t && (CAST.has(t) || t === 'apeiron') && !seen.includes(t)) seen.push(t); };
      for (const pn of pg.panels) {
        const m = metaFor(f.n, 'p' + pg.num + '.' + pn.num, pn);
        push(m.focus); m.characters.forEach(push);
        for (const b of pn.blocks) if (b.type === 'dialogue' && !/^FALS/.test(b.speaker)) push(speakerToken(b.speaker));
      }
      out[pg.num] = seen;
    }
    return out;
  }
  function castItem(t) {
    const c = codexOf(t), il = ILLUS[t];
    const pic = il && artSrc(il.portrait) ? el('img', { src: artSrc(il.portrait), alt: '' }) : lazyCanvas(el('canvas', { 'aria-hidden': 'true' }), cv => t === 'apeiron' ? Art.paintEye(cv, 0.9, { accent: ARC_COLORS[11][0] }) : Art.paintPortrait(cv, t, { accent: ARC_COLORS[curArc][1] }));
    return el('button', { class: 'cast', onclick: () => openProfile(t) }, pic, el('span', {}, el('b', {}, NAMES[t]), el('span', {}, c.epiteto || (GODS.has(t) ? 'General Divino' : HERM.has(t) ? 'Hermano primordial' : ''))));
  }
  function castList(list) {
    const box = el('div', { class: 'castlist' });
    if (!list.length) box.append(el('p', { class: 'none' }, 'Nadie con nombre en esta página.'));
    list.forEach(t => box.append(castItem(t)));
    return box;
  }

  function viewReader(n, startPage) {
    const f = BYNUM.get(n);
    const ws = wsFor(n);
    setArc(f.ai, brokenBefore(n).length / 10);
    const keepScroll = startPage === -1;
    if (keepScroll) startPage = 0;
    const last = store.get('last', null);
    if (!startPage && !keepScroll && last && last.c === n && last.p > 1) startPage = last.p;
    if (!keepScroll) store.set('last', { c: n, p: startPage || 1 });

    const cast = pageCast(f);
    let curPage = startPage || 1;
    const hdr = header({ back: '#/indice', title: chTitle(n), sub: 'Cap. ' + n + ' · Arco ' + ROMAN[f.ai], keys: brokenBefore(n).length, progress: true,
      cast: () => openSheet(el('div', { class: 'set' }, el('h2', {}, 'En escena · pág. ' + curPage), castList(cast[curPage] || [])), 'Personajes en escena') });
    const goPage = p => { const t = $('#pg-' + p); if (t) window.scrollTo({ top: t.getBoundingClientRect().top + window.scrollY - 60, behavior: S.motion ? 'smooth' : 'auto' }); };
    const ticks = f.c.pages.map(pg => el('button', { 'data-p': pg.num, 'aria-label': 'Ir a la página ' + pg.num, onclick: () => goPage(pg.num) }, pad2(pg.num)));
    const railL = el('aside', { class: 'rail rail-l', 'aria-label': 'Páginas del capítulo' }, el('div', { class: 'rl-n' }, pad2(n)), el('div', { class: 'eyebrow' }, 'Arco ' + ROMAN[f.ai]), el('div', { class: 'ticks' }, ticks));
    const pgBig = el('div', { class: 'pgbig' });
    const castBox = el('div');
    const railR = el('aside', { class: 'rail rail-r', 'aria-label': 'Personajes en escena' }, el('div', { class: 'eyebrow' }, 'Página'), pgBig, el('div', { class: 'eyebrow' }, 'En escena'), castBox);
    let railPage = 0;
    const updateRails = p => {
      if (p === railPage) return;
      railPage = p;
      ticks.forEach(b => b.classList.toggle('on', +b.dataset.p === p));
      pgBig.textContent = pad2(p);
      castBox.innerHTML = ''; castBox.append(castList(cast[p] || []));
      for (const c of $$('canvas', castBox)) schedule(c);
    };
    const root = el('div', { class: 'view reader' }, hdr, railL, railR);
    app().append(root);
    let strip = buildStrip(f, ws, readerLayout(Math.min(window.innerWidth, 780)));
    root.append(strip);
    autoHide(hdr);
    afterMount(strip);
    requestAnimationFrame(() => { if (window.innerWidth >= 1180) updateRails(curPage); });

    // restaurar posición
    if (startPage > 1) {
      const target = $('#pg-' + startPage, strip);
      if (target) requestAnimationFrame(() => { window.scrollTo(0, target.getBoundingClientRect().top + window.scrollY - 60); });
    } else if (!keepScroll) window.scrollTo(0, 0);

    // progreso y página actual
    const prog = $('.prog', hdr);
    const marks = () => $$('.pgmark', strip);
    const onScroll = () => {
      if (!strip.isConnected) return;
      const st = strip.getBoundingClientRect();
      const p = clamp(-st.top / Math.max(1, st.height - window.innerHeight), 0, 1);
      prog.style.width = (p * 100).toFixed(1) + '%';
      let cur = 1;
      for (const m of marks()) { if (m.getBoundingClientRect().top < window.innerHeight * 0.45) cur = +m.dataset.p; else break; }
      const l = store.get('last', null);
      if (!l || l.c !== n || l.p !== cur) store.set('last', { c: n, p: cur });
      curPage = cur;
      if (window.innerWidth >= 1180) updateRails(cur);
      eyeScroll();
    };
    listen(window, 'scroll', throttle(onScroll, 120), { passive: true });

    // re-maquetar al cruzar el umbral de ancho
    let lay = readerLayout(Math.min(window.innerWidth, 780));
    let lastW = window.innerWidth;
    listen(window, 'resize', debounce(() => {
      if (!strip.isConnected || window.innerWidth === lastW) return; // la barra del navegador móvil solo cambia el alto
      lastW = window.innerWidth;
      const nl = readerLayout(Math.min(window.innerWidth, 780));
      if (nl.wide !== lay.wide || nl.side !== lay.side) {
        lay = nl;
        const mark = marks().filter(m => m.getBoundingClientRect().top < window.innerHeight * 0.45).pop();
        const p = mark ? +mark.dataset.p : 1;
        const ns = buildStrip(f, ws, lay);
        releaseStrip(strip);
        strip.replaceWith(ns); strip = ns;
        afterMount(strip);
        const t = $('#pg-' + p, strip); if (t) window.scrollTo(0, t.getBoundingClientRect().top + window.scrollY - 60);
      } else { fitAll(strip); repaintVisible(); }
    }, 220));

    // teclado: capítulo siguiente / anterior
    listen(document, 'keydown', e => {
      if (e.target.closest && e.target.closest('input,textarea,[contenteditable]')) return;
      const i = FLAT.findIndex(x => x.n === n);
      if (e.key === 'N' && FLAT[i + 1]) location.hash = '#/c/' + FLAT[i + 1].n;
      if (e.key === 'P' && FLAT[i - 1]) location.hash = '#/c/' + FLAT[i - 1].n;
    });
  }
  function throttle(fn, ms) { let t = 0, pend = null; onDispose(() => clearTimeout(pend)); return function () { const now = performance.now(); if (now - t > ms) { t = now; fn(); } else { clearTimeout(pend); pend = setTimeout(() => { t = performance.now(); fn(); }, ms); } }; }

  let eyeCanvases = [];
  function eyeScroll() {
    for (const c of eyeCanvases) {
      if (!c.isConnected) continue;
      const r = c.getBoundingClientRect(), vh = window.innerHeight;
      if (r.bottom < 0 || r.top > vh) continue;
      const t = clamp(((vh - r.top) / (vh + r.height)) * 1.5 - 0.15, 0, 1);
      if (Math.abs(t - (+c.dataset.t || -1)) < 0.015 && c.dataset.w === String(Math.round(r.width))) continue;
      c.dataset.w = String(Math.round(r.width));
      c.dataset.t = t;
      const k = Math.min(DPR(), 1400 / r.width), w = Math.round(r.width * k), h = Math.round(r.height * k);
      if (c.width !== w || c.height !== h) { c.width = w; c.height = h; }
      Art.paintEye(c, t, { accent: ARC_COLORS[11][0] });
    }
  }

  // Suelta una tira que ya no se muestra: observadores y memoria de sus lienzos.
  function releaseStrip(old) {
    (old._dispose || []).forEach(fn => { try { fn(); } catch (e) { /* nada */ } });
    for (const c of $$('canvas', old)) { if (paintIO) paintIO.unobserve(c); jobs.delete(c); c.width = c.height = 0; }
  }

  function afterMount(strip) {
    const ready = document.fonts && document.fonts.ready ? document.fonts.ready : Promise.resolve();
    fitAll(strip);
    ready.then(() => { if (strip.isConnected) fitAll(strip); });
    if ('IntersectionObserver' in window) {
      const seen = new IntersectionObserver(es => { for (const e of es) if (e.isIntersecting) { e.target.classList.add('seen'); seen.unobserve(e.target); } }, { threshold: 0.2 });
      $$('.pn', strip).forEach(p => seen.observe(p));
      onDispose(() => seen.disconnect());
      (strip._dispose = strip._dispose || []).push(() => seen.disconnect());
    } else $$('.pn', strip).forEach(p => p.classList.add('seen'));
    eyeCanvases = $$('canvas.eye', strip);
    eyeScroll();
  }

  // ------------------------------------------------ construcción de la tira
  function chooseIllus(f) {
    const out = new Map(), used = {};
    for (const pg of f.c.pages) for (const pn of pg.panels) {
      const id = 'p' + pg.num + '.' + pn.num, m = metaFor(f.n, id, pn);
      const t = m.focus, il = ILLUS[t];
      if (!il || (used[t] || 0) >= 2) continue;
      let key = null;
      if (m.shot === 'primer_plano') key = il.portrait;
      else if ((m.shot === 'ancho' || m.shot === 'splash') && il.wide) key = il.wide;
      else if (m.shot === 'vertical' || (m.shot === 'normal' && m.intensity >= 3)) key = il.full;
      if (!key || !artSrc(key)) continue;
      if (used[t] && !m.accent) continue; // la segunda, solo en un momento clave
      used[t] = (used[t] || 0) + 1;
      const firstEver = FIRST[t] && FIRST[t].n === f.n && !Object.values(used).some(v => v > 1) && !out.size;
      out.set(id, { key, color: m.accent || firstEver });
    }
    return out;
  }

  function buildStrip(f, ws, lay) {
    const n = f.n;
    const strip = el('main', { class: 'strip' + (S.motion ? ' fx-in' : '') + (ws.lang ? ' lang-broken' : ''), id: 'strip' });
    strip.append(titleCard(f));
    const ctx = { f, n, ws, lay, illus: chooseIllus(f), k: 0 };
    const total = f.c.pages.length;
    for (const pg of f.c.pages) {
      strip.append(el('div', { class: 'pgmark', id: 'pg-' + pg.num, 'data-p': pg.num }, 'Pág. ', el('b', {}, pad2(pg.num)), ' / ' + pad2(total)));
      const sec = el('section', { class: 'pg' });
      const items = pg.panels.map(pn => {
        const id = 'p' + pg.num + '.' + pn.num;
        const meta = metaFor(n, id, pn);
        if (!meta.focus) meta.focus = meta.characters.find(t => Art.LOOK[t] || HERM.has(t)) || '';
        const txt = pn.blocks.filter(b => b.type !== 'desc').reduce((s, b) => s + plain(b.text).length, 0);
        return { pg, pn, id, meta, txt };
      });
      for (let i = 0; i < items.length; i++) {
        const a = items[i], b = items[i + 1];
        const pairable = x => x && ['normal', 'primer_plano', 'detalle'].includes(x.meta.shot) && x.meta.intensity < 4 && !ctx.illus.has(x.id);
        const lim = lay.wide ? 230 : 70;
        if (pairable(a) && pairable(b) && a.txt <= lim && b.txt <= lim && !(a.meta.accent && b.meta.accent)) {
          sec.append(el('div', { class: 'pair' }, buildPanel(ctx, a, 'pair'), buildPanel(ctx, b, 'pair')));
          i++;
        } else sec.append(buildPanel(ctx, a, 'solo'));
      }
      strip.append(sec);
    }
    const ecEl = endCard(f);
    strip.append(ecEl);
    strip._dispose = [() => ecEl._io && ecEl._io.disconnect()];
    return strip;
  }

  // Estilo del globo según quién habla y cómo.
  function balloonKind(b, tok) {
    const p = (b.paren || '').toLowerCase(), t = plain(b.text);
    if (tok === 'apeiron') return 'apeiron';
    if (tok && HERM.has(tok)) return 'hermano';
    if (/pensamiento/.test(p)) return 'thought';
    if (/mensaje|leyendo|escribiendo/.test(p)) return 'msg';
    if (/cielo entero/.test(p)) return 'sky';
    if (/red mental|horizonte/.test(p)) return 'echo';
    if (/grit|rugi|voz alta/.test(p)) return t.length <= 95 ? 'burst' : 'sky';
    if (/susurr|murmur|débil|voz baja|jadeando|últimas fuerzas/.test(p)) return 'whisper';
    if (/^FALS/.test(b.speaker) || /imitando/.test(p)) return 'loki';
    return 'speech';
  }
  function burstPoly(seed) {
    const r = seeded(seed), n = 26, pts = [];
    for (let i = 0; i < n; i++) {
      const a = (i / n) * Math.PI * 2, rr = i % 2 ? 50 : 41 + r() * 5;
      pts.push((50 + Math.cos(a) * rr).toFixed(1) + '% ' + (50 + Math.sin(a) * rr * 1.02).toFixed(1) + '%');
    }
    return 'polygon(' + pts.join(',') + ')';
  }
  const SHOW_PAREN = p => p && !/pensamiento|mensaje|leyendo|escribiendo|loki|imitando|cielo entero|red mental/i.test(p);

  function buildLetters(ctx, it, sides) {
    const box = el('div', { class: 'letters' });
    const after = [];
    let order = 0, namedBy = '';
    const foldTxt = x => plain(x).normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/\.$/, '').toLowerCase();
    for (const b of it.pn.blocks) {
      if (b.type === 'desc') continue;
      if (b.type === 'caption') {
        const p = (b.paren || '').toLowerCase(), txt = unwrap(b.text), len = plain(txt).length;
        if (/grande/.test(p)) { after.push(el('div', { class: 'cap big', html: md(txt) })); continue; }
        let cls = 'cap';
        let t2 = txt;
        if (/Llave \d+ —/.test(txt) && /rota/.test(txt)) cls += ' loc';
        else if (len <= 42) { cls += ' loc'; namedBy = foldTxt(txt); if (/^[^.!?]{1,40}\.$/.test(plain(txt))) t2 = txt.replace(/\.(\*?)$/, '$1'); }
        else if (/pequeño/.test(p)) cls += ' small';
        box.append(el('div', { class: 'lt capblk' + (order % 2 && len > 42 ? ' r' : '') }, el('div', { class: cls, html: '<p>' + md(t2) + '</p>' })));
        order++;
        continue;
      }
      // diálogo
      const tok = speakerToken(b.speaker);
      const kind = balloonKind(b, tok);
      const txt = unwrap(b.text);
      if (kind === 'hermano' || kind === 'apeiron') {
        box.append(el('div', { class: 'lt full' }, el('div', { class: 'hermano' + (kind === 'apeiron' ? ' apeiron' : '') }, el('span', { class: 'hn' }, NAMES[tok] || b.speaker), el('p', { html: md(txt) }))));
        order++;
        continue;
      }
      const side = sides.get(b.speaker) || 'l';
      const god = (tok && GODS.has(tok)) || DIVINE_SIDE.test(b.speaker);
      const len = plain(txt).length;
      let cls = 'bl';
      if (kind !== 'speech') cls += ' ' + kind;
      if (god && kind !== 'thought') cls += ' god';
      if (len <= 44 && (kind === 'speech' || kind === 'loki')) cls += ' oval';
      const inner = [];
      if (SHOW_PAREN(b.paren) && kind !== 'burst') inner.push(el('span', { class: 'pr' }, b.paren));
      inner.push(el('p', { html: md(txt) }));
      let bl;
      const named = namedBy && tok && NAMES[tok] && foldTxt(NAMES[tok]).startsWith(namedBy.split(' ')[0]) && namedBy.length >= 3;
      const plate = named ? null : el('span', { class: 'who' + (god ? ' god' : '') }, /^FALS[AO] /.test(b.speaker) ? b.speaker.replace(/^FALS[AO] /, '') : b.speaker);
      if (kind === 'burst') {
        bl = el('div', { class: 'burst' + (god ? ' god' : '') }, el('div', { class: 'bl', style: { '--burst': burstPoly(it.id + b.text.length) } }, inner));
      } else bl = el('div', { class: cls }, inner);
      const visible = tok && (it.meta.characters.includes(tok) || it.meta.focus === tok);
      const lt = el('div', { class: 'lt' + (side === 'r' ? ' r' : '') + (named ? ' named' : ''), 'data-tok': tok || '', 'data-vis': visible ? '1' : '' }, plate, bl);
      if (!visible && kind !== 'thought') (bl.classList.contains('bl') ? bl : bl.firstChild).classList.add('notail');
      box.append(lt);
      order++;
    }
    return { box, after };
  }

  // Línea (fracción del alto) de la cabeza más alta de la figura de foco y de las secundarias.
  function headLines(meta) {
    const L = Art.LOOK, f = meta.focus;
    if (meta.shot === 'primer_plano') return { focus: 0.4, others: 1, bottom: 0.72 };
    const sc = { splash: 0.5, ancho: 0.42, vertical: 0.62, normal: 0.52 }[meta.shot];
    if (!sc || !f || !L[f]) return { focus: 1, others: 1, bottom: 0.86 };
    const god = GODS.has(f), base = god ? 0.99 : 0.96;
    const h = sc * (god ? 1.35 : 1) * (L[f].small ? 0.85 : 1);
    let oTop = 1;
    for (const t of meta.characters.filter(x => x !== f && L[x]).slice(0, 3)) oTop = Math.min(oTop, base + 0.01 - h * 0.78 * (GODS.has(t) ? 1.3 : 1));
    return { focus: Math.max(0, base - h - 0.06), others: oTop < 1 ? Math.max(0, oTop - 0.06) : 1, bottom: 0.86 };
  }

  function buildPanel(ctx, it, mode) {
    const { meta, pn, id } = it;
    const n = ctx.n, k = ctx.k++;
    // lados: primer hablante a la izquierda, el segundo a la derecha…
    const sides = new Map();
    for (const b of pn.blocks) if (b.type === 'dialogue' && !sides.has(b.speaker)) sides.set(b.speaker, sides.size % 2 ? 'r' : 'l');
    const focusSpeaker = [...sides.keys()].find(s => speakerToken(s) === meta.focus);
    let focusX = focusSpeaker ? (sides.get(focusSpeaker) === 'l' ? 0.3 : 0.7) : (k % 2 ? 0.66 : 0.34);
    if (meta.shot === 'primer_plano') {
      focusX = focusX < 0.5 ? 0.4 : 0.6;
      if (ctx.lastPP && ctx.lastPP.focus === meta.focus && ctx.lastPP.fx === focusX) focusX = 1 - focusX;
      ctx.lastPP = { focus: meta.focus, fx: focusX };
    } else ctx.lastPP = null;
    if (meta.shot === 'detalle') focusX = 0.5;

    const L = buildLetters(ctx, it, sides);
    const shot = meta.shot;
    const cls = ['pn', 'shot-' + shot];
    if (meta.accent) cls.push('accent');
    if (meta.accent && meta.intensity >= 5) cls.push('shake');
    let ratio;
    const side = mode === 'solo' && shot === 'vertical' && ctx.lay.side && L.box.children.length > 0;
    if (mode === 'pair') ratio = 1.0;
    else if (shot === 'splash') { ratio = 1.3; cls.push('bleed'); }
    else if (shot === 'ancho') ratio = !ctx.lay.wide && (L.box.children.length || meta.sfx) ? 0.64 : 0.5;
    else if (shot === 'vertical') { ratio = side ? 1.55 : 1.3; if (!side) cls.push('w-72', 'al-c'); else { cls.push('side'); if (k % 2) cls.push('flip'); } }
    else if (shot === 'primer_plano') { ratio = 0.84; cls.push(ctx.lay.side ? 'w-72' : 'w-80', focusX < 0.5 ? 'al-l' : 'al-r'); }
    else if (shot === 'detalle') { ratio = 0.72; cls.push('w-62', 'al-c'); }
    else ratio = 0.62;
    if (mode === 'solo' && meta.intensity >= 4 && ['accion', 'impacto'].includes(meta.mood) && shot !== 'splash' && !side) { cls.push('slant'); if (k % 2) cls.push('sl2'); }

    const hl = headLines(meta);
    const fig = el('figure', { class: cls.join(' '), id: 'v-' + id, 'data-fx': String(focusX), 'data-focus': meta.focus || '', 'data-hf': hl.focus.toFixed(3), 'data-ho': hl.others.toFixed(3), 'data-hb': hl.bottom.toFixed(3) });
    const art = el('div', { class: 'art', style: { aspectRatio: (1 / ratio).toFixed(4) } });
    const ill = ctx.illus.get(id);
    const sr = seeded(id + meta.sfx);
    const sEdge = 4 + sr() * 10, sTop = 30 + sr() * 30, sRot = -9 + sr() * 16;
    const fxAt = meta.sfx ? { x: focusX < 0.5 ? 1 - (sEdge + 18) / 100 : (sEdge + 18) / 100, y: (sTop + 6) / 100 } : { x: focusX < 0.5 ? 0.68 : 0.32, y: 0.45 };
    const env = { fxAt, seed: n + ':' + id, accent: ARC_COLORS[ctx.f.ai][0], chapter: n, dimmed: ctx.ws.dimmed, ws: ctx.ws, focusX, text: pn.blocks.filter(b => b.type === 'desc').map(b => b.text).join(' '), ritual: n === 1 };
    if (ill) {
      if (ill.color) art.classList.add('colorplate');
      art.append(el('img', { class: 'illus', src: artSrc(ill.key), alt: '', style: { objectPosition: shot === 'primer_plano' ? '50% 15%' : '50% 8%' } }), el('i', { class: 'tone' }));
    } else if (meta.focus === 'apeiron') {
      art.append(el('canvas', { class: 'eye', 'aria-hidden': 'true' }));
    } else {
      art.append(lazyCanvas(el('canvas', { 'aria-hidden': 'true' }), cv => Art.paintPanel(cv, meta, env)));
    }
    // onomatopeya
    if (meta.sfx) {
      const edge = sEdge.toFixed(1) + '%', top = sTop.toFixed(1) + '%';
      const dark = Art.isDarkScene(meta) || meta.effect === 'tinta_salpicada';
      const pos = focusX < 0.5 ? { right: edge } : { left: edge };
      art.append(el('span', { class: 'sfx' + (meta.accent ? ' acc' : '') + (dark ? ' inv' : ''), 'data-top': sTop.toFixed(1), 'data-rot': sRot.toFixed(1), 'aria-hidden': 'true', style: Object.assign(pos, { top, '--rot': sRot.toFixed(1) + 'deg' }) }, meta.sfx));
    }
    // presentación de personaje (primera aparición)
    const fold = x => plain(x).normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
    const capText = fold(pn.blocks.filter(b => b.type === 'caption').map(b => b.text).join(' '));
    const intro = [meta.focus].find(t => t && CAST.has(t) && FIRSTF[t] && FIRSTF[t].n === n && FIRSTF[t].id === id && !HERM.has(t) && !capText.includes(fold(NAMES[t]).split(' ')[0]));
    if (intro && shot !== 'detalle') {
      const c = codexOf(intro);
      const crowded = meta.characters.some(t => t !== intro && Art.LOOK[t]);
      art.append(el('div', { class: 'intro' + ((crowded ? focusX > 0.5 : focusX < 0.5) ? ' r' : '') }, el('b', {}, NAMES[intro]), c.epiteto ? el('span', {}, c.epiteto) : null));
    }
    const descs = pn.blocks.filter(b => b.type === 'desc');
    if (side) fig.append(art, L.box);
    else fig.append(L.box, art);
    L.after.forEach(x => fig.append(x));
    for (const d of descs) fig.append(el('p', { class: 'dir', html: md(d.text) }));
    return fig;
  }

  // Ajuste de rotulación: solapa los globos sobre la viñeta, apunta colas, escala onomatopeyas.
  function fitAll(strip) {
    const CAPS = { splash: 0.28, ancho: 0.3, vertical: 0.18, normal: 0.24, primer_plano: 0.22, detalle: 0.3 };
    const overlapFor = (fig, lh, ah) => {
      if ($('.hermano', fig)) return 0; // la prosa de los Hermanos no tiene fondo: nunca bajo el arte
      const shot = (fig.className.match(/shot-(\w+)/) || [])[1];
      return lh ? Math.min(ah * (CAPS[shot] || 0.24), Math.max(0, lh - 16)) : 0;
    };
    // en parejas, los dos artes arrancan a la misma altura
    const pairOv = new Map();
    for (const pair of $$('.pair', strip)) {
      const figs = $$('.pn', pair), ls = figs.map(f => $('.letters', f));
      ls.forEach(l => { l.style.minHeight = ''; });
      const hmax = Math.max(0, ...ls.map(l => l.offsetHeight));
      ls.forEach(l => { l.style.minHeight = hmax + 'px'; });
      const ov = Math.min(...figs.map(f => overlapFor(f, hmax, $('.art', f).offsetHeight)));
      figs.forEach(f => pairOv.set(f, ov));
    }
    for (const fig of $$('.pn', strip)) {
      const L = $('.letters', fig), A = $('.art', fig);
      if (!A) continue;
      const fx = +fig.dataset.fx || 0.5;
      let ov = 0;
      if (L && !fig.classList.contains('side')) {
        const lh = L.offsetHeight, ah = A.offsetHeight;
        ov = pairOv.has(fig) ? pairOv.get(fig) : overlapFor(fig, lh, ah);
        const headTop = Math.min(+fig.dataset.hf || 1, +fig.dataset.ho || 1) * ah;
        ov = Math.max(0, Math.min(ov, headTop - 12));
        A.style.marginTop = (-ov) + 'px';
        const ar = A.getBoundingClientRect();
        const lts = $$('.lt', L), rects = lts.map(x => x.getBoundingClientRect());
        lts.forEach((lt, i) => {
          const bl = lt.querySelector('.bl');
          if (!bl) return;
          const who = lt.querySelector('.who');
          if (who) { bl.style.minWidth = ''; if (who.offsetWidth + 30 > bl.offsetWidth) bl.style.minWidth = Math.min(L.clientWidth, who.offsetWidth + 34) + 'px'; }
          const br = bl.getBoundingClientRect();
          // una cola que caería sobre otro globo se omite: apunta solo la fila de abajo
          const blocked = rects.some((o, j) => j !== i && o.top >= br.bottom - 4 && o.top < br.bottom + 40 && o.left < br.right - 20 && o.right > br.left + 20);
          if (lt.dataset.vis !== '1') { bl.classList.add('notail'); return; }
          bl.classList.toggle('notail', blocked);
          if (blocked) return;
          const tok = lt.dataset.tok;
          const target = ar.left + ar.width * (tok && tok !== fig.dataset.focus ? 1 - fx : fx);
          const pad = bl.classList.contains('oval') ? br.width * 0.32 : 30;
          const tx = clamp(target - br.left, pad, br.width - pad);
          bl.style.setProperty('--tx', tx + 'px');
          bl.style.setProperty('--sk', (target < br.left + tx - 4 ? -22 : target > br.left + tx + 4 ? 22 : 0) + 'deg');
          bl.style.setProperty('--td', (target < br.left + br.width / 2 ? -12 : 12) + 'px');
        });
      }
      const sfx = $('.sfx', A);
      if (sfx) {
        const w = A.offsetWidth, ah = A.offsetHeight, len = Math.max(3, sfx.textContent.length);
        // en el lado libre de la figura y en la franja entre los globos y las cabezas de las secundarias
        const hasFocus = (fig.dataset.hf || '1') !== '1.000';
        const free = hasFocus ? Math.max(0.3, (fx >= 0.5 ? fx : 1 - fx) - 0.08) : 0.8;
        const sin = Math.abs(Math.sin((+sfx.dataset.rot || 0) * Math.PI / 180));
        const k = 1.05 + len * 0.74 * sin; // alto de la caja girada por unidad de tamaño
        // franja alta: entre los globos y la cabeza más alta; si no cabe, franja baja (torso y suelo)
        const heads = Math.min(+fig.dataset.hf || 1, +fig.dataset.ho || 1, +fig.dataset.hb || 0.86) * ah;
        const base = clamp(Math.min(w * 0.14, (w * 0.5) / (len * 0.74), (w * free) / (len * 0.74)), 15, 96);
        const topBand = heads - ov - 8;
        let sz = base, top;
        if (base * k <= topBand || (topBand / k >= Math.max(20, base * 0.7))) {
          sz = Math.min(base, topBand / k);
          const boxH = sz * k, lift = (boxH - sz * 1.05) / 2;
          const jitter = clamp(((+sfx.dataset.top || 40) - 30) / 30, 0, 1) * Math.min(Math.max(0, topBand - boxH), ah * 0.12);
          top = ov + 6 + lift + jitter;
        } else {
          sz = Math.min(base, ah * 0.3 / k);
          const boxH = sz * k, lift = (boxH - sz * 1.05) / 2;
          top = Math.max(ov + 6 + lift, ah * 0.84 - boxH + lift);
        }
        sfx.style.setProperty('--sz', sz.toFixed(0) + 'px');
        sfx.style.top = Math.max(4, Math.min(top, ah - sz * 1.1)).toFixed(0) + 'px';
      }
    }
  }

  // ------------------------------------------------ portada del capítulo
  function titleCard(f) {
    const n = f.n, a = f.arc;
    const tc = el('section', { class: 'tc' });
    const tk = TITLE_ART[n];
    if (tk && artSrc(tk)) tc.append(el('img', { class: 'bg', src: artSrc(tk), alt: '' }));
    else if (n === LAST_CH) { const cv = el('canvas', { 'aria-hidden': 'true' }); tc.append(lazyCanvas(cv, c => Art.paintEye(c, 0.35, { accent: ARC_COLORS[11][0], cy: 0.3, figY: 0.5 }))); }
    else {
      const m = Object.assign({}, metaFor(n, 'p1.1', f.c.pages[0].panels[0]));
      m.shot = 'splash';
      const cv = el('canvas', { 'aria-hidden': 'true' });
      tc.append(lazyCanvas(cv, c => Art.paintPanel(c, m, { seed: 'tc' + n, accent: ARC_COLORS[f.ai][0], chapter: n, dimmed: wsFor(n).dimmed, ws: wsFor(n), focusX: 0.62, ritual: n === 1 })));
    }
    const panels = f.c.pages.reduce((s, p) => s + p.panels.length, 0);
    tc.append(el('div', { class: 'tc-in' },
      el('div', { class: 'arcl' }, 'Arco ', el('b', {}, ROMAN[f.ai]), ' · ' + a.title),
      el('span', { class: 'chn', 'aria-hidden': 'true' }, String(n)),
      el('h1', {}, el('span', { class: 'sr' }, 'Capítulo ' + n + ': '), chTitle(n)),
      chProt(n) ? el('div', { class: 'pro' }, 'Hilo conductor: ' + chProt(n)) : null,
      el('div', { class: 'tcrow' }, el('span', {}, f.c.pages.length + ' páginas'), el('span', {}, panels + ' viñetas'), el('span', { style: { display: 'inline-flex', alignItems: 'center', gap: '10px' } }, 'Llaves', keysEl(brokenBefore(n).length)))),
      el('span', { class: 'cue', 'aria-hidden': 'true' }, 'Desliza'));
    return tc;
  }

  // ------------------------------------------------ final del capítulo
  function sigil(k) {
    const id = 'kc' + k.n;
    const crack = 'M75 4 L69 38 L83 60 L64 86 L80 112 L71 146';
    const svg = `<svg class="sig" viewBox="0 0 150 150" aria-hidden="true">
      <defs><clipPath id="${id}a"><path d="M0 0 L75 4 L69 38 L83 60 L64 86 L80 112 L71 146 L0 150 Z"/></clipPath>
      <clipPath id="${id}b"><path d="M150 0 L75 4 L69 38 L83 60 L64 86 L80 112 L71 146 L150 150 Z"/></clipPath></defs>
      ${['a', 'b'].map(s => `<g class="half-${s}" clip-path="url(#${id}${s})"><circle class="ring" cx="75" cy="75" r="66"/><circle class="ring" cx="75" cy="75" r="58" stroke-dasharray="2 5"/>
        <g class="glyph"><circle cx="75" cy="50" r="15"/><circle cx="75" cy="50" r="5"/><path d="M75 65 V118 M75 100 H88 M75 110 H84"/></g>
        <text x="75" y="136" text-anchor="middle" fill="currentColor" style="font:700 10px var(--mono);letter-spacing:.2em">${ROMAN[k.n - 1]}</text></g>`).join('')}
      <path class="crack" d="${crack}"/></svg>`;
    return el('div', { html: svg }).firstElementChild;
  }
  function fallenCard(t, n) {
    const c = codexOf(t);
    const il = ILLUS[t];
    let pic;
    if (il && artSrc(il.portrait)) pic = el('img', { src: artSrc(il.portrait), alt: '' });
    else pic = lazyCanvas(el('canvas', { 'aria-hidden': 'true' }), cv => Art.paintPortrait(cv, t, { accent: ARC_COLORS[BYNUM.get(n).ai][1], dim: true }));
    return el('div', { class: 'fcard' }, pic, el('div', {},
      el('span', { class: 'tag' }, (GODS.has(t) ? 'General Divino' : 'Comandante humano') + ' · cap. ' + n),
      el('b', {}, NAMES[t]),
      c.epitafio ? el('p', { class: 'ep' }, c.epitafio) : null));
  }
  function endCard(f) {
    const n = f.n;
    const i = FLAT.findIndex(x => x.n === n), next = FLAT[i + 1];
    const ec = el('section', { class: 'ec', id: 'fin' });
    ec.append(el('div', { class: 'fin' }, el('small', {}, 'Arco ' + ROMAN[f.ai] + ' · ' + f.arc.title), n === LAST_CH ? 'Fin de la guerra' : 'Fin del capítulo ' + n));
    if (FALLEN[n]) {
      const box = el('div', { class: 'fallen' }, el('div', { class: 'lbl' }, FALLEN[n].length > 1 ? 'Caídos en este capítulo' : 'Caído en este capítulo'));
      FALLEN[n].forEach(t => box.append(fallenCard(t, n)));
      ec.append(box);
    }
    const k = LLAVES.find(x => x.ch === n);
    let kbox = null;
    if (k) {
      kbox = el('div', { class: 'llave' }, sigil(k), el('div', { class: 'k' }, 'Llave ' + k.n + ' de 10'), el('h3', {}, k.name), el('div', { class: 'rota' }, 'ROTA'), el('p', {}, k.fx));
      ec.append(kbox);
    } else if (FALLEN[n] && FALLEN[n].some(t => GODS.has(t))) {
      ec.append(el('div', { class: 'llave' }, el('div', { class: 'k' }, 'Ninguna Llave se rompe'), el('p', {}, 'Un General Divino ha caído y el sello sigue intacto. No todas las muertes abren la prisión.')));
    }
    const closing = String(f.c.closingText || '').replace(/\s*Contin[uú]a en[^*]*/i, '').replace(/Arco (\d+)/g, (m, d) => 'Arco ' + (ROMAN[d - 1] || d)).replace(/^\*\s*\*$/, '').trim();
    if (plain(closing)) ec.append(el('div', { class: 'closing', html: md(closing.endsWith('*') || !closing.startsWith('*') ? closing : closing + '*') }));
    const nav = el('div', { class: 'nav' });
    if (next) nav.append(el('a', { class: 'btn primary next', href: '#/c/' + next.n }, el('span', {}, el('small', {}, 'Siguiente · Cap. ' + next.n), el('b', {}, chTitle(next.n))), icon('next')));
    nav.append(el('a', { class: 'btn', href: '#/indice' }, 'Índice'), el('a', { class: 'btn', href: '#/codice' }, 'Códice'), el('a', { class: 'btn', href: '#/mapa' }, 'Mapa'));
    ec.append(nav);
    // al llegar al final: capítulo leído y la Llave se rompe en pantalla
    if ('IntersectionObserver' in window) {
      const io = new IntersectionObserver(es => {
        for (const e of es) {
          if (!e.isIntersecting) continue;
          if (e.target === ec) { if (!READ.has(n)) { READ.add(n); saveRead(); } }
          else if (e.target === kbox) { kbox.classList.add('go'); document.documentElement.style.setProperty('--void-tint', LLAVES.filter(x => x.ch <= n).length / 10); }
          io.unobserve(e.target);
        }
      }, { threshold: 0.35 });
      io.observe(ec); if (kbox) io.observe(kbox);
      onDispose(() => io.disconnect());
      ec._io = io;
    } else { READ.add(n); saveRead(); if (kbox) kbox.classList.add('go'); }
    return ec;
  }

  // ================================================================ códice
  let codexTab = 'humanos', revealAll = false;
  // Comandantes y Generales se conocen desde el principio; los Hermanos y Apeiron solo al aparecer.
  const unlocked = t => revealAll || !(HERM.has(t) || t === 'apeiron') || (FIRST[t] ? FIRST[t].n <= reached() : READ.has(LAST_CH));
  function portraitEl(t, big) {
    const il = ILLUS[t];
    if (il && artSrc(il.portrait)) return el('img', { src: artSrc(il.portrait), alt: NAMES[t], loading: 'lazy' });
    const cv = el('canvas', { 'aria-hidden': 'true' });
    const acc = ARC_COLORS[FIRST[t] ? BYNUM.get(FIRST[t].n).ai : 11][0];
    if (t === 'apeiron') return lazyCanvas(cv, c => Art.paintEye(c, 0.8, { accent: acc }));
    return lazyCanvas(cv, c => Art.paintPortrait(c, t, { accent: ARC_COLORS[FIRST[t] ? BYNUM.get(FIRST[t].n).ai : 11][1] }));
  }
  function viewCodex() {
    setArc(curArc, brokenRead().length / 10);
    const groups = { humanos: HUMANOS, dioses: DIOSES, otros: [...SECUNDARIOS, ...HERMANOS, 'apeiron'] };
    const grid = el('div', { class: 'cards' });
    const tabs = el('div', { class: 'tabs', role: 'toolbar', 'aria-label': 'Grupo' });
    const render = () => {
      grid.innerHTML = '';
      $$('.tab', tabs).forEach(b => b.setAttribute('aria-pressed', String(b.dataset.k === codexTab)));
      for (const t of groups[codexTab]) {
        const c = codexOf(t), open = unlocked(t);
        const hidden = !open && (HERM.has(t) || t === 'apeiron');
        const fell = FALL_CH[t] && (revealAll || READ.has(FALL_CH[t]));
        const pic = el('div', { class: 'pic' });
        if (open) pic.append(portraitEl(t));
        else pic.append(lazyCanvas(el('canvas', { 'aria-hidden': 'true' }), cv => { const g = cv.getContext('2d'); g.fillStyle = '#0d0c0b'; g.fillRect(0, 0, cv.width, cv.height); if (!hidden) Art.bust(g, t, cv.width, cv.height, { ink: '#000', paper: '#f3efe4', accent: '#555' }, Art.makeRng(t), { color: '#1a1816', side: 'center', big: true }); }));
        if (fell) pic.append(el('span', { class: 'ribbon' }, 'CAÍDO'));
        const eyebrow = HERM.has(t) ? 'Hermano primordial' : t === 'apeiron' ? 'Origen' : GODS.has(t) ? (c.cultura || 'General Divino') : (c.cultura || 'Comandante humano');
        grid.append(el('button', { class: 'cc' + (open ? '' : ' locked'), onclick: () => open ? openProfile(t) : toast(FIRST[t] ? 'Se desbloquea al leer el capítulo ' + FIRST[t].n : 'Aún no aparece en la obra') },
          pic, el('div', { class: 'bd' }, el('span', { class: 'e' }, open ? eyebrow : 'Sin desbloquear'), el('b', {}, hidden ? '???' : NAMES[t]), el('span', { class: 'ep' }, open ? (c.epiteto || '') : (FIRST[t] ? 'Aparece en el capítulo ' + FIRST[t].n : '—')))));
      }
    };
    for (const [k, label] of [['humanos', 'Comandantes · 20'], ['dioses', 'Generales Divinos · 20'], ['otros', 'Otros · 16']]) tabs.append(el('button', { class: 'tab', 'data-k': k, onclick: () => { codexTab = k; render(); } }, label));
    tabs.append(el('span', { class: 'sp' }));
    const cb = el('input', { type: 'checkbox' }); cb.checked = revealAll;
    cb.addEventListener('change', () => { revealAll = cb.checked; render(); });
    tabs.append(el('label', { class: 'chk' }, cb, 'Revelar todo (spoilers)'));
    const w = el('div', { class: 'wrap' }, el('div', { class: 'eyebrow' }, 'Códice'), el('h1', {}, 'Quién pelea esta guerra'), el('p', { class: 'lede' }, 'Cada ficha se desbloquea cuando el personaje aparece en un capítulo que ya abriste. Las caídas solo se revelan después de leerlas.'), tabs, grid);
    app().append(el('div', { class: 'view page-view' }, header({ back: '#/', title: 'Códice', sub: 'La Guerra del Dios Creador' }), w));
    render();
  }

  function openProfile(t) {
    const c = codexOf(t);
    const fell = FALL_CH[t] && (revealAll || READ.has(FALL_CH[t]));
    const pic = el('div', { class: 'pic' }, portraitEl(t, true));
    const dl = el('dl');
    const row = (k, v) => { if (v) dl.append(el('dt', {}, k), el('dd', {}, v)); };
    row('Cultura', c.cultura);
    row('Facción', c.faccion);
    if (c.rival && NAMES[c.rival]) dl.append(el('dt', {}, 'Rival'), el('dd', {}, el('a', { href: '#', onclick: e => { e.preventDefault(); if (unlocked(c.rival)) openProfile(c.rival); else toast('Todavía no aparece en tu lectura'); } }, NAMES[c.rival])));
    if (FIRST[t]) dl.append(el('dt', {}, 'Aparece'), el('dd', {}, el('a', { href: '#/c/' + FIRST[t].n }, 'Capítulo ' + FIRST[t].n + ' · ' + chTitle(FIRST[t].n))));
    const bd = el('div', { class: 'bd' },
      el('div', { class: 'eyebrow' }, HERM.has(t) ? 'Uno de los Doce Hermanos' : t === 'apeiron' ? 'El Dios Creador' : GODS.has(t) ? 'General Divino' : SECUNDARIOS.includes(t) ? 'Personaje' : 'Comandante humano'),
      el('h2', {}, NAMES[t]),
      c.epiteto ? el('div', { class: 'epi' }, c.epiteto) : null,
      dl,
      c.poder ? el('div', { class: 'pw' }, el('b', {}, c.poder), c.poder_desc ? el('p', {}, c.poder_desc) : null) : null,
      c.resumen ? el('p', { class: 'sum' }, c.resumen) : null,
      fell ? el('div', { class: 'grave' }, el('div', { class: 'tag' }, 'Cae en el capítulo ' + FALL_CH[t]), c.epitafio ? el('p', {}, c.epitafio) : null) : null);
    openSheet(el('div', { class: 'prof' }, pic, bd), NAMES[t]);
  }

  // ================================================================ hoja modal
  let sheetEl = null, sheetPrevFocus = null;
  function openSheet(content, label) {
    closeSheet();
    sheetPrevFocus = document.activeElement;
    const x = el('button', { class: 'iconbtn x', 'aria-label': 'Cerrar', onclick: closeSheet }, icon('x'));
    const panel = el('div', { class: 'panel', role: 'dialog', 'aria-modal': 'true', 'aria-label': label || 'Detalle', tabindex: '-1' }, x, content);
    sheetEl = el('div', { class: 'sheet', onclick: e => { if (e.target === sheetEl) closeSheet(); } }, panel);
    document.body.append(sheetEl);
    app().inert = true;
    requestAnimationFrame(() => { sheetEl && sheetEl.classList.add('on'); panel.focus(); });
    for (const c of $$('canvas', panel)) if (jobs.has(c)) schedule(c);
  }
  function closeSheet() {
    if (!sheetEl) return;
    const s = sheetEl; sheetEl = null;
    app().inert = false;
    s.classList.remove('on');
    setTimeout(() => s.remove(), 250);
    if (sheetPrevFocus && sheetPrevFocus.focus) try { sheetPrevFocus.focus(); } catch (e) { /* nada */ }
  }
  document.addEventListener('keydown', e => { if (e.key === 'Escape') closeSheet(); });

  function openSettings() {
    const LABELS = { theme: 'Tema', dir: 'Acotaciones', names: 'Nombres en los globos', motion: 'Animaciones', fs: 'Tamaño del texto' };
    const seg = (key, opts) => {
      const s = el('div', { class: 'seg', role: 'group', 'aria-label': LABELS[key] });
      for (const [v, label] of opts) s.append(el('button', { 'aria-pressed': String(S[key] === v), onclick: () => { S[key] = v; store.set('settings', S); applySettings(); $$('button', s).forEach((b, i) => b.setAttribute('aria-pressed', String(opts[i][0] === v))); if (key === 'fs' || key === 'dir' || key === 'names') { const st = $('#strip'); if (st) { fitAll(st); } } if (key === 'theme') themeChanged(); } }, label));
      return s;
    };
    const body = el('div', { class: 'set' },
      el('h2', {}, 'Ajustes de lectura'),
      el('div', { class: 'row' }, el('span', {}, 'Tema'), seg('theme', [['auto', 'Auto'], ['light', 'Claro'], ['dark', 'Oscuro']])),
      el('div', { class: 'row' }, el('span', {}, 'Acotaciones', el('small', {}, 'La descripción de cada viñeta bajo la imagen')), seg('dir', [[true, 'Sí'], [false, 'No']])),
      el('div', { class: 'row' }, el('span', {}, 'Nombres en los globos'), seg('names', [[true, 'Sí'], [false, 'No']])),
      el('div', { class: 'row' }, el('span', {}, 'Animaciones'), seg('motion', [[true, 'Sí'], [false, 'No']])),
      el('div', { class: 'row' }, el('span', {}, 'Tamaño del texto'), seg('fs', [[0.92, 'A−'], [1, 'A'], [1.12, 'A+'], [1.25, 'A++']])),
      el('div', { class: 'row' }, el('span', {}, 'Progreso', el('small', {}, READ.size + ' de ' + FLAT.length + ' capítulos leídos')), el('button', { class: 'btn', onclick: e => { const b = e.currentTarget; if (b.dataset.armed) { READ.clear(); saveRead(); store.set('last', null); closeSheet(); route(); toast('Progreso reiniciado'); } else { b.dataset.armed = '1'; b.textContent = '¿Seguro? Toca otra vez'; setTimeout(() => { if (b.isConnected) { delete b.dataset.armed; b.textContent = 'Reiniciar'; } }, 3500); } } }, 'Reiniciar')));
    openSheet(body, 'Ajustes');
  }

  // ================================================================ mapa
  function viewMap() {
    setArc(curArc, brokenRead().length / 10);
    const box = el('div', { class: 'mapbox' });
    const cv = el('canvas', { 'aria-hidden': 'true' });
    box.append(cv);
    const info = el('div', { class: 'mapinfo', 'aria-live': 'polite' }, el('b', {}, 'Pangea Nova'), el('p', {}, 'Toca un número para ir a ese capítulo, o un punto del mapa para ver el frente.'));
    const R = reached();
    const geo = (a, rr) => ({ x: 50 + Math.cos(a * Math.PI / 180) * rr * 100, y: 50 + Math.sin(a * Math.PI / 180) * rr * 100 });
    const fortCh = [1, 2, 3, 8];
    for (const f of FLAT) {
      const fr = CH_FRONT[f.n];
      let p;
      if (fr === 0) { const i = fortCh.indexOf(f.n); p = geo(-90 + i * 90 + 45, 0.075); }
      else if (fr === -1) p = { x: 50, y: 50 };
      else { const F = FRONTS[fr]; p = geo(F.a, DIVINE_CH.has(f.n) ? 0.43 : F.inner ? 0.22 : 0.3); }
      if (fr === -1 && !READ.has(18)) continue;
      const b = el('button', { class: 'mk' + (READ.has(f.n) ? '' : ' unread'), style: { left: p.x + '%', top: p.y + '%' }, 'aria-label': 'Capítulo ' + f.n + ': ' + chTitle(f.n), onclick: () => {
        info.innerHTML = '';
        const F = fr > 0 ? FRONTS[fr] : null;
        info.append(el('span', { class: 'eyebrow' }, 'Capítulo ' + f.n + ' · Arco ' + ROMAN[f.ai]), el('br'), el('b', {}, chTitle(f.n)),
          el('p', {}, fr === 0 ? 'Fortaleza Cero, el centro exacto del Exterior.' : fr === -1 ? 'Instante Cero: la prisión que el mapa no puede dibujar.' : F.h + ' frente a ' + F.d + '.'),
          el('p', {}, el('a', { class: 'btn primary', href: '#/c/' + f.n, style: { marginTop: '10px' } }, 'Leer', icon('next'))));
      } }, String(f.n));
      box.append(b);
    }
    const paint = () => {
      const r = box.getBoundingClientRect();
      const k = Math.min(DPR(), 1800 / r.width);
      cv.width = Math.round(r.width * k); cv.height = Math.round(r.height * k);
      paintMap(cv, R);
    };
    cv.addEventListener('click', e => {
      const r = cv.getBoundingClientRect();
      const x = (e.clientX - r.left) / r.width - 0.5, y = (e.clientY - r.top) / r.height - 0.5;
      const d = Math.hypot(x, y), a = Math.atan2(y, x) * 180 / Math.PI;
      if (d < 0.1) { info.innerHTML = ''; info.append(el('b', {}, 'Fortaleza Cero'), el('p', {}, 'Un anillo de piedra antigua en el centro del Exterior. Aquí el ritual prohibido devolvió a la vida a los veinte.')); return; }
      let best = null, bd = 999;
      for (let i = 1; i <= 20; i++) { const dd = Math.abs(((FRONTS[i].a - a + 540) % 360) - 180); if (dd < bd) { bd = dd; best = i; } }
      const F = FRONTS[best], kk = LLAVES.find(q => q.front === best);
      const godFell = FALL_CH[F.dt] && READ.has(FALL_CH[F.dt]);
      info.innerHTML = '';
      info.append(el('span', { class: 'eyebrow' }, 'Frente ' + best), el('br'), el('b', {}, F.h + ' ⟷ ' + F.d),
        el('p', {}, NAMES[F.ht] + ' contra ' + NAMES[F.dt] + (godFell ? ' — ' + NAMES[F.dt] + ' ha caído.' : '.')),
        kk && READ.has(kk.ch) ? el('p', {}, 'Aquí estaba anclada la Llave ' + kk.n + ' — ' + kk.name + '. Rota.') : null);
    });
    const legend = el('div', { class: 'maplegend' },
      el('span', {}, el('i', { style: { background: 'var(--fg)', borderRadius: '50%' } }), 'Capítulo leído'),
      el('span', {}, el('i', { style: { border: '1.5px solid var(--fg)', borderRadius: '50%' } }), 'Por leer'),
      el('span', {}, el('i', { style: { background: 'var(--acc)', transform: 'rotate(45deg) scale(.8)' } }), 'Llave rota'),
      el('span', {}, el('i', { style: { border: '1.5px solid var(--muted)', transform: 'rotate(45deg) scale(.8)' } }), 'Llave sellada (ubicación oculta)'));
    const kl = el('div', { class: 'klist' });
    for (const k of LLAVES) {
      const open = READ.has(k.ch);
      kl.append(el('div', { class: 'kitem ' + (open ? 'broken' : 'sealed') }, el('span', { class: 'kn' }, ROMAN[k.n - 1]), el('b', {}, open ? k.name : 'Llave sellada'), el('p', {}, open ? k.fx : 'Nadie sabe todavía qué General Divino la sostiene.')));
    }
    const w = el('div', { class: 'wrap' }, el('div', { class: 'eyebrow' }, 'Atlas'), el('h1', {}, 'Pangea Nova'), el('p', { class: 'lede' }, 'El Exterior de los humanos, el Velo del Edén y la Cúspide suspendida de los dioses. Cada Llave que lees romperse cambia este mapa.'), box, legend, info, el('h2', { style: { font: '800 26px/1.2 var(--serif)', margin: '44px 0 0' } }, 'Las diez Llaves'), kl);
    app().append(el('div', { class: 'view page-view' }, header({ back: '#/', title: 'Mapa', sub: 'Pangea Nova' }), w));
    requestAnimationFrame(paint);
    let mw = window.innerWidth;
    listen(window, 'resize', debounce(() => { if (window.innerWidth !== mw) { mw = window.innerWidth; paint(); } }, 200));
  }

  function paintMap(cv, R) {
    const g = cv.getContext('2d'), W = cv.width, H = cv.height, cx = W / 2, cy = H / 2, S0 = W;
    const dark = isDark();
    const bg = dark ? '#0f0e0d' : '#efeadf', ink = dark ? '#e9e3d5' : '#1a1815', faint = dark ? 'rgba(233,227,213,.14)' : 'rgba(26,24,21,.14)';
    const acc = getComputedStyle(document.documentElement).getPropertyValue('--acc').trim() || '#a3242a';
    const rng = Art.makeRng('pangea');
    const frag = READ.has(7); // Llave 1: los continentes se desplazan
    g.fillStyle = bg; g.fillRect(0, 0, W, H);
    // retícula de carta náutica
    g.strokeStyle = faint; g.lineWidth = 1;
    for (let k = 1; k <= 6; k++) { g.beginPath(); g.arc(cx, cy, S0 * 0.08 * k, 0, Math.PI * 2); g.stroke(); }
    for (let a = 0; a < 360; a += 15) { g.beginPath(); g.moveTo(cx, cy); g.lineTo(cx + Math.cos(a * Math.PI / 180) * S0 * 0.5, cy + Math.sin(a * Math.PI / 180) * S0 * 0.5); g.stroke(); }
    // el Exterior: masa continental por sectores
    const land = (a0, a1, r0, r1, off) => {
      g.beginPath();
      const steps = 120;
      for (let i = 0; i <= steps; i++) { const a = (a0 + (a1 - a0) * i / steps) * Math.PI / 180; const rr = r1 * (0.9 + 0.045 * Math.sin(a * 5 + 0.7) + 0.03 * Math.sin(a * 11 + 1.3) + 0.012 * Math.sin(a * 29)); g.lineTo(cx + off.x + Math.cos(a) * rr, cy + off.y + Math.sin(a) * rr); }
      for (let i = steps; i >= 0; i--) { const a = (a0 + (a1 - a0) * i / steps) * Math.PI / 180; g.lineTo(cx + off.x + Math.cos(a) * r0, cy + off.y + Math.sin(a) * r0); }
      g.closePath();
    };
    const sectors = [[-135, -45], [-45, 45], [45, 117], [117, 153], [153, 225]];
    sectors.forEach((s, i) => {
      const off = frag ? { x: Math.cos((s[0] + s[1]) / 2 * Math.PI / 180) * S0 * 0.012 * (1 + i % 2), y: Math.sin((s[0] + s[1]) / 2 * Math.PI / 180) * S0 * 0.012 * (1 + i % 2) } : { x: 0, y: 0 };
      land(s[0] + (frag ? 1.5 : 0.3), s[1] - (frag ? 1.5 : 0.3), S0 * 0.045, S0 * 0.365, off);
      g.fillStyle = dark ? '#211e1b' : '#dcd5c5'; g.fill();
      g.save(); g.clip();
      g.fillStyle = dark ? 'rgba(233,227,213,.09)' : 'rgba(26,24,21,.1)';
      for (let y = 0; y < H; y += 6) for (let x = (y / 6) % 2 ? 3 : 0; x < W; x += 6) { g.beginPath(); g.arc(x, y, 1.1 * W / 900, 0, Math.PI * 2); g.fill(); }
      g.restore();
      g.strokeStyle = ink; g.lineWidth = Math.max(1, W / 700); g.stroke();
    });
    if (frag) { g.strokeStyle = acc; g.lineWidth = Math.max(1, W / 900); for (let i = 0; i < 9; i++) { const a = rng.range(0, Math.PI * 2); let x = cx + Math.cos(a) * S0 * 0.1, y = cy + Math.sin(a) * S0 * 0.1; g.beginPath(); g.moveTo(x, y); for (let s = 0; s < 8; s++) { x += Math.cos(a + rng.range(-0.6, 0.6)) * S0 * 0.03; y += Math.sin(a + rng.range(-0.6, 0.6)) * S0 * 0.03; g.lineTo(x, y); } g.stroke(); } }
    // territorios humanos
    g.font = `600 ${Math.max(9, W / 80)}px ${getComputedStyle(document.body).getPropertyValue('--mono') || 'monospace'}`;
    for (let i = 1; i <= 20; i++) {
      const F = FRONTS[i], a = F.a * Math.PI / 180, rr = S0 * (F.inner ? 0.22 : 0.3);
      g.fillStyle = ink; g.beginPath(); g.arc(cx + Math.cos(a) * rr, cy + Math.sin(a) * rr, W / 260, 0, Math.PI * 2); g.fill();
    }
    // regiones
    g.textAlign = 'center'; g.textBaseline = 'middle';
    for (const rg of (W / DPR() >= 520 ? REGIONS : [])) {
      const a = rg.a * Math.PI / 180, rr = S0 * (rg.inner ? 0.14 : 0.245);
      g.font = `italic 800 ${Math.max(10, W / 58)}px 'Shippori Mincho B1', serif`;
      g.fillStyle = dark ? '#d8d1c3' : '#1f1d19';
      g.strokeStyle = dark ? '#211e1b' : '#dcd5c5'; g.lineWidth = Math.max(3, W / 160); g.lineJoin = 'round';
      const words = rg.name.split(' '), half = Math.ceil(words.length / 2);
      for (const [txt, dy] of [[words.slice(0, half).join(' '), -W / 90], [words.slice(half).join(' '), W / 90]]) {
        g.strokeText(txt, cx + Math.cos(a) * rr, cy + Math.sin(a) * rr + dy);
        g.fillText(txt, cx + Math.cos(a) * rr, cy + Math.sin(a) * rr + dy);
      }
    }
    // el Velo del Edén
    for (let k = 0; k < 3; k++) { g.strokeStyle = hexA(dark ? '#7fe0d0' : '#2f7a68', 0.5 - k * 0.14); g.lineWidth = W / 300 * (1 + k * 1.5); g.setLineDash([W / 120, W / 160]); g.lineDashOffset = k * 7; g.beginPath(); g.arc(cx, cy, S0 * 0.385, 0, Math.PI * 2); g.stroke(); }
    g.setLineDash([]);
    g.font = `700 ${Math.max(9, W / 85)}px monospace`; g.fillStyle = dark ? '#7fe0d0' : '#2f7a68';
    g.fillText('VELO DEL EDÉN', cx, cy - S0 * 0.385 - W / 70);
    // la Cúspide: territorios divinos suspendidos
    for (let i = 1; i <= 20; i++) {
      const F = FRONTS[i], a = F.a * Math.PI / 180, rr = S0 * 0.445;
      const x = cx + Math.cos(a) * rr, y = cy + Math.sin(a) * rr, s = W * 0.026;
      const fell = FALL_CH[F.dt] && READ.has(FALL_CH[F.dt]);
      g.save(); g.translate(x, y); g.rotate(a + Math.PI / 2);
      g.fillStyle = 'rgba(0,0,0,.25)'; g.beginPath(); g.ellipse(0, s * 0.9, s * 1.1, s * 0.35, 0, 0, Math.PI * 2); g.fill();
      g.beginPath(); g.moveTo(-s * 1.2, 0); g.lineTo(s * 1.2, 0); g.lineTo(s * 0.5, s * 0.8); g.lineTo(-s * 0.4, s * 0.9); g.closePath();
      g.fillStyle = fell ? (dark ? '#3a3531' : '#b9b2a4') : ink; g.fill();
      if (fell) { g.strokeStyle = acc; g.lineWidth = W / 500; g.beginPath(); g.moveTo(-s * 0.2, -s * 0.1); g.lineTo(s * 0.1, s * 0.4); g.lineTo(-s * 0.1, s * 0.8); g.stroke(); }
      g.restore();
      const kk = LLAVES.find(q => q.front === i);
      if (kk && READ.has(kk.ch)) {
        const kx = cx + Math.cos(a) * S0 * 0.41, ky = cy + Math.sin(a) * S0 * 0.41, ks = W / 70;
        g.save(); g.translate(kx, ky); g.rotate(Math.PI / 4); g.fillStyle = acc; g.fillRect(-ks / 2, -ks / 2, ks, ks); g.strokeStyle = bg; g.lineWidth = W / 500; g.beginPath(); g.moveTo(-ks * 0.7, 0); g.lineTo(ks * 0.7, ks * 0.1); g.stroke(); g.restore();
      }
    }
    g.font = `700 ${Math.max(9, W / 85)}px monospace`; g.fillStyle = dark ? 'rgba(233,227,213,.6)' : 'rgba(26,24,21,.6)';
    g.fillText('LA CÚSPIDE', cx, cy + S0 * 0.492 - W / 200);
    // Fortaleza Cero
    g.strokeStyle = ink; g.lineWidth = W / 350; g.beginPath(); g.arc(cx, cy, S0 * 0.035, 0, Math.PI * 2); g.stroke();
    for (let i = 0; i < 20; i++) { const a = i / 20 * Math.PI * 2; g.fillStyle = ink; g.beginPath(); g.arc(cx + Math.cos(a) * S0 * 0.035, cy + Math.sin(a) * S0 * 0.035, W / 450, 0, Math.PI * 2); g.fill(); }
    // Instante Cero: solo cuando la última Llave ya cayó en tu lectura
    if (READ.has(18)) {
      g.strokeStyle = acc; g.lineWidth = W / 600;
      g.beginPath(); for (let t = 0; t < 40; t += 0.1) { const rr = S0 * 0.002 * t; g.lineTo(cx + Math.cos(t) * rr, cy + Math.sin(t) * rr); } g.stroke();
    }
    g.textAlign = 'start';
    void R;
  }

  // ================================================================ rutas
  function route(keep) {
    reset();
    const parts = location.hash.replace(/^#\/?/, '').split('/');
    const top = () => { if (keep !== true) window.scrollTo(0, 0); };
    if (parts[0] === 'c' && BYNUM.has(+parts[1])) return viewReader(+parts[1], keep === true ? -1 : (+parts[2] || 0));
    top();
    if (parts[0] === 'indice') return viewIndex();
    if (parts[0] === 'codice') return viewCodex();
    if (parts[0] === 'mapa') return viewMap();
    return viewHome();
  }
  window.addEventListener('hashchange', () => route());
  applySettings();
  route();
})();
