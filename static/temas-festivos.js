/* ═══════════════════════════════════════════════════════════════════
   TEMAS DE TEMPORADA — lo que comparten las páginas (28-10-2026, MP-12)

   Qué tema va hoy, y qué se guarda en el navegador cuando alguien lo quita.
   Lo usan el motor (static/index.html) y la Pre-auditoría
   (static/preauditoria.html). Antes vivía solo dentro de index.html, y la
   Pre-auditoría no tenía tema: Yesid, el 28-10-2026, con la captura de esa
   página: «que halloween tambien se vea en esa pagina porque al momento no
   se ve».

   Cada página pinta el tema a su manera (el aviso de arriba, la lluvia, los
   colores), pero las dos deciden igual:
   · la fecha (getTemaFestivoHoy);
   · ?festivo=<tema> en la dirección, para ver un tema antes de tiempo
     (vista previa); ?festivo=off lo apaga y ?festivo=auto vuelve a la fecha;
   · lo guardado en el navegador (localStorage «_festivo_override»): un tema
     elegido en Usuarios › Tema festivo, 'off' («✕ Desactivar tema», apaga
     todos) u 'off:<tema>:<día>' («Quitar tema» del aviso, apaga solo ese
     tema en esa temporada).
   Lo guardado vale para las dos páginas: quitado en una, queda quitado en
   la otra.

   LA HOJA DEL DISFRAZ, SOLO LA DE LA TEMPORADA (03-12-2026). Las páginas
   traían enlazadas las dos hojas (tema-halloween.css, 46 KB, y
   tema-navidad.css, 96 KB), y el navegador las bajaba en cada visita, fuera
   cual fuera el tema. Ahora vienen en un molde (<template
   id="hojas-de-disfraz">), que el navegador no baja, y este archivo pone solo
   la del tema que va: al cargar, como si estuviera escrita en la página (así
   no hay un instante sin disfraz), y si después se escoge otro tema a mano
   (Usuarios › Tema festivo, ?festivo=…), en ese momento.

   Lo comprueban tests/test_frontend/test_el_tema_de_halloween_se_nota.py,
   test_el_tema_de_navidad_se_nota.py, test_temas_festivos_se_leen.py y
   test_la_preauditoria_se_disfraza.py.
   ═══════════════════════════════════════════════════════════════════ */

