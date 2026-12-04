/* ═══════════════════════════════════════════════════════════════════
   LAS FOTOS DE LA ENTRADA (01-12-2026)

   Yesid, 01-12-2026, con cinco fotos de Navidad: «SE PODRIAN COLOCAR ESAS
   FOTOS AL INICIO DEL MOTOR DE GLOSAS». Después, con la captura del ingreso
   de Medifolios: «QUE QUEDE ALGO ASI COMO ESTA», «PERO EN LA DE NOSOTROS».

   En una temporada que trae fotos, el panel de la izquierda de la entrada
   las va pasando detrás de un velo azul, para que la letra se lea. Encima
   va un texto por foto, y abajo, las rayitas (una por foto, para saltar a
   cualquiera) y el botón de pausa. Fuera de temporada, la entrada queda
   como siempre.

   · Qué temporada trae fotos: FOTOS, aquí abajo. Hoy solo la Navidad, que
     va del 1-11 al 31-12 (lo decide static/temas-festivos.js).
   · Las fotos van por la fecha: salen aunque el tema esté quitado en ese
     navegador («Quitar tema» o «✕ Desactivar tema»). El día que las pidió,
     Yesid tenía el tema quitado (lo propuso Claude: PN-95).
   · Una vista previa de otro tema (?festivo=halloween) no lleva fotos.
   · Los textos no son nuevos, se leen de la página: el saludo y el mensaje
     del tema, la frase de la entrada partida en dos y los tres puntos de
     «Lo que hace el motor» (static/v2.html). Si cambian allá, cambian aquí.
   · Pasa sola cada 7 segundos. Se detiene con el botón de pausa, mientras
     el mouse o el teclado están sobre el texto o los botones, con la
     pestaña escondida y al entrar al motor. Si el equipo pide «menos
     movimiento», arranca en pausa y sin fundidos.

   Las fotos (static/fotos-ingreso/) llegaron de 500 px de ancho: se
   agrandaron con Real-ESRGAN y van en WebP de 1600 y 800 px. Cómo, en la
   bitácora del 01-12 («las fotos de Navidad en la entrada»).

   Lo comprueba tests/test_frontend/test_las_fotos_de_la_entrada.py.
   ═══════════════════════════════════════════════════════════════════ */
