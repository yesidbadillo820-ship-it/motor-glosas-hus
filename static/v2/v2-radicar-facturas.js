/* Radicar facturas — un solo flujo de cuatro pasos (04-11-2026, RF-10 y RF-11).

   Yesid, 04-11-2026: «Un solo flujo de 4 pasos. Recomiendo esto 100%»:
   1. Revisar → 2. Armar paquete → 3. Radicar → 4. Seguimiento. Para el primero:
   «Escoger entidad/mes y ver facturas LISTA o NO LISTA con el porqué».

   Paso 1 (fase 1, #1076): las facturas salen del último «Informe de lo
   radicado en Y:» («Radicación y plazos» → «Actualizar el informe»), con
   GET /radicar-facturas/opciones y /radicar-facturas/revisar
   (app/services/radicar_facturas.py).
   Paso 2 (fase 2): POST /radicar-facturas/armar arma, en segundo plano, una
   carpeta por factura LISTA en la carpeta de los paquetes, con lo del ZIP de
   la factura y sus soportes de Y: (app/services/armar_paquete.py);
   GET /radicar-facturas/armar/estado dice cómo va y /armar/lista?entidad= baja
   la lista para el radicador. POST /radicar-facturas/piloto arma los pilotos:
   una factura falsa por entidad (RF-04; ver el 17-11-2026, más abajo).
   Paso 3 (fase 3): GET /radicar-facturas/radicar?entidad= dice por dónde se
   radica (la ficha de entidades, sin usuario ni clave) y qué paquetes están
   armados; el radicador radica a mano y marca lo que ya subió con POST
   /radicar-facturas/radicadas (fecha, N° de radicado, nota). Quitar una marca
   (POST /radicadas/{id}/quitar) no la borra. La marca sale «según el
   radicador» hasta que el informe de Y: la vea radicada (RF-07)
   (app/services/radicar_marcas.py). El paso 4 llega en el PR que sigue (G-42).
   Nada de esta pantalla se envía a una entidad.

   11-11-2026, los ocho arreglos de la prueba y error del 10-11 (Yesid: «Sigue
   con todos los arreglos»):
   1. lo que ya tiene paquete armado sale «ARMADA» y lo que el radicador ya
      marcó, «RADICADA SEGÚN EL RADICADOR»; ninguna cuenta como lista por armar,
      y el paso 2 no la arma otra vez (hay una casilla para volver a armar);
   2. si el informe de Y: no es de hoy, un aviso amarillo lo dice (los días
      hábiles ya los cuenta el motor a hoy);
   3. el resultado del armado dice de qué entidad y de qué mes es y quién lo
      pidió, y solo sale con esa entidad escogida; si otra persona está armando,
      se dice; la lista se baja por entidad, con su nombre;
   4. cada entidad sale una sola vez (lo resuelve el motor);
   5. se busca una factura por su número y se baja la tabla a Excel, sin el tope
      de 3.000; al marcar muchas, la pantalla las manda de a 500;
   7. el rol de consulta ya no la tiene en el menú; si llega por la dirección,
      se le dice que es una pantalla de trabajo;
   8. los menores: las cuentas del selector son las de lo escogido, el singular
      de la pregunta, la carpeta de verdad, los miles con punto y qué quiere
      decir «LISTA».
   (El 6 es de la lista en Excel: app/services/armar_paquete.py.)

   17-11-2026, el primer recorrido con las carpetas de verdad. Yesid reescribió
   la tarjeta del paso 2: «Una carpeta por factura LISTA, con lo del ZIP de:
   (las carpetas de mes de \\Prime\radicacion_2026) y los soportes de: (las
   mismas) en D:\USUARIO CARTERA\Documents\PRUEBAS PILOTOS\RADICACION\
   <ENTIDAD>\<fecha>. Primero, los pilotos con la facturas falsas de todas las
   entidades». Con eso:
   - la tarjeta y el paso 2 dicen de dónde sale cada cosa: el ZIP de la
     factura, de su carpeta de Y: (si ahí no está, de net22), y la carpeta
     nueva de los paquetes;
   - el botón del piloto arma una factura falsa por cada entidad de la ficha;
   - en el paso 3, la factura falsa sale con la etiqueta PILOTO. */
