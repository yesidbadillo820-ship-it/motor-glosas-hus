### FOMAG HUS0000580849: el piloto quedó dudosa, y el código propio del HUS ya no se llama CUPS (27-11) (Claude Code)

**El piloto (trabajo #50 del PC, de 14:08 a 14:10).** Después del ensayo bueno de las 14:00,
Yesid oprimió «🤖 Radicar en Horus» con el GI-33-5766-2026.
- El robot entró a Horus, encontró el renglón TA0201 y lo llenó: RE9901, $ 0 aceptado,
  $ 117.300 no aceptado y el escrito.
- Puso el PDF en «Archivo», pero Horus no mostró «Adjunto cargado».
- Oprimió el ✓ y en 15 segundos no vio «Respuesta guardada con éxito». Ahí paró, sin oprimir
  GUARDAR RESPUESTA, y cerró la ventana.
- El motor la dejó **dudosa**: nadie la vuelve a mandar hasta que una persona mire Horus y diga
  «Sí quedó» o «No quedó» en «Radicar respuestas».
- No quedó pantallazo de ese momento (la consola decía «el pantallazo lo muestra», y no había),
  ni lo que decía Horus. Por eso no se sabe por qué no confirmó.

**Lo que se vio después en Horus.** Yesid abrió la factura a las 2:29 p. m.: el renglón está
**vacío**. «Cod. rta1» en blanco, sin valores, y el ✓ y «Archivo» activos. Horus no guardó nada, y
la respuesta no le llegó a FOMAG.
- En el pantallazo del ensayo de las 14:03, el código, la plata y el escrito sí quedaban en el
  renglón. Lo nuevo del piloto, y lo que falló, es subir el PDF o el ✓.
- En Horus el ✓ solo guarda el renglón: la respuesta la envía GUARDAR RESPUESTA
  (`docs/HANDOFF_MODULO_FOMAG_RATIFICADAS.md`).
- **Una pista, sin comprobar.** Los dos avisos que espera el robot («Adjunto cargado con exito» y
  «Respuesta guardada con exito!») salen del robot de RATIFICADAS, que se hizo cuando Horus era
  Angular. El botón de la consola del 27-11 es de Vuetify (`v-btn`): Horus cambió, y esos avisos
  pueden decir otra cosa, o puede salir un cuadro que pida confirmar. No se cambió lo que espera el
  robot, porque no hay con qué saberlo. Lo dirá la próxima corrida.

**Lo que se arregló en el robot.** Hace los mismos clics, en el mismo orden. Lo que cambia es lo
que deja escrito cuando algo no sale:
- mientras espera un aviso, anota los que Horus sí muestra. Los que ya estaban antes del clic no
  cuentan;
- si falla, el motivo dice lo que decía Horus y trae la ruta del pantallazo
  `FOMAG_<factura>_fallo_….png`, en un solo renglón. La consola dice cómo quedó el renglón: el
  código, y si el ✓ y «Archivo» se apagaron (en RATIFICADAS, un renglón guardado queda bloqueado);
- sin «Adjunto cargado», deja el pantallazo `…_sin_adjunto_…` y lo que muestra la casilla
  «Archivo», y sigue como antes;
- la ventana de «Marcar radicada» dice «Lo que vio el robot: …» cuando queda dudosa.

**El renglón «Servicio objetado» (G-62).** El ensayo mostró «CONSULTA DE PRIMERA VEZ POR
ESPECIALISTA EN OTORRINOLARINGOLOGIA (CUPS 890282H)». 890282H es el código propio del HUS, y el
CUPS es 890282. Ese renglón lo arma el motor, y «✍ Corregir a mano» no lo alcanza. Ahora sale
«(CUPS 890282; CÓDIGO PROPIO DEL HUS 890282H)», como el escrito fijo de FOMAG. Lo decide la tabla
de CUPS: el código se parte solo si, sin la letra, está en ella. Vale para todas las entidades;
el 129A02H de la estancia sale «(CUPS 129A02; CÓDIGO PROPIO DEL HUS 129A02H)».

**Cómo se probó:**
- en el Horus de mentira: un Horus que dice por qué no guarda, uno que no dice nada y un PDF sin
  aviso. Son 56 pruebas del robot;
- el papel de la HUS0000580849 con el motor completo (la IA reemplazada) sale con el renglón
  nuevo y sigue listo para radicar: el freno del código sin fuente no toma el 890282 por
  inventado;
- la batería completa (`scripts/verificar.sh`), **VERDE** sobre `2496dea9`: pasan 33.667
  pruebas, 59 se saltan y ninguna falla, en 19 minutos y 29 segundos.

#### PENDIENTE
- **La HUS0000580849 sigue sin respuesta en Horus, y vence hoy.** Yesid la devuelve a la cola con
  «No quedó» en «Radicar respuestas». Después de fusionar este PR y poner el PC al día, la radica
  otra vez el robot desde la ventana de «Marcar radicada». Si vuelve a fallar, queda escrito qué
  dijo Horus después del ✓, con el pantallazo, y con eso se arregla la causa.
- Que Yesid confirme el renglón del código propio (G-62).

#### LO QUE SIGUE
- Fusionar el PR y poner el PC al día. En sesión normal, sin administrador y sin bots corriendo:
  `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA`.
- «🤖 Radicar en Horus» de la HUS0000580849, mirando la ventana de Horus del robot, y revisar la
  consola del agente y el pantallazo.

#### CHANGELOG
- `tools/radicar_glosas_fomag.py`: `lo_que_dice_horus`, `_esperar_aviso`, `lo_que_dijo`,
  `como_quedo_el_renglon` y `en_una_linea`. `_subir_el_pdf` devuelve si Horus confirmó la carga,
  y `radicar` deja el pantallazo y su ruta en el motivo cuando falla.
- `static/v2/v2-bandeja.js`: «Lo que vio el robot» en la dudosa.
- `app/services/cups_soat_service.py`: `cups_del_codigo_propio`, que usa
  `glosa_service._linea_servicio_determinista`.
- Pruebas: `tests/test_tools/test_radicar_glosas_fomag.py` (5 nuevas),
  `tests/test_services/test_el_codigo_propio_del_hus_no_es_un_cups.py` (nueva),
  `test_el_servicio_sale_del_renglon_del_concepto.py` (el 129A02H) y
  `tests/test_frontend/test_marcar_radicada_por_su_canal.py`.
- Registro: G-62 (el renglón) y G-63 (el piloto). `tools/README_radicar_glosas_fomag.md`: dos
  renglones en «Si algo sale mal».
