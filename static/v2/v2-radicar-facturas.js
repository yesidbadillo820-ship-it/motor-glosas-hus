/* Radicar facturas — un solo flujo de cuatro pasos (04-11-2026, RF-10 y RF-11).

   Yesid, 04-11-2026: «Un solo flujo de 4 pasos. Recomiendo esto 100%»:
   1. Revisar → 2. Armar paquete → 3. Radicar → 4. Seguimiento. Para el primero:
   «Escoger entidad/mes y ver facturas LISTA o NO LISTA con el porqué».

   Esta fase trae el paso 1. Las facturas salen del último «Informe de lo
   radicado en Y:» («Radicación y plazos» → «Actualizar el informe»), con
   GET /radicar-facturas/opciones y /radicar-facturas/revisar
   (app/services/radicar_facturas.py). Los pasos 2 a 4 se ven en la línea de
   pasos con lo que van a hacer; llegan en los PR que siguen, uno por fase
   (G-42). Esta pantalla no envía, no mueve y no copia nada. */
(function () {
  'use strict';
  var esc = V2.esc;
  var api = V2.api;

  var PASOS = [
    { n: 1, t: 'Revisar', d: 'Escoja entidad y mes: cada factura LISTA o NO LISTA, con el porqué.' },
    {
      n: 2,
      t: 'Armar paquete',
      d: 'Una carpeta por factura, con los nombres del Anexo Técnico 2, en D:\\USUARIO CARTERA\\Documents\\SIIFA\\RADICACION\\<ENTIDAD>\\<fecha>. ' +
        'Llega en el próximo PR, con el piloto de la factura falsa en el formato de COOSALUD.',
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
          '<li class="rd-paso ' + (hoy ? 'rd-azul' : 'rf-paso-luego') + '"' + (hoy ? ' aria-current="step"' : '') + '>' +
          '<span class="rd-paso-k">Paso ' + p.n + (hoy ? '' : ' · próximamente') + '</span>' +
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
          'seguimiento. Hoy funciona el paso 1: escoja entidad y mes y vea cada factura LISTA o NO LISTA, con el porqué.',
        '<a class="btn-secondary" href="#/plazos">Radicación y plazos</a>'
      ) +
      '<section class="v2-caja" aria-label="Los cuatro pasos">' + pasosHtml() + '</section>' +
      '<section class="v2-caja rf-revisar" aria-labelledby="rf-revisar-t"><h2 class="v2-seccion-titulo" id="rf-revisar-t">1. Revisar</h2>' +
      '<div id="rf-filtros">' + V2.cargando('Leyendo las facturas del último informe de Y:…') + '</div>' +
      '<div id="rf-lista"></div></section>';
    cargarOpciones(cont);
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
  }

  V2.pantalla('radicar-facturas', { titulo: 'Radicar facturas', mostrar: mostrar });
})();