(function () {
  'use strict';
  var esc = V2.esc;
  var api = V2.api;

  // La carpeta que escribió Yesid el 17-11-2026 (antes, la de RF-10: …\SIIFA\RADICACION).
  // Si el equipo arma en otra, el motor lo dice en /opciones.
  var CARPETA_PAQUETES = 'D:\\USUARIO CARTERA\\Documents\\PRUEBAS PILOTOS\\RADICACION';
  // Y: con su nombre de red (G-10). Si el equipo lee otra, el motor lo dice en /opciones.
  var CARPETA_SOPORTES = '\\\\Prime\\radicacion_2026';
  function carpetaPaquetes() {
    return (opciones && opciones.carpeta_paquetes) || CARPETA_PAQUETES;
  }
  function carpetaSoportes() {
    var c = (opciones && opciones.carpeta_soportes) || '';
    // Solo si es una carpeta de red: en una copia de prueba el índice vive en otra parte.
    return /^\\\\/.test(c) ? c : CARPETA_SOPORTES;
  }
  // La tarjeta del paso 2, como la reescribió Yesid el 17-11-2026.
  function textoPaso2() {
    return (
      'Una carpeta por factura LISTA, con lo del ZIP y los soportes de las carpetas de mes de ' + carpetaSoportes() +
      ' (Y:), en ' + carpetaPaquetes() + '\\<ENTIDAD>\\<fecha>. ' +
      'Primero, los pilotos con las facturas falsas de todas las entidades.'
    );
  }
  var PASOS = [
    { n: 1, t: 'Revisar', d: 'Escoja entidad y mes: cada factura LISTA o NO LISTA, con el porqué.', ya: true },
    {
      n: 2,
      t: 'Armar paquete',
      d: textoPaso2,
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
    ['', 'Todas'],
    ['LISTA', 'Solo las LISTAS por armar'],
    ['ARMADA', 'Solo las ya armadas o radicadas'],
    ['NO LISTA', 'Solo las NO LISTAS'],
  ];
  // Lo mismo que dice el Excel del paso 1 (app/services/radicar_facturas.py).
  var QUE_ES_LISTA =
    'LISTA quiere decir: está en la carpeta de Facturación de Y:, trae el XML, el RIPS y el CUV, sus nombres cumplen el Anexo Técnico 2 ' +
    'y no han pasado 22 días hábiles desde la factura. El motor no mira los soportes médicos ni lo que pide cada entidad.';
  // Lo que el motor deja marcar de una vez (radicar_marcas.TOPE_POR_MARCA).
  var TANDA = 500;
  var filtros = { entidad: '', mes: '', ver: '', buscar: '' };
  var opciones = null; // lo último de GET /radicar-facturas/opciones
  var ultimo = null; // lo último de GET /radicar-facturas/revisar
  var ultimoDe = null; // la entidad y el mes con que se pidió
  var deNuevo = false; // la casilla «volver a armar las que ya tienen paquete»

  // La respuesta que llega tarde no pisa a la del último pedido.
  var turnos = {};
  function turno(cual) {
    turnos[cual] = (turnos[cual] || 0) + 1;
    return turnos[cual];
  }
  function esElUltimo(cual, n) {
    return turnos[cual] === n;
  }

  function fechaHora(iso) {
    if (!iso) return '—';
    var m = String(iso).match(/^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})/);
    return m ? m[3] + '/' + m[2] + '/' + m[1] + ' ' + m[4] + ':' + m[5] : V2.fechaDia(iso);
  }

  function mesTexto(clave) {
    var m = ((opciones && opciones.meses) || []).filter(function (x) { return x.clave === clave; })[0];
    return m ? m.texto : clave === 'sin-mes' ? 'Sin mes' : clave || '';
  }

  function haceCuanto(dias) {
    return dias === 1 ? 'ayer' : 'hace ' + V2.num(dias) + ' días';
  }

  function pasosHtml() {
    return (
      '<ol class="rd-camino rf-pasos" aria-label="Los cuatro pasos de la radicación">' +
      PASOS.map(function (p) {
        var hoy = p.n === 1;
        return (
          '<li class="rd-paso ' + (p.ya ? 'rd-azul' : 'rf-paso-luego') + '"' + (hoy ? ' aria-current="step"' : '') + '>' +
          '<span class="rd-paso-k">Paso ' + p.n + (p.ya ? '' : ' · próximamente') + '</span>' +
          '<span class="rf-paso-t">' + esc(p.t) + '</span><small>' + esc(typeof p.d === 'function' ? p.d() : p.d) + '</small></li>'
        );
      }).join('') +
      '</ol>'
    );
  }

  function mostrar(cont, params) {
    if (params && params.get('entidad')) filtros.entidad = params.get('entidad');
    if (params && params.get('mes')) filtros.mes = params.get('mes');
    filtros.buscar = '';
    opciones = ultimo = ultimoDe = radicar = armado = null;
    avisoOcupado = '';
    deNuevo = false;
    if (!V2.puedeEditar()) {
      // 10-11-2026: al rol de consulta le salía «No se pudo cargar» con un
      // «Reintentar» que no servía, y debajo los pasos 2 y 3 con sus botones.
      cont.innerHTML =
        V2.cabeza('Radicar facturas nuevas', 'Aquí se arman los paquetes de las facturas y se marca lo que ya se radicó ante cada entidad.') +
        '<section class="v2-caja">' +
        V2.vacio(
          'Esta pantalla es de trabajo',
          'La usan gestor, coordinación y administración. Con el rol de consulta no se arma ni se marca nada.'
        ) +
        '</section>';
      return;
    }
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
    cargarOpciones(cont, true);
    pintarArmar(cont);
    preguntarArmado(cont);
  }

  // ── Paso 1: revisar ──────────────────────────────────────────────────
  function opcionesHtml(lista, elegido, valor, texto) {
    return lista.map(function (x) {
      var v = valor(x);
      return '<option value="' + esc(v) + '"' + (v === elegido ? ' selected' : '') + '>' + esc(texto(x)) + '</option>';
    }).join('');
  }

  function consulta(conVer) {
    return (
      '?entidad=' + encodeURIComponent(filtros.entidad) + '&mes=' + encodeURIComponent(filtros.mes) +
      (conVer && filtros.ver ? '&ver=' + encodeURIComponent(filtros.ver) : '') +
      (conVer && filtros.buscar ? '&buscar=' + encodeURIComponent(filtros.buscar) : '')
    );
  }

  // El armazón de los filtros se pinta una vez: al refrescar las cuentas no se
  // toca el buscador (el que está escribiendo no pierde el cursor).
  function armazonDeFiltros(cont, caja) {
    caja.innerHTML =
      '<p class="v2-tenue" id="rf-informe"></p><div id="rf-informe-viejo"></div>' +
      '<div class="v2-filtros">' +
      '<select class="v2-control" id="rf-entidad" aria-label="Entidad"></select>' +
      '<select class="v2-control" id="rf-mes" aria-label="Mes"></select>' +
      '<select class="v2-control" id="rf-ver" aria-label="Ver">' +
      opcionesHtml(VER, filtros.ver, function (v) { return v[0]; }, function (v) { return v[1]; }) +
      '</select>' +
      '<input class="v2-control" id="rf-buscar" type="search" autocomplete="off" maxlength="40" ' +
      'placeholder="Buscar una factura por su número" aria-label="Buscar una factura por su número" value="' + esc(filtros.buscar) + '"/>' +
      '<button type="button" class="btn-secondary" id="rf-excel" title="Baja todas las facturas de lo que está escogido, sin el tope de la pantalla.">' +
      V2.icono('descargar') + 'Bajar a Excel</button></div>';
    V2.pintarIconos(caja);
    caja.querySelector('#rf-entidad').onchange = function () {
      filtros.entidad = this.value;
      deNuevo = false;
      cargarOpciones(cont, true);
      pintarArmado(cont);
    };
    caja.querySelector('#rf-mes').onchange = function () {
      filtros.mes = this.value;
      deNuevo = false;
      cargarOpciones(cont, false);
    };
    caja.querySelector('#rf-ver').onchange = function () {
      filtros.ver = this.value;
      cargarLista(cont);
    };
    var espera = null;
    var buscar = caja.querySelector('#rf-buscar');
    function buscarYa() {
      clearTimeout(espera);
      if (filtros.buscar === buscar.value.trim()) return;
      filtros.buscar = buscar.value.trim();
      cargarLista(cont);
    }
    buscar.oninput = function () {
      clearTimeout(espera);
      espera = setTimeout(buscarYa, 400);
    };
    buscar.onkeydown = function (e) {
      if (e.key === 'Enter') buscarYa();
    };
    caja.querySelector('#rf-excel').onclick = function () { bajarExcel(this); };
  }

  function llenarFiltros(cont, caja, op) {
    if (!caja.querySelector('#rf-entidad')) armazonDeFiltros(cont, caja);
    caja.querySelector('#rf-informe').textContent =
      'Del informe de Y: del ' + fechaHora(op.generado_en) + '. Para traer lo nuevo, actualice el informe en «Radicación y plazos». ' +
      'El mes es el de la carpeta de Y:; sin carpeta de mes, el de la factura.';
    // 10-11-2026: con un informe de dos semanas la pantalla no avisaba nada.
    caja.querySelector('#rf-informe-viejo').innerHTML =
      op.informe_dias >= 1
        ? '<div class="rf-aviso" role="status"><b>El informe de Y: es de ' + haceCuanto(op.informe_dias) + '.</b> Los días hábiles sí están contados a hoy, ' +
          'pero lo que Facturación dejó en Y: o lo que se radicó después de ese día no sale aquí. Actualícelo en ' +
          '<a href="#/plazos">Radicación y plazos</a> antes de armar.</div>'
        : '';
    var total = op.entidades.reduce(function (s, e) { return s + e.facturas; }, 0);
    caja.querySelector('#rf-entidad').innerHTML =
      '<option value="">Todas las entidades (' + V2.num(total) + ')</option>' +
      opcionesHtml(op.entidades, filtros.entidad, function (e) { return e.nombre; }, function (e) {
        return (
          e.nombre + ' · ' + V2.num(e.facturas) +
          (e.listas ? ' (' + V2.num(e.listas) + (e.listas === 1 ? ' lista por armar)' : ' listas por armar)') : '')
        );
      });
    caja.querySelector('#rf-mes').innerHTML =
      '<option value="">Todos los meses</option>' +
      opcionesHtml(op.meses, filtros.mes, function (m) { return m.clave; }, function (m) { return m.texto + ' · ' + V2.num(m.facturas); });
    // Las carpetas de verdad de este equipo en la tarjeta del paso 2.
    var paso2 = cont.querySelector('.rf-pasos li:nth-child(2) small');
    if (paso2) paso2.textContent = textoPaso2();
  }

  // `conRadicar`: al entrar y al cambiar de entidad, también se trae el paso 3.
  function cargarOpciones(cont, conRadicar) {
    var caja = cont.querySelector('#rf-filtros');
    if (!caja) return;
    var n = turno('opciones');
    api('/radicar-facturas/opciones' + (filtros.entidad || filtros.mes ? consulta(false) : ''))
      .then(function (op) {
        if (!esElUltimo('opciones', n) || !cont.contains(caja)) return;
        opciones = op;
        if (!op.hay_informe) {
          ultimo = null;
          caja.innerHTML = V2.vacio(
            'Todavía no hay un informe de Y:',
            'Abra <a href="#/plazos">Radicación y plazos</a> y pulse «Actualizar el informe». Cuando termine, aquí salen las facturas que faltan por radicar.'
          );
          cont.querySelector('#rf-lista').innerHTML = '';
          pintarArmar(cont);
          if (conRadicar) cargarRadicar(cont);
          return;
        }
        if (!op.entidades.length) {
          ultimo = null;
          caja.innerHTML = V2.vacio(
            'No hay facturas por radicar',
            'El informe del ' + esc(fechaHora(op.generado_en)) + ' no encontró facturas sin radicar en Y: ni en net22.'
          );
          cont.querySelector('#rf-lista').innerHTML = '';
          pintarArmar(cont);
          if (conRadicar) cargarRadicar(cont);
          return;
        }
        // El motor devuelve lo escogido con su nombre de hoy (un enlace viejo
        // puede traer el de la carpeta de Y: o el del DGH).
        if (op.entidad !== undefined && op.entidad !== null) filtros.entidad = op.entidad;
        var nombres = op.entidades.map(function (e) { return e.nombre; });
        if (filtros.entidad && nombres.indexOf(filtros.entidad) < 0) filtros.entidad = '';
        var meses = op.meses.map(function (m) { return m.clave; });
        if (filtros.mes && meses.indexOf(filtros.mes) < 0) filtros.mes = '';
        llenarFiltros(cont, caja, op);
        cargarLista(cont);
        if (conRadicar) cargarRadicar(cont);
      })
      .catch(function (e) {
        if (!esElUltimo('opciones', n) || !cont.contains(caja)) return;
        V2.error(caja, e, function () { cargarOpciones(cont, conRadicar); });
        if (conRadicar) cargarRadicar(cont);
      });
  }

  function cargarLista(cont) {
    var caja = cont.querySelector('#rf-lista');
    if (!caja) return;
    var n = turno('lista');
    var pedido = { entidad: filtros.entidad, mes: filtros.mes };
    if (!ultimo) caja.innerHTML = V2.cargando('Revisando las facturas…');
    pintarArmar(cont); // mientras llega lo de la entidad nueva, el botón espera
    api('/radicar-facturas/revisar' + consulta(true))
      .then(function (d) {
        if (!esElUltimo('lista', n) || !cont.contains(caja)) return;
        ultimo = d;
        ultimoDe = pedido;
        pintarLista(cont);
      })
      .catch(function (e) {
        if (!esElUltimo('lista', n) || !cont.contains(caja)) return;
        V2.error(caja, e, function () { cargarLista(cont); });
      });
  }

  function bajarExcel(boton) {
    var antes = boton.innerHTML;
    boton.disabled = true;
    boton.textContent = 'Armando el Excel…';
    api('/radicar-facturas/revisar/excel' + consulta(true), { blob: true })
      .then(function (r) { V2.bajar(r.blob, r.nombre || 'POR_RADICAR.xlsx'); })
      .catch(function (e) { V2.aviso(e.message, 'error'); })
      .then(function () {
        boton.disabled = false;
        boton.innerHTML = antes;
      });
  }

  // P-184 (Yesid, 09-12-2026, G-73): las LISTAS a 2 o 3 días de pasar los 22 días
  // hábiles van primero y en amarillo; el motor las marca (`urgente`) y las ordena.
  var DIAS_DE_AVISO = 3;
  function quedanTexto(n) {
    if (n === 0) return 'Hoy es el último día hábil';
    return 'Le ' + (n === 1 ? 'queda 1 día hábil' : 'quedan ' + V2.num(n) + ' días hábiles');
  }

  // El grupo de la fila: lo dice el motor; si no viene, el de su estado.
  function grupoDe(f) {
    return f.grupo || (f.estado === 'LISTA' ? 'lista' : 'no_lista');
  }

  function motivosHtml(f) {
    if (!f.motivos || !f.motivos.length) {
      return f.estado === 'LISTA' ? '<span class="v2-tenue" title="' + esc(QUE_ES_LISTA) + '">Completa y a tiempo</span>' : '—';
    }
    return '<ul class="rf-motivos">' + f.motivos.map(function (m) { return '<li>' + esc(m) + '</li>'; }).join('') + '</ul>';
  }

  // 10-11-2026: lo que ya se armó o se marcó radicado seguía saliendo «LISTA».
  function estadoHtml(f) {
    var g = grupoDe(f);
    if (g === 'lista') return V2.etiqueta('LISTA', 'verde');
    if (g === 'armada') {
      return V2.etiqueta('ARMADA', 'azul') + '<div class="v2-tenue">Paquete del ' + V2.fechaDia(f.armado) + '</div>';
    }
    if (g === 'marcada') {
      return (
        V2.etiqueta('RADICADA SEGÚN EL RADICADOR', 'ambar') +
        '<div class="v2-tenue">' + (f.marca_fecha ? 'El ' + V2.fechaDia(f.marca_fecha) : '') +
        (f.marca_radicado ? ' · N° ' + esc(f.marca_radicado) : '') + '</div>'
      );
    }
    return V2.etiqueta('NO LISTA', 'rojo') + (f.armado ? '<div class="v2-tenue">Tiene paquete del ' + V2.fechaDia(f.armado) + '</div>' : '');
  }

  function pintarLista(cont) {
    var caja = cont.querySelector('#rf-lista');
    if (!ultimo || !caja) return;
    var t = ultimo.totales;
    var fuente = 'GET /radicar-facturas/revisar · del informe de Y: del ' + fechaHora(ultimo.generado_en) + ', con los días hábiles contados a hoy';
    var filas = ultimo.filas || [];
    var armadas = t.armadas || 0;
    var marcadas = t.marcadas || 0;
    var encontradas = ultimo.encontradas === undefined ? filas.length + (ultimo.recortadas || 0) : ultimo.encontradas;
    caja.innerHTML =
      '<div class="stat-grid">' +
      V2.tarjeta({ etiqueta: 'Por radicar', valor: V2.num(t.facturas), plata: t.valor, tono: 'gris', fuente: fuente }) +
      V2.tarjeta({
        etiqueta: 'LISTAS por armar',
        valor: V2.num(t.listas),
        plata: t.valor_listas,
        tono: t.listas ? 'verde' : 'gris',
        pie: 'Completas, a tiempo y sin paquete',
        fuente: fuente + ' · pendiente, completa, dentro de los 22 días hábiles (DE56) y sin paquete armado ni marca de radicada',
      }) +
      V2.tarjeta({
        etiqueta: 'Ya armadas o radicadas',
        valor: V2.num(armadas + marcadas),
        tono: armadas + marcadas ? 'azul' : 'gris',
        pie: V2.num(armadas) + ' con paquete · ' + V2.num(marcadas) + ' según el radicador',
        fuente: fuente + ' · los paquetes armados en el paso 2 y las marcas del paso 3',
      }) +
      V2.tarjeta({
        etiqueta: 'NO LISTAS',
        valor: V2.num(t.no_listas),
        tono: t.no_listas ? 'rojo' : 'gris',
        pie: 'Cada una dice por qué',
        fuente: fuente,
      }) +
      '</div>' +
      '<p class="v2-tenue rf-leyenda">' + esc(QUE_ES_LISTA) + '</p>' +
      (t.urgentes
        ? '<p class="rf-urgentes">' + V2.num(t.urgentes) + (t.urgentes === 1 ? ' factura LISTA está' : ' facturas LISTAS están') +
          ' a ' + DIAS_DE_AVISO + ' días hábiles o menos de pasar los 22: van primero y en amarillo.</p>'
        : '') +
      (filas.length
        ? '<div class="tbl-wrap" style="max-height:620px"><table class="v2-tabla v2-tabla-densa"><thead><tr>' +
          '<th>Factura</th><th>Entidad</th><th>Envío</th><th>Fecha de la factura</th><th class="v2-num">Valor</th><th>Estado</th><th>Por qué</th><th>Dónde está</th>' +
          '</tr></thead><tbody>' +
          filas.map(function (f) {
            return (
              '<tr' + (f.urgente ? ' class="rf-urgente"' : '') + '><td class="v2-mono">' + esc(f.factura) + '</td><td>' + esc(f.entidad) +
              '</td><td class="v2-mono">' + (f.envio ? esc(f.envio) : '<span class="v2-tenue">—</span>') + '</td><td>' + V2.fechaDia(f.f_factura) +
              (f.dias_desde_factura !== null && f.dias_desde_factura !== undefined
                ? '<div class="v2-tenue">' + V2.num(f.dias_desde_factura) + ' días hábiles</div>'
                : '') +
              (f.urgente ? '<div class="rf-quedan">' + quedanTexto(f.quedan) + '</div>' : '') +
              '</td><td class="v2-num">' + (f.valor !== null && f.valor !== undefined ? V2.cop(f.valor) : '—') + '</td><td>' +
              estadoHtml(f) + '</td><td>' + motivosHtml(f) +
              '</td><td class="v2-tenue">' + esc(f.donde) + '</td></tr>'
            );
          }).join('') +
          '</tbody></table></div>'
        : filtros.buscar
        ? V2.vacio(
            'Ninguna factura con «' + filtros.buscar + '» en el número',
            'Se buscó en ' + esc(filtros.entidad || 'todas las entidades') + (filtros.mes ? ', ' + esc(mesTexto(filtros.mes)) : '') +
              '. Pruebe con otra entidad u otro mes, o quite lo de «Ver».'
          )
        : V2.vacio('Nada con esos filtros', 'Pruebe con otra entidad, otro mes o «Todas».')) +
      // 10-11-2026: con la entidad y el mes ya escogidos decía «escoja una
      // entidad o un mes para ver el resto», y no había cómo ver las demás.
      (ultimo.recortadas
        ? '<p class="v2-tenue">Se muestran ' + V2.num(filas.length) + ' de ' + V2.num(encontradas) +
          ': busque la factura por su número o baje la tabla a Excel, que las trae todas.</p>'
        : '');
    pintarArmar(cont);
  }

  // ── Paso 2: armar el paquete ─────────────────────────────────────────
  var esperando = null;
  var armado = null; // lo último de GET /radicar-facturas/armar/estado
  var avisoOcupado = ''; // lo que el motor dijo cuando otra persona estaba armando
  var estabaArmando = false;

  // Las cifras del paso 1 sirven al paso 2 solo si son de la entidad y el mes
  // escogidos: recién cambiada la entidad, todavía son las de la anterior.
  function totalesDeLoEscogido() {
    var suyos = ultimo && ultimoDe && ultimoDe.entidad === filtros.entidad && ultimoDe.mes === filtros.mes;
    return suyos ? ultimo.totales : null;
  }

  function cuantasSeArman() {
    var t = totalesDeLoEscogido();
    if (!t || !filtros.entidad || !filtros.mes) return 0;
    return (t.listas || 0) + (deNuevo ? t.armadas || 0 : 0);
  }

  function deCuales(n) {
    return (n === 1 ? 'la factura LISTA de ' : 'las ' + V2.num(n) + ' facturas LISTAS de ') + filtros.entidad;
  }

  function pintarArmar(cont) {
    var caja = cont.querySelector('#rf-armar');
    if (!caja) return;
    var t = totalesDeLoEscogido();
    var elegido = filtros.entidad && filtros.mes;
    var conPaquete = elegido && t ? t.armadas || 0 : 0;
    var yaRadicadas = elegido && t ? t.marcadas || 0 : 0;
    if (!conPaquete) deNuevo = false;
    var cuantas = cuantasSeArman();
    var ocupado = armado && armado.estado === 'ARMANDO';
    var yaHechas = [];
    if (conPaquete) yaHechas.push(V2.num(conPaquete) + (conPaquete === 1 ? ' ya tiene paquete' : ' ya tienen paquete'));
    if (yaRadicadas) {
      yaHechas.push(V2.num(yaRadicadas) + (yaRadicadas === 1 ? ' ya está marcada como radicada' : ' ya están marcadas como radicadas'));
    }
    caja.innerHTML =
      '<p class="v2-tenue">Se arma una carpeta por factura LISTA, con lo del ZIP de la factura (la factura, el documento de la DIAN, ' +
      'el RIPS y el CUV) y sus soportes. El ZIP se toma de la carpeta de la factura en Y: y, si ahí no está, de net22, el servidor de ' +
      'Facturación: la lista dice de dónde salió. El motor solo lee Y: y net22; no envía nada. Si se corta, se retoma donde quedó.</p>' +
      '<div class="rd-acciones">' +
      (elegido
        ? '<button type="button" class="btn-primary" id="rf-armar-btn"' + (cuantas && !ocupado ? '' : ' disabled') + '>' + V2.icono('descargar') +
          (cuantas
            ? 'Armar el paquete de ' + esc(deCuales(cuantas))
            : t
            ? 'No hay facturas LISTAS por armar de ' + esc(filtros.entidad)
            : 'Revisando las facturas de ' + esc(filtros.entidad) + '…') + '</button> '
        : '<span class="v2-tenue">Escoja una entidad y un mes en el paso 1: se arman solo sus facturas LISTAS.</span> ') +
      '<button type="button" class="btn-secondary" id="rf-piloto-btn" title="Arma una factura falsa por cada entidad de la ficha, en la carpeta de cada una, para medir los pasos 2 y 3. Ninguna se radica.">' +
      'Pilotos con las facturas falsas de todas las entidades</button></div>' +
      // 10-11-2026: lo que ya tenía paquete, o ya estaba marcado, se armaba otra vez al otro día.
      (yaHechas.length
        ? '<p class="v2-tenue">De ' + esc(filtros.entidad) + ' en ese mes, ' + yaHechas.join(' y ') + ': no se arman otra vez.</p>'
        : '') +
      (conPaquete
        ? '<label class="rf-casilla"><input type="checkbox" id="rf-de-nuevo"' + (deNuevo ? ' checked' : '') + '/> Volver a armar también ' +
          (conPaquete === 1 ? 'la que ya tiene paquete' : 'las ' + V2.num(conPaquete) + ' que ya tienen paquete') +
          ', en la carpeta de hoy (si Facturación corrigió algo)</label>'
        : '');
    V2.pintarIconos(caja);
    var b = caja.querySelector('#rf-armar-btn');
    if (b) b.onclick = function () { armarPaquete(cont, b); };
    var casilla = caja.querySelector('#rf-de-nuevo');
    if (casilla) {
      casilla.onchange = function () {
        deNuevo = this.checked;
        pintarArmar(cont);
      };
    }
    caja.querySelector('#rf-piloto-btn').onclick = function () { armarPiloto(cont, this); };
  }

  function armarPaquete(cont, boton) {
    var cuantas = cuantasSeArman();
    if (!cuantas) return;
    var carpeta = carpetaPaquetes();
    var dias = opciones && opciones.informe_dias;
    var conPaquete = (totalesDeLoEscogido() || {}).armadas || 0;
    if (!window.confirm(
      '¿Armar el paquete de ' + deCuales(cuantas) + '?\n\n' +
      'Se crea una carpeta por factura en ' + carpeta + '. No se envía nada.' +
      (deNuevo
        ? '\n\n' + (conPaquete === 1 ? 'La que ya tenía paquete se arma' : 'Las que ya tenían paquete se arman') + ' otra vez, en la carpeta de hoy.'
        : '') +
      (dias >= 1
        ? '\n\nOjo: el informe de Y: es de ' + haceCuanto(dias) + '. Lo que Facturación dejó o lo que se radicó después no sale: es mejor actualizarlo antes.'
        : '')
    )) return;
    var cuerpo = { entidad: filtros.entidad, mes: filtros.mes };
    if (deNuevo) cuerpo.de_nuevo = true;
    boton.disabled = true;
    avisoOcupado = '';
    api('/radicar-facturas/armar', { method: 'POST', body: cuerpo })
      .then(function (e) {
        deNuevo = false;
        seguirArmado(cont, e);
      })
      .catch(function (e) {
        boton.disabled = false;
        if (e && e.estado === 409) {
          // Otra persona está armando otra entidad: el de aquí no arrancó.
          avisoOcupado = e.message;
          preguntarArmado(cont);
          return;
        }
        V2.error(cont.querySelector('#rf-armado'), e);
      });
  }

  function preguntarArmado(cont) {
    api('/radicar-facturas/armar/estado')
      .then(function (e) { seguirArmado(cont, e); })
      .catch(function () {});
  }

  function seguirArmado(cont, e) {
    if (!cont.querySelector('#rf-armado')) return;
    if (esperando) clearTimeout(esperando);
    armado = e;
    if (e.estado === 'ARMANDO') {
      estabaArmando = true;
      esperando = setTimeout(function () {
        api('/radicar-facturas/armar/estado')
          .then(function (x) { seguirArmado(cont, x); })
          .catch(function (err) {
            var caja = cont.querySelector('#rf-armado');
            if (caja) V2.error(caja, err, function () { preguntarArmado(cont); });
          });
      }, 1500);
    } else {
      avisoOcupado = '';
      if (estabaArmando) {
        // Terminó: lo recién armado ya se puede radicar, y en el paso 1 deja de salir como lista.
        estabaArmando = false;
        cargarOpciones(cont, true);
      }
    }
    pintarArmado(cont);
  }

  // El armado es uno solo para todo el motor. El resultado solo sale si es de
  // la entidad escogida; el que está corriendo sale siempre, diciendo de quién es.
  function pintarArmado(cont) {
    var caja = cont.querySelector('#rf-armado');
    if (!caja) return;
    var e = armado;
    var aviso = avisoOcupado ? '<div class="rf-aviso" role="alert">' + esc(avisoOcupado) + '</div>' : '';
    var suyo = e && ((e.resultado && e.resultado.entidad) || e.entidad || '') === filtros.entidad;
    if (!e || e.estado === 'LIBRE') {
      caja.innerHTML = aviso;
    } else if (e.estado === 'ARMANDO') {
      caja.innerHTML =
        aviso +
        V2.cargando(
          (e.entidad
            ? 'Armando el paquete de ' + e.entidad + (e.mes ? ' (' + mesTexto(e.mes) + ')' : '') + (e.quien ? ', que pidió ' + e.quien : '') + ': '
            : '') + (e.avance || 'Armando…')
        );
    } else if (e.estado === 'ERROR') {
      caja.innerHTML = suyo
        ? '<div class="v2-estado v2-estado-error" role="alert">No se pudo armar el paquete de ' + esc(e.entidad || filtros.entidad) + ': ' +
          esc(e.error || 'error sin detalle') + '</div>'
        : '';
    } else {
      caja.innerHTML = suyo && e.resultado ? resultadoHtml(e) : '';
    }
    V2.pintarIconos(caja);
    var bl = caja.querySelector('#rf-lista-btn');
    if (bl) bl.onclick = function () { bajarLista(bl, e.resultado.entidad); };
    pintarArmar(cont);
  }

  function resultadoHtml(e) {
    var r = e.resultado;
    var deQuien =
      '<p><b>Armado de ' + esc(r.entidad) + (r.mes ? ' · ' + esc(mesTexto(r.mes)) : '') + '</b>' +
      (e.quien ? ' · lo pidió ' + esc(e.quien) : '') + (e.fin ? ' · terminó el ' + esc(fechaHora(e.fin)) : '') + '</p>';
    if (!r.armadas && !r.lista) {
      return '<div class="rf-resultado" role="status">' + deQuien + '<p>' + esc(r.mensaje || 'No se armó nada.') + '</p></div>';
    }
    return (
      deQuien +
      // 18-11-2026: si el servidor dejó de contestar a la mitad, se dice arriba
      // cuántas quedaron sin armar. Antes ese aviso solo salía si no se armó nada.
      (r.mensaje ? '<div class="rf-aviso" role="alert">' + esc(r.mensaje) + '</div>' : '') +
      '<div class="stat-grid">' +
      V2.tarjeta({ etiqueta: 'Armadas', valor: V2.num(r.armadas), tono: r.armadas ? 'verde' : 'gris', pie: 'Carpetas nuevas de este armado' }) +
      V2.tarjeta({ etiqueta: 'Ya tenían paquete', valor: V2.num(r.ya_estaban), tono: 'gris', pie: 'De hoy o de otro día: no se repiten' }) +
      V2.tarjeta({ etiqueta: 'REVISAR', valor: V2.num(r.revisar), tono: r.revisar ? 'rojo' : 'gris', pie: 'En la lista de hoy: «Qué mirar» dice qué' }) +
      '</div>' +
      (r.marcadas
        ? '<p class="v2-tenue">' + V2.num(r.marcadas) + (r.marcadas === 1 ? ' ya estaba marcada como radicada: no se armó.' : ' ya estaban marcadas como radicadas: no se armaron.') + '</p>'
        : '') +
      '<p>Quedó en <code class="v2-mono">' + esc(r.carpeta) + '</code>' +
      (r.sin_zip ? ' · ' + V2.num(r.sin_zip) + ' sin el ZIP de net22' : '') + '.</p>' +
      (r.lista ? '<button type="button" class="btn-secondary" id="rf-lista-btn">' + V2.icono('descargar') + 'Bajar la lista para el radicador (Excel)</button>' : '')
    );
  }

  // 10-11-2026: bajaba «la del último armado» de todo el motor (que podía ser
  // de otra entidad) y siempre con el mismo nombre. Ahora, la de esa entidad.
  function bajarLista(boton, entidad) {
    boton.disabled = true;
    api('/radicar-facturas/armar/lista?entidad=' + encodeURIComponent(entidad), { blob: true })
      .then(function (r) { V2.bajar(r.blob, r.nombre || 'LISTA_PARA_RADICAR.xlsx'); })
      .catch(function (e) { V2.aviso(e.message, 'error'); })
      .then(function () { boton.disabled = false; });
  }

  // 17-11-2026: hasta ese día era una sola factura falsa, la de COOSALUD, en una
  // carpeta aparte que el paso 3 no miraba. Yesid: «los pilotos con la facturas
  // falsas de todas las entidades».
  function armarPiloto(cont, boton) {
    var cuantas = opciones && opciones.entidades_ficha;
    if (!window.confirm(
      '¿Armar los pilotos de ' + (cuantas ? 'las ' + V2.num(cuantas) + ' entidades de la ficha' : 'todas las entidades de la ficha') + '?\n\n' +
      'Se crea una factura FALSA por entidad, cada una en ' + carpetaPaquetes() + '\\<ENTIDAD>\\<fecha de hoy>. ' +
      'Sirven para probar los pasos 2 y 3. No se envía nada, y ninguna se radica.'
    )) return;
    boton.disabled = true;
    var caja = cont.querySelector('#rf-armado');
    caja.innerHTML = V2.cargando('Armando los pilotos: una factura falsa por entidad…');
    api('/radicar-facturas/piloto', { method: 'POST' })
      .then(function (p) {
        var e = p.ejemplo;
        var fallidas = p.fallidas || [];
        caja.innerHTML =
          '<div class="rf-resultado" role="status"><p><b>Pilotos armados: ' + V2.num(p.pilotos) +
          (p.pilotos === 1 ? ' factura FALSA' : ' facturas FALSAS, una por entidad') + '. Ninguna se radica.</b></p>' +
          '<p>Quedaron en <code class="v2-mono">' + esc(p.carpeta) + '</code>, cada una en la carpeta de su entidad y del ' + V2.fechaDia(p.fecha) + '.</p>' +
          (e
            ? '<p>Por ejemplo, la de ' + esc(e.entidad) + ' es la <span class="v2-mono">' + esc(e.factura) + '</span>, con ' + V2.num(e.archivos.length) +
              ' archivos: ' + esc(e.archivos.join(', ')) + '.</p>'
            : '') +
          '<p>En el paso 3, la de cada entidad sale con la etiqueta PILOTO: escoja la entidad en el paso 1 para verla.</p>' +
          (fallidas.length
            ? '<p class="v2-error" role="alert">No se ' + (fallidas.length === 1 ? 'pudo armar el de 1 entidad' : 'pudieron armar los de ' + V2.num(fallidas.length) + ' entidades') + ': ' +
              esc(fallidas.slice(0, 5).map(function (x) { return x.entidad + ' (' + x.motivo + ')'; }).join('; ')) +
              (fallidas.length > 5 ? '; y ' + V2.num(fallidas.length - 5) + ' más' : '') + '.</p>'
            : '') +
          '</div>';
        cargarRadicar(cont); // el de la entidad escogida ya sale en el paso 3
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
    if (!radicar || radicar.entidad !== entidad) caja.innerHTML = V2.cargando('Leyendo los paquetes armados de ' + entidad + '…');
    api('/radicar-facturas/radicar?entidad=' + encodeURIComponent(entidad))
      .then(function (d) {
        if (entidad !== filtros.entidad) return; // cambió la entidad mientras tanto
        radicar = d;
        pintarRadicar(cont);
      })
      .catch(function (e) {
        if (entidad !== filtros.entidad) return;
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
      // 17-11-2026: la factura falsa del piloto de esta entidad.
      (f.piloto ? V2.etiqueta('PILOTO · factura falsa', 'ambar') + '<div class="v2-tenue">No se sube a ninguna entidad: sirve para probar la marca.</div>' : '') +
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
    var fuente = 'GET /radicar-facturas/radicar · lo que el paso 2 anotó de cada paquete y las marcas del radicador';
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
          (t.pilotos
            ? '<p class="v2-tenue" id="rf-nota-pilotos">' + (t.pilotos === 1 ? 'Uno de estos paquetes es' : V2.num(t.pilotos) + ' de estos paquetes son') +
              ' de piloto: una factura falsa que el motor inventó para medir el paso. Se puede marcar y quitarle la marca; no se sube a ninguna entidad.</p>'
            : '') +
          '<div class="rd-acciones rf-acciones">' +
          (puede && t.por_radicar
            ? '<button type="button" class="btn-primary" id="rf-marcar-btn" disabled>' + V2.icono('ok') +
              '<span class="rf-marcar-txt">Marcar como radicadas las elegidas</span></button>' +
              '<span class="v2-tenue" id="rf-elegidas">Elija en la tabla las que ya subió.</span>'
            : '') +
          // La lista de esta entidad se lee de su carpeta: no se pierde al reiniciar el motor.
          (d.lista
            ? '<button type="button" class="btn-secondary" id="rf-lista-3">' + V2.icono('descargar') + 'Bajar la lista para el radicador (la del ' +
              V2.fechaDia(d.lista.fecha) + ')</button>'
            : '') +
          '</div>' +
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
          (d.recortadas
            ? '<p class="v2-tenue">Se muestran ' + V2.num(d.filas.length) + ' de ' + V2.num(t.paquetes) +
              ': primero las que faltan por radicar. Al marcarlas van saliendo las demás.</p>'
            : '')
        : V2.vacio(
            'Todavía no hay paquetes armados de ' + d.entidad,
            'Ármelos en el paso 2: se arma una carpeta por factura LISTA y aquí salen para radicarlas. Para probar este paso sin una ' +
              'factura de verdad, arme los pilotos en el paso 2.'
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
        n === 1 ? 'Marcar como radicada la factura elegida' : n ? 'Marcar como radicadas las ' + V2.num(n) + ' facturas elegidas' : 'Marcar como radicadas las elegidas';
      caja.querySelector('#rf-elegidas').textContent = n
        ? (n === 1 ? '1 elegida' : V2.num(n) + ' elegidas') + ' de ' + V2.num(casillas.length) + ' por radicar.'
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
    var lista = caja.querySelector('#rf-lista-3');
    if (lista) lista.onclick = function () { bajarLista(lista, d.entidad); };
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

  // El motor deja marcar 500 de una vez. 10-11-2026: con 1.500 elegidas
  // contestaba «"facturas" trae demasiados: máximo 500» y no marcaba ninguna.
  // Ahora la pantalla las manda de a 500, una tanda detrás de la otra.
  function marcarPorTandas(entidad, facturas, datos) {
    var total = { marcadas: [], ya_estaban: [], rechazadas: [] };
    var tandas = [];
    for (var i = 0; i < facturas.length; i += TANDA) tandas.push(facturas.slice(i, i + TANDA));
    function una(k) {
      if (k >= tandas.length) return Promise.resolve(total);
      return api('/radicar-facturas/radicadas', {
        method: 'POST',
        body: {
          entidad: entidad,
          facturas: tandas[k],
          fecha_radicacion: datos.fecha_radicacion,
          radicado: datos.radicado,
          observacion: datos.observacion,
        },
      }).then(function (r) {
        total.marcadas = total.marcadas.concat(r.marcadas || []);
        total.ya_estaban = total.ya_estaban.concat(r.ya_estaban || []);
        total.rechazadas = total.rechazadas.concat(r.rechazadas || []);
        return una(k + 1);
      });
    }
    return una(0).then(
      function () { return { total: total, error: null }; },
      function (ex) {
        if (!total.marcadas.length) throw ex;
        return { total: total, error: ex }; // unas tandas sí quedaron
      }
    );
  }

  function marcarElegidas(cont, facturas) {
    if (!facturas.length || !radicar) return;
    var n = facturas.length;
    var hoy = V2.hoyISO();
    var entidad = radicar.entidad;
    // 17-11-2026: si entre las elegidas va la factura falsa del piloto, se dice.
    var falsas = (radicar.filas || []).filter(function (f) { return f.piloto && facturas.indexOf(f.factura) >= 0; }).length;
    var avisoPiloto = !falsas
      ? ''
      : ' <b>' +
        (falsas === n
          ? (n === 1 ? 'Es la factura falsa del piloto' : 'Son facturas falsas de piloto')
          : V2.num(falsas) + (falsas === 1 ? ' de ellas es la factura falsa del piloto' : ' de ellas son facturas falsas de piloto')) +
        ':</b> la marca es de prueba. Quítela cuando termine de probar.';
    dialogo(
      n === 1 ? 'Marcar como radicada' : 'Marcar ' + V2.num(n) + ' facturas como radicadas',
      '<p>' + (n === 1 ? 'La factura <b>' + esc(facturas[0]) + '</b>' : '<b>' + V2.num(n) + ' facturas</b>') + ' de <b>' + esc(entidad) + '</b>. ' +
        'Solo queda en el motor: no envía nada. Sale «según el radicador» hasta que el informe de Y: la vea radicada.' +
        avisoPiloto +
        (n > TANDA ? ' Se marcan de a ' + V2.num(TANDA) + ', una tanda detrás de la otra.' : '') + '</p>' +
        '<div class="v2-fila"><label class="v2-campo">Fecha de radicación<input name="fecha" type="date" required max="' + hoy + '" value="' + hoy + '"/></label>' +
        '<label class="v2-campo">N° de radicado o comprobante<input name="radicado" maxlength="120" autocomplete="off" placeholder="El que dio el portal"/></label></div>' +
        '<label class="v2-campo">Observación (opcional)<textarea name="obs" maxlength="500" placeholder="Canal, correo de confirmación…"></textarea></label>',
      n === 1 ? 'Marcar radicada' : 'Marcar las ' + V2.num(n) + ' radicadas',
      function (form) {
        if (!form.fecha.value) throw new Error('Escriba la fecha de radicación.');
        return marcarPorTandas(entidad, facturas, {
          fecha_radicacion: form.fecha.value,
          radicado: form.radicado.value.trim(),
          observacion: form.obs.value.trim(),
        }).then(function (x) {
          var r = x.total;
          cont.querySelector('#rf-marcado').innerHTML = resultadoMarcarHtml(r);
          cargarRadicar(cont);
          cargarOpciones(cont, false); // en el paso 1 dejan de salir como listas
          if (x.error) {
            throw new Error(
              'Se marcaron ' + V2.num(r.marcadas.length) + ' de ' + V2.num(n) + '. Las demás no: ' + x.error.message +
                ' Vuelva a intentarlo: las que ya quedaron marcadas no se repiten.'
            );
          }
          V2.aviso(
            r.marcadas.length === 1 ? 'Quedó marcada 1 factura como radicada.' : 'Quedaron marcadas ' + V2.num(r.marcadas.length) + ' facturas como radicadas.',
            r.marcadas.length ? 'ok' : 'info'
          );
        });
      }
    );
  }

  function resultadoMarcarHtml(r) {
    var otras = (r.ya_estaban || []).concat(r.rechazadas || []);
    var vistas = r.marcadas.slice(0, 30);
    return (
      '<div class="rf-resultado" role="status"><p><b>Marcadas como radicadas: ' + V2.num(r.marcadas.length) + '.</b>' +
      (vistas.length
        ? ' ' + esc(vistas.join(', ')) + (r.marcadas.length > vistas.length ? ' y ' + V2.num(r.marcadas.length - vistas.length) + ' más' : '') + '.'
        : '') + '</p>' +
      (otras.length
        ? '<p>No se marcaron ' + V2.num(otras.length) + ':</p><ul class="rf-motivos">' +
          otras.slice(0, 100).map(function (x) { return '<li><b>' + esc(x.factura) + '</b>: ' + esc(x.motivo) + '</li>'; }).join('') +
          (otras.length > 100 ? '<li>… y ' + V2.num(otras.length - 100) + ' más.</li>' : '') + '</ul>'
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
          cargarOpciones(cont, false);
        });
      },
      true
    );
  }

  V2.pantalla('radicar-facturas', { titulo: 'Radicar facturas nuevas', mostrar: mostrar });
})();
