### Paquete del 02-12: «Marcar respondida», la repetición, F5 y F4, en un solo PR (02-12)

**02-12-2026.** Yesid: «sigue con todo lo pendiente no pares nome hagas mil PR por cada
cosa ojala empaqueta todo en uno sale y listo» (PU-33). Todo lo pendiente del día va en
un solo PR en borrador, la rama `opencode/paquete-del-02-12`, con una sola batería sobre
el paquete entero. Ya no se espera la confirmación del despliegue entre un frente y otro.

**1. «Marcar factura como RESPONDIDA» lee los escritos de los conceptos.** El detalle
está en su nota, `bitacora/2026-12-02_1410_marcar-respondida-lee-los-conceptos.md`. Ya no
va en un PR aparte: va en este paquete.

**2. La repetición de las glosas grabadas ya no cuenta los avisos de la pantalla.** En la
corrida del PC (`REPETIR_GLOSAS_GRABADAS.cmd --ultimas 10`) salieron 7 glosas «cambiaron»,
y ningún escrito había cambiado.
- **La causa:** el grabador guarda el resultado en un hilo aparte, y justo después la
  página le agrega sus avisos de pantalla («no se leyeron los folios de los soportes»,
  «El mapa de folios lo armó Groq»…). Unas veces el grabador alcanzaba a guardar esos
  avisos y otras no, y la repetición contaba la diferencia como un cambio.
- **El arreglo:** el grabador guarda una copia del resultado tomada antes de los avisos.
  La repetición, además, no cuenta los seis avisos de la pantalla: así las grabaciones
  viejas tampoco dan un «cambió» falso.

**3. F5 · los límites por función.** La tabla `app/data/limites_por_funcion.json` dice qué
hace el motor solo, qué hace solo cuando una persona lo pide y qué no hace nunca:
- **se hace sola:** adjuntar (leer los soportes del servidor) y dictar (el escrito del
  lote de la recepción y del pre-análisis de las 6 a. m.);
- **pregunta antes:** responder, enviar y radicar;
- **nunca:** cambiar por su cuenta el código de un escrito guardado.

La tabla dice lo que el motor hace hoy, y no se cambió ninguna regla. Si «dictar» pasa a
«pregunta antes» o a «nunca», el lote y el pre-análisis no escriben nada y dicen por qué.
Si la tabla no se puede leer, tampoco actúan, porque un límite que no se sabe no se da por
permitido. La prueba falla si el código consulta una acción que la tabla no tiene, o si
arranca con el motor una tarea automática que la tabla no nombra. Guía:
`docs/LIMITES_POR_FUNCION.md`.

**4. F4 · las causas que más plata cuestan.** Es el programa de solo lectura
`tools/causa_raiz_glosas.py` (`tools\CAUSA_RAIZ_GLOSAS.cmd`). Saca, mes a mes, las tres
causas con más plata objetada, el área que debe corregirlas y una fila «Las demás», para
que cada mes sume su total. Guía: `docs/CAUSA_RAIZ_GLOSAS.md`.
- **La plata se reparte por los ítems.** El CSV congelado de la línea base mostró que el
  95 % de la plata ($18.753.933.660 de $19.681.236.106) está en glosas sin código propio:
  la causa vive en sus ítems. Allí mismo, 6.565 glosas tienen ítems que suman su valor, 0
  tienen ítems que no suman y 1.035 no tienen ítems. Sin repartir, el informe diría «SIN
  CODIGO» de primero todos los meses.
- **Contra la línea base:** usa su rango y cuenta solo lo que estaba cargado a la hora del
  corte (02-12, 8:21 a. m.). Lo que entró después, como las glosas de FAMISANAR de hoy, no
  estaba en la foto. Si el total no da 7.600 glosas y $19.681.236.105,59, lo dice y no
  guarda nada.
- **Las devoluciones,** como pide el plan: la plata de la causal DE (repartida por los
  ítems) frente a la de la hoja DEVOLUCIONES. En la línea base, ninguna glosa trae DE como
  código propio ni viene de esa hoja; lo que digan los ítems se verá en el PC.
- **El área de cada familia de causa** la propuso Claude (P-294), y Yesid la confirmó:
  «sí a las áreas, sigue con F6» (PU-34). La tabla quedó «confirmada».
- Un código escrito con espacio («TA08 01») salía «SIN CODIGO». La prueba lo atrapó antes
  de entregar, y ya se lee igual que en los bots de OBJECIONES.

**Probado:**
- Pruebas nuevas: 9 de la repetición, 14 de F5 y 19 de F4. Una de F4 lee el CSV congelado
  de verdad: sus 7.600 glosas, su total, su rango y la hora del corte.
- Se dañó F4 a propósito de 11 maneras (sin reparto, sin corte, el corte en la hora que
  no es, contando ocultas, sin «Las demás», sin el hallazgo de DE…), y cada daño hizo
  fallar alguna prueba.
