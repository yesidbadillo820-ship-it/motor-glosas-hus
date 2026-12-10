/* Validadores — las pestañas «RIPS» y «ADRES (FURIPS)» (11-11-2026).

   Yesid, 11-11-2026, después de la prueba y error de este botón: «dale,
   arregle los diez y siga con Consultar». Antes la pestaña «RIPS» vivía en
   v2-pantallas.js y la del ADRES era la pantalla de siempre, en su marco.

   Qué cambió, por el número de cada punto de la prueba
   (bitacora/2026-11-11_0917_prueba-y-error-de-validadores.md):
   1. el RIPS se revisa por POST /validador-rips/revisar
      (app/services/validador_rips.py): estructura, lo que no puede ser y la
      cuenta. El veredicto dice lo que es —«Sin reparos en lo que se pudo
      revisar»— y debajo sale qué se revisó y qué no;
   3. el botón se apaga con el primer clic (un doble clic anotaba dos veces);
   5. un FURIPS vacío sale como error, sin botón de Excel (lo dice el motor);
   6. las autorizaciones avisan cuando nada de lo subido es un RIPS, y dicen
      cuántos RIPS se leyeron y cuántos archivos no lo eran;
   7. cada herramienta está una sola vez: en «RIPS», la revisión y el buscador
      de autorizaciones (que trabaja con RIPS); en «ADRES», su validador;
   8. el rol de consulta no las tiene en el menú; si llega por la dirección,
      se le dice que son pantallas de trabajo;
   9. los avisos de error los escribe el motor en claro: aquí solo se muestran;
   10. lo último que se hizo se conserva al cambiar de pantalla; se dice qué
       archivos no se tuvieron en cuenta; se pueden revisar varios RIPS de una
       vez; sin entidad no salen dos puntos seguidos; y el resultado dice si
       se usó la IA.
   (El 2 y el 4 son del motor: los repetidos por paciente y el Excel del ADRES.)

   09-12-2026: en «ADRES (FURIPS)» va también el cuadro «Revisar el FUR y el FUR de
   servicios». Yesid: «si hagalo porque no encontre esa pantalla de prevalidador». Lo
   revisa POST /validador-adres/fur (app/services/prevalidador_fur.py).

   No hay lógica de negocio aquí: se sube, se pregunta y se pinta. */