(function () {
  'use strict';

  var CARPETA = '/static/fotos-ingreso/';
  var CADA = 7000; // lo que dura cada foto, en milisegundos
  // Las fotos de cada temporada, en el orden en que las mandó Yesid. `pos`
  // dice qué parte de la foto queda a la vista cuando el panel la recorta:
  // la letra va a la izquierda, así que lo bonito va a la derecha.
  var FOTOS = {
    navidad: [
      { archivo: 'navidad-1', pos: '78% 45%' },
      { archivo: 'navidad-2', pos: '62% 50%' },
      { archivo: 'navidad-3', pos: '66% 45%' },
      { archivo: 'navidad-4', pos: '50% 50%' },
      { archivo: 'navidad-5', pos: '80% 55%' },
    ],
  };
  var ICONO_PAUSA =
    '<svg class="lh-ico-pausa" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">' +
    '<rect x="6" y="5" width="4" height="14" rx="1"/><rect x="14" y="5" width="4" height="14" rx="1"/></svg>';
  var ICONO_SEGUIR =
    '<svg class="lh-ico-seguir" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">' +
    '<path d="M8 5.5v13a1 1 0 0 0 1.5.86l10.2-6.5a1 1 0 0 0 0-1.72L9.5 4.64A1 1 0 0 0 8 5.5z"/></svg>';

  var e = {
    armado: false,
    activo: false,
    pausado: false,
    encima: false,
    foco: false,
    actual: 0,
    reloj: null,
    imgs: [],
    mensajes: [],
    rayas: [],
    lista: null,
    pausa: null,
  };

  // La temporada de hoy, si trae fotos: el tema que se está viendo (o una
  // vista previa) y, si el tema está quitado, el de la fecha.
  function temporada() {
    var tema = window._temaFestivoActual || (typeof getTemaFestivoHoy === 'function' ? getTemaFestivoHoy() : null);
    if (!tema || typeof _claveDelTema !== 'function') return null;
    var clave = _claveDelTema(tema);
    return FOTOS[clave] ? { clave: clave, tema: tema, fotos: FOTOS[clave] } : null;
  }

  function textoDe(el) {
    return el ? (el.textContent || '').replace(/\s+/g, ' ').trim() : '';
  }

  // Un texto por foto, todos sacados de la página y del tema.
  function mensajes(panel, tema) {
    var lista = [];
    if (tema && tema.titulo) {
      // El mensaje del tema empieza con su emoji («🎄 SINAC SC les desea…»).
      var texto = (tema.mensaje || '').replace(/^[^A-Za-zÁÉÍÓÚÑáéíóúñ¡¿]+/, '');
      lista.push({ titulo: tema.titulo, texto: texto, saludo: true });
    }
    // «Las respuestas técnicas y jurídicas a las glosas de las entidades, con
    // la norma colombiana…»: el título hasta la coma, y lo demás debajo.
    var frase = textoDe(panel.querySelector('.login-hero-subclaim'));
    var corte = frase.search(/, con la norma/i);
    if (corte > 0) {
      var resto = frase.slice(corte + 2);
      lista.push({ titulo: frase.slice(0, corte), texto: resto.charAt(0).toUpperCase() + resto.slice(1) });
    } else if (frase) {
      lista.push({ titulo: textoDe(panel.querySelector('.login-hero-claim')), texto: frase });
    }
    panel.querySelectorAll('.login-hero-bullets li').forEach(function (li) {
      var b = li.querySelector('b');
      if (b) lista.push({ titulo: textoDe(b), texto: textoDe(li.querySelector('div > span')) });
    });
    return lista;
  }

  // La foto se pide cuando le va a tocar: la primera de una vez, y cada una
  // mientras se ve la anterior.
  function cargar(i) {
    var img = e.imgs[i];
    if (!img || img.getAttribute('src')) return;
    var a = CARPETA + img.getAttribute('data-archivo');
    img.setAttribute('srcset', a + '-800.webp 800w, ' + a + '-1600.webp 1600w');
    img.setAttribute('sizes', '(max-width: 960px) 100vw, 56vw');
    img.setAttribute('src', a + '-1600.webp');
  }

  function ir(i, aMano) {
    var n = e.imgs.length;
    if (!n) return;
    i = ((i % n) + n) % n;
    cargar(i);
    cargar((i + 1) % n);
    e.imgs.forEach(function (img, k) {
      img.classList.toggle('activa', k === i);
    });
    e.mensajes.forEach(function (m, k) {
      m.classList.toggle('activo', k === i);
      if (k === i) m.removeAttribute('aria-hidden');
      else m.setAttribute('aria-hidden', 'true');
    });
    e.rayas.forEach(function (b, k) {
      b.classList.toggle('vista', k <= i);
      if (k === i) b.setAttribute('aria-current', 'true');
      else b.removeAttribute('aria-current');
    });
    e.actual = i;
    // El lector de pantalla lee la foto nueva solo si la escogió la persona;
    // cuando pasan solas, no la interrumpe.
    if (e.lista) e.lista.setAttribute('aria-live', aMano ? 'polite' : 'off');
    if (aMano) programar();
  }

  function pintarPausa() {
    if (!e.pausa) return;
    var texto = e.pausado ? 'Seguir pasando las fotos' : 'Pausar las fotos';
    e.pausa.classList.toggle('lh-pausado', e.pausado);
    e.pausa.setAttribute('aria-label', texto);
    e.pausa.title = texto;
  }

  function programar() {
    clearTimeout(e.reloj);
    e.reloj = null;
    if (!e.activo || e.pausado || e.encima || e.foco || document.hidden) return;
    e.reloj = setTimeout(function () {
      ir(e.actual + 1, false);
      programar();
    }, CADA);
  }

  function armar(panel, t) {
    var capa = document.createElement('div');
    capa.className = 'lh-fotos';
    capa.setAttribute('aria-hidden', 'true');
    var caja = document.createElement('div');
    caja.className = 'lh-carrusel';
    caja.setAttribute('role', 'region');
    caja.setAttribute('aria-roledescription', 'carrusel');
    caja.setAttribute('aria-label', 'Lo que hace el motor');
    var lista = document.createElement('div');
    lista.className = 'lh-mensajes';
    lista.setAttribute('aria-live', 'off');
    var controles = document.createElement('div');
    controles.className = 'lh-controles';
    var rayas = document.createElement('div');
    rayas.className = 'lh-rayas';
    var textos = mensajes(panel, t.tema);
    var n = t.fotos.length;
    t.fotos.forEach(function (f, i) {
      var img = document.createElement('img');
      img.className = 'lh-foto';
      img.alt = '';
      img.decoding = 'async';
      img.setAttribute('data-archivo', f.archivo);
      img.style.objectPosition = f.pos;
      capa.appendChild(img);
      e.imgs.push(img);

      var m = textos.length ? textos[i % textos.length] : { titulo: '', texto: '' };
      var grupo = document.createElement('div');
      grupo.className = 'lh-mensaje' + (m.saludo ? ' lh-saludo' : '');
      grupo.setAttribute('role', 'group');
      grupo.setAttribute('aria-roledescription', 'diapositiva');
      grupo.setAttribute('aria-label', i + 1 + ' de ' + n);
      var titulo = document.createElement('p');
      titulo.className = 'lh-titulo';
      titulo.textContent = m.titulo;
      var texto = document.createElement('p');
      texto.className = 'lh-texto';
      texto.textContent = m.texto;
      grupo.appendChild(titulo);
      grupo.appendChild(texto);
      lista.appendChild(grupo);
      e.mensajes.push(grupo);

      var raya = document.createElement('button');
      raya.type = 'button';
      raya.className = 'lh-raya';
      raya.setAttribute('aria-label', 'Ver la foto ' + (i + 1) + ' de ' + n);
      raya.appendChild(document.createElement('span'));
      raya.addEventListener('click', function () {
        ir(i, true);
      });
      rayas.appendChild(raya);
      e.rayas.push(raya);
    });
    var pausa = document.createElement('button');
    pausa.type = 'button';
    pausa.className = 'lh-pausa';
    pausa.innerHTML = ICONO_PAUSA + ICONO_SEGUIR;
    pausa.addEventListener('click', function () {
      e.pausado = !e.pausado;
      pintarPausa();
      programar();
    });
    controles.appendChild(rayas);
    controles.appendChild(pausa);
    caja.appendChild(lista);
    caja.appendChild(controles);
    e.lista = lista;
    e.pausa = pausa;

    // Mientras el mouse está sobre el texto o los botones, o el teclado en
    // ellos, no cambia: nadie alcanza a leer algo que se le va. Solo ahí, y
    // no en todo el panel: un mouse que quedó quieto sobre la foto la dejaba
    // detenida, y parecía que no pasaba.
    caja.addEventListener('mouseenter', function () {
      e.encima = true;
      programar();
    });
    caja.addEventListener('mouseleave', function () {
      e.encima = false;
      programar();
    });
    caja.addEventListener('focusin', function () {
      e.foco = true;
      programar();
    });
    caja.addEventListener('focusout', function (ev) {
      if (ev.relatedTarget && caja.contains(ev.relatedTarget)) return;
      e.foco = false;
      programar();
    });
    document.addEventListener('visibilitychange', programar);

    panel.insertBefore(capa, panel.firstChild);
    panel.insertBefore(caja, panel.querySelector('.login-hero-foot'));
    panel.classList.add('lh-con-fotos');
    // Con «menos movimiento» en el equipo, arranca en pausa.
    var menos = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)');
    e.pausado = !!(menos && menos.matches);
    pintarPausa();
    e.armado = true;
    ir(0, false);
  }

  window.FotosDelIngreso = {
    // Al mostrar la entrada (static/v2/v2-base.js, mostrarIngreso).
    mostrar: function () {
      var panel = document.querySelector('#login-screen .login-hero');
      if (!panel) return;
      if (!e.armado) {
        var t = temporada();
        if (!t) return;
        armar(panel, t);
      }
      e.activo = true;
      programar();
    },
    // Al entrar al motor (abrirLaAplicacion): la entrada se esconde.
    parar: function () {
      e.activo = false;
      programar();
    },
    temporada: temporada,
    ir: function (i) {
      ir(i, true);
    },
    estado: function () {
      return {
        armado: e.armado,
        activo: e.activo,
        pausado: e.pausado,
        actual: e.actual,
        fotos: e.imgs.length,
        corriendo: !!e.reloj,
        encima: e.encima,
        foco: e.foco,
      };
    },
  };
})();
