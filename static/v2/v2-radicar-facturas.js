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
   COOSALUD (RF-04).
   Paso 3 (fase 3): GET /radicar-facturas/radicar?entidad= dice por dónde se
   radica (la ficha de entidades, sin usuario ni clave) y qué paquetes están
   armados; el radicador radica a mano y marca lo que ya subió con POST
   /radicar-facturas/radicadas (fecha, N° de radicado, nota). Quitar una marca
   (POST /radicadas/{id}/quitar) no la borra. La marca sale «según el
   radicador» hasta que el informe de Y: la vea radicada (RF-07)
   (app/services/radicar_marcas.py). El paso 4 llega en el PR que sigue (G-42).
   Nada de esta pantalla se envía a una entidad. */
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
    {
      n: 3,
      t: 'Radicar',
      d: 'El radicador radica a mano, por el canal de la ficha de entidades, y marca aquí lo que ya subió: la fecha y el número de radicado. ' +
        'Queda «según el radicador» hasta que el informe de Y: la vea radicada.',
      ya: true,
    },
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
        // 09-11-2026 (PN-26): «nuevas», para que no se confunda con «Radicar respuestas a glosas».
        'Radicar facturas nuevas',
        'Un solo flujo para radicar ante cada entidad, por la Res. 2284 de 2023: revisar, armar el paquete, radicar y hacerle ' +
          'seguimiento. Hoy funcionan los pasos 1, 2 y 3: escoja entidad y mes, vea cada factura LISTA o NO LISTA con el porqué, ' +
          'arme el paquete de las LISTAS y marque las que ya radicó.',
        '<a class="btn-secondary" href="#/plazos">Radicación y plazos</a>'
      ) +
      '<section class="v2-caja" aria-label="Los cuatro pasos">' + pasosHtml() + '</section>' +
      '<section class="v2-caja rf-revisar" aria-labelledby="rf-revisar-t"><h2 class="v2-seccion-titulo" id="rf-revisar-t">1. Revisar</h2>' +
      '<div id="rf-filtros">' + V2.cargando('Leyendo las facturas del último informe de Y:…') + '</div>' +
      '<div id="rf-lista"></div></section>' +
      '<section class="v2-caja rf-revisar" aria-labelledby="rf-armar-t"><h2 class="v2-seccion-titulo" id="rf-armar-t">2. Armar paquete</h2>' +
      '<div id="rf-armar"></div><div id="rf-armado" aria-live="polite"></div></section>' +
      '<section class="v2-caja rf-revisar" aria-labelledby="rf-radicar-t"><h2 class="v2-seccion-titulo" id="rf-radicar-t">3. Radicar</h2>' +
      '<div id="rf-radicar"></div><div id="rf-marcado" aria-live="polite"></div></section>';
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
          cargarRadicar(cont);
          return;
        }
        if (!op.entidades.length) {
          caja.innerHTML = V2.vacio(
            'No hay facturas por radicar',
            'El informe del ' + esc(fechaHora(op.generado_en)) + ' no encontró facturas sin radicar en Y: ni en net22.'
          );
          cargarRadicar(cont);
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
            if (k === 'entidad') cargarRadicar(cont);
          };
        });
        cargarLista(cont);
        cargarRadicar(cont);
      })
      .catch(function (e) {
        V2.error(caja, e, function () { cargarOpciones(cont); });
        cargarRadicar(cont);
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

  var estabaArmando = false;

  function seguirArmado(cont, e) {
    var caja = cont.querySelector('#rf-armado');
    if (!caja) return;
    if (esperando) clearTimeout(esperando);
    if (e.estado === 'ARMANDO') {
      estabaArmando = true;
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
    if (e.estado === 'LISTO' && estabaArmando) {
      estabaArmando = false;
      cargarRadicar(cont); // lo recién armado ya se puede radicar
    }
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

  // ── Paso 3: radicar (04-11-2026, RF-10; lo propuso Claude, RF-12) ───────
  // Lo que dice cada situación (app/services/radicar_marcas.py).
  var SITUACION = {
    'POR RADICAR': ['Por radicar', 'azul'],
    'RADICADA SEGÚN EL RADICADOR': ['Radicada según el radicador', 'ambar'],
    'RADICADA Y CONFIRMADA': ['Radicada y confirmada', 'verde'],
    'RADICADA SEGÚN EL INFORME': ['Radicada según el informe', 'verde'],
  };
  // Los mismos estados de la ficha en la Suite Cartera (nucleo/registro.py).
  var ESTADO_FICHA = {
    OPERATIVA: ['Operativa: tiene portal de radicación', 'verde'],
    POR_ARMAR: ['Por armar: solo correo', 'ambar'],
    SIN_DATOS: ['Sin datos de radicación', 'rojo'],
  };
  var radicar = null; // lo último de GET /radicar-facturas/radicar

  function cargarRadicar(cont) {
    var caja = cont.querySelector('#rf-radicar');
    if (!caja) return;
    if (!filtros.entidad) {
      radicar = null;
      caja.innerHTML =
        '<p class="v2-tenue">Escoja una entidad en el paso 1: aquí salen por dónde se radica, sus paquetes armados (de cualquier mes) ' +
        'y lo que ya se radicó.</p>';
      return;
    }
    var entidad = filtros.entidad;
    caja.innerHTML = V2.cargando('Leyendo los paquetes armados de ' + entidad + '…');
    api('/radicar-facturas/radicar?entidad=' + encodeURIComponent(entidad))
      .then(function (d) {
        if (entidad !== filtros.entidad) return; // cambió la entidad mientras tanto
        radicar = d;
        pintarRadicar(cont);
      })
      .catch(function (e) {
        V2.error(caja, e, function () { cargarRadicar(cont); });
      });
  }

  function renglones(texto) {
    return esc(texto).replace(/\n/g, '<br>');
  }

  function canalHtml(d) {
    var c = d.canal || {};
    if (!c.ficha) {
      return (
        '<div class="rf-canal"><p><b>La ficha de entidades no tiene a ' + esc(d.entidad) + '.</b> El motor no sabe por dónde se radica: ' +
        'búsquelo en RADICAR FACTURAS ENTIDADES antes de radicar.</p></div>'
      );
    }
    var link = V2.enlaceSeguro(c.link);
    var datos = [];
    if (link) datos.push(['Portal', '<a href="' + esc(link) + '" target="_blank" rel="noopener noreferrer">' + esc(link) + '</a>']);
    if (c.correo) datos.push(['Correo', renglones(c.correo)]);
    if (c.contacto) datos.push(['Contacto', renglones(c.contacto)]);
    if (c.telefono) datos.push(['Teléfono', renglones(c.telefono)]);
    var est = ESTADO_FICHA[c.estado];
    return (
      '<div class="rf-canal"><h3>Por dónde se radica ante ' + esc(c.ficha) + '</h3>' +
      (est ? '<p>' + V2.etiqueta(est[0], est[1]) + '</p>' : '') +
      (datos.length
        ? '<dl>' + datos.map(function (x) { return '<dt>' + x[0] + '</dt><dd>' + x[1] + '</dd>'; }).join('') + '</dl>'
        : '<p>La ficha no dice por dónde se radica: búsquelo en RADICAR FACTURAS ENTIDADES.</p>') +
      '<p class="v2-tenue">De la ficha de entidades de la Suite Cartera (RADICAR FACTURAS ENTIDADES). El usuario y la clave no salen en esta pantalla.</p></div>'
    );
  }

  function paqueteHtml(f) {
    var notas = (f.revisar || []).map(function (x) { return String(x).replace(/^REVISAR:\s*/, ''); });
    return (
      '<div>Armado el ' + V2.fechaDia(f.armado) + ' · ' + V2.num(f.n_archivos) + (f.n_archivos === 1 ? ' archivo' : ' archivos') + '</div>' +
      (f.estado_paquete === 'REVISAR' ? V2.etiqueta('REVISAR', 'rojo') : '') +
      (notas.length ? '<ul class="rf-motivos">' + notas.map(function (x) { return '<li>' + esc(x) + '</li>'; }).join('') + '</ul>' : '')
    );
  }

  function radicacionHtml(f) {
    var partes = [];
    var m = f.marca;
    if (m) {
      partes.push(
        '<div>' + V2.fechaDia(m.fecha_radicacion) + (m.radicado ? ' · N° ' + esc(m.radicado) : ' · sin N° de radicado') + '</div>' +
          '<div class="v2-tenue">Marcó ' + esc(m.marcada_por || '—') + (m.observacion ? ' · ' + esc(m.observacion) : '') + '</div>'
      );
    }
    var inf = f.informe || {};
    if (inf.estado === 'RADICADA') {
      partes.push(
        '<div class="v2-tenue">El informe de Y: la ve radicada: ' + esc(inf.por_que) +
          (inf.f_radicacion ? ' (' + V2.fechaDia(inf.f_radicacion) + ')' : '') + '.</div>'
      );
    } else if (m && radicar && radicar.informe_confirma) {
      var delInforme = String(radicar.informe_generado_en || '').slice(0, 10);
      partes.push(
        '<div class="v2-tenue">' +
          (delInforme > String(m.fecha_radicacion || '')
            ? 'El informe de Y: del ' + V2.fechaDia(delInforme) + ' todavía no la ve radicada.'
            : 'Se confirma cuando el informe de Y: se actualice y la vea radicada.') +
          '</div>'
      );
    }
    return partes.join('') || '—';
  }

  function pintarRadicar(cont) {
    var caja = cont.querySelector('#rf-radicar');
    var d = radicar;
    if (!caja || !d) return;
    var t = d.totales;
    var fuente = 'GET /radicar-facturas/radicar · los _ARMADO.json del paso 2 y las marcas del radicador';
    var puede = V2.puedeEditar();
    var confirmadas = t.confirmadas + t.solo_informe;
    var avisoInforme = !d.hay_informe
      ? 'Sin informe de Y:, ninguna marca se puede confirmar.'
      : !d.informe_confirma
      ? 'El informe de Y: del ' + fechaHora(d.informe_generado_en) + ' es de antes de este paso y no confirma las marcas: actualícelo en «Radicación y plazos».'
      : '';
    caja.innerHTML =
      canalHtml(d) +
      '<div class="stat-grid">' +
      V2.tarjeta({
        etiqueta: 'Por radicar',
        valor: V2.num(t.por_radicar),
        plata: t.valor_por_radicar,
        tono: t.por_radicar ? 'azul' : 'gris',
        pie: 'Armadas y sin marca',
        fuente: fuente,
      }) +
      V2.tarjeta({
        etiqueta: 'Según el radicador',
        valor: V2.num(t.marcadas),
        tono: t.marcadas ? 'ambar' : 'gris',
        pie: 'Marcadas: falta que el informe de Y: las vea',
        fuente: fuente,
      }) +
      V2.tarjeta({
        etiqueta: 'Confirmadas',
        valor: V2.num(confirmadas),
        tono: confirmadas ? 'verde' : 'gris',
        pie: 'El informe de Y: ya las ve radicadas' + (t.solo_informe ? ' (' + V2.num(t.solo_informe) + ' sin marca)' : ''),
        fuente: fuente + ' · el informe de Y: del ' + fechaHora(d.informe_generado_en),
      }) +
      '</div>' +
      (avisoInforme ? '<p class="v2-tenue">' + esc(avisoInforme) + '</p>' : '') +
      (t.paquetes
        ? '<p class="v2-tenue">Los paquetes de ' + esc(d.entidad) + ' están en <code class="v2-mono">' + esc(d.carpeta) + '</code>, una carpeta por fecha de armado. ' +
          'La marca solo queda en el motor: no envía nada.</p>' +
          (puede && t.por_radicar
            ? '<div class="rd-acciones rf-acciones"><button type="button" class="btn-primary" id="rf-marcar-btn" disabled>' + V2.icono('ok') +
              '<span class="rf-marcar-txt">Marcar como radicadas las elegidas</span></button>' +
              '<span class="v2-tenue" id="rf-elegidas">Elija en la tabla las que ya subió.</span></div>'
            : '') +
          '<div class="tbl-wrap" style="max-height:620px"><table class="v2-tabla v2-tabla-densa"><thead><tr>' +
          '<th>' + (puede && t.por_radicar ? '<input type="checkbox" id="rf-todas" aria-label="Elegir todas las por radicar"/>' : '') + '</th>' +
          '<th>Factura</th><th>Fecha de la factura</th><th class="v2-num">Valor</th><th>Paquete</th><th>Estado</th><th>Radicación</th><th></th>' +
          '</tr></thead><tbody>' +
          d.filas.map(function (f, i) {
            var s = SITUACION[f.situacion] || [f.situacion, 'gris'];
            var elegible = puede && f.situacion === 'POR RADICAR';
            return (
              '<tr><td>' + (elegible ? '<input type="checkbox" class="rf-elegir" value="' + esc(f.factura) + '" aria-label="Elegir ' + esc(f.factura) + '"/>' : '') +
              '</td><td class="v2-mono">' + esc(f.factura) + '</td><td>' + V2.fechaDia(f.f_factura) + '</td><td class="v2-num">' +
              (f.valor !== null && f.valor !== undefined ? V2.cop(f.valor) : '—') + '</td><td>' + paqueteHtml(f) + '</td><td>' +
              V2.etiqueta(s[0], s[1]) + '</td><td>' + radicacionHtml(f) + '</td><td>' +
              (puede && f.marca ? '<button type="button" class="btn-secondary" data-quitar="' + i + '">Quitar la marca</button>' : '') +
              '</td></tr>'
            );
          }).join('') +
          '</tbody></table></div>' +
          (d.recortadas ? '<p class="v2-tenue">Se muestran ' + V2.num(d.filas.length) + ' de ' + V2.num(t.paquetes) + '.</p>' : '')
        : V2.vacio(
            'Todavía no hay paquetes armados de ' + d.entidad,
            'Ármelos en el paso 2: se arma una carpeta por factura LISTA y aquí salen para radicarlas.'
          ));
    V2.pintarIconos(caja);
    var boton = caja.querySelector('#rf-marcar-btn');
    var casillas = Array.prototype.slice.call(caja.querySelectorAll('input.rf-elegir'));
    function elegidas() {
      return casillas.filter(function (x) { return x.checked; }).map(function (x) { return x.value; });
    }
    function alElegir() {
      var n = elegidas().length;
      if (!boton) return;
      boton.disabled = !n;
      boton.querySelector('.rf-marcar-txt').textContent =
        n === 1 ? 'Marcar como radicada la factura elegida' : n ? 'Marcar como radicadas las ' + n + ' facturas elegidas' : 'Marcar como radicadas las elegidas';
      caja.querySelector('#rf-elegidas').textContent = n
        ? (n === 1 ? '1 elegida' : n + ' elegidas') + ' de ' + casillas.length + ' por radicar.'
        : 'Elija en la tabla las que ya subió.';
      var todas = caja.querySelector('#rf-todas');
      if (todas) todas.checked = n === casillas.length && n > 0;
    }
    casillas.forEach(function (x) { x.onchange = alElegir; });
    var todas = caja.querySelector('#rf-todas');
    if (todas) {
      todas.onchange = function () {
        var si = this.checked;
        casillas.forEach(function (x) { x.checked = si; });
        alElegir();
      };
    }
    if (boton) boton.onclick = function () { marcarElegidas(cont, elegidas()); };
    Array.prototype.forEach.call(caja.querySelectorAll('[data-quitar]'), function (b) {
      b.onclick = function () { quitarMarca(cont, d.filas[Number(b.getAttribute('data-quitar'))]); };
    });
  }

  // Una ventana con su formulario (como la de la bandeja): `enviar(form)`
  // devuelve una promesa; si falla, el error sale en la misma ventana.
  function dialogo(titulo, cuerpo, textoBoton, enviar, peligro) {
    var v = V2.ventana(
      titulo,
      '<form class="fx-form">' + cuerpo + '<div class="v2-error oculto" role="alert"></div>' +
        '<div class="v2-ventana-pie"><button type="button" class="btn-secondary" data-cancelar>Cancelar</button>' +
        '<button type="submit" class="' + (peligro ? 'btn-peligro' : 'btn-primary') + '">' + esc(textoBoton) + '</button></div></form>'
    );
    var form = v.cuerpo.querySelector('form');
    var err = form.querySelector('.v2-error');
    form.querySelector('[data-cancelar]').onclick = v.cerrar;
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      err.classList.add('oculto');
      var b = form.querySelector('[type="submit"]');
      b.disabled = true;
      Promise.resolve()
        .then(function () { return enviar(form); })
        .then(function () { v.cerrar(); })
        .catch(function (ex) {
          err.textContent = (ex && ex.message) || String(ex);
          err.classList.remove('oculto');
        })
        .then(function () { b.disabled = false; });
    });
    return v;
  }

  function marcarElegidas(cont, facturas) {
    if (!facturas.length || !radicar) return;
    var n = facturas.length;
    var hoy = V2.hoyISO();
    var entidad = radicar.entidad;
    dialogo(
      n === 1 ? 'Marcar como radicada' : 'Marcar ' + n + ' facturas como radicadas',
      '<p>' + (n === 1 ? 'La factura <b>' + esc(facturas[0]) + '</b>' : '<b>' + n + ' facturas</b>') + ' de <b>' + esc(entidad) + '</b>. ' +
        'Solo queda en el motor: no envía nada. Sale «según el radicador» hasta que el informe de Y: la vea radicada.</p>' +
        '<div class="v2-fila"><label class="v2-campo">Fecha de radicación<input name="fecha" type="date" required max="' + hoy + '" value="' + hoy + '"/></label>' +
        '<label class="v2-campo">N° de radicado o comprobante<input name="radicado" maxlength="120" autocomplete="off" placeholder="El que dio el portal"/></label></div>' +
        '<label class="v2-campo">Observación (opcional)<textarea name="obs" maxlength="500" placeholder="Canal, correo de confirmación…"></textarea></label>',
      n === 1 ? 'Marcar radicada' : 'Marcar las ' + n + ' radicadas',
      function (form) {
        if (!form.fecha.value) throw new Error('Escriba la fecha de radicación.');
        return api('/radicar-facturas/radicadas', {
          method: 'POST',
          body: {
            entidad: entidad,
            facturas: facturas,
            fecha_radicacion: form.fecha.value,
            radicado: form.radicado.value.trim(),
            observacion: form.obs.value.trim(),
          },
        }).then(function (r) {
          cont.querySelector('#rf-marcado').innerHTML = resultadoMarcarHtml(r);
          V2.aviso(
            r.marcadas.length === 1 ? 'Quedó marcada 1 factura como radicada.' : 'Quedaron marcadas ' + r.marcadas.length + ' facturas como radicadas.',
            r.marcadas.length ? 'ok' : 'info'
          );
          cargarRadicar(cont);
        });
      }
    );
  }

  function resultadoMarcarHtml(r) {
    var otras = (r.ya_estaban || []).concat(r.rechazadas || []);
    return (
      '<div class="rf-resultado" role="status"><p><b>Marcadas como radicadas: ' + V2.num(r.marcadas.length) + '.</b>' +
      (r.marcadas.length ? ' ' + esc(r.marcadas.join(', ')) + '.' : '') + '</p>' +
      (otras.length
        ? '<p>No se marcaron ' + V2.num(otras.length) + ':</p><ul class="rf-motivos">' +
          otras.map(function (x) { return '<li><b>' + esc(x.factura) + '</b>: ' + esc(x.motivo) + '</li>'; }).join('') + '</ul>'
        : '') +
      '</div>'
    );
  }

  function quitarMarca(cont, f) {
    if (!f || !f.marca) return;
    dialogo(
      'Quitar la marca de ' + f.factura,
      '<p>Deja de salir como radicada por el radicador. La marca no se borra: queda quién la quitó, cuándo y por qué.</p>' +
        '<label class="v2-campo">Por qué se quita<input name="motivo" required minlength="3" maxlength="300" autocomplete="off"/></label>',
      'Quitar la marca',
      function (form) {
        var motivo = form.motivo.value.trim();
        if (motivo.length < 3) throw new Error('Escriba por qué se quita la marca.');
        return api('/radicar-facturas/radicadas/' + f.marca.id + '/quitar', { method: 'POST', body: { motivo: motivo } }).then(function () {
          cont.querySelector('#rf-marcado').innerHTML = '';
          V2.aviso('Se quitó la marca de ' + f.factura + '.', 'ok');
          cargarRadicar(cont);
        });
      },
      true
    );
  }

  V2.pantalla('radicar-facturas', { titulo: 'Radicar facturas nuevas', mostrar: mostrar });
})();
