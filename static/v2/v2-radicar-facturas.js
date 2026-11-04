/* Radicar facturas — un solo flujo de cuatro pasos (04-11-2026, RF-10 y RF-11).

   Yesid, 04-11-2026: «Un solo flujo de 4 pasos. Recomiendo esto 100%»:
   1. Revisar → 2. Armar paquete → 3. Radicar → 4. Seguimiento. Para el primero:
   «Escoger entidad/mes y ver facturas LISTA o NO LISTA con el porqué».

   Paso 1 (fase 1, #1076): las facturas salen del último «Informe de lo
   radicado en Y:» («Radicación y plazos» → «Actualizar el informe»), con
   GET /radicar-facturas/opciones y /radicar-facturas/revisar
   (app/services/radicar_facturas.py).
   Paso 2 (fase 2): POST /radicar-facturas/armar arma, en segundo plano, una
   carpeta por factura LISTA en D:\USUARIO CARTERA\Documents\SIIFA\RADICACION
   con lo del ZIP de net22 y los soportes de Y: (app/services/armar_paquete.py);
   GET /radicar-facturas/armar/estado dice cómo va y /armar/lista baja la lista
   para el radicador. POST /radicar-facturas/piloto arma la factura falsa de
   COOSALUD (RF-04). Los pasos 3 y 4 llegan en los PR que siguen, uno por fase
   (G-42). Nada de esta pantalla se envía a una entidad. */
