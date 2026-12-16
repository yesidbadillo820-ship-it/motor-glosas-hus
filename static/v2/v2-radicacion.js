/* Radicación ante entidades — R1: preparar, sin enviar nada (03-11-2026).

   Yesid, 03-11-2026, con una pantalla de Stitch: «una pagina para que se pueda
   radicar a las diferentes entidades asi nos toque ir haciendo paso a paso como
   lo hemos echo con dispensario y coosalud»; y «dale, arranca con la R1».

   Por entidad: lo abierto, lo LISTO para radicar, lo que vence primero, por
   dónde se radica (ficha de entidades, sin usuarios ni claves) y cómo va el
   libro de radicación. Al abrir una entidad: sus glosas, el paquete de PDF
   radicables de lo LISTO (/glosas/lote/pdf-zip, de a 50) y, solo donde hay
   robot o portal con persona, «Mandar al libro» (/radicacion/encolar:
   coordinación y, desde el 20-11-2026, el gestor con SUS facturas, PN-65).
   Nada de esto abre un portal. Donde se radica por correo, desde el 26-11-2026
   (PN-87) el motor puede enviar UN correo con las calificadas LISTO desde el buzón
   del hospital (POST /radicacion/entidades/enviar-correo); si no, el gestor lo
   copia. El gestor ve aquí solo las facturas que el libro de recepción le asignó
   (lo filtra el motor).
   01-12-2026, «la 3» (Yesid: «dale, hágalo primero y después la 3»): «Ya las
   radiqué: marcarlas con un GI». Para lo que el gestor radicó por fuera del
   motor (el portal sin robot, el físico, el correo que mandó él), el motor marca
   radicadas de una vez las facturas que escoja, con el GI y la evidencia, y arma
   la carpeta del GI (POST /radicacion/entidades/marcar-radicadas,
   app/services/radicar_por_entidad.py). No envía nada.
   Datos: GET /radicacion/entidades y /radicacion/entidades/lote
   (app/services/radicacion_entidades.py). */