(function () {
  'use strict';
  var esc = V2.esc;
  var api = V2.api;

  // Lo mismo que revisa el motor (app/services/validador_rips.py, MAX_MB):
  // se mira antes de subir para no mandar por la red lo que va a rechazar.
  var MAX_MB_RIPS = 30;
  var MAX_RIPS_POR_VEZ = 50;
  var EXT_ADRES = '.txt, .zip, .json, .xml y .pdf';

  // Lo último que se hizo en cada cuadro. Vive mientras la página esté
  // abierta: al pasar a otra pantalla y volver, sigue ahí.
  var rips = { filas: [], hora: '', corriendo: false };
  var aut = { html: '', corriendo: false };
  var adres = { trabajo: null, corriendo: false, sondeo: null };
  var fur = { r: null, error: '', hora: '', corriendo: false };

  function hora() {
    return new Date().toTimeString().slice(0, 5);
  }
  function plural(n, uno, varios) {
    return V2.num(n) + ' ' + (n === 1 ? uno : varios);
  }
  function soloTrabajo(cont, titulo, sub) {
    // Igual que en «Radicar facturas nuevas» (RF-14): al rol de consulta no se
    // le pintan botones que el motor le va a negar.
    cont.innerHTML =
      V2.cabeza(titulo, sub) +
      '<section class="v2-caja">' +
      V2.vacio(
        'Esta pantalla es de trabajo',
        'La usan gestor, coordinación y administración. Con el rol de consulta no se validan archivos.'
      ) +
      '</section>';
  }

  // ════════ Pestaña «RIPS» ════════════════════════════════════════════
  function validadorRips(cont) {
    var SUB = 'Revise el RIPS de una factura antes de radicar y busque los números de autorización en los RIPS.';
    if (!V2.puedeEditar()) {
      soloTrabajo(cont, 'Validador RIPS', SUB);
      return;
    }
    cont.innerHTML =
      V2.cabeza('Validador RIPS', SUB) +
      '<div class="vd-dos">' +
      '<section class="v2-panel"><div class="v2-panel-cabeza"><h2>RIPS de una factura</h2></div><div class="v2-panel-cuerpo">' +
      '<p class="v2-sub">Escoja el JSON del RIPS; puede escoger varios. El motor revisa la estructura, lo que no puede ser ' +
      '(en cero, negativo, fechas imposibles) y la cuenta, y dice qué no pudo revisar. ' +
      'Cada revisión queda anotada con su nombre en el libro de la pre-auditoría, aparte de lo que manda el sistema de facturación.</p>' +
      '<label class="v2-campo">Archivo JSON del RIPS<input type="file" id="vr-archivo" accept=".json,application/json" multiple/></label>' +
      '<div class="v2-ventana-pie" style="justify-content:flex-start"><button type="button" class="btn-primary" id="vr-revisar">Revisar el RIPS</button></div>' +
      '<div id="vr-resultado"></div></div></section>' +
      '<section class="v2-panel"><div class="v2-panel-cabeza"><h2>Números de autorización en los RIPS</h2></div><div class="v2-panel-cuerpo">' +
      '<p class="v2-sub">Sale un Excel con los servicios sin autorización, con otro número o con la palabra «null». ' +
      'Suba los RIPS, el ZIP de la carpeta, o escoja la carpeta completa: también se revisan sus subcarpetas.</p>' +
      '<label class="v2-campo">Archivos .json o un .zip<input type="file" id="vu-archivos" multiple accept=".json,.zip"/></label>' +
      '<label class="v2-campo">O una carpeta completa<input type="file" id="vu-carpeta" webkitdirectory directory multiple/>' +
      '<span class="v2-tenue">De la carpeta solo se suben los .json; lo demás se queda en su equipo.</span></label>' +
      '<div class="v2-ventana-pie" style="justify-content:flex-start"><button type="button" class="btn-primary" id="vu-buscar">Buscar y bajar el Excel</button></div>' +
      '<div id="vu-estado"></div></div></section></div>';

    var boton = cont.querySelector('#vr-revisar');
    boton.onclick = function () {
      revisarRips(cont, boton);
    };
    boton.disabled = rips.corriendo;
    pintarRips(cont);

    var buscar = cont.querySelector('#vu-buscar');
    buscar.onclick = function () {
      buscarAutorizaciones(cont, buscar);
    };
    buscar.disabled = aut.corriendo;
    if (aut.html) cont.querySelector('#vu-estado').innerHTML = aut.html;
  }

  function revisarRips(cont, boton) {
    var archivos = Array.prototype.slice.call(cont.querySelector('#vr-archivo').files || []);
    if (!archivos.length) {
      V2.aviso('Escoja primero el JSON del RIPS.', 'error');
      return;
    }
    if (archivos.length > MAX_RIPS_POR_VEZ) {
      V2.aviso('Escoja hasta ' + MAX_RIPS_POR_VEZ + ' RIPS por vez (escogió ' + archivos.length + ').', 'error');
      return;
    }
    // Se apaga YA: antes se apagaba después de leer el archivo, y un doble
    // clic alcanzaba a mandar la misma revisión dos veces.
    boton.disabled = true;
    rips.corriendo = true;
    rips.filas = [];
    rips.hora = '';
    var i = 0;
    function sigue() {
      if (i >= archivos.length) {
        rips.corriendo = false;
        rips.hora = hora();
        pintarRips(null);
        return;
      }
      var archivo = archivos[i++];
      rips.avance = 'Revisando ' + archivo.name + (archivos.length > 1 ? ' (' + i + ' de ' + archivos.length + ')' : '') + '…';
      pintarRips(null);
      if (archivo.size > MAX_MB_RIPS * 1024 * 1024) {
        rips.filas.push({ nombre: archivo.name, error: 'El archivo pasa de ' + MAX_MB_RIPS + ' MB: no parece el RIPS de una factura.' });
        sigue();
        return;
      }
      var fd = new FormData();
      fd.append('archivo', archivo, archivo.name);
      api('/validador-rips/revisar', { method: 'POST', body: fd })
        .then(function (r) {
          rips.filas.push({ nombre: archivo.name, r: r });
        })
        .catch(function (e) {
          rips.filas.push({ nombre: archivo.name, error: e.message });
        })
        .then(sigue);
    }
    sigue();
  }

  var TONO = { SIN_REPAROS: 'verde', CON_ADVERTENCIAS: 'ambar', CON_ERRORES: 'rojo' };

  // Pinta lo último que se revisó. `cont` puede faltar: la revisión sigue
  // aunque se haya pasado a otra pantalla, y se pinta donde esté el cuadro.
  function pintarRips() {
    var caja = document.getElementById('vr-resultado');
    var boton = document.getElementById('vr-revisar');
    if (boton) boton.disabled = rips.corriendo;
    if (!caja) return;
    var html = '';
    if (rips.corriendo) html += V2.cargando(rips.avance || 'Revisando…');
    if (rips.filas.length > 1) html += resumenRips();
    html += rips.filas
      .map(function (f, n) {
        var abierto = rips.filas.length === 1 || (f.r && f.r.veredicto === 'CON_ERRORES' && rips.filas.length <= 5);
        return bloqueRips(f, n, abierto);
      })
      .join('');
    if (rips.filas.length === 1 && rips.hora && !rips.corriendo) {
      html += '<p class="v2-tenue">Revisado a las ' + esc(rips.hora) + '.</p>';
    }
    caja.innerHTML = html;
  }

  function resumenRips() {
    var n = { SIN_REPAROS: 0, CON_ADVERTENCIAS: 0, CON_ERRORES: 0, mal: 0 };
    rips.filas.forEach(function (f) {
      if (f.error) n.mal++;
      else n[f.r.veredicto]++;
    });
    var partes = [];
    if (n.SIN_REPAROS) partes.push(n.SIN_REPAROS + ' sin reparos');
    if (n.CON_ADVERTENCIAS) partes.push(n.CON_ADVERTENCIAS + ' con advertencias');
    if (n.CON_ERRORES) partes.push(n.CON_ERRORES + ' para corregir');
    if (n.mal) partes.push(plural(n.mal, 'archivo que no se pudo revisar', 'archivos que no se pudieron revisar'));
    return (
      '<p class="vd-resumen">' +
      (rips.hora ? 'Revisados a las ' + esc(rips.hora) + ': ' : '') +
      '<b>' + plural(rips.filas.length, 'archivo', 'archivos') + '</b>' +
      (partes.length ? ' · ' + esc(partes.join(' · ')) : '') +
      '</p>'
    );
  }

  function bloqueRips(f, n, abierto) {
    var cabeza, cuerpo;
    if (f.error) {
      cabeza = V2.etiqueta('No se pudo revisar', 'gris') + ' <span class="vd-archivo">' + esc(f.nombre) + '</span>';
      cuerpo = '<p class="vd-error" role="alert">' + esc(f.error) + '</p>';
    } else {
      var r = f.r;
      // Sin dos puntos seguidos cuando falta un dato («Factura X · · $ 68.000»).
      var datos = ['Factura ' + r.factura, plural(r.servicios, 'servicio', 'servicios')];
      if (r.usuarios > 1) datos.push(plural(r.usuarios, 'paciente', 'pacientes'));
      datos.push(V2.cop(r.valor));
      cabeza =
        V2.etiqueta(r.titulo, TONO[r.veredicto] || 'gris') +
        ' <span class="v2-tenue">' + esc(datos.join(' · ')) + '</span>' +
        ' <span class="vd-archivo">' + esc(f.nombre) + '</span>';
      cuerpo = detalleRips(r);
    }
    return (
      '<details class="vd-bloque"' + (abierto ? ' open' : '') + ' data-n="' + n + '"><summary>' + cabeza + '</summary>' +
      '<div class="vd-cuerpo">' + cuerpo + '</div></details>'
    );
  }

  function tablaHallazgos(lista) {
    return (
      '<div class="tbl-wrap"><table class="v2-tabla vd-hallazgos"><thead><tr><th>Dónde</th><th>Qué pasa</th><th>Cómo se arregla</th></tr></thead><tbody>' +
      lista
        .map(function (h) {
          return (
            '<tr><td>' + esc(h.donde || '') + '</td><td>' +
            (h.nivel === 'ERROR' ? '' : V2.etiqueta('Aviso', 'ambar') + ' ') + esc(h.que || '') +
            '</td><td class="v2-tenue">' + esc(h.como || '') + '</td></tr>'
          );
        })
        .join('') +
      '</tbody></table></div>'
    );
  }

  function detalleRips(r) {
    var html = '';
    var faltaron = r.estructura_errores + r.estructura_avisos - r.estructura.length;
    if (r.estructura.length) {
      html +=
        '<h3 class="vd-h">Estructura del RIPS: ' +
        esc([
          r.estructura_errores ? plural(r.estructura_errores, 'error', 'errores') : '',
          r.estructura_avisos ? plural(r.estructura_avisos, 'aviso', 'avisos') : '',
        ].filter(Boolean).join(' y ')) +
        '</h3>' +
        tablaHallazgos(r.estructura) +
        (faltaron > 0 ? '<p class="v2-tenue">Se muestran los primeros ' + V2.num(r.estructura.length) + '; hay ' + V2.num(faltaron) + ' más del mismo tipo.</p>' : '');
    }
    if (r.coherencia.length) {
      html += '<h3 class="vd-h">Lo que no puede ser</h3>' + tablaHallazgos(r.coherencia);
    }
    var alertas = (r.cuenta && r.cuenta.alertas) || [];
    if (alertas.length) {
      html +=
        '<h3 class="vd-h">La cuenta: ' + plural(alertas.length, 'reparo', 'reparos') +
        (r.cuenta.valor_en_riesgo ? ' · en riesgo ' + V2.cop(r.cuenta.valor_en_riesgo) : '') + '</h3>' +
        '<div class="tbl-wrap"><table class="v2-tabla"><thead><tr><th>Código</th><th>Qué pasa</th><th>Severidad</th><th class="v2-num">En riesgo</th></tr></thead><tbody>' +
        alertas
          .map(function (a) {
            return (
              '<tr><td>' + esc(a.codigo_glosa || '') + '</td><td><b>' + esc(a.titulo || '') + '</b><div class="v2-tenue">' + esc(a.detalle || '') + '</div></td><td>' +
              V2.etiqueta(a.severidad === 'BLOQUEO' ? 'Corregir' : 'Revisar', a.severidad === 'BLOQUEO' ? 'rojo' : 'ambar') +
              '</td><td class="v2-num">' + V2.cop(a.valor_en_riesgo) + '</td></tr>'
            );
          })
          .join('') +
        '</tbody></table></div>';
    }
    if (!r.estructura.length && !r.coherencia.length && !alertas.length) {
      html += '<p class="v2-tenue">Sin reparos en la estructura ni en la cuenta.</p>';
    }
    html +=
      '<div class="vd-revision"><div><b>Se revisó</b><ul>' +
      (r.revisado || []).map(function (x) { return '<li>' + esc(x) + '</li>'; }).join('') +
      '</ul></div><div><b>No se revisó</b><ul>' +
      (r.no_revisado || []).map(function (x) { return '<li>' + esc(x) + '</li>'; }).join('') +
      '</ul></div></div>' +
      '<p class="v2-tenue">' + (r.con_ia ? 'Esta revisión usó la IA para cruzar las notas clínicas.' : 'Esta revisión no usó la IA.') + '</p>';
    return html;
  }

  // ── Autorizaciones ───────────────────────────────────────────────────
  function buscarAutorizaciones(cont, boton) {
    var sueltos = cont.querySelector('#vu-archivos').files || [];
    var carpeta = cont.querySelector('#vu-carpeta').files || [];
    var fd = new FormData();
    var n = 0;
    var i;
    for (i = 0; i < sueltos.length; i++) {
      fd.append('archivos', sueltos[i], sueltos[i].name);
      n++;
    }
    // De la carpeta solo viajan los .json, y con sus subcarpetas en el
    // nombre: así dos RIPS que se llaman igual en carpetas distintas no se
    // pisan en el motor.
    for (i = 0; i < carpeta.length; i++) {
      if (/\.json$/i.test(carpeta[i].name)) {
        fd.append('archivos', carpeta[i], carpeta[i].webkitRelativePath || carpeta[i].name);
        n++;
      }
    }
    var caja = cont.querySelector('#vu-estado');
    if (!n) {
      V2.aviso(
        carpeta.length ? 'En esa carpeta no hay archivos .json.' : 'Escoja primero los RIPS, el ZIP o la carpeta.',
        'error'
      );
      return;
    }
    boton.disabled = true;
    aut.corriendo = true;
    aut.html = V2.cargando('Subiendo ' + plural(n, 'archivo', 'archivos') + ' y buscando…');
    caja.innerHTML = aut.html;
    function mostrar(html) {
      aut.corriendo = false;
      aut.html = html;
      var c = document.getElementById('vu-estado');
      var b = document.getElementById('vu-buscar');
      if (c) c.innerHTML = html;
      if (b) b.disabled = false;
    }
    api('/validador-adres/autorizaciones', { method: 'POST', body: fd, blob: true })
      .then(function (r) {
        V2.bajar(r.blob, r.nombre || 'INFORME_AUTORIZACIONES_RIPS.xlsx');
        var leidos = parseInt(r.cabecera('x-rips-leidos'), 10);
        var no = parseInt(r.cabecera('x-rips-no-leidos'), 10) || 0;
        mostrar(
          '<p>' + V2.etiqueta('Informe descargado', 'verde') + ' ' +
          (isNaN(leidos) ? esc(plural(n, 'archivo', 'archivos')) + ' subidos.' : (leidos === 1 ? 'Se leyó' : 'Se leyeron') + ' <b>' + esc(plural(leidos, 'RIPS', 'RIPS')) + '</b>.') +
          (no ? ' <b>' + esc(plural(no, 'archivo no era un RIPS', 'archivos no eran un RIPS')) + '</b>: ' + (no === 1 ? 'está' : 'están') + ' al final de la hoja RESUMEN.' : '') +
          ' <span class="v2-tenue">(' + esc(hora()) + ')</span></p>'
        );
      })
      .catch(function (e) {
        mostrar('<p class="vd-error" role="alert">' + esc(e.message) + '</p>');
      });
  }

  // ════════ Pestaña «ADRES (FURIPS)» ══════════════════════════════════
  function validadorAdres(cont) {
    var SUB = 'Valide las reclamaciones del ADRES (FURIPS 1 y 2) contra la Circular 022 de 2023 y cruce cada una con sus soportes.';
    if (!V2.puedeEditar()) {
      soloTrabajo(cont, 'Validador ADRES', SUB);
      return;
    }
    cont.innerHTML =
      V2.cabeza('Validador ADRES', SUB) +
      '<section class="v2-panel"><div class="v2-panel-cabeza"><h2>Validar las reclamaciones (FURIPS 1 y 2)</h2></div><div class="v2-panel-cuerpo">' +
      '<p class="v2-sub">Suba los <b>FURIPS1*.txt</b> y <b>FURIPS2*.txt</b>, o el ZIP de la carpeta con los soportes adentro ' +
      '(RIPS, CUV, XML de la factura, factura y epicrisis). La validación corre por detrás y, al terminar, se baja el Excel con el resultado. ' +
      'Máximo 500 MB por archivo.</p>' +
      '<label class="v2-campo">Archivos o ZIP<input type="file" id="va-archivos" multiple accept=".txt,.zip,.json,.xml,.pdf"/></label>' +
      '<div class="v2-ventana-pie" style="justify-content:flex-start"><button type="button" class="btn-primary" id="va-validar">Validar</button></div>' +
      '<div id="va-estado"></div></div></section>' +
      '<section class="v2-panel"><div class="v2-panel-cabeza"><h2>Revisar el FUR y el FUR de servicios (Excel)</h2></div><div class="v2-panel-cuerpo">' +
      '<p class="v2-sub">Antes de subirlos al ADRES. El <b>FUR</b> es la plantilla de primera vez (hoja «Prevalidador»); el de <b>servicios</b>, ' +
      'la plantilla «Hoja», la que arma el robot del FUR de servicios. Se revisa la forma, las fechas, las cuentas y el código SOAT y, ' +
      'si el motor alcanza el servidor de facturación electrónica, que lo facturado sume lo mismo que el RIPS. Puede subir uno solo o los dos.</p>' +
      '<label class="v2-campo">FUR (Excel)<input type="file" id="vf-fur" accept=".xlsx"/></label>' +
      '<label class="v2-campo">FUR de servicios (Excel)<input type="file" id="vf-ser" accept=".xlsx"/></label>' +
      '<div class="v2-ventana-pie" style="justify-content:flex-start"><button type="button" class="btn-primary" id="vf-revisar">Revisar</button></div>' +
      '<div id="vf-resultado"></div></div></section>';

    var boton = cont.querySelector('#va-validar');
    boton.onclick = function () {
      validarAdres(cont, boton);
    };
    var revisar = cont.querySelector('#vf-revisar');
    revisar.onclick = function () {
      revisarFur(cont, revisar);
    };
    pintarAdres();
    pintarFur();
    // Si quedó una validación corriendo, se le sigue preguntando.
    if (adres.trabajo && adres.corriendo) mirarAdres();
    // Al salir de la pantalla se deja de preguntar; la validación sigue en el
    // motor y al volver se retoma con su número.
    window.addEventListener('hashchange', function parar() {
      clearTimeout(adres.sondeo);
      adres.sondeo = null;
      window.removeEventListener('hashchange', parar);
    });
  }

  function validarAdres(cont, boton) {
    var archivos = cont.querySelector('#va-archivos').files;
    if (!archivos.length) {
      V2.aviso('Escoja primero los archivos.', 'error');
      return;
    }
    var fd = new FormData();
    for (var i = 0; i < archivos.length; i++) fd.append('archivos', archivos[i]);
    boton.disabled = true;
    clearTimeout(adres.sondeo);
    adres.corriendo = true;
    adres.trabajo = { id: '', estado: 'SUBIENDO', mensaje: 'Subiendo ' + plural(archivos.length, 'archivo', 'archivos') + '…' };
    pintarAdres();
    api('/validador-adres/validar', { method: 'POST', body: fd })
      .then(function (r) {
        adres.trabajo = {
          id: r.trabajo_id,
          estado: r.estado || 'EN_COLA',
          mensaje: 'Se recibieron ' + plural(r.archivos, 'archivo', 'archivos') + '. Validando…',
          archivos: r.archivos,
          descartados: r.descartados || [],
        };
        pintarAdres();
        mirarAdres();
      })
      .catch(function (e) {
        adres.corriendo = false;
        adres.trabajo = { id: '', estado: 'ERROR', mensaje: e.message };
        pintarAdres();
      });
  }

  function mirarAdres() {
    clearTimeout(adres.sondeo);
    var t = adres.trabajo;
    if (!t || !t.id) return;
    api('/validador-adres/estado/' + t.id)
      .then(function (e) {
        if (adres.trabajo !== t) return; // ya se pidió otra
        t.estado = e.estado;
        t.mensaje = e.mensaje || '';
        t.progreso = e.progreso;
        t.total = e.total;
        t.facturas = e.facturas;
        if (e.estado === 'LISTO' || e.estado === 'ERROR') {
          adres.corriendo = false;
          t.hora = hora();
          pintarAdres();
          return;
        }
        pintarAdres();
        // Las primeras preguntas van más seguidas: un paquete pequeño queda
        // listo en un segundo y no tiene por qué esperar tres.
        t.vistas = (t.vistas || 0) + 1;
        if (document.getElementById('va-estado')) adres.sondeo = setTimeout(mirarAdres, t.vistas <= 4 ? 700 : 3000);
      })
      .catch(function (ex) {
        if (adres.trabajo !== t) return;
        adres.corriendo = false;
        t.estado = 'ERROR';
        t.mensaje = ex.message;
        pintarAdres();
      });
  }

  function pintarAdres() {
    var caja = document.getElementById('va-estado');
    var boton = document.getElementById('va-validar');
    if (boton) boton.disabled = adres.corriendo;
    if (!caja) return;
    var t = adres.trabajo;
    if (!t) {
      caja.innerHTML = '';
      return;
    }
    var descartados = (t.descartados || []).length
      ? '<p class="v2-tenue">No se tuvieron en cuenta: <b>' + esc(t.descartados.join(', ')) + '</b>. Solo se aceptan ' + esc(EXT_ADRES) + '.</p>'
      : '';
    if (t.estado === 'LISTO') {
      caja.innerHTML =
        '<p>' + V2.etiqueta('Listo', 'verde') + ' ' + esc(t.mensaje || 'Validación completada.') + ' · <b>' +
        esc(plural(t.facturas || 0, 'factura', 'facturas')) + '</b>' +
        (t.hora ? ' <span class="v2-tenue">(' + esc(t.hora) + ')</span>' : '') + '</p>' +
        descartados +
        '<button type="button" class="btn-primary" id="va-bajar">Bajar el Excel del resultado</button>';
      caja.querySelector('#va-bajar').onclick = function () {
        var b = this;
        b.disabled = true;
        api('/validador-adres/excel/' + t.id, { blob: true })
          .then(function (r) {
            V2.bajar(r.blob, r.nombre || 'INFORME_VALIDACION_FURIPS.xlsx');
          })
          .catch(function (e) {
            V2.aviso(e.message, 'error');
          })
          .then(function () {
            b.disabled = false;
          });
      };
      return;
    }
    if (t.estado === 'ERROR') {
      caja.innerHTML = '<p class="vd-error" role="alert">' + esc(t.mensaje || 'La validación falló.') + '</p>' + descartados;
      return;
    }
    caja.innerHTML =
      V2.cargando((t.mensaje || 'Validando…') + (t.total && t.estado === 'VALIDANDO' ? ' (' + (t.progreso || 0) + ' de ' + t.total + ')' : '')) +
      descartados;
  }

  // ── El FUR y el FUR de servicios (09-12-2026) ─────────────────────────
  function revisarFur(cont, boton) {
    var archivoFur = (cont.querySelector('#vf-fur').files || [])[0];
    var archivoSer = (cont.querySelector('#vf-ser').files || [])[0];
    if (!archivoFur && !archivoSer) {
      V2.aviso('Escoja el FUR, el FUR de servicios o los dos.', 'error');
      return;
    }
    var fd = new FormData();
    if (archivoFur) fd.append('fur', archivoFur, archivoFur.name);
    if (archivoSer) fd.append('ser', archivoSer, archivoSer.name);
    boton.disabled = true;
    fur.corriendo = true;
    fur.r = null;
    fur.error = '';
    pintarFur();
    api('/validador-adres/fur', { method: 'POST', body: fd })
      .then(function (r) {
        fur.r = r;
      })
      .catch(function (e) {
        fur.error = e.message;
      })
      .then(function () {
        fur.corriendo = false;
        fur.hora = hora();
        pintarFur();
      });
  }

  function pintarFur() {
    var caja = document.getElementById('vf-resultado');
    var boton = document.getElementById('vf-revisar');
    if (boton) boton.disabled = fur.corriendo;
    if (!caja) return;
    if (fur.corriendo) {
      caja.innerHTML = V2.cargando('Revisando…');
      return;
    }
    if (fur.error) {
      caja.innerHTML = '<p class="vd-error" role="alert">' + esc(fur.error) + '</p>';
      return;
    }
    var r = fur.r;
    if (!r) {
      caja.innerHTML = '';
      return;
    }
    var datos = [];
    if (r.factura) datos.push('Factura ' + r.factura);
    if (r.servicios) datos.push(plural(r.servicios, 'servicio', 'servicios'));
    if (r.valor) datos.push(V2.cop(r.valor));
    var html =
      '<p>' + V2.etiqueta(r.titulo, TONO[r.veredicto] || 'gris') +
      (datos.length ? ' <span class="v2-tenue">' + esc(datos.join(' · ')) + '</span>' : '') +
      (fur.hora ? ' <span class="v2-tenue">(' + esc(fur.hora) + ')</span>' : '') + '</p>';
    if (r.fur.length) html += '<h3 class="vd-h">El FUR</h3>' + tablaHallazgos(r.fur);
    if (r.ser.length) html += '<h3 class="vd-h">El FUR de servicios</h3>' + tablaHallazgos(r.ser);
    if (r.cruce.length) html += '<h3 class="vd-h">Entre los dos y con el RIPS</h3>' + tablaHallazgos(r.cruce);
    html +=
      '<div class="vd-revision"><div><b>Se revisó</b><ul>' +
      (r.revisado || []).map(function (x) { return '<li>' + esc(x) + '</li>'; }).join('') +
      '</ul></div><div><b>No se revisó</b><ul>' +
      (r.no_revisado || []).map(function (x) { return '<li>' + esc(x) + '</li>'; }).join('') +
      '</ul></div></div>';
    caja.innerHTML = html;
  }

  // Mientras algo corre, la recarga por versión nueva espera (MP-14).
  if (window.SDS_VERSION) {
    SDS_VERSION.corriendo(function () {
      if (adres.corriendo) return 'la validación del ADRES';
      if (fur.corriendo) return 'la revisión del FUR';
      if (rips.corriendo) return 'la revisión del RIPS';
      if (aut.corriendo) return 'la búsqueda de autorizaciones';
      return '';
    });
  }

  V2.pantalla('validador', { titulo: 'Validador RIPS', mostrar: validadorRips });
  V2.pantalla('validador-adres', { titulo: 'Validador ADRES', mostrar: validadorAdres });
})();