(function () {
  'use strict';
  var esc = V2.esc;
  var api = V2.api;

  var PASOS = [
    { n: 1, t: 'Revisar', d: 'Escoja entidad y mes: cada factura LISTA o NO LISTA, con el porqué.', ya: true },
    {
      n: 2,
      t: 'Armar paquete',
      d: 'Una carpeta por factura LISTA, con lo del ZIP de net22 y los soportes de Y:, en D:\\USUARIO CARTERA\\Documents\\SIIFA\\RADICACION\\<ENTIDAD>\\<fecha>. ' +
        'Primero, el piloto con la factura falsa de COOSALUD.',
      ya: true,
    },
    { n: 3, t: 'Radicar', d: 'Por ahora la radica el radicador, a mano: el motor le deja la lista de lo armado.' },
    { n: 4, t: 'Seguimiento', d: 'Solo en pantalla, sin correos. Mientras llega, el recorrido de cada factura está en «Radicación y plazos».' },
  ];
  var VER = [
    ['', 'LISTAS y NO LISTAS'],
    ['LISTA', 'Solo las LISTAS'],
    ['NO LISTA', 'Solo las NO LISTAS'],
  ];
  var filtros = { entidad: '', mes: '', ver: '' };

  function fechaHora(iso) {
    if (!iso) return '—';
    var m = String(iso).match(/^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})/);
    return m ? m[3] + '/' + m[2] + '/' + m[1] + ' ' + m[4] + ':' + m[5] : V2.fechaDia(iso);
  }

  function pasosHtml() {
    return (
      '<ol class="rd-camino rf-pasos" aria-label="Los cuatro pasos de la radicación">' +
      PASOS.map(function (p) {
        var hoy = p.n === 1;
        return (
          '<li class="rd-paso ' + (p.ya ? 'rd-azul' : 'rf-paso-luego') + '"' + (hoy ? ' aria-current="step"' : '') + '>' +
          '<span class="rd-paso-k">Paso ' + p.n + (p.ya ? '' : ' · próximamente') + '</span>' +
          '<span class="rf-paso-t">' + esc(p.t) + '</span><small>' + esc(p.d) + '</small></li>'
        );
      }).join('') +
      '</ol>'
    );
  }

  function mostrar(cont, params) {
    if (params && params.get('entidad')) filtros.entidad = params.get('entidad');
    if (params && params.get('mes')) filtros.mes = params.get('mes');
    cont.innerHTML =
      V2.cabeza(
        'Radicar facturas',
        'Un solo flujo para radicar ante cada entidad, por la Res. 2284 de 2023: revisar, armar el paquete, radicar y hacerle ' +
          'seguimiento. Hoy funcionan los pasos 1 y 2: escoja entidad y mes, vea cada factura LISTA o NO LISTA con el porqué ' +
          'y arme el paquete de las LISTAS.',
        '<a class="btn-secondary" href="#/plazos">Radicación y plazos</a>'
      ) +
      '<section class="v2-caja" aria-label="Los cuatro pasos">' + pasosHtml() + '</section>' +
      '<section class="v2-caja rf-revisar" aria-labelledby="rf-revisar-t"><h2 class="v2-seccion-titulo" id="rf-revisar-t">1. Revisar</h2>' +
      '<div id="rf-filtros">' + V2.cargando('Leyendo las facturas del último informe de Y:…') + '</div>' +
      '<div id="rf-lista"></div></section>' +
      '<section class="v2-caja rf-revisar" aria-labelledby="rf-armar-t"><h2 class="v2-seccion-titulo" id="rf-armar-t">2. Armar paquete</h2>' +
      '<div id="rf-armar"></div><div id="rf-armado" aria-live="polite"></div></section>';
    cargarOpciones(cont);
    pintarArmar(cont);
    api('/radicar-facturas/armar/estado')
      .then(function (e) {
        if (e.estado === 'ARMANDO' || e.estado === 'LISTO') seguirArmado(cont, e);
      })
      .catch(function () {});
  }

  function opcionesHtml(lista, elegido, valor, texto) {
    return lista.map(function (x) {
      var v = valor(x);
      return '<option value="' + esc(v) + '"' + (v === elegido ? ' selected' : '') + '>' + esc(texto(x)) + '</option>';
    }).join('');
  }

  function cargarOpciones(cont) {
    var caja = cont.querySelector('#rf-filtros');
    api('/radicar-facturas/opciones')
      .then(function (op) {
        if (!op.hay_informe) {
          caja.innerHTML = V2.vacio(
            'Todavía no hay un informe de Y:',
            'Abra <a href="#/plazos">Radicación y plazos</a> y pulse «Actualizar el informe». Cuando termine, aquí salen las facturas que faltan por radicar.'
          );
          return;
        }
        if (!op.entidades.length) {
          caja.innerHTML = V2.vacio(
            'No hay facturas por radicar',
            'El informe del ' + esc(fechaHora(op.generado_en)) + ' no encontró facturas sin radicar en Y: ni en net22.'
          );
          return;
        }
        var nombres = op.entidades.map(function (e) { return e.nombre; });
        if (filtros.entidad && nombres.indexOf(filtros.entidad) < 0) filtros.entidad = '';
        var meses = op.meses.map(function (m) { return m.clave; });
        if (filtros.mes && meses.indexOf(filtros.mes) < 0) filtros.mes = '';
        var total = op.entidades.reduce(function (s, e) { return s + e.facturas; }, 0);
        caja.innerHTML =
          '<p class="v2-tenue">Del informe de Y: del ' + esc(fechaHora(op.generado_en)) +
          '. Para traer lo nuevo, actualice el informe en «Radicación y plazos». El mes es el de la carpeta de Y:; sin carpeta de mes, el de la factura.</p>' +
          '<div class="v2-filtros">' +
          '<select class="v2-control" id="rf-entidad" aria-label="Entidad"><option value="">Todas las entidades (' + V2.num(total) + ')</option>' +
          opcionesHtml(op.entidades, filtros.entidad, function (e) { return e.nombre; }, function (e) {
            return e.nombre + ' · ' + V2.num(e.facturas) + (e.listas ? ' (' + V2.num(e.listas) + ' listas)' : '');
          }) +
          '</select>' +
          '<select class="v2-control" id="rf-mes" aria-label="Mes"><option value="">Todos los meses</option>' +
          opcionesHtml(op.meses, filtros.mes, function (m) { return m.clave; }, function (m) { return m.texto + ' · ' + V2.num(m.facturas); }) +
          '</select>' +
          '<select class="v2-control" id="rf-ver" aria-label="Ver">' +
          opcionesHtml(VER, filtros.ver, function (v) { return v[0]; }, function (v) { return v[1]; }) +
          '</select></div>';
        ['entidad', 'mes', 'ver'].forEach(function (k) {
          caja.querySelector('#rf-' + k).onchange = function () {
            filtros[k] = this.value;
            if (k === 'ver') pintarLista(cont);
            else cargarLista(cont);
          };
        });
        cargarLista(cont);
      })
      .catch(function (e) {
        V2.error(caja, e, function () { cargarOpciones(cont); });
      });
  }

  var ultimo = null;

  function cargarLista(cont) {
    var caja = cont.querySelector('#rf-lista');
    caja.innerHTML = V2.cargando('Revisando las facturas…');
    api('/radicar-facturas/revisar?entidad=' + encodeURIComponent(filtros.entidad) + '&mes=' + encodeURIComponent(filtros.mes))
      .then(function (d) {
        ultimo = d;
        pintarLista(cont);
      })
      .catch(function (e) {
        V2.error(caja, e, function () { cargarLista(cont); });
      });
  }

  function motivosHtml(f) {
    if (!f.motivos || !f.motivos.length) return f.estado === 'LISTA' ? '<span class="v2-tenue">Completa y a tiempo</span>' : '—';
    return '<ul class="rf-motivos">' + f.motivos.map(function (m) { return '<li>' + esc(m) + '</li>'; }).join('') + '</ul>';
  }

  function pintarLista(cont) {
    var caja = cont.querySelector('#rf-lista');
    if (!ultimo || !caja) return;
    var t = ultimo.totales;
    var fuente = 'GET /radicar-facturas/revisar · del informe de Y: del ' + fechaHora(ultimo.generado_en);
    var filas = (ultimo.filas || []).filter(function (f) { return !filtros.ver || f.estado === filtros.ver; });
    caja.innerHTML =
      '<div class="stat-grid">' +
      V2.tarjeta({ etiqueta: 'Por radicar', valor: V2.num(t.facturas), plata: t.valor, tono: 'gris', fuente: fuente }) +
      V2.tarjeta({
        etiqueta: 'LISTAS',
        valor: V2.num(t.listas),
        plata: t.valor_listas,
        tono: t.listas ? 'verde' : 'gris',
        pie: 'Completas y a tiempo: se pueden radicar',
        fuente: fuente + ' · pendiente, completa y dentro de los 22 días hábiles (DE56)',
      }) +
      V2.tarjeta({
        etiqueta: 'NO LISTAS',
        valor: V2.num(t.no_listas),
        tono: t.no_listas ? 'rojo' : 'gris',
        pie: 'Cada una dice por qué',
        fuente: fuente,
      }) +
      '</div>' +
      (filas.length
        ? '<div class="tbl-wrap" style="max-height:620px"><table class="v2-tabla v2-tabla-densa"><thead><tr>' +
          '<th>Factura</th><th>Entidad</th><th>Fecha de la factura</th><th class="v2-num">Valor</th><th>Estado</th><th>Por qué</th><th>Dónde está</th>' +
          '</tr></thead><tbody>' +
          filas.map(function (f) {
            var lista = f.estado === 'LISTA';
            return (
              '<tr><td class="v2-mono">' + esc(f.factura) + '</td><td>' + esc(f.entidad) + '</td><td>' + V2.fechaDia(f.f_factura) +
              (f.dias_desde_factura !== null && f.dias_desde_factura !== undefined
                ? '<div class="v2-tenue">' + V2.num(f.dias_desde_factura) + ' días hábiles</div>'
                : '') +
              '</td><td class="v2-num">' + (f.valor !== null && f.valor !== undefined ? V2.cop(f.valor) : '—') + '</td><td>' +
              V2.etiqueta(lista ? 'LISTA' : 'NO LISTA', lista ? 'verde' : 'rojo') + '</td><td>' + motivosHtml(f) +
              '</td><td class="v2-tenue">' + esc(f.donde) + '</td></tr>'
            );
          }).join('') +
          '</tbody></table></div>'
        : V2.vacio('Nada con esos filtros', 'Pruebe con otra entidad, otro mes o «LISTAS y NO LISTAS».')) +
      (ultimo.recortadas
        ? '<p class="v2-tenue">Se muestran ' + V2.num((ultimo.filas || []).length) + ' de ' + V2.num(t.facturas) + ': escoja una entidad o un mes para ver el resto.</p>'
        : '');
    pintarArmar(cont);
  }

  // ── Paso 2: armar el paquete ─────────────────────────────────────────
  var esperando = null;

  function pintarArmar(cont) {
    var caja = cont.querySelector('#rf-armar');
    if (!caja) return;
    var t = ultimo && ultimo.totales;
    var elegido = filtros.entidad && filtros.mes;
    var listas = elegido && t ? t.listas : 0;
    caja.innerHTML =
      '<p class="v2-tenue">Se arma una carpeta por factura LISTA, con lo del ZIP de net22 (la factura, el documento de la DIAN, ' +
      'el RIPS y el CUV) y sus soportes de Y:. El motor solo lee Y: y net22; no envía nada. Si se corta, se retoma donde quedó.</p>' +
      '<div class="rd-acciones">' +
      (elegido
        ? '<button type="button" class="btn-primary" id="rf-armar-btn"' + (listas ? '' : ' disabled') + '>' + V2.icono('descargar') +
          (listas === 1 ? 'Armar el paquete de la factura LISTA de ' : 'Armar el paquete de las ' + V2.num(listas) + ' facturas LISTAS de ') +
          esc(filtros.entidad) + '</button> '
        : '<span class="v2-tenue">Escoja una entidad y un mes en el paso 1: se arman solo sus facturas LISTAS.</span> ') +
      '<button type="button" class="btn-secondary" id="rf-piloto-btn" title="Arma una factura falsa de COOSALUD en la carpeta PILOTO, para medir el paso. No se radica.">' +
      'Piloto con la factura falsa (COOSALUD)</button></div>';
    V2.pintarIconos(caja);
    var b = caja.querySelector('#rf-armar-btn');
    if (b) b.onclick = function () { armarPaquete(cont, b); };
    caja.querySelector('#rf-piloto-btn').onclick = function () { armarPiloto(cont, this); };
  }

  function armarPaquete(cont, boton) {
    var t = ultimo && ultimo.totales;
    if (!window.confirm('¿Armar el paquete de las ' + (t ? t.listas : 0) + ' facturas LISTAS de ' + filtros.entidad + '?\n\n' +
      'Se crea una carpeta por factura en D:\\USUARIO CARTERA\\Documents\\SIIFA\\RADICACION. No se envía nada.')) return;
    boton.disabled = true;
    api('/radicar-facturas/armar', { method: 'POST', body: { entidad: filtros.entidad, mes: filtros.mes } })
      .then(function (e) { seguirArmado(cont, e); })
      .catch(function (e) {
        boton.disabled = false;
        V2.error(cont.querySelector('#rf-armado'), e);
      });
  }

  function seguirArmado(cont, e) {
    var caja = cont.querySelector('#rf-armado');
    if (!caja) return;
    if (esperando) clearTimeout(esperando);
    if (e.estado === 'ARMANDO') {
      caja.innerHTML = V2.cargando(e.avance || 'Armando…');
      esperando = setTimeout(function () {
        api('/radicar-facturas/armar/estado')
          .then(function (x) { seguirArmado(cont, x); })
          .catch(function (err) { V2.error(caja, err); });
      }, 1500);
      return;
    }
    if (e.estado === 'ERROR') {
      caja.innerHTML = '<div class="v2-estado v2-estado-error" role="alert">No se pudo armar: ' + esc(e.error || 'error sin detalle') + '</div>';
      pintarArmar(cont);
      return;
    }
    if (e.estado === 'LISTO' && e.resultado) caja.innerHTML = resultadoHtml(e.resultado);
    var bl = caja.querySelector('#rf-lista-btn');
    if (bl) bl.onclick = function () { bajarLista(bl); };
    pintarArmar(cont);
  }

  function resultadoHtml(r) {
    if (!r.facturas) return '<p class="v2-tenue">' + esc(r.mensaje || 'No se armó nada.') + '</p>';
    return (
      '<div class="stat-grid">' +
      V2.tarjeta({ etiqueta: 'Armadas', valor: V2.num(r.armadas), tono: r.armadas ? 'verde' : 'gris', pie: 'Carpetas nuevas de este armado' }) +
      V2.tarjeta({ etiqueta: 'Ya estaban', valor: V2.num(r.ya_estaban), tono: 'gris', pie: 'Armadas antes hoy: no se repiten' }) +
      V2.tarjeta({ etiqueta: 'REVISAR', valor: V2.num(r.revisar), tono: r.revisar ? 'rojo' : 'gris', pie: 'Algo faltó o se repitió: la lista dice qué' }) +
      '</div>' +
      '<p>Quedó en <code class="v2-mono">' + esc(r.carpeta) + '</code>' +
      (r.sin_zip ? ' · ' + V2.num(r.sin_zip) + ' sin el ZIP de net22' : '') + '.</p>' +
      (r.lista ? '<button type="button" class="btn-secondary" id="rf-lista-btn">' + V2.icono('descargar') + 'Bajar la lista para el radicador (Excel)</button>' : '')
    );
  }

  function bajarLista(boton) {
    boton.disabled = true;
    api('/radicar-facturas/armar/lista', { blob: true })
      .then(function (r) { V2.bajar(r.blob, 'LISTA_PARA_RADICAR.xlsx'); })
      .catch(function (e) { V2.aviso(e.message, 'error'); })
      .then(function () { boton.disabled = false; });
  }

  function armarPiloto(cont, boton) {
    boton.disabled = true;
    var caja = cont.querySelector('#rf-armado');
    caja.innerHTML = V2.cargando('Armando el piloto con la factura falsa…');
    api('/radicar-facturas/piloto', { method: 'POST' })
      .then(function (p) {
        caja.innerHTML =
          '<div class="rf-resultado" role="status"><p><b>Piloto armado: factura FALSA ' + esc(p.factura) + ' de ' + esc(p.entidad) +
          '. No se radica.</b></p><p>Quedó en <code class="v2-mono">' + esc(p.carpeta) + '</code> con ' + V2.num(p.archivos.length) +
          ' archivos: ' + esc(p.archivos.join(', ')) + '.</p></div>';
      })
      .catch(function (e) { V2.error(caja, e); })
      .then(function () { boton.disabled = false; });
  }

  V2.pantalla('radicar-facturas', { titulo: 'Radicar facturas', mostrar: mostrar });
})();