(function () {
  'use strict';
  var esc = V2.esc;
  var api = V2.api;

  var MODOS = {
    ROBOT: ['Portal con robot', 'El robot del PC lo radica desde el libro, con su piloto.'],
    PERSONA: ['Portal con persona', 'El portal pide captcha o token: lo radica una persona desde el libro.'],
    CORREO: ['Por correo', 'Se radica por correo. Al abrir la entidad, el motor dice a quién, el asunto y el texto, y si tiene la autorización del buzón del hospital lo envía él en un solo correo.'],
    PORTAL: ['Portal sin robot', 'Se radica a mano en el portal de la entidad.'],
    FISICO: ['Físico', 'Se radica en físico.'],
    SIN_DEFINIR: ['Sin canal en la ficha', 'La ficha de entidades no dice por dónde: complétela en la Suite.'],
  };
  var TOPE_ZIP = 50; // lo que acepta /glosas/lote/pdf-zip por pedido

  function fecha(iso) {
    if (!iso) return '—';
    var d = new Date(iso);
    return isNaN(d) ? '—' : d.toLocaleDateString('es-CO', { day: '2-digit', month: '2-digit', year: 'numeric', timeZone: 'America/Bogota' });
  }

  // 17-11-2026 (las 15 facturas reales): la ficha sale por el NIT del pagador.
  // Si el motor no pudo distinguirla (c.por_confirmar), se dice antes de la
  // dirección y del correo, con el motivo: antes salían los de otra entidad
  // sin avisar (SALUD TOTAL con el correo de CAPITAL SALUD).
  function dudaHtml(c) {
    if (!c.por_confirmar) return '';
    return '<span class="rd-modo rd-modo-duda" title="' + esc(c.motivo || '') + '">Por confirmar</span> ';
  }

  function canalHtml(c) {
    var m = MODOS[c.modo] || MODOS.SIN_DEFINIR;
    var donde = [c.direccion, c.correo].filter(function (x) { return x; }).join(' · ');
    return dudaHtml(c) + '<span class="rd-modo rd-modo-' + esc(String(c.modo || '').toLowerCase()) + '" title="' + esc(m[1]) + '">' + esc(m[0]) + '</span>' +
      (c.ficha ? '<div class="v2-tenue rd-donde">Ficha: ' + esc(c.ficha) + '</div>' : '') +
      // 18-11-2026 (OT-13): lo que Cartera ya confirmó de esa ficha (PROTEGER es
      // la antigua CAJACOPI; en PPL manda el NIT). Va donde antes salía la duda.
      (c.nota ? '<div class="v2-tenue rd-donde rd-nota">' + esc(c.nota) + '</div>' : '') +
      (donde ? '<div class="v2-tenue rd-donde">' + esc(donde) + '</div>' : '');
  }

  // 25-11-2026 (FAMISANAR, P-160). Yesid: «famisanar es radicar ya y por correo… la
  // IA que nos tiene que decir respecto a esto». La pantalla decía «Por correo» y
  // nada más. Ahora dice a quién, el asunto con el GI, el texto con las facturas y
  // los valores de las calificadas LISTO, y los adjuntos
  // (app/data/correo_de_respuesta_de_glosas.json). El motor no envía nada.
  function lasFacturas(listas) {
    var f = [];
    listas.forEach(function (g) { if (g.factura && f.indexOf(g.factura) < 0) f.push(g.factura); });
    return f.length < 2 ? f.join('') : f.slice(0, -1).join(', ') + ' y ' + f[f.length - 1];
  }

  // 09-12-2026 (P-269): cuántas facturas distintas van, para el texto en singular.
  function cuantasFacturas(listas) {
    var f = [];
    listas.forEach(function (g) { if (g.factura && f.indexOf(g.factura) < 0) f.push(g.factura); });
    return f.length;
  }

  function conLosDatos(plantilla, gi, listas) {
    var glosado = 0;
    var aceptado = 0;
    listas.forEach(function (g) {
      // 26-11-2026: las cifras de la carátula del PDF de cada glosa (`papel`), las
      // mismas que dice el PDF del paquete; las de la ficha, solo si no vinieron.
      var p = g.papel || { glosado: g.valor, aceptado: g.aceptado };
      glosado += Number(p.glosado) || 0;
      aceptado += Number(p.aceptado) || 0;
    });
    // El molde es el mismo de «Marcar radicada» en la Bandeja (V2.correoConLosDatos).
    return V2.correoConLosDatos(plantilla, gi, lasFacturas(listas) || '[sin facturas calificadas LISTO]', glosado, aceptado);
  }

  // 26-11-2026 (PN-87). Yesid: «cuando son de la misma entidad y las respondo el mismo
  // dia les coloco el mismo GI para no tener que estar sacando GI a lo loco», y «haga
  // las dos mejoras». Si el motor tiene la autorización del buzón del hospital (PN-86),
  // manda UN correo con las calificadas LISTO y un PDF por factura, como el del 06-11
  // (GI-33-5678-2026), y cada factura queda radicada con el GI
  // (app/services/envio_de_la_respuesta.py, `enviar_el_paquete`). El GI con que usted ya
  // radicó hoy otra factura de la entidad sale escrito (app/services/gi_del_dia.py).
  var TOPE_CORREO = 30; // el de envio_de_la_respuesta.TOPE_DEL_PAQUETE

  function elMotorEnvia(cr) {
    return !!(cr && cr.motor && cr.motor.configurado);
  }

  // Los nombres de los PDF, como los pone el motor: el número de la factura, y
  // «(2)» si una factura trae dos glosas.
  function losAdjuntos(listas) {
    var vistas = {};
    return listas.map(function (g) {
      var base = g.factura || 'respuesta';
      vistas[base] = (vistas[base] || 0) + 1;
      return base + (vistas[base] > 1 ? ' (' + vistas[base] + ')' : '') + '.pdf';
    });
  }

  function envioDelMotorHtml(cr, listas) {
    if (!elMotorEnvia(cr)) return '';
    var real = cr.motor.modo === 'real';
    var n = listas.length;
    var muchas = n > TOPE_CORREO;
    var apagado = !n || muchas ? ' disabled' : '';
    // P-264 (G-73, 09-12-2026): las direcciones de la ficha de Cartera no salen de verdad
    // hasta que Cartera las confirme y pasen a la plantilla del correo; el motor lo frena igual.
    var sinRevisar = cr.origen === 'FICHA';
    return '<div class="fx-envio-motor rd-envio-motor">' +
      '<p><b>El motor lo puede enviar desde ' + esc(cr.motor.desde || 'el buzón del hospital') + '</b>: un solo correo con ' +
      V2.num(n) + ' PDF, uno por factura, y la constancia del envío.</p>' +
      '<div class="fx-envio-botones">' +
      '<button type="button" class="btn-secondary" data-enviar="prueba"' + apagado + '>Enviar una prueba al buzón</button>' +
      (real
        ? '<button type="button" class="btn-primary" data-enviar="real"' + (sinRevisar ? ' disabled' : apagado) + '>Enviar a ' + esc(cr.entidad) + ' (' + V2.num(n) + (n === 1 ? ' factura' : ' facturas') + ')</button>'
        : '') +
      '</div>' +
      (sinRevisar && real
        ? '<p class="fx-aviso-motivo">Las direcciones de ' + esc(cr.entidad) + ' salen de la ficha de Cartera, y Cartera todavía no las ha revisado: no se manda nada como está (P-264). La prueba al buzón sí se puede. Cuando Cartera las confirme, pasan a la plantilla del correo y ahí sí sale.</p>'
        : '') +
      (muchas
        ? '<p class="fx-aviso-motivo">Son ' + V2.num(n) + ' facturas y un correo lleva hasta ' + TOPE_CORREO + ': cópielo y envíelo usted, en dos correos con el mismo GI.</p>'
        : '') +
      (real
        ? '<p class="v2-tenue">Con el envío, cada factura queda radicada con el GI y se arma la carpeta del GI con la constancia, el correo tal cual salió y los PDF.</p>'
        : '<p class="v2-tenue">Por ahora solo pruebas: el envío a ' + esc(cr.entidad) + ' se activa con la orden de Yesid, después del piloto (P-258).</p>') +
      '<p class="v2-error oculto" role="alert" id="rd-correo-error"></p>' +
      '</div>';
  }

  // 27-11-2026. Yesid: «no solo fomag quiere que todas las entidades quden como
  // proteger». El correo de una entidad que no está en la plantilla sale con las
  // direcciones de la ficha de Cartera (cr.origen «FICHA»). Cada una va con su casilla
  // y el motor solo le escribe a las marcadas, nunca a otra (como en la Bandeja).
  function destinatariosHtml(cr) {
    var todas = (cr.para || []).join('; ');
    if (cr.origen !== 'FICHA') return '<span id="rd-correo-para">' + esc(todas) + '</span> ';
    return '<div class="fx-para">' +
      (cr.para || []).map(function (p) {
        return '<label class="fx-casilla"><input type="checkbox" data-para value="' + esc(p) + '" checked/> ' + esc(p) + '</label>';
      }).join('') +
      '<span id="rd-correo-para" hidden>' + esc(todas) + '</span>' +
      '<p class="fx-aviso-motivo">Salen de la ficha de entidades de Cartera, y ningún correo las ha confirmado: desmarque las que no sean de respuesta de glosas de ' +
      esc(cr.entidad) + '.' + (cr.tambien_en_fisico ? ' La ficha dice que además va en físico.' : '') + '</p></div>';
  }

  function losMarcados(div, cr) {
    if (cr.origen !== 'FICHA') return (cr.para || []).slice();
    return Array.prototype.filter.call(div.querySelectorAll('[data-para]'), function (x) { return x.checked; })
      .map(function (x) { return x.value; });
  }

  // 30-11-2026 (SALUD MIA). Yesid: «enviar correo porque no deja responder por la
  // entidad colocar la opcion en el motor de glosas de envio por correo». La entidad se
  // contesta en su plataforma, y su correo (`opcional`) es para cuando no deja: también
  // se muestra, con el aviso de que es solo para ese caso.
  function conCorreo(c) {
    return c.modo === 'CORREO' || !!(c.correo_de_respuesta && c.correo_de_respuesta.opcional);
  }

  function correoHtml(cr, listas, gd) {
    if (!cr) return '';
    var motor = elMotorEnvia(cr);
    return '<section class="v2-caja rd-correo"><h3 class="v2-seccion-titulo">' +
      (cr.opcional ? 'Si la plataforma no deja responder, así se manda el correo · ' : 'Así se manda el correo · ') + esc(cr.etapa || '') + '</h3>' +
      (cr.opcional
        ? '<p class="fx-aviso-motivo">' + esc(cr.entidad) + ' se contesta en ' + esc(cr.plataforma || 'su plataforma') +
          '. Use este correo solo si la plataforma no deja responder.</p>'
        : '') +
      '<p class="v2-tenue">' + (motor ? 'Envíelo desde el motor o cópielo en su correo.' : 'El motor no lo envía: cópielo en su correo.') + ' Lleva las ' + V2.num(listas.length) +
      ' glosa(s) calificadas LISTO de arriba. Sale de ' + esc(cr.fuente || 'el registro de decisiones') + '.</p>' +
      (listas.length ? '' : '<p class="rd-correo-aviso">⚠️ No hay calificadas LISTO: el texto queda sin facturas.</p>') +
      '<dl class="rd-correo-datos">' +
      '<dt>Desde</dt><dd>' + esc(cr.desde || '') + '</dd>' +
      '<dt>Para</dt><dd>' + destinatariosHtml(cr) +
      '<button type="button" class="v2-btn-fila" data-copiar="rd-correo-para">Copiar</button></dd>' +
      '<dt><label for="rd-correo-gi">GI</label></dt><dd><input id="rd-correo-gi" class="v2-input" placeholder="GI-__-____-2026" autocomplete="off" value="' + esc(gd && gd.consecutivo ? gd.consecutivo : '') + '"> ' +
      '<span class="v2-tenue">Va en el asunto y en el texto. Lo pone usted: el motor no lo inventa.</span>' +
      (gd && gd.consecutivo
        ? '<div class="v2-tenue rd-gi-hoy">Es el GI con que usted radicó hoy la ' + esc(gd.factura || 'otra factura') + (gd.entidad ? ' de ' + esc(gd.entidad) : '') + '. Si este correo va con otro, cámbielo.</div>'
        : '') +
      '</dd>' +
      '<dt>Asunto</dt><dd><span id="rd-correo-asunto"></span> <button type="button" class="v2-btn-fila" data-copiar="rd-correo-asunto">Copiar</button></dd>' +
      '<dt>Texto</dt><dd><pre id="rd-correo-texto" class="rd-correo-texto"></pre> <button type="button" class="v2-btn-fila" data-copiar="rd-correo-texto">Copiar</button></dd>' +
      '<dt>Adjuntos</dt><dd>' + esc(cr.adjuntos || '') + '</dd>' +
      '</dl>' + envioDelMotorHtml(cr, listas) + '</section>';
  }

  function enviarElCorreo(div, cr, listas, gi, prueba, reenviar, boton, cont, ent) {
    var err = div.querySelector('#rd-correo-error');
    var botones = Array.prototype.slice.call(div.querySelectorAll('[data-enviar]'));
    var estaban = botones.map(function (x) { return x.disabled; });
    var etiqueta = boton.textContent;
    botones.forEach(function (x) { x.disabled = true; });
    boton.textContent = 'Enviando…';
    return api('/radicacion/entidades/enviar-correo', {
      method: 'POST',
      // 27-11-2026: solo a las marcadas; y las de la ficha, confirmadas en la pantalla.
      body: {
        glosa_ids: listas.map(function (g) { return g.id; }), consecutivo: gi, prueba: prueba, reenviar: reenviar,
        para: losMarcados(div, cr), confirmo_direcciones: !prueba && cr.origen === 'FICHA',
      },
      blob: true,
    })
      .then(function (r) {
        V2.bajar(r.blob, r.nombre || (prueba ? 'constancia-prueba.pdf' : gi + '.zip'));
        var para = decodeURIComponent(r.cabecera('X-Correo-Para') || '');
        var aviso = decodeURIComponent(r.cabecera('X-Correo-Aviso') || '');
        if (prueba) {
          V2.aviso('Prueba enviada a ' + para + ', con ' + V2.num(listas.length) + ' PDF. Revise el buzón: llega con «[PRUEBA]» en el asunto. Se descargó la constancia. No se radicó nada.', 'ok', 14000);
          return;
        }
        var donde = r.cabecera('X-Carpeta-GI');
        V2.aviso(
          'Enviado a ' + cr.entidad + ' (' + para + '): un correo con ' + V2.num(listas.length) + ' PDF. Quedaron radicadas con el ' + gi +
            (donde ? ', y la carpeta del GI quedó en ' + decodeURIComponent(donde) : '') + '. Se descargó ' + (r.nombre || gi + '.zip') + '.' + (aviso ? ' ' + aviso : ''),
          aviso ? 'aviso' : 'ok',
          16000
        );
        if (window.Glosin) Glosin.celebrar('¡Enviado y radicado!');
        abrir(cont, ent);
      })
      .catch(function (ex) {
        var d = ex && ex.datos && ex.datos.detail;
        var motivo = d && typeof d === 'object' ? d.motivo : '';
        if (!prueba && !reenviar && (motivo === 'YA_ENVIADO' || motivo === 'YA_RADICADA') && window.confirm(ex.message + '\n\n¿Enviarlo otra vez?')) {
          return enviarElCorreo(div, cr, listas, gi, prueba, true, boton, cont, ent);
        }
        err.textContent = (ex && ex.message) || String(ex);
        err.classList.remove('oculto');
      })
      .then(function () {
        botones.forEach(function (x, i) { x.disabled = estaban[i]; });
        boton.textContent = etiqueta;
      });
  }

  function prenderElCorreo(div, cr, listas, cont, ent) {
    if (!cr) return;
    var gi = div.querySelector('#rd-correo-gi');
    var pintar = function () {
      var v = (gi.value || '').trim().toUpperCase();
      div.querySelector('#rd-correo-asunto').textContent = conLosDatos(cr.asunto, v, listas);
      div.querySelector('#rd-correo-texto').textContent = conLosDatos(V2.textoDelCorreo(cr, cuantasFacturas(listas)), v, listas);
      // «Copiar» copia solo las direcciones marcadas.
      div.querySelector('#rd-correo-para').textContent = losMarcados(div, cr).join('; ');
    };
    gi.oninput = pintar;
    div.querySelectorAll('[data-para]').forEach(function (x) { x.onchange = pintar; });
    pintar();
    div.querySelectorAll('[data-enviar]').forEach(function (b) {
      b.onclick = function () {
        var prueba = b.getAttribute('data-enviar') === 'prueba';
        var err = div.querySelector('#rd-correo-error');
        err.classList.add('oculto');
        var v = (gi.value || '').trim().toUpperCase();
        if (!v) {
          err.textContent = 'Escriba el GI: va en el asunto y queda como número de la radicación de cada factura. El motor no lo inventa.';
          err.classList.remove('oculto');
          gi.focus();
          return;
        }
        var para = losMarcados(div, cr);
        if (!para.length) {
          err.textContent = 'Marque por lo menos una dirección.';
          err.classList.remove('oculto');
          return;
        }
        if (
          !prueba &&
          !window.confirm(
            'Se le va a enviar UN correo a ' + cr.entidad + ' (' + para.join('; ') + ') desde ' + cr.motor.desde +
              ', con ' + listas.length + ' PDF: ' + losAdjuntos(listas).join(', ') + '.\n\nCada factura queda radicada con el ' + v +
              '.' + (cr.origen === 'FICHA' ? ' Esas direcciones salen de la ficha de Cartera y ningún correo las ha confirmado: si alguna no es de respuesta de glosas de ' + cr.entidad + ', desmárquela antes.' : '') +
              ' Un correo enviado no se puede devolver. ¿Enviarlo?'
          )
        ) {
          return;
        }
        enviarElCorreo(div, cr, listas, v, prueba, false, b, cont, ent);
      };
    });
    div.querySelectorAll('[data-copiar]').forEach(function (b) {
      b.onclick = function () {
        var texto = div.querySelector('#' + b.getAttribute('data-copiar')).textContent;
        try {
          navigator.clipboard.writeText(texto).then(
            function () { V2.aviso('Copiado.', 'ok'); },
            function () { V2.aviso('El navegador no dejó copiar: seleccione el texto.', 'error'); }
          );
        } catch (e) {
          V2.aviso('El navegador no dejó copiar: seleccione el texto.', 'error');
        }
      };
    });
  }

  function libroHtml(l) {
    var claves = Object.keys(l || {});
    if (!claves.length) return '<span class="v2-tenue">—</span>';
    return claves.map(function (k) { return esc(k.toLowerCase().replace(/_/g, ' ')) + ': ' + V2.num(l[k]); }).join('<br>');
  }

  // E3 del lote (16-12-2026): la lista de facturas pegada en la Bandeja llega en la
  // dirección (#/radicar-entidades?facturas=…). Con ella, cada entidad muestra solo lo
  // de esas facturas, y el paquete, el correo, el libro y «Ya las radiqué» usan eso.
  var lista = '';
  function conLaLista(sep) {
    return lista ? sep + 'facturas=' + encodeURIComponent(lista) : '';
  }

  function mostrar(cont, params) {
    lista = (params && params.get('facturas')) || '';
    var cuantas = lista ? lista.split(',').filter(function (x) { return x; }).length : 0;
    cont.innerHTML =
      V2.cabeza(
        // 09-11-2026 (PN-26): antes «Radicación ante entidades». Son respuestas a
        // glosas, no facturas nuevas: eso es «Radicar facturas nuevas».
        'Radicar respuestas por entidad',
        // 10-11-2026 (Yesid: «nombres distintos»): «Calificadas LISTO» aquí y
        // «Respondidas sin radicar» en «Robots en portales». No son lo mismo.
        'Por entidad: las respuestas calificadas LISTO, la que vence primero y por dónde se radica. ' +
          'Arma el paquete y manda al libro de radicación lo que tiene robot. Donde se radica por correo, el motor puede enviarlo desde el buzón del hospital.',
        '<a class="btn-secondary" href="#/plazos">Radicación y plazos</a>'
      ) +
      (lista
        ? '<div class="bj-calificar rd-lista" id="rd-lista"><div class="bj-calificar-txt">' + V2.icono('lista') +
          '<span><b>Solo las facturas de la lista pegada en la Bandeja' + (cuantas ? ' (' + V2.num(cuantas) + ')' : '') + '.</b> ' +
          'Lo de cada entidad es lo de esas facturas: el paquete, el correo, el libro y «Ya las radiqué».</span></div>' +
          '<span class="v2-acciones"><a class="btn-secondary btn-sm" href="#/radicar-entidades">Ver todas las facturas</a></span></div>'
        : '') +
      '<div id="rd-entidades">' + V2.cargando('Contando lo abierto por entidad…') + '</div>' +
      '<div id="rd-lote"></div>';
    cargar(cont);
  }

  function cargar(cont) {
    var div = cont.querySelector('#rd-entidades');
    api('/radicacion/entidades' + conLaLista('?'))
      .then(function (d) {
        var filas = d.entidades || [];
        if (!filas.length) {
          div.innerHTML = lista
            ? V2.vacio('Ninguna factura de la lista tiene glosas abiertas', 'Puede que ya estén radicadas o cerradas. Con «Ver todas las facturas» sale cada entidad con lo suyo.')
            : V2.vacio('No hay glosas abiertas', 'Cuando lleguen glosas, aquí sale cada entidad con lo suyo.');
          return;
        }
        div.innerHTML =
          '<table class="v2-tabla v2-tabla-densa"><thead><tr><th>Entidad</th><th class="num">Calificadas LISTO</th><th class="num">Valor calificado LISTO</th>' +
          '<th class="num">Abiertas</th><th>Vence primero</th><th>Por dónde</th><th>En el libro</th><th></th></tr></thead><tbody>' +
          filas.map(function (e, i) {
            return '<tr><td>' + esc(e.entidad) + '</td><td class="num"><b>' + V2.num(e.listas) + '</b></td><td class="num">' + V2.cop(e.valor_listas) +
              '</td><td class="num">' + V2.num(e.abiertas) + '</td><td>' + fecha(e.vence_primero) + '</td><td>' + canalHtml(e.canal || {}) +
              '</td><td>' + libroHtml(e.en_el_libro) + '</td><td><button type="button" class="v2-btn-fila" data-entidad="' + i + '">Abrir</button></td></tr>';
          }).join('') +
          '</tbody></table>' +
          '<p class="v2-tenue fx-nota">El canal sale de la ficha de entidades de la Suite Cartera (RADICAR_FACTURAS_ENTIDADES.xlsx) y de la matriz de portales del libro. ' +
          'La ficha se busca por el NIT del pagador que trae DGH; «Por confirmar» quiere decir que el motor no pudo distinguirla y dice por qué. ' +
          '«Calificadas LISTO» es el veredicto guardado de la bandeja. No es lo mismo que «Respondidas sin radicar» de «Robots en portales»: ' +
          'el libro de radicación solo recibe las que ya están RESPONDIDAS.</p>';
        div.querySelectorAll('[data-entidad]').forEach(function (b) {
          b.onclick = function () { abrir(cont, filas[+b.getAttribute('data-entidad')]); };
        });
      })
      .catch(function (e) {
        V2.error(div, e, function () { cargar(cont); });
      });
  }

  function abrir(cont, ent) {
    var div = cont.querySelector('#rd-lote');
    div.innerHTML = V2.cargando('Leyendo las glosas de ' + esc(ent.entidad) + '…');
    div.scrollIntoView({ behavior: 'smooth', block: 'start' });
    api('/radicacion/entidades/lote?entidad=' + encodeURIComponent(ent.entidad) + conLaLista('&'))
      .then(function (d) {
        var gl = d.glosas || [];
        // Todas las calificadas LISTO que no están en el libro, aunque la tabla
        // muestre solo las primeras 500 (10-11-2026).
        var listas = Array.isArray(d.listas)
          ? d.listas
          : gl.filter(function (g) { return g.veredicto === 'LISTO' && !g.en_el_libro; });
        var c = d.canal || {};
        // 20-11-2026 (PN-65): el gestor también manda al libro lo suyo; el motor
        // rechaza, con su motivo, la factura que no le asignaron.
        var alLibro = (c.modo === 'ROBOT' || c.modo === 'PERSONA') && V2.puedeEditar();
        div.innerHTML =
          '<section class="v2-caja"><h2 class="v2-seccion-titulo">' + esc(ent.entidad) + '</h2>' +
          '<div>' + canalHtml(c) + '</div>' +
          '<ul class="rd-chequeo">' +
          '<li>' + (listas.length ? '✅' : '⬜') + ' ' + V2.num(listas.length) + ' glosa(s) calificadas LISTO que no están en el libro</li>' +
          (c.por_confirmar
            ? '<li>⚠️ Canal por confirmar. ' + esc(c.motivo || 'La ficha de entidades no distingue a esta entidad.') + '</li>'
            : '<li>' + (c.modo !== 'SIN_DEFINIR' ? '✅' : '⚠️') + ' Canal: ' + esc((MODOS[c.modo] || MODOS.SIN_DEFINIR)[1]) + '</li>') +
          '<li>⬜ El archivo de OBJECIONES para DGH se arma con su bot de cada entidad (R4).</li></ul>' +
          '<div class="rd-acciones">' +
          '<button type="button" class="btn-primary" id="rd-zip"' + (listas.length ? '' : ' disabled') + '>' + V2.icono('descargar') + 'Bajar el paquete de las calificadas LISTO (' + V2.num(listas.length) + ' PDF)</button> ' +
          (alLibro ? '<button type="button" class="btn-secondary" id="rd-libro"' + (listas.length ? '' : ' disabled') + '>Mandar las calificadas LISTO al libro</button>' : '') +
          (V2.puedeEditar()
            ? ' <button type="button" class="btn-secondary" id="rd-marcar"' + (listas.length ? '' : ' disabled') +
              ' title="Para las que usted ya radicó por fuera del motor: el motor las marca radicadas con el GI y arma la carpeta. No envía nada.">Ya las radiqué: marcarlas con un GI</button>'
            : '') +
          '</div>' +
          '<table class="v2-tabla v2-tabla-densa"><thead><tr><th>Factura</th><th>Causal</th><th class="num">Valor</th><th>Vence</th><th>Escrito</th><th>Libro</th></tr></thead><tbody>' +
          gl.map(function (g) {
            return '<tr><td><a href="#/bandeja?glosa=' + g.id + '">' + esc(g.factura || '—') + '</a></td><td>' + esc(g.codigo || '—') + '</td><td class="num">' + V2.cop(g.valor) +
              '</td><td>' + fecha(g.vence) + '</td><td>' + (g.veredicto === 'LISTO' ? 'LISTO' : g.veredicto === 'NO_LISTO' ? 'NO LISTO' : 'Sin calificar') +
              '</td><td>' + esc(g.en_el_libro ? g.en_el_libro.toLowerCase().replace(/_/g, ' ') : '—') + '</td></tr>';
          }).join('') +
          '</tbody></table>' + (gl.length >= d.tope ? '<p class="v2-tenue fx-nota">Se muestran las primeras ' + V2.num(d.tope) + '.</p>' : '') +
          '</section>' +
          (conCorreo(c) ? correoHtml(c.correo_de_respuesta, listas, d.gi_del_dia) : '');
        V2.pintarIconos(div);
        if (conCorreo(c)) prenderElCorreo(div, c.correo_de_respuesta, listas, cont, ent);
        var bz = div.querySelector('#rd-zip');
        if (bz) bz.onclick = function () { bajarPaquete(bz, ent.entidad, listas); };
        var bl = div.querySelector('#rd-libro');
        if (bl) bl.onclick = function () { alLibroDeRadicacion(bl, cont, ent, listas); };
        var bm = div.querySelector('#rd-marcar');
        if (bm) bm.onclick = function () { marcarRadicadas(cont, ent, listas, d.gi_del_dia); };
      })
      .catch(function (e) {
        V2.error(div, e, function () { abrir(cont, ent); });
      });
  }

  // De a 50 por pedido (lo que acepta el servidor); cada parte es un ZIP.
  function bajarPaquete(boton, entidad, listas) {
    var partes = [];
    for (var i = 0; i < listas.length; i += TOPE_ZIP) partes.push(listas.slice(i, i + TOPE_ZIP));
    boton.disabled = true;
    var hecho = Promise.resolve();
    partes.forEach(function (parte, n) {
      hecho = hecho.then(function () {
        var ids = parte.map(function (g) { return g.id; }).join(',');
        return api('/glosas/lote/pdf-zip?ids=' + ids, { blob: true }).then(function (r) {
          var nombre = 'RADICAR_' + entidad.replace(/[^A-Za-z0-9]+/g, '_').slice(0, 40) + (partes.length > 1 ? '_parte' + (n + 1) : '') + '.zip';
          V2.bajar(r.blob, nombre);
        });
      });
    });
    hecho
      .catch(function (e) { V2.aviso(e.message, 'error'); })
      .then(function () { boton.disabled = false; });
  }

  function alLibroDeRadicacion(boton, cont, ent, listas) {
    if (!window.confirm('¿Mandar ' + listas.length + ' glosa(s) calificadas LISTO de ' + ent.entidad + ' al libro de radicación?\n\n' +
      'No se envía nada ahora: el robot del PC las toma con su piloto, y las de portal con captcha quedan para una persona.')) return;
    boton.disabled = true;
    api('/radicacion/encolar', { method: 'POST', body: { glosa_ids: listas.map(function (g) { return g.id; }) } })
      .then(function (r) {
        var rech = (r.rechazadas || []).length;
        V2.aviso('Al libro: ' + V2.num(r.encoladas || 0) + ' para el robot · ' + V2.num(r.humano_requerido || 0) + ' para una persona' +
          (r.ya_estaban ? ' · ' + V2.num(r.ya_estaban) + ' ya estaban' : '') +
          (rech ? ' · ' + V2.num(rech) + ' no pasaron los escudos: ' + esc((r.rechazadas[0] || {}).motivo || '') : ''), rech ? 'aviso' : 'exito');
        abrir(cont, ent);
      })
      .catch(function (e) { V2.aviso(e.message, 'error'); })
      .then(function () { boton.disabled = false; });
  }

  // ── «La 3» (01-12-2026): marcar radicadas, con un GI, las que ya se radicaron ──

  var TOPE_MARCAR = 30; // las mismas de un correo (radicar_por_entidad.TOPE)

  // Puro: la ventana. Cada factura con su casilla: se marcan solo las que el gestor
  // radicó de verdad. Las primeras TOPE_MARCAR van escogidas.
  function marcarHtml(ent, listas, gd) {
    return (
      '<form class="fx-form">' +
      '<p>Para las facturas que usted ya radicó ante <b>' + esc(ent.entidad) + '</b> por fuera del motor: en el portal, en físico o con un ' +
      'correo que mandó usted. El motor las marca radicadas con el GI y arma la carpeta del GI con el PDF de cada una y su evidencia. ' +
      '<b>No envía nada.</b></p>' +
      '<div class="rd-marcar-lista">' +
      listas
        .map(function (g, i) {
          return (
            '<label class="eu-check"><input type="checkbox" data-glosa="' + esc(g.id) + '"' + (i < TOPE_MARCAR ? ' checked' : '') + '/><span>' +
            esc(g.factura || '—') + ' · ' + esc(g.codigo || '—') + ' · ' + V2.cop(g.valor) + '</span></label>'
          );
        })
        .join('') +
      '</div>' +
      '<p class="v2-tenue" data-cuantas></p>' +
      '<label class="v2-campo">GI<input name="gi" required maxlength="40" autocomplete="off" placeholder="GI-__-____-2026" value="' +
      esc(gd && gd.consecutivo ? gd.consecutivo : '') + '"/></label>' +
      (gd && gd.consecutivo
        ? '<p class="v2-tenue">Es el GI con que usted radicó hoy la ' + esc(gd.factura || 'otra factura') + '. Si estas van con otro, cámbielo.</p>'
        : '') +
      '<label class="v2-campo">Fecha de radicación<input type="date" name="fecha" value="' + V2.hoyISO() + '"/></label>' +
      '<label class="v2-campo">Observación (opcional)<input name="obs" maxlength="300" autocomplete="off" placeholder="Por ejemplo: radicadas en el portal de la entidad"/></label>' +
      '<label class="v2-campo">Evidencia: el pantallazo del portal o del correo, el recibido…' +
      '<input type="file" name="archivos" multiple required accept=".png,.jpg,.jpeg,.pdf,.zip,.json,.xml,.msg,.eml,.txt,.doc,.docx,.xls,.xlsx"/></label>' +
      '<label class="eu-check"><input type="checkbox" name="confirmo" required/><span>Confirmo que ya radiqué ante ' + esc(ent.entidad) +
      ' las facturas escogidas.</span></label>' +
      '<div class="v2-error oculto" role="alert"></div>' +
      '<div class="v2-ventana-pie"><button type="button" class="btn-secondary" data-cancelar>Cancelar</button>' +
      '<button type="submit" class="btn-primary">Marcarlas radicadas</button></div></form>'
    );
  }

  function marcarRadicadas(cont, ent, listas, gd) {
    var v = V2.ventana('Marcar radicadas con un GI · ' + ent.entidad, marcarHtml(ent, listas, gd), { ancha: true });
    var form = v.cuerpo.querySelector('form');
    var err = form.querySelector('.v2-error');
    var cuantas = form.querySelector('[data-cuantas]');
    function escogidas() {
      return Array.prototype.filter
        .call(form.querySelectorAll('[data-glosa]'), function (x) { return x.checked; })
        .map(function (x) { return x.getAttribute('data-glosa'); });
    }
    function contar() {
      var n = escogidas().length;
      cuantas.textContent = V2.num(n) + ' de ' + V2.num(listas.length) + ' escogidas' + (n > TOPE_MARCAR ? ': se marcan hasta ' + TOPE_MARCAR + ' por vez.' : '.');
    }
    form.querySelectorAll('[data-glosa]').forEach(function (x) { x.onchange = contar; });
    contar();
    form.querySelector('[data-cancelar]').onclick = v.cerrar;
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      var ids = escogidas();
      err.classList.add('oculto');
      if (!ids.length || ids.length > TOPE_MARCAR) {
        err.textContent = ids.length ? 'Escoja hasta ' + TOPE_MARCAR + ' facturas por vez; las demás, en otra tanda con el mismo GI.' : 'Escoja las facturas que ya radicó.';
        err.classList.remove('oculto');
        return;
      }
      var b = form.querySelector('[type="submit"]');
      b.disabled = true;
      b.textContent = 'Marcando y armando la carpeta…';
      var fd = new FormData();
      fd.append('entidad', ent.entidad);
      fd.append('glosa_ids', ids.join(','));
      fd.append('consecutivo', (form.gi.value || '').trim().toUpperCase());
      if (form.fecha.value) fd.append('fecha', form.fecha.value);
      fd.append('observacion', (form.obs.value || '').trim());
      fd.append('confirmo', form.confirmo.checked ? 'true' : 'false');
      Array.prototype.forEach.call(form.archivos.files, function (f) { fd.append('archivos', f); });
      api('/radicacion/entidades/marcar-radicadas', { method: 'POST', body: fd, blob: true })
        .then(function (r) {
          V2.bajar(r.blob, r.nombre || 'CARPETA_GI.zip');
          var gi = r.cabecera('X-Radicadas-Gi');
          var aviso = decodeURIComponent(r.cabecera('X-Radicadas-Aviso') || '');
          V2.aviso(
            V2.num(r.cabecera('X-Radicadas') || 0) + ' factura(s) de ' + ent.entidad + ' quedaron radicadas con el ' + gi +
              '. Se descargó la carpeta del GI.' + (aviso ? ' ' + aviso : ''),
            aviso ? 'aviso' : 'ok',
            15000
          );
          v.cerrar();
          abrir(cont, ent);
        })
        .catch(function (ex) {
          err.textContent = (ex && ex.message) || String(ex);
          err.classList.remove('oculto');
          b.disabled = false;
          b.textContent = 'Marcarlas radicadas';
        });
    });
  }

  V2.pantalla('radicar-entidades', { titulo: 'Radicar respuestas por entidad', mostrar: mostrar });
})();
