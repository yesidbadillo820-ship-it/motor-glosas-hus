### Importar recepción: la descarga que tumbaba la página, la IA que quedaba a medias y los radicables con el letrero (14-10)

**Lo que reportó Yesid (14-10, importaciones #11 a #13):** «SUBI EL FORMATO DE
EXCEL Y EL SISTEMA ME SACO ESTAS GLOSAS Y CADA VEZ QUE LE DI DESCARGAR EL
ARCHIVO SE CAYO LA PAGINA».

**Lo que se encontró, con los dos Excel-respuesta que mandó:**

- **El Excel-respuesta reescribía el export entero del DGH.** El Excel del 13
  de octubre trae, además de INICIAL, RATIFICADA y DEVOLUCIONES, la hoja «i»
  con 38.417 renglones. Para anotar las tres hojas chicas, el motor abría y
  volvía a escribir el libro completo: 52 a 67 s y unos 900 MB por cada clic,
  con el motor sin atender a nadie. **Ahora se anotan solo las hojas de
  recepción y lo demás se copia tal como llegó: 3 s y 126 MB**, y los valores
  salen iguales. Una revisión en contra validó la salida contra el esquema
  oficial de Excel y con LibreOffice.
- **El Excel radicable de COOSALUD tardaba 92 s** (37.536 renglones, uno por
  concepto), y el túnel corta hacia los 100 s. Convertía el mismo dictamen a
  texto en cada renglón. **Ahora 20 s**, con el archivo idéntico celda por
  celda.
- **La lista decía «IA: 454/454 listas» y era falso**: contaba como respuesta
  el letrero del importador («Glosa importada desde recepción. Pendiente de
  análisis…»). En la #11 había 1 glosa contestada por la IA y 41 con el
  letrero; en la #12, 153 con el letrero.
- **La IA se quedaba a medias sin que nadie lo supiera.** El lote corre
  dentro del motor; el autodespliegue (3 a 17 reinicios al día) no lo veía y
  reiniciaba en pleno lote; nada lo retomaba. Por eso todas las importaciones
  desde el 09-09 seguían en «procesando…».
- **El índice de soportes se reconstruía dentro del único proceso del
  motor**: con el índice frío (casi todo el día laboral) la primera glosa
  congelaba el motor minutos (426.405 archivos en la red).
- **El Excel radicable mandaba el letrero a la entidad como respuesta**, con
  la decisión «NO ACEPTA».
- **La hora salía 5 horas corrida.**

**Lo que quedó:**

- Página honesta: «IA: X con respuesta de Y · Z sin respuesta (N esperan
  soportes o al gestor)», hora de Colombia, insignias «IA trabajando…», «✗ la
  IA se detuvo», «✗ sin glosas: revise el archivo».
- Botón **«🤖 Retomar la IA»**: relanza en segundo plano las que siguen con el
  letrero (avisa que gasta créditos y cuánto tarda). No toca las cerradas, las
  que esperan soportes ni las que ya trabaja otro lote.
- El autodespliegue espera mientras haya un lote de recepción corriendo
  (`/sistema/ocupacion`), hasta el tope de 3 horas que ya tenía para los
  «Analizar».
- El índice de soportes frío se reconstruye en un hilo aparte; la glosa
  espera y la pantalla dice «Actualizando el índice de soportes…», pero el
  motor sigue atendiendo.
- Ningún radicable (Excel, PDF, .zip, portales) lleva el letrero: esas glosas
  quedan por fuera y la descarga dice cuántas. El .zip ya no repite nombres
  cuando dos entidades tienen la misma sigla. «Refinar» sobre el letrero
  pide primero «Analizar».
- El correo de los gestores arma su Excel en un hilo aparte.
- Detalles que encontraron las revisiones en contra y quedaron arreglados:
  un Excel sin glosas queda en «✗ sin glosas: revise el archivo» (antes,
  LISTO para siempre); las glosas borradas (papelera) se cuentan aparte para
  que las cuentas cuadren; dos importaciones con las mismas glosas no lanzan
  dos lotes; «Refinar» sobre el letrero pide primero «Analizar» (antes pegaba
  la respuesta al final del letrero); «Radicar en portales» no ofrece una
  glosa con el letrero; la auditoría del «Exportar Excel» anota lo que de
  verdad va en el archivo.
- La etiqueta «Revise» de la pantalla del resultado no se leía (contraste
  3,71; mínimo 4,5): el ámbar pasó a #8A6200, el mismo tono, más oscuro.

#### PENDIENTE

Preguntas para Yesid (mientras tanto se aplica lo que dice cada una):

- ¿La IA se retoma sola al arrancar el motor, o solo con el botón? Mientras
  tanto, solo con el botón (retomar sola gasta créditos sin que nadie lo
  pida).
- ¿Sirve el tope de 3 horas del autodespliegue para los lotes de recepción?
- `autodeploy_motor_local.cmd YA` (camino de rutina, G-09) y
  `ACTUALIZAR_PAGINA.cmd` cortan el lote sin avisar en pantalla. ¿Se avisa en
  la consola? No se tocó ningún `.cmd`.
- ¿El botón relanza también las que esperan soportes y ya los tienen? Hoy, una
  por una con «Re-analizar con IA».
- Si la entidad exige el lote completo en el radicable, ¿qué lleva el renglón
  de una glosa sin contestar? Mientras tanto, por fuera, con el aviso.
- El «Formato DGH» sigue llevando el letrero en OBSERVACION (regla del 100 %
  de los renglones): ¿qué debe ir ahí?
- Con el índice reconstruyéndose en otro hilo, ¿la glosa espera esa
  reconstrucción o responde sin nombrar los soportes? Quedó como estaba.

Sin confirmar en el PC: que lo que tumbó la página haya sido la descarga y no
otra cosa; se pidió a Yesid la salida de `data\servidor.log`.

#### LO QUE SIGUE

- Después de fusionar y del autodespliegue: abrir la importación #12. Debe
  decir «41 sin respuesta (11 esperan soportes o al gestor)». Probar
  «Retomar la IA» (unas 30 a la IA) y descargar los dos Excel de la #11: el
  Excel-respuesta en segundos y el radicable de COOSALUD en menos de un
  minuto.

#### CHANGELOG

- `app/services/recepcion_excel_response.py`: anotador en sitio
  (`_anotar_en_sitio`), con el de openpyxl como respaldo, uno a la vez;
  recorte de 32.000 caracteres contado como Excel.
- `app/services/excel_radicable.py`: texto y sección del dictamen
  recordados; formato copiado por tipo de celda; el letrero cuenta como «sin
  respuesta» (`sin_dictamen_real`), `RadicableGenerado`,
  `SinRespuestasParaRadicar`, `NombresDelZip`.
- `app/services/lotes_recepcion.py` (nuevo): lotes en curso, historial en
  una consulta, `retomar_ia()`.
- `app/services/auto_responder_service.py`, `app/api/routers/glosas.py`,
  `app/api/routers/sistema.py`, `app/services/email_service.py`.
- `app/services/soportes_autodiscovery_service.py`
  (`indice_caliente_sin_congelar`), `app/api/routers/analizar.py`.
- `app/services/detector_requiere_soportes.py`, `app/services/dictamen_pdf.py`,
  `app/services/radicacion_eps.py`.
- `static/importar-recepcion.html`, `static/index.html`, `static/sinac-ds.css`
  (`--sds-revisar`).
- Pruebas nuevas: `test_el_excel_respuesta_no_tumba_el_motor.py`,
  `test_el_radicable_grande_cabe_en_el_tunel.py`,
  `test_recepcion_la_pagina_dice_la_verdad.py`,
  `test_recepcion_la_pagina_no_promete_lo_que_no_hace.py`,
  `test_el_letrero_no_se_radica.py`, `test_el_indice_frio_no_congela_el_motor.py`.
