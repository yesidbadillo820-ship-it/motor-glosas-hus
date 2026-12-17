### SIIFA: cambiar una respuesta ya subida, y ver si la EPS la ratificó o la levantó (17-12)

**Lo que preguntó el auditor.** Primero: «SI YO SUBO UNAS RESPUESTAS PUEDO
MODIFICAR LAS RESPUESTA QUE SUBI?». Después: «necesito cambiar esa respuesta o
en su defecto mirar si las ratificaron o las aceptaron?».

**Lo que se le contestó.**
- **Una respuesta que ya entró a SIIFA no se puede cambiar.** Si se manda otra
  para el mismo seguimiento, SIIFA la rechaza con «ya tiene un registro previo
  de respuesta y no se puede modificar». Pasó el 07-12 con 4 respuestas del
  ISABU.
- Esto es lo que hace SIIFA por donde carga el bot. Si la pantalla del portal
  deja corregir una respuesta enviada, no se ha visto ni está en las guías. Se
  le dio el contacto de la mesa de ayuda de SIIFA, que está en
  `docs/CONTEXTO_SIIFA.md`.
- **Sí se puede ver qué decidió la EPS.** El informe de SIIFA trae la decisión
  en cada glosa: «Glosa totalmente levantada» (GTL002) o «Glosa Reiterada»
  (GRE003). Si no trae nada, la EPS no ha contestado.

**De cuáles respuestas se entendió que habla.** De las 104 glosas de Socorro
($4.830.741) que la clínica ahora acepta y que en SIIFA quedaron como no
aceptadas, con RE9901. Era lo último que se le había nombrado. Él no dijo la
entidad; lo entendió Claude, y se le dijo así.

**Los comandos que se le dieron** (para el PC, sesión normal):
- Con el informe de Socorro del 09-12, que ya debería estar en su carpeta:
  `siifa_estado_tramite.py --ips SOCORRO --informe ...\INFORME_TODO_SOCORRO_09DIC.xlsx
  --salida ...\ESTADO_SOCORRO_09DIC.xlsx`. No baja nada.
- Al día de hoy: `siifa_reporte_seguimientos.py --ips SOCORRO --tipo GLOSA
  --desde 2026-06-01` y después el mismo `siifa_estado_tramite.py`. Va por
  fecha, como decidió el 27-10 (OT-14). Se le avisó que la bajada puede tardar.
- En los dos se quitó `--solo-accion-hus`: con esa opción el informe solo deja
  lo que le toca al hospital, y lo que la EPS levantó no sale.

El Excel que sale trae cinco hojas: RESUMEN, ACCION_HOSPITAL, LEVANTADAS,
EPS_EN_MORA y TODO.

**Cómo se comprobó.** El comando del estado se corrió aquí con el informe real
de Guane del 09-12. Dio lo mismo que la revisión de ese día: 22 glosas
levantadas, 4 reiteradas por subsanar (las de GUAN29664) y 631 esperando a la
EPS. Si el archivo no existe, el bot contesta «no encuentro el archivo» y no
hace nada más. La bajada no se pudo correr aquí: desde la nube no se llega a
SIIFA.

**Se corrigió algo que se le había dicho mal.** En la primera respuesta se le
dijo que en la subsanación «se puede poner otro código, incluso aceptar». Eso
no está comprobado:
- las únicas subsanaciones que se han visto son las 5 de Girón, y repitieron
  RE9602;
- `docs/CONTEXTO_SIIFA.md` (sección 4) dice que, si la glosa queda reiterada y
  el hospital reconoce que la EPS tiene razón, lo que procede es la nota
  crédito, y que no se responde en SIIFA como «aceptada».

Se le dijo así. Qué se hace con esas glosas lo decide el auditor con la
clínica, porque es plata.

**Lo que mostraba SIIFA el 09-12 sobre Socorro.** En la pantalla que mandó ese
día, a Socorro solo le tocaban 211 devoluciones sin responder y 4 devoluciones
reiteradas. No salía ninguna glosa reiterada por subsanar. Falta saber si las
104 están levantadas o si la EPS no ha contestado: eso es lo que sale con el
comando.