// Soporta días móviles (madre = 2º domingo mayo; padre = 3º domingo junio)
// y fijos (navidad, año nuevo, san valentín, independencia). Si ningún
// tema aplica, no cambia nada.
function _segundoDomingoMes(anio, mes0){
  // mes0: 0-indexado (enero=0). Devuelve Date del 2º domingo.
  var d = new Date(anio, mes0, 1);
  // primer domingo
  while(d.getDay() !== 0) d.setDate(d.getDate() + 1);
  d.setDate(d.getDate() + 7);
  return d;
}
function _tercerDomingoMes(anio, mes0){
  var d = new Date(anio, mes0, 1);
  while(d.getDay() !== 0) d.setDate(d.getDate() + 1);
  d.setDate(d.getDate() + 14);
  return d;
}
function _diasEntre(a, b){
  // Diferencia en días calendario (b - a), redondeada.
  return Math.round((b - a) / 86400000);
}
function getTemaFestivoHoy(){
  // Busca coincidencia de la fecha actual con las festividades del catálogo.
  // Los textos/colores están en TEMAS_FESTIVOS; acá solo la lógica de fecha.
  // VENTANA: cada festividad se activa desde N días antes hasta el día del
  // evento (inclusive). Así el equipo ve el tema toda la semana previa, no
  // solo el día exacto (feedback Yesid 17-jun: "pasó el día del padre y
  // nunca cambió" — porque el detector exigía el día exacto y un domingo
  // nadie entra al sistema).
  var hoy = new Date(); hoy.setHours(0,0,0,0);
  var anio = hoy.getFullYear();
  var mes = hoy.getMonth();     // 0-11
  var dia = hoy.getDate();

  // Helper: ¿hoy está en la ventana [evento - antesDias, evento]?
  function enVentana(fechaEvento, antesDias){
    fechaEvento.setHours(0,0,0,0);
    var d = _diasEntre(hoy, fechaEvento);  // >0 si el evento es futuro
    return d >= 0 && d <= antesDias;
  }

  // Día de la Madre Colombia: 2º domingo de mayo (móvil) — ventana 6 días
  if(mes === 4 && enVentana(_segundoDomingoMes(anio, 4), 6)) return TEMAS_FESTIVOS.madre;
  // Día del Padre Colombia: 3er domingo de junio (móvil) — ventana 6 días
  if(mes === 5 && enVentana(_tercerDomingoMes(anio, 5), 6)) return TEMAS_FESTIVOS.padre;
  // Navidad: 1 de noviembre → 31 de diciembre. 27-10-2026 (MP-12): Yesid
  // pidió que al acabarse octubre «automáticamente se coloque un tema bien
  // navideño» (antes iba solo del 18 al 25 de diciembre). 28-10-2026: «que
  // el tema de navidad se coloque desde el 1 de noviembre hasta el 31 de
  // diciembre» (iba hasta el 25).
  if(mes === 10 || mes === 11) return TEMAS_FESTIVOS.navidad;
  // Año Nuevo: 1 → 2 de enero (28-10-2026: antes iba del 26 de diciembre).
  if(mes === 0 && dia <= 2) return TEMAS_FESTIVOS.anio_nuevo;
  // San Valentín: 10→14 feb
  if(mes === 1 && dia >= 10 && dia <= 14) return TEMAS_FESTIVOS.valentin;
  // Día del Trabajador: 28 abr → 1 mayo
  if((mes === 3 && dia >= 28) || (mes === 4 && dia === 1)) return TEMAS_FESTIVOS.trabajador;
  // Independencia Colombia: 15→20 julio
  if(mes === 6 && dia >= 15 && dia <= 20) return TEMAS_FESTIVOS.independencia;
  // Batalla de Boyacá: 7 agosto
  if(mes === 7 && (dia === 6 || dia === 7)) return TEMAS_FESTIVOS.boyaca;
  // Día de los Niños / Halloween: 25→31 octubre
  if(mes === 9 && dia >= 25 && dia <= 31) return TEMAS_FESTIVOS.halloween;
  return null;
}
// Catálogo de temas festivos — permite preview y fácil mantenimiento.
// Claves usadas también en el query ?festivo=<clave> para probar.
var TEMAS_FESTIVOS = {
  madre:        {emoji:'💐', icono:'💐', color:'#ec4899', fuerte:'#be185d', bg:'#fdf2f8',
                 particulas:['💐','🌷','🌸','💖','🌹'],
                 titulo:'¡Feliz Día de la Madre!',
                 mensaje:'💐 SINAC SC desea un feliz Día de la Madre a todas las mamás del equipo HUS. Gracias por todo lo que hacen.'},
  padre:        {emoji:'👔', icono:'👔', color:'#0369a1', bg:'#eff6ff',
                 particulas:['👔','👨‍👧','⚽','🎣','🏆'],
                 titulo:'¡Feliz Día del Padre!',
                 mensaje:'👔 SINAC SC desea un feliz Día del Padre a todos los papás del equipo HUS.'},
  // 27-10-2026: Navidad también trae disfraz (static/tema-navidad.css), con
  // el mismo cambio completo de Halloween: noche de pino, guirnalda de
  // luces, estrella, copos y botones rojos. Va del 1-11 al 31-12.
  navidad:      {emoji:'🎄', icono:'🎄', color:'#dc2626', bg:'#fef2f2',
                 skin:'navidad',
                 particulas:['🎄','❄️','🎁','⭐','🔔'],
                 // La lluvia con disfraz: dibujos de color de la hoja.
                 dibujos:['copo','estrella','regalo','baston','esfera'],
                 titulo:'¡Feliz Navidad!',
                 corto:'¡Feliz temporada navideña!',
                 mensaje:'🎄 SINAC SC les desea una feliz Navidad: que esta temporada les traiga paz, unión familiar y el descanso que su trabajo merece.'},
  anio_nuevo:   {emoji:'🎆', icono:'🎆', color:'#7c3aed', bg:'#f5f3ff',
                 particulas:['🎆','🎇','🥂','✨','🎉'],
                 titulo:'¡Feliz Año Nuevo!',
                 mensaje:'🎆 SINAC SC les desea un año lleno de éxitos y recuperaciones exitosas.'},
  valentin:     {emoji:'❤️', icono:'❤️', color:'#e11d48', bg:'#fff1f2',
                 particulas:['❤️','💕','💘','🌹','💝'],
                 titulo:'¡Feliz Día del Amor y la Amistad!',
                 mensaje:'❤️ SINAC SC les desea un día lleno de amor y amistad.'},
  trabajador:   {emoji:'🛠️', icono:'🛠️', color:'#ea580c', fuerte:'#c2410c', bg:'#fff7ed',
                 particulas:['🛠️','⚙️','👷','💪','🔧'],
                 titulo:'¡Feliz Día del Trabajador!',
                 mensaje:'🛠️ SINAC SC reconoce el trabajo y compromiso del equipo HUS.'},
  independencia:{emoji:'🇨🇴', icono:'🇨🇴', color:'#eab308', fuerte:'#a16207', bg:'#fefce8',
                 particulas:['🇨🇴','🎺','⭐','🟡','🔵'],
                 titulo:'¡Feliz 20 de Julio!',
                 mensaje:'🇨🇴 SINAC SC celebra con ustedes el Día de la Independencia.'},
  boyaca:       {emoji:'🎖️', icono:'🎖️', color:'#1d4ed8', bg:'#eff6ff',
                 particulas:['🎖️','⚔️','🇨🇴','🐎','🏅'],
                 titulo:'Batalla de Boyacá',
                 mensaje:'🎖️ En memoria de la gesta libertaria de 1819.'},
  // 27-10-2026: Halloween trae «disfraz» (skin): static/tema-halloween.css
  // le cambia los colores a todo el motor. Yesid: «si se nota el tema solo
  // que no es algo muy visible y no genera nada de cambios es como que solo
  // sale una calbaza y ya». En Colombia el 31 es Halloween y Día de los Niños.
  halloween:    {emoji:'🎃', icono:'🎃', color:'#ea580c', fuerte:'#c2410c', bg:'#fff7ed',
                 skin:'halloween',
                 particulas:['🎃','👻','🍬','🦇','🕷️'],
                 // Con el disfraz, la lluvia sale con estos dibujos de color
                 // (static/tema-halloween.css) y no con los emojis en gris.
                 dibujos:['calabaza','fantasma','dulce','murcielago','arana'],
                 titulo:'¡Feliz Halloween!',
                 // Lo que dice el saludo de Analizar mientras el aviso de
                 // arriba ya trae el mensaje completo (no repetirlo).
                 corto:'¡Feliz Halloween y feliz Día de los Niños!',
                 mensaje:'🎃 SINAC SC les desea un feliz Halloween y un mágico Día de los Niños a los peques del equipo.'},
  // Tema demo neutro para mostrar siempre en capacitación o demos
  lanzamiento:  {emoji:'🚀', icono:'🚀', color:'#0ea5e9', fuerte:'#0369a1', bg:'#f0f9ff',
                 particulas:['🚀','⭐','✨','💡','🛰️'],
                 titulo:'¡Bienvenido a IA GLOSAS SINAC SC!',
                 mensaje:'🚀 Sistema inteligente de defensa de glosas · Desarrollado por SINAC SC SAS'},
};

