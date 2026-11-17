/* ═══════════════════════════════════════════════════════════════════
   /v2 — EL ASISTENTE DE «RADICACIÓN Y PLAZOS» (17-11-2026, RF-16)

   Yesid, 17-11-2026: «El sistema informa lo que está mal, pero no ayuda
   suficientemente a solucionarlo… el gestor no encuentra fácilmente cuáles
   son esas facturas, qué documentos están mal, dónde están ubicados ni qué
   debe hacer para corregirlos». Y el camino que pidió: «DETECTAR → EXPLICAR
   → MOSTRAR → PROPONER → CORREGIR → PREPARAR → VERIFICAR».

   Tres vistas, una adentro de la otra:
     1. Lo que hay que resolver: cada cosa en una frase («Hay 6.129 facturas
        que…»), con qué hacer, y primero lo que se puede resolver ya.
     2. Las facturas de una de esas cosas: filtros, páginas y su Excel.
     3. Una factura, documento por documento: cómo se llama cada archivo, cómo
        se debería llamar, dónde está y por qué quedó marcado.

   No hay lógica de negocio aquí: todo lo dice el motor
   (app/services/asistente_radicacion.py, rutas /radicacion-y/asistente…).
   Nada se renombra, se mueve ni se envía: los nombres propuestos son una guía.
   ═══════════════════════════════════════════════════════════════════ */