**No eran las de Socorro: es el ISABU (17-12).** El auditor aclaró: «solo lo
vamos hacer con las del isabu». Lo de las 104 de Socorro queda como estaba,
esperando su decisión.

**Lo que ya se sabía del ISABU, con los informes del 24-11.** Antes de que se
cargara nada, SANITAS ya había decidido algunos registros:

| | Levantadas | Ratificadas |
|---|---|---|
| Glosas | 40, por $8.140.477 | 37, por $1.688.814 |
| Devoluciones | 163, por $14.577.881 | 46 (44 facturas), por $15.169.151 |

Además dio una devolución por aceptada, por respuesta fuera de término
(RE2201, $2.633.062). Todo lo demás no tenía decisión, y se respondió el
07-12. Lo que la EPS haya decidido después no se ve desde el chat.

**Los comandos del ISABU que se le dieron** (sesión normal), sin fechas y de a
100, que es como SIIFA le contesta mejor al ISABU (nota del 24-11):
- Glosas: `siifa_reporte_seguimientos.py --ips ISABU --tipo GLOSA` y después
  `siifa_estado_tramite.py`. Son unas 2.600: de 10 a 30 minutos.
- Devoluciones: lo mismo con `--tipo DEVOLUCION`. Son unos 52.000 registros:
  unas 2 horas y media, y el 24-11 tardó más. Se le dijo que es mejor de
  noche.
- Se le recomendó empezar por las glosas: son las únicas con segundo turno
  en SIIFA. Una devolución ratificada no se puede volver a responder ahí.

**Lo que quiere cambiar son las devoluciones del ISABU (17-12).** Se le
preguntó si eran las glosas o las devoluciones, y contestó: «Las
devoluciones». Se le dijo:
- **Las devoluciones ya subidas no se pueden cambiar en SIIFA y no tienen
  segundo turno.** El manual oficial del Módulo 3 termina el trámite en la
  decisión de la EPS (`docs/CONTEXTO_SIIFA.md`).
- **Las que no se han subido sí pueden ir con otra respuesta.** El 09-12 eran
  384, de 187 facturas, por $122.012.823: 377 de MUTUAL SER, 4 de SANITAS y 3
  de EPS SURA. Son las 379 del archivo de NUEVAS que no entraron y 5 que
  llegaron después. Se le dio el comando para ver cuáles siguen sin responder
  (`--ips ISABU --tipo DEVOLUCION --sin-respuesta`), y se le dijo que no
  cargue el archivo de NUEVAS si las quiere con otro texto.
- **Las que la EPS ratifique se arreglan por fuera de SIIFA:** la respuesta
  nueva va directo a la EPS. Ya hay 46 ratificadas por SANITAS, de 44
  facturas, por $15.169.151 (41 por red, 4 por afiliación y 1 por radicación).
  Están en la hoja RATIFICADAS del Excel del ISABU del 09-12.
- No se sabe si la mesa de ayuda de SIIFA puede anular una respuesta. Se le
  dio el contacto para que lo pregunte.

**El auditor se molestó, con razón (17-12).** Se le hicieron tres preguntas
seguidas y se le propusieron cosas que no había pedido. Su frase: «lo que
quiero es saber de las que subimos en que estado estan y si se puede
modificar la respues solo esa mierda y mas nada no me ponga mil preguntas
hacer otras cosas porque fui muy claro con lo que pedi al principio».
- Se le contestó solo eso: no se puede modificar, y el estado de lo subido
  del ISABU sale con un solo bloque de comandos (glosas y devoluciones, unas
  3 horas).
- **Para la próxima:** cuando pregunte por el estado de lo que se subió, va la
  respuesta y un solo comando. Sin preguntas de vuelta y sin tareas de más.

**El informe del estado de las devoluciones del ISABU (17-12).** El auditor
corrió el comando y subió `ESTADO_DEV_ISABU_17DIC.xlsx` y su
`CARGAR_ISABU_DEVOLUCIONES_07DIC.xlsx`. Pidió: «hacer el informe de el estado
en que estan en siffa cuales fueron ratificadas y cuales levantadas que sea un
informe corto pero detallado y entendible».

