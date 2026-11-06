### Cierre operativo del 06-11: el estado del día (MUTUAL, FAMISANAR, GI y el informe de noviembre)

Yesid pidió el 06-11-2026, en el encargo «Cierre operativo, MUTUAL, FAMISANAR y
consolidación de noviembre»: «Mantén una bitácora centralizada. No quiero
cuatro informes distintos que repitan lo mismo. Quiero un estado consolidado
del día». **Esta nota es ese estado.**
- El detalle de cada corrida del robot está en
  `bitacora/2026-11-06_1030_mutual-ser-…`, y el de FAMISANAR en
  `bitacora/2026-11-06_0927_famisanar-…`. Aquí no se repite.
- Lo pendiente de los dos frentes quedó solo aquí.

Del mismo encargo se cumplieron estas reglas:
- «No declares exitoso un envío sin evidencia del portal»;
- «No fusiones cambios antes de tener la batería VERDE»;
- «No tomes la decisión de defenderla o aceptarla por tu cuenta»;
- «No inventes nombres, cargos ni firmas».

**1. MUTUAL SER, factura por factura (06-11, noche).** Una factura solo cuenta
como enviada si hay foto del aviso verde del portal (G-30). Los valores de DGH
salen del MASIVO o del export de SEGUIMIENTO. Los del portal salen de las
copias de página que guardó el robot (el volcado de Yesid).

| Factura | En DGH | En el portal | Envío |
|---|---|---|---|
| HUS0000554729 (196361) | 67 conceptos, $7.883.928 | 49 glosas llenadas, glosado $7.883.928 | **Enviada** el 06-11 a las 11:11. Foto del aviso |
| HUS0000555612 (196362) | 35 conceptos, $3.691.302 | — | **Enviada** el 05-11. Foto del aviso |
| HUS0000569939 (196384) | 2 conceptos, $132.149 | glosado $132.149 | **Sin evidencia.** Vencía el 06-11 |
| HUS0000572027 (196125) | 32 conceptos AU, $3.986.934 | 58 glosas: 27 TA llenadas con su PDF y 31 AU apagadas. Glosa actual $7.455.142 | **No enviada.** Quedó en la ventana de la nota de ajuste |
| HUS0000572544 (196127) | 10 conceptos (9 AU y 1 TA2901), $2.461.814 | 20 glosas: 10 AU por $3.367.900 y 10 TA por $2.288.392. Glosa actual $5.656.292 | **No enviada** |
| HUS0000572525 (196252) | 37 conceptos AU, $2.617.850 | Glosado $2.617.850, con AU y TA. Glosa actual $4.963.947 | **No enviada** |
| HUS0000562049 (196552) | 31 conceptos, $9.648.404 | Sin abrir | **No enviada, a propósito.** Vence el 11-11 |
| HUS0000513550 (196383) | 49 FA1305, $6.745.100 | Sin abrir | **No enviada, a propósito.** Vencía el 06-11 |

- **El PDF de cada cierre.** El robot lo deja solo cuando ve el aviso verde, en
  `D:\USUARIO CARTERA\Documents\MUTUAL SER 06-11-2026\EVIDENCIA\<factura>_cierre.pdf`.
  - La 554729 la cerró Yesid a mano: su evidencia es la foto, no ese PDF.
  - Las otras se cierran con el robot del #1095, y el PDF saldrá ahí.
- **La 569939:** no llegó el registro de su corrida ni la foto del aviso, así que
  no se da por enviada. Hay una pista, y nada más que eso: la copia de página que
  guardó el robot en una corrida anterior a las 14:04 (`HUS0000569939_error.png`
  del volcado).
  - Ahí tiene apagados RESPONDER GLOSA, ENVIAR y ACEPTAR GLOSA TOTAL, el código ya
    está en RE9901 y no queda ninguna casilla para llenar.
  - Así quedó la 554729 después de enviarse.
  - Para saberlo hay que abrirla en Zona Ser y tomar la foto.