// La clave del catálogo de un tema ('navidad', 'halloween'…), o ''.
function _claveDelTema(tema){
  var clave = '';
  Object.keys(TEMAS_FESTIVOS).forEach(function(k){ if(TEMAS_FESTIVOS[k] === tema) clave = k; });
  return clave;
}

// Cuántos días queda quitado un tema con «Quitar tema» (si sigue siendo su
// temporada). 27-10-2026: eran 15 («ninguna temporada dura más de 8») y
// pasaron a 60 cuando la Navidad llegó a 55 días. 28-10-2026: la Navidad
// dura ahora 61 días (1-11 al 31-12): quitada el 1 de noviembre, el 31 de
// diciembre ya iban 60, justo en el borde. Con 90 sobra para la temporada
// más larga, y la misma temporada no se repite antes de un año. Lo mide
// test_el_tema_de_navidad_se_nota.py recorriendo todos los días del año.
var _DIAS_QUE_DURA_LO_QUITADO = 90;

// Decide qué tema va, sin tocar la pantalla. `forzado` es lo que trae la
// dirección (?festivo=…) y `guardado`, lo que quedó en este navegador
// («_festivo_override»). Devuelve el tema (o null) y qué guardar.
// 27-10-2026: 'off' se GUARDA y gana a la fecha. Antes «✕ Desactivar tema»
// borraba lo guardado y volvía a mirar la fecha: del 25 al 31 de octubre el
// tema se volvía a poner solo y no había cómo quitarlo. '' (o 'auto') es
// «Auto»: lo decide la fecha.
function _elegirTemaFestivo(forzado, guardado){
  forzado = (forzado || '').toLowerCase().trim();
  if(forzado === 'none') forzado = 'off';
  if(forzado === 'off') return {tema: null, guardar: 'off'};
  if(forzado === 'auto') return {tema: getTemaFestivoHoy(), guardar: ''};
  if(forzado && TEMAS_FESTIVOS[forzado]) return {tema: TEMAS_FESTIVOS[forzado], guardar: forzado};
  if(guardado === 'off') return {tema: null, guardar: null};
  // 27-10-2026 (revisión): «Quitar tema» del aviso guarda
  // 'off:<tema>:<día en que se quitó>' y apaga solo ESE tema en ESA
  // temporada. Antes guardaba 'off' y, sin decirlo, apagaba también la
  // Navidad y todos los que siguen (y un gestor sin acceso a Usuarios no
  // podía volver a ponerlos). Cuando el tema del día es otro, o pasaron más
  // de _DIAS_QUE_DURA_LO_QUITADO días, sale solo y lo guardado se borra.
  // «✕ Desactivar tema» de Usuarios sigue apagándolos todos.
  var quitado = /^off:([a-z_]+):(\d{4})-(\d{2})-(\d{2})$/.exec(guardado || '');
  if(quitado){
    var hoy = getTemaFestivoHoy();
    var dia = new Date(+quitado[2], +quitado[3] - 1, +quitado[4]);
    var ahora = new Date(); ahora.setHours(0,0,0,0);
    var dias = _diasEntre(dia, ahora);
    if(hoy && hoy === TEMAS_FESTIVOS[quitado[1]] && dias >= 0 && dias <= _DIAS_QUE_DURA_LO_QUITADO) return {tema: null, guardar: null};
    return {tema: hoy, guardar: ''};
  }
  if(guardado && TEMAS_FESTIVOS[guardado]) return {tema: TEMAS_FESTIVOS[guardado], guardar: null};
  return {tema: getTemaFestivoHoy(), guardar: null};
}