Lo que se subió el 07-12 son 51.984 registros de 561 facturas, por
$115.272.441: los 51.983 del archivo del 24-11 y el piloto de las nuevas.
Todos tienen RE9601 con fecha 07-12-2026. Al 17-12 están así, contando cada
factura una vez:

| Estado | Facturas | Valor |
|---|---|---|
| Levantada | 163 | $14.577.881 |
| Ratificada | 44 | $15.169.151 |
| Aceptación tácita (RE2201) | 1 | $2.633.062 |
| Sin decisión de la EPS | 353 | $82.892.347 |
| **Total** | **561** | **$115.272.441** |

- **La EPS no ha decidido nada desde el 07-12.** Las 208 facturas con
  decisión son de SANITAS, y esas decisiones ya estaban en el informe del
  24-11, registro por registro y con el mismo texto. Son las 210 de la hoja
  YA_DECIDIDAS_POR_LA_EPS.
- En cada factura decidida, SANITAS decidió una sola copia, o dos cuando la
  factura tiene dos devoluciones. Las demás copias siguen sin decisión. Por
  eso el informe cuenta por factura.
- Por EPS: SANITAS tiene 519 facturas (311 sin decisión), EPS SURA 41 y
  MUTUAL SER 1, estas dos sin decisión.
- El bot del estado marca las 51.774 que esperan como «Respuesta del hospital
  registrada fuera de los 5 días del art. 6.2 … no se alega el 6.3». Se
  formularon entre el 13-01 y el 13-11-2026. El informe lo explica en palabras
  llanas.
- El bot del estado pone la factura de aceptación tácita (ISFE7137699) junto
  con las ratificadas: allá salen 47 registros de 45 facturas, por
  $17.802.213. El informe la pone aparte.
- **Las 379 nuevas del 07-12 siguen sin respuesta en SIIFA.** Además
  llegaron 12 devoluciones nuevas, y hay 1 que alguien respondió el
  10-07-2026, por fuera de estos cargues. Con eso, los 52.376 del informe
  cuadran. Se le recordó que la cuenta de cobro cuenta las 379 como subidas.
- Las 3 devoluciones de «registro previo» (16093708, 17769641 y 14028195)
  tienen RE9601 y fecha 07-12, lo mismo que se mandó. El informe de estado no
  trae el texto.

**Lo que se entregó:** `ESTADO_SIIFA_DEVOLUCIONES_ISABU_17DIC.docx`, de 4
hojas, sin membrete y en Bookman Old Style, como el informe del ISABU del
07-12 (G-36). No va al repositorio; queda en la carpeta de trabajo del chat.
- La hoja 1 es el resumen: el cuadro por estado, el cuadro por EPS y lo que
  hay que tener en cuenta.
- El anexo 1 trae las 44 ratificadas y la de aceptación tácita.
- El anexo 2 trae las 163 levantadas, y al final dice de dónde salen las
  cifras.
- El motivo de cada factura va en palabras cortas. Los textos de la EPS traen
  la cédula del paciente, y no se copiaron.

**El mismo informe en Excel (17-12).** El auditor: «saqueme el informe en
excel». Se entregó `ESTADO_SIIFA_DEVOLUCIONES_ISABU_17DIC.xlsx`, con tres
hojas:
- RESUMEN: los dos cuadros del Word y sus notas, con los totales en fórmula;
- RATIFICADAS: las 44, y aparte la de aceptación tácita;
- LEVANTADAS: las 163.

Al recalcularlo no dio ningún error en sus 15 fórmulas. Otro script comprobó
que da las mismas cifras y las mismas facturas que el Word.

**La respuesta que se subió, en una columna (17-12).** El auditor: «coloca en
una columna la respuesta que se le dio a cada factura y que fue lo que se
subio». Se le agregó al Excel la columna «Respuesta que se subió a SIIFA el
07-12-2026», en RATIFICADAS (con la tácita) y en LEVANTADAS. El Word quedó
igual.
- El texto sale del archivo de cargue. SIIFA confirma el código (RE9601) y la
  fecha (07-12), pero el informe de estado no trae el texto guardado. La hoja
  lo dice.