- La batería completa (`scripts/verificar.sh`), VERDE dos veces:
  - sobre `aa25ce041`, antes de la confirmación de las áreas: 36.240 pruebas pasan, 59
    se saltan, el juego dorado da 347 de 347, en 16 minutos;
  - sobre el paquete final, con PU-34: se anota en el PR.

#### PENDIENTE
- **Yesid:** fusionar y desplegar el paquete
  (`C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA`, sesión normal).
- **Yesid:** correr F4 en el PC con la línea base y pegar la salida (PowerShell normal,
  sin administrador):
  `cd C:\motor-glosas\repo` y
  `.\tools\CAUSA_RAIZ_GLOSAS.cmd --linea-base data\linea_base\linea_base_glosas_2026-01-01_a_2026-12-02.csv`.
  Tiene que decir «Cuadra con la línea base congelada: 7600 glosas, $19.681.236.106».
  Si no cuadra, el programa dice cuánto falta y por qué puede ser. F4 no se marca en
  `PROYECTO.md` hasta verlo cuadrar.
- **Después del despliegue:**
  - «Marcar factura como RESPONDIDA» de la HUS0000577354 tiene que abrirse sin el
    candado;
  - el lote de la próxima recepción tiene que escribir como siempre (F5);
  - al repetir las 10 últimas grabadas, «cambiaron» tiene que bajar a lo que de verdad
    cambió.
- **De antes, sin cambio:**
  - el pantallazo de la tarjeta de F3 con una glosa real, y la chapa de F2 en una glosa
    analizada;
  - los dos límites de P-292;
  - qué se hace con la #12030 (N/A, sin radicar);
  - revisar el TA0801 de $100 de la HUS0000576726;
  - radicar las dos glosas de FAMISANAR;
  - el contrato del Dispensario en la malla.

#### LO QUE SIGUE
- **F6 · quality gate encendido, con red.** Va una semana solo en el PC con la bandera,
  midiendo el costo (PU-10). Primero se prepara el encendido y la medición.
  - Lo primero que hay que arreglar (lo vio Claude el 02-12, leyendo el código): el plan
    pide que, «si el refinamiento falla, sale NO LISTO con el motivo». Hoy, cuando el
    quality gate agota sus tres intentos (ESCALAR_HUMANO), el «mejor intento» sale como
    un escrito normal. El estado queda en `_qg_estado_actual`
    (`app/services/glosa_service.py`), pero nadie lo lee. En varios códigos solo sale
    una nota de revisión (`multi_codigo.py`). Va como dato en los bloqueos del veredicto,
    no como una red más.
  - La bandera se enciende como la de F1: una línea al final del `.env`, sin leer el
    resto. Antes de dar la reversa hay que comprobar cómo lee el motor un renglón
    repetido.
- **F7 · datos cifrados.** Se prepara y se documenta, sin ejecutar, hasta que acompañe
  Sistemas (PU-09).
- Después siguen F8 (el mapa de uso de las rutas), F9 (el gate rápido) y F10 (el aging
  por pagador).

#### CHANGELOG
- **La repetición:**
  - `app/services/grabadora_glosas.py`: `foto_del_resultado()`, la copia que se graba;
  - `app/services/repeticion_glosas.py`: `AVISOS_DE_LA_PANTALLA` y `es_de_la_pantalla()`;
    `comparar()` no los cuenta;
  - prueba: `tests/test_services/test_la_repeticion_no_cuenta_los_avisos_de_la_pantalla.py`
    (9).
- **PU-33** en `docs/DECISIONES_DEL_AUDITOR.md` y la nota en
  `docs/PLAN_UNICO_MOTOR_DE_GLOSAS.md` §2.
- **F5:**
  - `app/data/limites_por_funcion.json`: la tabla;
  - `app/services/limites_por_funcion.py`: `tabla()`, `limite_de()`,
    `puede_hacerse_sola()` (si no sabe, no), `por_que_no()` y
    `tareas_que_no_son_acciones()`;
  - lo consultan `auto_responder_service.procesar_lote()` y
    `ia_auditora_proactiva.ejecutar_pre_analisis_background()`;
  - guía: `docs/LIMITES_POR_FUNCION.md`;
  - prueba: `tests/test_services/test_limites_por_funcion.py` (14).
- **F4:**
  - `tools/causa_raiz_glosas.py` y `tools/CAUSA_RAIZ_GLOSAS.cmd` (CRLF);
  - `app/data/area_por_causal.json`: el área de cada familia, «confirmada» (PU-34);
  - guía: `docs/CAUSA_RAIZ_GLOSAS.md`;
  - P-294 (sección 7, resuelta) y PU-34 en `docs/DECISIONES_DEL_AUDITOR.md`;
  - prueba: `tests/test_tools/test_causa_raiz_glosas.py` (19).
- `PROYECTO.md`: F5 y F4 con lo que falta para marcarlos.
