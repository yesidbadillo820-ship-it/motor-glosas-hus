### Los 253 errores callados que quedaban: 40 avisan y 213 llevan su razón (28-11) (Claude Code)

Yesid pidió «Sigue con todo» el 28-11-2026, con el PR de las implementaciones del día
(#1310) ya abierto en borrador. A la guardia de los errores callados le quedaban 253
sitios sin revisar, en 133 archivos. Son los sitios donde el código atrapa un error y
no dice nada. Ninguno toca, por su nombre, radicación, estado ni plata: esos se
revisaron en la mañana. Estos se revisaron uno por uno, con el mismo criterio: si
pueden dar un resultado malo sin decirlo, ahora avisan; si no, llevan escrita su razón.
Va en la misma rama, `opencode/implementaciones-28-11`, y en el mismo PR.

- **Ahora avisan 40.** Esto era lo que salía mal sin decirlo:
  - en el motor:
    - **el historial de glosas.** Si la fecha «desde» o «hasta» no era una fecha, la
      lista salía sin ese filtro, y parecía filtrada;
    - **el acta de conciliación en Excel.** Si la cantidad de facturas no se dejaba
      leer, o venía en letras («CUARENTA»), el motor no comparaba ese número con las
      facturas de la tabla, y no decía nada. Ahora la revisión del acta lo marca como
      hallazgo: «la cantidad de facturas no se dejó leer». Con letras no había ningún
      error que atrapar, porque el número salía 0, y esa era la causa real: también se
      arregló;
    - **el armado del paquete.** Si una carpeta no se dejaba leer, pasaban tres cosas
      sin aviso: sus facturas salían «sin carpeta», los días de una entidad no salían,
      o salía la lista de un día anterior. Además, si no se podía leer la carpeta
      escogida para los paquetes, se armaban en la de siempre. Y si no sabía cuál es la
      carpeta de notificaciones (Y:) o la raíz de los soportes, la guarda que impide
      escribir en ellas no las cuidaba;
    - **el auditor del dictamen.** Dos revisiones suyas podían no correr y el dictamen
      salía como revisado: la de RE9602 con contrato existente y la del texto de la
      extemporánea o la ratificada;
    - **el forense.** Si no podía guardar lo que ya revisó, la siguiente vez se le
      volvía a pagar a la IA por lo mismo;
    - **el resumen de las automatizaciones.** Los valores del Excel que no son un
      número no se sumaban, y el total salía más bajo sin decir por qué;
    - el correo, los RIPS, el texto fijo, las páginas de los soportes, la vista previa,
      el puntaje, la búsqueda de CUPS, el autopiloto y la recepción de glosas. En todos
      estos, lo que no se pudo hacer ahora queda en el registro del motor.
  - en los robots de `tools/`:
    - **el que arma el GI** decía «sin evidencia» de una factura sin haber mirado una
      carpeta que no abrió;
    - **la auditoría de devoluciones** dejaba una factura sin RIPS ni soportes cuando
      la carpeta estaba ahí;
    - **el de la autorización de Google.** Si no lograba retirar el permiso de una
      cuenta equivocada, el permiso seguía vivo. Ahora dice dónde quitarlo a mano:
      https://myaccount.google.com/permissions;
    - **el del lote del Dispensario** podía decir «ninguna carpeta de radicación fuera
      de la lista» sin haber podido mirar la carpeta madre;
    - **el de los correos de glosas** archivaba con la fecha de hoy un correo con la
      fecha dañada. Ahora lo avisa, como ya avisaba cuando la fecha está fuera de rango;
    - **en SIIFA**, un renglón «OK» sin su número de seguimiento no dejaba saber cuál
      glosa había subido;
    - **en la Suite**, lo sacado de un ZIP que no aceptaba su fecha quedaba con la de
      hoy, y una base DGH vieja parecía la más nueva;
    - **el agente de lotes**: si no lograba avisarle al motor que un lote falló, el
      motor seguía mostrando el lote «en curso»;
    - **el de las notas crédito** seguía como si fuera otro PDF cuando no podía
      compararlo con el que ya estaba en la carpeta.
  - Dos de los 40, los del armado del paquete, siguen sin avisar cuando la carpeta del
    mes o del día no existe. Eso es lo normal, y lleva su razón escrita. Cualquier otro
    error lo dicen.
- **Los otros 213 llevan su razón escrita** (`# adorno: …`), por ejemplo «se prueba la
  codificación siguiente», «cerrar el navegador» o «limpiar un temporal». Entre ellos
  hay 14 alrededor del registro de «Auditoría»: ese registro ya avisa solo cuando no
  puede anotar algo («[REGISTRO] no se pudo anotar…»), y repetir el aviso afuera
  sobraba.
- **Ningún robot ni pantalla cambia lo que hace**: solo dicen lo que antes callaban. Lo
  único nuevo que se ve en pantalla es el hallazgo del acta.
- **La guardia queda en cero.** Su lista de los ya conocidos
  (`tests/test_calidad/errores_tragados_conocidos.json`) quedó vacía. Desde hoy, un
  error callado nuevo sin su razón hace fallar la batería.
- **Las cuentas salen del medidor** (`tools/radiografia_errores.py`):
  - antes había 528 sitios callados: 275 con su razón y 253 sin revisar;
  - ahora hay 490, todos con su razón. Los 38 que bajaron son los que avisan del todo.
- **Tres bots de doble clic, al día.** AUDITAR_DEV_EPS, SEMAFORO_GLOSAS y TXT_A_EXCEL
  llevan su motor adentro, y se pusieron al día con su `.py`.
- **Pruebas: 25 nuevas**, 16 del motor y 9 de los robots.
  - Las 22 que buscan un aviso fallan con el código de antes, porque ese aviso no
    existía (se comprobó texto por texto).
  - Las otras 3 cuidan que lo bueno no avise: una fecha bien escrita, una cantidad que
    sí es número y el mes que no tiene carpeta.
- **La batería entera dio VERDE** sobre `4e03515a`, que trae todo el código de arriba.
  - 34.307 pruebas pasan, 59 se saltan y ninguna falla.
  - El formato, los errores y el juego dorado también pasan.
  - Las pruebas tardaron 18 minutos.
  - Son 25 más que en la batería del mediodía (34.282): justo las nuevas.
  - Los commits de después solo tocan la bitácora, el registro y el tablero, y sus 69
    pruebas pasan.
- **Algo que no cuadra, y lo decide Yesid (P-268).** El bot que renombra las notas
  crédito (`renombrar_y_organizar_notas.py`) reemplaza sin decirlo el PDF que ya está
  en la carpeta cuando tiene el mismo nombre y otro tamaño, y el de antes se pierde.
  Su hermano (`reorganizar_pdfs_renombrados.py`) deja ese mismo caso como «CONFLICTO» y
  no toca ninguno. No se cambió: quedó en el registro, con la propuesta de que los dos
  hagan lo mismo.

#### PENDIENTE
- **Lo decide Yesid:** P-268 (las notas crédito con el mismo nombre y otro tamaño). Lo
  demás que espera su decisión sigue igual que en la bitácora de las implementaciones
  del 28-11 (12:18): P-267, P-266, PN-88, P-261 a P-264, G-62 y los dos estados viejos
  de éxito.
- **Fusionar el #1310**, que ya trae esto. Después, el #1307 se cierra sin fusionar. Las
  dos cosas las hace Yesid.

#### LO QUE SIGUE
- Yesid revisa y fusiona el #1310. Después, en el PC:
  `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA` (sesión normal, sin bots
  corriendo).
- Desde ahora, la guardia frena cada error callado nuevo que no lleve su razón: se
  arregla cuando aparezca, en el mismo cambio que lo trae.

#### CHANGELOG
- **Avisos nuevos en `app/`:**
  - `glosa_repository._aviso_de_fecha` (`[HISTORIAL]`, en `_query_con_filtros`);
  - `acta_conciliacion_excel`: campo `Acta.cantidad_facturas_ilegible`, que
    `leer_acta` llena en el `except` y cuando `_dinero` da 0 con un texto sin cifras, y
    hallazgo en `revisar()`;
  - `armar_paquete` (`[PAQUETE]`): `carpeta_paquetes`, `_raices_de_origen` (2),
    `_indice_mes` y `Paquetes.lista_de`. En `_indice_mes` y `Paquetes.dias_de`,
    `FileNotFoundError` queda con su razón y `OSError` avisa;
  - `auditor_dictamen._no_corrio`, `auditor_forense._cache_no_quedo` (3 sitios),
    `automatizaciones._resumir_excel` (cuenta los que no son número),
    `autopilot_service`, `email_service` (`_anotar`, `emails_de_medicos_auditores`),
    `recepcion_service._procesar_filas_conceptos`, `rips_localizador._rips_en`,
    `texto_fijo_detector._aviso` (3 sitios), `ubicacion_soportes.leer_pdfs`, y los
    routers `analizar` (`preview_glosa`, `score_breakdown`) y `cups` (3).
- **Avisos nuevos en `tools/`:** `agente_bots_hus._atender_lote`,
  `armar_gi_notificacion.indexar` (2), `auditar_devoluciones_eps._recolectar_carpeta`,
  `autorizar_correo_glosas._revocar`,
  `glosas_dispensario/bot_lote_dispensario.carpetas_fuera_de_la_lista`,
  `organizar_correos_glosas.fecha_local_correo`, `renombrar_y_organizar_notas.procesar_pdf`,
  `siifa_corregir_rechazadas.ids_subidos` y
  `suite_cartera_hus/nucleo/archivos.extraer_zip_recursivo`.
- **Razones (`# adorno:`):** 213, en la primera línea del cuerpo del `except`.
- `tests/test_calidad/errores_tragados_conocidos.json`: `{}`.
- `tools/AUDITAR_DEV_EPS.cmd`, `tools/SEMAFORO_GLOSAS.cmd` y `tools/TXT_A_EXCEL.cmd`,
  rehechos con `python tools/embeber_py_en_cmd.py --escribir`.
- Pruebas: `tests/test_services/test_lo_que_se_callaba_ya_se_dice.py` (nuevo, 16) y 9
  más en `tests/test_tools/test_los_robots_avisan_lo_que_saltan.py` (helper
  `_auditar_devoluciones`).
- `docs/DECISIONES_DEL_AUDITOR.md`: P-268 (sección 7, Dispensario / SIMED).
  `PROYECTO.md`: al día.
