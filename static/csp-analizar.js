/* Manejadores de la pantalla «Analizar glosa» sin atributos en línea.
   La CSP estricta bloquea `onclick`, `oninput`, etc. escritos en el HTML.
   Aquí se conectan por archivo externo: los botones traen `data-pa-accion`
   (y, si hace falta, `data-pa-dato` / `data-pa-dato2`) y se atienden por
   delegación. Cada acción hace exactamente lo que hacía el atributo en línea. */
(function () {
  'use strict';

  function arg(el, nombre) {
    return el.getAttribute(nombre) || '';
  }

  function accionPaMenu(id, el) {
    paMenu(id, el);
  }

  var ACCIONES = {
    login: function () {
      doLogin();
    },
    'sidebar-tab': function (el) {
      sidebarTab(el, arg(el, 'data-pa-dato'));
    },
    'menu-mas': function (el) {
      accionPaMenu('pa-menu-mas', el);
    },
    'menu-modelo': function (el) {
      accionPaMenu('pa-menu-modelo', el);
    },
    'editar-eps': function () {
      paEditar('eps');
    },
    voz: function () {
      paToggleVoz();
    },
    enviar: function () {
      paEnviar();
    },
    'subir-pdf': function () {
      paMenuCerrar();
      document.getElementById('f-pdf').click();
    },
    'preguntar-pdf': function () {
      paMenuCerrar();
      paModoPregunta(true);
    },
    'foto-glosa': function () {
      paMenuCerrar();
      fotoGlosaOCR();
    },
    'pegar-correo': function () {
      paMenuCerrar();
      paPegarCorreoEPS();
    },
    'buscar-cups': function () {
      paMenuCerrar();
      paAbrirCampo('cups-buscador-input');
    },
    guia: function () {
      paMenuCerrar();
      paGuiaArrancar();
    },
    'ver-campos': function () {
      paMenuCerrar();
      paCambiarModo('form');
    },
    'empezar-de-nuevo': function () {
      paMenuCerrar();
      paLimpiarFormulario();
    },
    'mis-glosas': function () {
      sidebarTab(document.querySelector('.sn-item[data-tip="Mis glosas"]'), 'mis-glosas');
    },
    'preparar-dia': function () {
      prepararElDia();
    },
    borradores: function () {
      verBorradoresAutoPilot();
    },
    'espera-eps': function () {
      verBandejaEsperaEPS();
    },
    'importar-recepcion': function () {
      EMBEBIDA.ir('/importar-recepcion');
    },
    'cerrar-campos': function () {
      paCambiarModo('guia');
    },
    etapa: function (el) {
      setEtapa(el);
    },
    tono: function (el) {
      setTono(el);
    },
    'limpiar-pdf': function () {
      limpiarSoportesPDF();
    },

    /* Pastillas, preguntas a los PDF y lo que vence. */
    editar: function (el) {
      paEditar(arg(el, 'data-pa-dato'));
    },
    'usar-entidad': function (el) {
      paUsarEntidad(arg(el, 'data-pa-dato'));
    },
    'usar-factura': function (el) {
      paUsarFactura(arg(el, 'data-pa-dato'));
    },
    'reintentar-soportes': function (el) {
      paReintentarSoportes(arg(el, 'data-pa-dato'));
    },
    'ver-soportes-detalle': function (el) {
      _verSoportesDetalle(arg(el, 'data-pa-dato'));
    },
    'abrir-pdf': function () {
      var e = document.getElementById('f-pdf');
      if (e) e.click();
    },
    'quitar-pdf': function (el) {
      paQuitarPdf(Number(arg(el, 'data-pa-dato')));
    },
    'modo-pregunta-no': function () {
      paModoPregunta(false);
    },
    'ir-a-conceptos': function () {
      paIrAConceptos();
    },
    'venc-reintentar': function () {
      paVencimientos();
    },
    'venc-ver': function () {
      paVerVencimientos();
    },
    'cerrar-respuesta-pdf': function () {
      paCerrarRespuestaPdf();
    },
    'preguntar-soportes': function () {
      paPreguntarALosSoportes();
    },
    'ver-pagina-subida': function (el) {
      paVerPaginaSubida(Number(arg(el, 'data-pa-dato')), Number(arg(el, 'data-pa-dato2')));
    },

    /* Guía de preguntas. */
    'guia-lanzar': function () {
      paGuiaLanzar();
    },
    'guia-atras': function () {
      paGuiaAtras();
    },
    'guia-cerrar': function () {
      paGuiaCerrar();
    },
    'guia-saltar': function () {
      paGuiaSaltar();
    },
    'guia-responder-null': function () {
      paGuiaResponder(null);
    },
    'guia-responder-valor': function (el) {
      paGuiaResponder(arg(el, 'data-pa-dato'));
    },
    'guia-responder-eps': function () {
      paGuiaResponder(document.getElementById('pg-eps').value);
    },
    'guia-responder-fechas': function () {
      paGuiaResponder({
        rad: document.getElementById('pg-rad').value,
        rec: document.getElementById('pg-rec').value,
      });
    },
    'guia-responder-factura': function () {
      paGuiaResponder({
        factura: document.getElementById('pg-fac').value,
        radicado: document.getElementById('pg-radic').value,
      });
    },
    'guia-responder-valor-campo': function () {
      paGuiaResponder(document.getElementById('pg-val').value || '0');
    },
    'guia-responder-texto': function () {
      paGuiaResponder(document.getElementById('pg-txt').value);
    },
    'guia-responder-ok': function () {
      paGuiaResponder('ok');
    },
    'guia-elegir-pdf': function () {
      document.getElementById('f-pdf').click();
    },
    'avisos-analizar': function () {
      PA_SALTADOS._avisos = true;
      paEnviar();
    },
    'avisos-corregir-fechas': function () {
      paEditar('fechas');
    },
    'avisos-corregir-texto': function () {
      paGuiaCerrar();
      var caja = document.getElementById('f-glosa');
      if (caja) caja.focus();
    },
    'avisar-pdf-reanalizar': function (el) {
      PA_SALTADOS._pdfNoSeLee = true;
      paGuiaCerrar();
      var id = parseInt(arg(el, 'data-pa-dato'), 10) || 0;
      if (id) reanalizarConIA(id, arg(el, 'data-pa-dato2') === '1');
      else paEnviar();
    },
    'avisar-pdf-nueva': function () {
      paGuiaCerrar();
      nuevaGlosa();
    },
    'avisar-pdf-cancelar': function () {
      paGuiaCerrar();
    },

    /* Quién redacta. */
    'ia-modo': function (el) {
      paIAEscoger(arg(el, 'data-pa-dato'));
    },
    'ia-modelo': function (el) {
      paIAEscoger(null, arg(el, 'data-pa-dato'));
    },

    /* Resultado del análisis. */
    'error-otro-valor': function () {
      paPedirOtroValor();
    },
    'reintentar-analizar': function () {
      analizar();
    },
    reanalizar: function (el) {
      reanalizarConIA(Number(arg(el, 'data-pa-dato')));
    },
    'reintentar-reanalisis': function (el) {
      paReintentarReanalisis(Number(arg(el, 'data-pa-dato')));
    },
    'copiar-dictamen-actual': function () {
      copiarDictamenActual();
    },
    'responder-glosa': function (el) {
      responderGlosa(Number(arg(el, 'data-pa-dato')));
    },
    'aplicar-recomendacion': function (el) {
      aplicarRecomendacionIA(Number(arg(el, 'data-pa-dato')), arg(el, 'data-pa-dato2'));
    },
    'toggle-detalle': function (el) {
      var detalle = document.getElementById(arg(el, 'data-pa-dato'));
      if (!detalle) return;
      detalle.style.display = detalle.style.display === 'block' ? 'none' : 'block';
    },
    'refinar-chip': function (el) {
      setRefinarInline(arg(el, 'data-pa-dato'));
    },
    'aplicar-refinar': function () {
      aplicarRefinarInline();
    },
    'imprimir-dictamen': function () {
      imprimirDictamen();
    },
    'copiar-dictamen': function (el, ev) {
      copiarDictamen(ev);
    },
    'marcar-respondida': function (el) {
      var id = Number(arg(el, 'data-pa-dato'));
      var factura = arg(el, 'data-pa-dato2');
      if (arg(el, 'data-pa-modo') === 'confirmar') confirmarDatosYMarcar(id, factura, el);
      else marcarFacturaRespondida(id, factura, el);
    },
    'lote-marcar-respondida': function (el) {
      confirmarDatosLoteYMarcar(Number(arg(el, 'data-pa-dato')), arg(el, 'data-pa-dato2'), el);
    },
    'imprimir-lote': function () {
      imprimirLoteConsolidado();
    },
    'toggle-chat-glosa': function (el) {
      toggleChatGlosa(Number(arg(el, 'data-pa-dato')), el);
    },
    'escuchar-dictamen': function (el) {
      escucharDictamen(arg(el, 'data-pa-dato'), el);
    },
    'nueva-glosa': function () {
      nuevaGlosa();
    },
    'validar-prerradicacion': function () {
      validarPreRadicacion();
    },
    'abrir-respuesta-dgh': function (el) {
      abrirRespuestaDGH(Number(arg(el, 'data-pa-dato')), arg(el, 'data-pa-dato2'));
    },
    'dgh-guardar': function (el) {
      _respuestaDGHGuardar(arg(el, 'data-pa-dato'));
    },
    'abrir-corregir-amano': function (el) {
      abrirCorregirAMano(Number(arg(el, 'data-pa-dato')), arg(el, 'data-pa-dato2'));
    },
    'guardar-corregir-amano': function (el) {
      guardarCorregirAMano(Number(arg(el, 'data-pa-dato')), arg(el, 'data-pa-dato2'), el);
    },
    'cerrar-corregir-amano': function (el) {
      cerrarCorregirAMano(arg(el, 'data-pa-dato'));
    },
    'ver-versiones': function () {
      verHistorialVersiones();
    },
    'guardar-gold': function () {
      guardarComoPlantillaGoldInline();
    },
    'res-pestana': function (el) {
      resCambiarPestana(el);
    },

    /* Comentarios del resultado. */
    'thread-toggle': function () {
      toggleThread();
    },
    'thread-enviar': function () {
      enviarComentario();
    },
    'thread-resolver': function (el) {
      resolverComentario(Number(arg(el, 'data-pa-dato')), Number(arg(el, 'data-pa-dato2')));
    },
    'thread-eliminar': function (el) {
      eliminarComentario(Number(arg(el, 'data-pa-dato')), Number(arg(el, 'data-pa-dato2')));
    },

    /* Herramientas del resultado. */
    'copiar-ganador': function (el) {
      copiarGanadorHistorico(Number(arg(el, 'data-pa-dato')));
    },
    'auditar-forense': function (el) {
      auditarForense(arg(el, 'data-pa-dato'), arg(el, 'data-pa-dato2'));
    },
    'copiar-auditoria': function (el) {
      copiarAuditoriaForense(arg(el, 'data-pa-dato'));
    },
    'cerrar-preview-auditoria': function () {
      ocultarPreviewAuditoria();
    },
    'descargar-auditoria': function (el) {
      descargarAuditoriaForense(arg(el, 'data-pa-dato'), arg(el, 'data-pa-dato2'));
    },

    /* Conceptos de la factura y glosa duplicada. */
    'cargar-concepto': function (el) {
      cargarConceptoDeFactura(arg(el, 'data-pa-dato'));
    },
    'modo-concepto': function (el) {
      setModoConcepto(arg(el, 'data-pa-dato'), arg(el, 'data-pa-dato2'), el);
    },
    'responder-todos-conceptos': function () {
      responderTodosLosConceptos();
    },
    'ocultar-conceptos': function () {
      var caja = document.getElementById('f-factura-conceptos');
      if (caja) caja.style.display = 'none';
    },
    'ver-glosa': function (el, ev) {
      if (ev && ev.preventDefault) ev.preventDefault();
      sidebarTab(document.querySelector('.sn-item[data-tip=Historial]'), 'historial');
      var id = parseInt(arg(el, 'data-pa-dato'), 10);
      setTimeout(function () {
        abrirGlosa(id);
      }, 300);
    },

    /* Borrador recuperable. */
    'draft-restaurar': function () {
      _draftRestoreClick();
    },
    'draft-descartar': function () {
      _draftDismissClick();
    },
  };

  function conectar(id, evento, funcion) {
    var el = document.getElementById(id);
    if (el) el.addEventListener(evento, funcion);
  }

  var CAMBIOS = {
    'valor-parcial': function (el) {
      setValorParcial(arg(el, 'data-pa-dato'), el.value);
    },
  };

  function alCambiar(ev) {
    var el = ev.target && ev.target.closest ? ev.target.closest('[data-pa-cambio]') : null;
    if (!el) return;
    var nombre = el.getAttribute('data-pa-cambio');
    if (Object.prototype.hasOwnProperty.call(CAMBIOS, nombre)) {
      CAMBIOS[nombre](el, ev);
    }
  }

  function alHacerClic(ev) {
    var el = ev.target && ev.target.closest ? ev.target.closest('[data-pa-accion]') : null;
    if (!el) return;
    var nombre = el.getAttribute('data-pa-accion');
    if (Object.prototype.hasOwnProperty.call(ACCIONES, nombre)) {
      ACCIONES[nombre](el, ev);
    }
  }

  function alPulsarTecla(ev) {
    var t = ev.target;
    if (!t || !t.closest) return;
    var pestanas = t.closest('[data-pa-teclado="pestanas"]');
    if (pestanas && (ev.key === 'ArrowRight' || ev.key === 'ArrowLeft')) {
      if (typeof resTeclaPestana === 'function') {
        resTeclaPestana({
          key: ev.key,
          currentTarget: pestanas,
          preventDefault: function () {
            ev.preventDefault();
          },
        });
      }
      return;
    }
    var hilo = t.closest('[data-pa-teclado="thread"]');
    if (hilo && (ev.key === 'Enter' || ev.key === ' ')) {
      ev.preventDefault();
      toggleThread();
    }
  }

  function enlazar() {
    document.addEventListener('click', alHacerClic);
    document.addEventListener('change', alCambiar);
    document.addEventListener('keydown', alPulsarTecla);

    // 16-12-2026: Enter en la contraseña también entra, como antes del #1534.
    conectar('login-pass', 'keydown', function (ev) {
      if (ev.key === 'Enter') doLogin();
    });
    conectar('login-totp', 'keydown', function (ev) {
      if (ev.key === 'Enter') doLogin();
    });
    conectar('f-glosa', 'input', function (ev) {
      paCambioDeTexto(ev);
      paPreviewLiveDebounced();
      detectarEpsEnGlosa();
      paPintarPastillas();
    });
    conectar('f-glosa', 'paste', function () {
      setTimeout(detectarEpsEnGlosa, 50);
    });
    conectar('f-glosa', 'keydown', function (ev) {
      paTeclaEnLaCaja(ev);
    });
    conectar('f-foto-glosa', 'change', function () {
      _procesarFotoGlosa(this);
    });
    conectar('eps-sel', 'change', function () {
      paPintarPastillas();
    });
    conectar('f-factura', 'input', function () {
      buscarConceptosFactura(this.value);
      paPintarPastillas();
    });
    conectar('f-factura', 'change', function () {
      paPintarPastillas();
    });
    conectar('f-rad', 'change', function () {
      paPintarPastillas();
    });
    conectar('f-rec', 'change', function () {
      paPintarPastillas();
    });
    conectar('f-valacp', 'change', function () {
      paPintarPastillas();
    });
    conectar('f-pdf', 'change', function () {
      validarPDFs(this);
    });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', enlazar);
  } else {
    enlazar();
  }
})();