// El tema que va en esta página: lee la dirección (?festivo=…) y lo
// guardado en el navegador, guarda lo que toque (una vista previa, 'off',
// o borra lo que ya no vale) y devuelve el tema, o null si no va ninguno.
function _temaFestivoDeLaPagina(){
  var guardado = '';
  try{ guardado = localStorage.getItem('_festivo_override') || ''; }catch(e){}
  // 30-10-2026: dentro de la página principal (static/embebida.js) va el
  // mismo tema que afuera. Yesid: «en analizar glosa se quita el tema de
  // halloween». Se decide con lo guardado y la fecha, igual que afuera, sin
  // mirar la dirección del marco y SIN guardar nada: lo guarda la de afuera.
  if(window.EMBEBIDA && window.EMBEBIDA.activa) return _elegirTemaFestivo('', guardado).tema;
  var params = new URLSearchParams(window.location.search || '');
  var eleccion = _elegirTemaFestivo(params.get('festivo'), guardado);
  if(eleccion.guardar !== null){
    try{
      if(eleccion.guardar) localStorage.setItem('_festivo_override', eleccion.guardar);
      else localStorage.removeItem('_festivo_override');
    }catch(e){}
  }
  return eleccion.tema;
}

// El tema que va, sin guardar nada: el mismo que decide _temaFestivoDeLaPagina.
// Lo usa la hoja del disfraz al cargar la página (03-12-2026); lo que toque
// guardar lo guarda después la página, con _temaFestivoDeLaPagina.
function _temaParaLaHoja(){
  var guardado = '';
  try{ guardado = localStorage.getItem('_festivo_override') || ''; }catch(e){}
  if(window.EMBEBIDA && window.EMBEBIDA.activa) return _elegirTemaFestivo('', guardado).tema;
  var params = new URLSearchParams(window.location.search || '');
  return _elegirTemaFestivo(params.get('festivo'), guardado).tema;
}

// El <link> de la hoja de un disfraz, sacado del molde de la página
// (<template id="hojas-de-disfraz">), o null si la página no trae molde.
function _moldeDeLaHoja(skin){
  var molde = document.getElementById('hojas-de-disfraz');
  if(!skin || !molde || !molde.content) return null;
  return molde.content.querySelector('link[data-skin="' + skin + '"]');
}

// Pone la hoja del disfraz si todavía no está. Una página sin molde trae sus
// hojas fijas: ahí no se hace nada.
function _asegurarHojaDelDisfraz(skin){
  if(!skin || document.querySelector('link[rel="stylesheet"][data-skin="' + skin + '"]')) return;
  var molde = _moldeDeLaHoja(skin);
  if(molde) document.head.appendChild(molde.cloneNode(true));
}

