### Lo pendiente del 28-11: «Sí quedó» y «No quedó» en la ventana, los errores callados de plata y estado, y la guía 1.4 (28-11) (Claude Code)

Yesid fusionó el PR #1308 (el plan del fin de semana) a las 12:26 del 28-11-2026 y pidió:
«Y sigue con todo lo pendiente». De lo pendiente de la semana, casi todo espera una
decisión suya o algo que solo se hace en el PC o en los portales. Desde aquí se hizo lo
que no decide por nadie, en la rama `opencode/pendientes-28-11`:

- **«Sí quedó» y «No quedó» en la ventana de «Marcar radicada» (G-63).** Cuando el robot
  deja una factura en duda (envió y el portal no confirmó), la ventana ya no manda a
  «Radicar respuestas»: trae ahí mismo el número de radicado (si no lo tiene a la vista,
  queda «verificado a mano») y los dos botones. Usan la misma ruta y las mismas reglas
  de «Radicar respuestas».
  - «Sí quedó» la deja radicada. Si el robot iba con el GI de la ventana, queda con ese
    GI y su carpeta. DAN dice «¡Quedó radicada!», no «el robot la radicó».
  - «No quedó» la devuelve a la cola, y la ventana lo dice.
  - Mientras el robot sigue en el portal esperando el aviso, no se pregunta.
  - Se probó en un navegador contra el motor de prueba, con dos FOMAG dudosas
    inventadas: una con cada botón. Con el código de antes, el recuadro no existía.
- **52 errores callados más, revisados** (de la lista que dejó el plan del fin de
  semana). Primero los que pueden dejar mal una radicación, el estado de una glosa o un
  valor de plata. Ninguno cambia lo que hace el motor: la diferencia es que ahora se sabe.
  Ahora avisan en el registro:
  - **la búsqueda de la tarifa pactada:** si fallaba, el motor seguía como si la EPS no
    tuviera tarifa pactada;
  - **el «valor en riesgo» de Vencimientos:** un valor que no es número se saltaba y el
    total salía más bajo;
  - **el texto fijo que va a DGH, la liquidación de la tarifa oficial que recibe la IA
    y el total de la factura del XML de NET22;**
  - **los registros de «Auditoría» que no quedaban:** reabrir para corregir, la
    consulta forense, las rutas importadas y la consulta de soportes;
  - **la importación que no se pudo marcar ERROR y el resultado del análisis que no se
    pudo guardar en disco.**

  Los otros 34 llevan escrita su razón: probar el formato o la codificación siguiente,
  saltar una carpeta que no se deja leer, cerrar un archivo. Los 8 de los robots de
  FOMAG y GENESIS están entre ellos, porque quien los llama ya dice el error («No
  encontré el GUARDAR del cuadro del detalle»). Quedan 354 sin revisar, y la lista de la
  guardia solo baja.
- **La guía de uso 1.4, en texto y en Word.** El Word no se sacaba desde el 17-11.
  Ahora trae lo del 18 al 28 de noviembre, con «Sí quedó» y «No quedó», y sus 32
  imágenes.
- **P-266 en el registro** (pendiente de Yesid): un renglón de OBJECIONES con un valor
  que no es un número se queda fuera de la lista «por aclarar» (PN-59), como antes, pero
  ahora el registro lo dice.
- **`PROYECTO.md` al día:** lo hecho hoy, P-266 y lo que falta.
- **Lo que no se hizo, y por qué:**
  - **F1, partir `app/main.py`:** es el archivo que más tocan las otras sesiones (los
    PR chocarían), y muchas pruebas cambian piezas de ese archivo. Pide una sesión solo
    para eso, con la batería como red.
  - **Ocultar las copias viejas de la caja de conceptos:** primero hay que contar en el
    PC, solo leyendo, cuántas hay (bitácora del 23-11, 16:30). Aquí no está la base del
    hospital.
  - **DAN azul noche (P-265):** Yesid preguntó «Como quedo Dan» y se le mostró el de hoy
    (el del 26-11) en sus seis estados, con el boceto al lado. Sus cuatro respuestas no
    han llegado: no se tocó.