(function () {
  'use strict';
  var esc = V2.esc;
  var api = V2.api;

  var TONO_DEL_GRUPO = { hacer: 'verde', decidir: 'ambar', revisar: 'azul', esperar: 'morado', saber: 'gris' };
  var PISTA_DEL_GRUPO = {
    hacer: 'Lo puede trabajar hoy mismo.',
    decidir: 'El motor no decide por usted: aquí está lo que necesita para decidir.',
    revisar: 'Hay que mirarlo con ojos de persona.',
    esperar: 'No depende de Cartera: sirve para pedirlo con el listado en la mano.',
    saber: 'No pide una acción ahora.',
  };
  var TONO_DEL_DOCUMENTO = { 'VALIDADO': 'verde', 'CON OBSERVACIÓN': 'ambar', 'MAL NOMBRADO': 'rojo', 'DUPLICADO': 'morado', 'REVISIÓN HUMANA': 'ambar' };
  var TONO_DEL_OBLIGATORIO = { 'ENCONTRADO': 'verde', 'DENTRO DEL ZIP': 'verde', 'VER LA NOTA': 'ambar', 'ES DE OTRA FACTURA': 'rojo', 'FALTA': 'rojo' };
  var TONO_DEL_PAQUETE = { 'COMPLETO': 'verde', 'INCOMPLETO': 'rojo', 'PARA REVISAR': 'ambar', 'SIN ARCHIVOS EN Y:': 'ambar' };
  // Cómo se le dice a cada estado del paquete, hablando de «sus soportes».
  var PAQUETE_EN_CLARO = { 'COMPLETO': 'COMPLETOS', 'INCOMPLETO': 'INCOMPLETOS', 'PARA REVISAR': 'PARA REVISAR', 'SIN ARCHIVOS EN Y:': 'SIN ARCHIVOS EN Y:' };
  // El tipo que el motor le pone a lo que el nombre no deja reconocer.
  var TIPO_EN_CLARO = { 'SIN CÓDIGO': 'Sin abreviatura', 'FACTURA?': 'PDF con solo el número', 'COMPRIMIDO': 'Comprimido' };
  var TONO_DE_LA_EVIDENCIA = { 'CON EVIDENCIA': 'verde', 'SIN EVIDENCIA': 'rojo', 'POR ACLARAR': 'ambar', 'SOLO ERROR': 'rojo' };

  function seguro(promesa) {
    return promesa.catch(function (e) {
      return { _error: e };
    });
  }
  function consulta(o) {
    var p = new URLSearchParams();
    Object.keys(o).forEach(function (k) {
      if (o[k] !== '' && o[k] !== null && o[k] !== undefined) p.set(k, o[k]);
    });
    return p.toString();
  }
  function bajar(boton, pedido, nombre) {
    boton.disabled = true;
    return pedido
      .then(function (r) {
        V2.bajar(r.blob, r.nombre || nombre);
      })
      .catch(function (err) {
        V2.aviso(err.message, 'error');
      })
      .then(function () {
        boton.disabled = false;
      });
  }
  function peso(bytes) {
    var n = Number(bytes) || 0;
    if (n < 1024) return n + ' B';
    if (n < 1024 * 1024) return Math.round(n / 1024) + ' KB';
    return (n / (1024 * 1024)).toFixed(1).replace('.', ',') + ' MB';
  }
  function copiar(texto) {
    function listo() {
      V2.aviso('Ruta copiada: péguela en el Explorador de archivos.', 'ok');
    }
    function aMano() {
      var t = document.createElement('textarea');
      t.value = texto;
      t.setAttribute('readonly', '');
      t.style.position = 'fixed';
      t.style.opacity = '0';
      document.body.appendChild(t);
      t.select();
      try {
        document.execCommand('copy');
        listo();
      } catch (err) {
        V2.aviso('No se pudo copiar. La ruta es: ' + texto, 'error', 12000);
      }
      t.remove();
    }
    if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(texto).then(listo, aMano);
    else aMano();
  }
  // De cuándo es el informe, dicho como se habla.
  function edad(dias) {
    if (dias === null || dias === undefined) return '';
    if (dias <= 0) return 'de hoy';
    return dias === 1 ? 'de ayer' : 'de hace ' + V2.num(dias) + ' días';
  }

  // ════════ 1. Lo que hay que resolver ═════════════════════════════════
  function montar(caja, opciones) {
    var e = { caja: caja, opciones: opciones || {}, filtros: {}, pagina: 1, hallazgo: '', vuelta: null };
    if (!V2.puedeEditar()) {
      caja.innerHTML = '<div class="v2-caja-cuerpo">' + V2.vacio('Solo para gestores y coordinación', 'Lo que hay que resolver en la radicación lo ven los que trabajan las facturas.') + '</div>';
      return e;
    }
    cargar(e).then(function () {
      if (e.opciones.factura) abrirFactura(e.opciones.factura);
      else if (e.opciones.hallazgo) abrirLista(e, e.opciones.hallazgo, '');
    });
    return e;
  }
  function cargar(e) {
    return Promise.all([seguro(api('/radicacion-y/asistente')), seguro(api('/radicacion-y/estado'))]).then(function (r) {
      e.asistente = r[0];
      e.estado = r[1];
      pintarInicio(e);
    });
  }
  function cabeza(e) {
    var a = e.asistente || {};
    var est = e.estado || {};
    var generando = est.estado === 'GENERANDO';
    var hayAlgo = (a.hay || est.archivo) && !a._error;
    var sub = a.hay
      ? 'Informe de lo radicado en Y: del ' + esc(V2.fechaHora(a.generado_en)) + ' (' + edad(a.informe_dias) + ')' +
        (a.indice_construido ? ' · carpetas de Y: recorridas el ' + esc(V2.fechaHora(a.indice_construido)) : '')
      : 'Sale del informe de lo radicado en Y:';
    return (
      '<div id="ar-cabeza"><div class="v2-caja-cabeza"><div class="v2-caja-titulo"><span data-icono="lista" class="v2-ico-azul"></span><div>' +
      '<h2 id="ar-t">Lo que hay que resolver en la radicación</h2><p>' + sub + '</p></div></div>' +
      '<div class="v2-caja-herr">' +
      '<form class="ar-buscar" id="ar-buscar" role="search"><input class="v2-control" id="ar-numero" inputmode="numeric" placeholder="Número de factura" aria-label="Número de una factura"/>' +
      '<button type="submit" class="btn-secondary btn-sm">' + V2.icono('buscar') + 'Revisar sus soportes</button></form>' +
      '<button type="button" class="btn-secondary btn-sm" id="ar-generar"' + (generando ? ' disabled' : '') +
      ' title="Vuelve a leer las carpetas de Y:, el DGH y net22. Tarda varios minutos; se puede seguir trabajando mientras tanto.">' +
      V2.icono('regenerar') + (hayAlgo ? 'Actualizar el informe' : 'Armar el informe') + '</button></div></div>' +
      (generando ? '<p class="rd-avance" role="status"><span class="v2-rueda" aria-hidden="true"></span><span id="ar-avance">' + esc(est.avance || 'Trabajando…') + '</span></p>' : '') +
      (est.estado === 'ERROR' ? '<p class="v2-error ar-aviso">El último intento de actualizar falló: ' + esc(est.error || '') + '</p>' : '') +
      (est.estado === 'INTERRUMPIDO' ? '<p class="v2-error ar-aviso">' + esc(est.error || 'El informe se cortó a la mitad: vuelva a actualizarlo.') + '</p>' : '') +
      '</div>'
    );
  }
  // Vuelve a pintar solo la cabeza (el botón y el avance), sin tocar la lista.
  function refrescarCabeza(e) {
    var vieja = e.caja.querySelector('#ar-cabeza');
    if (!vieja) return;
    vieja.outerHTML = cabeza(e);
    activarCabeza(e);
    V2.pintarIconos(e.caja.querySelector('#ar-cabeza'));
  }
  function avisosDelInforme(a) {
    var lineas = (a.avisos || []).slice();
    if (a.informe_dias > 1) {
      lineas.unshift('El informe es ' + edad(a.informe_dias) + ': lo que Facturación dejó en Y: o lo que se radicó después de ese día no sale aquí. Actualícelo antes de trabajar con estas listas.');
    }
    return lineas.map(function (t) {
      return '<p class="ar-aviso ar-aviso-ambar">' + esc(t) + '</p>';
    }).join('');
  }
  function hallazgoHtml(h, grupo) {
    var acciones =
      '<button type="button" class="btn-primary btn-sm" data-ver="' + esc(h.codigo) + '">' + V2.icono('lista') + 'Ver las facturas</button>' +
      '<button type="button" class="btn-secondary btn-sm" data-excel="' + esc(h.codigo) + '">' + V2.icono('descargar') + 'Descargar el listado</button>' +
      (h.codigo === 'LISTA' ? '<a class="btn-secondary btn-sm" href="#/radicar-facturas">' + V2.icono('enviar') + 'Armar sus paquetes</a>' : '');
    var desglose = (h.desglose || []).length
      ? '<div class="ar-desglose"><span class="v2-tenue">De esas:</span>' +
        h.desglose.map(function (d) {
          return '<button type="button" class="ar-chip" data-ver="' + esc(h.codigo) + '" data-que="' + esc(d.que) + '" title="Ver solo estas facturas">' +
            esc(d.que) + ' <b>' + V2.num(d.facturas) + '</b></button>';
        }).join('') + '</div>'
      : '';
    return (
      '<li class="ar-item ar-' + esc(grupo) + '"><div class="ar-item-texto">' +
      '<p class="ar-frase">' + esc(h.frase) + (h.valor ? ' <span class="v2-plata ar-valor">' + V2.cop(h.valor) + '</span>' : '') + '</p>' +
      '<p class="ar-que-hacer">' + esc(h.que_hacer) + '</p>' + desglose +
      '<details class="ar-mas"><summary>Qué pasa y dónde se buscó</summary><p>' + esc(h.que_pasa) + '</p>' +
      '<p class="v2-tenue">Dónde se buscó: ' + esc(h.donde_se_busco) + '.</p></details></div>' +
      '<div class="ar-acciones">' + acciones + '</div></li>'
    );
  }
  // Al pasar de una vista a otra, la caja queda arriba: sin esto, quien oprime
  // un botón de más abajo queda mirando la mitad de la lista.
  function subir(e) {
    try {
      e.caja.scrollIntoView({ block: 'start' });
    } catch (err) {}
  }
  function pintarInicio(e) {
    var caja = e.caja;
    var a = e.asistente || {};
    var est = e.estado || {};
    e.hallazgo = '';
    var cuerpo;
    if (a._error) {
      caja.innerHTML = cabeza(e) + '<div class="v2-caja-cuerpo" id="ar-cuerpo"></div>';
      V2.error(caja.querySelector('#ar-cuerpo'), a._error, function () { cargar(e); });
    } else {
      if (!a.hay) {
        cuerpo = '<div class="v2-caja-cuerpo">' + (est.archivo
          ? V2.vacio('Actualice el informe para ver qué hay que resolver', 'El informe que hay se armó antes de que el motor guardara el detalle de cada factura. Oprima «Actualizar el informe»: tarda varios minutos y puede seguir trabajando mientras tanto. Las cifras de ese informe siguen abajo.')
          : V2.vacio('Arme el primer informe', 'Recorre las carpetas de Y: (tarda varios minutos) y dice qué hay que resolver, con sus facturas.')) + '</div>';
      } else if (!a.grupos.length) {
        cuerpo = '<div class="v2-caja-cuerpo">' + V2.vacio('No hay nada que resolver', 'El informe no encontró facturas pendientes ni soportes con reparo.') + '</div>';
      } else {
        cuerpo = avisosDelInforme(a) + '<div class="ar-grupos">' +
          a.grupos.map(function (g) {
            return '<section class="ar-grupo"><h3 class="ar-grupo-t">' + V2.etiqueta(g.titulo, TONO_DEL_GRUPO[g.grupo]) +
              '<small>' + esc(PISTA_DEL_GRUPO[g.grupo] || '') + '</small></h3><ul class="ar-lista">' +
              g.hallazgos.map(function (h) { return hallazgoHtml(h, g.grupo); }).join('') + '</ul></section>';
          }).join('') + '</div>' +
          '<p class="v2-tenue ar-pie">Son ' + V2.num(a.facturas_del_informe) + ' facturas en el informe. Una misma factura puede salir en más de una lista. Nada de esto envía ni cambia nada en Y:.</p>';
      }
      caja.innerHTML = cabeza(e) + cuerpo;
    }
    activarCabeza(e);
    caja.querySelectorAll('[data-ver]').forEach(function (b) {
      b.onclick = function () { abrirLista(e, b.getAttribute('data-ver'), b.getAttribute('data-que') || ''); };
    });
    caja.querySelectorAll('[data-excel]').forEach(function (b) {
      b.onclick = function () {
        bajar(b, api('/radicacion-y/asistente/facturas/excel?' + consulta({ hallazgo: b.getAttribute('data-excel') }), { blob: true }), 'FACTURAS.xlsx');
      };
    });
    V2.pintarIconos(caja);
    if (est.estado === 'GENERANDO') seguir(e);
  }
  function activarCabeza(e) {
    var caja = e.caja;
    var gen = caja.querySelector('#ar-generar');
    if (gen) gen.onclick = function () { generar(e, gen); };
    var buscar = caja.querySelector('#ar-buscar');
    if (buscar) buscar.onsubmit = function (ev) {
      ev.preventDefault();
      var numero = caja.querySelector('#ar-numero').value.trim();
      if (!/\d/.test(numero)) {
        V2.aviso('Escriba el número de la factura (por ejemplo, 576677).', 'info');
        return;
      }
      abrirFactura(numero);
    };
  }
  function generar(e, boton) {
    boton.disabled = true;
    api('/radicacion-y/generar', { method: 'POST' })
      .then(function () {
        V2.aviso('Arrancó el informe: recorre las carpetas de Y: y tarda varios minutos. Puede seguir trabajando.', 'info');
        return seguro(api('/radicacion-y/estado'));
      })
      .then(function (est) {
        e.estado = est;
        // Dentro de una lista se queda en la lista: solo cambia la cabeza, que
        // muestra el avance (mientras tarda, avisa que sigue vivo).
        if (e.hallazgo) refrescarCabeza(e);
        else pintarInicio(e);
        if (est.estado === 'GENERANDO') seguir(e);
      })
      .catch(function (err) {
        boton.disabled = false;
        V2.aviso(err.message, 'error');
      });
  }
  // Mientras el informe se arma, se pregunta cómo va; al terminar, se vuelve a
  // pintar todo (y se le avisa a la pantalla, que tiene las cifras abajo).
  function seguir(e) {
    if (e.vuelta) return;
    e.vuelta = setInterval(function () {
      if (!e.caja.isConnected) {
        clearInterval(e.vuelta);
        e.vuelta = null;
        return;
      }
      api('/radicacion-y/estado')
        .then(function (est) {
          var linea = e.caja.querySelector('#ar-avance');
          if (est.estado === 'GENERANDO') {
            if (linea) linea.textContent = est.avance || 'Trabajando…';
            return;
          }
          clearInterval(e.vuelta);
          e.vuelta = null;
          if (est.estado === 'LISTO') V2.aviso('El informe quedó listo.', 'ok');
          if (e.opciones.alActualizar) e.opciones.alActualizar();
          cargar(e).then(function () {
            if (e.hallazgoAbierto) abrirLista(e, e.hallazgoAbierto, '');
          });
        })
        .catch(function () {});
    }, 3000);
  }

  // ════════ 2. Las facturas de una de esas cosas ═══════════════════════
  function abrirLista(e, codigo, que) {
    e.hallazgo = codigo;
    e.hallazgoAbierto = codigo;
    e.filtros = { entidad: '', mes: '', quien: '', estado: '', que: que || '', buscar: '' };
    e.pagina = 1;
    e.caja.innerHTML =
      cabeza(e) +
      '<div class="ar-lista-cabeza"><button type="button" class="btn-secondary btn-sm" id="ar-volver">' + V2.icono('izquierda') + 'Lo que hay que resolver</button>' +
      '<div><h3 id="ar-lista-t" tabindex="-1">…</h3><p id="ar-lista-que"></p></div></div>' +
      '<div class="v2-filtros ar-filtros" id="ar-filtros">' +
      '<select class="v2-control" data-filtro="entidad" aria-label="Entidad"></select>' +
      '<select class="v2-control" data-filtro="mes" aria-label="Mes"></select>' +
      '<select class="v2-control" data-filtro="estado" aria-label="Estado"></select>' +
      '<select class="v2-control" data-filtro="quien" aria-label="Quién radicó"></select>' +
      '<select class="v2-control" data-filtro="que" aria-label="Qué les pasa"></select>' +
      '<input class="v2-control" id="ar-q" placeholder="Número de factura o nombre de la entidad" aria-label="Buscar en esta lista"/>' +
      '<button type="button" class="btn-secondary btn-sm" id="ar-limpiar" hidden>Quitar filtros</button>' +
      '<span class="ar-empuje"></span>' +
      '<button type="button" class="btn-secondary btn-sm" id="ar-lista-excel">' + V2.icono('descargar') + 'Descargar este listado</button></div>' +
      '<div id="ar-resultados">' + V2.cargando('Buscando las facturas…') + '</div>';
    activarCabeza(e);
    e.caja.querySelector('#ar-volver').onclick = function () {
      e.hallazgoAbierto = '';
      pintarInicio(e);
      subir(e);
    };
    subir(e);
    e.caja.querySelectorAll('[data-filtro]').forEach(function (s) {
      s.onchange = function () {
        e.filtros[s.getAttribute('data-filtro')] = s.value;
        e.pagina = 1;
        cargarLista(e);
      };
    });
    var q = e.caja.querySelector('#ar-q');
    var espera = null;
    q.oninput = function () {
      clearTimeout(espera);
      espera = setTimeout(function () {
        e.filtros.buscar = q.value.trim();
        e.pagina = 1;
        cargarLista(e);
      }, 350);
    };
    e.caja.querySelector('#ar-limpiar').onclick = function () {
      e.filtros = { entidad: '', mes: '', quien: '', estado: '', que: '', buscar: '' };
      q.value = '';
      e.pagina = 1;
      cargarLista(e);
    };
    var excel = e.caja.querySelector('#ar-lista-excel');
    excel.onclick = function () {
      bajar(excel, api('/radicacion-y/asistente/facturas/excel?' + consulta(Object.assign({ hallazgo: e.hallazgo }, e.filtros)), { blob: true }), 'FACTURAS.xlsx');
    };
    V2.pintarIconos(e.caja);
    if ((e.estado || {}).estado === 'GENERANDO') seguir(e);
    return cargarLista(e);
  }
  function llenar(select, filas, elegido, todas, valorDe, textoDe) {
    select.innerHTML =
      '<option value="">' + esc(todas) + '</option>' +
      filas.map(function (f) {
        var v = valorDe(f);
        return '<option value="' + esc(v) + '"' + (v === elegido ? ' selected' : '') + '>' + esc(textoDe(f)) + ' (' + V2.num(f.facturas) + ')</option>';
      }).join('');
    // Lo escogido se conserva aunque ya no tenga facturas con los otros filtros.
    if (elegido && !filas.some(function (f) { return valorDe(f) === elegido; })) {
      select.insertAdjacentHTML('beforeend', '<option value="' + esc(elegido) + '" selected>' + esc(elegido) + ' (0)</option>');
    }
    select.hidden = filas.length < 2 && !elegido;
  }
  function cargarLista(e) {
    var caja = e.caja;
    var pedido = e.pedido = {};
    return seguro(api('/radicacion-y/asistente/facturas?' + consulta(Object.assign({ hallazgo: e.hallazgo, pagina: e.pagina }, e.filtros)))).then(function (d) {
      if (pedido !== e.pedido || !caja.querySelector('#ar-resultados')) return; // llegó tarde: ya se pidió otra cosa
      var res = caja.querySelector('#ar-resultados');
      if (d._error) {
        V2.error(res, d._error, function () { cargarLista(e); });
        return;
      }
      pintarLista(e, d);
    });
  }
  function pintarLista(e, d) {
    var caja = e.caja;
    var f = e.filtros;
    caja.querySelector('#ar-lista-t').textContent = d.frase || 'No hay un informe guardado';
    caja.querySelector('#ar-lista-que').innerHTML = '<b>Qué puede hacer:</b> ' + esc(d.que_hacer) + ' <span class="v2-tenue">Dónde se buscó: ' + esc(d.donde_se_busco) + '.</span>';
    function nombre(x) { return x.nombre; }
    function clave(x) { return x.clave; }
    function texto(x) { return x.texto; }
    var s = {};
    caja.querySelectorAll('[data-filtro]').forEach(function (el) { s[el.getAttribute('data-filtro')] = el; });
    llenar(s.entidad, d.entidades, f.entidad, 'Todas las entidades' + (d.mas_entidades ? ' (y ' + V2.num(d.mas_entidades) + ' más: búsquelas por el nombre)' : ''), nombre, nombre);
    llenar(s.mes, d.meses, f.mes, 'Todos los meses', clave, texto);
    llenar(s.estado, d.estados, f.estado, 'Todos los estados', clave, texto);
    llenar(s.quien, d.quienes, f.quien, 'Quién radicó: todos', nombre, nombre);
    llenar(s.que, d.desglose.map(function (x) { return { nombre: x.que, facturas: x.facturas }; }), f.que, 'Todo lo que les pasa', nombre, nombre);
    var conFiltro = Object.keys(f).some(function (k) { return f[k]; });
    caja.querySelector('#ar-limpiar').hidden = !conFiltro;
    var res = caja.querySelector('#ar-resultados');
    if (!d.hay) {
      res.innerHTML = V2.vacio('Todavía no hay un informe guardado', 'Oprima «Actualizar el informe».');
      return;
    }
    if (!d.filas.length) {
      res.innerHTML = V2.vacio(conFiltro ? 'Ninguna factura con esos filtros' : 'Ninguna factura', conFiltro ? 'Quite un filtro para ver más.' : '');
      return;
    }
    var paginas = Math.max(1, Math.ceil(d.total / d.tam));
    var desde = (d.pagina - 1) * d.tam + 1;
    res.innerHTML =
      '<p class="ar-cuenta">' + (conFiltro ? '<b>' + V2.num(d.total) + '</b> de las ' + V2.num(d.todas) + ' con lo escogido' : '<b>' + V2.num(d.total) + '</b> facturas') +
      (d.valor ? ' · <span class="v2-plata">' + V2.cop(d.valor) + '</span>' : '') + '. Primero, las que más días llevan.</p>' +
      '<div class="tbl-wrap"><table class="v2-tabla v2-tabla-densa ar-tabla"><thead><tr><th>Factura</th><th>Entidad</th><th>Mes</th>' +
      '<th class="v2-num" title="Días hábiles desde la fecha de la factura, contados al día del informe">Días hábiles</th><th class="v2-num">Valor</th><th>Qué tiene</th><th></th></tr></thead><tbody>' +
      d.filas.map(function (x) {
        // Quién radicó, cuando la carpeta lo dice («(NO CONSTA…)» y la carpeta de
        // Facturación no son una persona, y lo segundo ya lo dice el estado).
        var quien = x.quien && x.quien.indexOf('(') !== 0 && x.quien.indexOf('CARPETA COMPARTIDA') !== 0 ? x.quien : '';
        var debajo = [x.estado_texto, quien, x.envio ? 'envío ' + x.envio : ''].filter(Boolean).join(' · ');
        return (
          '<tr><td class="v2-mono">' + esc(x.factura) + (x.f_factura ? '<small class="ar-debajo">' + V2.fechaDia(x.f_factura) + '</small>' : '') + '</td>' +
          '<td>' + esc(x.entidad) + '<small class="ar-debajo">' + esc(debajo) + '</small></td>' +
          '<td class="ar-mes">' + esc(x.mes_texto) + '</td>' +
          '<td class="v2-num">' + (x.dias === null ? '—' : V2.etiqueta(V2.num(x.dias), x.dias > 22 ? 'rojo' : x.dias > 15 ? 'ambar' : 'gris')) + '</td>' +
          '<td class="v2-num">' + (x.valor === null ? '—' : V2.cop(x.valor)) + '</td>' +
          '<td class="ar-que-tiene">' + esc(x.que_tiene || '—') + '</td>' +
          '<td><button type="button" class="btn-secondary btn-sm" data-factura="' + esc(x.factura) + '">Revisar soportes</button></td></tr>'
        );
      }).join('') +
      '</tbody></table></div>' +
      '<div class="v2-paginas"><span>Mostrando ' + V2.num(desde) + '–' + V2.num(desde + d.filas.length - 1) + ' de ' + V2.num(d.total) + '</span>' +
      '<span class="v2-paginas-botones"><span class="v2-mono" style="margin-right:6px">Pág ' + V2.num(d.pagina) + ' de ' + V2.num(paginas) + '</span>' +
      '<button type="button" data-pag="-1" aria-label="Página anterior"' + (d.pagina <= 1 ? ' disabled' : '') + '>' + V2.icono('izquierda') + '</button>' +
      '<button type="button" data-pag="1" aria-label="Página siguiente"' + (d.pagina >= paginas ? ' disabled' : '') + '>' + V2.icono('derecha') + '</button></span></div>';
    res.querySelectorAll('[data-pag]').forEach(function (b) {
      b.onclick = function () {
        e.pagina = d.pagina + Number(b.getAttribute('data-pag'));
        cargarLista(e);
      };
    });
    res.querySelectorAll('[data-factura]').forEach(function (b) {
      b.onclick = function () { abrirFactura(b.getAttribute('data-factura')); };
    });
  }

  // ════════ 3. Una factura, documento por documento ════════════════════
  function abrirFactura(numero, mirarPdf) {
    var titulo = 'Revisar soportes · ' + String(numero).toUpperCase().replace(/\s+/g, '');
    var v = V2.ventana(titulo, V2.cargando(mirarPdf ? 'Abriendo los PDF que no se reconocen: cada uno viaja por la red…' : 'Leyendo las carpetas de la factura en Y:…'), { ancha: true });
    v.cuerpo.parentNode.classList.add('ar-ventana');
    seguro(api('/radicacion-y/asistente/factura/' + encodeURIComponent(String(numero).replace(/[^0-9A-Za-z]/g, '')) + (mirarPdf ? '?mirar_pdf=true' : ''))).then(function (d) {
      if (!v.cuerpo.isConnected) return;
      if (d._error) {
        V2.error(v.cuerpo, d._error, function () { abrirFactura(numero, mirarPdf); });
        return;
      }
      pintarFactura(v, d);
    });
  }
  function obligatoriosHtml(d) {
    return '<div class="ar-oblig">' + d.obligatorios.map(function (o) {
      return '<div class="ar-oblig-uno ar-o-' + (TONO_DEL_OBLIGATORIO[o.estado] || 'gris') + '"><span class="ar-oblig-que">' + esc(o.que) + '</span>' +
        V2.etiqueta(o.estado, TONO_DEL_OBLIGATORIO[o.estado]) +
        (o.archivo ? '<span class="v2-mono ar-oblig-archivo">' + esc(o.archivo) + '</span>' : '') +
        (o.detalle ? '<small>' + esc(o.detalle) + '</small>' : '') + '</div>';
    }).join('') + '</div>';
  }
  function documentoHtml(x) {
    var adentro = (x.adentro || []).length
      ? '<small class="ar-adentro">Adentro: ' + x.adentro.map(function (a) {
          return '<span class="v2-mono">' + esc(a.nombre) + '</span> (' + esc(a.tipo) + ')';
        }).join(', ') + '</small>'
      : '';
    return (
      '<tr><td>' + V2.etiqueta(x.estado, TONO_DEL_DOCUMENTO[x.estado]) + '</td>' +
      '<td><b class="v2-mono ar-nombre">' + esc(x.nombre) + '</b><small class="ar-debajo">' + esc(TIPO_EN_CLARO[x.tipo] || x.tipo) +
      (x.que_es && x.que_es !== x.tipo ? ' · ' + esc(x.que_es) : '') + ' · ' + peso(x.tamano) + '</small>' + adentro + '</td>' +
      '<td>' + (x.nombre_esperado
        ? '<span class="v2-mono ar-esperado">' + esc(x.nombre_esperado) + '</span><small class="ar-debajo">' + esc(x.como_se_propone) + '</small>'
        : '<span class="v2-tenue">' + (x.estado === 'VALIDADO' ? 'Está bien' : '—') + '</span>') + '</td>' +
      '<td class="ar-por-que">' + esc(x.por_que) + (x.pista_por_contenido ? '<small class="ar-debajo"><b>Por dentro:</b> ' + esc(x.pista_por_contenido) + '</small>' : '') + '</td></tr>'
    );
  }
  function documentosHtml(d) {
    if (!d.documentos.length) return '';
    var rutaDe = {};
    d.carpetas.forEach(function (c) { rutaDe[c.carpeta] = c.ruta; });
    var orden = [];
    var por = {};
    d.documentos.forEach(function (x) {
      if (!por[x.carpeta]) {
        por[x.carpeta] = [];
        orden.push(x.carpeta);
      }
      por[x.carpeta].push(x);
    });
    return orden.map(function (c) {
      return (
        '<div class="ar-carpeta"><div class="ar-carpeta-cabeza"><span data-icono="archivo" aria-hidden="true"></span><span class="v2-mono ar-ruta" title="' + esc(rutaDe[c] || c) + '">' + esc(c) + '</span>' +
        '<button type="button" class="btn-secondary btn-sm" data-copiar="' + esc(rutaDe[c] || c) + '">' + V2.icono('copiar') + 'Copiar la ruta</button></div>' +
        '<div class="tbl-wrap"><table class="v2-tabla v2-tabla-densa ar-docs"><thead><tr><th>Estado</th><th>Documento (como se llama hoy)</th><th>Cómo se debería llamar</th><th>Por qué</th></tr></thead><tbody>' +
        por[c].map(documentoHtml).join('') + '</tbody></table></div></div>'
      );
    }).join('');
  }
  function enviosHtml(d) {
    if (!d.envios.length) return '';
    return '<h3 class="ar-sub">La evidencia de que se subió</h3>' + d.envios.map(function (x) {
      function lista(titulo, nombres) {
        return nombres.length ? '<small class="ar-debajo"><b>' + titulo + ':</b> ' + nombres.map(function (n) { return '<span class="v2-mono">' + esc(n) + '</span>'; }).join(', ') + '</small>' : '';
      }
      return '<div class="ar-bloque">' + V2.etiqueta(x.estado, TONO_DE_LA_EVIDENCIA[x.estado]) + ' <span class="v2-mono ar-ruta">' + esc(x.carpeta) + '</span>' +
        ' <button type="button" class="btn-secondary btn-sm" data-copiar="' + esc(x.ruta) + '">' + V2.icono('copiar') + 'Copiar la ruta</button>' +
        lista('Evidencia', x.evidencias) + lista('Con la palabra ERROR', x.errores) + lista('No dicen qué son', x.dudosos) +
        (x.nota ? '<small class="ar-debajo">' + esc(x.nota) + '</small>' : '') + '</div>';
    }).join('');
  }
  function net22Html(d) {
    var n = d.net22;
    if (!n) return '';
    return '<h3 class="ar-sub">En el servidor de Facturación (net22)</h3><div class="ar-bloque">' +
      (n.falta.length
        ? V2.etiqueta('LE FALTA', 'rojo') + ' ' + esc(n.falta.join(', ')) + '.'
        : V2.etiqueta('COMPLETA', 'verde') + ' Tiene el PDF, el XML, los documentos de la DIAN, el RIPS y el CUV.') +
      '<small class="ar-debajo">' + (n.mirado_ahora ? 'Mirado ahora en su carpeta de net22.' : esc(n.nota)) + '</small>' +
      (n.carpeta ? '<small class="ar-debajo"><span class="v2-mono ar-ruta">' + esc(n.carpeta) + '</span> <button type="button" class="btn-secondary btn-sm" data-copiar="' + esc(n.carpeta) + '">' + V2.icono('copiar') + 'Copiar la ruta</button></small>' : '') +
      '</div>';
  }
  function pintarFactura(v, d) {
    var i = d.del_informe;
    var p = d.paquete;
    var c = d.cuenta;
    var resumen = i
      ? '<p class="ar-resumen"><b>' + esc(i.entidad) + '</b> · ' + esc(i.estado_texto) + (i.mes_texto ? ' · ' + esc(i.mes_texto) : '') +
        (i.valor !== null ? ' · <span class="v2-plata">' + V2.cop(i.valor) + '</span>' : '') +
        (i.f_factura ? ' · factura del ' + V2.fechaDia(i.f_factura) : '') +
        (i.dias !== null ? ' · ' + V2.num(i.dias) + ' días hábiles' : '') +
        (i.f_radicacion ? ' · radicada el ' + V2.fechaDia(i.f_radicacion) : '') + '</p>' +
        (i.hallazgos.length ? '<p class="ar-chips">' + i.hallazgos.map(function (h) { return V2.etiqueta(h.corto, TONO_DEL_GRUPO[h.grupo]); }).join(' ') + '</p>' : '')
      : '<p class="ar-resumen v2-tenue">Esta factura no está en el último informe: se muestra lo que hay hoy en Y: con su número.</p>';
    var cuentas = [
      [c.validados, 'validado', 'validados', 'verde'], [c.con_observacion, 'con observación', 'con observación', 'ambar'],
      [c.mal_nombrados, 'mal nombrado', 'mal nombrados', 'rojo'], [c.duplicados, 'repetido', 'repetidos', 'morado'],
      [c.revision_humana, 'para revisar', 'para revisar', 'ambar'], [c.faltantes, 'faltante', 'faltantes', 'rojo'],
    ].filter(function (x) { return x[0]; }).map(function (x) { return V2.etiqueta(V2.num(x[0]) + ' ' + (x[0] === 1 ? x[1] : x[2]), x[3]); }).join(' ');
    var sinArchivos = !d.documentos.length;
    v.cuerpo.innerHTML =
      resumen +
      '<div class="ar-paquete ar-p-' + (TONO_DEL_PAQUETE[p.estado] || 'gris') + '"><div><span class="ar-paquete-k">Sus soportes</span>' +
      '<b class="ar-paquete-estado">' + esc(PAQUETE_EN_CLARO[p.estado] || p.estado) + '</b></div>' +
      '<div class="ar-paquete-texto">' + (p.pendiente.length
        ? '<ul>' + p.pendiente.map(function (t) { return '<li>' + esc(t) + '</li>'; }).join('') + '</ul>'
        : '<p>Tiene el XML, el RIPS y el CUV, y ningún documento con reparo. El motor no mira los soportes médicos ni lo que pide cada entidad.</p>') +
      (cuentas ? '<p class="ar-chips">' + cuentas + '</p>' : '') + '</div></div>' +
      (d.avisos.length ? d.avisos.map(function (t) { return '<p class="ar-aviso ar-aviso-ambar">' + esc(t) + '</p>'; }).join('') : '') +
      (sinArchivos ? '' : '<h3 class="ar-sub">Lo que la norma exige siempre</h3>' + obligatoriosHtml(d)) +
      (d.faltantes.length ? '<p class="v2-tenue ar-donde"><b>Dónde se buscó:</b> ' + esc(d.faltantes[0].donde_se_busco) + '</p>' : '') +
      (d.notas.length ? '<p class="v2-tenue ar-donde">' + d.notas.map(esc).join(' · ') + '</p>' : '') +
      (d.documentos.length ? '<h3 class="ar-sub">Los documentos, uno por uno (' + V2.num(c.documentos) + ')</h3>' + documentosHtml(d) : '') +
      enviosHtml(d) + net22Html(d) +
      '<div class="v2-ventana-pie ar-pie-ventana"><span class="v2-tenue">Leído de Y: el ' + esc(V2.fechaHora(d.leido_en)) +
      ' · Nada se cambió: los nombres propuestos son una guía.</span><span class="ar-empuje"></span>' +
      (d.pdf_sin_reconocer && !d.pdf_mirados
        ? '<button type="button" class="btn-secondary btn-sm" id="ar-mirar-pdf" title="Abre cada PDF que el nombre no deja reconocer y lee el título de su primera página. Tarda más: cada PDF viaja por la red.">' +
          V2.icono('ojo') + (d.pdf_sin_reconocer === 1 ? 'Mirar por dentro el PDF que no se reconoce' : 'Mirar por dentro los ' + V2.num(d.pdf_sin_reconocer) + ' PDF que no se reconocen') + '</button>'
        : '') +
      '<button type="button" class="btn-secondary btn-sm" id="ar-releer">' + V2.icono('regenerar') + 'Volver a leer</button></div>';
    v.cuerpo.querySelectorAll('[data-copiar]').forEach(function (b) {
      b.onclick = function () { copiar(b.getAttribute('data-copiar')); };
    });
    var mirar = v.cuerpo.querySelector('#ar-mirar-pdf');
    if (mirar) mirar.onclick = function () { abrirFactura(d.factura, true); };
    v.cuerpo.querySelector('#ar-releer').onclick = function () { abrirFactura(d.factura, d.pdf_mirados); };
    V2.pintarIconos(v.cuerpo);
  }

  V2.asistenteRadicacion = { montar: montar, abrirFactura: abrirFactura };
})();