**2. Lo que el robot no decide (1.2 del encargo).**
- **Las AU «Glosa por subsanar por nota de ajuste»** vienen con la casilla del
  valor apagada. El robot las salta y deja anotado el aviso del portal (#1093).
- **La ventana «Recuerde cargar la nota de ajuste…».** El robot escoge «Enviar sin
  Nota de Ajuste» solo si se marca la casilla «Si el portal pide la nota de ajuste:
  enviar sin ella» (`--sin-nota-de-ajuste`, #1095). Si no se marca, cancela la
  ventana, toma la foto y deja la factura sin enviar.
- **Yesid lo autorizó:** «enviar sin nota de ajuste», para la 572027, la 572525 y
  la 572544.
- **La revisión previa (`--revisar`, #1095):**
  - lee cada glosa sin llenar ni enviar nada;
  - de cada una anota la tecnología, el código, el valor, si está apagada y si
    tiene texto;
  - con el MASIVO, compara DGH y el portal por código;
  - deja todo en `revision_mutualser.csv`.
- **Quién autorizó, en el registro:**
  - si el robot se lanza desde la página, el trabajo guarda quién lo pidió y con
    qué casillas (`trabajos_bot.pedido_por` y `parametros`);
  - si se corre desde la consola, esa huella no queda. Por eso los envíos van por
    la página.

**3. HUS0000513550: el análisis y la recomendación (1.3; decide Yesid).**
- **La glosa:** objeción 196383, factura del 14-05-2026. Los 49 renglones van con
  FA1305, por $6.745.100. Es la factura completa.
- **Por servicio** (centro de costo del export):

  | Servicio | Renglones | Valor |
  |---|---|---|
  | Banco de sangre | 7 | $1.980.200 |
  | Gastroenterología (la EGD 441302, entre otros) | 3 | $1.254.400 |
  | Laboratorio (química, inmunología, hematología, uroanálisis) | 17 | $1.225.200 |
  | Urgencias adultos | 19 | $994.400 |
  | Hospitalización, especialidades quirúrgicas | 1 | $853.000 |
  | Hospitalización, medicina interna | 1 | $351.600 |
  | Consulta externa especializada | 1 | $86.300 |

- **Lo que no cuadra:**
  - la observación de MUTUAL dice «El servicio facturado … no se encuentra
    habilitado»;
  - el nombre de la FA1305 es «Servicio o tecnología corresponde a diferente
    cobertura»;
  - la causal y la observación no dicen lo mismo.
- **Lo que haría falta para defenderla:**
  - la consulta del REPS de la sede del HUS, con los servicios habilitados a la
    fecha de la atención: urgencias, internación de adultos, laboratorio clínico,
    transfusión, endoscopia digestiva, consulta externa y servicio farmacéutico;
  - el RIPS de la factura, con el servicio de cada renglón.

  Desde la nube no se puede consultar el REPS.
- **Lo que pasa en cada caso:**
  - si se defiende sin el soporte del REPS, lo más probable es que MUTUAL la
    ratifique;
  - si se acepta, el HUS pierde los $6.745.100.
- **La recomendación (la propuso Claude):** defenderla con RE9901 y aceptado $0,
  adjuntando la consulta del REPS.
  - Los archivos están listos y van marcados BORRADOR: `MASIVO … HUS0000513550 -
    BORRADOR.xlsx` y `TEXTOS ROBOT … - BORRADOR.xlsx`.
  - El texto de la FA1305 también es borrador, y nada se carga sin su decisión.

**4. HUS0000562049, lista sin enviar (1.4).**
- **31 conceptos, $9.648.404:**
  - TA0201: 22, por $3.014.040;
  - TA2901: 8, por $6.517.164;
  - FA1305: 1, por $117.200. Este renglón espera la misma decisión de la 513550.
- Los textos de tarifa son los del 05-11 (MG-06), los que ya se enviaron en la
  554729 y la 555612. La comprobación del MASIVO salió sin quejas.
- **Antes de enviarla, la revisión previa.** Puede traer la doble glosa AU y TA,
  como las tres nuevas.

**5. Por qué DGH y el portal no dan lo mismo (1.5).**
- **En el portal cada servicio trae dos glosas:**
  - la AU, por el valor total del servicio;
  - la TA, por la tarifa.

  Por eso «VALOR GLOSA ACTUAL» queda por encima de lo facturado.
- **En DGH, Cartera registró una sola por servicio:**
  - en la 572027 y la 572525, la AU;
  - en la 572544, la AU en 9 servicios. En el 105M01 (UCI intermedio neonatal)
    registró la TA2901, de $1.161.714, en vez de la AU0101, de $2.067.800.
- **La diferencia de la 572544:** $3.367.900 − $2.461.814 = $906.086, que es
  exactamente $2.067.800 − $1.161.714. No es un error al leer el archivo: esas
  glosas no están registradas en DGH.
- **Cómo se concilia (lo propuso Claude; no se tocó ninguna cifra):**
  1. la revisión previa de las tres, con el MASIVO, deja la comparación por
     código;
  2. Cartera registra en DGH las glosas que faltan (las TA de las tres y la AU0101
     del 105M01), o Yesid decide dejar DGH como está;
  3. el GI usa hoy el valor de DGH. Si DGH cambia, se rehace con el trámite nuevo.

**6. FAMISANAR (2 del encargo).** Lo cerró Yesid a mediodía: «famisanar eso ya
esta okay eso ya dejelo».

| Paso | Estado |
|---|---|
| Elaborada | Sí, el 05-11: 63 conceptos, $3.102.452 |
| Cargada en DGH | Sí: trámites 196238 a 196244, «Confirmado», RE9901, aceptado $0 |
| GI | GI-33-5678-2026, oficio armado sin el nombre de quien firma |
| Enviada | Según Yesid sí. No hay comprobante en el chat |
| Recibida | Sin evidencia |

- No se escribieron textos nuevos.
- **Para cerrarla con evidencia (G-30):**
  - el PDF del correo enviado a `respuestaglosas@famisanar.com.co`;
  - guardarlo en `D:\USUARIO CARTERA\Documents\GI-33-5678-2026\` y subirlo a DGH.
- Claude no envía correos.

**7. El GI-33-5679-2026 de MUTUAL (3 del encargo).** En Word y PDF, con el
membrete de SINAC, en 2 hojas.
- **Lo que lleva:** 6 facturas (554729, 555612, 569939, 572027, 572544 y 572525),
  183 conceptos, $20.773.977, aceptado $0.
- **La 555612 va incluida:** no hay otro GI que la cubra en los registros.
- **El NIT** 806.008.394 sale de la ficha de entidades de Cartera
  (`tools/suite_cartera_hus/config/entidades.json`), sin dígito de verificación
  porque la ficha no lo trae.
- **Lo que falta, entre corchetes:**
  - el correo o la dependencia de destino. La ficha trae
    `soportetramiteglosas@mutualser.com` como contacto de glosas, y no dice si el
    GI va ahí;
  - el nombre y el cargo de quien firma.
- **No se envía todavía.** El oficio dice que las respuestas se registraron en
  Zona Ser, y faltan cuatro con evidencia: 569939, 572027, 572544 y 572525.
- **El valor de la 572544** depende de lo que se decida en el punto 5.

**8. El informe de GI y GR de noviembre (4 del encargo).** En Word y PDF, con el
membrete, en 8 hojas.
- Lleva índice, la clasificación de estados (elaborado, enviado, recibido,
  pendiente, sin evidencia suficiente) y los consecutivos en orden de fecha, con
  los 11 campos de cada uno.
- **Los 7 consecutivos** suman 49 facturas y $128.721.554,98:
  - GR-33-2275 y GR-33-2276;
  - GI-33-5663, 5664 y 5665;
  - GI-33-5678 y 5679.
- Solo están los que pasaron por el motor. Los de otros gestores (GI-19, GI-30…)
  se agregan cuando se lea el listado de la carpeta de noviembre en Z:. El comando
  está en la sección 6 del informe.

**9. El robot: PR #1095.**
- Trae la ventana de la nota de ajuste y la revisión previa.
- **La batería local sobre `32fe7b24` salió VERDE:** 25.265 pruebas pasaron y 55
  se omitieron, en 13 min 38 s.
- Falta que Yesid lo fusione.

**10. Las propuestas de mejora (5 y 8 del encargo).** Las propuso Claude y
esperan la aprobación de Yesid. **No se implementó ninguna.**
- **A. Revisión antes de enviar.** La revisión previa del #1095, más una lista
  de chequeo del Excel de textos antes del robot:
  - el largo, menos de 1.000 caracteres;
  - la frase de cierre MG-07;
  - sin corchetes ni comillas (MG-08);
  - un texto por cada código del portal.

  Solo avisa. Lo único que frena el envío es el largo, que el portal rechaza.
  - **Una factura ya enviada:** si la encuentra toda apagada, como la 569939 en la
    copia de página, el robot lo dice y no la toca. Hoy el robot no tiene cómo
    saber que una factura ya se envió.
- **B. Conciliar DGH y el portal.** Una herramienta que cruza el export de DGH con
  `revision_mutualser.csv`. Usa el motor de cruce de OBJECIONES, y lo dudoso va a
  REVISAR. Entrega lo que falta en DGH y lo que falta en el portal, sin tocar
  valores.
  - **Caso real para probarla:** la 572544 tiene que explicar exactamente los
    $906.086.
- **C. Armar el GI.** Lo arma desde los trámites de DGH y la ficha de la entidad,
  con el número que da Yesid (G-19). Usa la plantilla de oficios de SINAC.
  - Comprueba que la tabla sume lo mismo que los trámites.
  - Quien firma va entre corchetes.
  - **Prueba:** rehacer el GI-33-5678 y el GI-33-5679 y compararlos con los de
    hoy.
- **D. Quién autorizó cada envío.** Para ENVIAR y para «sin nota de ajuste»:
  - la página pide confirmarlo;
  - el reporte del robot anota la autorización, la hora y la ruta del PDF de
    evidencia;
  - nunca guarda claves.
- **E. Que los textos del robot y del MASIVO pasen por los chequeos del motor.**
  Son los que ya existen en `app/services/quality_gate/post_validator.py`: cierre,
  marcadores crudos, valores y contratos no fabricados.
  - Se usan solo los que aplican a textos cortos: el de largo pide mínimo 200
    caracteres y hay que dejarlo afuera.
  - Los textos reales de hoy entran como casos de prueba.
- **Frente 8 (entrada única, buzón, orquestador): diagnóstico y MVP para
  aprobar.**
  - **El buzón es la tabla `sugerencias` que ya existe:** tipo, título,
    descripción, página y estado. Hoy solo la llenan personas.
  - **Lo que se le sumaría:** quién la creó (persona o bot), entidad, factura,
    archivo, bot, evidencia, gravedad, tipo (confirmado, advertencia o sospecha
    de la IA) y una huella para juntar las repetidas con su número de veces.
  - **Lo que se reusaría:** `lotes_importacion`, el catálogo y la cola de los
    bots (`trabajos_bot`) y las salidas del robot.
  - **El MVP:** MUTUAL más el export de DGH.
  - **Los niveles:** el 3 (enviar, aceptar glosas, decisiones de plata) nunca lo
    ejecuta el motor por su cuenta, y siempre queda quién lo autorizó.

#### PENDIENTE

- **Decisiones de Yesid:**
  - la HUS0000513550: defenderla (con la consulta del REPS) o aceptarla;
  - el renglón FA1305 de la 562049 ($117.200), y si la 562049 se envía;
  - DGH contra el portal (punto 5): ¿Cartera registra en DGH las glosas que faltan
    o queda como está?;
  - el GI-33-5679: el correo o la dependencia de destino, y quién firma. También
    confirmar que la 555612 va ahí: se incluyó porque ningún otro GI la cubre;
  - las propuestas A a E y el MVP del frente 8. *(En la noche, Yesid pidió
    construirlo: la primera versión está en `bitacora/2026-11-06_1618_entrada-unica-…`.)*
- **Las AU de las tres nuevas siguen «por subsanar por nota de ajuste»** aunque la
  respuesta se envíe sin la nota. Quedarían subsanadas de dos maneras, y las dos
  son de facturación, fuera del robot:
  - procesar en Zona Ser los números para facturar 863800091728 y 863800091743;
  - corregir el número del RIPS de la 572525.
- **Evidencia que falta:**
  - la 569939: el registro de su corrida o la foto del aviso;
  - la 572027: Yesid le da «Enviar sin Nota de Ajuste» a mano en la ventana que
    quedó abierta y toma la foto del aviso;
  - FAMISANAR: el PDF del correo enviado del GI-33-5678.
- **Fusionar el #1095.** La batería salió VERDE.

#### LO QUE SIGUE

1. Yesid fusiona el #1095 y corre
   `C:\motor-glosas\repo\tools\autodeploy_motor_local.cmd YA` (sesión normal, sin
   bots corriendo).
2. **La 572027:** «Enviar sin Nota de Ajuste» en la ventana abierta y la foto del
   aviso. No se vuelve a correr el robot sobre ella hasta saber si quedó
   enviada.
3. **La 572525 y la 572544, desde la página** (tarjeta del robot de MUTUAL),
   una factura a la vez:
   1. primero «Solo revisar antes», con el MASIVO;
   2. después, con «ENVIAR al terminar» y «Si el portal pide la nota de ajuste:
      enviar sin ella», con el Excel `TEXTOS ROBOT MUTUAL SER 06112026.xlsx`;
   3. verificar que el PDF de cierre quede en la carpeta EVIDENCIA.
4. **Con las cuatro confirmadas:** completar el GI-33-5679 (destino y firma) y
   enviarlo con SOPORTES.zip.

#### CHANGELOG

- Sin cambios de código en esta nota. El código del día está en el #1095 (ver la
  nota de MUTUAL).
- Entregables en el chat, que no van al repositorio:
  - `GI-33-5679-2026.docx/.pdf`;
  - `INFORME_GI_GR_NOVIEMBRE_2026.docx/.pdf`;
  - el MASIVO y los TEXTOS de la HUS0000562049;
  - el MASIVO y los TEXTOS de la HUS0000513550, marcados BORRADOR.