#### PENDIENTE
- **Lo decide Yesid:**
  - P-266 (el renglón con valor que no es número);
  - P-265 (DAN azul noche y los temas);
  - los estados viejos de éxito «OK_SIN_DIALOGO» y «TERMINADA_SIN_CARTEL»;
  - P-261 a P-264 y G-62.
- **Borrar del `.env` del PC el renglón `GLOSAS_CORREO_CLAVE=`** que se guardó el 26-11
  (bitácora del 26-11, 11:34): no sirve y es una clave escrita a la vista. Lo hace
  Yesid; aquí las claves no se leen.
- **Cambiar la clave de Horus**, que quedó escrita en el chat el 27-11.
- **F1** y **las copias viejas de la caja de conceptos** (arriba, el porqué).
- **Los 354 errores callados que quedan**, de a poco.

#### LO QUE SIGUE
- Yesid revisa y fusiona el PR de `opencode/pendientes-28-11`. Después, en el PC:
  `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA` (sesión normal, sin bots
  corriendo). La próxima factura que el robot deje en duda se resuelve en la misma
  ventana, con «Sí quedó» o «No quedó».
- Lo del PC del plan del fin de semana sigue igual (bitácora del 27-11, 17:12): mirar el
  aviso de la clave de IA y el de dos motores, y correr una vez la prueba rápida.

#### CHANGELOG
- **G-63.** `static/v2/v2-bandeja.js`:
  - `textoDudosa()` y `esDudosa()` (la dudosa se pregunta solo con el robot terminado);
  - el recuadro `data-robot="dudosa"`, con `radicado_dudosa`, `si-quedo` y `no-quedo`;
  - en `prenderElRobot`, la llamada a `/radicacion/{id}/verificar`, `porUnaPersona` y
    Enter que no envía la ventana;
  - `comoVaElRobot` dice la dudosa sin corrida y el «↩️» de «No quedó».
- **Pruebas de G-63.** `tests/test_frontend/navegador/motor_de_la_bandeja.py`: dos FOMAG
  dudosas (HUS0000970005 y 970006). `tests/test_frontend/test_marcar_radicada_por_su_canal.py`:
  4 pruebas nuevas (navegador y node). `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md`: lo cuenta.
- **Errores callados, primera tanda:** `app/api/routers/workflow.py` ([AUDITORIA]),
  `app/services/resultados_analisis.py` ([ANALISIS]), `app/services/informe_radicacion_y.py`
  ([INFORME-Y]), y razones en `tools/radicar_glosas_fomag.py`,
  `tools/responder_glosas_genesis.py`, `analizar.py` y `preauditoria_*`.
  Pruebas: `tests/test_services/test_lo_que_se_guarda_en_disco_avisa.py` (3) y
  `test_e00_seguridad::test_si_la_auditoria_no_queda_lo_dice`.
- **Errores callados, segunda tanda:**
  - avisos: `tarifa_lookup_service` y `predictor_glosas` ([TARIFA]), `tarifas_oficiales`
    ([TARIFA-OFICIAL]), `motor_vencimientos` (`_avisar_valor_raro`, una vez por glosa),
    `exportar_dgh` ([DGH]), `net22_facturas` ([NET22]), `objeciones_dgh_service`
    ([OBJECIONES]), `auditor_forense`, `rutas_factura` y `soportes` ([AUDITORIA]),
    `auto_responder_service` ([EXCEL-EMAIL]) e `informe_radicacion_y` ([INFORME-Y]);
  - 21 razones (`# adorno:`) en otros 14 archivos de `app/`;
  - pruebas: `tests/test_services/test_lo_que_toca_plata_avisa.py` (6).
- `tests/test_calidad/errores_tragados_conocidos.json` rehecha (baja en 36 funciones).
- `docs/GUIA_DE_USO_MOTOR_DE_GLOSAS.md` y `.docx`: versión 1.4.
- `docs/DECISIONES_DEL_AUDITOR.md`: P-266. `PROYECTO.md`: «Qué falta y qué está
  bloqueado» al día.