- Todas llevan RE9601. Las 163 levantadas llevan el texto del contrato
  IBUGCU-1713. De las 44 ratificadas, 37 llevan ese mismo texto y 3 el del
  paciente activo en ADRES. Las otras 4 tienen varias devoluciones con
  respuestas distintas, y van todas, cada una con su causal.
- Un script aparte comprobó las 208 facturas contra el archivo de cargue:
  cada celda trae exactamente lo que se subió a esa factura, ni más ni menos.
- Quedó listo para imprimir: horizontal y ajustado al ancho de la hoja.

**Las que esperan a la EPS, con su respuesta (17-12).** El auditor: «necesito
saber tambien saber que respuesta tienen esas 354 que faltan porque la eps
responda». Son 353; la que completa 354 es la de aceptación tácita, que ya
estaba en RATIFICADAS. Se le dijo en una línea.
- Se agregó al Excel la hoja SIN_DECISION: las 353 facturas, de mayor a
  menor valor, por $82.892.347, con su motivo y la respuesta que se subió.
  Son 311 de SANITAS, 41 de EPS SURA y 1 de MUTUAL SER, el piloto de las
  nuevas.
- Todas llevan RE9601. 332 facturas llevan una sola respuesta y 21 llevan
  varias, una por devolución.
- La hoja RESUMEN dice ahora en qué hoja está el detalle de cada estado.
- Al motivo corto se le agregaron los que solo salen en estas: usuario
  fallecido, otro responsable de pago, autorización ya pagada o en auditoría,
  RIPS en formato TXT, convenio no habilitado y quien ordenó no es de la red.
  Un script revisó todos los textos de los dos archivos de cargue, y ninguno
  quedó sin motivo. Las listas que ya se habían entregado no cambiaron.
- **Cómo se comprobó.** Un script aparte sacó del estado de SIIFA las
  facturas subidas en las que la EPS no decidió ninguna copia. Dio las mismas
  353, con los mismos valores. Otro script revisó las 561 facturas del Excel
  contra los dos archivos de cargue, y ninguna difiere en la respuesta. El
  recálculo no dio errores en sus 17 fórmulas.

**Las glosas, con su respuesta y su estado (17-12).** El auditor subió
`ESTADO_GLOSAS_ISABU_17DIC.xlsx`, otra vez `ESTADO_DEV_ISABU_17DIC.xlsx` y
`INFORME_DEV_ISABU_17DIC.xlsx`. Pidió: «necesito que tambien me adjuntes lo
que respondimos de las glosas y el estado de las mismas».
- El estado de devoluciones es el mismo de la mañana: ningún registro cambió.
- **Las 2.603 glosas que se subieron el 07-12 están en SIIFA**, con el mismo
  código y la misma fecha que se mandaron. Son de 675 facturas, por
  $464.549.784 glosados: 2.547 con RE9901, 40 con RE9801 y 16 con RE9702.

| Estado | Glosas | Valor glosado |
|---|---|---|
| Levantada | 40 | $8.140.477 |
| Ratificada (falta subsanar) | 37 | $1.688.814 |
| Aceptada por el ISABU (RE9702) | 15 | $91.040.860 |
| Sin decisión de la EPS | 2.511 | $363.679.633 |
| **Total** | **2.603** | **$464.549.784** |

- **La EPS tampoco ha decidido ninguna glosa desde el 07-12.** Las 77 con
  decisión son de SANITAS y ya estaban así el 24-11, con el mismo texto.
- De las 2.511 sin decisión, en 40 el ISABU aceptó una parte (RE9801).
- La glosa de ISFE7122297 (CL0801, $60.100) ya estaba levantada por SANITAS,
  y se subió la aceptación del ISABU (RE9702). En SIIFA sigue como levantada.
  Se le dijo en el informe.
- Hay 1 glosa más en SIIFA, de S.O.S., que llegó después y está sin
  responder: ISFE7188922, por $114.711.