// Lo que guarda «Quitar tema» (el botón del aviso de arriba) para el tema
// que se está viendo. Devuelve qué hacer en la pantalla:
// · {vistaPrevia: false, tema: null}: era el tema de la fecha; queda quitado
//   en este navegador mientras dure su temporada ('off:<tema>:<día>').
// · {vistaPrevia: true, tema: <el de la fecha, o null>}: era una vista
//   previa (?festivo=… o el selector de Usuarios). Se borra lo guardado,
//   vuelve «Auto» y se pone el tema de la fecha.
// 28-10-2026 (revisión): antes se guardaba la temporada del tema mirado: la
// Navidad vista el 30 de octubre y quitada no salía en todo noviembre ni
// diciembre en ese navegador, y sin avisar.
function _quitarTemaGuardado(tema){
  var clave = _claveDelTema(tema);
  var deLaFecha = getTemaFestivoHoy();
  if(!clave || tema !== deLaFecha){
    try{ localStorage.removeItem('_festivo_override'); }catch(e){}
    return {vistaPrevia: true, tema: deLaFecha};
  }
  var hoy = new Date();
  var fecha = hoy.getFullYear() + '-' + ('0' + (hoy.getMonth() + 1)).slice(-2) + '-' + ('0' + hoy.getDate()).slice(-2);
  try{ localStorage.setItem('_festivo_override', 'off:' + clave + ':' + fecha); }catch(e){}
  return {vistaPrevia: false, tema: null};
}

// 27-10-2026: el «disfraz» del tema. Si el tema trae `skin`, <html> lleva
// data-skin="<skin>" y su hoja (static/tema-<skin>.css) cambia los colores
// de toda la página; si no trae, se quita. Los adornos van dentro de la
// cabecera, sin clics y escondidos para el lector de pantalla; los dibuja
// la hoja. El resultado (el papel) no se disfraza: lo cuida la misma hoja.
var _ADORNOS_DISFRAZ = {
  halloween: '<span class="dz-telarana dz-telarana-izq"></span>'
    + '<span class="dz-telarana dz-telarana-der"></span>'
    + '<span class="dz-murcielago dz-m1"></span>'
    + '<span class="dz-murcielago dz-m2"></span>'
    + '<span class="dz-murcielago dz-m3"></span>',
  // 27-10-2026: el cielo con la estrella y los copos (un pedazo más de la
  // fila de la cabecera), el brillo de la guirnalda y las ramas de pino.
  navidad: '<span class="dz-rama dz-rama-izq"></span>'
    + '<span class="dz-rama dz-rama-der"></span>'
    + '<span class="dz-luces dz-luces-a"></span>'
    + '<span class="dz-luces dz-luces-b"></span>'
    + '<span class="dz-cielo">'
    + '<span class="dz-copo dz-c1"></span>'
    + '<span class="dz-copo dz-c2"></span>'
    + '<span class="dz-copo dz-c3"></span>'
    + '<span class="dz-copo dz-c4"></span>'
    + '<span class="dz-copo dz-c5"></span>'
    + '</span>'
};
// Pone el disfraz (o lo quita, si `skin` es null): data-skin en <html> y los
// adornos de cada grupo. `grupos` dice dónde va cada uno, porque cada página
// tiene su cabecera: [id, dónde va, clase, adornos por disfraz].
function _ponerAdornosDelDisfraz(skin, grupos){
  var raiz = document.documentElement;
  _asegurarHojaDelDisfraz(skin);
  if(!skin){
    if(raiz && raiz.dataset) delete raiz.dataset.skin;
    grupos.forEach(function(g){ var v = document.getElementById(g[0]); if(v) v.remove(); });
    return;
  }
  raiz.dataset.skin = skin;
  grupos.forEach(function(g){
    var viejos = document.getElementById(g[0]);
    if(viejos && viejos.getAttribute('data-skin') === skin) return;
    if(viejos) viejos.remove();
    var lugar = document.querySelector(g[1]);
    if(!lugar || !g[3][skin]) return;
    var a = document.createElement('div');
    a.id = g[0];
    a.className = g[2];
    a.setAttribute('aria-hidden', 'true');
    a.setAttribute('data-skin', skin);
    a.innerHTML = g[3][skin];
    lugar.insertBefore(a, lugar.firstChild);
  });
}

// Al cargar: la hoja del tema que va. Escrita en la página mientras el
// navegador todavía la lee, cuenta como un <link> más: se pinta con ella
// desde el primer momento, sin el instante sin disfraz. Si este archivo
// llegara a cargarse tarde (async o defer), se pone con appendChild.
(function(){
  var tema = null;
  try{ tema = _temaParaLaHoja(); }catch(e){ return; }  // adorno: sin tema, la página va sin disfraz
  var skin = tema && tema.skin;
  var molde = _moldeDeLaHoja(skin);
  if(!molde) return;
  var yo = document.currentScript;
  if(document.readyState === 'loading' && yo && !yo.async && !yo.defer){
    document.write(molde.outerHTML);
  }else{
    _asegurarHojaDelDisfraz(skin);
  }
})();
