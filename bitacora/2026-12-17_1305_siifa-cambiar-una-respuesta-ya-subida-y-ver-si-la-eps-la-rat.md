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

#### PENDIENTE
- Si el auditor quiere cambiar devoluciones que no se hayan subido, que diga
  cuáles y con qué texto. No se le vuelve a preguntar.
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