- El valor de cada glosa se toma del archivo de cargue, con centavos: el
  informe de estado los recorta, y sumaba $38 menos.
- **El texto de las devoluciones quedó comprobado.** Con el informe del
  17-12 se comparó el texto que SIIFA tiene guardado: es el mismo que se
  subió en los 51.984 registros. Entre ellos están las 3 de «registro previo»
  (16093708, 17769641 y 14028195). Queda cerrado ese pendiente del 07-12.
- El texto guardado de las glosas no se pudo ver: el informe de estado no lo
  trae, y el informe completo de glosas no se subió.

**Lo que se entregó** (reemplaza al Word y al Excel anteriores, con otro
nombre):
- `ESTADO_SIIFA_GLOSAS_Y_DEVOLUCIONES_ISABU_17DIC.xlsx`. Trae las hojas
  RESUMEN (devoluciones y glosas), DEV_RATIFICADAS, DEV_LEVANTADAS,
  DEV_SIN_DECISION y GLOSAS. La hoja GLOSAS trae las 2.603, una por renglón,
  con su estado, la respuesta que se subió, su fecha y el número de
  seguimiento. Van ordenadas por estado.
- `ESTADO_SIIFA_GLOSAS_Y_DEVOLUCIONES_ISABU_17DIC.docx`, de 7 hojas:
  1. devoluciones;
  2. glosas;
  3. lo que hay que tener en cuenta;
  4. tres anexos: el 1 y el 2 de devoluciones, y el 3 con las 37 glosas
     ratificadas y las 40 levantadas, con el código de la respuesta. El texto
     de cada respuesta va en el Excel.

**Cómo se comprobó.**
- Un script aparte comparó las 2.603 glosas de la hoja GLOSAS con el estado de
  SIIFA y con los archivos de cargue. Coinciden el número de seguimiento, la
  factura, el valor, el estado, la respuesta, el código y la fecha.
- Otro script comprobó el Word: están todas las cifras, y cada glosa decidida
  está en su fila, con su factura, su valor y su código. No trae cédulas.
- Las comprobaciones de las devoluciones se volvieron a pasar sobre el Excel
  nuevo, y dieron igual.
- El recálculo no dio errores en sus 34 fórmulas.

**Cómo se comprobó.** Un script aparte, que no usa el que sacó las cifras,
volvió a contar todo desde los Excel:
- dio los mismos 51.984 registros, las mismas 561 facturas y los mismos
  valores por estado;
- encontró 0 decisiones nuevas desde el 24-11;
- las 44 ratificadas, las 163 levantadas y la tácita están en el Word, cada
  una con su valor en la misma fila;
- el Word no tiene ninguna otra factura, ni cédulas ni la marca «_x000D_».

#### PENDIENTE
- Si el auditor quiere cambiar devoluciones que no se hayan subido, que diga
  cuáles y con qué texto. No se le vuelve a preguntar.
- ISABU: las 379 nuevas del 07-12 siguen sin cargar, y la cuenta de cobro
  del 09-12 las cuenta.
- Que el auditor corra los comandos del ISABU y suba los `ESTADO_...xlsx`.
- Con eso, cruzarlos con lo que se cargó el 07-12 y decirle, por EPS, cuántas
  levantó, cuántas ratificó y cuántas siguen sin decisión, con su valor.
- Saber cuáles respuestas del ISABU quiere cambiar. No lo ha dicho.
- Socorro: las 104 glosas que la clínica ahora acepta siguen sin decisión.
  Su lista está en `CARGAR_SOCORRO_23OCT.xlsx`, hoja YA_CARGADAS_CAMBIO_TEXTO,
  en `D:\USUARIO CARTERA\Documents\SIIFA\SOCORRO`.

#### LO QUE SIGUE
- Para las glosas del ISABU que salgan ratificadas: armar la subsanación con
  el texto que él diga, y correr el piloto de 1.
- Si decide aceptar en una subsanación, primero un piloto de 1: no se sabe si
  SIIFA recibe ahí un código de aceptación.

#### CHANGELOG
- Sin cambios de código.
